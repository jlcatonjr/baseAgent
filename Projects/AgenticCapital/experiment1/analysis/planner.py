#!/usr/bin/env python3
"""planner.py v5: simulation-based sizing for spec A6, against the actual decision procedure (round-4 to round-7
repairs).

Planning populations (simengine.llm_population): the comparator's control runs made into a feasible outcome
distribution with the planning mean and spread (located and scaled on the logit scale of the declared outcome range;
every value stays in the range), at the planning gap: zero for the equivalence contrasts (C1-C4, C7), a 5-unit
improvement for C5. In each replication both samples are drawn afresh (the comparator with 1,000 runs) and classified
by analysis.py with the declared ranges. Price contrasts include the share of runs that trade: a run without trades
has no price error, and fewer than 80% trading makes the contrast unassessable. Sizes on the grid are tried in
increasing order with 500 replications each, bootstrap-t with 999 resamples (an exploratory scan); the first size
whose estimated power is at least 0.8 is then rechecked at the analysis settings (9,999 resamples, the analysis
seed), with its Monte Carlo standard error, and if the recheck falls below 0.8 the next grid size is rechecked. An
estimate is not a proof that the true power exceeds 0.8. C6 uses attainment sizes; its power is reported under the
specified all-or-nothing scenario, which is not a worst case.

Two entry points:
  * illustrate(): the table of spec A6, for spreads equal to ZI-C's and twice ZI-C's, every run trading (writes
    results/planning_v7.json);
  * plan_model(pilot_rows, profile, ...): the frozen plan for one model from its pilot runs. It requires the
    analysis freeze marker (the plan records its analysis code) and records the simulation identity. The pilot is
    validated with the analysis's own run validator (analyze.check_run: identity, service, manifest, execution,
    simulation, measure domains and consistency) and must be exactly ten runs per core cell on the declared pilot
    seeds, all of one cohort and one service identity (round 7), with the expected service when it is given; the plan
    records that cohort and, in production, the cohort's screen record and execution identity. Per cell
    and measure, the planning spread is the larger of the comparator's spread and the normal-theory 80% upper limit
    of the pilot's spread (a declared planning inflation rule for ten runs, not a coverage guarantee for bounded or
    mixture outcomes), LS-B and LS-A separately for C7; the price contrasts use the pilot's share of trading runs;
    C6's attainment size uses the pilot's larger loss rate (if the tolerance is unattainable, LS-U takes the floor
    of 60). A contrast whose target no grid size reaches, or whose planning population cannot be built (the pilot's
    spread impossible at the planning mean on the outcome's range, or a solver failure), is recorded with that
    disposition, claims no power, and its cells take 400. The cap rule of Part C (C4) then limits the sizes to the
    confirmatory budget: the model's allocation less what it has spent (screen, pilot) and less the reserve for the
    mandatory diagnostics, at the pilot's cost per run. The plan lists the exact confirmatory seeds of every cell,
    the per-run call cap, the budget accounting and the identities of the planner, the planning engine, the
    development controls and the pilot runs, and its own hash; it is published atomically and never overwritten."""
import os, sys, json, time, math, hashlib, tempfile
import numpy as np
from scipy import stats
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analysis as A
import analyze as Z
import simengine as E

GRID = (60, 70, 80, 90, 100, 120, 140, 160, 180, 200, 240, 280, 320, 400)
DRAWS = 500
B_SCAN = 999
TARGET = A.AN['power']
FLOOR = A.AN['min_confirmatory_runs_per_cell']
dE, dP, MAT = A.AN['delta_efficiency'], A.AN['delta_price_equivalence'], A.AN['price_materiality']
R_EFF = tuple(A.AN['outcome_ranges']['efficiency']); R_ERR = tuple(A.AN['outcome_ranges']['abs_price_error'])
# T5-1: v16 plans every model of the original roster; v17 (baseAgent 0.2.4) plans gemini-3.1-flash-lite, the replacement
# for gemini-2.5-flash-lite (Jim Caton, 21 Oct 2026). The two differ only in the framework pin (harness) and their texts,
# never in a cell, world, seed block or analysis setting (tests/test_t51_v17.py). EXP1_CONFIG selects one, as for the driver.
T51_CONFIGS = ('experiment1_v16.json', 'experiment1_v17.json', 'experiment1_v18.json', 'experiment1_v19.json', 'experiment1_v20.json',
               'experiment1_v21.json',   # v21 (baseAgent 0.2.8): gpt-6-luna, added 3 Nov 2026
               'experiment1_v22.json')   # v22 (baseAgent 0.2.9): gpt-6-luna's temperature key
