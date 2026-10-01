#!/usr/bin/env python3
"""Tests for analysis.py v4, analyze.py v5 and planner.py v5 (round-3 to round-7 repairs). Run: python3 test_analysis.py.
The round-4 witnesses are regressions here: the planner's price units, the C6 all-or-nothing power not being a
worst case, and the model-level driver refusing mislabelled treatments, invalid runs, duplicated or partial
comparator blocks and overlapping seed blocks."""
import os, sys, copy, math, random, warnings
import numpy as np
from scipy import stats
warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analysis as A
import analyze as Z

RNG = np.random.default_rng(7)
R_EFF, R_ERR = (0.0, 1.0), (0.0, 100.0)


def m(eff, err=None, traded=1, trades=8.0, rms=2.0, expo=0.0, loss=0.0):
    return dict(eff=eff, abs_err=err, traded=traded, trades=trades, rms_err=rms, exposure_share=expo,
                realized_loss_share=loss)


def normal(mu, sd, n, lo=0.0, hi=1.0):
    return list(np.clip(RNG.normal(mu, sd, n), lo, hi))


# ------------------------------------------------------------------------------------ guards, ranges, fallbacks
def test_missing_and_single_observations_are_unassessable():
    ctrl = normal(1.5, 0.5, 1000, 0, 100)
    assert A.three_way([None] * 60, ctrl, 2.0, bounds=R_ERR)['classification'].startswith('unassessable')
    assert A.three_way([None] * 59 + [1.5], ctrl, 2.0, bounds=R_ERR)['classification'].startswith('unassessable')


def test_degenerate_samples_use_the_conservative_bounds():
    r = A.three_way([1.0] * 60, [1.0] * 60, 0.02, bounds=R_EFF)
    assert r['classification'] == 'unresolved' and r['method'].startswith('distribution-free')
    r = A.three_way([0.0] * 60, normal(0.952, 0.019, 1000), 0.02, bounds=R_EFF)
    assert r['classification'] == 'materially lower'
    r = A.three_way([0.95] * 60, [0.95] * 1000, 0.02, bounds=R_EFF)            # the rare-failure sample: no claim
    assert r['classification'] == 'unresolved'


def test_the_range_is_required_and_never_clipped():
    x, y = [1.5] * 60, [1.0, 2.0] * 500                                         # round 4: the planner's price units
    assert A.three_way(x, y, 2.0, bounds=R_ERR)['classification'] == 'unresolved'
    try:
        A.three_way(x, y, 2.0)
        raise AssertionError('a contrast without its range was accepted')
    except TypeError:
        pass
    try:
        A.three_way(x, y, 2.0, bounds=R_EFF)                                     # price errors on the efficiency range
        raise AssertionError('observations outside the declared range were clipped')
    except A.AnalysisRangeError:
        pass


def test_ordinary_samples_use_bootstrap_t():
    r = A.three_way(normal(0.952, 0.02, 120), normal(0.952, 0.019, 1000), 0.02, bounds=R_EFF)
    assert r['method'] == 'bootstrap-t' and r['classification'] == 'equivalent'


def test_c8_needs_every_declared_control():
    x = normal(0.99, 0.01, 60)
    full = {c: normal(0.95, 0.02, 1000) for c in A.INFORMED}
    assert A.outperforms_all(x, {}, bounds=R_EFF)['classification'].startswith('unassessable')
    part = dict(full); part.pop('GD')
    assert A.outperforms_all(x, part, bounds=R_EFF)['classification'].startswith('unassessable')
    assert A.outperforms_all(x, dict(full, extra=full['GD']), bounds=R_EFF)['classification'].startswith('unassessable')
    assert A.outperforms_all(x, full, bounds=R_EFF)['classification'] == 'outperforms all informed controls'
    tie = {c: [300 / 408] * 1000 for c in A.INFORMED}
    assert A.outperforms_all([300 / 408] * 60, tie, bounds=R_EFF)['classification'] == 'not shown'


def test_c6_disciplined_needs_both_the_tolerance_and_the_benchmark():
    llm = [m(0.9, expo=v, loss=v) for v in np.clip(RNG.normal(0.04, 0.01, 300), 0, 1)]
    weak = [m(0.9, expo=v, loss=v) for v in np.clip(RNG.normal(0.05, 0.01, 1000), 0, 1)]   # a benchmark below 10%
    assert A.discipline(llm, weak)['classification'] == 'not shown'
    strong = [m(0.9, expo=0.24, loss=0.81) for _ in range(1000)]
    assert A.discipline(llm, strong)['classification'] == 'disciplined'
    assert A.discipline([m(0.9)] * 30, strong)['classification'] == 'partly disciplined'
    assert A.discipline([m(0.0, traded=0)] * 30, strong)['classification'].startswith('unassessable')


