#!/usr/bin/env python3
"""analyze.py v5: the model-level confirmatory analysis of spec Part A v2.7, section A10 (one model at a time;
round-5 to round-7 repairs).

Inputs:
  * the model's published run results (baseagent.production.llm_runner, the installed 0.2 framework), one per run: the run's manifest (model profile, cell, phase,
    seed, world, arm, tier, menu, cap, grid spacing, periods), its execution status (violations, replay), whether it
    is a fixture, its simulation identity (code_sha), and the run-level measures of ac_sim02.run_measures;
  * the comparator control runs of the final comparator block (arm, world, Q, grid_step, seed, violations, code_sha,
    measures);
  * the frozen plan (planner.plan_model) and, in production, the hash under which it was approved.
Checks before any inference, each an error that stops the analysis:
  * the plan (verify_plan): its own hash; the approved hash when one is given; its analysis code equal to the
    current code and to the analysis freeze marker (the identity covers analysis.py, analyze.py, analysis_v6.json, the installed
    framework's baseagent/production/service.py, K-e, and the experiment configuration the analysis reads, v16); its constants equal to the frozen configuration: the
    final comparator block and its 1,000 runs, five periods, the development and tuning blocks, the pilot seeds, and
    each cell's confirmatory seeds (the first n of its block) with n between 60 and 400; the cohort whose pilot it
    was made from;
  * every run (check_run, also used for pilots): the plan's model profile and simulation identity, not a fixture, a
    known cell and phase, the cell's manifest, no violation, replayed, finite measures inside their domains and
    consistent with one another (a run without trades has no price measures); a pilot run on its cell's pilot seeds,
    a confirmatory run on its cell's planned seeds; no run twice;
  * the comparators: every required cell holds exactly the frozen block, each seed once, from the plan's simulation
    identity, with no violation;
  * one upstream provider and model version throughout, where the reply metadata name them (runs on the other side
    of a change are another cohort, analysed only under their own plan); round 7: every run with a successful call
    reports each identity field at least once, every successful call of the decisions-only model reports both, and
    every reported value is the expected service recorded in the model's execution identity; the runs and the plan
    belong to one cohort, and the pilot runs are the ones the plan was made from;
  * round 7: the directory's diagnostic runs (the finer grid, LL-B-g1) and extension runs are validated in the same
    way against their own declared cells and seed blocks and reported beside the family (the finer-grid agreement
    and descriptive extension summaries), never inside it; any other run in the directory stops the analysis. K13:
    the temperature-zero cells are robustness runs (phase 'robustness'), validated the same way and listed apart
    from the extensions. Spec v3.0 (A10): their temperature-zero classifications and the robustness label of each of
    C1 to C5 and C8 are computed beside the family (robustness_report), and for the decisions-only model every
    returned choice in the runs' journals is checked against its recorded probabilities (decisions_only_argmax).
Rows are sorted by seed before any resampling. A planned cell with missing runs, including a cell with none, is not
analysed confirmatorily: its contrasts are 'not completed' and its runs, if any, are reported descriptively. Then the
eight contrasts, the cell labels, the collapse sensitivity of every claim that unseen collapsed runs could reverse,
and the descriptive outputs: the institution interaction and each cell's lower tail. Every bootstrap-based
classification is approximate; the sensitivity qualifier marks the claims most exposed to the specified
unseen-collapse scenario."""
import os, sys, json, hashlib, math, platform, collections, statistics as st
import numpy, scipy
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analysis as A
import baseagent.production.conformance                          # noqa: E402  (T5-1: the installed 0.2 framework)
from baseagent.production import service as SV, plans as PLANS    # noqa: E402  (the one service-identity rule, shared
                                                                  # with the coordinator, K9; where the approved plan
                                                                  # lies, K-d/B2)

CONFIG = os.path.join(ROOT, 'config', 'experiment1_v16.json')
CFG = json.load(open(CONFIG))
FREEZE_MARKER = os.path.join(ROOT, 'plan', 'ANALYSIS_FROZEN.json')          # tests point this elsewhere
# T5-1 departure of 24 Oct 2026 (plan/T5-1-DEPARTURE-jev-argmax-0.01.md): this version's own freeze. It supersedes the
# freeze above and names the plans it accepts although they were frozen under the superseded code, each with the
# departure that applies to it; any other plan still needs the analysis code it was frozen with. Never overwritten.
DEPARTURE_FREEZE = os.path.join(ROOT, 'plan', 'ANALYSIS_FROZEN_v7.json')    # tests point this elsewhere
def analysis_files():
    """The files of the analysis identity (read at call time, so a test can point CONFIG elsewhere)."""
    return (os.path.join(HERE, 'analysis.py'), os.path.join(HERE, 'analyze.py'),
            os.path.join(ROOT, 'config', 'analysis_v6.json'), CONFIG, os.path.abspath(SV.__file__))   # K-e
