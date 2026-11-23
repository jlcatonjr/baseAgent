"""Experiment 2's paid pilots: the spend controls they share (internal; extracted 20 November 2026 from the X22
reasoning-pilot runner, whose behaviour is unchanged).

A paid pilot is a fixed plan of calls to `openai/gpt-6-luna`, pinned to the `openai` endpoint with fallbacks off, run
by the PI in a terminal. Each runner (`reasoning_pilot.py` for X22, `comprehension_pilot.py` for X10) supplies its
item, its approval file, its ledger directory and its plan; this module supplies the rest:

* `check_approval`: the approval file is byte-identical to its copy on `origin/main`, names the item, the operator's
  go and the PI's D26 approval (who, date, channel), a spend cap within the runner's ceiling and exactly this plan's
  sha256; the `@security` live-spend row it names is on `origin/main`'s log with PASS (or CONDITIONAL PASS with its
  conditions verified) and names the item and the plan's sha256; no HALT row on the item is in the log (C-2).
* `Budget`: every attempt reserves its worst case in a FIXED ledger before the transport may be used, under an
  exclusive lock, summed across processes, runs, checkouts and worktrees. The ledger lives in the main checkout's
  `tmp/<ledger_dir>/` (found through git's common directory), one per item, so a rerun cannot reset its cap.
* `armed`: the transport wrapper that consumes the one-shot permit each reservation arms.
* `check_served`: every reply's provider and model must be the pinned ones, or the run stops.
* `stop_cause`, `failures_path`, `record_failure`: a failed attempt's cause (`augment._cause.scrub_cause`), printed
  and appended to `failures-<sha12>.jsonl` beside the calls file.
* `recorded`: the calls already recorded for a plan, so a rerun resumes without repeating one.

These gates are a speed-bump against accident, not a barrier against an agent with a shell (a local `origin/main` ref
and a terminal can both be forged): the binding limit is that agent sessions do not read `.env`.
"""
from __future__ import annotations

import contextlib
import csv
import fcntl
import hashlib
import io
import json
import math
import pathlib
import re
import subprocess
import time

from augment import _cause as CAUSE
from augment.backends import openrouter as OR
from baseagent.production import spend as SPEND
from experiments.harness import _live_spend as LS

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODEL = "gpt-6-luna"
SLUG = "openai/gpt-6-luna"
PIN = "openai"
SERVED_PROVIDER = "OpenAI"
CONFIG = ROOT / "Projects" / "AgenticCapital" / "experiment2" / "config" / "experiment2_v0.json"


def _settings() -> dict:
    """Each setting's `reasoning` and `max_tokens`, from the configuration's `settings` table, the one source every
    runner reads (E2-5; X23 design §4.1). A row whose `reasoning` is null removes the key (no-key)."""
    rows = json.loads(CONFIG.read_text())["settings"]
    return {k: dict(reasoning=v["reasoning"], max_tokens=v["max_tokens"]) for k, v in rows.items() if k != "note"}


SETTINGS = _settings()
SECURITY_LOG = pathlib.Path("references/security-decisions.log.csv")
MANIFEST = ROOT / "experiments" / "harness" / "llm_uniformity.json"
_GIT_ENV = {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1", "HOME": "/nonexistent"}     # repository and user config neutralised


class Refused(SystemExit):
    pass


def common_root() -> pathlib.Path:
    """The main checkout's root, shared by every worktree (git's common dir is its `.git`), so that one ledger holds
    every run on this machine, from any checkout or worktree (@security, 19 Nov 2026)."""
    r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                       capture_output=True, text=True, env=_GIT_ENV)
    if r.returncode != 0 or not r.stdout.strip():
        raise Refused("ABORT: cannot find the repository's common git directory for the fixed ledger")
    return pathlib.Path(r.stdout.strip()).parent


def git_show(ref_path: str):
    r = subprocess.run(["git", "-C", str(ROOT), "show", ref_path], capture_output=True, env=_GIT_ENV)
    return r.stdout if r.returncode == 0 else None