def test_c6_attainment_and_the_all_or_nothing_scenario_is_not_a_worst_case():
    assert A.n_discipline_attainment(0.0) == 55 and A.n_discipline_attainment(0.02) == 113
    base = A.discipline_power_all_or_nothing(113, 0.02)
    assert abs(base - 0.60598) < 1e-4
    n, a = 113, A.LEVEL / 2

    def power_two_point(low, high, p_high):                                      # exact binomial, as in round 4
        k = max((j for j in range(n + 1) if A.kl_ucb((low * (n - j) + high * j) / n, n, a) < 0.1), default=-1)
        return float(stats.binom.cdf(k, n, p_high)) if k >= 0 else 0.0
    assert abs(power_two_point(0.0, 0.5, 0.04) - 0.52631) < 1e-4
    assert abs(power_two_point(0.003, 1.0, 17 / 997) - 0.42395) < 1e-4 < base


def test_collapse_sensitivity():
    s = A.collapse_sensitivity(-0.005, -0.02, 0.952, 60)
    assert abs(s['tipping_share'] - 0.015 / 0.952) < 1e-12 and s['sensitive']
    assert abs(s['probability_unseen'] - (1 - 0.015 / 0.952) ** 60) < 1e-12
    assert not A.collapse_sensitivity(-0.005, -0.02, 0.952, 400)['sensitive']


def test_cell_labels_name_an_unresolved_companion():
    L = A.cell_label
    assert L('equivalent', 'equivalent') == 'follows'
    assert L('materially higher', 'equivalent') == 'adds'
    assert L('materially higher', 'materially lower') == 'adds'
    assert L('materially higher', 'unresolved') == 'adds on efficiency; price unresolved'
    assert L('materially lower', 'unassessable: fewer than 80% of runs traded') == 'subtracts on efficiency; price unassessable'
    assert L('materially higher', 'materially higher') == 'mixed'
    assert L('equivalent', 'unresolved') == 'follows on efficiency; price unresolved'
    assert L('unresolved', 'unresolved') == 'unresolved'


# ------------------------------------------------------------------------------------ the model-level driver
import tempfile, json as _json
PROFILE = {'provider': 'scripted', 'slug': 'test', 'temperature': 1.0, 'max_tokens': 8}
N = {'LS-B': 60, 'LT-B': 400, 'LL-B': 60, 'LS-A': 60, 'LS-U': 60}
SIM = 'c0de' * 16
_MARK = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
_json.dump({'analysis_code': Z.analysis_code_hash()}, _MARK); _MARK.close()
Z.FREEZE_MARKER = _MARK.name                                                     # the tests' own analysis freeze


def seal(plan):
    plan = dict(plan); plan.pop('plan_sha', None)
    plan['plan_sha'] = Z.plan_digest(plan)
    return plan


def _plan(n=N):
    cells = {c: dict(n=n[c], seeds=Z.confirmatory_seeds(c, n[c])) for c in Z.CORE}
    return seal(dict(version='plan v5', model=PROFILE, periods=5, cells=cells, cohort=1,
                     pilot_seeds={c: Z.pilot_seeds(c) for c in Z.CORE},
                     comparator=dict(block=[300001, 301000], runs_per_cell=1000),
                     reserved_blocks=[[100001, 101000], [5001, 5200]], analysis_code=Z.analysis_code_hash(),
                     simulation_code=SIM, max_calls_per_run=3600))


def _controls():
    rows = []
    spec = {('ZI-C', 'symmetric'): (0.952, 0.019, 1.5, 1.1), ('ZI-C', 'steep'): (0.893, 0.040, 1.9, 1.4),
            ('ZI-C', 'lopsided'): (0.974, 0.007, 11.8, 1.7), ('ZI-U', 'symmetric'): (0.074, 0.0, 2.2, 1.5),
            ('TAKE', 'symmetric'): (0.884, 0.031, 1.5, 1.1), ('ZIP', 'symmetric'): (0.898, 0.085, 6.6, 3.0),
            ('ZIP-posted', 'symmetric'): (0.867, 0.077, 6.6, 3.0), ('ZIP-tuned', 'symmetric'): (0.950, 0.038, 3.5, 2.0),
            ('GD', 'symmetric'): (0.981, 0.012, 1.5, 1.0)}
    for (arm, world), (me, se, mp, sp) in spec.items():
        for i, (e, p) in enumerate(zip(normal(me, se, 1000), normal(mp, sp, 1000, 0, 100))):
            meas = m(e, p, expo=(0.24 if arm == 'ZI-U' else 0.0), loss=(0.81 if arm == 'ZI-U' else 0.0))
            rows.append(dict(arm=arm, world=world, Q=None, grid_step=5, seed=300001 + i, violations={}, code_sha=SIM,
                             measures=meas))
    return rows


def _row(cell, phase, seed, meas):
    c = Z.CELL[cell]; arm = Z.ARMS[c['arm']]
    return dict(cell=cell, phase=phase, seed=seed, model=PROFILE, world=c['world'], arm=c['arm'], tier=arm['tier'],
                unconstrained=arm['unconstrained'], Q=c['Q'], grid_step=c['grid_step'], periods=5, violations=0,
                replay='ok', fixture=False, code_sha=SIM, measures=meas, served_by=[['host-a', 'v1']], cohort=1,
                unreported=dict(provider=0, model=0, receipts_with_meta=1, successful_receipts=1, identity_missing=0))


