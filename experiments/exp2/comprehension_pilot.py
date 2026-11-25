#!/usr/bin/env python3
"""X10 (with X6): the comprehension battery's paid runner (built 20 November 2026; NOT run by its author).

What it sends: the battery's items (`comprehension_battery.build()`: each one a card followed by one question about
it, with the answer computed from the card's own code) to `openai/gpt-6-luna` through the canonical `ChatBackend`,
pinned to the `openai` endpoint with fallbacks off (Experiment 1's frozen core profile, with only `reasoning` and
`max_tokens` changed), `--n` times per item, at ONE reasoning setting:

  --setting none     {"effort": "none"},   max_tokens 64
  --setting low      {"effort": "low"},    max_tokens 4096
  --setting medium   {"effort": "medium"}, max_tokens 4096
  --setting default  no `reasoning` key at all (the model's default), max_tokens 4096

The setting is required, never defaulted: it is X18, the PI's decision (`default` is a setting's name, not a
fallback). Each is a row of the configuration's `settings` table (`_paid_pilot.SETTINGS`). `default` (E2-11: the PI, 24 Nov 2026, "Yes to measuring the default once
with the battery") is the `no-key` contract: the request carries no `reasoning` key. It is a battery-only measurement;
no cell uses it; its calls record the effort Luna used on its own (`reasoning_tokens`, `reasoning_present`).
`--seam` keeps only the items of the named card seams (repeatable; by default every item). `--kind`
keeps only the items of the named kinds (repeatable; by default `comprehension_battery.DEFAULT_KINDS`, the battery as it
was before E2-11, so `legal_menu`, the reworded legal question, runs only when named; `--kind all` keeps every
kind). Under X10 the battery runs, the
wording is revised once in response, and it runs again; each run is its own plan, approved by its own hash.

What it records per call: the item's id, card and kind, the reply (bounded to 256 characters), whether it is correct
(`comprehension_battery.normalize` gives the same text for the reply and the item's answer), the tokens,
`reasoning_present`, the finish reason (`length` = the cap was hit), the cost and the time. The summary scores per
(card, kind) and overall, each beside the score of a uniform guess (X6: a diagnostic, no pass rule), with cap hits,
cost and failed attempts.

Spend control: the X22 runner's, shared through `_paid_pilot.py`. Without `--live` it prints the plan, its worst case
and its sha256, and exits WITHOUT reading any key; it aborts if the worst case exceeds the $5 ceiling, and never trims
the plan. With `--live`, every call reserves its worst case in this item's FIXED ledger
(`<main checkout>/tmp/exp2-comprehension/ledger.jsonl`) before the transport may be used. That ledger is X10's, shared
by every X10 plan (each setting, and the rerun after the wording revision), so the cap bounds all of them together,
not each run (@security, 20 Nov 2026). `--live` refuses unless:
  1. stdin and stdout are a terminal (an operator runs it, not an agent session);
  2. `Projects/AgenticCapital/experiment2/approvals/X10-comprehension.json` exists and is byte-identical to its copy
     on `origin/main` (run `git fetch` first);
  3. it names item X10, the operator's go and the PI's D26 approval (who, date, channel), a spend cap <= $5, and the
     sha256 of exactly this plan (printed by the dry run);
  4. the `@security` live-spend row it names is on `origin/main`'s log, by `security`, names X10 and this plan's
     sha256, with PASS (or CONDITIONAL PASS with its conditions verified); no HALT row on X10 is in the log (C-2).
Then it reads ONLY the simulation key from the repository-root `.env`, and checks every reply's served provider and
model; any other, or any transport error, stops the run with its cause (logged in `failures-<sha12>.jsonl`).
Run `experiments/harness/check_snapshot_drift.py --pinned openai/gpt-6-luna` first.

The plan's hash covers the items, the setting, the parameters and `gate_sources()`: the sha256 of the shared controls,
K2's worst-case formula, the frozen snapshot, this runner and the battery. `--live` recomputes the plan from the code
it runs, so any change to those files makes it name another plan and refuse.

The cap: every approval for X10 states the cap for the WHOLE X10 ledger (normally the $5 ceiling), not one plan's
worst case. Each reservation is checked against everything already committed on the ledger, so a cap sized to one plan
alone would stop a later run part-way.

Resume: the same command again skips the calls already recorded in `tmp/exp2-comprehension/calls-<sha12>.jsonl`.

Usage:
  python experiments/exp2/comprehension_pilot.py --setting none                         # dry run
  python experiments/exp2/comprehension_pilot.py --setting none --seam cda.zi.choose    # one family's items
  python experiments/exp2/comprehension_pilot.py --setting medium --seam cda.zi.choose --kind all   # E2-11 P-bc
  python experiments/exp2/comprehension_pilot.py --setting default                      # E2-11 P-d
  python experiments/exp2/comprehension_pilot.py --setting none --kind legal_menu       # E2-11 P-a (optional)
  python experiments/exp2/comprehension_pilot.py --setting none --live                  # only with the approval
"""
from __future__ import annotations