def core_profile() -> dict:
    m = json.loads(MANIFEST.read_text())
    hits = [e for e in m["models"] if e.get("model") == MODEL and e.get("condition") == "core"]
    if len(hits) != 1:
        raise Refused(f"ABORT: the uniformity manifest has {len(hits)} core entries for {MODEL}")
    return json.loads(json.dumps(hits[0]["profile"]))


def profile_for(setting: str) -> dict:
    """Experiment 1's frozen core profile for Luna with only `reasoning` and `max_tokens` changed."""
    p = core_profile()
    if p.get("provider") != PIN or p.get("slug") != SLUG:
        raise Refused(f"ABORT: the core profile is not {SLUG} pinned to {PIN}")
    row = json.loads(json.dumps(SETTINGS[setting]))
    if row["reasoning"] is None:                       # no-key: the reasoning key removed, not set to none (X23 §7)
        p.pop("reasoning", None)
        row.pop("reasoning")
    p.update(row)
    return p


def refusing_transport(*_a, **_k):
    raise OR.BackendError("dry run: no transport")


def plan_sha256(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# ---------------------------------------------------------------------------------------------- the live gates
def check_approval(p: dict, *, item: str, approval: pathlib.Path, cap_ceiling: float, git_show=git_show,
                   worktree_root=ROOT) -> dict:
    local = (worktree_root / approval)
    if not local.is_file():
        raise Refused(f"REFUSED: no approval file at {approval}")
    data = local.read_bytes()
    if git_show(f"origin/main:{approval}") != data:
        raise Refused("REFUSED: the approval file is not byte-identical to its copy on origin/main")
    try:
        a = json.loads(data)
    except ValueError:
        raise Refused("REFUSED: the approval file is not JSON") from None
    for k in ("item", "go", "d26", "spend_cap_usd", "plan_sha256", "security_row"):
        if k not in a:
            raise Refused(f"REFUSED: the approval lacks {k!r}")
    if a["item"] != item:
        raise Refused(f"REFUSED: the approval is for {a['item']!r}, not {item}")
    for k in ("go", "d26"):
        if not (isinstance(a[k], dict) and all(isinstance(a[k].get(f), str) and a[k][f] for f in ("by", "date",
                                                                                                   "channel"))):
            raise Refused(f"REFUSED: the approval's {k!r} needs by, date and channel")
    cap = a["spend_cap_usd"]
    if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and math.isfinite(cap)
            and 0 < cap <= cap_ceiling):
        raise Refused(f"REFUSED: spend_cap_usd must be in (0, {cap_ceiling}]")
    if a["plan_sha256"] != p["plan_sha256"]:
        raise Refused("REFUSED: the approval names another plan (run the dry run and compare plan_sha256)")
    if p["total_worst_case_usd"] > cap:
        raise Refused("REFUSED: the plan's worst case exceeds the approved cap")
    log = git_show(f"origin/main:{SECURITY_LOG}")
    if log is None:
        raise Refused("REFUSED: cannot read the security log on origin/main")
    token = re.compile(rf"(?<![A-Za-z0-9-]){re.escape(item)}(?![A-Za-z0-9])")   # the item exactly: never X220, X-22
    ok = False
    for cols in csv.reader(io.StringIO(log.decode("utf-8", "replace"))):
        # timestamp, requesting_agent, action_reviewed, verdict, conditions, conditions_verified, ...
        if len(cols) < 4 or not token.search(cols[2]):
            continue
        verdict = cols[3].strip()
        if verdict == "HALT":                                     # any HALT on the item ends it (C-2)
            raise Refused(f"REFUSED: a HALT on {item} is in the security log ({cols[0]})")
        if cols[0] != a["security_row"] or cols[1] != "security":
            continue
        verified = len(cols) > 5 and cols[5].strip().lower() in ("yes", "verified")
        if p["plan_sha256"] in cols[2] and (verdict == "PASS" or (verdict == "CONDITIONAL PASS" and verified)):
            ok = True
    if not ok:
        raise Refused(f"REFUSED: no @security live-spend row {a['security_row']!r} for {item} naming this plan's "
                      "sha256 with PASS (or CONDITIONAL PASS with its conditions verified) on origin/main")
    return a