def _runs(plan):
    out = []
    gen = {'LS-B': lambda n: zip(normal(0.952, 0.019, n), normal(1.5, 1.1, n, 0, 100)),
           'LT-B': lambda n: zip(normal(0.893, 0.040, n), normal(1.9, 1.4, n, 0, 100)),
           'LL-B': lambda n: zip(normal(0.974, 0.007, n), normal(3.0, 1.0, n, 0, 100)),
           'LS-A': lambda n: zip(normal(0.952, 0.019, n), normal(1.5, 1.1, n, 0, 100)),
           'LS-U': lambda n: zip(normal(0.95, 0.02, n), normal(1.5, 1.1, n, 0, 100))}
    for c in Z.CORE:
        kw = dict(rms=1.0, trades=12.0) if c == 'LL-B' else {}
        for seed, (e, p) in zip(plan['cells'][c]['seeds'], gen[c](plan['cells'][c]['n'])):
            out.append(_row(c, 'confirmatory', seed, m(e, p, **kw)))
    for seed in plan['pilot_seeds']['LS-B']:
        out.append(_row('LS-B', 'pilot', seed, m(0.5, 30.0)))
    return out


PLAN = _plan(); RUNS = _runs(PLAN); CTRL = _controls()


def refused(runs=RUNS, ctrl=CTRL, plan=PLAN, **kw):
    try:
        Z.analyze_model(runs, ctrl, plan, approved_sha=plan['plan_sha'], **kw)
    except Z.AnalysisError:
        return True
    return False


def test_analyze_model_end_to_end():
    rep = Z.analyze_model(RUNS, CTRL, PLAN, approved_sha=PLAN['plan_sha'])
    lab = rep['labels']
    assert lab['LS-B'] == 'follows' + Z.QUALIFIER, lab                                   # 60 runs: sensitive
    assert lab['LT-B'] == 'follows', lab                                                  # 400 runs: not sensitive
    assert lab['LL-B'] == 'price: adds materially', lab
    assert lab['LS-U'] == 'discipline: disciplined', lab
    assert lab['Tier B minus Tier A (LS-B against LS-A)'].startswith('equivalent'), lab
    assert rep['inference'].startswith('every bootstrap-based classification is approximate')
    assert lab['LS-B against the informed controls'] == 'not shown', lab
    assert rep['pilot_runs_excluded'] == 10 and rep['incomplete_cells'] == {}
    s = rep['collapse_sensitivity']['C1']
    assert 0 < s['tipping_share'] < 0.03 and s['probability_unseen'] > 0.05
    assert rep['contrasts']['C7']['direction'] == 'Tier B minus Tier A'


def test_row_order_does_not_change_the_analysis():
    shuffled = list(RUNS); random.Random(3).shuffle(shuffled)
    c_shuf = list(CTRL); random.Random(4).shuffle(c_shuf)
    a, b = (Z.analyze_model(RUNS, CTRL, PLAN, approved_sha=PLAN['plan_sha']),
            Z.analyze_model(shuffled, c_shuf, PLAN, approved_sha=PLAN['plan_sha']))
    assert a['contrasts']['C1']['equivalence_interval'] == b['contrasts']['C1']['equivalence_interval']
    assert a['labels'] == b['labels']


def test_analyze_model_refuses_mislabelled_or_invalid_runs():
    def mutate(**kw):
        r = copy.deepcopy(RUNS)
        for x in r:
            if x['cell'] == 'LS-B' and x['phase'] == 'confirmatory':
                x.update(kw); break
        return r
    for kw in (dict(world='lopsided'), dict(arm='LLM-B-U'), dict(unconstrained=True), dict(Q=5), dict(grid_step=1),
               dict(periods=2), dict(tier='A'), dict(violations=3), dict(replay='mismatch'), dict(fixture=True),
               dict(model=dict(PROFILE, slug='other')), dict(phase='exploratory'), dict(seed=5)):
        assert refused(runs=mutate(**kw)), kw
    r = copy.deepcopy(RUNS); r[0]['measures']['eff'] = 1.2
    assert refused(runs=r)
    r = copy.deepcopy(RUNS); r[0]['measures']['abs_err'] = 150.0
    assert refused(runs=r)
    r = copy.deepcopy(RUNS); r[0]['measures']['eff'] = -0.1                      # negative only in LS-U
    assert refused(runs=r)
    lsu = next(i for i, x in enumerate(RUNS) if x['cell'] == 'LS-U')
    r = copy.deepcopy(RUNS); r[lsu]['measures']['eff'] = -0.1
    assert not refused(runs=r)
    assert refused(runs=RUNS + [copy.deepcopy(RUNS[0])])                          # the same run twice
    r = copy.deepcopy(RUNS); r[0]['served_by'] = [['host-a', 'v2']]
    assert refused(runs=r)                                                        # a provider or version drift
    assert refused(plan=dict(PLAN, analysis_code='0' * 64))


