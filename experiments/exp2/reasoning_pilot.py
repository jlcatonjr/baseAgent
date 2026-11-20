#!/usr/bin/env python3
"""X22: the reasoning pilot the PI requested on 19 November 2026 (prototype; NOT run by its author).

What it sends: each card in the plan (by default the five tool-free `cda.zi` fixture cards, the harness's own, on the
no-rules wording: the PI's request) to `openai/gpt-6-luna` through the canonical `ChatBackend`, pinned to the `openai`
endpoint with provider fallbacks off and `require_parameters` (the frozen Experiment 1 core profile, with only
`reasoning` and `max_tokens` changed), N times per card per setting:

  setting   reasoning           max_tokens   whose choice
  none      {"effort": "none"}  64           the PI's X18 cap for reasoning off
  low       {"effort": "low"}   4096         the PI asked for low; the cap is this plan's choice (reasoning counts
  medium    {"effort": "medium"} 4096        against it); medium is the PI's "perhaps"

What it records per call: the setting, the card, the reply (bounded to 256 characters), whether it is a legal menu
price (the card's own contract), the prompt, completion and reasoning tokens, `reasoning_present`, the finish reason
(`length` = the cap was hit), the reported cost and the wall-clock time. The summary per (card, setting) gives the
usable-reply rate, the distribution of usable replies over the menu, mean tokens, cost and time, and cap hits.

Spend control. Without `--live` (the default) it prints the plan, every setting's worst case and the total, and the
plan's sha256, and exits WITHOUT reading any key; it aborts if the total worst case exceeds the cap ($5, the PI's
figure), and never trims the plan to fit. The worst case of one call is K2's formula (`k2_preflight.worst_case`):
(request bytes + 64) x the prompt price + max_tokens x the completion price, from the frozen endpoint snapshot. With
`--live`, every call reserves its worst case in a FIXED ledger (`tmp/exp2-reasoning-pilot/ledger.jsonl`, under an
exclusive lock, summed across processes, runs, checkouts and worktrees: it lives in the main checkout's `tmp/`, found
through git's common directory, so a rerun from anywhere on this machine cannot reset the cap) before the transport may be used;
it settles at the reported `usage.cost`, else at the reservation.

`--live` refuses unless ALL of these hold, checked in order before the key is read:
  1. a terminal on stdin and stdout (an operator runs it, not an agent session);
  2. the approval file `Projects/AgenticCapital/experiment2/approvals/X22-reasoning-pilot.json` exists and is
     byte-identical to its copy on `origin/main` (it reached main by a reviewed PR; run `git fetch` first);
  3. it names item X22, the operator's go and the PI's D26 approval (who, date, channel), a spend cap <= $5, and the
     sha256 of exactly this plan (printed by the dry run);
  4. the `@security` live-spend row it names (its timestamp) is on `origin/main`'s
     `references/security-decisions.log.csv`, by `security`, names X22 (as an exact token) and this plan's sha256,
     with PASS, or CONDITIONAL PASS whose conditions are verified; and no HALT row on X22 is in the log (C-2).
  These gates are a speed-bump against accident, not a barrier against an agent with a shell (a local `origin/main`
  ref and a terminal can both be forged): the binding limit is that agent sessions do not read `.env`.
Then it reads ONLY the simulation key from the repository-root `.env` (`_live_spend.read_env_key`), never prints or
stores it, and checks every reply's served provider ("OpenAI") and model (`openai/gpt-6-luna`, the id OpenRouter
reports; the dated endpoint `openai/gpt-6-luna-20260922` is pinned by the frozen snapshot and its drift check, which
the operator runs first: `experiments/harness/check_snapshot_drift.py --pinned openai/gpt-6-luna`, the pinned-endpoint
mode, in which drift on endpoints the run never calls is advisory). Any other provider or model, or any
transport error, stops the run.

Resume: if a run stops (a transport error, a cap, an interrupt), the same command run again skips the calls already
recorded for this plan in `tmp/exp2-reasoning-pilot/calls-<plan sha256[:12]>.jsonl` and goes on from there.

Stop causes (20 Nov 2026, after the PI's plan B run): a transport stop prints its cause as the transport reported it
(curl's exit code and message, or the HTTP status and the API's error; the key and bearer tokens removed, at most 200
characters), and every failed attempt is appended to `failures-<plan sha256[:12]>.jsonl` beside the calls file. The
summary counts them (`failed_attempts`) and lists each one's kind and cause.

Usage:
  python experiments/exp2/reasoning_pilot.py                      # dry run: plan, worst case, plan sha256
  python experiments/exp2/reasoning_pilot.py --seam cda.zi.choose # also the cards of an X21 wording
  python experiments/exp2/reasoning_pilot.py --live               # only with the approval above
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import fcntl
import hashlib
import importlib.util
import io
import json
import math
import pathlib
import re
import statistics
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from augment import _cause as CAUSE  # noqa: E402
from augment.backends import openrouter as OR  # noqa: E402
from augment.script import registry, render  # noqa: E402
from experiments.harness import _live_spend as LS  # noqa: E402
from experiments.harness.k2_preflight import worst_case  # noqa: E402

registry.load(registry.DEFAULT_MODULES)

ITEM = "X22"
MODEL = "gpt-6-luna"
SLUG = "openai/gpt-6-luna"
PIN = "openai"
SERVED_PROVIDER = "OpenAI"
CAP_USD = 5.0
N_PER_CELL = 50
RUN_SEED = 20261119
SETTINGS = {
    "none": dict(reasoning={"effort": "none"}, max_tokens=64),
    "low": dict(reasoning={"effort": "low"}, max_tokens=4096),
    "medium": dict(reasoning={"effort": "medium"}, max_tokens=4096),
}
DEFAULT_CARDS = ("zic_buyer_110", "zic_buyer_33", "zic_seller_10", "zic_seller_73", "ziu_buyer_33")
APPROVAL = pathlib.Path("Projects/AgenticCapital/experiment2/approvals/X22-reasoning-pilot.json")
SECURITY_LOG = pathlib.Path("references/security-decisions.log.csv")
def _common_root() -> pathlib.Path:
    """The main checkout's root, shared by every worktree (git's common dir is its `.git`), so that one ledger holds
    every run on this machine, from any checkout or worktree (@security, 19 Nov 2026)."""
    r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                       capture_output=True, text=True, env=_GIT_ENV)
    if r.returncode != 0 or not r.stdout.strip():
        raise Refused("ABORT: cannot find the repository's common git directory for the fixed ledger")
    return pathlib.Path(r.stdout.strip()).parent


_GIT_ENV = {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1", "HOME": "/nonexistent"}     # repository and user config neutralised
LEDGER = None          # resolved at first use: <main checkout>/tmp/exp2-reasoning-pilot/ledger.jsonl
OUT_DIR = ROOT / "tmp" / "exp2-reasoning-pilot"
MANIFEST = ROOT / "experiments" / "harness" / "llm_uniformity.json"


class Refused(SystemExit):
    pass


def core_profile() -> dict:
    m = json.loads(MANIFEST.read_text())
    hits = [e for e in m["models"] if e.get("model") == MODEL and e.get("condition") == "core"]
    if len(hits) != 1:
        raise Refused(f"ABORT: the uniformity manifest has {len(hits)} core entries for {MODEL}")
    return json.loads(json.dumps(hits[0]["profile"]))


def profile_for(setting: str) -> dict:
    p = core_profile()
    if p.get("provider") != PIN or p.get("slug") != SLUG:
        raise Refused(f"ABORT: the core profile is not {SLUG} pinned to {PIN}")
    p.update(json.loads(json.dumps(SETTINGS[setting])))
    return p


def _refusing_transport(*_a, **_k):
    raise OR.BackendError("dry run: no transport")


def cards(seams) -> list:
    out = []
    for seam in seams:
        fx = registry.fixtures(seam)
        names = [n for n in DEFAULT_CARDS if n in fx] if seam == "cda.zi" else \
                [n for n, (_a, kw) in fx.items() if not kw]                 # the family's tool-free, no-rules fixtures
        for n in names:
            agent, kw = fx[n]
            out.append(dict(seam=seam, fixture=n, card=render(registry.get(seam), agent, **kw)))
    return out


def plan(seams, n=N_PER_CELL, settings=tuple(SETTINGS)) -> dict:
    cs = cards(seams)
    rows, total = [], 0.0
    for s in settings:
        be = OR.ChatBackend.from_profile(profile_for(s), transport=_refusing_transport)
        snap = OR.load_snapshot(SLUG)
        for c in cs:
            wc = worst_case(snap, PIN, be._request(c["card"].text), SETTINGS[s]["max_tokens"])
            rows.append(dict(setting=s, seam=c["seam"], fixture=c["fixture"], calls=n, worst_case_usd=wc,
                             card_sha256=c["card"].card_sha256, template_sha256=c["card"].template_sha256,
                             params_digest=be.params_digest))
            total += n * wc
    body = dict(item=ITEM, model=SLUG, pin=PIN, run_seed=RUN_SEED, settings={s: SETTINGS[s] for s in settings},
                rows=rows)
    sha = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return dict(body, total_worst_case_usd=total, cap_usd=CAP_USD, plan_sha256=sha)


# ---------------------------------------------------------------------------------------------- the live gates
def _git_show(ref_path: str):
    r = subprocess.run(["git", "-C", str(ROOT), "show", ref_path], capture_output=True, env=_GIT_ENV)
    return r.stdout if r.returncode == 0 else None


def check_approval(p: dict, *, git_show=_git_show, worktree_root=ROOT) -> dict:
    local = (worktree_root / APPROVAL)
    if not local.is_file():
        raise Refused(f"REFUSED: no approval file at {APPROVAL}")
    data = local.read_bytes()
    if git_show(f"origin/main:{APPROVAL}") != data:
        raise Refused("REFUSED: the approval file is not byte-identical to its copy on origin/main")
    try:
        a = json.loads(data)
    except ValueError:
        raise Refused("REFUSED: the approval file is not JSON") from None
    for k in ("item", "go", "d26", "spend_cap_usd", "plan_sha256", "security_row"):
        if k not in a:
            raise Refused(f"REFUSED: the approval lacks {k!r}")
    if a["item"] != ITEM:
        raise Refused(f"REFUSED: the approval is for {a['item']!r}, not {ITEM}")
    for k in ("go", "d26"):
        if not (isinstance(a[k], dict) and all(isinstance(a[k].get(f), str) and a[k][f] for f in ("by", "date",
                                                                                                   "channel"))):
            raise Refused(f"REFUSED: the approval's {k!r} needs by, date and channel")
    cap = a["spend_cap_usd"]
    if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and math.isfinite(cap) and 0 < cap <= CAP_USD):
        raise Refused(f"REFUSED: spend_cap_usd must be in (0, {CAP_USD}]")
    if a["plan_sha256"] != p["plan_sha256"]:
        raise Refused("REFUSED: the approval names another plan (run the dry run and compare plan_sha256)")
    if p["total_worst_case_usd"] > cap:
        raise Refused("REFUSED: the plan's worst case exceeds the approved cap")
    log = git_show(f"origin/main:{SECURITY_LOG}")
    if log is None:
        raise Refused("REFUSED: cannot read the security log on origin/main")
    token = re.compile(rf"(?<![A-Za-z0-9-]){ITEM}(?![A-Za-z0-9])")      # X22 exactly, never X220 or X-22
    ok = False
    for cols in csv.reader(io.StringIO(log.decode("utf-8", "replace"))):
        # timestamp, requesting_agent, action_reviewed, verdict, conditions, conditions_verified, ...
        if len(cols) < 4 or not token.search(cols[2]):
            continue
        verdict = cols[3].strip()
        if verdict == "HALT":                                     # any HALT on X22 ends it (C-2)
            raise Refused(f"REFUSED: a HALT on {ITEM} is in the security log ({cols[0]})")
        if cols[0] != a["security_row"] or cols[1] != "security":
            continue
        verified = len(cols) > 5 and cols[5].strip().lower() in ("yes", "verified")
        if p["plan_sha256"] in cols[2] and (verdict == "PASS" or (verdict == "CONDITIONAL PASS" and verified)):
            ok = True
    if not ok:
        raise Refused(f"REFUSED: no @security live-spend row {a['security_row']!r} for {ITEM} naming this plan's "
                      "sha256 with PASS (or CONDITIONAL PASS with its conditions verified) on origin/main")
    return a


def ledger_path() -> pathlib.Path:
    return LEDGER if LEDGER is not None else _common_root() / "tmp" / "exp2-reasoning-pilot" / "ledger.jsonl"


@contextlib.contextmanager
def _locked_ledger():
    path = ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield f
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _ledger_committed(f) -> float:
    f.seek(0)
    reserved, settled = {}, {}
    for line in f:
        r = json.loads(line)
        (reserved if r["kind"] == "reserve" else settled)[r["id"]] = r["usd"]
    return LS.committed(reserved, settled)


class Budget:
    """Reserve in the fixed ledger before every attempt; the guarded transport consumes the one-shot permit."""

    def __init__(self, cap: float) -> None:
        self.cap, self._armed = float(cap), 0

    def reserve(self, usd: float, what: str) -> str:
        if not (math.isfinite(usd) and usd > 0):
            raise Refused(f"ABORT: a non-positive reservation for {what}")
        with _locked_ledger() as f:
            have = _ledger_committed(f)
            if LS.over_cap(have, usd, self.cap):
                raise Refused(f"STOP: committed ${have:.6f} + ${usd:.6f} would pass the ${self.cap:.2f} cap")
            rid = hashlib.sha256(f"{time.time_ns()}{what}".encode()).hexdigest()[:16]
            f.write(json.dumps(dict(kind="reserve", id=rid, usd=usd, what=what)) + "\n")
        self._armed = 1                    # one permit per reservation, never accumulated
        return rid

    def settle(self, rid: str, cost, reservation: float) -> None:
        with _locked_ledger() as f:
            f.write(json.dumps(dict(kind="settle", id=rid, usd=LS.settled_cost(cost, reservation))) + "\n")

    def consume(self) -> None:
        if self._armed <= 0:
            raise OR.BackendError("no reservation armed for this attempt (refused)")
        self._armed -= 1


def run_live(p: dict, approval: dict, key: str, transport=None) -> dict:
    budget = Budget(approval["spend_cap_usd"])
    base = transport or OR.curl_transport

    def guarded(url, body, headers, k, timeout):
        budget.consume()
        return base(url, body, headers, k, timeout)
    cs = {(c["seam"], c["fixture"]): c["card"] for c in cards(sorted({r["seam"] for r in p["rows"]}))}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    calls_path = OUT_DIR / f"calls-{p['plan_sha256'][:12]}.jsonl"
    # Resume (19 Nov 2026): a run stopped by a transport error is rerun with the same command, and the calls already
    # recorded for this plan are skipped, so no call is repeated. The call that failed was never recorded, so it is
    # retried; its reservation stays in the ledger (settled at its worst case), so the cap still bounds the total.
    done = set()
    if calls_path.is_file():
        for line in calls_path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["setting"], r["seam"], r["fixture"], r["i"]))
    with open(calls_path, "a") as out:
        for si, s in enumerate(p["settings"]):
            be = OR.ChatBackend.from_profile(profile_for(s), key=key, transport=guarded)
            be.bind_run(RUN_SEED)
            for ci, row in enumerate(r for r in p["rows"] if r["setting"] == s):
                card = cs[(row["seam"], row["fixture"])]
                for i in range(row["calls"]):
                    if (s, row["seam"], row["fixture"], i) in done:
                        continue
                    rid = budget.reserve(row["worst_case_usd"], f"{s}/{row['seam']}/{row['fixture']}/{i}")
                    t0 = time.monotonic()
                    try:
                        with be.call_identity(ci, si, i):
                            reply = be.answer(card.text)
                    except Exception as e:  # noqa: BLE001 - recorded with its scrubbed cause, then the run stops
                        budget.settle(rid, None, row["worst_case_usd"])
                        cause = stop_cause(e, key)
                        record_failure(calls_path, dict(
                            setting=s, seam=row["seam"], fixture=row["fixture"], i=i, kind=type(e).__name__,
                            cause=cause, seconds=round(time.monotonic() - t0, 3), wall=round(time.time(), 3)))
                        raise Refused(f"STOP: transport error {type(e).__name__} at {s}/{row['fixture']}/{i}: "
                                      f"{cause}") from None
                    dt = time.monotonic() - t0
                    m = dict(reply.meta)
                    budget.settle(rid, m.get("cost"), row["worst_case_usd"])
                    if m.get("provider") != SERVED_PROVIDER or m.get("model") != SLUG:
                        raise Refused(f"STOP: served by {m.get('provider')!r} / {m.get('model')!r}, not "
                                      f"{SERVED_PROVIDER} / {SLUG}")
                    value, why = card.contract.classify(str(reply))
                    out.write(json.dumps(dict(
                        setting=s, seam=row["seam"], fixture=row["fixture"], i=i, reply=str(reply)[:256],
                        usable=value is not None, value=value, reason=why or "ok", seconds=round(dt, 3),
                        **{k: m.get(k) for k in ("prompt_tokens", "completion_tokens", "reasoning_tokens",
                                                 "reasoning_present", "finish_reason", "cost", "provider", "model",
                                                 "system_fingerprint", "params_digest", "context_digest")})) + "\n")
                    out.flush()
    return summarize(calls_path)


def stop_cause(exc: BaseException, key: str) -> str:
    """The cause of a failed attempt, as the transport reported it (curl's exit code and message, or the HTTP status
    and the API's error), redacted by `augment._cause.scrub_cause`: the key, bearer tokens and credential-shaped runs
    removed, one line, at most `CAUSE.CAUSE_CHARS` characters."""
    return CAUSE.scrub_cause(exc, key)


def failures_path(calls_path: pathlib.Path) -> pathlib.Path:
    """`failures-<sha12>.jsonl` beside `calls-<sha12>.jsonl`; refuses any other name, so it is never the calls file."""
    if not calls_path.stem.startswith("calls-"):
        raise ValueError(f"not a calls file: {calls_path.name}")
    return calls_path.parent / ("failures-" + calls_path.stem[len("calls-"):] + ".jsonl")


def record_failure(calls_path: pathlib.Path, row: dict) -> None:
    """Append one failed attempt to `failures-<plan sha256[:12]>.jsonl`, beside the calls file. A failed attempt is
    never a recorded call (resume retries it); this file is its only record besides the ledger's reservation."""
    with open(failures_path(calls_path), "a") as f:
        f.write(json.dumps(row) + "\n")


def summarize(calls_path: pathlib.Path) -> dict:
    rows = [json.loads(x) for x in calls_path.read_text().splitlines() if x.strip()]
    cells = {}
    for r in rows:
        cells.setdefault((r["setting"], r["seam"], r["fixture"]), []).append(r)

    def mean(xs):
        xs = [x for x in xs if isinstance(x, (int, float))]
        return statistics.fmean(xs) if xs else None
    out = []
    for (s, seam, fx), rs in sorted(cells.items()):
        dist = {}
        for r in rs:
            if r["usable"]:
                dist[str(r["value"])] = dist.get(str(r["value"]), 0) + 1
        out.append(dict(setting=s, seam=seam, fixture=fx, calls=len(rs),
                        usable_rate=sum(r["usable"] for r in rs) / len(rs), usable_values=dist,
                        cap_hits=sum(r.get("finish_reason") == "length" for r in rs),
                        replies_with_reasoning=sum(bool(r.get("reasoning_present")) for r in rs),
                        prompt_tokens_mean=mean(r.get("prompt_tokens") for r in rs),
                        completion_tokens_mean=mean(r.get("completion_tokens") for r in rs),
                        reasoning_tokens_mean=mean(r.get("reasoning_tokens") for r in rs),
                        cost_usd=sum(r["cost"] for r in rs if isinstance(r.get("cost"), (int, float))),
                        seconds_mean=mean(r.get("seconds") for r in rs)))
    fp = failures_path(calls_path)
    failures = [json.loads(x) for x in fp.read_text().splitlines() if x.strip()] if fp.is_file() else []
    summary = dict(item=ITEM, calls=str(calls_path.name), cells=out, failed_attempts=len(failures),
                   failures=[{k: f.get(k) for k in ("setting", "seam", "fixture", "i", "kind", "cause")}
                             for f in failures])
    (calls_path.parent / (calls_path.stem + ".summary.json")).write_text(json.dumps(summary, indent=1) + "\n")
    return summary


def main(argv=None, *, transport=None, isatty=None, read_key=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seam", action="append", default=[],
                    help="add a card family seam's tool-free no-rules fixtures (for example cda.zi.choose)")
    ap.add_argument("--live", action="store_true")
    a = ap.parse_args(argv)
    seams = ["cda.zi"] + [s for s in a.seam if s != "cda.zi"]
    p = plan(seams)
    by = {}
    for r in p["rows"]:
        by.setdefault(r["setting"], [0, 0.0])
        by[r["setting"]][0] += r["calls"]
        by[r["setting"]][1] += r["calls"] * r["worst_case_usd"]
    for s, (n, usd) in by.items():
        print(f"{s:7} {n:5} calls  worst case ${usd:.4f}")
    print(f"total   {sum(v[0] for v in by.values()):5} calls  worst case ${p['total_worst_case_usd']:.4f}  "
          f"(cap ${CAP_USD:.2f})")
    print(f"plan_sha256 {p['plan_sha256']}")
    if p["total_worst_case_usd"] > CAP_USD:
        raise Refused(f"ABORT: the plan's worst case ${p['total_worst_case_usd']:.4f} exceeds the ${CAP_USD:.2f} cap; "
                      "the plan is not trimmed to fit")
    if not a.live:
        print("dry run: no key read, no call made")
        return 0
    tty = isatty if isatty is not None else (sys.stdin.isatty() and sys.stdout.isatty())
    if not tty:
        raise Refused("REFUSED: --live needs a terminal (an operator runs it)")
    approval = check_approval(p)
    key = (read_key or LS.read_env_key)(ROOT / ".env")
    summary = run_live(p, approval, key, transport=transport)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