def ledger_path(ledger_dir: str) -> pathlib.Path:
    return common_root() / "tmp" / ledger_dir / "ledger.jsonl"


@contextlib.contextmanager
def _locked(path: pathlib.Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield f
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _committed(f) -> float:
    f.seek(0)
    reserved, settled = {}, {}
    for line in f:
        r = json.loads(line)
        (reserved if r["kind"] == "reserve" else settled)[r["id"]] = r["usd"]
    return LS.committed(reserved, settled)


class Budget:
    """Reserve in the fixed ledger at `path` before every attempt; the armed transport consumes the one-shot permit."""

    def __init__(self, cap: float, path: pathlib.Path) -> None:
        self.cap, self.path, self._armed = float(cap), path, 0

    def reserve(self, usd: float, what: str) -> str:
        if not (math.isfinite(usd) and usd > 0):
            raise Refused(f"ABORT: a non-positive reservation for {what}")
        with _locked(self.path) as f:
            have = _committed(f)
            if LS.over_cap(have, usd, self.cap):
                raise Refused(f"STOP: committed ${have:.6f} + ${usd:.6f} would pass the ${self.cap:.2f} cap")
            rid = hashlib.sha256(f"{time.time_ns()}{what}".encode()).hexdigest()[:16]
            f.write(json.dumps(dict(kind="reserve", id=rid, usd=usd, what=what)) + "\n")
        self._armed = 1                    # one permit per reservation, never accumulated
        return rid

    def settle(self, rid: str, cost, reservation: float) -> None:
        with _locked(self.path) as f:
            f.write(json.dumps(dict(kind="settle", id=rid, usd=LS.settled_cost(cost, reservation))) + "\n")

    def consume(self) -> None:
        if self._armed <= 0:
            raise OR.BackendError("no reservation armed for this attempt (refused)")
        self._armed -= 1


def armed(budget: Budget, transport=None):
    """The transport a paid backend gets: each call consumes the permit its reservation armed, or is refused."""
    base = transport or OR.curl_transport

    def guarded(url, body, headers, k, timeout):
        budget.consume()
        return base(url, body, headers, k, timeout)
    return guarded


def check_served(meta: dict) -> None:
    if meta.get("provider") != SERVED_PROVIDER or meta.get("model") != SLUG:
        raise Refused(f"STOP: served by {meta.get('provider')!r} / {meta.get('model')!r}, not "
                      f"{SERVED_PROVIDER} / {SLUG}")


REPLY_META = ("prompt_tokens", "completion_tokens", "reasoning_tokens", "reasoning_present", "finish_reason", "cost",
              "provider", "model", "system_fingerprint", "params_digest", "context_digest")


# ---------------------------------------------------------------------------------------------- stops and resume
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


def failures(calls_path: pathlib.Path, keys) -> list:
    fp = failures_path(calls_path)
    rows = [json.loads(x) for x in fp.read_text().splitlines() if x.strip()] if fp.is_file() else []
    return [{k: f.get(k) for k in keys} for f in rows]


def recorded(calls_path: pathlib.Path, key) -> set:
    """The keys (`key(row)`) of the calls already recorded in `calls_path`: a rerun skips them."""
    done = set()
    if calls_path.is_file():
        for line in calls_path.read_text().splitlines():
            if line.strip():
                done.add(key(json.loads(line)))
    return done


def failed_attempt(budget: Budget, rid: str, reservation: float, calls_path: pathlib.Path, where: dict, exc, key: str,
                   t0: float, at: str = None) -> Refused:
    """Settle a failed attempt at its reservation, record it with its cause, and return the stop to raise. `at` names
    the attempt in the stop line (default: the values of `where`, joined by '/')."""
    budget.settle(rid, None, reservation)
    cause = stop_cause(exc, key)
    record_failure(calls_path, dict(where, kind=type(exc).__name__, cause=cause,
                                    seconds=round(time.monotonic() - t0, 3), wall=round(time.time(), 3)))
    at = at if at is not None else "/".join(str(v) for v in where.values())
    return Refused(f"STOP: transport error {type(exc).__name__} at {at}: {cause}")


def attempt(budget: Budget, be, ident: tuple, prompt: str, reservation: float, what: str, calls_path: pathlib.Path,
            where: dict, key: str, at: str = None):
    """One paid call: reserve its worst case, call under `ident` (the call identity that seeds it), settle at the
    reported cost, and check who served it. A failure is settled, recorded with its cause and raised as the stop.
    Returns (reply, meta, seconds)."""
    rid = budget.reserve(reservation, what)
    t0 = time.monotonic()
    try:
        with be.call_identity(*ident):
            reply = be.answer(prompt)
    except Exception as e:  # noqa: BLE001 - recorded with its scrubbed cause, then the run stops
        raise failed_attempt(budget, rid, reservation, calls_path, where, e, key, t0, at=at) from None
    dt = time.monotonic() - t0
    meta = dict(reply.meta)
    budget.settle(rid, meta.get("cost"), reservation)
    check_served(meta)
    return reply, meta, round(dt, 3)


def reply_meta(meta: dict) -> dict:
    return {k: meta.get(k) for k in REPLY_META}


def calls_file(out_dir: pathlib.Path, plan_sha: str) -> pathlib.Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir / f"calls-{plan_sha[:12]}.jsonl"


def write_summary(calls_path: pathlib.Path, summary: dict) -> dict:
    (calls_path.parent / (calls_path.stem + ".summary.json")).write_text(json.dumps(summary, indent=1) + "\n")
    return summary


def dry_run_or_live(p: dict, *, cap: float, live: bool, check_approval, run_live, env_path: pathlib.Path,
                    isatty=None, read_key=None, transport=None) -> int:
    """The safety sequence both runners share, after each has printed its plan: print the plan's sha256; abort if its
    worst case passes the runner's cap (never trimmed); stop there without reading a key unless `live`; then, in this
    order, a terminal, the approval gates, and only then the key; then the run."""
    import sys
    print(f"plan_sha256 {p['plan_sha256']}")
    if p["total_worst_case_usd"] > cap:
        raise Refused(f"ABORT: the plan's worst case ${p['total_worst_case_usd']:.4f} exceeds the ${cap:.2f} cap; "
                      "the plan is not trimmed to fit")
    if not live:
        print("dry run: no key read, no call made")
        return 0
    tty = isatty if isatty is not None else (sys.stdin.isatty() and sys.stdout.isatty())
    if not tty:
        raise Refused("REFUSED: --live needs a terminal (an operator runs it)")
    approval = check_approval(p)
    key = (read_key or LS.read_env_key)(env_path)
    summary = run_live(p, approval, key, transport=transport)
    print(json.dumps(summary, indent=1))
    return 0


def head_commit(root: pathlib.Path = ROOT):
    """The checkout's HEAD commit (repository and user config neutralised), or None."""
    r = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, env=_GIT_ENV)
    return r.stdout.strip() if r.returncode == 0 else None