def test_analyze_model_refuses_partial_duplicated_or_invalid_comparators():
    zic = [c for c in CTRL if (c['arm'], c['world']) == ('ZI-C', 'symmetric')]
    rest = [c for c in CTRL if (c['arm'], c['world']) != ('ZI-C', 'symmetric')]
    assert refused(ctrl=CTRL + copy.deepcopy(CTRL))                               # every record twice
    assert refused(ctrl=rest + zic[:2])                                           # two rows only
    assert refused(ctrl=rest + [copy.deepcopy(zic[i % 2]) for i in range(1000)])  # two seeds repeated
    assert refused(ctrl=[c for c in CTRL if c['arm'] != 'GD'])
    bad = copy.deepcopy(CTRL); bad[0]['violations'] = {'crossing': 1}
    assert refused(ctrl=bad)


def test_analyze_model_refuses_overlapping_seed_blocks():
    for mutate in (lambda p: p['cells']['LS-A'].update(seeds=list(p['cells']['LS-B']['seeds'])),   # shared (C7)
                   lambda p: p['cells']['LS-B']['seeds'].__setitem__(0, 300001),                  # comparator block
                   lambda p: p['cells']['LS-A']['seeds'].__setitem__(0, p['pilot_seeds']['LS-B'][0]),
                   lambda p: p['cells']['LT-B']['seeds'].__setitem__(0, 100500),                  # development block
                   lambda p: p['comparator'].update(runs_per_cell=2)):
        p = copy.deepcopy(PLAN); mutate(p)
        assert refused(plan=seal(p))


def test_the_plan_must_be_the_frozen_approved_plan_of_the_frozen_configuration():
    """Round 5: an arbitrary plan hash, a plan changed after freezing (with or without a new hash), a two-run or
    development-block comparator, a shrunk cell, a plan other than the approved one, and runs or comparators of
    another simulation identity are all refused; the experiment configuration is part of the analysis identity."""
    assert refused(plan=dict(PLAN, plan_sha='this is not a hash'))
    p = copy.deepcopy(PLAN); p['comparator'] = dict(block=[300001, 300002], runs_per_cell=2)
    two = [c for c in CTRL if c['seed'] <= 300002]
    assert refused(ctrl=two, plan=p) and refused(ctrl=two, plan=seal(p))
    p = copy.deepcopy(PLAN); p['comparator'] = dict(block=[100001, 101000], runs_per_cell=1000)
    dev = [dict(c, seed=c['seed'] - 200000) for c in CTRL]
    assert refused(ctrl=dev, plan=seal(p))
    p = copy.deepcopy(PLAN); p['cells']['LT-B'] = dict(n=60, seeds=Z.confirmatory_seeds('LT-B', 60)); p = seal(p)
    sub = [r for r in RUNS if not (r['cell'] == 'LT-B' and r['seed'] not in p['cells']['LT-B']['seeds'])]
    Z.analyze_model(sub, CTRL, p, exploratory=True)                               # a self-consistent plan analyses as exploratory...
    try:
        Z.analyze_model(sub, CTRL, p)                                             # ...but not unlabelled without its approval
        raise AssertionError('an unapproved plan was analysed without the exploratory label')
    except Z.AnalysisError:
        pass
    try:
        Z.analyze_model(sub, CTRL, p, approved_sha=PLAN['plan_sha'])              # ...but not as the approved plan
        raise AssertionError('a plan other than the approved one was analysed')
    except Z.AnalysisError:
        pass
    r = copy.deepcopy(RUNS); r[0]['code_sha'] = 'b' * 64
    assert refused(runs=r)
    c2 = copy.deepcopy(CTRL); c2[0]['code_sha'] = 'b' * 64
    assert refused(ctrl=c2)
    p = copy.deepcopy(PLAN); p['analysis_code'] = '0' * 64
    assert refused(plan=seal(p))
    saved = Z.CONFIG
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
        cfg = _json.load(open(saved)); cfg['quote_turns_per_period'] = 3; _json.dump(cfg, f)
    try:
        before = Z.analysis_code_hash(); Z.CONFIG = f.name
        assert Z.analysis_code_hash() != before                                   # the configuration is in the identity
    finally:
        Z.CONFIG = saved


def test_measures_must_be_finite_and_consistent():
    for mutate in (lambda m_: m_.update(eff=float('nan')), lambda m_: m_.update(abs_err=float('inf')),
                   lambda m_: m_.update(traded=0), lambda m_: m_.update(abs_err=None), lambda m_: m_.update(trades=-1.0)):
        r = copy.deepcopy(RUNS); mutate(r[0]['measures'])
        assert refused(runs=r)


