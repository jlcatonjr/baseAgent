#!/usr/bin/env python3
"""analyze.py v4: the model-level confirmatory analysis of spec Part A v2.4, section A10 (one model at a time;
round-5 repairs).

Inputs:
  * the model's published run results (llm_runner.py), one per run: the run's manifest (model profile, cell, phase,
    seed, world, arm, tier, menu, cap, grid spacing, periods), its execution status (violations, replay), whether it
    is a fixture, its simulation identity (code_sha), and the run-level measures of ac_sim.run_measures;
  * the comparator control runs of the final comparator block (arm, world, Q, grid_step, seed, violations, code_sha,
    measures);
  * the frozen plan (planner.plan_model) and, in production, the hash under which it was approved.
Checks before any inference, each an error that stops the analysis:
  * the plan (verify_plan): its own hash; the approved hash when one is given; its analysis code equal to the
    current code and to the analysis freeze marker (the identity covers analysis.py, analyze.py, analysis_v4.json
    and the experiment configuration the analysis reads); its constants equal to the frozen configuration: the
    final comparator block and its 1,000 runs, five periods, the development and tuning blocks, the pilot seeds, and
    each cell's confirmatory seeds (the first n of its block) with n between 60 and 400;
  * every run (check_run, also used for pilots): the plan's model profile and simulation identity, not a fixture, a
    known cell and phase, the cell's manifest, no violation, replayed, finite measures inside their domains and
    consistent with one another (a run without trades has no price measures); a pilot run on its cell's pilot seeds,
    a confirmatory run on its cell's planned seeds; no run twice;
  * the comparators: every required cell holds exactly the frozen block, each seed once, from the plan's simulation
    identity, with no violation;
  * one upstream provider and model version throughout, where the reply metadata name them (runs on the other side
    of a change are another cohort, analysed only under their own plan).
Rows are sorted by seed before any resampling. A planned cell with missing runs, including a cell with none, is not
analysed confirmatorily: its contrasts are 'not completed' and its runs, if any, are reported descriptively. Then the
eight contrasts, the cell labels, the collapse sensitivity of every claim that unseen collapsed runs could reverse,
and the descriptive outputs: the institution interaction and each cell's lower tail. Every bootstrap-based
classification is approximate; the sensitivity qualifier marks the claims most exposed to the specified
unseen-collapse scenario."""
import os, sys, json, hashlib, math, platform, statistics as st
import numpy, scipy
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analysis as A

CONFIG = os.path.join(ROOT, 'config', 'experiment1_v8.json')
CFG = json.load(open(CONFIG))
FREEZE_MARKER = os.path.join(ROOT, 'plan', 'ANALYSIS_FROZEN.json')          # tests point this elsewhere
CORE = CFG['core_cells']
CELL = {c: CFG['llm_cells'][c] for c in CORE}
ARMS = CFG['arms']
REQUIRED = [('ZI-C', 'symmetric'), ('ZI-C', 'steep'), ('ZI-C', 'lopsided'), ('ZI-U', 'symmetric')] + \
           [(c, 'symmetric') for c in A.INFORMED]
R_EFF = tuple(A.AN['outcome_ranges']['efficiency']); R_ERR = tuple(A.AN['outcome_ranges']['abs_price_error'])
SHARES = ('zero_trade_share', 'extramarginal_share', 'realized_loss_share', 'inadmissible_share', 'exposure_share',
          'no_quote_share', 'take_rate', 'stop_capacity', 'stop_quiet', 'stop_turn_limit', 'wealth_below_start')
RUN_KEYS = ('cell', 'phase', 'seed', 'model', 'world', 'arm', 'tier', 'unconstrained', 'Q', 'grid_step', 'periods',
            'violations', 'replay', 'fixture', 'code_sha', 'measures')
QUALIFIER = ' [sensitive to the specified unseen-collapse scenario]'
GRID_MAX = 400


class AnalysisError(Exception):
    pass


