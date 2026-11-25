#!/usr/bin/env python3
"""X27: the throughput probe (EP4; built 25 November 2026; NOT run by its author).

What it is (X27, operator's decision under X28, the PI agreeing, 24 Nov 2026). Short market runs of Experiment 2's
driver (`ac_sim_exp2.run_one`: the same `Run`, journal, decider, retry and backoff, and gate as the planning pilot), at
rising worker counts, on the probe's own seeds, to find the highest *clean* level:

  clean  = no run stopped by a provider error, and FEWER than 1% of attempts retried (exactly 1% is not clean);
           every planned run of the stage finished, and the probe was not halted (no served-provider change, reasoning
           breach, cost above its reservation or cap hit).

Stages run in order (proposal: 8, 16, 24, 32, 48 workers, each within `llm.concurrency.max_workers`); each stage runs
`workers x waves` runs of `--periods` periods (proposal: 1), the cells (a parameter recorded in the plan; proposal: the
four medium cells and one `none` cell, LC-0) assigned in turn. The probe stops after the first stage that is not clean;
the highest clean level is the last clean stage below it. Each stage also records the `blocks_in_flight` that lets
`workers` LLM runs be in flight in the pilot (ceil(workers / the configuration's LLM cells)), checked against
`max_blocks_in_flight`.

Output per stage: HTTP 429s, transport errors, other errors, retried attempts / attempts, runs stopped by the provider,
runs halted, and, per setting, the seconds per successful call (from the opportunity's first request to its successful
receipt, retries and the waits before them included) as max, p95 and p50. The proposed `seconds_per_call_bound` for
each setting is the MAXIMUM observed at the highest clean stage (the config's text: "the worst observed seconds per
successful call, retries and waits included"); the operator may add a margin (X28).

429s are counted as transport errors. In endowment custody the mediation layer (`augment.manager`) records any backend
exception as `backend-unavailable` with only the exception's class, so a provider 429 cannot be told from another
transport failure; `http_429` counts only receipts that name the status. The clean rule does not depend on the split:
it counts retried attempts and stopped runs, whatever their cause.

Seeds: run i of every stage is block i + 1 of the driver's `probe` seed namespace (`block_seed(i + 1, 'probe')`), which
never meets the pilot's or the confirmatory runs' (the plan also refuses a seed equal to a pilot or confirmatory block
seed of blocks 1-1000, or below 1,000,000). Stages reuse the same seeds (common random numbers across stages).

Spend control, as the X22, X10 and X15 runners (`_paid_pilot.py`). Without `--live` it prints the plan, its stages,
calls and worst case, and its sha256, and exits WITHOUT reading any key; it aborts if the worst case exceeds
`PROBE_CAP_CEILING_USD`. The worst case the approval's cap must cover is the no-retry bound (every successful call at
its cell's worst case, as for the pilot: the operator, 2026-11-20); the bound with every retry is printed beside it.
`--live` refuses unless: a terminal on stdin and stdout; `Projects/AgenticCapital/experiment2/approvals/X27-probe.json`
byte-identical to its copy on `origin/main`, naming X27, the operator's go, the PI's D26, a cap within the ceiling and
this plan's sha256; the `@security` live-spend row it names on `origin/main`'s log (and no HALT on X27). Every attempt
then reserves its cell's worst case in X27's own fixed ledger (`<main checkout>/tmp/exp2-probe/ledger.jsonl`) through
the probe's gate (`ProbeGate`, the pilot's gate on X27's ledger), which also stops the probe on a served-provider
change, a reasoning breach, a cost above its reservation or the cap.

The probe's scope (the driver's `probe_scope`; the operator's approval, 25 Nov 2026) mirrors the planning pilot's: while
it is set, `llm_runner.require_verified` calls `identity.require_probe_exp2` on every client build, which re-verifies
the code identity, the namespace, the terminal, the plan recomputed now and the X27 approval (the driver's
`verify_probe`, with its PROBE_ITEM, PROBE_APPROVAL and PROBE_CAP_CEILING_USD, which this module's constants equal);
and the driver's `Run` refuses any run that is not one of the plan's blocks on its `probe` seed.

Resume: the same command again skips the stages already recorded (`stages.jsonl`), the runs whose outcome is recorded,
and, inside a run interrupted by a process stop, the calls already in its journal (`journal.resume_from_journal`). A
probe that halted is not resumed.

Usage:
  python experiments/exp2/throughput_probe.py                                   # dry run: plan, worst case, sha256
  python experiments/exp2/throughput_probe.py --stages 8,16 --cells LC-0-M,LC-0 # another plan (another hash)
  python experiments/exp2/throughput_probe.py --live                            # only with the approval above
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

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SIM = ROOT / "Projects" / "AgenticCapital" / "experiment2" / "sim"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.exp2 import _paid_pilot as PP  # noqa: E402

ITEM = "X27"
APPROVAL = pathlib.Path("Projects/AgenticCapital/experiment2/approvals/X27-probe.json")
LEDGER_DIR = "exp2-probe"
PROBE_CAP_CEILING_USD = 160.0          # default plan's no-retry worst case $146.03 (dry run, 25 Nov), plus ~10%
STAGES = (8, 16, 24, 32, 48)
DEFAULT_CELLS = ("LC-0-M", "LU-0-M", "LC-R-M", "LU-R-M", "LC-0")
PERIODS = 1
WAVES = 1
MAX_RETRY_FRACTION = 0.01              # clean: retried / attempts strictly below this
CLEAN_RULE = ("clean = no run stopped by a provider error and fewer than 1% of attempts retried (X27); every planned "
              "run finished and the probe not halted")
BOUND_RULE = ("seconds_per_call_bound per setting = the worst (maximum) observed seconds per successful call, retries "
              "and waits included, at the highest clean stage (config llm.concurrency)")
NOTE_429 = ("429s are counted as transport errors: in endowment custody the mediation layer (augment.manager) records "
            "any backend exception as backend-unavailable with the exception's class only; http_429 counts only "
            "receipts that name the status. The clean rule does not depend on the split")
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
def plan(stages=STAGES, cells=DEFAULT_CELLS, periods=PERIODS, waves=WAVES, code_sha256=None) -> dict:
    """The probe's plan and its worst case. `code_sha256`: the code identity's hash when the caller has just recomputed
    it (identity.require_probe_exp2 has), else it is recomputed here."""
    S = driver()
    stages, cells = [int(w) for w in stages], list(cells)
    if not stages or stages != sorted(set(stages)):
        raise ValueError("stages must be distinct worker counts in rising order")
    if not cells or len(set(cells)) != len(cells) or any(c not in S.cells() for c in cells):
        raise ValueError(f"cells must be distinct cells of the configuration, not {cells}")
    cfg = S.CFG
    if not (isinstance(periods, int) and 1 <= periods <= cfg["periods_per_run"]):
        raise ValueError(f"periods must be from 1 to {cfg['periods_per_run']}")
    if not (isinstance(waves, int) and waves >= 1):
        raise ValueError("waves must be a positive integer")
    world = S.PILOT_WORLD
    w = cfg["worlds"][world]
    traders = len(w["values"]) + len(w["costs"])
    calls_per_run = traders * cfg["quote_turns_per_period"] * periods      # one opportunity a trader a turn
    if calls_per_run > traders * cfg["llm"]["trader_budget_paid"]:
        raise ValueError("a run's calls exceed the per-trader budget")
    all_settings, profiles, per_call = S._cell_pricing(world)
    cell_settings = {c: all_settings[c] for c in cells}
    used = sorted(set(cell_settings.values()))
    foreign = _foreign_seeds(S)
    out_stages, stage_wc = [], {}
    for W in stages:
        bif = math.ceil(W / len(S.cells()))
        S.check_concurrency(W, bif)                               # within max_workers and max_blocks_in_flight
        runs = [dict(run=i, block=i + 1, cell=cells[i % len(cells)], seed=S.block_seed(i + 1, "probe"))
                for i in range(W * waves)]
        for r in runs:
            if r["seed"] in foreign or r["seed"] < 10 ** 6:
                raise ValueError(f"run {r['run']}: seed {r['seed']} is not the probe's own")
        out_stages.append(dict(workers=W, blocks_in_flight=bif, runs=runs))
        stage_wc[str(W)] = sum(per_call[r["cell"]] for r in runs) * calls_per_run
    infra = cfg["llm"]["infra_retries"]
    body = dict(item=ITEM, namespace="probe", config_sha256=S._sha_file(S.CONFIG_PATH),
                code_sha256=code_sha256 or S.ID._canon_sha(S.compose_identity()), gate_sources=PP.gate_sources(),
                probe_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
                cap_ceiling_usd=PROBE_CAP_CEILING_USD,
                draft=cfg.get("draft"), pending_decisions=cfg.get("pending_decisions"), world=world, periods=periods,
                waves=waves, cells=cells, cell_settings=cell_settings, profiles={s: profiles[s] for s in used},
                per_call_worst_case_usd={c: per_call[c] for c in cells}, calls_per_run=calls_per_run,
                infra_retries=infra, retries=0, max_retry_fraction=MAX_RETRY_FRACTION, clean_rule=CLEAN_RULE,
                bound_rule=BOUND_RULE, retry_backoff=cfg["llm"].get("retry_backoff"),
                concurrency_bounds=list(S.concurrency_bounds()), stages=out_stages,
                blocks=sorted({r["block"] for s in out_stages for r in s["runs"]}), ledger_dir=LEDGER_DIR,
                approval=str(APPROVAL))
    total = sum(stage_wc.values())
    return dict(body, stage_worst_case_usd=stage_wc, total_worst_case_usd=total,
                worst_case_with_retries_usd=total * (1 + infra), plan_sha256=PP.plan_sha256(body))


# ---------------------------------------------------------------------------------------------- the analysis (pure)
def _is_429(err: dict) -> bool:
    text = f"{err.get('detail') or ''} {err.get('cause') or ''}"
    return err.get("kind") == "rate-limited" or re.search(r"\b(HTTP )?429\b", text) is not None


def call_seconds(records) -> list:
    """Seconds per successful call in one run journal: from the opportunity's first request to its successful receipt
    (the successful request's `wall` plus its `latency_ms`), so retries and the waits before them are included. An
    opportunity whose first request and success fall in different sessions (a process stop and resume) is left out."""
    session, first, reqs, out = 0, {}, {}, []
    for r in records:
        j = r.get("j")
        if j == "session":
            session += 1
        elif j == "req":
            first.setdefault(r["oid"], (r["wall"], session))
            reqs[r["rid"]] = (r["oid"], r["wall"], session)
        elif j == "recv" and "reply" in r and r.get("rid") in reqs:
            oid, wall, s = reqs[r["rid"]]
            w0, s0 = first[oid]
            if s0 == s:
                out.append(wall + r.get("latency_ms", 0) / 1000.0 - w0)
    return out


def attempt_counts(records) -> dict:
    """Attempts (requests), retried attempts (requests after the first for their opportunity), 429s, transport errors
    (any other exception or backend-unavailable) and other error receipts in one run journal."""
    seen, c = set(), dict(attempts=0, retries=0, http_429=0, transport_errors=0, other_errors=0)
    for r in records:
        if r.get("j") == "req":
            c["attempts"] += 1
            if r["oid"] in seen:
                c["retries"] += 1
            seen.add(r["oid"])
        elif r.get("j") == "recv" and isinstance(r.get("err"), dict):
            e = r["err"]
            if _is_429(e):
                c["http_429"] += 1
            elif e.get("kind") in ("exception", "backend-unavailable"):
                c["transport_errors"] += 1
            else:
                c["other_errors"] += 1
    return c


def nearest_rank(xs, q: float):
    xs = sorted(xs)
    return xs[max(0, math.ceil(q * len(xs)) - 1)] if xs else None


def is_clean(st: dict) -> bool:
    """X27's rule: no run stopped by a provider error and fewer than 1% of attempts retried; and the stage's evidence
    whole (every planned run finished, nothing halted, at least one attempt)."""
    return (st["runs_stopped_provider"] == 0 and st["runs_halted"] == 0 and st["runs_finished"] == st["runs_planned"]
            and st["attempts"] > 0 and st["retries"] < MAX_RETRY_FRACTION * st["attempts"])


def analyze_stage(workers: int, runs, outcomes: dict, cell_settings: dict) -> dict:
    """`runs`: [(run index, cell, journal records)]; `outcomes`: {run index: outcome}. Returns the stage's record."""
    tot = dict(attempts=0, retries=0, http_429=0, transport_errors=0, other_errors=0)
    secs = {}
    for i, cell, recs in runs:
        for k, v in attempt_counts(recs).items():
            tot[k] += v
        secs.setdefault(cell_settings[cell], []).extend(call_seconds(recs))
    kinds = [o.get("outcome") for o in outcomes.values()]
    st = dict(workers=workers, runs_planned=len(runs), runs_finished=kinds.count("finished"),
              runs_stopped_provider=kinds.count("stopped-provider"),
              runs_halted=sum(k in ("halted", "stopped-gate", "fault") for k in kinds), **tot)
    st["retry_fraction"] = tot["retries"] / tot["attempts"] if tot["attempts"] else None
    st["seconds_per_call"] = {s: dict(n=len(xs), max=max(xs) if xs else None, p95=nearest_rank(xs, 0.95),
                                      p50=nearest_rank(xs, 0.50)) for s, xs in sorted(secs.items())}
    st["clean"] = is_clean(st)
    return st


def conclude(stage_records: list) -> dict:
    """The highest clean level (the last clean stage before the first that is not) and, per setting, the proposed
    bound: the maximum seconds per successful call observed at that stage."""
    best = None
    for st in stage_records:
        if not st["clean"]:
            break
        best = st
    return dict(highest_clean_workers=best["workers"] if best else None,
                blocks_in_flight=best.get("blocks_in_flight") if best else None,
                proposed_seconds_per_call_bound={s: v["max"] for s, v in best["seconds_per_call"].items()}
                if best else {})


# ---------------------------------------------------------------------------------------------- the run
def _gate_class():
    S = driver()

    class ProbeGate(S.PilotGate):
        """The pilot's gate (pricing per cell, reservation of every attempt, settlement, served provider, reasoning
        contract, cost above reservation, cap) on X27's own fixed ledger."""

        def __init__(self, cap, ledger):
            S._CellGate.__init__(self)
            self.PP = PP
            self.budget = PP.Budget(cap, ledger)
    return ProbeGate


def probe_gate(cap: float, ledger: pathlib.Path = None):
    return _gate_class()(cap, ledger if ledger is not None else PP.ledger_path(LEDGER_DIR))


def _read(path: pathlib.Path) -> list:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.is_file() else []


def _append(path: pathlib.Path, rec: dict) -> None:
    with open(path, "a") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")


def _run_one(p, stage, r, d, client_for, gate):
    """One probe run: fresh, or resumed from its journal after a process stop (its recorded calls are not asked
    again). Returns its outcome record."""
    S = driver()
    from baseagent.production import decider as DC, journal as J, llm_runner as LR
    W, cell = stage["workers"], r["cell"]
    path = d / f"run-{r['run']}-{cell}.jsonl"
    info = dict(block=r["block"], namespace="probe", cell=cell, seed=r["seed"], stage=W, run=r["run"],
                plan_sha256=p["plan_sha256"])
    if S._gate_stopped(gate):
        return None                                               # never started after a stop
    try:
        if path.is_file() and path.stat().st_size > 0:
            if J.read_journal(str(path))[3]:
                return dict(outcome="finished", resumed=False)
            J.resume_from_journal(str(path), client_for(cell, W), gate=gate)
            return dict(outcome="finished", resumed=True)
        S.run_one(p["world"], cell, None, r["seed"], periods=p["periods"], run_info=info, client=client_for(cell, W),
                  journal=J.Journal(str(path)), gate=gate)
        return dict(outcome="finished", resumed=False)
    except DC.InfrastructureInterrupt as e:
        if e.pending.get("gate"):
            return dict(outcome="stopped-gate", cause=gate.final or "the gate refused")
        return dict(outcome="stopped-provider", cause=str(e)[:300])
    except LR.Halted as e:
        return dict(outcome="halted", cause=str(e)[:300])


def run_stage(p, stage, client_for, gate, jd: pathlib.Path) -> dict:
    """Every planned run of the stage not yet recorded, `workers` at a time; each outcome appended to the stage's
    `outcomes.jsonl` as it ends. A fault (any other exception) stops the probe and is re-raised after the pool joins.
    An interrupt (a BaseException that is not an Exception: a process stop) stops every run at its next call and
    records no outcome for the runs it stopped, so a rerun resumes them from their journals."""
    from concurrent.futures import ThreadPoolExecutor
    W = stage["workers"]
    d = jd / f"stage-{W}"
    d.mkdir(parents=True, exist_ok=True)
    opath = d / "outcomes.jsonl"
    done = {o["run"]: o for o in _read(opath)}
    lock, errors, interrupted = threading.Lock(), [], threading.Event()

    def interrupt(e):
        interrupted.set()
        gate.full_stop(f"the probe was interrupted: {type(e).__name__}")

    def task(r):
        try:
            o = _run_one(p, stage, r, d, client_for, gate)
        except Exception as e:  # noqa: BLE001 - a fault: recorded, the probe stopped, re-raised below
            gate.full_stop(f"error in stage {W} run {r['run']}: {type(e).__name__}")
            errors.append(e)
            o = dict(outcome="fault", cause=f"{type(e).__name__}: {e}"[:300])
        except BaseException as e:
            interrupt(e)
            raise
        if o is not None and not interrupted.is_set():
            with lock:
                o = dict(o, run=r["run"], cell=r["cell"])
                _append(opath, o)
                done[r["run"]] = o
    with ThreadPoolExecutor(max_workers=W) as pool:
        try:
            list(pool.map(task, [r for r in stage["runs"] if r["run"] not in done]))
        except BaseException as e:
            if not interrupted.is_set():
                interrupt(e)
            raise
    if errors:
        raise errors[0]
    from baseagent.production import journal as J
    runs = []
    for r in stage["runs"]:
        path = d / f"run-{r['run']}-{r['cell']}.jsonl"
        runs.append((r["run"], r["cell"], J.scan_journal(str(path))[0] if path.is_file() else []))
    return dict(analyze_stage(W, runs, done, p["cell_settings"]), blocks_in_flight=stage["blocks_in_flight"])


def run_probe(p, client_for, gate, jd: pathlib.Path) -> dict:
    """The stages in order, skipping those already recorded in `stages.jsonl`; stops after the first stage that is not
    clean, or at a halt of the gate (recorded in `halt.json`: a halted probe is not resumed). An interrupt or a fault
    propagates and writes no `halt.json`, so the same command resumes. Writes and returns the summary."""
    jd.mkdir(parents=True, exist_ok=True)
    if (jd / "halt.json").is_file():
        raise Refused(f"REFUSED: this probe halted ({json.loads((jd / 'halt.json').read_text())['cause']}); it is "
                      "not resumed")
    recorded = {st["workers"]: st for st in _read(jd / "stages.jsonl") if st.get("plan_sha256") == p["plan_sha256"]}
    stages = []
    for stage in p["stages"]:
        st = recorded.get(stage["workers"])
        if st is None:
            st = dict(run_stage(p, stage, client_for, gate, jd), plan_sha256=p["plan_sha256"])
            if gate.halted:
                (jd / "halt.json").write_text(json.dumps(dict(cause=gate.final)) + "\n")
            else:
                _append(jd / "stages.jsonl", st)
        stages.append(st)
        if gate.halted or not st["clean"]:
            break
    summary = dict(item=ITEM, plan_sha256=p["plan_sha256"], stages=stages, halted=gate.halted, capped=gate.capped,
                   clean_rule=CLEAN_RULE, bound_rule=BOUND_RULE, note_429=NOTE_429, **conclude(stages))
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
    """The probe's live run, inside its scope: the gate again, then the stages, each run's client a production client
    from the plan's own profiles (the driver's `_llm_cell_factory`, whose every build re-runs require_probe_exp2)."""
    S = driver()
    jd = journal_dir or PP.common_root() / "tmp" / LEDGER_DIR / "journals" / p["plan_sha256"][:12]
    with S.probe_scope(p):
        rec = S.ID.require_probe_exp2(S)
        gate = probe_gate(rec["approval"]["spend_cap_usd"])
        for_label = S._llm_cell_factory(p, key)
        return run_probe(p, lambda cell, _workers: for_label(cell), gate, pathlib.Path(jd))


def _csv(text: str) -> list:
    return [x.strip() for x in text.split(",") if x.strip()]


def main(argv=None, *, isatty=None, read_key=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--stages", default=",".join(map(str, STAGES)), help="worker counts, rising (default %(default)s)")
    ap.add_argument("--cells", default=",".join(DEFAULT_CELLS), help="cells, in turn (default %(default)s)")
    ap.add_argument("--periods", type=int, default=PERIODS)
    ap.add_argument("--waves", type=int, default=WAVES, help="runs a stage = workers x waves")
    ap.add_argument("--live", action="store_true")
    a = ap.parse_args(argv)
    p = plan([int(x) for x in _csv(a.stages)], _csv(a.cells), a.periods, a.waves)
    print(f"X27 throughput probe: cells {p['cells']} at settings {p['cell_settings']}; {p['periods']} period(s), "
          f"at most {p['calls_per_run']} calls a run")
    for st in p["stages"]:
        n, wc = len(st["runs"]), p["stage_worst_case_usd"][str(st["workers"])]
        print(f"  stage {st['workers']:3} workers (pilot blocks_in_flight {st['blocks_in_flight']}): {n:4} runs, "
              f"at most {n * p['calls_per_run']:6} calls, worst case ${wc:.2f}")
    print(f"total {sum(len(s['runs']) for s in p['stages'])} runs, at most "
          f"{sum(len(s['runs']) for s in p['stages']) * p['calls_per_run']} calls; worst case "
          f"${p['total_worst_case_usd']:.2f} (ceiling ${PROBE_CAP_CEILING_USD:.2f}); with every retry "
          f"${p['worst_case_with_retries_usd']:.2f}")
    print(f"draft={p['draft']}, pending_decisions={p['pending_decisions']}")
    return PP.dry_run_or_live(p, cap=PROBE_CAP_CEILING_USD, live=a.live, check_approval=check_approval,
                              run_live=run_live, env_path=ROOT / ".env", isatty=isatty, read_key=read_key)


if __name__ == "__main__":
    raise SystemExit(main())