def test_a_cell_with_no_runs_is_reported_as_not_completed():
    rep = Z.analyze_model([r for r in RUNS if r['cell'] != 'LS-U'], CTRL, PLAN, approved_sha=PLAN['plan_sha'])
    assert rep['incomplete_cells']['LS-U']['present'] == 0 and len(rep['incomplete_cells']['LS-U']['missing']) == 60
    assert rep['labels']['LS-U'].startswith('discipline: not completed')


def test_an_incomplete_cell_is_not_analysed_confirmatorily():
    runs = [r for r in RUNS if not (r['cell'] == 'LS-U' and r['seed'] >= PLAN['cells']['LS-U']['seeds'][50])]
    rep = Z.analyze_model(runs, CTRL, PLAN, approved_sha=PLAN['plan_sha'])
    assert rep['contrasts']['C6']['classification'].startswith('not completed')
    assert rep['labels']['LS-U'].startswith('discipline: not completed')
    assert rep['incomplete_cells']['LS-U']['present'] == 50 and len(rep['incomplete_cells']['LS-U']['missing']) == 10
    assert rep['interaction'] is None and rep['labels']['LS-B'].startswith('follows')


def _pilot(rng, lsb=None, sim=None):
    import planner as PL
    base = {'LS-B': (0.952, 0.02), 'LT-B': (0.893, 0.04), 'LL-B': (0.974, 0.01), 'LS-A': (0.95, 0.02), 'LS-U': (0.9, 0.03)}
    rows = []
    for c in Z.CORE:
        for i, seed in enumerate(PL.pilot_seeds(c)):
            mu, sd = base[c]
            e = lsb[i] if (lsb is not None and c == 'LS-B') else float(np.clip(rng.normal(mu, sd), 0, 1))
            meas = m(e, float(np.clip(rng.normal(3.0 if c == 'LL-B' else 1.5, 1.0), 0, 100)), expo=0.0, loss=0.0)
            rows.append(dict(_row(c, 'pilot', seed, meas), code_sha=sim or PL.simulation_code(), trace_sha='0' * 64))
    return rows


def test_plan_model_freezes_a_plan_the_analysis_accepts():
    import planner as PL
    rng = np.random.default_rng(11)
    pilot = _pilot(rng)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'plan.json')
        plan = PL.plan_model(pilot, PROFILE, path, draws=12)
        assert Z.verify_plan(_json.load(open(path)))['plan_sha'] == plan['plan_sha']
        assert all(plan['cells'][c]['n'] >= 60 for c in Z.CORE) and plan['cells']['LS-U']['n'] == 60
        assert plan['simulation_code'] == PL.simulation_code() and plan['analysis_code'] == Z.analysis_code_hash()
        try:
            PL.plan_model(pilot, PROFILE, path, draws=12)
            raise AssertionError('a frozen plan was overwritten')
        except PL.PlanError:
            pass
        sim = PL.simulation_code()
        runs = [dict(_row(c, 'confirmatory', s_, m(float(np.clip(rng.normal(0.95, 0.02), 0, 1)), 1.5)), code_sha=sim)
                for c in Z.CORE for s_ in plan['cells'][c]['seeds']]
        ctrl = [dict(r, code_sha=sim) for r in CTRL]
        rep = Z.analyze_model(runs + pilot, ctrl, plan, approved_sha=plan['plan_sha'])
        assert rep['plan_sha'] == plan['plan_sha'] and rep['incomplete_cells'] == {}
        binds = sum(v['n'] for v in plan['cells'].values()) > 300
        capped = PL.plan_model(pilot, PROFILE, os.path.join(tmp, 'capped.json'), draws=12, allocation_usd=300.0 + 80.0,
                               spent_usd=50.0, diagnostics_usd=30.0, cost_per_run={c: 1.0 for c in Z.CORE})
        assert binds and capped['budget']['confirmatory_usd'] == 300.0 and capped['budget']['cap'] == 60
        try:                                                                      # the reviewer's $300 example
            PL.plan_model(pilot, PROFILE, os.path.join(tmp, 'no.json'), draws=12, allocation_usd=300.0, spent_usd=50.0,
                          diagnostics_usd=30.0, cost_per_run={c: 1.0 for c in Z.CORE})
            raise AssertionError('a model that cannot afford 60 runs per cell after the pilot was planned')
        except PL.PlanError:
            pass