def analysis_code_hash():
    """The analysis identity: the decision procedure, this driver, the decision settings, and the experiment
    configuration whose cell and arm definitions the driver reads (round 5: the configuration was missing)."""
    h = hashlib.sha256()
    for p in (os.path.join(HERE, 'analysis.py'), os.path.join(HERE, 'analyze.py'),
              os.path.join(ROOT, 'config', 'analysis_v4.json'), CONFIG):
        h.update(hashlib.sha256(open(p, 'rb').read()).digest())
    return h.hexdigest()


def plan_digest(plan):
    return hashlib.sha256(json.dumps({k: v for k, v in plan.items() if k != 'plan_sha'}, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


def pilot_seeds(cell):
    b = CFG['seed_blocks']['pilot']; k = CORE.index(cell)
    return [b['first'] + b['per_cell_offset'] * k + i for i in range(b['runs'])]


def confirmatory_seeds(cell, n):
    b = CFG['seed_blocks']['confirmatory']; k = CORE.index(cell)
    return [b['first'] + b['per_cell_offset'] * k + i for i in range(n)]


def verify_plan(plan, approved_sha=None, check_code=True):
    """The frozen plan, checked against itself, its approval, the analysis freeze and the frozen configuration."""
    if plan.get('plan_sha') != plan_digest(plan):
        raise AnalysisError('the plan does not match its own hash: it was changed after it was frozen')
    if approved_sha is not None and plan['plan_sha'] != approved_sha:
        raise AnalysisError('the plan is not the approved plan')
    if check_code:
        if plan.get('analysis_code') != analysis_code_hash():
            raise AnalysisError('the analysis code differs from the code the plan was frozen with')
        if not os.path.exists(FREEZE_MARKER) or json.load(open(FREEZE_MARKER)).get('analysis_code') != plan['analysis_code']:
            raise AnalysisError('the plan was not frozen under the recorded analysis freeze')
    sb = CFG['seed_blocks']
    want = dict(comparator=dict(block=sb['comparator_final'], runs_per_cell=CFG['comparator_runs_per_cell']),
                periods=CFG['periods_per_run'], reserved_blocks=[sb['development'], sb['zip_training']],
                pilot_seeds={c: pilot_seeds(c) for c in CORE})
    diff = [k for k, v in want.items() if plan.get(k) != v]
    if diff:
        raise AnalysisError(f'the plan departs from the frozen configuration in {diff}')
    if sorted(plan.get('cells', {})) != sorted(CORE):
        raise AnalysisError(f'the plan must list exactly the core cells {CORE}')
    for c in CORE:
        n = plan['cells'][c]['n']
        if not A.AN['min_confirmatory_runs_per_cell'] <= n <= GRID_MAX or plan['cells'][c]['seeds'] != confirmatory_seeds(c, n):
            raise AnalysisError(f'{c}: the plan needs between 60 and 400 runs on the first seeds of its block')
    if not isinstance(plan.get('simulation_code'), str) or len(plan['simulation_code']) != 64:
        raise AnalysisError('the plan does not name the simulation identity it was frozen with')
    return plan


def _col(rows, k):
    return [r[k] for r in rows]


def _check_plan(plan):
    conf, pil = [], []
    for c in CORE:
        conf += plan['cells'][c]['seeds']; pil += plan['pilot_seeds'][c]
    if len(set(conf)) != len(conf) or len(set(pil)) != len(pil) or set(conf) & set(pil):
        raise AnalysisError('a seed is shared between cells, or between pilot and confirmatory runs')
    for blo, bhi in [plan['comparator']['block']] + plan['reserved_blocks']:
        if any(blo <= x <= bhi for x in conf + pil):
            raise AnalysisError(f'a planned seed lies in the reserved block {blo}-{bhi}')


def _finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def check_run(r, plan):
    """One published run (pilot or confirmatory) against the plan: identity, execution, measures and seed."""
    missing = [k for k in RUN_KEYS if k not in r]
    if missing:
        raise AnalysisError(f"run {r.get('cell')} {r.get('seed')}: missing {missing}")
    tag = f"{r['cell']} {r['phase']} {r['seed']}"
    if r['fixture']:
        raise AnalysisError(f'{tag} is a fixture run')
    if r['model'] != plan['model']:
        raise AnalysisError(f'{tag}: another model profile')
    if r['code_sha'] != plan['simulation_code']:
        raise AnalysisError(f"{tag}: made with another simulation identity than the plan's")
    if r.get('provider_drift'):
        raise AnalysisError(f'{tag}: the run spans a change of provider or model version')
    if r['cell'] not in CELL or r['phase'] not in ('pilot', 'confirmatory'):
        raise AnalysisError(f'{tag}: unknown cell or phase')
    c = CELL[r['cell']]; arm = ARMS[c['arm']]
    want = dict(world=c['world'], arm=c['arm'], tier=arm['tier'], unconstrained=arm['unconstrained'], Q=c['Q'],
                grid_step=c['grid_step'], periods=plan['periods'])
    diff = {k: (v, r[k]) for k, v in want.items() if r[k] != v}
    if diff:
        raise AnalysisError(f'{tag}: the run is not the cell it claims: {diff}')
    if r['violations'] or r['replay'] != 'ok':
        raise AnalysisError(f'{tag}: invalid execution (violations {r["violations"]}, replay {r["replay"]})')
    m = r['measures']
    for k, v in m.items():
        if v is not None and not _finite(v):
            raise AnalysisError(f'{tag}: measure {k} is not a finite number ({v!r})')
    lo_eff = -math.inf if arm['unconstrained'] else R_EFF[0]
    if m.get('eff') is None or not (lo_eff - A.TOL <= m['eff'] <= R_EFF[1] + A.TOL):
        raise AnalysisError(f"{tag}: efficiency {m.get('eff')} outside its domain")
    if m['abs_err'] is not None and not (R_ERR[0] - A.TOL <= m['abs_err'] <= R_ERR[1] + A.TOL):
        raise AnalysisError(f"{tag}: price error {m['abs_err']} outside the declared range")
    for k in SHARES:
        if m.get(k) is not None and not (-A.TOL <= m[k] <= 1 + A.TOL):
            raise AnalysisError(f'{tag}: {k} {m[k]} outside [0, 1]')
    if m['traded'] not in (0, 1) or (m['traded'] == 1) != (m['abs_err'] is not None) or \
            (m['traded'] == 0 and m.get('trades', 0) != 0) or m.get('trades', 0) < 0:
        raise AnalysisError(f'{tag}: trading status, trades and price measures disagree')
    seeds = plan['pilot_seeds'][r['cell']] if r['phase'] == 'pilot' else plan['cells'][r['cell']]['seeds']
    if r['seed'] not in seeds:
        raise AnalysisError(f"{tag}: not a planned {r['phase']} seed of the cell")


def _comparators(controls, plan):
    lo, hi = plan['comparator']['block']
    ctrl = {}
    for arm, world in REQUIRED:
        rows = [r for r in controls if r['arm'] == arm and r['world'] == world and r['Q'] is None
                and r.get('grid_step', 5) == 5 and lo <= r['seed'] <= hi]
        seeds = [r['seed'] for r in rows]
        if len(seeds) != len(set(seeds)):
            raise AnalysisError(f'comparator {arm} {world}: a seed appears more than once')
        if set(seeds) != set(range(lo, hi + 1)):
            raise AnalysisError(f'comparator {arm} {world}: {len(seeds)} of the {hi - lo + 1} block runs present')
        if any(r.get('violations') or r['measures'].get('violations') for r in rows):
            raise AnalysisError(f'comparator {arm} {world}: a run has a violation')
        if any(r.get('code_sha') != plan['simulation_code'] for r in rows):
            raise AnalysisError(f"comparator {arm} {world}: made with another simulation identity than the plan's")
        ctrl[(arm, world)] = [r['measures'] for r in sorted(rows, key=lambda r: r['seed'])]
    return ctrl


def analyze_model(runs, controls, plan, approved_sha=None, check_code=True):
    verify_plan(plan, approved_sha, check_code)
    _check_plan(plan)
    seen = set()
    served = {json.dumps(r.get('served_by') or None) for r in runs}
    if len(served) > 1 or any(r.get('provider_drift') for r in runs):
        raise AnalysisError('the runs were served by different providers or model versions: analyse each side '
                            'separately')
    for r in runs:
        check_run(r, plan)
        k = (r['cell'], r['phase'], r['seed'])
        if k in seen:
            raise AnalysisError(f'{k} appears twice')
        seen.add(k)
    pilot = [r for r in runs if r['phase'] == 'pilot']
    by_cell = {c: sorted((r for r in runs if r['phase'] == 'confirmatory' and r['cell'] == c), key=lambda r: r['seed'])
               for c in CORE}
    incomplete = {c: dict(present=len(rows), planned=plan['cells'][c]['n'],
                          missing=sorted(set(plan['cells'][c]['seeds']) - {r['seed'] for r in rows}))
                  for c, rows in by_cell.items() if len(rows) < plan['cells'][c]['n']}
    ctrl = _comparators(controls, plan)
    M = {c: [r['measures'] for r in rows] for c, rows in by_cell.items()}
    dE, dP = A.AN['delta_efficiency'], A.AN['delta_price_equivalence']

    def done(*cells):
        return all(c not in incomplete for c in cells)

    def not_completed(*cells):
        return dict(classification='not completed: ' + '; '.join(
            f"{c} has {incomplete[c]['present']} of {incomplete[c]['planned']} planned runs" for c in cells if c in incomplete))

    def price3(cell, world):
        rows = M[cell]
        if sum(r['traded'] for r in rows) < A.AN['activity_share'] * len(rows):
            return dict(kind='three_way', runs=len(rows), runs_trading=sum(r['traded'] for r in rows),
                        classification='unassessable: fewer than 80% of runs traded')
        return A.three_way(_col(rows, 'abs_err'), _col(ctrl[('ZI-C', world)], 'abs_err'), dP, bounds=R_ERR)

    C = {}
    C['C1'] = A.three_way(_col(M['LS-B'], 'eff'), _col(ctrl[('ZI-C', 'symmetric')], 'eff'), dE, bounds=R_EFF) \
        if done('LS-B') else not_completed('LS-B')
    C['C2'] = price3('LS-B', 'symmetric') if done('LS-B') else not_completed('LS-B')
    C['C3'] = A.three_way(_col(M['LT-B'], 'eff'), _col(ctrl[('ZI-C', 'steep')], 'eff'), dE, bounds=R_EFF) \
        if done('LT-B') else not_completed('LT-B')
    C['C4'] = price3('LT-B', 'steep') if done('LT-B') else not_completed('LT-B')
    C['C5'] = A.price_discovery(M['LL-B'], ctrl[('ZI-C', 'lopsided')], bounds=R_ERR) if done('LL-B') \
        else not_completed('LL-B')
    C['C6'] = A.discipline(M['LS-U'], ctrl[('ZI-U', 'symmetric')]) if done('LS-U') else not_completed('LS-U')
    C['C7'] = A.three_way(_col(M['LS-B'], 'eff'), _col(M['LS-A'], 'eff'), dE, bounds=R_EFF) \
        if done('LS-B', 'LS-A') else not_completed('LS-B', 'LS-A')
    C['C7']['direction'] = 'Tier B minus Tier A'
    C['C8'] = A.outperforms_all(_col(M['LS-B'], 'eff'), {c: _col(ctrl[(c, 'symmetric')], 'eff') for c in A.INFORMED},
                                bounds=R_EFF) if done('LS-B') else not_completed('LS-B')

    # collapse sensitivity of every efficiency claim that unseen collapsed LLM runs could reverse
    sens = {}

    def mean_eff(cell):
        return st.mean(_col(M[cell], 'eff'))
    for c, cell in (('C1', 'LS-B'), ('C3', 'LT-B')):
        k = C[c].get('classification')
        if k == 'equivalent':
            sens[c] = A.collapse_sensitivity(C[c]['equivalence_interval'][0], -dE, mean_eff(cell), len(M[cell]))
        elif k == 'materially higher':
            sens[c] = A.collapse_sensitivity(C[c]['directional_interval'][0], dE, mean_eff(cell), len(M[cell]))
    k7 = C['C7'].get('classification')
    if k7 in ('equivalent', 'materially higher', 'materially lower'):
        s7 = {}
        if k7 in ('equivalent', 'materially higher'):             # collapses in LS-B lower Tier B minus Tier A
            lo = C['C7']['equivalence_interval'][0] if k7 == 'equivalent' else C['C7']['directional_interval'][0]
            s7['LS-B'] = A.collapse_sensitivity(lo, -dE if k7 == 'equivalent' else dE, mean_eff('LS-B'), len(M['LS-B']))
        if k7 in ('equivalent', 'materially lower'):              # collapses in LS-A raise it
            hi = C['C7']['equivalence_interval'][1] if k7 == 'equivalent' else C['C7']['directional_interval'][1]
            s7['LS-A'] = A.collapse_sensitivity(-hi, -dE if k7 == 'equivalent' else dE, mean_eff('LS-A'), len(M['LS-A']))
        sens['C7'] = dict(s7, sensitive=any(v['sensitive'] for v in s7.values()))
    if C['C8'].get('classification') == 'outperforms all informed controls':
        low = min(v['lower'] for v in C['C8']['per_control'].values())
        sens['C8'] = A.collapse_sensitivity(low, 0.0, mean_eff('LS-B'), len(M['LS-B']))

    def qualify(label, *cs):
        return label + (QUALIFIER if any(sens.get(c, {}).get('sensitive') for c in cs) else '')
    labels = {'LS-B': (qualify(A.cell_label(C['C1']['classification'], C['C2']['classification']), 'C1')
                       if done('LS-B') else 'not completed'),
              'LT-B': (qualify(A.cell_label(C['C3']['classification'], C['C4']['classification']), 'C3')
                       if done('LT-B') else 'not completed'),
              'LL-B': 'price: ' + C['C5']['classification'],
              'LS-U': 'discipline: ' + C['C6']['classification'],
              'Tier B minus Tier A (LS-B against LS-A)': qualify(C['C7']['classification'], 'C7'),
              'LS-B against the informed controls': qualify(C['C8']['classification'], 'C8')}
    inter = None
    parts = [M['LS-B'], M['LS-U'], ctrl[('ZI-C', 'symmetric')], ctrl[('ZI-U', 'symmetric')]]
    if done('LS-B', 'LS-U') and all(len(p) >= 2 for p in parts):
        means = [st.mean(_col(p, 'eff')) for p in parts]
        se = math.sqrt(sum(st.variance(_col(p, 'eff')) / len(p) for p in parts))
        est = (means[0] - means[1]) - (means[2] - means[3])
        inter = dict(estimate=est, ci95=(est - 1.96 * se, est + 1.96 * se), note='descriptive; outside the family')
    tail, desc = {}, {}
    for c, rows in M.items():
        if not rows:
            continue
        comp = sorted(_col(ctrl[('ZI-C', CELL[c]['world'])], 'eff'))
        p01 = comp[max(0, int(0.01 * len(comp)) - 1)]
        effs = _col(rows, 'eff')
        tail[c] = dict(n=len(rows), mean=st.mean(effs), minimum=min(effs),
                       runs_below_comparator_1st_percentile=sum(1 for e in effs if e < p01))
        if c in incomplete:
            desc[c] = dict(incomplete[c], eff_mean=st.mean(effs), note='descriptive only')
    for c in incomplete:
        desc.setdefault(c, dict(incomplete[c], eff_mean=None, note='no runs'))
    return dict(model=plan['model'], plan_sha=plan['plan_sha'], inference=A.AN['inference'], contrasts=C, labels=labels,
                collapse_sensitivity=sens, interaction=inter, lower_tail=tail, incomplete_cells=desc,
                pilot_runs_excluded=len(pilot), analysis_code=analysis_code_hash(),
                runtime={'python': platform.python_version(), 'numpy': numpy.__version__, 'scipy': scipy.__version__})