CORE = CFG['core_cells']
CELL = {c: CFG['llm_cells'][c] for c in CORE}
ARMS = CFG['arms']
REQUIRED = [('ZI-C', 'symmetric'), ('ZI-C', 'steep'), ('ZI-C', 'lopsided'), ('ZI-U', 'symmetric')] + \
           [(c, 'symmetric') for c in A.INFORMED]
R_EFF = tuple(A.AN['outcome_ranges']['efficiency']); R_ERR = tuple(A.AN['outcome_ranges']['abs_price_error'])
SHARES = ('zero_trade_share', 'extramarginal_share', 'realized_loss_share', 'inadmissible_share', 'exposure_share',
          'no_quote_share', 'take_rate', 'stop_capacity', 'stop_quiet', 'stop_turn_limit', 'wealth_below_start')
RUN_KEYS = ('cell', 'phase', 'seed', 'model', 'world', 'arm', 'tier', 'unconstrained', 'Q', 'grid_step', 'periods',
            'violations', 'replay', 'fixture', 'code_sha', 'measures', 'unreported', 'cohort')
SB = CFG['seed_blocks']
# K13 (R34; a harness-side change, for Kevin's review): the temperature-zero cells are the robustness cells, with their
# own phase 'robustness' (the harness's run_robustness), apart from the optional extensions; their seeds stay in
# seed_blocks.extensions. The robustness labels of A10 are not computed here: the runs are validated and listed.
def _robustness_spec(cfg):
    """(cells, runs) of the robustness cells, by the production layer's rule (llm_runner.robustness_spec; a test holds
    the two equal): seed_blocks.temperature_zero's cells and runs (v12); without it (v11), the extension blocks' cells
    declared at temperature 0, and extensions.runs."""
    sb = cfg['seed_blocks']
    tz = sb.get('temperature_zero')
    if tz is not None:
        return tuple(tz['cells']), tz.get('runs', sb['extensions']['runs'])
    return (tuple(k for k in sb['extensions'] if k != 'runs' and cfg['llm_cells'].get(k, {}).get('temperature') == 0),
            sb['extensions']['runs'])


ROBUSTNESS, ROBUSTNESS_RUNS = _robustness_spec(CFG)
EXTENSIONS = tuple(k for k in SB['extensions'] if k != 'runs' and k not in ROBUSTNESS)
UNIFORMITY_MANIFEST = baseagent.production.conformance.MANIFEST   # K13 (pinned; the installed wheel's copy, T5-1)
SIDE_PHASE = dict({SB['finer_grid']['cell']: 'diagnostic'}, **{c: 'extension' for c in EXTENSIONS},
                  **{c: 'robustness' for c in ROBUSTNESS})
QUALIFIER = ' [sensitive to the specified unseen-collapse scenario]'
GRID_MAX = 400


class AnalysisError(Exception):
    pass


def analysis_code_hash():
    """The analysis identity: the decision procedure, this driver, the decision settings, and the experiment
    configuration whose cell and arm definitions the driver reads (round 5: the configuration was missing)."""
    h = hashlib.sha256()
    for p in analysis_files():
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


def departure_for(plan):
    """T5-1 departure of 24 Oct 2026: the departure under which this version accepts a plan frozen under the superseded
    analysis code, or None. Accepted only when this version's freeze (DEPARTURE_FREEZE) records the current analysis
    code, supersedes exactly the code of the plan's own freeze (FREEZE_MARKER), and names the plan's hash with a
    departure record whose SHA-256 still matches; anything else is refused by verify_plan as before."""
    if not os.path.exists(DEPARTURE_FREEZE) or not os.path.exists(FREEZE_MARKER):
        return None
    dep, prior = json.load(open(DEPARTURE_FREEZE)), json.load(open(FREEZE_MARKER))
    if dep.get('analysis_code') != analysis_code_hash():
        return None
    sup = (dep.get('supersedes') or {}).get('analysis_code')
    if sup is None or sup != prior.get('analysis_code') or sup != plan.get('analysis_code'):
        return None
    for d in dep.get('departures') or []:
        if d.get('plan_sha') == plan.get('plan_sha'):
            rec = os.path.join(ROOT, d.get('record') or '')
            if not os.path.isfile(rec) or hashlib.sha256(open(rec, 'rb').read()).hexdigest() != d.get('record_sha256'):
                raise AnalysisError(f"the departure record for plan {plan.get('plan_sha', '')[:12]} is missing or changed")
            return d
    return None