def test_the_planner_refuses_invalid_pilots_and_survives_impossible_ones():
    import planner as PL
    rng = np.random.default_rng(12)
    with tempfile.TemporaryDirectory() as tmp:
        bad = _pilot(rng)
        bad[0].update(world='lopsided', unconstrained=True, Q=5, periods=2); bad[0]['measures']['eff'] = 1.2
        try:
            PL.plan_model(bad, PROFILE, os.path.join(tmp, 'bad.json'), draws=8)
            raise AssertionError('a pilot run of another cell was accepted')
        except PL.PlanError:
            pass
        wrong = _pilot(rng, sim='d' * 64)
        try:
            PL.plan_model(wrong, PROFILE, os.path.join(tmp, 'wrong.json'), draws=8)
            raise AssertionError('a pilot of another simulation identity was accepted')
        except PL.PlanError:
            pass
        plan = PL.plan_model(_pilot(rng, lsb=[0.0] + [0.95] * 9), PROFILE, os.path.join(tmp, 'collapse.json'), draws=8)
        assert 'not constructible' in plan['sizing']['C1']['disposition'] and plan['cells']['LS-B']['n'] == 400
        saved = Z.FREEZE_MARKER; Z.FREEZE_MARKER = os.path.join(tmp, 'none.json')
        try:
            PL.plan_model(_pilot(rng), PROFILE, os.path.join(tmp, 'unfrozen.json'), draws=8)
            raise AssertionError('a plan was made before the analysis was frozen')
        except PL.PlanError:
            pass
        finally:
            Z.FREEZE_MARKER = saved


def test_the_service_rule_cohorts_and_the_required_approval():
    """Round 6: one service-identity rule (experiments/agenticcapital_production/service.py, in the pinned harness) per
    run and across runs, a missing report is evidence of neither agreement nor disagreement; one cohort; the approved
    plan loaded by the production entry point."""
    r = copy.deepcopy(RUNS); r[0]['served_by'] = [['host-a', 'v1'], [None, 'v1']]
    assert not refused(runs=r)                                                   # a harmless reporting gap
    r = copy.deepcopy(RUNS)
    for x in r:
        x['served_by'] = [['host-a', 'v1'], ['host-a', 'v2']]
    assert refused(runs=r)                                                        # every run spans two versions
    r = copy.deepcopy(RUNS); r[0]['served_by'] = [['host-b', None]]
    assert refused(runs=r)                                                        # another reported provider
    r = copy.deepcopy(RUNS); r[-1]['cohort'] = 2
    assert refused(runs=r)                                                        # two cohorts
    import tempfile, json
    with tempfile.TemporaryDirectory() as tmp:
        pp = os.path.join(tmp, 'plan.json'); json.dump(PLAN, open(pp, 'w'))
        json.dump(dict(approved_plan=dict(sha=PLAN['plan_sha'], path=pp, cohort=1), cohort=1, execution=EXEC),
                  open(os.path.join(tmp, 'MODEL_STATE.json'), 'w'))
        for i, x in enumerate(RUNS + [dict(RUNS[0], cohort=2)]):
            json.dump(x, open(os.path.join(tmp, f'{i}.result.json'), 'w'))
        rep = Z.analyze_directory(tmp, CTRL)
        assert rep['runs_of_other_cohorts_excluded'] == 1 and rep['exploratory'] is False and rep['cohort'] == 1


# ------------------------------------------------------------------------------------ round 7
EXEC = dict(expected_service={'provider': 'host-a', 'model': 'v1'})


def _side(cell, phase, seed, model=PROFILE, **kw):
    c = Z.CFG['llm_cells'][cell]; arm = Z.ARMS[c['arm']]
    return dict(RUNS[0], cell=cell, phase=phase, seed=seed, model=model, world=c['world'], arm=c['arm'], tier=arm['tier'],
                unconstrained=arm['unconstrained'], Q=c['Q'], grid_step=c['grid_step'], **kw)


def _directory(tmp, rows, state=None):
    import json
    pp = os.path.join(tmp, 'plan.json'); json.dump(PLAN, open(pp, 'w'))
    json.dump(state or dict(approved_plan=dict(sha=PLAN['plan_sha'], path=pp, cohort=1), cohort=1, execution=EXEC),
              open(os.path.join(tmp, 'MODEL_STATE.json'), 'w'))
    for i, x in enumerate(rows):
        json.dump(x, open(os.path.join(tmp, f'{i}.result.json'), 'w'))


def test_identity_evidence_and_the_expected_service_are_required():
    """Round 7 (R7.7): a run with successful calls but no reported provider or model has no identity evidence; every
    successful call of the decisions-only model must report both; every reported value must be the expected service
    (a dated version suffix of the slug is the same model)."""
    r = copy.deepcopy(RUNS); r[0]['served_by'] = []
    assert refused(runs=r)
    r = copy.deepcopy(RUNS); r[0]['served_by'] = [[None, 'v1']]
    assert refused(runs=r)                                                        # the provider never reported
    r = copy.deepcopy(RUNS); r[0]['served_by'] = []; r[0]['unreported']['successful_receipts'] = 0
    assert not refused(runs=r)                                                    # no successful call: nothing to report
    r = copy.deepcopy(RUNS); del r[0]['unreported']
    assert refused(runs=r)
    assert not refused(expected_service={'provider': 'host-a', 'model': 'v1'})
    assert refused(expected_service={'provider': 'host-b', 'model': 'v1'})
    assert refused(expected_service={'provider': 'host-a', 'model': 'v0'})
    r = copy.deepcopy(RUNS)
    for x in r:
        x['served_by'] = [['host-a', 'v1-20260917']]
    assert not refused(runs=r, expected_service={'provider': 'host-a', 'model': 'v1'})
    jev = dict(PROFILE, jev_instruction='the fixed sentence')
    pj = seal(dict(PLAN, model=jev))
    rj = [dict(copy.deepcopy(x), model=jev) for x in RUNS]
    assert not refused(runs=rj, plan=pj)
    rj[0]['unreported']['identity_missing'] = 1
    assert refused(runs=rj, plan=pj)


