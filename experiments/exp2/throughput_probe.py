#!/usr/bin/env python3
"""X27: the throughput probe (EP4; built 25 November 2026; revised the same day after the reviews; NOT run by its author).

What it is (X27, the operator's decision under X28, the PI agreeing, 24 Nov 2026; the design rulings of 25 Nov). Short
market runs of Experiment 2's driver (`ac_sim_exp2.run_one`: the same `Run`, journal, decider, retry and backoff, and
gate as the planning pilot), at rising worker counts, on the probe's own seeds, to find the highest *clean* level, then
one wave of full five-period runs at the chosen level to measure the seconds-per-call bounds.

THE RULES (fixed here before any run):

  clean   = no run stopped by a provider error, and FEWER than 1% of attempts were provider-caused retries (exactly 1%
            is not clean); every planned run of the stage finished, and the probe was not halted (no served-provider
            change, reasoning breach, cost above its reservation or cap hit). A provider-caused retry is an attempt
            that follows, for the same decision, an error receipt of kind `exception` or `backend-unavailable` (a
            transport failure or an HTTP error from the provider, 429s included). Retries after any other error
            receipt (the mediation layer's own refusals, an invalid usage record) and re-asks after an unusable reply
            are counted and reported but are not provider-caused. (The driver makes one request per decision, so a
            re-ask after an unusable reply cannot happen; the count is there to show it.)
  repeat  = the FIRST stage that is not clean is run once more, as a second try on the same seeds. If the second try
            is clean, the stepping goes on; the next stage that is not clean ends it (no second repeat). If the
            second try is not clean, the stepping ends there. Both tries are recorded.
  level   = the highest stage that was clean outright or clean on its repeat (the stages before it all being clean,
            outright or on the repeat). None if the first stage is not clean on either try.
  bound   = for each setting, the proposed `seconds_per_call_bound` is the MAXIMUM seconds per successful call
            (from the decision's first request to its successful receipt, so retries and the waits before them are
            included) over (a) every clean try of every stage at or below the chosen level and (b) the five-period
            validation wave; each maximum is reported with its n. The operator may add a margin (X28).

Stages (default 8, 16, 24, 32, 48 workers, each within `llm.concurrency.max_workers`): each runs `2 x workers` one-
period runs through a pool of `workers` that refills as each run ends, so the stage holds about `workers` runs in
flight until the last `workers` runs drain. Each stage records its start and end, and its in-flight profile measured
from the journals (each attempt is in flight from its request's `wall` to that plus its `latency_ms`): the time-weighted
mean of calls in flight and the share of the stage's time at 0.9 x workers or more; and the same for runs in flight
(each run's start and end, from its outcome record), which shows the pool held its level whatever the calls' latency.

Cells: the configuration's 12 cells, as a real block has them, in the order LC-0, LU-0, LC-0-M, LC-R, LU-R, LU-0-M,
LC-N, LU-N, LC-R-M, LC-V, LU-V, LU-R-M, assigned to runs in turn (run i takes cell i mod 12): every three consecutive
runs are two reasoning-off and one medium, 8 to 4 per 12, as in a block. Each setting is reported apart.

Validation wave: after the stepping, one wave of `level` five-period runs (`periods_per_run`) at `level` workers, on
seeds of its own (blocks 1001 on). Its level is `--level`: `auto` (the default) is the stepping's level; a number lowers
it (the operator's choice, X27: lowered, never raised; a number above the stepping's level is refused at run time).
`--level` is part of the plan, so a lowered level is another plan with its own hash and approval. The stepping's results
are keyed by the stepping's own hash (`steps_sha256`, which `--level` does not change), so a lowered-level plan reuses
them and runs only its wave. The worst case of `auto` is priced at the largest stage.

Reported for each stage try and for the wave: start, end and the in-flight profile; attempts; retries by cause
(provider transport, of which HTTP 429 where the receipt names it; other errors; re-asks after an unusable reply); the
total backoff wait (the gaps between a failed attempt's end and the next attempt for the same decision); stopped runs
and their causes; seconds per successful call by setting, and by setting and period, as n, p50, p95, p99 and max; prompt
and completion tokens by setting and period. The pilot's `blocks_in_flight` for a stage is ceil(workers / 12) (the
configuration's LLM cells): approximate, since a pilot block also queues its plain twins, controls and rule arms, which
take a worker briefly but make no call.

429s are counted as transport errors: in endowment custody the mediation layer (`augment.manager`) records any backend
exception as `backend-unavailable` with only the exception's class, so a provider 429 cannot be told from another
transport failure; `http_429` counts only receipts that name the status. The clean rule does not depend on the split.
Cached tokens: the reply metadata carries none, so they are not reported; runs of the same seed and cell in different
stages send the same first prompts, which a provider's prompt cache may answer faster.

Seeds: stepping run i is block i + 1, and wave run i block 1001 + i, of the driver's `probe` seed namespace, which
never meets the pilot's or the confirmatory runs' (the plan also refuses a seed equal to a pilot or confirmatory block
seed of blocks 1-1000, or below 1,000,000). Stages, and a stage's repeat, reuse the same seeds.

Spend control, as the X22, X10 and X15 runners (`_paid_pilot.py`), with the driver's PROBE_ITEM (X27), PROBE_APPROVAL
and PROBE_CAP_CEILING_USD. Without `--live` it prints the plan, its stages, calls and worst case, and its sha256s, and
exits WITHOUT reading any key; it aborts if the worst case exceeds the ceiling. The worst case is the no-retry bound
(every successful call at its cell's worst case, as for the pilot: the operator, 2026-11-20) of the stages, one repeat
of the largest stage, and the wave; the bound with every retry is printed beside it. `--live` runs inside the driver's
`probe_scope`: `llm_runner.require_verified` then calls `identity.require_probe_exp2` on every client build (the
terminal, the code identity, the namespace, the plan recomputed now and the X27 approval on origin/main with the PI's
D26, the operator's go, a cap within the ceiling, this plan's sha256 and its @security row), and the driver's `Run`
refuses any run that is not one of the plan's blocks on its `probe` seed. Every attempt reserves its cell's worst case
in X27's fixed ledger (`<main checkout>/tmp/exp2-probe/ledger.jsonl`, shared by every X27 plan, so an approval's cap is
for the whole ledger) through the probe's gate (`ProbeGate`: the pilot's gate on X27's ledger).

Resume: the same command again skips the stage tries already recorded (`stages.jsonl`), the runs whose outcome is
recorded, and, inside a run interrupted by a process stop, the calls already in its journal. A probe that halted is not
resumed.

Usage:
  python experiments/exp2/throughput_probe.py                     # dry run: plan, worst case, sha256s
  python experiments/exp2/throughput_probe.py --level 16          # the wave at 16 workers (another plan)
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
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SIM = ROOT / "Projects" / "AgenticCapital" / "experiment2" / "sim"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.exp2 import _paid_pilot as PP  # noqa: E402

LEDGER_DIR = "exp2-probe"
STAGES = (8, 16, 24, 32, 48)
CELLS = ("LC-0", "LU-0", "LC-0-M", "LC-R", "LU-R", "LU-0-M", "LC-N", "LU-N", "LC-R-M", "LC-V", "LU-V", "LU-R-M")
WAVES = 2                              # runs a stage = 2 x workers, through a pool that refills
STEP_PERIODS = 1
WAVE_BLOCK0 = 1000                     # the validation wave's run i is block 1001 + i
MAX_RETRY_FRACTION = 0.01              # clean: provider-caused retries / attempts strictly below this
PROVIDER_KINDS = ("exception", "backend-unavailable")
HOLD = 0.9                             # the share of stage time with at least 0.9 x workers calls in flight
RULES = dict(
    clean="no run stopped by a provider error and fewer than 1% of attempts provider-caused retries (an attempt after "
          "an error receipt of kind exception or backend-unavailable); every planned run finished; not halted",
    repeat="the first stage that is not clean is run once more; clean on the repeat, the stepping goes on; the next "
           "unclean stage ends it",
    level="the highest stage clean outright or on its repeat",
    bound="per setting, the maximum seconds per successful call (retries and waits included) over every clean try at "
          "or below the level and the five-period wave, each with its n",
    note_429="429s are counted as transport errors (the mediation layer keeps only the exception's class); http_429 "
             "counts only receipts that name the status; the clean rule does not depend on the split",
    note_cache="the reply metadata carries no cached-token count; the same seeds and cells across stages send the same "
               "first prompts, which a provider's prompt cache may answer faster",
    note_blocks_in_flight="the pilot's blocks_in_flight for a stage is ceil(workers / 12), approximate: a pilot block "
                          "also queues plain twins, controls and rule arms, which take a worker briefly but call nothing")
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


# ---------------------------------------------------------------------------------------------- the plan
def plan(stages=STAGES, cells=CELLS, waves=WAVES, level="auto", code_sha256=None) -> dict:
    """The probe's plan and its worst case. `level`: 'auto' or a worker count for the validation wave. `code_sha256`:
    the code identity's hash when the caller has just recomputed it (identity.require_probe_exp2 has)."""
    S = driver()
    stages, cells = [int(w) for w in stages], list(cells)
    if not stages or stages != sorted(set(stages)):
        raise ValueError("stages must be distinct worker counts in rising order")
    if not cells or len(set(cells)) != len(cells) or any(c not in S.cells() for c in cells):
        raise ValueError(f"cells must be distinct cells of the configuration, not {cells}")
    if not (isinstance(waves, int) and not isinstance(waves, bool) and waves >= 1):
        raise ValueError("waves must be a positive integer")
    max_workers, _mb = S.concurrency_bounds()
    if level != "auto" and not (isinstance(level, int) and not isinstance(level, bool) and 1 <= level <= max_workers):
        raise ValueError(f"level must be 'auto' or an integer from 1 to {max_workers}, not {level!r}")
    cfg = S.CFG
    world = S.PILOT_WORLD
    w = cfg["worlds"][world]
    traders = len(w["values"]) + len(w["costs"])
    wave_periods = cfg["periods_per_run"]

    def calls_per_run(periods):                                    # one opportunity a trader a turn
        n = traders * cfg["quote_turns_per_period"] * periods
        if n > traders * cfg["llm"]["trader_budget_paid"]:
            raise ValueError("a run's calls exceed the per-trader budget")
        return n
    all_settings, profiles, per_call = S._cell_pricing(world)
    cell_settings = {c: all_settings[c] for c in cells}
    used = sorted(set(cell_settings.values()))
    foreign = _foreign_seeds(S)

    def run(i, block):
        r = dict(run=i, block=block, cell=cells[i % len(cells)], seed=S.block_seed(block, "probe"))
        if r["seed"] in foreign or r["seed"] < 10 ** 6:
            raise ValueError(f"block {block}: seed {r['seed']} is not the probe's own")
        return r
    out_stages, stage_wc = [], {}
    for W in stages:
        bif = math.ceil(W / len(S.cells()))
        S.check_concurrency(W, bif)                                # within max_workers and max_blocks_in_flight
        runs = [run(i, i + 1) for i in range(W * waves)]
        out_stages.append(dict(workers=W, blocks_in_flight=bif, runs=runs))
        stage_wc[str(W)] = sum(per_call[r["cell"]] for r in runs) * calls_per_run(STEP_PERIODS)
    priced = stages[-1] if level == "auto" else level
    S.check_concurrency(priced, math.ceil(priced / len(S.cells())))
    wave_runs = [run(i, WAVE_BLOCK0 + 1 + i) for i in range(priced)]
    infra = cfg["llm"]["infra_retries"]
    steps_body = dict(item=S.PROBE_ITEM, namespace="probe", config_sha256=S._sha_file(S.CONFIG_PATH),
                      code_sha256=code_sha256 or S.ID._canon_sha(S.compose_identity()),
                      gate_sources=PP.gate_sources(),
                      probe_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
                      cap_ceiling_usd=S.PROBE_CAP_CEILING_USD, draft=cfg.get("draft"),
                      pending_decisions=cfg.get("pending_decisions"), world=world, cells=cells,
                      cell_settings=cell_settings, profiles={s: profiles[s] for s in used},
                      per_call_worst_case_usd={c: per_call[c] for c in cells}, infra_retries=infra, retries=0,
                      max_retry_fraction=MAX_RETRY_FRACTION, provider_kinds=list(PROVIDER_KINDS), rules=RULES,
                      retry_backoff=cfg["llm"].get("retry_backoff"), concurrency_bounds=list(S.concurrency_bounds()),
                      waves=waves, periods=STEP_PERIODS, calls_per_run=calls_per_run(STEP_PERIODS), stages=out_stages,
                      ledger_dir=LEDGER_DIR, approval=S.PROBE_APPROVAL)
    steps_sha = PP.plan_sha256(steps_body)
    wave_wc = sum(per_call[r["cell"]] for r in wave_runs) * calls_per_run(wave_periods)
    repeat_wc = max(stage_wc.values())
    body = dict(steps_body, steps_sha256=steps_sha,
                args=dict(stages=stages, cells=cells, waves=waves, level=level),
                validation=dict(level=level, priced_level=priced, periods=wave_periods,
                                calls_per_run=calls_per_run(wave_periods), runs=wave_runs),
                blocks=sorted({r["block"] for s in out_stages for r in s["runs"]} | {r["block"] for r in wave_runs}))
    total = sum(stage_wc.values()) + repeat_wc + wave_wc
    return dict(body, stage_worst_case_usd=stage_wc, repeat_worst_case_usd=repeat_wc, wave_worst_case_usd=wave_wc,
                total_worst_case_usd=total, worst_case_with_retries_usd=total * (1 + infra),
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
    """The calls in flight over the window from the first start to the last end: the time-weighted mean, the share of
    the time with at least HOLD x workers in flight, and the peak."""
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
    """The clean rule (the docstring's): no provider stop, nothing halted, every planned run finished, at least one
    attempt, and provider-caused retries strictly below 1% of attempts."""
    return (st["runs_stopped_provider"] == 0 and st["runs_halted"] == 0 and st["runs_finished"] == st["runs_planned"]
            and st["attempts"] > 0 and st["retries_by_cause"]["provider"] < MAX_RETRY_FRACTION * st["attempts"])


def analyze(workers: int, runs, outcomes: dict, cell_settings: dict, started=None, ended=None) -> dict:
    """One stage try or the wave. `runs`: [(run index, cell, journal records)]; `outcomes`: {run index: outcome}."""
    causes = dict(attempts=0, retries=0, provider=0, http_429=0, other=0, reask_after_unusable=0, unknown=0,
                  backoff_wait_s=0.0)
    secs, toks, ivs, n_by_setting = {}, {}, [], {}
    for _i, cell, recs in runs:
        st = cell_settings[cell]
        n_by_setting[st] = n_by_setting.get(st, 0) + 1
        atts = attempts(recs)
        for k, v in retry_causes(atts).items():
            causes[k] += v
        ivs.extend((a["start"], a["end"]) for a in atts)
        for period, s, pt, ct in call_seconds(atts):
            secs.setdefault(st, {}).setdefault(period, []).append(s)
            tk = toks.setdefault(st, {}).setdefault(period, ([], []))
            tk[0].append(pt)
            tk[1].append(ct)
    kinds = {k: o.get("outcome") for k, o in outcomes.items()}
    rec = dict(workers=workers, started=started, ended=ended, runs_planned=len(runs), runs_by_setting=n_by_setting,
               runs_finished=sum(v == "finished" for v in kinds.values()),
               runs_stopped_provider=sum(v == "stopped-provider" for v in kinds.values()),
               runs_halted=sum(v in ("halted", "stopped-gate", "fault") for v in kinds.values()),
               stops=[dict(run=k, **{f: o.get(f) for f in ("outcome", "cause")}) for k, o in sorted(outcomes.items())
                      if o.get("outcome") != "finished"],
               attempts=causes.pop("attempts"), retries_by_cause=causes, inflight=inflight(ivs, workers),
               runs_inflight=inflight([(o.get("started"), o.get("ended")) for o in outcomes.values()], workers))
    rec["provider_retry_fraction"] = rec["retries_by_cause"]["provider"] / rec["attempts"] if rec["attempts"] else None
    rec["seconds_per_call"] = {s: dict(dist([x for xs in by_p.values() for x in xs]),
                                       by_period={str(p): dist(xs) for p, xs in sorted(by_p.items())})
                               for s, by_p in sorted(secs.items())}
    rec["tokens"] = {s: {str(p): dict(prompt=dist(pt), completion=dist(ct)) for p, (pt, ct) in sorted(by_p.items())}
                     for s, by_p in sorted(toks.items())}
    rec["clean"] = is_clean(rec)
    return rec


# ---------------------------------------------------------------------------------------------- the stepping rule (pure)
def next_try(records: list, stages) -> tuple | None:
    """The next (workers, try) under the docstring's repeat rule, given the stage tries recorded so far in order; None
    when the stepping is over."""
    repeated = any(r["try"] == 2 for r in records)
    for W in stages:
        tries = [r for r in records if r["workers"] == W]
        if not tries:
            return (W, 1)
        if tries[-1]["clean"]:
            continue
        if len(tries) == 1 and not repeated:
            return (W, 2)
        return None
    return None


def highest_clean(records: list, stages):
    """The level: the highest stage clean outright or on its repeat, every stage before it clean too."""
    best, repeated = None, False
    for W in stages:
        tries = [r for r in records if r["workers"] == W]
        if not tries:
            break
        if tries[0]["clean"]:
            best = W
            continue
        if not repeated and len(tries) > 1:
            repeated = True
            if tries[1]["clean"]:
                best = W
                continue
        break
    return best


def propose_bounds(records: list, level, wave) -> dict:
    """Per setting: the maximum seconds per successful call over the clean tries at or below `level` (with its n and
    where), the wave's maximum (with its n), and the proposed bound, the larger of the two."""
    out = {}
    for r in records:
        if not r["clean"] or level is None or r["workers"] > level:
            continue
        for s, d in r["seconds_per_call"].items():
            o = out.setdefault(s, dict(steps_max=None, steps_n=0, steps_at=None, wave_max=None, wave_n=0))
            o["steps_n"] += d["n"]
            if d["max"] is not None and (o["steps_max"] is None or d["max"] > o["steps_max"]):
                o["steps_max"], o["steps_at"] = d["max"], dict(workers=r["workers"], attempt=r["try"])
    for s, d in ((wave or {}).get("seconds_per_call") or {}).items():
        o = out.setdefault(s, dict(steps_max=None, steps_n=0, steps_at=None, wave_max=None, wave_n=0))
        o["wave_max"], o["wave_n"] = d["max"], d["n"]
    for o in out.values():
        xs = [x for x in (o["steps_max"], o["wave_max"]) if x is not None]
        o["proposed"] = max(xs) if xs else None
    return out


# ---------------------------------------------------------------------------------------------- the run
def _gate_class():
    S = driver()

    class ProbeGate(S.PilotGate):
        """The pilot's gate (pricing per cell, reservation of every attempt, settlement, served provider, reasoning
        contract, cost above reservation, cap) on X27's own fixed ledger, its records named for the probe."""
        RESERVE_KEY, LEDGER_KEY, CAP_STOP = "probe_reserve", "probe_ledger", "the probe's approved cap"
    return ProbeGate


def probe_gate(p: dict, cap: float):
    return _gate_class()(p, cap, ledger_dir=LEDGER_DIR)


def _read(path: pathlib.Path) -> list:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.is_file() else []


def _append(path: pathlib.Path, rec: dict) -> None:
    with open(path, "a") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")


def _run_one(p, r, periods, workers, d, client_for, gate):
    """One probe run: fresh, or resumed from its journal after a process stop (its recorded calls are not asked
    again). Returns its outcome record, or None if the probe was stopped before it started."""
    S = driver()
    from baseagent.production import decider as DC, journal as J, llm_runner as LR
    cell = r["cell"]
    path = d / f"run-{r['run']}-{cell}.jsonl"
    info = dict(block=r["block"], namespace="probe", cell=cell, seed=r["seed"], workers=workers, run=r["run"],
                plan_sha256=p["plan_sha256"])
    if S._gate_stopped(gate):
        return None
    try:
        if path.is_file() and path.stat().st_size > 0:
            if J.read_journal(str(path))[3]:
                return dict(outcome="finished", resumed=False)
            J.resume_from_journal(str(path), client_for(cell, workers), gate=gate)
            return dict(outcome="finished", resumed=True)
        S.run_one(p["world"], cell, None, r["seed"], periods=periods, run_info=info, client=client_for(cell, workers),
                  journal=J.Journal(str(path)), gate=gate)
        return dict(outcome="finished", resumed=False)
    except DC.InfrastructureInterrupt as e:
        if e.pending.get("gate"):
            return dict(outcome="stopped-gate", cause=gate.final or "the gate refused")
        return dict(outcome="stopped-provider", cause=str(e)[:300])
    except LR.Halted as e:
        return dict(outcome="halted", cause=str(e)[:300])


def run_wave(p, runs, workers, periods, d: pathlib.Path, client_for, gate) -> dict:
    """`runs` through a pool of `workers` that takes the next run as each ends; each outcome appended to
    `outcomes.jsonl` as it ends. A fault (any other exception) stops the probe and is re-raised after the pool joins.
    An interrupt (a BaseException that is not an Exception: a process stop) stops every run at its next call and
    records no outcome for the runs it stopped, so a rerun resumes them from their journals. Returns the analysis."""
    from concurrent.futures import ThreadPoolExecutor
    d.mkdir(parents=True, exist_ok=True)
    opath = d / "outcomes.jsonl"
    done = {o["run"]: o for o in _read(opath)}
    lock, errors, interrupted = threading.Lock(), [], threading.Event()
    started = time.time()

    def interrupt(e):
        interrupted.set()
        gate.full_stop(f"the probe was interrupted: {type(e).__name__}")

    def task(r):
        t0 = time.time()
        try:
            o = _run_one(p, r, periods, workers, d, client_for, gate)
        except Exception as e:  # noqa: BLE001 - a fault: recorded, the probe stopped, re-raised below
            gate.full_stop(f"error in {d.name} run {r['run']}: {type(e).__name__}")
            errors.append(e)
            o = dict(outcome="fault", cause=f"{type(e).__name__}: {e}"[:300])
        except BaseException as e:
            interrupt(e)
            raise
        if o is not None and not interrupted.is_set():
            with lock:
                o = dict(o, run=r["run"], cell=r["cell"], started=t0, ended=time.time())
                _append(opath, o)
                done[r["run"]] = o
    with ThreadPoolExecutor(max_workers=workers) as pool:
        try:
            list(pool.map(task, [r for r in runs if r["run"] not in done]))
        except BaseException as e:
            if not interrupted.is_set():
                interrupt(e)
            raise
    if errors:
        raise errors[0]
    from baseagent.production import journal as J
    recs = []
    for r in runs:
        path = d / f"run-{r['run']}-{r['cell']}.jsonl"
        recs.append((r["run"], r["cell"], J.scan_journal(str(path))[0] if path.is_file() else []))
    return analyze(workers, recs, done, p["cell_settings"], started=started, ended=time.time())


def wave_level(p: dict, steps_level):
    """The validation wave's level: the stepping's level for 'auto'; a lower number when given; a higher one refused
    (X27: lowered, never raised)."""
    lvl = p["validation"]["level"]
    if lvl == "auto" or steps_level is None:
        return steps_level
    if lvl > steps_level:
        raise Refused(f"REFUSED: the wave's level {lvl} is above the stepping's clean level {steps_level} (X27: the "
                      "level may be lowered, never raised)")
    return lvl


def run_probe(p, client_for, gate, jd: pathlib.Path) -> dict:
    """The stepping under the docstring's rules (the tries already recorded in `stages.jsonl` skipped), then the wave
    at the chosen level. A halt of the gate is recorded in `halt.json` and the probe is not resumed; an interrupt or a
    fault propagates and writes no `halt.json`, so the same command resumes. `jd` is keyed by the stepping's hash, so a
    plan that only lowers the wave's level finds the stepping done. Writes and returns the summary."""
    jd.mkdir(parents=True, exist_ok=True)
    if (jd / "halt.json").is_file():
        raise Refused(f"REFUSED: this probe halted ({json.loads((jd / 'halt.json').read_text())['cause']}); it is "
                      "not resumed")
    stages = [s["workers"] for s in p["stages"]]
    by_w = {s["workers"]: s for s in p["stages"]}
    records = [r for r in _read(jd / "stages.jsonl") if r.get("steps_sha256") == p["steps_sha256"]]

    def halted():
        (jd / "halt.json").write_text(json.dumps(dict(cause=gate.final)) + "\n")
    while not gate.halted:
        nt = next_try(records, stages)
        if nt is None:
            break
        W, k = nt
        st = dict(run_wave(p, by_w[W]["runs"], W, p["periods"], jd / f"stage-{W}-try{k}", client_for, gate),
                  blocks_in_flight=by_w[W]["blocks_in_flight"], steps_sha256=p["steps_sha256"])
        st["try"] = k
        if gate.halted:
            halted()
        else:
            _append(jd / "stages.jsonl", st)
        records.append(st)
    level = highest_clean(records, stages) if not gate.halted else None
    wave, chosen = None, None
    if not gate.halted and level is not None:
        chosen = wave_level(p, level)
        wpath = jd / f"wave-{chosen}.json"
        if wpath.is_file():
            wave = json.loads(wpath.read_text())
        else:
            runs = p["validation"]["runs"][:chosen]
            wave = run_wave(p, runs, chosen, p["validation"]["periods"], jd / f"wave-{chosen}", client_for, gate)
            if gate.halted:
                halted()
            else:
                wpath.write_text(json.dumps(wave, indent=1) + "\n")
    summary = dict(item=p["item"], plan_sha256=p["plan_sha256"], steps_sha256=p["steps_sha256"], stages=records,
                   halted=gate.halted, capped=gate.capped, steps_level=level, wave_level=chosen, wave=wave,
                   pilot_blocks_in_flight={str(W): by_w[W]["blocks_in_flight"] for W in stages},
                   proposed_seconds_per_call_bound=propose_bounds(records, chosen, wave), rules=RULES)
    (jd / f"summary-{p['plan_sha256'][:12]}.json").write_text(json.dumps(summary, indent=1) + "\n")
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
    """The probe's live run, inside its scope: the gate again, then the stepping and the wave, each run's client a
    production client from the plan's own profiles (the driver's `_llm_cell_factory`, whose every build re-runs
    require_probe_exp2)."""
    S = driver()
    jd = journal_dir or PP.common_root() / "tmp" / LEDGER_DIR / "journals" / p["steps_sha256"][:12]
    with S.probe_scope(p):
        rec = S.ID.require_probe_exp2(S)
        gate = probe_gate(p, rec["approval"]["spend_cap_usd"])
        for_label = S._llm_cell_factory(p, key)
        return run_probe(p, lambda cell, _workers: for_label(cell), gate, pathlib.Path(jd))


def _csv(text: str) -> list:
    return [x.strip() for x in text.split(",") if x.strip()]


def main(argv=None, *, isatty=None, read_key=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--stages", default=",".join(map(str, STAGES)), help="worker counts, rising (default %(default)s)")
    ap.add_argument("--cells", default=",".join(CELLS), help="cells, in turn (default: all 12, as a block)")
    ap.add_argument("--waves", type=int, default=WAVES, help="runs a stage = workers x waves (default %(default)s)")
    ap.add_argument("--level", default="auto", help="the validation wave's workers: auto (the stepping's level) or a "
                                                     "lower number")
    ap.add_argument("--live", action="store_true")
    a = ap.parse_args(argv)
    level = a.level if a.level == "auto" else int(a.level)
    p = plan([int(x) for x in _csv(a.stages)], _csv(a.cells), a.waves, level)
    S = driver()
    n_by = {}
    for c in p["cells"]:
        n_by[p["cell_settings"][c]] = n_by.get(p["cell_settings"][c], 0) + 1
    print(f"X27 throughput probe: {len(p['cells'])} cells {n_by}; stepping at {p['periods']} period, "
          f"{p['waves']} x workers runs a stage, at most {p['calls_per_run']} calls a run")
    for st in p["stages"]:
        n, wc = len(st["runs"]), p["stage_worst_case_usd"][str(st["workers"])]
        print(f"  stage {st['workers']:3} workers (pilot blocks_in_flight ~{st['blocks_in_flight']}): {n:4} runs, "
              f"at most {n * p['calls_per_run']:6} calls, worst case ${wc:.2f}")
    print(f"  one repeat of the first unclean stage, at most ${p['repeat_worst_case_usd']:.2f}")
    v = p["validation"]
    print(f"  wave at level {v['level']} (priced at {v['priced_level']}): {len(v['runs'])} runs of {v['periods']} "
          f"periods, at most {len(v['runs']) * v['calls_per_run']} calls, worst case ${p['wave_worst_case_usd']:.2f}")
    print(f"worst case ${p['total_worst_case_usd']:.2f} (ceiling ${S.PROBE_CAP_CEILING_USD:.2f}); with every retry "
          f"${p['worst_case_with_retries_usd']:.2f}")
    print(f"draft={p['draft']}, pending_decisions={p['pending_decisions']}")
    print(f"steps_sha256 {p['steps_sha256']}")
    return PP.dry_run_or_live(p, cap=S.PROBE_CAP_CEILING_USD, live=a.live, check_approval=check_approval,
                              run_live=run_live, env_path=ROOT / ".env", isatty=isatty, read_key=read_key)


if __name__ == "__main__":
    raise SystemExit(main())