import argparse
import collections
import functools
import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from augment.backends import openrouter as OR  # noqa: E402
from experiments.exp2 import _paid_pilot as PP  # noqa: E402
from experiments.exp2 import comprehension_battery as CB  # noqa: E402
from experiments.harness.k2_preflight import worst_case  # noqa: E402

ITEM = "X10"
CAP_USD = 5.0
RUN_SEED = 20261120
APPROVAL = pathlib.Path("Projects/AgenticCapital/experiment2/approvals/X10-comprehension.json")
LEDGER_DIR = "exp2-comprehension"
LEDGER = None          # resolved at first use: <main checkout>/tmp/exp2-comprehension/ledger.jsonl
OUT_DIR = ROOT / "tmp" / "exp2-comprehension"
Refused = PP.Refused


def card_of(item: dict) -> str:
    """The card configuration an item belongs to (`comprehension_battery.card_key`)."""
    return CB.card_key(item["seam"], item["extras"])


def reply_class(reply) -> str:
    """Every reply as `yes`, `no` or `other` (`comprehension_battery.normalize`, as scoring reads it)."""
    r = CB.normalize(str(reply))
    return r if r in ("yes", "no") else "other"


def unanswered(row: dict) -> bool:
    """A cap hit (`finish_reason` length) or an empty reply: counted apart from a wrong answer."""
    return row.get("finish_reason") == "length" or not str(row.get("reply", "")).strip()


def yes_no_split(rows, by_id: dict) -> dict:
    """E2-11 (the methodology review, 25 Nov 2026): the yes-or-no kinds' replies, each classed yes, no or other, scored
    apart for yes-items and no-items, and the yes-items by side (`comprehension_battery.side`: losing, gaining or
    break-even for the item's own trader). Unanswered replies (cap hits, empty) are counted apart from wrong ones."""
    def blank():
        return dict(replies=0, correct=0, wrong=0, unanswered=0, said_yes=0, said_no=0, said_other=0)
    by_side, by_answer = collections.defaultdict(blank), collections.defaultdict(blank)
    sides = {}
    for r in rows:
        it = by_id.get(r["id"])
        if it is None or it["kind"] not in CB.YES_NO_KINDS:
            continue
        sd = sides.setdefault(r["id"], CB.side(it))
        for a in (by_side[(r["card"], r["kind"], it["answer"], sd)], by_answer[(r["card"], r["kind"], it["answer"])]):
            a["replies"] += 1
            a["said_" + reply_class(r["reply"])] += 1
            if bool(r["correct"]):
                a["correct"] += 1
            elif unanswered(r):
                a["unanswered"] += 1
            else:
                a["wrong"] += 1

    def rate(a):
        return dict(a, accuracy=a["correct"] / a["replies"],
                    no_rate=a["said_no"] / a["replies"])
    return dict(by_answer=[dict(card=c, kind=k, answer=ans, **rate(a)) for (c, k, ans), a in sorted(by_answer.items())],
                by_side=[dict(card=c, kind=k, answer=ans, side=sd, **rate(a))
                         for (c, k, ans, sd), a in sorted(by_side.items())])


@functools.lru_cache(maxsize=1)
def _battery() -> tuple:
    """The battery's items, built once per process (`build` is deterministic)."""
    return tuple(CB.build())


