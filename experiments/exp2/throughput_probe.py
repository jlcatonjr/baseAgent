#!/usr/bin/env python3
"""X27: the throughput probe, as X32 designs it (EP4; rebuilt 25 November 2026; NOT run by its author).

What it is (X27; X32, the operator's ruling of 25 Nov from the PI's three requests of that day). The planning pilot's
own scheduler (`ac_sim_exp2.run_blocks`: whole blocks, every LLM cell with its plain twins, controls and rule arms, the
pilot's runs of `periods_per_run` periods, the same journal, decider, retry and backoff, and gate) at rising levels on
the probe's own seeds, each level held for a set time, to find the highest *clean* level.

THE RULES (fixed here before any run; X32):

  level -> workers and blocks: level W is W workers (runs at a time) with W / 4 blocks in flight. A block holds the
            configuration's 12 LLM cells, eight reasoning-off and four at medium; once its reasoning-off runs end only
            the four medium runs remain, so W / 4 blocks keep W runs busy (the PI's arithmetic: twelve blocks at 48).
            Every level is a multiple of 4, and W / 4 is within `llm.concurrency.max_blocks_in_flight` (12, X31).
  hold    = each stage try runs for `hold_s` seconds (20 minutes), the scheduler starting new work as runs end (a free
            worker takes the next queued arm; a closed block's place goes to the next block). At the end the stage stops
            as a full stop: the runs in flight stop at their next call and the open blocks are abandoned, which is the
            stage's end, not a failure. A try also ends early if its reservations would pass its allowance (below), or
            if its listed blocks run out; `ended_by` records which. (Vacuous in practice: a five-period LLM run
            outlasts a 20-minute hold, so "new work as runs end" is mostly the blocks' non-LLM arms.)
  inconclusive = a try its allowance ends before 0.9 x the hold (18 of 20 minutes) is inconclusive (the operator,
            25 Nov 2026): it is rerun once, on its own fresh blocks, at double the allowance, and the rerun's result
            decides. Both are recorded (`inconclusive`, `allowance_rerun`, `ended_by`). The hold is measured from the
            try's start to its stop (`held_s`), not to the end of the drain after the stop (`drain_s`: calls in
            flight, backoff waits, the blocks' non-LLM arms), so a drain cannot make an early end look conclusive.
  clean   = no run stopped by the provider, and no run resumed (X32: a run that needs any resume is not clean; the
            probe allows none, `retries=0`, so a run the provider stops is lost and counted), and FEWER than 1% of
            attempts were provider-caused retries (exactly 1% is not clean), at least one attempt, and the probe not
            halted (no served-provider change, reasoning breach, cost above its reservation, cap or fault; one that
            arrives after the try's own end, from a call still in flight, counts too: @security, X32 review). ("No
            run resumed" cannot fail under retries=0; it stands for a journal that shows a resume anyway.) A
            provider-caused retry is an attempt that follows, for the same decision, an error receipt of kind
            `exception` or `backend-unavailable` (a transport failure or an HTTP error from the provider, 429s
            included). Retries after other error receipts and re-asks after an unusable reply are counted and reported
            but are not provider-caused (the driver makes one request per decision, so a re-ask cannot happen).
  retest  = a stage try that is not clean is run once more (a second try, on its own fresh blocks). Clean on the
            retest, the stepping goes on; not clean twice, the stepping ends there. Every failing stage gets its one
            retest.
  level   = the highest stage clean on its first try or on its retest, every stage before it clean too. If the first
            stage fails twice no level is clean: the probe stops and reports (`no_clean_level`).
  bound   = for each setting, the proposed `seconds_per_call_bound` is the MAXIMUM seconds per successful call (from
            the decision's first request to its successful receipt, so retries and the waits before them are
            included) over every clean try at or below the level, reported with its n (`clean_only`); beside it the
            maximum over every try at or below the level, clean or not (`all_tries`). The operator may add a margin
            (X28). The bound is PROVISIONAL (early periods: medium period 1, reasoning-off about period 2): a 20-minute
            hold sees only the first part of a five-period run (about 140 medium calls of 3,000); `periods_reached`
            shows how far each setting got. The bound is re-derived from every period of the planning pilot's runs,
            and the larger value is set before the counts (a re-freeze item; the operator, 25 Nov 2026).
  run-level = the probe certifies per-attempt cleanliness; run-level cleanliness at the chosen level is the pilot's
            to show. For each setting the summary gives the decisions the clean tries observed, the rule-of-three
            upper bound on the per-decision stop rate (3 / n) and the share of full runs (3,000 decisions) it implies
            could be stopped: 1 - (1 - 3/n) ** 3000.
  mix     = the runs in flight by setting (time-weighted) are reported against the 8:4 target; the all-medium tail
            of a block, after its reasoning-off runs end, is the pilot's to measure.

Allowance (the spend bound of a time-held stage): a try's reservations may not pass `workers x allowance_per_worker`,
where the per-worker allowance is `hold_s` x the highest reservation rate of any setting at the measured seconds per
call (X19's record of the X22 pilot: 1.2 s at none, 6.4 at low, 8.6 at medium) x a margin of 2. At the measured speed
a stage never reaches it; a provider twice as fast would reach it near the end. The worst case is every stage tried
twice, each try inconclusive at its allowance and rerun at double it: 2 x (1 + 2) = 6 allowances a stage. A try
interrupted by a process stop is rerun from its start (below), and that rerun is not in the computed worst case: the
approved cap on X27's ledger, which every attempt reserves against, is what bounds a run that includes one.

Reported for each stage try: start, end, `ended_by`, the in-flight profiles (calls in flight from the journals, each
attempt from its request's `wall` to that plus its `latency_ms`, and runs in flight from each run journal's first to
last record, by setting), as the time-weighted mean, the share of the time at 0.9 x workers or more and the peak;
attempts; retries by cause (provider transport, of which HTTP 429 where the receipt names it; other errors; re-asks
after an unusable reply); the total backoff wait; runs started, completed, cut at the stage's end, stopped by the
provider and resumed, with the stop causes; seconds per successful call by setting, and by setting and period, as n,
p50, p95, p99 and max; prompt and completion tokens by setting and period.

429s are counted as transport errors: in endowment custody the mediation layer (`augment.manager`) records any backend
exception as `backend-unavailable` with only the exception's class, so a provider 429 cannot be told from another
transport failure; `http_429` counts only receipts that name the status. The clean rule does not depend on the split.
Cached tokens: the reply metadata carries none; every try (each retest and allowance rerun included) runs its own
fresh blocks and seeds, so no first prompts repeat across stages or tries for a provider's prompt cache to answer.

No validation wave (the earlier design's five-period wave): X32 does not ask for one, and a five-period medium run
takes about seven hours at 8.6 s a call, so a wave at the level would take most of a day; the stages already run the
pilot's own five-period runs.

Seeds: the blocks are numbered 1, 2, ... of the driver's `probe` seed namespace, which never meets the pilot's or the
confirmatory runs' (the plan also refuses a seed equal to a pilot or confirmatory block seed of blocks 1-1000, or below
1,000,000). Each stage has four slots of fresh blocks (its try, the try's allowance rerun, its retest and the retest's
allowance rerun), each 2 x its blocks in flight.

Spend control, as the X22, X10 and X15 runners (`_paid_pilot.py`), with the driver's PROBE_ITEM (X27), PROBE_APPROVAL
and PROBE_CAP_CEILING_USD. Without `--live` it prints the plan, its stages and worst case, and its sha256, and exits
WITHOUT reading any key; it aborts if the worst case exceeds the ceiling. `--live` runs inside the driver's
`probe_scope`: `llm_runner.require_verified` then calls `identity.require_probe_exp2` on every client build (the
terminal, the code identity, the namespace, the plan recomputed now and the X27 approval on origin/main with the PI's
D26, the operator's go, a cap within the ceiling, this plan's sha256 and its @security row), and the driver's `Run`
refuses any run that is not one of the plan's blocks on its `probe` seed. Every attempt reserves its cell's worst case
in X27's fixed ledger (`<main checkout>/tmp/exp2-probe/ledger.jsonl`, one Budget for every stage) through the probe's
gate (`ProbeGate`: the pilot's gate, with the stage's hold and allowance).

Resume: the same command again skips the stage tries already recorded (`stages.jsonl`). A try interrupted by a process
stop is run again from its start (a held stage cannot be resumed part-way); the interrupted try's folder is kept aside
and its calls stay in the ledger. A probe that halted is not resumed.

Usage:
  python experiments/exp2/throughput_probe.py                     # dry run: plan, worst case, sha256
  python experiments/exp2/throughput_probe.py --live              # only with the approval above
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SIM = ROOT / "Projects" / "AgenticCapital" / "experiment2" / "sim"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.exp2 import _paid_pilot as PP  # noqa: E402

LEDGER_DIR = "exp2-probe"
STAGES = (8, 16, 24, 32, 48)
HOLD_S = 1200                          # X32: each stage held 20 minutes
RUNS_PER_BLOCK_AT_MEDIUM = 4           # X32: blocks in flight = level / 4
BLOCKS_LISTED = 2                      # a stage lists 2 x its blocks in flight
MEASURED_S = {"none": 1.2, "low": 6.4, "medium": 8.6}   # X19's record of the X22 pilot (150 calls a setting)
ALLOWANCE_MARGIN = 2.0
MAX_RETRY_FRACTION = 0.01              # clean: provider-caused retries / attempts strictly below this
PROVIDER_KINDS = ("exception", "backend-unavailable")
HOLD = 0.9                             # the share of stage time with at least 0.9 x workers in flight
STAGE_TIME = "the stage held its time"
STAGE_ALLOWANCE = "the stage reached its allowance"
STAGE_ENDS = (STAGE_TIME, STAGE_ALLOWANCE)
SLOTS = ("1", "1x", "2", "2x")         # a stage's try, its allowance rerun, its retest, the retest's allowance rerun
RERUN_ALLOWANCE = 2.0                  # the operator (25 Nov): an inconclusive try is rerun at double the allowance
INCONCLUSIVE_BELOW = 0.9               # ... when its allowance ended it before 0.9 x the hold
MIX_TARGET = {"none": 8 / 12, "medium": 4 / 12}   # a block's LLM runs: eight reasoning-off to four at medium
BOUND_LABEL = "provisional (early periods: medium period 1, reasoning-off about period 2)"
REFREEZE = ("the bound is re-derived from every period of the planning pilot's runs, and the larger value is set "
            "before the counts (a re-freeze item; the operator, 25 Nov 2026)")
RULES = dict(
    level="W workers with W/4 blocks in flight (whole blocks: 8 reasoning-off LLM runs to 4 at medium)",
    hold="each stage try held hold_s seconds, new work started as runs end; then a full stop ends the try",
    clean="no run stopped by the provider; no run resumed; fewer than 1% of attempts provider-caused retries (after "
          "an error receipt of kind exception or backend-unavailable); at least one attempt; not halted (a halt "
          "record, a stop reason or a breach in the try counts, even after the try's own end)",
    retest="a try that is not clean is run once more, on fresh blocks; clean on the retest, the stepping goes on; "
           "unclean twice ends it",
    inconclusive="a try that its allowance ends before 0.9 x the hold is inconclusive: it is rerun once, on fresh "
                 "blocks, at double the allowance, and the rerun's result decides",
    level_rule="the highest stage clean on its first try or its retest; the first stage unclean twice: no clean level",
    bound="per setting, the maximum seconds per successful call (retries and waits included) over every clean try at "
          "or below the level, with its n; beside it the maximum over every try at or below the level, clean or not",
    bound_label=BOUND_LABEL,
    refreeze=REFREEZE,
    run_level="the probe certifies per-attempt cleanliness; run-level cleanliness at the chosen level is the pilot's "
              "to show (the rule-of-three bound on the per-decision stop rate, and the share of full runs it implies, "
              "are reported)",
    vacuous_resume="'no run resumed' cannot fail under retries=0: the probe resumes no run, so a run the provider "
                   "stops is counted as stopped instead; the rule stands for a journal that shows a resume anyway",
    vacuous_refill="'new work started as runs end' rarely triggers for LLM runs: a five-period LLM run outlasts a "
                   "20-minute hold, so the refills are mostly the blocks' non-LLM arms",
    mix="the runs in flight by setting are reported against the 8:4 target; the all-medium tail of a block (after its "
        "reasoning-off runs end) is the pilot's to measure",
    note_429="429s are counted as transport errors (the mediation layer keeps only the exception's class); http_429 "
             "counts only receipts that name the status; the clean rule does not depend on the split",
    note_cache="the reply metadata carries no cached-token count; every try runs its own fresh blocks, so no first "
               "prompts repeat across stages or tries",
    note_periods="a 20-minute hold sees only the first part of a five-period run; the bound covers the early periods")
Refused = PP.Refused
_S = None


def driver():
    """The Experiment 2 driver, imported once as `ac_sim_exp2` (importing it binds the production layer)."""
    global _S
    if _S is None:
        if str(SIM) not in sys.path:
            sys.path.insert(0, str(SIM))
        import ac_sim_exp2 as S  # noqa: E402
        _S = S
    return _S


def _foreign_seeds(S) -> set:
    return {S.block_seed(b, ns) for ns in ("confirmatory", "pilot") for b in range(1, 1001)}


def blocks_in_flight(level: int) -> int:
    """X32: level / 4 (four medium runs to a block)."""
    if level % RUNS_PER_BLOCK_AT_MEDIUM:
        raise ValueError(f"a level must be a multiple of {RUNS_PER_BLOCK_AT_MEDIUM}, not {level}")
    return level // RUNS_PER_BLOCK_AT_MEDIUM


# ---------------------------------------------------------------------------------------------- the plan
def plan(stages=STAGES, hold_s=HOLD_S, periods=None, allowance_per_worker=None, code_sha256=None) -> dict:
    """The probe's plan and its worst case. `periods`: the runs' periods (default `periods_per_run`, as the pilot).
    `allowance_per_worker`: USD a worker a try (default: the docstring's formula). `code_sha256`: the code identity's
    hash when the caller has just recomputed it (identity.require_probe_exp2 has)."""
    S = driver()
    stages = [int(w) for w in stages]
    if not stages or stages != sorted(set(stages)):
        raise ValueError("stages must be distinct levels in rising order")
    cfg = S.CFG
    periods = cfg["periods_per_run"] if periods is None else periods
    if not (isinstance(periods, int) and not isinstance(periods, bool) and 1 <= periods <= cfg["periods_per_run"]):
        raise ValueError(f"periods must be from 1 to {cfg['periods_per_run']}")
    if not (isinstance(hold_s, (int, float)) and not isinstance(hold_s, bool) and 0 < hold_s <= 4 * 3600):
        raise ValueError("hold_s must be a positive number of seconds, at most four hours")
    world = S.PILOT_WORLD
    w = cfg["worlds"][world]
    calls_per_full_run = (len(w["values"]) + len(w["costs"])) * cfg["quote_turns_per_period"] * cfg["periods_per_run"]
    all_settings, profiles, per_call = S._cell_pricing(world)
    cells = S.cells()
    cell_settings = {c: all_settings[c] for c in cells}
    used = sorted(set(cell_settings.values()))
    rate = {s: max(per_call[c] for c in cells if cell_settings[c] == s) / MEASURED_S[s] for s in used}
    per_worker = hold_s * max(rate.values()) * ALLOWANCE_MARGIN if allowance_per_worker is None \
        else float(allowance_per_worker)
    if not (math.isfinite(per_worker) and per_worker > 0):
        raise ValueError("allowance_per_worker must be a positive number of USD")
    foreign = _foreign_seeds(S)
    out_stages, nxt = [], 1
    for W in stages:
        bif = blocks_in_flight(W)
        S.check_concurrency(W, bif)                               # within max_workers and max_blocks_in_flight
        slots = {}
        for slot in SLOTS:                                        # fresh blocks for every try and every rerun
            slots[slot] = list(range(nxt, nxt + BLOCKS_LISTED * bif))
            nxt += BLOCKS_LISTED * bif
        for b in (b for bl in slots.values() for b in bl):
            sd = S.block_seed(b, "probe")
            if sd in foreign or sd < 10 ** 6:
                raise ValueError(f"block {b}: seed {sd} is not the probe's own")
        out_stages.append(dict(workers=W, blocks_in_flight=bif, slots=slots, allowance_usd=W * per_worker,
                               rerun_allowance_usd=RERUN_ALLOWANCE * W * per_worker))
    body = dict(item=S.PROBE_ITEM, namespace="probe", config_sha256=S._sha_file(S.CONFIG_PATH),
                code_sha256=code_sha256 or S.ID._canon_sha(S.compose_identity()), gate_sources=PP.gate_sources(),
                probe_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
                cap_ceiling_usd=S.PROBE_CAP_CEILING_USD, draft=cfg.get("draft"),
                pending_decisions=cfg.get("pending_decisions"), world=world, periods=periods, hold_s=hold_s,
                cells=cells, cell_settings=cell_settings, profiles={s: profiles[s] for s in used},
                per_call_worst_case_usd=per_call, measured_s=MEASURED_S, allowance_margin=ALLOWANCE_MARGIN,
                allowance_per_worker_usd=per_worker, required_arms=S.required_arms(),
                infra_retries=cfg["llm"]["infra_retries"], retries=0, max_retry_fraction=MAX_RETRY_FRACTION,
                provider_kinds=list(PROVIDER_KINDS), rules=RULES, retry_backoff=cfg["llm"].get("retry_backoff"),
                concurrency_bounds=list(S.concurrency_bounds()), stages=out_stages,
                blocks=sorted({b for s in out_stages for bl in s["slots"].values() for b in bl}),
                calls_per_full_run=calls_per_full_run, inconclusive_below=INCONCLUSIVE_BELOW,
                bound_label=BOUND_LABEL,
                args=dict(stages=stages, hold_s=hold_s, periods=periods, allowance_per_worker=allowance_per_worker),
                ledger_dir=LEDGER_DIR,
                approval=S.PROBE_APPROVAL)
    # the worst case: each stage tried twice, and each try inconclusive at its allowance and rerun at double it
    per_stage = {str(s["workers"]): 2 * (s["allowance_usd"] + s["rerun_allowance_usd"]) for s in out_stages}
    total = sum(per_stage.values())
    return dict(body, stage_allowance_usd={str(s["workers"]): s["allowance_usd"] for s in out_stages},
                stage_worst_case_usd=per_stage, total_worst_case_usd=total, worst_case_with_retries_usd=total,
                plan_sha256=PP.plan_sha256(body))


# ---------------------------------------------------------------------------------------------- the analysis (pure)
def _is_429(err: dict) -> bool:
    text = f"{err.get('detail') or ''} {err.get('cause') or ''}"
    return err.get("kind") == "rate-limited" or re.search(r"\b(HTTP )?429\b", text) is not None


def attempts(records) -> list:
    """Each attempt of one run journal, in order: oid, rid, period, session, start (`wall`), end (start plus
    `latency_ms`, None without a receipt), and its receipt (`ok`, `err`, `meta`)."""
    session, out, by_rid = 0, [], {}
    for r in records:
        j = r.get("j")
        if j == "session":
            session += 1
        elif j == "req":
            a = dict(oid=r["oid"], rid=r["rid"], period=(r.get("ctx") or {}).get("p"), session=session,
                     start=r["wall"], end=None, ok=None, err=None, meta=None)
            out.append(a)
            by_rid[r["rid"]] = a
        elif j == "recv" and r.get("rid") in by_rid:
            a = by_rid[r["rid"]]
            a["end"] = a["start"] + r.get("latency_ms", 0) / 1000.0
            a["ok"] = "reply" in r
            a["err"] = r.get("err") if isinstance(r.get("err"), dict) else None
            a["meta"] = r.get("meta") if isinstance(r.get("meta"), dict) else None
    return out


def resumes(records) -> int:
    """The journal's resume sessions (journal.resume_from_journal writes one per resumption)."""
    return sum(r.get("j") == "session" and r.get("kind") == "resume" for r in records)


def provider_stopped(atts, tries: int) -> bool:
    """Whether the run was stopped by the provider: its last decision has `tries` attempts (1 + infra_retries), every
    one an error receipt of a provider kind, and no success."""
    if not atts:
        return False
    last = [a for a in atts if a["oid"] == atts[-1]["oid"]]
    return (len(last) >= tries and not any(a["ok"] for a in last)
            and all(a["err"] is not None and a["err"].get("kind") in PROVIDER_KINDS for a in last))


def retry_causes(atts) -> dict:
    """Attempts, and each retry by the cause of the attempt before it for the same decision: `provider` (an error of
    kind exception or backend-unavailable; `http_429` counts those that name the status), `other` (any other error
    receipt), `reask_after_unusable` (after a received reply) and `unknown` (after an attempt with no receipt). Also the
    total backoff wait: each retry's start minus the previous attempt's end, in the same session."""
    c = dict(attempts=len(atts), retries=0, provider=0, http_429=0, other=0, reask_after_unusable=0, unknown=0,
             backoff_wait_s=0.0)
    last = {}
    for a in atts:
        prev = last.get(a["oid"])
        if prev is not None:
            c["retries"] += 1
            if prev["ok"]:
                c["reask_after_unusable"] += 1
            elif prev["err"] is None:
                c["unknown"] += 1
            elif prev["err"].get("kind") in PROVIDER_KINDS:
                c["provider"] += 1
                c["http_429"] += _is_429(prev["err"])
            else:
                c["other"] += 1
            if prev["end"] is not None and prev["session"] == a["session"]:
                c["backoff_wait_s"] += max(0.0, a["start"] - prev["end"])
        last[a["oid"]] = a
    return c


def call_seconds(atts) -> list:
    """(period, seconds, prompt_tokens, completion_tokens) of each successful call: from the decision's first request
    to its successful receipt, retries and waits included. A decision whose first request and success fall in
    different sessions (a process stop and resume) is left out."""
    first, out = {}, []
    for a in atts:
        first.setdefault(a["oid"], a)
        if a["ok"]:
            f = first[a["oid"]]
            if f["session"] == a["session"]:
                m = a["meta"] or {}
                out.append((f["period"], a["end"] - f["start"], m.get("prompt_tokens"), m.get("completion_tokens")))
    return out


def inflight(intervals, workers: int) -> dict:
    """In flight over the window from the first start to the last end: the time-weighted mean, the share of the time
    with at least HOLD x workers in flight, and the peak."""
    iv = [(s, e) for s, e in intervals if s is not None and e is not None and e >= s]
    if not iv:
        return dict(window_s=0.0, mean=None, share_at_hold=None, peak=0)
    ev = sorted([(s, 1) for s, _ in iv] + [(e, -1) for _, e in iv], key=lambda x: (x[0], x[1]))
    t0, t1 = ev[0][0], ev[-1][0]
    n = peak = 0
    area = held = 0.0
    prev = t0
    for t, d in ev:
        area += n * (t - prev)
        if n >= HOLD * workers:
            held += t - prev
        n += d
        peak = max(peak, n)
        prev = t
    span = t1 - t0
    return dict(window_s=span, mean=area / span if span > 0 else None,
                share_at_hold=held / span if span > 0 else None, peak=peak)


def nearest_rank(xs, q: float):
    xs = sorted(xs)
    return xs[max(0, math.ceil(q * len(xs)) - 1)] if xs else None


def dist(xs) -> dict:
    xs = [x for x in xs if isinstance(x, (int, float))]
    return dict(n=len(xs), p50=nearest_rank(xs, 0.50), p95=nearest_rank(xs, 0.95), p99=nearest_rank(xs, 0.99),
                max=max(xs) if xs else None)


def is_clean(st: dict) -> bool:
    """The clean rule (the docstring's)."""
    return (not st["halted"] and st["runs_stopped_provider"] == 0 and st["runs_resumed"] == 0 and st["attempts"] > 0
            and st["retries_by_cause"]["provider"] < MAX_RETRY_FRACTION * st["attempts"])


def analyze(workers: int, runs, cell_settings: dict, tries: int, halted=None, completed=0, started=None, ended=None,
            ended_by=None, stopped_at=None) -> dict:
    """One stage try. `runs`: [(label, journal records)] for every LLM run that started; `tries`: 1 + infra_retries.
    `held_s` runs from `started` to the try's stop (`stopped_at`, the gate's first full stop), not to `ended` (when the
    pool joined): the drain after the stop (calls in flight, the blocks' non-LLM arms, which never ask the gate) is
    reported apart as `drain_s`, so it cannot make an early allowance end look conclusive."""
    causes = dict(attempts=0, retries=0, provider=0, http_429=0, other=0, reask_after_unusable=0, unknown=0,
                  backoff_wait_s=0.0)
    secs, toks, ivs, run_iv, n_by, stopped, resumed, decisions = {}, {}, [], {}, {}, [], 0, {}
    for label, recs in runs:
        st = cell_settings[label]
        n_by[st] = n_by.get(st, 0) + 1
        atts = attempts(recs)
        decisions[st] = decisions.get(st, 0) + len({a["oid"] for a in atts})
        for k, v in retry_causes(atts).items():
            causes[k] += v
        ivs.extend((a["start"], a["end"]) for a in atts)
        walls = [r["wall"] for r in recs if isinstance(r.get("wall"), (int, float))] + \
                [a["end"] for a in atts if a["end"] is not None]
        if walls:
            run_iv.setdefault(st, []).append((min(walls), max(walls)))
        if provider_stopped(atts, tries):
            stopped.append(label)
        resumed += resumes(recs) > 0
        for period, s, pt, ct in call_seconds(atts):
            secs.setdefault(st, {}).setdefault(period, []).append(s)
            tk = toks.setdefault(st, {}).setdefault(period, ([], []))
            tk[0].append(pt)
            tk[1].append(ct)
    every_run = [iv for xs in run_iv.values() for iv in xs]
    end = stopped_at if stopped_at is not None else ended
    rec = dict(workers=workers, started=started, stopped_at=stopped_at, ended=ended, ended_by=ended_by,
               held_s=(end - started) if started is not None and end is not None else None,
               drain_s=(ended - stopped_at) if stopped_at is not None and ended is not None else None,
               halted=halted, runs_started=len(runs),
               runs_by_setting=n_by, runs_completed=completed, runs_stopped_provider=len(stopped),
               stopped_runs=sorted(stopped), runs_resumed=resumed, attempts=causes.pop("attempts"),
               retries_by_cause=causes, inflight=inflight(ivs, workers),
               runs_inflight=dict(inflight(every_run, workers),
                                  by_setting={s: inflight(xs, workers)["mean"] for s, xs in sorted(run_iv.items())}))
    rec["provider_retry_fraction"] = rec["retries_by_cause"]["provider"] / rec["attempts"] if rec["attempts"] else None
    rec["seconds_per_call"] = {s: dict(dist([x for xs in by_p.values() for x in xs]),
                                       by_period={str(p): dist(xs) for p, xs in sorted(by_p.items())})
                               for s, by_p in sorted(secs.items())}
    rec["tokens"] = {s: {str(p): dict(prompt=dist(pt), completion=dist(ct)) for p, (pt, ct) in sorted(by_p.items())}
                     for s, by_p in sorted(toks.items())}
    rec["decisions_by_setting"] = decisions
    rec["stopped_by_setting"] = {s: sum(cell_settings[lab] == s for lab in stopped) for s in sorted(decisions)}
    rec["periods_reached"] = {s: 1 + max(int(p) for p in by_p) for s, by_p in sorted(secs.items())
                              if any(p is not None for p in by_p)}
    means = rec["runs_inflight"]["by_setting"]
    tot = sum(v for v in means.values() if v) or None
    rec["mix_in_flight"] = dict(target=MIX_TARGET, observed={s: (v / tot if tot and v else None)
                                                             for s, v in sorted(means.items())})
    rec["clean"] = is_clean(rec)
    return rec


# ------------------------------------------------------------------------------------------ the stepping rule (pure)
def next_try(records: list, stages) -> tuple | None:
    """The next (level, try) under the docstring's retest rule, given the stage tries recorded so far in order; None
    when the stepping is over."""
    for W in stages:
        tries = [r for r in records if r["workers"] == W]
        if not tries:
            return (W, 1)
        if tries[-1]["clean"]:
            continue
        if len(tries) == 1:
            return (W, 2)
        return None
    return None


def highest_clean(records: list, stages):
    """The level: the highest stage clean on its first try or its retest, every stage before it clean too; None when
    the first stage is unclean twice."""
    best = None
    for W in stages:
        tries = [r for r in records if r["workers"] == W]
        if not any(t["clean"] for t in tries[:2]):
            break
        best = W
    return best


def _max_over(records, level, keep) -> dict:
    out = {}
    for r in records:
        if level is None or r["workers"] > level or not keep(r):
            continue
        for s, d in r["seconds_per_call"].items():
            o = out.setdefault(s, dict(max=None, n=0, at=None))
            o["n"] += d["n"]
            if d["max"] is not None and (o["max"] is None or d["max"] > o["max"]):
                o["max"], o["at"] = d["max"], dict(workers=r["workers"], attempt=r["try"], slot=r.get("slot"))
    return out


def propose_bounds(records: list, level) -> dict:
    """Per setting, labelled provisional: the proposed bound, the maximum seconds per successful call over the clean
    decisive tries at or below `level` (`clean_only`, with its n and where), and beside it the maximum over every try at
    or below `level`, clean or not, inconclusive ones included (`all_tries`)."""
    clean = _max_over(records, level, lambda r: r["clean"] and not r.get("inconclusive"))
    every = _max_over(records, level, lambda r: True)
    return {s: dict(proposed=(clean.get(s) or {}).get("max"), label=BOUND_LABEL, clean_only=clean.get(s),
                    all_tries=every.get(s)) for s in sorted(set(clean) | set(every))}


def run_level_bound(records: list, level, calls_per_full_run: int) -> dict:
    """Per setting, over the clean decisive tries at or below `level`: the decisions observed, the provider stops among
    them (none, in a clean try), the rule-of-three upper bound on the per-decision stop rate (3 / n with no stop seen;
    the stops / n otherwise) and the share of full runs (`calls_per_full_run` decisions) it implies would be stopped:
    1 - (1 - p) ** calls_per_full_run."""
    n, k = {}, {}
    for r in records:
        if level is None or r["workers"] > level or not r["clean"] or r.get("inconclusive"):
            continue
        for s, v in (r.get("decisions_by_setting") or {}).items():
            n[s] = n.get(s, 0) + v
            k[s] = k.get(s, 0) + (r.get("stopped_by_setting") or {}).get(s, 0)
    out = {}
    for s in sorted(n):
        p = (3.0 / n[s] if k[s] == 0 else k[s] / n[s]) if n[s] else None
        out[s] = dict(decisions=n[s], stops=k[s], per_decision_upper=p,
                      full_runs_stopped_upper=(1 - (1 - p) ** calls_per_full_run) if p is not None else None)
    return out


# ---------------------------------------------------------------------------------------------- the gate and the run
def _gate_class():
    S = driver()

    class ProbeGate(S.PilotGate):
        """The pilot's gate (pricing per cell, reservation of every attempt, settlement, served provider, reasoning
        contract, cost above reservation, cap) on X27's ledger, its records named for the probe; and the stage's end:
        at `stage_end` (the scheduler wakes for it through `deadline_left`), or before a reservation that would pass
        the try's `allowance`, a full stop whose cause is STAGE_TIME or STAGE_ALLOWANCE."""
        RESERVE_KEY, LEDGER_KEY, CAP_STOP = "probe_reserve", "probe_ledger", "the probe's approved cap"

        def __init__(self, p, cap, budget, hold_s, allowance):
            super().__init__(p, cap, budget=budget)
            self.started = time.time()
            self.stage_end = self.started + hold_s
            self.allowance, self.reserved = float(allowance), 0.0
            self.stopped_at = None                            # the first full stop's time: where the hold ends

        def full_stop(self, why, own_set=False):
            with self.lock:
                if self.stopped_at is None:
                    self.stopped_at = time.time()
            super().full_stop(why, own_set)

        def check_deadline(self, waiting=False):
            if time.time() >= self.stage_end:
                self.full_stop(STAGE_TIME)
            super().check_deadline(waiting)

        def deadline_left(self):
            mine = self.stage_end - time.time()
            other = super().deadline_left()
            return mine if other is None else min(mine, other)

        def _reserve(self, run, rid, wc):
            with self.lock:
                if self.reserved + wc > self.allowance:
                    self.full_stop(STAGE_ALLOWANCE)
                    return None
                self.reserved += wc
            return super()._reserve(run, rid, wc)
    return ProbeGate


def probe_gate(p: dict, cap: float, budget=None, stage=None, allowance=None):
    """A stage try's gate; `budget` is the one X27 Budget every try shares (made here when not given); `allowance`
    defaults to the stage's."""
    st = stage or p["stages"][0]
    b = budget or PP.Budget(cap, PP.ledger_path(LEDGER_DIR))
    return _gate_class()(p, cap, b, p["hold_s"], st["allowance_usd"] if allowance is None else allowance)


def _read(path: pathlib.Path) -> list:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.is_file() else []


def _append(path: pathlib.Path, rec: dict) -> None:
    with open(path, "a") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")


def hidden_halt(gate, runs) -> str | None:
    """@security (X32 review, must 1): a stop the stage's own end would hide. A served-provider change, a reasoning
    breach or a cost above its reservation that arrives after STAGE_TIME or STAGE_ALLOWANCE leaves `final` at the
    stage's end, but it still records a reason or a breach in the gate and a halt record in its run's journal. Any of
    them is a halt."""
    reasons = list((getattr(gate, "reasons", None) or {}).values()) + list(getattr(gate, "breaches", None) or [])
    if reasons:
        return f"after the try's end: {reasons[0]}"
    for _label, recs in runs:
        for r in recs:
            if r.get("j") == "halt":
                return f"after the try's end: {r.get('reason') or r.get('kind') or 'a halt record'}"
    return None


def run_stage(p, stage, slot, llm_client_for, gate, jd: pathlib.Path) -> dict:
    """One stage try (`slot`: '1' or '2', or its allowance rerun '1x' or '2x', each with its own fresh blocks): the
    driver's `run_blocks`, `workers` at a time, `blocks_in_flight` open, no resumes, held by `gate` (its time and
    allowance). A try folder left by an interrupted earlier invocation is set aside first. Returns the analysis."""
    S = driver()
    from baseagent.production import journal as J
    W, d = stage["workers"], jd / f"stage-{stage['workers']}-try{slot}"
    if d.exists():
        n = 1
        while (jd / f"{d.name}.interrupted-{n}").exists():
            n += 1
        d.rename(jd / f"{d.name}.interrupted-{n}")
    d.mkdir(parents=True)
    out = S.run_blocks(stage["slots"][slot], llm_client_for, str(d), namespace="probe", periods=p["periods"],
                       retries=0, world=p["world"], gate=gate,
                       run_extra=dict(plan_sha256=p["plan_sha256"], stage=W, probe_try=slot),
                       workers=W, blocks_in_flight=stage["blocks_in_flight"])
    ended = time.time()
    final = gate.final
    ended_by = final if final in STAGE_ENDS else ("halted" if gate.halted else "blocks")
    runs = []
    for f in sorted(d.glob("block-*/*.jsonl")):
        if f.stem in p["cell_settings"]:
            runs.append((f.stem, J.scan_journal(str(f))[0]))
    completed = sum(r is not None for b in out["results"].values() for lab, r in b.items() if lab in p["cell_settings"])
    halted = gate.halted if gate.halted and final not in STAGE_ENDS else hidden_halt(gate, runs)
    rec = analyze(W, runs, p["cell_settings"], 1 + p["infra_retries"], halted=halted, completed=completed,
                  started=gate.started, ended=ended, ended_by=ended_by, stopped_at=gate.stopped_at)
    return dict(rec, blocks_in_flight=stage["blocks_in_flight"], allowance_usd=gate.allowance,
                reserved_usd=gate.reserved, block_status=out["status"],
                blocks=sorted(int(x.name.split("-", 1)[1]) for x in d.glob("block-*")))   # the blocks it opened


def is_inconclusive(st: dict, hold_s: float) -> bool:
    """The operator's ruling (25 Nov): a try its allowance ended before INCONCLUSIVE_BELOW x the hold."""
    return (st["ended_by"] == STAGE_ALLOWANCE and st["held_s"] is not None
            and st["held_s"] < INCONCLUSIVE_BELOW * hold_s)


def run_probe(p, llm_client_for, cap, jd: pathlib.Path, budget=None) -> dict:
    """The stepping under the docstring's rules (the tries already recorded in `stages.jsonl` skipped), each try with a
    fresh gate on the one Budget. An inconclusive try (its allowance ended it before 0.9 x the hold) is recorded and
    rerun once at double the allowance on its own fresh blocks; the rerun decides. A halt (not a stage's end; a stop
    hidden behind one included) is recorded in `halt.json` and the probe is not resumed; an interrupt or a fault
    propagates and writes no `halt.json`, so the same command reruns the interrupted try."""
    jd.mkdir(parents=True, exist_ok=True)
    if (jd / "halt.json").is_file():
        raise Refused(f"REFUSED: this probe halted ({json.loads((jd / 'halt.json').read_text())['cause']}); it is "
                      "not resumed")
    budget = budget or PP.Budget(cap, PP.ledger_path(LEDGER_DIR))
    levels = [s["workers"] for s in p["stages"]]
    by_w = {s["workers"]: s for s in p["stages"]}
    records = [r for r in _read(jd / "stages.jsonl") if r.get("plan_sha256") == p["plan_sha256"]]
    halted = None
    while halted is None:
        decisive = [r for r in records if not r.get("inconclusive")]
        nt = next_try(decisive, levels)
        if nt is None:
            break
        W, k = nt
        rerun = any(r["workers"] == W and r["try"] == k and r.get("inconclusive") for r in records)
        slot = f"{k}x" if rerun else str(k)
        stage = by_w[W]
        gate = probe_gate(p, cap, budget, stage, allowance=stage["rerun_allowance_usd"] if rerun else None)
        st = dict(run_stage(p, stage, slot, llm_client_for, gate, jd), plan_sha256=p["plan_sha256"], slot=slot,
                  allowance_rerun=rerun)
        st["try"] = k
        st["inconclusive"] = (not rerun) and is_inconclusive(st, p["hold_s"])
        if rerun:
            st["inconclusive_again"] = is_inconclusive(st, p["hold_s"])   # recorded; the rerun decides all the same
        records.append(st)
        if st["halted"]:
            halted = st["halted"]
            (jd / "halt.json").write_text(json.dumps(dict(cause=halted)) + "\n")
        else:
            _append(jd / "stages.jsonl", st)
    decisive = [r for r in records if not r.get("inconclusive")]
    level = highest_clean(decisive, levels) if halted is None else None
    reached = {}
    for r in records:
        for s, n in (r.get("periods_reached") or {}).items():
            reached[s] = max(reached.get(s, 0), n)
    summary = dict(item=p["item"], plan_sha256=p["plan_sha256"], stages=records, halted=halted, level=level,
                   no_clean_level=(halted is None and level is None),
                   blocks_in_flight_at_level=blocks_in_flight(level) if level else None,
                   proposed_seconds_per_call_bound=propose_bounds(records, level), bound_label=BOUND_LABEL,
                   periods_reached=reached, refreeze=REFREEZE,
                   run_level=dict(note=RULES["run_level"],
                                  by_setting=run_level_bound(records, level, p["calls_per_full_run"])),
                   rules=RULES)
    (jd / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    return summary


# ---------------------------------------------------------------------------------------------- the live gates
def check_approval(p: dict) -> dict:
    """The gate before any key is read, as the pilot's command line runs it: inside the probe's scope,
    identity.require_probe_exp2 (the terminal, the code identity, the plan recomputed now, the X27 approval)."""
    S = driver()
    with S.probe_scope(p):
        try:
            return S.ID.require_probe_exp2(S)["approval"]
        except RuntimeError as e:
            raise Refused(f"REFUSED: {e}") from None


def run_live(p: dict, approval: dict, key: str, transport=None, journal_dir=None) -> dict:
    """The probe's live run, inside its scope: the gate again, then the stepping; each run's client a production
    client from the plan's own profiles (the driver's `_llm_cell_factory`, whose every build re-runs
    require_probe_exp2)."""
    S = driver()
    jd = journal_dir or PP.common_root() / "tmp" / LEDGER_DIR / "journals" / p["plan_sha256"][:12]
    with S.probe_scope(p):
        rec = S.ID.require_probe_exp2(S)
        return run_probe(p, S._llm_cell_factory(p, key), rec["approval"]["spend_cap_usd"], pathlib.Path(jd))


def proposed_ceiling(worst: float) -> float:
    """The worst case plus about 10%, rounded up to $5 (the operator sets the ceiling, X28)."""
    return 5.0 * math.ceil(worst * 1.1 / 5.0)


def main(argv=None, *, isatty=None, read_key=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--stages", default=",".join(map(str, STAGES)), help="levels, rising (default %(default)s)")
    ap.add_argument("--live", action="store_true")
    a = ap.parse_args(argv)
    p = plan([int(x) for x in a.stages.split(",") if x.strip()])
    S = driver()
    n_by = {}
    for c in p["cells"]:
        n_by[p["cell_settings"][c]] = n_by.get(p["cell_settings"][c], 0) + 1
    print(f"X27 throughput probe (X32): whole blocks of {len(p['required_arms'])} arms, {len(p['cells'])} LLM cells "
          f"{n_by}; runs of {p['periods']} periods; each stage try held {p['hold_s'] / 60:.0f} min; allowance "
          f"${p['allowance_per_worker_usd']:.4f} a worker a try")
    for st in p["stages"]:
        print(f"  level {st['workers']:3}: {st['workers']:3} workers, {st['blocks_in_flight']:2} blocks in flight, "
              f"{len(st['slots']['1']):2} fresh blocks a try, allowance ${st['allowance_usd']:.2f} a try "
              f"(${st['rerun_allowance_usd']:.2f} an allowance rerun), at most "
              f"${p['stage_worst_case_usd'][str(st['workers'])]:.2f}")
    worst = p["total_worst_case_usd"]
    print(f"worst case ${worst:.2f} (each stage tried twice, each try inconclusive and rerun at double its allowance); "
          f"ceiling ${S.PROBE_CAP_CEILING_USD:.2f}; proposed from this dry run ${proposed_ceiling(worst):.2f}")
    print(f"draft={p['draft']}, pending_decisions={p['pending_decisions']}")
    return PP.dry_run_or_live(p, cap=S.PROBE_CAP_CEILING_USD, live=a.live, check_approval=check_approval,
                              run_live=run_live, env_path=ROOT / ".env", isatty=isatty, read_key=read_key)


if __name__ == "__main__":
    raise SystemExit(main())