def test_the_plan_and_the_runs_belong_to_one_cohort_and_the_plan_names_its_pilot():
    """Round 7 (R7.4): the plan names the cohort of its pilot; runs of another cohort, or pilot runs other than the
    ones the plan cites, are refused."""
    p = copy.deepcopy(PLAN); del p['cohort']
    assert refused(plan=seal(p))
    assert refused(plan=seal(dict(PLAN, cohort=2)))
    pilot = [x for x in RUNS if x['phase'] == 'pilot']
    cites = [[x['cell'], x['seed'], '0' * 64] for x in pilot]
    rr = [dict(x, trace_sha='0' * 64) for x in RUNS]
    p = seal(dict(PLAN, identities=dict(pilot=cites)))
    assert not refused(runs=rr, plan=p)
    rr[-1]['trace_sha'] = '1' * 64
    assert refused(runs=rr, plan=p)


def test_the_planner_refuses_a_pilot_across_cohorts_or_versions():
    """Round 7 (R7.4, the reviewer's witness): a pilot whose runs come from two cohorts, or whose runs each report one
    model version but different ones, is refused; the plan records its cohort."""
    import planner as PL
    rng = np.random.default_rng(13)
    rows = _pilot(rng)
    for i, r in enumerate(rows):
        r['served_by'] = [['host-a', 'v1' if i % 2 else 'v2']]
    try:
        PL.validate_pilot(rows, PROFILE, PL.simulation_code())
        raise AssertionError('a pilot spanning two model versions was accepted')
    except PL.PlanError:
        pass
    rows = _pilot(rng); rows[0]['cohort'] = 2
    try:
        PL.validate_pilot(rows, PROFILE, PL.simulation_code())
        raise AssertionError('a pilot spanning two cohorts was accepted')
    except PL.PlanError:
        pass
    try:
        PL.validate_pilot(_pilot(rng), PROFILE, PL.simulation_code(), {'provider': 'host-b', 'model': 'v1'})
        raise AssertionError('a pilot of another service was accepted')
    except PL.PlanError:
        pass
    with tempfile.TemporaryDirectory() as tmp:
        plan = PL.plan_model(_pilot(rng), PROFILE, os.path.join(tmp, 'plan.json'), draws=8,
                             expected_service={'provider': 'host-a', 'model': 'v1'})
        assert plan['cohort'] == 1 and plan['version'] == 'plan v5'


def test_diagnostic_and_extension_runs_are_validated_and_reported_beside_the_family():
    """Round 7 (N7.1): the mandatory finer-grid diagnostic and the extensions live in the model directory; they are
    validated against their own cells and seeds and reported, never mixed into the family; anything else stops."""
    diag = [_side('LL-B-g1', 'diagnostic', 600001 + i, measures=m(0.97, 4.0)) for i in range(30)]
    t0 = dict(PROFILE, temperature=0.0)
    ext = [_side('LS-B-cap', 'extension', 610001 + i, measures=m(0.9, 1.5)) for i in range(3)] + \
          [_side('LS-B-t0', 'robustness', 630001, model=t0, measures=m(0.9, 1.5))]   # K13 (R34): its own phase
    ctrl = CTRL + [dict(r, grid_step=1, seed=r['seed']) for r in CTRL if (r['arm'], r['world']) == ('ZI-C', 'lopsided')]
    with tempfile.TemporaryDirectory() as tmp:
        _directory(tmp, RUNS + diag + ext)
        rep = Z.analyze_directory(tmp, ctrl)
        fg = rep['side_runs']['finer_grid']
        assert fg['runs'] == 30 and fg['agree'] is True and fg['d_spacing_5'] < 0 and fg['d_spacing_1'] < 0
        assert rep['side_runs']['extensions']['LS-B-cap']['runs'] == 3 and 'LS-B-t0' not in rep['side_runs']['extensions']
        assert rep['side_runs']['robustness']['LS-B-t0']['runs'] == 1                       # K13 (R34): listed apart
        base = Z.analyze_model(RUNS, CTRL, PLAN, approved_sha=PLAN['plan_sha'])
        assert rep['contrasts'] == base['contrasts'] and rep['labels'] == base['labels']     # the family is unchanged
    for bad in (_side('LL-B-g1', 'diagnostic', 600031, measures=m(0.97, 4.0)),                   # not a declared seed
                _side('LL-B-g1', 'extension', 600001, measures=m(0.97, 4.0)),                    # the wrong phase
                _side('LS-B-t0', 'robustness', 630002, measures=m(0.9, 1.5)),                    # temperature 1
                _side('LS-B-t0', 'extension', 630002, model=t0, measures=m(0.9, 1.5)),           # K13: not an extension
                dict(_side('LS-B-cap', 'extension', 610001, measures=m(0.9, 1.5)), fixture=True),
                dict(RUNS[0], phase='exploratory')):                                          # no declared kind
        with tempfile.TemporaryDirectory() as tmp:
            _directory(tmp, RUNS + [bad])
            try:
                Z.analyze_directory(tmp, ctrl)
                raise AssertionError(f"{bad['cell']} {bad['phase']} {bad['seed']} was accepted")
            except Z.AnalysisError:
                pass