def items(seams=(), kinds=()) -> list:
    """The battery's items (fresh copies), optionally only those of `seams`, and only those of `kinds` (by default
    `CB.DEFAULT_KINDS`: every kind but E2-11's `legal_menu`)."""
    out = [json.loads(json.dumps(i)) for i in _battery()]
    if seams:
        unknown = set(seams) - {i["seam"] for i in out}
        if unknown:
            raise Refused(f"ABORT: no battery items for seam(s) {sorted(unknown)}")
        out = [i for i in out if i["seam"] in set(seams)]
    unknown = set(kinds) - set(CB.KINDS)
    if unknown:
        raise Refused(f"ABORT: no item kind(s) {sorted(unknown)}; the kinds are {list(CB.KINDS)}")
    keep = set(kinds or CB.DEFAULT_KINDS)
    out = [i for i in out if i["kind"] in keep]
    if not out:
        raise Refused(f"ABORT: no battery items of kind(s) {sorted(keep)} on seam(s) {sorted(seams)}")
    return out


def gate_sources() -> dict:
    """The sha256 of the files that enforce this runner's gate, bound its spend and score its replies: the shared
    controls (`_paid_pilot.gate_sources`: that module, K2's worst-case formula, the frozen snapshot), this runner and
    the battery. The plan records them, so a change to any of them changes the plan's hash and voids its approval
    (as the planning pilot's plan does; raised by the PI's review, 20 Nov 2026)."""
    own = {"comprehension_pilot.py": pathlib.Path(__file__).resolve(),
           "comprehension_battery.py": pathlib.Path(CB.__file__).resolve()}
    return dict(PP.gate_sources(), **{k: hashlib.sha256(f.read_bytes()).hexdigest() for k, f in own.items()})


def plan(setting: str, n: int = 1, seams=(), kinds=()) -> dict:
    if setting not in PP.SETTINGS:
        raise Refused(f"ABORT: --setting must be one of {sorted(PP.SETTINGS)}")
    if not (isinstance(n, int) and n >= 1):
        raise Refused("ABORT: --n must be a positive integer")
    its = items(seams, kinds)
    be = OR.ChatBackend.from_profile(PP.profile_for(setting), transport=PP.refusing_transport)
    snap = OR.load_snapshot(PP.SLUG)
    cap_tokens = PP.SETTINGS[setting]["max_tokens"]
    rows, total = [], 0.0
    for it in its:
        wc = worst_case(snap, PP.PIN, be._request(it["prompt"]), cap_tokens)
        rows.append(dict(id=it["id"], card=card_of(it), kind=it["kind"], calls=n, worst_case_usd=wc,
                         prompt_sha256=hashlib.sha256(it["prompt"].encode()).hexdigest(),
                         answer_sha256=hashlib.sha256(it["answer"].encode()).hexdigest(),
                         card_sha256=it["card_sha256"], template_sha256=it["template_sha256"]))
        total += n * wc
    body = dict(item=ITEM, model=PP.SLUG, pin=PP.PIN, run_seed=RUN_SEED, setting=setting,
                settings={setting: PP.SETTINGS[setting]}, n=n, seams=sorted(seams), params_digest=be.params_digest,
                gate_sources=gate_sources(), rows=rows)
    if kinds:                    # recorded when named; the default selection keeps the body as it was before E2-11
        body["kinds"] = sorted(set(kinds))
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
    by_id = {it["id"]: it for it in items(p["seams"], p.get("kinds", ()))}
    for r in p["rows"]:                       # the items now must be the items the plan hashed
        it = by_id.get(r["id"])
        if it is None or hashlib.sha256(it["prompt"].encode()).hexdigest() != r["prompt_sha256"]:
            raise Refused(f"ABORT: item {r['id']} differs from the plan (rebuild the plan and its approval)")
    calls_path = PP.calls_file(OUT_DIR, p["plan_sha256"])
    done = PP.recorded(calls_path, lambda r: (r["id"], r["i"]))
    setting = p["setting"]
    be = OR.ChatBackend.from_profile(PP.profile_for(setting), key=key, transport=guarded)
    be.bind_run(RUN_SEED)
    with open(calls_path, "a") as out:
        for ix, row in enumerate(p["rows"]):
            it = by_id[row["id"]]
            for i in range(row["calls"]):
                if (row["id"], i) in done:
                    continue
                reply, m, dt = PP.attempt(budget, be, (ix, 0, i), it["prompt"], row["worst_case_usd"],
                                          f"{setting}/{row['id']}/{i}", calls_path,
                                          dict(setting=setting, id=row["id"], i=i), key)
                out.write(json.dumps(dict(
                    setting=setting, id=row["id"], card=row["card"], kind=row["kind"], i=i, reply=str(reply)[:256],
                    correct=CB.normalize(str(reply)) == CB.normalize(it["answer"]), seconds=dt,
                    **PP.reply_meta(m))) + "\n")
                out.flush()
    return summarize(calls_path, p)