# Any other value plans under v16, as before; simulation_code() then refuses a driver on another configuration.
_CFG_NAME = os.environ.get('EXP1_CONFIG') if os.environ.get('EXP1_CONFIG') in T51_CONFIGS else T51_CONFIGS[0]
CFG_PATH = os.path.join(ROOT, 'config', _CFG_NAME)
CFG = json.load(open(CFG_PATH))
CORE = CFG['core_cells']
WORLD = {c: CFG['llm_cells'][c]['world'] for c in CORE}

# contrast: (cells, measure, gap, target claim)
CONTRASTS = {'C1': (('LS-B',), 'eff', 0.0, 'equivalent'), 'C2': (('LS-B',), 'abs_err', 0.0, 'equivalent'),
             'C3': (('LT-B',), 'eff', 0.0, 'equivalent'), 'C4': (('LT-B',), 'abs_err', 0.0, 'equivalent'),
             'C5': (('LL-B',), 'abs_err', -MAT, 'adds'), 'C7': (('LS-B', 'LS-A'), 'eff', 0.0, 'equivalent')}


def _hit(c, cls, target):
    return cls.startswith('adds') if target == 'adds' else cls == target


def power(c, n, sd, trade=1.0, sd2=None, draws=None, B=B_SCAN, fixed_seed=False, rng_seed=0):
    """Estimated power of contrast c at n runs per LLM cell: planning spread sd (and sd2 for C7's second cell),
    trading share `trade` for price contrasts. Returns (power, Monte Carlo standard error)."""
    draws = draws or DRAWS
    cells, m, gap, target = CONTRASTS[c]
    world = WORLD[cells[0]]
    bounds = R_EFF if m == 'eff' else R_ERR
    comp = E.values('ZI-C', world, m)
    pop, _ = E.llm_population(comp, comp, gap, sd / comp.std(), bounds=bounds)
    pop2 = E.llm_population(comp, comp, 0.0, (sd2 or sd) / comp.std(), bounds=bounds)[0] if c == 'C7' else None
    rng = np.random.default_rng([20261004, list(CONTRASTS).index(c), n, int(1000 * sd), rng_seed])
    delta = dE if m == 'eff' else dP
    rows = E.rows('ZI-C', world) if c == 'C5' else None
    hits = 0
    for _ in range(draws):
        seed = A.BOOT_SEED if fixed_seed else int(rng.integers(1 << 31))
        undefined = (1 - trade) if m == 'abs_err' else 0.0
        x = E.draw(rng, pop, n, undefined_p=undefined)
        if c == 'C5':
            xr = [dict(traded=int(v is not None), abs_err=v, trades=10.0, rms_err=0.0) for v in x]
            yr = [rows[i] for i in rng.integers(0, len(rows), size=1000)]
            cls = A.price_discovery(xr, yr, bounds=R_ERR, B=B, seed=seed)['classification']
        else:
            if m == 'abs_err' and sum(v is not None for v in x) < A.AN['activity_share'] * n:
                continue                                                       # unassessable: not a hit
            y = E.draw(rng, pop2 if c == 'C7' else comp, n if c == 'C7' else 1000)
            cls = A.three_way(x, y, delta, bounds=bounds, B=B, seed=seed)['classification']
        hits += _hit(c, cls, target)
    p = hits / draws
    return p, math.sqrt(p * (1 - p) / draws)


