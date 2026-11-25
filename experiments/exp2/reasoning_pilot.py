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
import json
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from augment.backends import openrouter as OR  # noqa: E402
from augment.script import registry, render  # noqa: E402
from experiments.exp2 import _paid_pilot as PP  # noqa: E402
from experiments.harness.k2_preflight import worst_case  # noqa: E402

registry.load(registry.DEFAULT_MODULES)

ITEM = "X22"
SLUG, PIN, SETTINGS = PP.SLUG, PP.PIN, PP.SETTINGS
X22_SETTINGS = ("none", "low", "medium")      # the settings X22 ran; E2-11's battery-only `default` row is not one
CAP_USD = 5.0
N_PER_CELL = 50
RUN_SEED = 20261119
DEFAULT_CARDS = ("zic_buyer_110", "zic_buyer_33", "zic_seller_10", "zic_seller_73", "ziu_buyer_33")
APPROVAL = pathlib.Path("Projects/AgenticCapital/experiment2/approvals/X22-reasoning-pilot.json")
LEDGER_DIR = "exp2-reasoning-pilot"
LEDGER = None          # resolved at first use: <main checkout>/tmp/exp2-reasoning-pilot/ledger.jsonl
OUT_DIR = ROOT / "tmp" / "exp2-reasoning-pilot"
Refused = PP.Refused
profile_for, failures_path = PP.profile_for, PP.failures_path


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


def plan(seams, n=N_PER_CELL, settings=X22_SETTINGS) -> dict:
    cs = cards(seams)
    rows, total = [], 0.0
    for s in settings:
        be = OR.ChatBackend.from_profile(profile_for(s), transport=PP.refusing_transport)
        snap = OR.load_snapshot(SLUG)
        for c in cs:
            wc = worst_case(snap, PIN, be._request(c["card"].text), SETTINGS[s]["max_tokens"])
            rows.append(dict(setting=s, seam=c["seam"], fixture=c["fixture"], calls=n, worst_case_usd=wc,
                             card_sha256=c["card"].card_sha256, template_sha256=c["card"].template_sha256,
                             params_digest=be.params_digest))
            total += n * wc
    body = dict(item=ITEM, model=SLUG, pin=PIN, run_seed=RUN_SEED, settings={s: SETTINGS[s] for s in settings},
                rows=rows)
    return dict(body, total_worst_case_usd=total, cap_usd=CAP_USD, plan_sha256=PP.plan_sha256(body))


# ---------------------------------------------------------------------------------------------- the live gates
def check_approval(p: dict, *, git_show=PP.git_show, worktree_root=ROOT) -> dict:
    return PP.check_approval(p, item=ITEM, approval=APPROVAL, cap_ceiling=CAP_USD, git_show=git_show,
                             worktree_root=worktree_root)


def ledger_path() -> pathlib.Path:
    return LEDGER if LEDGER is not None else PP.ledger_path(LEDGER_DIR)


def run_live(p: dict, approval: dict, key: str, transport=None) -> dict:
    budget = PP.Budget(approval["spend_cap_usd"], ledger_path())
    guarded = PP.armed(budget, transport)
    cs = {(c["seam"], c["fixture"]): c["card"] for c in cards(sorted({r["seam"] for r in p["rows"]}))}
    calls_path = PP.calls_file(OUT_DIR, p["plan_sha256"])
    # Resume (19 Nov 2026): a run stopped by a transport error is rerun with the same command, and the calls already
    # recorded for this plan are skipped, so no call is repeated. The call that failed was never recorded, so it is
    # retried; its reservation stays in the ledger (settled at its worst case), so the cap still bounds the total.
    done = PP.recorded(calls_path, lambda r: (r["setting"], r["seam"], r["fixture"], r["i"]))
    with open(calls_path, "a") as out:
        for si, s in enumerate(p["settings"]):
            be = OR.ChatBackend.from_profile(profile_for(s), key=key, transport=guarded)
            be.bind_run(RUN_SEED)
            for ci, row in enumerate(r for r in p["rows"] if r["setting"] == s):
                card = cs[(row["seam"], row["fixture"])]
                for i in range(row["calls"]):
                    if (s, row["seam"], row["fixture"], i) in done:
                        continue
                    reply, m, dt = PP.attempt(budget, be, (ci, si, i), card.text, row["worst_case_usd"],
                                              f"{s}/{row['seam']}/{row['fixture']}/{i}", calls_path,
                                              dict(setting=s, seam=row["seam"], fixture=row["fixture"], i=i), key,
                                              at=f"{s}/{row['fixture']}/{i}")
                    value, why = card.contract.classify(str(reply))
                    out.write(json.dumps(dict(
                        setting=s, seam=row["seam"], fixture=row["fixture"], i=i, reply=str(reply)[:256],
                        usable=value is not None, value=value, reason=why or "ok", seconds=dt,
                        **PP.reply_meta(m))) + "\n")
                    out.flush()
    return summarize(calls_path)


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
    fails = PP.failures(calls_path, ("setting", "seam", "fixture", "i", "kind", "cause"))
    summary = dict(item=ITEM, calls=str(calls_path.name), cells=out, failed_attempts=len(fails), failures=fails)
    return PP.write_summary(calls_path, summary)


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
    return PP.dry_run_or_live(p, cap=CAP_USD, live=a.live, check_approval=check_approval, run_live=run_live,
                              env_path=ROOT / ".env", isatty=isatty, read_key=read_key, transport=transport)

if __name__ == "__main__":
    raise SystemExit(main())