def verify_plan(plan, approved_sha=None, check_code=True):
    """The frozen plan, checked against itself, its approval, the analysis freeze and the frozen configuration. A plan
    frozen under the superseded analysis code passes only under a recorded departure (departure_for)."""
    if plan.get('plan_sha') != plan_digest(plan):
        raise AnalysisError('the plan does not match its own hash: it was changed after it was frozen')
    if approved_sha is not None and plan['plan_sha'] != approved_sha:
        raise AnalysisError('the plan is not the approved plan')
    if check_code and departure_for(plan) is None:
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
    if not (isinstance(plan.get('cohort'), int) and not isinstance(plan['cohort'], bool) and plan['cohort'] >= 1):
        raise AnalysisError('the plan does not name the cohort whose pilot it was made from')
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


def side_seeds(cell):
    """The declared seeds of a diagnostic or extension cell."""
    if cell == SB['finer_grid']['cell']:
        return list(range(SB['finer_grid']['first'], SB['finer_grid']['first'] + SB['finer_grid']['runs']))
    runs = ROBUSTNESS_RUNS if cell in ROBUSTNESS else SB['extensions']['runs']           # K13
    return list(range(SB['extensions'][cell], SB['extensions'][cell] + runs))


def _check_identity(r, plan, tag, expected_service):
    """Round 7: the service identity of one run. Conflicting reported values within the run are refused; a run with a
    successful call must report each identity field at least once (a run with no identity evidence cannot be tied to
    the service); every successful call of the decisions-only model (no provider routing) must report both; every
    reported value must be the expected service of the model's execution identity, when one is given."""
    conflict = SV.service_conflicts([r.get('served_by') or []])
    if conflict:
        raise AnalysisError(f'{tag}: the run was served by conflicting reported {conflict}')
    un = r['unreported']
    if not isinstance(un, dict) or any(not (isinstance(un.get(k), int) and un[k] >= 0)
                                       for k in ('successful_receipts', 'identity_missing')):
        raise AnalysisError(f'{tag}: the run does not count its successful receipts and their identity reports')
    if 'jev_instruction' in plan['model'] and un['identity_missing']:
        raise AnalysisError(f"{tag}: {un['identity_missing']} successful calls of the decisions-only model did not report "
                            'both provider and model')
    rep = SV.reported(r.get('served_by') or [])
    if un['successful_receipts'] and not all(rep[f] for f in SV.FIELDS):
        raise AnalysisError(f'{tag}: no successful call of the run reported {[f for f in SV.FIELDS if not rep[f]]}')
    for pair in r.get('served_by') or []:
        bad = SV.unexpected_service(pair, expected_service)
        if bad:
            raise AnalysisError(f'{tag}: served by {pair}, not the expected service {expected_service}')


def _check_common(r, plan, tag, c, model, expected_service):
    if r['fixture']:
        raise AnalysisError(f'{tag} is a fixture run')
    if r['model'] != model:
        raise AnalysisError(f'{tag}: another model profile')
    if r['code_sha'] != plan['simulation_code']:
        raise AnalysisError(f"{tag}: made with another simulation identity than the plan's")
    _check_identity(r, plan, tag, expected_service)
    arm = ARMS[c['arm']]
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


def check_run(r, plan, expected_service=None):
    """One published core run (pilot or confirmatory) against the plan: identity, service, execution, measures and
    seed."""
    missing = [k for k in RUN_KEYS if k not in r]
    if missing:
        raise AnalysisError(f"run {r.get('cell')} {r.get('seed')}: missing {missing}")
    tag = f"{r['cell']} {r['phase']} {r['seed']}"
    if r['cell'] not in CELL or r['phase'] not in ('pilot', 'confirmatory'):
        raise AnalysisError(f'{tag}: unknown cell or phase')
    _check_common(r, plan, tag, CELL[r['cell']], plan['model'], expected_service)
    seeds = plan['pilot_seeds'][r['cell']] if r['phase'] == 'pilot' else plan['cells'][r['cell']]['seeds']
    if r['seed'] not in seeds:
        raise AnalysisError(f"{tag}: not a planned {r['phase']} seed of the cell")