def size(c, sd, trade=1.0, sd2=None, draws=None):
    """Scan the grid (exploratory settings), then recheck at the analysis settings. Returns a dict with the curve,
    the rechecks and the selected n (None if no grid size reaches the target at the analysis settings)."""
    curve, rechecks, first = {}, {}, None
    for n in GRID:
        curve[n] = power(c, n, sd, trade, sd2, draws=draws)[0]
        if curve[n] >= TARGET:
            first = n
            break
    chosen = None
    if first is not None:
        for n in [g for g in GRID if g >= first]:
            p, se = power(c, n, sd, trade, sd2, draws=draws, B=A.BOOT_B, fixed_seed=True, rng_seed=1)
            rechecks[n] = dict(power=p, mc_se=se)
            if p >= TARGET:
                chosen = n
                break
    return dict(curve={str(k): v for k, v in curve.items()}, recheck={str(k): v for k, v in rechecks.items()},
                n=chosen)


def _illustrate_task(args):
    c, k = args
    cells, m, _, _ = CONTRASTS[c]
    s = k * float(E.values('ZI-C', WORLD[cells[0]], m).std())
    return c, k, size(c, s, 1.0, s if c == 'C7' else None)


def c6_table(rates=(0.0, 0.01, 0.02)):
    out = {}
    for p in rates:
        n = A.n_discipline_attainment(p)
        out[str(p)] = dict(attainment=n,
                           power_all_or_nothing_scenario=(A.discipline_power_all_or_nothing(n, p) if n else None),
                           n_for_80pct_in_that_scenario=next((m for m in range(55, 3000)
                                                              if A.discipline_power_all_or_nothing(m, p) >= TARGET), None))
    return out


def illustrate(out_path=os.path.join(ROOT, 'results', 'planning_v7.json')):
    t0 = time.time()
    tasks = [(c, k) for k in (2.0, 1.0) for c in CONTRASTS]
    with Pool(6) as pool:
        res = pool.map(_illustrate_task, tasks, chunksize=1)
    table = {}
    for c, k, r in res:
        table.setdefault(c, {})[str(k)] = r
    out = dict(version='planning v7', grid=GRID, draws=DRAWS, scan_resamples=B_SCAN, recheck_resamples=A.BOOT_B,
               recheck_seed=A.BOOT_SEED, target_power=TARGET, spreads="ZI-C's run-to-run SD x1 and x2; every run trades",
               populations='feasible (logit-scale location and scale of the declared range)',
               contrasts=table, planned_n={c: {k: v['n'] for k, v in byk.items()} for c, byk in table.items()},
               c6=c6_table(), seconds=time.time() - t0)
    json.dump(out, open(out_path, 'w'), indent=1)
    return out