def summarize(calls_path: pathlib.Path, p: dict) -> dict:
    """Accuracy per (card, kind) and overall over every recorded reply, each beside the uniform-guess baseline."""
    by_id = {it["id"]: it for it in items(p["seams"], p.get("kinds", ()))}
    rows = [json.loads(x) for x in calls_path.read_text().splitlines() if x.strip()]
    agg = collections.defaultdict(lambda: dict(n=0, correct=0, baseline=0.0, cap_hits=0, unanswered=0, cost=0.0))
    for r in rows:
        a = agg[(r["card"], r["kind"])]
        a["n"] += 1
        a["correct"] += bool(r["correct"])
        a["baseline"] += by_id[r["id"]]["baseline"] if r["id"] in by_id else 0.0
        a["cap_hits"] += r.get("finish_reason") == "length"
        a["unanswered"] += (not r["correct"]) and unanswered(r)
        a["cost"] += r["cost"] if isinstance(r.get("cost"), (int, float)) else 0.0
    cells = [dict(card=c, kind=k, replies=a["n"], correct=a["correct"], accuracy=a["correct"] / a["n"],
                  baseline=a["baseline"] / a["n"], cap_hits=a["cap_hits"], cost_usd=a["cost"],
                  unanswered=a["unanswered"], wrong=a["n"] - a["correct"] - a["unanswered"])
             for (c, k), a in sorted(agg.items())]
    n = sum(c["replies"] for c in cells)
    overall = dict(replies=n, correct=sum(c["correct"] for c in cells),
                   accuracy=(sum(c["correct"] for c in cells) / n) if n else None,
                   baseline=(sum(c["baseline"] * c["replies"] for c in cells) / n) if n else None)
    fails = PP.failures(calls_path, ("setting", "id", "i", "kind", "cause"))
    summary = dict(item=ITEM, setting=p["setting"], n=p["n"], plan_sha256=p["plan_sha256"], calls=calls_path.name,
                   planned_calls=sum(r["calls"] for r in p["rows"]), overall=overall, cells=cells,
                   yes_no=yes_no_split(rows, by_id), failed_attempts=len(fails), failures=fails)
    return PP.write_summary(calls_path, summary)


def main(argv=None, *, transport=None, isatty=None, read_key=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--setting", required=True, choices=sorted(PP.SETTINGS),
                    help="the reasoning setting (X18): required, never defaulted")
    ap.add_argument("--n", type=int, default=1, help="replies per item (default 1)")
    ap.add_argument("--seam", action="append", default=[], help="keep only this card seam's items (repeatable)")
    ap.add_argument("--kind", action="append", default=[], choices=CB.KINDS + ("all",),
                    help="keep only this item kind (repeatable; 'all': every kind; default: every kind but legal_menu)")
    ap.add_argument("--live", action="store_true")
    a = ap.parse_args(argv)
    kinds = CB.KINDS if "all" in a.kind else tuple(a.kind)
    p = plan(a.setting, a.n, tuple(a.seam), kinds)
    by = collections.Counter()
    for r in p["rows"]:
        by[r["card"]] += r["calls"]
    for c, k in sorted(by.items()):
        print(f"{c:40} {k:5} calls")
    print(f"kinds {', '.join(p.get('kinds') or CB.DEFAULT_KINDS)}")
    print(f"total {sum(by.values()):5} calls at setting {a.setting!r}  worst case ${p['total_worst_case_usd']:.4f}  "
          f"(cap ${CAP_USD:.2f})")
    return PP.dry_run_or_live(p, cap=CAP_USD, live=a.live, check_approval=check_approval, run_live=run_live,
                              env_path=ROOT / ".env", isatty=isatty, read_key=read_key, transport=transport)


if __name__ == "__main__":
    raise SystemExit(main())