def check_side_run(r, plan, expected_service=None, t0_model=None):
    """Round 7: one published diagnostic (finer grid), extension or (K13) robustness run, against its own declared
    cell, phase and seed block, with the same identity, service, execution and measure checks as a core run (a
    temperature-zero cell is the model's temperature-zero profile: `t0_model`, the one recorded at the directory's
    temperature-zero screen, when given; otherwise the plan's model at temperature 0)."""
    missing = [k for k in RUN_KEYS if k not in r]
    if missing:
        raise AnalysisError(f"run {r.get('cell')} {r.get('seed')}: missing {missing}")
    tag = f"{r['cell']} {r['phase']} {r['seed']}"
    if SIDE_PHASE.get(r['cell']) != r['phase']:
        raise AnalysisError(f'{tag}: unknown cell or phase')
    c = CFG['llm_cells'][r['cell']]
    model = plan['model']
    if 'temperature' in c:                                    # K13: haiku's t0 profile is the manifest's (R20)
        model = t0_model if t0_model is not None else dict(plan['model'], temperature=c['temperature'])
    _check_common(r, plan, tag, c, model, expected_service)
    if r['seed'] not in side_seeds(r['cell']):
        raise AnalysisError(f"{tag}: not a declared seed of the cell")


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


def _t0_model(st, plan):
    """K13: the temperature-zero profile the robustness runs must carry: the one recorded at the directory's t0 screen
    (MODEL_STATE extension_execution.profile). Where the pinned uniformity manifest lists the plan's model (its core
    entry), the recorded profile must be that model's t0 entry (and is that entry when none is recorded); a model the
    manifest does not list (fixtures; Jev, which has none) keeps the recorded profile, else the plan's model at
    temperature 0 (check_side_run)."""
    rec = (st.get('extension_execution') or {}).get('profile')
    if not os.path.exists(UNIFORMITY_MANIFEST):
        return rec
    entries = json.load(open(UNIFORMITY_MANIFEST)).get('models') or []
    name = next((e.get('model') for e in entries if e.get('condition') == 'core' and e.get('profile') == plan['model']), None)
    t0 = next((e.get('profile') for e in entries if name and e.get('model') == name and e.get('condition') == 't0'), None)
    if t0 is None:
        return rec
    if rec is not None and rec != t0:
        raise AnalysisError("the temperature-zero profile recorded at the directory's t0 screen is not the uniformity "
                            "manifest's t0 entry of the plan's model")
    return t0