def test_k13_a_robustness_run_is_the_temperature_zero_profile_recorded_at_its_screen():
    """K13 (R34): a robustness run's model is the temperature-zero profile recorded at the directory's temperature-zero
    screen (MODEL_STATE extension_execution; for haiku the manifest's t0 entry, which is not the core profile at
    temperature 0); without that record, the plan's model at temperature 0. Any other profile is refused."""
    import json
    t0x = {k: v for k, v in PROFILE.items() if k != 'max_tokens'}
    t0x['temperature'] = 0.0                                          # like haiku's t0 entry: not core at temperature 0
    run = _side('LS-B-t0', 'robustness', 630001, model=t0x, measures=m(0.9, 1.5))
    st = dict(approved_plan=None, cohort=1, execution=EXEC, extension_execution=dict(profile=t0x))
    with tempfile.TemporaryDirectory() as tmp:
        _directory(tmp, RUNS + [run])
        st['approved_plan'] = json.load(open(os.path.join(tmp, 'MODEL_STATE.json')))['approved_plan']
        json.dump(st, open(os.path.join(tmp, 'MODEL_STATE.json'), 'w'))
        assert Z.analyze_directory(tmp, CTRL)['side_runs']['robustness']['LS-B-t0']['runs'] == 1
    with tempfile.TemporaryDirectory() as tmp:
        _directory(tmp, RUNS + [run])                                # no temperature-zero record: core at temperature 0
        try:
            Z.analyze_directory(tmp, CTRL)
            raise AssertionError('a robustness run of another profile was accepted')
        except Z.AnalysisError:
            pass
    # merge review #4: where the pinned uniformity manifest lists the plan's model, the recorded t0 profile must be the
    # manifest's t0 entry (and is that entry when none is recorded)
    saved = Z.UNIFORMITY_MANIFEST
    with tempfile.TemporaryDirectory() as tmp:
        Z.UNIFORMITY_MANIFEST = os.path.join(tmp, 'manifest.json')
        json.dump({'models': [{'model': 'm', 'condition': 'core', 'profile': PLAN['model']},
                              {'model': 'm', 'condition': 't0', 'profile': t0x}]}, open(Z.UNIFORMITY_MANIFEST, 'w'))
        try:
            for rec, ok in ((t0x, True), (None, True), (dict(PROFILE, temperature=0.0), False)):
                d = os.path.join(tmp, f'd{len(os.listdir(tmp))}'); os.mkdir(d)
                _directory(d, RUNS + [run])
                st = json.load(open(os.path.join(d, 'MODEL_STATE.json')))
                st['extension_execution'] = None if rec is None else dict(profile=rec)
                json.dump(st, open(os.path.join(d, 'MODEL_STATE.json'), 'w'))
                try:
                    Z.analyze_directory(d, CTRL)
                    assert ok, 'a recorded t0 profile other than the manifest t0 entry was accepted'
                except Z.AnalysisError:
                    assert not ok
        finally:
            Z.UNIFORMITY_MANIFEST = saved


def test_the_directory_analysis_needs_the_cohort_s_execution_identity():
    with tempfile.TemporaryDirectory() as tmp:
        import json
        _directory(tmp, RUNS)
        st = json.load(open(os.path.join(tmp, 'MODEL_STATE.json'))); st['execution'] = None
        json.dump(st, open(os.path.join(tmp, 'MODEL_STATE.json'), 'w'))
        try:
            Z.analyze_directory(tmp, CTRL)
            raise AssertionError('a directory without an execution identity was analysed')
        except Z.AnalysisError:
            pass
        st['execution'] = EXEC; st['cohort'] = 2
        json.dump(st, open(os.path.join(tmp, 'MODEL_STATE.json'), 'w'))
        try:
            Z.analyze_directory(tmp, CTRL)
            raise AssertionError('an approved plan of an earlier cohort was analysed')
        except Z.AnalysisError:
            pass


if __name__ == '__main__':
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    failed = 0
    for name, fn in tests:
        try:
            fn(); print('PASS', name)
        except Exception as exc:                      # noqa: BLE001
            failed += 1; print('FAIL', name, type(exc).__name__, str(exc)[:400])
    print(f'{len(tests) - failed}/{len(tests)} passed')
    sys.exit(1 if failed else 0)