def gate_sources() -> dict:
    """The sha256 of the files that enforce a paid pilot's gate, bound its spend and guard its key: this module, K2's
    worst-case formula, the frozen endpoint snapshot it prices from, the spend arithmetic and key reader
    (`_live_spend.py`), the transport and reply metadata (`openrouter.py`) and the failure-cause scrubber (`_cause.py`).
    A plan that records them changes its hash when any of them changes (@security, exp2-planning-pilot-gate-2026-11-20,
    mitigation 1; widened by the X10 review, 20 Nov 2026, condition 1), and since E2-5 the spend arithmetic's one source
    (`spend.py`) and the configuration whose settings table every runner reads (X23 @security condition 3)."""
    from experiments.harness import k2_preflight
    files = {"_paid_pilot.py": pathlib.Path(__file__),
             "k2_preflight.py": pathlib.Path(k2_preflight.__file__),
             "snapshot": OR.SNAPSHOT_DIR / (SLUG.replace("/", "__") + ".endpoints.json"),
             "_live_spend.py": pathlib.Path(LS.__file__),
             "openrouter.py": pathlib.Path(OR.__file__),
             "_cause.py": pathlib.Path(CAUSE.__file__),
             "spend.py": pathlib.Path(SPEND.__file__),
             "config": CONFIG}
    return {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in files.items()}