def analyze_directory(out_dir, controls, check_code=True):
    """The production entry point (rounds 6 and 7): the model directory's approved plan of its current cohort,
    verified against its recorded hash; the expected service from the execution identity recorded in that cohort;
    the published runs of the plan's cohort, the core runs (pilot, confirmatory) analysed and the diagnostic and
    extension runs validated and reported beside the family; runs of other cohorts are excluded and counted; any
    other run stops the analysis."""
    st = json.load(open(os.path.join(out_dir, 'MODEL_STATE.json')))
    ap = st.get('approved_plan')
    if not ap:
        raise AnalysisError(f'{out_dir} has no approved plan')
    if ap.get('cohort') != st.get('cohort', 1):
        raise AnalysisError(f"the approved plan belongs to cohort {ap.get('cohort')}; the directory is in cohort {st.get('cohort', 1)}")
    expected = (st.get('execution') or {}).get('expected_service')
    if not expected:
        raise AnalysisError(f'{out_dir} records no execution identity for this cohort: the expected service is unknown')
    try:                              # K-d/B2: relative to the model directory; an absolute path only as legacy
        plan = json.load(open(PLANS.resolve_plan_path(out_dir, ap, plan_digest)))
    except PLANS.PlanPathError as e:
        raise AnalysisError(str(e)) from None
    ex = hashlib.sha256(json.dumps(st['execution'], sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    if plan.get('execution_sha') is not None and plan['execution_sha'] != ex:
        raise AnalysisError('the plan names another execution identity than the one recorded in this cohort')
    rows = []
    for fn in sorted(os.listdir(out_dir)):
        if fn.endswith('.result.json'):
            rows.append(json.load(open(os.path.join(out_dir, fn))))
    mine = [r for r in rows if r.get('cohort') == ap.get('cohort')]
    core = [r for r in mine if r.get('cell') in CELL and r.get('phase') in ('pilot', 'confirmatory')]
    side = [r for r in mine if r.get('cell') in SIDE_PHASE]
    other = [r for r in mine if r not in core and r not in side]
    if other:
        raise AnalysisError(f"the directory holds runs of no declared kind: {[(r.get('cell'), r.get('phase'), r.get('seed')) for r in other[:3]]}")
    t0_status = dict(outcome=ap.get('t0_screen_outcome'))                     # spec v3.0, A10: recorded at the approval
    if t0_status['outcome'] in ('passed', 'failed'):
        sp = os.path.join(out_dir, 'SCREEN_RESULT.t0.json')
        if os.path.isfile(sp):
            sr = json.load(open(sp))
            t0_status.update({k: sr.get(k) for k in ('passed', 'unusable', 'prompts', 'cutoff')})
    elif t0_status['outcome'] == 'not completed':
        t0_status['reason'] = (st.get('t0_screen_closed') or {}).get('reason')
    dep = departure_for(plan)                     # T5-1 departure of 24 Oct 2026 (plan/T5-1-DEPARTURE-jev-argmax-0.01.md)
    unit = (dep or {}).get('argmax_reporting_unit', 0.0)
    argmax = decisions_only_argmax(out_dir, mine, unit) if 'jev_instruction' in plan['model'] else None  # before inference
    out = analyze_model(core, controls, plan, approved_sha=ap['sha'], check_code=check_code, expected_service=expected,
                        side_runs=side, t0_model=_t0_model(st, plan), t0_status=t0_status)              # K13; v3.0
    out['runs_of_other_cohorts_excluded'] = len(rows) - len(mine)
    if argmax is not None:
        out['decisions_only_argmax'] = argmax
    if dep is not None:
        out['departure'] = dict(label=dep.get('label'), record=dep.get('record'), record_sha256=dep.get('record_sha256'),
                                plan_frozen_under=plan.get('analysis_code'), analyzed_under=analysis_code_hash())
    return out


def _finer_grid(side_rows, core_ll_b, controls, plan):
    """The mandatory finer-grid diagnostic (spec A6), reported beside the family: the spacing-1 estimate of (LLM price
    error minus ZI-C price error) in the lopsided world must lie on the same side of 0 and of minus the materiality
    as the confirmatory spacing-5 estimate (point-estimate agreement, not an independent replication). The ZI-C
    spacing-1 comparator is the final block's finer-grid cell."""
    cell = SB['finer_grid']['cell']
    rows = [r for r in side_rows if r['cell'] == cell]
    if not rows:
        return dict(status='not run')
    lo, hi = plan['comparator']['block']
    zic1 = [r['measures']['abs_err'] for r in controls if r['arm'] == 'ZI-C' and r['world'] == 'lopsided'
            and r['Q'] is None and r.get('grid_step') == 1 and lo <= r['seed'] <= hi and r['measures']['abs_err'] is not None]
    zic5 = [r['measures']['abs_err'] for r in controls if r['arm'] == 'ZI-C' and r['world'] == 'lopsided'
            and r['Q'] is None and r.get('grid_step', 5) == 5 and lo <= r['seed'] <= hi and r['measures']['abs_err'] is not None]
    llm1 = [r['measures']['abs_err'] for r in rows if r['measures']['abs_err'] is not None]
    llm5 = [m['abs_err'] for m in core_ll_b if m['abs_err'] is not None]
    base = dict(runs=len(rows), planned=SB['finer_grid']['runs'])
    if not (zic1 and zic5 and llm1 and llm5):
        return dict(base, agree=None, note='unavailable: no defined price errors in a required sample')
    d1, d5 = float(st.mean(llm1) - st.mean(zic1)), float(st.mean(llm5) - st.mean(zic5))
    sgn = lambda x: (x > 0) - (x < 0)                                                   # noqa: E731
    mat = A.AN['price_materiality']
    return dict(base, d_spacing_5=d5, d_spacing_1=d1, agree=(sgn(d1) == sgn(d5) and (d1 <= -mat) == (d5 <= -mat)),
                note='point-estimate agreement, not an independent replication')


def _extensions(side_rows):
    out = {}
    for c in EXTENSIONS:
        rows = [r['measures'] for r in side_rows if r['cell'] == c]
        if rows:
            errs = [m['abs_err'] for m in rows if m['abs_err'] is not None]
            out[c] = dict(runs=len(rows), planned=SB['extensions']['runs'], eff_mean=st.mean(m['eff'] for m in rows),
                          abs_err_mean=(st.mean(errs) if errs else None),
                          trading_share=st.mean(m['traded'] for m in rows), note='descriptive; outside the family')
    return out


def _robustness(side_rows):
    """K13: the temperature-zero robustness runs found, per cell (each validated by check_side_run). Only their count:
    the temperature-zero classification and the robustness labels of A10 are not computed here."""
    return {c: dict(runs=sum(1 for r in side_rows if r['cell'] == c), planned=ROBUSTNESS_RUNS,
                    note='for the temperature-zero robustness labels of A10; not classified here')
            for c in ROBUSTNESS if any(r['cell'] == c for r in side_rows)}


# ---------------------------------------------------------------- spec v3.0, A10: the temperature-zero robustness labels
T0_CELL_OF = {'C1': 'LS-B-t0', 'C2': 'LS-B-t0', 'C8': 'LS-B-t0', 'C3': 'LT-B-t0', 'C4': 'LT-B-t0', 'C5': 'LL-B-t0'}
NO_T0_CELL = ('C6', 'C7')
_THREE = frozenset({'equivalent', 'materially higher', 'materially lower'})
RESOLVED = {'C1': _THREE, 'C2': _THREE, 'C3': _THREE, 'C4': _THREE,
            'C5': frozenset({'adds materially', 'adds', 'subtracts'}),
            'C8': frozenset({'outperforms all informed controls'})}
_CENTERING = ' (centering only)'


def base_class(cls):
    """A classification without C5's centering-only qualifier, which notes a failed safeguard, not another class."""
    return cls[:-len(_CENTERING)] if isinstance(cls, str) and cls.endswith(_CENTERING) else cls


def resolved(contrast, cls):
    return base_class(cls) in RESOLVED.get(contrast, ())


IMPLIES = {'C5': frozenset({('adds materially', 'adds')})}   # spec v3.1, A10: (stronger, weaker); D <= -5 implies D < 0


def robustness_label(contrast, t1_cls, t0_cls):
    """The A10 label of one contrast whose temperature-zero cell is complete: 'agrees at T=0' (both resolved, and the
    T=0 class is the T=1 class or implies it), 'not contradicted at T=0' (the T=0 result unresolved, or resolved the
    same way but weaker: C5's "adds" against a T=1 "adds materially"), 'temperature-dependent' (both resolved, and the
    T=0 class neither is, implies nor is implied by the T=1 class). Spec v3.1 (Kevin, 2 October, on Jim's note): C5's
    verdicts are nested, "adds materially" implying "adds"; the three-way classes and C8's are disjoint, so for them
    the rule is unchanged. An unresolved, unassessable or not-shown temperature-1 result has no claim to qualify: the
    confirmatory result stays as it is and the temperature-zero classification is reported beside it as
    description."""
    if isinstance(t1_cls, str) and t1_cls.startswith('not completed'):
        return 'T=1 not completed'
    if not resolved(contrast, t1_cls):
        return 'no T=1 claim to qualify; the T=0 result is description'
    if not resolved(contrast, t0_cls):
        return 'not contradicted at T=0'
    one, zero = base_class(t1_cls), base_class(t0_cls)
    nested = IMPLIES.get(contrast, frozenset())
    if zero == one or (zero, one) in nested:
        return 'agrees at T=0'
    if (one, zero) in nested:
        return 'not contradicted at T=0'
    return 'temperature-dependent'


def _three_rows(rows, comp, key, delta, bounds):
    """C1 to C4's procedure on any rows: efficiency directly; the price error only when at least 80% of runs traded."""
    if key == 'abs_err' and sum(r['traded'] for r in rows) < A.AN['activity_share'] * len(rows):
        return dict(kind='three_way', runs=len(rows), runs_trading=sum(r['traded'] for r in rows),
                    classification='unassessable: fewer than 80% of runs traded')
    return A.three_way(_col(rows, key), _col(comp, key), delta, bounds=bounds)


def robustness_report(C, side_runs, ctrl, plan, t0_status=None):
    """Spec v3.0, A10. Each of C1 to C5 and C8 is classified again, by the same procedure and against the same
    comparators, on the model's temperature-zero cell of the same world (T0_CELL_OF), and labelled against its
    temperature-1 classification (robustness_label). C6 and C7 have no temperature-zero cell. The decisions-only
    model has no T=0 variant. A chat model whose temperature-zero screen failed, was closed as not completed, or has
    no recorded outcome, or whose cell is incomplete, is not checked at T=0, with the reason. Labels qualify
    confirmatory results and never create a claim."""
    out = dict(labels={}, t0_classifications={}, cells={}, t0_screen=t0_status,
               note='beside the family, never inside it: the labels qualify confirmatory results and create no claim')
    if 'jev_instruction' in plan['model']:
        out['labels'] = {c: 'no T=0 variant' for c in list(T0_CELL_OF) + list(NO_T0_CELL)}
        return out
    for c in NO_T0_CELL:
        out['labels'][c] = 'no temperature-zero cell'
    oc = (t0_status or {}).get('outcome')
    if oc == 'failed':
        s = t0_status
        why = (f"the temperature-zero screen failed: {s.get('unusable')} unusable replies in {s.get('prompts')} "
               f"(the pass rule allows at most {s.get('cutoff')})")
    elif oc == 'not completed':
        why = f"the temperature-zero screen was not completed: {t0_status.get('reason')}"
    elif oc != 'passed':
        why = 'the temperature-zero screen has no recorded outcome'
    else:
        why = None
    if why is not None:
        for c in T0_CELL_OF:
            out['labels'][c] = 'not checked at T=0: ' + why
        return out
    rows = {cell: [r['measures'] for r in sorted((r for r in side_runs if r['cell'] == cell and r['phase'] == 'robustness'),
                                                 key=lambda r: r['seed'])]
            for cell in set(T0_CELL_OF.values())}
    for cell, rs in rows.items():
        out['cells'][cell] = dict(runs=len(rs), required=ROBUSTNESS_RUNS, declared=cell in ROBUSTNESS)
    dE, dP = A.AN['delta_efficiency'], A.AN['delta_price_equivalence']
    world = {'LS-B-t0': 'symmetric', 'LT-B-t0': 'steep', 'LL-B-t0': 'lopsided'}
    for c, cell in T0_CELL_OF.items():
        if cell not in ROBUSTNESS:
            out['labels'][c] = f'not checked at T=0: {cell} is not declared in the configuration'
            continue
        rs = rows[cell]
        if len(rs) < ROBUSTNESS_RUNS:
            out['labels'][c] = f'not checked at T=0: {cell} has {len(rs)} of {ROBUSTNESS_RUNS} runs'
            continue
        comp = ctrl[('ZI-C', world[cell])]
        if c in ('C1', 'C3'):
            k = _three_rows(rs, comp, 'eff', dE, R_EFF)
        elif c in ('C2', 'C4'):
            k = _three_rows(rs, comp, 'abs_err', dP, R_ERR)
        elif c == 'C5':
            k = A.price_discovery(rs, comp, bounds=R_ERR)
        else:
            k = A.outperforms_all(_col(rs, 'eff'), {x: _col(ctrl[(x, 'symmetric')], 'eff') for x in A.INFORMED},
                                  bounds=R_EFF)
        out['t0_classifications'][c] = k
        out['labels'][c] = robustness_label(c, C[c]['classification'], k['classification'])
    return out


def decisions_only_argmax(out_dir, rows, unit=0.0):
    """Spec v3.1, A10: every usable reply of the decisions-only model in the runs' journals (each journal verified
    against the hash its result records) must return a choice with the highest recorded probability (ties allowed);
    a choice with a lower probability stops the analysis. A usable reply without a recorded choice or distribution, or
    whose choice the distribution does not list, is counted as unverifiable and reported. The check fails closed (Jim's
    note of 2 October, adopted by Kevin): a usable reply missing its recorded choice is unverifiable, never skipped, so
    a renamed field cannot pass unseen; and if the runs hold usable replies but none could be checked, the analysis
    stops.
    T5-1 departure of 24 Oct 2026 (plan/T5-1-DEPARTURE-jev-argmax-0.01.md): with `unit` (the API's reporting unit,
    0.01, given only under that recorded departure) a choice at most one unit below the highest probability is counted
    per phase and cell instead of stopping, and the strict check's verdict is reported beside it; anything lower still
    stops. Without it (unit 0) the check is the registered one."""
    checked = unverifiable = 0
    within = collections.Counter()
    for r in rows:
        jp = os.path.join(out_dir, os.path.basename(r.get('journal') or ''))
        if not r.get('journal') or not os.path.isfile(jp):
            raise AnalysisError(f"{r.get('cell')} {r.get('seed')}: the run's journal is missing")
        data = open(jp, 'rb').read()
        if hashlib.sha256(data).hexdigest() != r.get('journal_sha'):
            raise AnalysisError(f"{r.get('cell')} {r.get('seed')}: the journal does not match the hash its result records")
        for line in data.decode('utf-8').splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if not isinstance(rec, dict) or rec.get('j') != 'recv':
                continue
            meta = rec.get('meta') if isinstance(rec.get('meta'), dict) else {}
            if meta.get('reply_invalid') or not rec.get('reply'):
                continue                                             # an unusable reply: nothing returned to check
            dist, draw = meta.get('distribution'), meta.get('draw')
            if 'draw' not in meta or not isinstance(dist, dict) or not dist or draw not in dist:
                unverifiable += 1                                    # fails closed: counted, never skipped
                continue
            top = max(dist.values())
            if dist[draw] < top - 1e-12:
                if not (unit and dist[draw] >= top - unit - 1e-9):
                    raise AnalysisError(f"{r.get('cell')} {r.get('seed')} request {rec.get('rid')}: the decisions-only "
                                        f"model returned {draw!r}, which is not an argmax of its recorded probabilities"
                                        + (f" within {unit}" if unit else ""))
                within[(r.get('phase'), r.get('cell'))] += 1
            checked += 1
    if unverifiable and not checked:
        raise AnalysisError(f"the decisions-only model's runs hold {unverifiable} usable replies and none could be "
                            "checked against its recorded probabilities (a missing or renamed choice or distribution)")
    out = dict(replies_checked=checked, unverifiable=unverifiable,
               note='every checked choice is an argmax of its recorded probabilities (ties allowed)')
    if unit:
        n = sum(within.values())
        out.update(reporting_unit=unit, below_argmax_within_unit=n,
                   below_argmax_by_phase_cell={f'{ph} {c}': v for (ph, c), v in sorted(within.items(), key=str)},
                   strict_check=(f'stops: {n} of {checked} checked replies returned an option below the argmax'
                                 if n else 'passes'),
                   note=f'every checked choice is within {unit} (one reporting unit) of the highest recorded probability; '
                        'the registered check is strict (see strict_check); T5-1 departure of 24 Oct 2026')
    return out


def analyze_model(runs, controls, plan, approved_sha=None, check_code=True, exploratory=False, expected_service=None,
                  side_runs=(), t0_model=None, t0_status=None):
    """Round 6: the approved plan hash is required; without it the analysis runs only when explicitly labelled
    exploratory. Round 7: the runs (and the side runs) must belong to the plan's cohort, every reported service value
    must be the expected service when one is given, the pilot runs present must be the ones the plan was made from,
    and the side runs are checked against their own declared cells and seeds."""
    if approved_sha is None and not exploratory:
        raise AnalysisError('the approved plan hash is required (analyze_directory loads it); an analysis without it '
                            'must be labelled exploratory')
    verify_plan(plan, approved_sha, check_code)
    _check_plan(plan)
    side_runs = list(side_runs)
    seen = set()
    conflict = SV.service_conflicts([r.get('served_by') or [] for r in runs + side_runs])
    if conflict:
        raise AnalysisError(f'the runs were served by conflicting reported {conflict}: analyse each cohort separately')
    if len({r.get('cohort') for r in runs + side_runs}) > 1:
        raise AnalysisError('the runs belong to more than one cohort')
    if any(r.get('cohort') != plan['cohort'] for r in runs + side_runs):
        raise AnalysisError(f"the runs do not belong to the plan's cohort {plan['cohort']}")
    for r in runs:
        check_run(r, plan, expected_service)
        k = (r['cell'], r['phase'], r['seed'])
        if k in seen:
            raise AnalysisError(f'{k} appears twice')
        seen.add(k)
    for r in side_runs:
        check_side_run(r, plan, expected_service, t0_model)
        k = (r['cell'], r['phase'], r['seed'])
        if k in seen:
            raise AnalysisError(f'{k} appears twice')
        seen.add(k)
    pilot = [r for r in runs if r['phase'] == 'pilot']
    cited = {(c, s): t for c, s, t in (plan.get('identities') or {}).get('pilot') or []}
    if cited and any(cited.get((r['cell'], r['seed'])) != r.get('trace_sha') for r in pilot):
        raise AnalysisError('a pilot run present is not the run the plan was made from')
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
    return dict(model=plan['model'], plan_sha=plan['plan_sha'], exploratory=bool(exploratory),
                cohort=plan['cohort'], inference=A.AN['inference'], contrasts=C, labels=labels,
                collapse_sensitivity=sens, interaction=inter, lower_tail=tail, incomplete_cells=desc,
                pilot_runs_excluded=len(pilot), expected_service=expected_service,
                side_runs=dict(finer_grid=_finer_grid(side_runs, M['LL-B'], controls, plan),
                               extensions=_extensions(side_runs), robustness=_robustness(side_runs),
                               note='reported beside the family, never inside it'),
                robustness=robustness_report(C, side_runs, ctrl, plan, t0_status),                   # spec v3.0, A10
                analysis_code=analysis_code_hash(),
                runtime={'python': platform.python_version(), 'numpy': numpy.__version__, 'scipy': scipy.__version__})