# ------------------------------------------------------------------------------------------------ the frozen plan
def _sha_file(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def pilot_seeds(cell):
    return Z.pilot_seeds(cell)


def confirmatory_seeds(cell, n):
    return Z.confirmatory_seeds(cell, n)


def _ucl80_sd(xs):
    """Normal-theory one-sided 80% upper limit of a standard deviation, used as a planning inflation rule."""
    n = len(xs)
    s = float(np.std(xs, ddof=1))
    return s * math.sqrt((n - 1) / stats.chi2.ppf(0.20, n - 1))


class PlanError(Exception):
    pass


def simulation_code():
    sys.path.insert(0, os.path.join(ROOT, 'sim'))
    import ac_sim02 as S                          # T5-1: the 0.2 driver's identity (the 0.1 driver needs the nested checkout)
    if os.path.realpath(S.CONFIG_PATH) != os.path.realpath(CFG_PATH):
        raise PlanError(f'the driver runs {S.CONFIG_PATH}; the planner plans under {CFG_PATH}')
    return hashlib.sha256(S.canon(S.CODE_ID).encode()).hexdigest()


def pilot_cohort(pilot_rows):
    """Round 7: the one cohort of a pilot (a pilot spanning cohorts, or without one, is refused)."""
    cohorts = {r.get('cohort') for r in pilot_rows}
    if len(cohorts) != 1 or not isinstance(next(iter(cohorts)), int):
        raise PlanError(f'the pilot must come from one cohort, not {sorted(map(str, cohorts))}')
    return cohorts.pop()


def validate_pilot(pilot_rows, profile, sim_code=None, expected_service=None):
    """The analysis's own validator on every pilot run, and exactly the declared pilot seeds per core cell. Round 7:
    one cohort, one service identity across the whole pilot (a model version that changes between pilot runs is
    refused, as it is within one), and the expected service when it is given."""
    pseudo = dict(model=dict(profile), simulation_code=sim_code or simulation_code(), periods=CFG['periods_per_run'],
                  pilot_seeds={c: pilot_seeds(c) for c in CORE}, cells={})
    pilot_cohort(pilot_rows)
    conflict = Z.SV.service_conflicts([r.get('served_by') or [] for r in pilot_rows])
    if conflict:
        raise PlanError(f'the pilot runs were served by conflicting reported {conflict}')
    by = {c: [] for c in CORE}
    for r in pilot_rows:
        if r.get('phase') != 'pilot':
            raise PlanError(f"not a pilot run: {r.get('cell')} {r.get('phase')} {r.get('seed')}")
        try:
            Z.check_run(r, pseudo, expected_service)
        except Z.AnalysisError as e:
            raise PlanError(f'pilot run refused: {e}')
        if r['cell'] not in by:
            raise PlanError(f"{r['cell']} is not a core cell")
        by[r['cell']].append(r)
    for c, rows in by.items():
        if sorted(r['seed'] for r in rows) != pilot_seeds(c):
            raise PlanError(f'{c}: the pilot must be exactly the declared pilot seeds {pilot_seeds(c)[0]}...')
    return {c: sorted(rows, key=lambda r: r['seed']) for c, rows in by.items()}


def _publish_once(path, obj):
    """Write to a temporary file, then link it into place: the plan either appears complete or not at all, and an
    existing plan is never replaced."""
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=d, prefix='.tmp-', suffix='.json')
    with os.fdopen(fd, 'w') as f:
        json.dump(obj, f, indent=1); f.flush(); os.fsync(f.fileno())
    try:
        os.link(tmp, path)
    except FileExistsError:
        raise PlanError(f'{path} exists: a frozen plan is never overwritten')
    finally:
        os.remove(tmp)


MAX_CALLS_PER_RUN = 3600                                  # 3,000 opportunities and a fifth more for retries


def plan_model(pilot_rows, profile, out_path, allocation_usd=None, spent_usd=0.0, diagnostics_usd=0.0,
               cost_per_run=None, draws=None, expected_service=None, screen_record_sha=None, execution_sha=None):
    """The frozen plan for one model (see the module docstring). cost_per_run: {cell: dollars per run measured in the
    pilot}; allocation_usd: the model's whole-campaign dollars; spent_usd: already spent (screen, pilot);
    diagnostics_usd: the reserve for the mandatory diagnostics; expected_service: the execution identity's (in
    production, the model directory's MODEL_STATE execution.expected_service); screen_record_sha and execution_sha:
    the cohort's screen record and execution identity (SCREEN_RESULT record_sha and the hash of MODEL_STATE's
    execution), which the plan records and approve_plan requires in production (round 7)."""
    if os.path.exists(out_path):
        raise PlanError(f'{out_path} exists: a frozen plan is never overwritten')
    if not os.path.exists(Z.FREEZE_MARKER):
        raise PlanError('the analysis is not frozen: no freeze marker')
    frozen = json.load(open(Z.FREEZE_MARKER))
    if frozen.get('analysis_code') != Z.analysis_code_hash():
        raise PlanError('the analysis code differs from the frozen analysis')
    sim_code = simulation_code()
    P = validate_pilot(pilot_rows, profile, sim_code, expected_service)
    cohort = pilot_cohort(pilot_rows)
    req, notes, detail = {c: [FLOOR] for c in CORE}, [], {}
    for c, (cells, m, gap, target) in CONTRASTS.items():
        comp_sd = float(E.values('ZI-C', WORLD[cells[0]], m).std())
        vals = [[r['measures'][m] for r in P[cell] if r['measures'][m] is not None] for cell in cells]
        trade = float(np.mean([r['measures']['traded'] for r in P[cells[0]]])) if m == 'abs_err' else 1.0
        if m == 'abs_err' and trade < A.AN['activity_share']:
            detail[c] = dict(disposition=f'pilot trading share {trade:.2f} is below the gate: expected unassessable; not sized')
            notes.append(f'{c}: not sized (participation)')
            continue
        sds = [max(comp_sd, _ucl80_sd(v)) if len(v) >= 2 else 2 * comp_sd for v in vals]
        try:
            r = size(c, sds[0], trade, sds[1] if c == 'C7' else None, draws=draws)
        except (E.PlanningInfeasible, E.PlanningNumerical) as e:
            detail[c] = dict(planning_sd=sds, trade_share=trade, n=None,
                             disposition=f'planning population not constructible ({type(e).__name__}: {e}); no power is '
                                         f'claimed and its cells take {GRID[-1]}')
            notes.append(f'{c}: planning population not constructible; its cells take {GRID[-1]} without a power claim')
            for cell in cells:
                req[cell].append(GRID[-1])
            continue
        detail[c] = dict(planning_sd=sds, trade_share=trade, **r)
        if r['n'] is None:
            notes.append(f'{c}: 80% not reached on the grid; its cells take {GRID[-1]} without a power claim')
        for cell in cells:
            req[cell].append(r['n'] or GRID[-1])
    lsu = P['LS-U']
    rate = max(float(np.mean([r['measures'][k] for r in lsu if r['measures'][k] is not None] or [1.0]))
               for k in ('exposure_share', 'realized_loss_share'))
    att = A.n_discipline_attainment(rate)
    detail['C6'] = dict(pilot_rate=rate, attainment=att,
                        power_all_or_nothing_scenario=(A.discipline_power_all_or_nothing(att, rate) if att else None))
    if att is None:
        notes.append('C6: the tolerance is not attainable at the pilot rate; LS-U takes the floor of 60')
    req['LS-U'].append(min(att or FLOOR, GRID[-1]))
    n = {c: min(max(v), GRID[-1]) for c, v in req.items()}
    cap, budget = None, None
    if allocation_usd is not None and cost_per_run is not None:
        budget = allocation_usd - spent_usd - diagnostics_usd
        cost = lambda L: sum(min(n[c], L) * cost_per_run[c] for c in CORE)          # noqa: E731
        if cost(GRID[-1]) > budget:
            fits = [L for L in GRID if cost(L) <= budget]
            if not fits:
                raise PlanError('even 60 runs per cell exceed the confirmatory budget: the model is dropped before any '
                                'confirmatory run and reported')
            cap = fits[-1]
            n = {c: min(v, cap) for c, v in n.items()}
            notes.append(f'the confirmatory budget binds: every cell is limited to {cap} runs')
    plan = dict(version='plan v5', model=dict(profile), periods=CFG['periods_per_run'], draws=draws or DRAWS, cohort=cohort,
                cells={c: dict(n=n[c], seeds=confirmatory_seeds(c, n[c])) for c in CORE},
                pilot_seeds={c: pilot_seeds(c) for c in CORE},
                comparator=dict(block=CFG['seed_blocks']['comparator_final'], runs_per_cell=CFG['comparator_runs_per_cell']),
                reserved_blocks=[CFG['seed_blocks']['development'], CFG['seed_blocks']['zip_training']],
                max_calls_per_run=MAX_CALLS_PER_RUN, analysis_code=frozen['analysis_code'], simulation_code=sim_code,
                screen_record_sha=screen_record_sha, execution_sha=execution_sha,
                budget=dict(allocation_usd=allocation_usd, spent_usd=spent_usd, diagnostics_usd=diagnostics_usd,
                            confirmatory_usd=budget, cost_per_run=cost_per_run, cap=cap),
                notes=notes, sizing=detail,
                identities=dict(planner=_sha_file(os.path.abspath(__file__)), simengine=_sha_file(E.__file__),
                                development_controls=_sha_file(E.RUNS_FILE),
                                pilot=[[r['cell'], r['seed'], r['trace_sha']] for c in CORE for r in P[c]]),
                frozen=time.time())
    plan['plan_sha'] = Z.plan_digest(plan)
    _publish_once(out_path, plan)
    return plan


if __name__ == '__main__':
    out = illustrate()
    print(json.dumps(dict(planned_n=out['planned_n'], c6=out['c6']), indent=1))
    print(f"done in {out['seconds']:.0f}s")
