"""Write synthetic ANALYSIS.json fixtures from the analysis code's schema (Plan B1 step 8), never from a real file.

The shape follows analyze.py's return dict (analyze.py:740-749) and the contrast dicts of analysis.py. Values are
invented. Four variants together put every classification family through the renderer: all resolved, the qualifier,
incomplete cells, and the decisions-only model under its departure. Each file carries "synthetic": true.

    python build_synthetic.py            # writes fixtures/synthetic/<variant>/ANALYSIS.json and HASHES.md
"""
import hashlib, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'fixtures', 'synthetic')
CODE = '0' * 64                                   # a placeholder analysis code, never a real one
Q = ' [sensitive to the specified unseen-collapse scenario]'


# Nested, class-consistent intervals: the 99.375% directional interval contains the 98.75% equivalence interval, and
# each pair satisfies the spec's rule for its own label (spec:1141-1142) with delta 0.02.
IV = {'equivalent': ([-0.01, 0.01], [-0.013, 0.013], 0.0), 'materially higher': ([0.03, 0.05], [0.025, 0.055], 0.04),
      'materially lower': ([-0.05, -0.03], [-0.055, -0.025], -0.04), 'unresolved': ([-0.03, 0.01], [-0.035, 0.015], -0.01)}


def three(cls, method='bootstrap-t', **extra):
    d = dict(kind='three_way', classification=cls, delta=0.02, level=0.00625, n_llm=40, n_llm_undefined=0,
             n_comparator=1000)
    if cls in IV:
        eq, dr, diff = IV[cls]
        d.update(diff=diff, se=0.01, method=method, equivalence_interval=eq, directional_interval=dr,
                 welch_directional_interval=[dr[0] + 0.001, dr[1] - 0.001])
    d.update(extra)
    return d


def inactive(runs=40, trading=20):
    """C2/C4's 80% gate (analyze.py:665): only the counts, no interval."""
    return dict(kind='three_way', runs=runs, runs_trading=trading,
                classification='unassessable: fewer than 80% of runs traded')


def c5(cls, interval=None, diff=None, act=True, disp=True, runs=40, trading=40):
    """C5 (analysis.py:206-235); the 99.375% interval obeys spec:1147-1149 with materiality 5."""
    d = dict(kind='directional', classification=cls, runs=runs, runs_trading=trading, level=0.00625, material=5)
    if interval:
        d.update(diff=diff, se=0.8, method='bootstrap-t', interval=interval, activity_safeguard=act,
                 dispersion_safeguard=disp)
    return d


def rate(llm_mean, llm_ucb, ziu_mean, ziu_lcb, n=40, undefined=0):
    return dict(llm_mean=llm_mean, llm_n=n, llm_undefined=undefined, llm_ucb=llm_ucb, ziu_mean=ziu_mean, ziu_lcb=ziu_lcb)


def c6(cls, rates=None, runs=40, trading=40):
    """C6 (analysis.py:238-262), tau 0.1; disciplined needs both upper bounds below min(tau, ZI-U lower bound)."""
    d = dict(kind='bounds', classification=cls, runs=runs, runs_trading=trading, tau=0.1, level=0.00625)
    if rates:
        d['rates'] = rates
    return d


def c8(cls, lowers=None, degenerate=()):
    """C8 (analysis.py:265-286): outperforms all informed controls iff every lower end exceeds zero."""
    d = dict(kind='all_controls', classification=cls)
    if lowers:
        d.update(level=0.00625, per_control={
            k: dict(diff=round(lo + 0.03, 4), lower=lo,
                    method='distribution-free (degenerate sample)' if k in degenerate else 'bootstrap-t')
            for k, lo in zip(CONTROLS, lowers)})
    return d


def sens(sensitive):
    return dict(tipping_share=0.05, probability_unseen=0.08 if sensitive else 0.01, sensitive=sensitive)


CONTROLS = ('TAKE', 'ZIP', 'ZIP-posted', 'ZIP-tuned', 'GD')
NOTE_EXT = 'descriptive; outside the family'
NOTE_ROB = 'for the temperature-zero robustness labels of A10; not classified here'
INTERACTION = dict(estimate=-0.05, ci95=[-0.09, -0.01], note='descriptive; outside the family')


def doc(model, contrasts, labels, rob, robustness=None, side=None, **extra):
    contrasts['C7']['direction'] = 'Tier B minus Tier A'
    d = dict(synthetic=True, model=model, plan_sha='f' * 64, exploratory=False, cohort=1,
             inference='every bootstrap-based classification is approximate (no finite-sample guarantee), whether or '
                       'not it carries the sensitivity qualifier',
             contrasts=contrasts, labels=labels, collapse_sensitivity={}, interaction=INTERACTION,
             lower_tail={'LS-B': dict(n=40, mean=0.9, minimum=0.5, runs_below_comparator_1st_percentile=1)},
             incomplete_cells={}, pilot_runs_excluded=50, runs_of_other_cohorts_excluded=0, expected_service='synthetic',
             side_runs=dict(dict(finer_grid=dict(status='not run'), extensions={}, robustness={}), **(side or {}),
                            note='reported beside the family, never inside it'),
             robustness=dict(dict(labels=rob, t0_classifications={}, cells={}, t0_screen=dict(outcome=None)),
                             **(robustness or {}),
                             note='beside the family, never inside it: the labels qualify confirmatory results and '
                                  'create no claim'),
             analysis_code=CODE, runtime={'python': 'synthetic'})
    d.update(extra)
    return d


T0_CELLS = {c: dict(runs=60, required=60, declared=True) for c in ('LS-B-t0', 'LT-B-t0', 'LL-B-t0')}

VARIANTS = {
    'resolved': doc('synthetic-a',
        {'C1': three('equivalent'), 'C2': three('equivalent'), 'C3': three('materially higher'),
         'C4': three('unresolved', method='distribution-free (degenerate sample)'),
         'C5': c5('adds (centering only)', [-4.0, -1.0], -2.5, act=True, disp=False, trading=38),
         'C6': c6('partly disciplined', {'exposure_share': rate(0.08, 0.15, 0.4, 0.3),
                                         'realized_loss_share': rate(0.02, 0.06, 0.3, 0.2, n=38, undefined=2)}),
         'C7': three('materially lower'),
         'C8': c8('not shown', [0.01, 0.02, -0.01, 0.005, 0.03], degenerate=('GD',))},
        {'LS-B': 'follows', 'LT-B': 'adds on efficiency; price unresolved', 'LL-B': 'price: adds (centering only)',
         'LS-U': 'discipline: partly disciplined', 'Tier B minus Tier A (LS-B against LS-A)': 'materially lower',
         'LS-B against the informed controls': 'not shown'},
        {'C1': 'agrees at T=0', 'C2': 'not contradicted at T=0', 'C3': 'temperature-dependent',
         'C4': 'no T=1 claim to qualify; the T=0 result is description', 'C5': 'agrees at T=0',
         'C6': 'no temperature-zero cell', 'C7': 'no temperature-zero cell',
         'C8': 'no T=1 claim to qualify; the T=0 result is description'},
        robustness=dict(
            t0_classifications={'C1': three('equivalent', n_llm=60), 'C2': three('unresolved', n_llm=60),
                                'C3': three('materially lower', n_llm=60), 'C4': three('equivalent', n_llm=60),
                                'C5': c5('adds', [-3.0, -0.5], -1.7, runs=60, trading=60),
                                'C8': c8('not shown', [0.02, -0.02, 0.01, 0.01, 0.04])},
            cells=T0_CELLS, t0_screen=dict(outcome='passed', passed=True, unusable=1, prompts=240, cutoff=4)),
        side=dict(finer_grid=dict(runs=30, planned=30, d_spacing_5=-2.5, d_spacing_1=-1.9, agree=True,
                                  note='point-estimate agreement, not an independent replication'),
                  extensions={'LS-B-cap': dict(runs=60, planned=60, eff_mean=0.85, abs_err_mean=3.2, trading_share=0.95,
                                               note=NOTE_EXT),
                              'LL-A': dict(runs=60, planned=60, eff_mean=0.7, abs_err_mean=None, trading_share=0.4,
                                           note=NOTE_EXT)},
                  robustness={c: dict(runs=60, planned=60, note=NOTE_ROB) for c in T0_CELLS}),
        collapse_sensitivity={'C1': sens(False), 'C3': sens(False),
                              'C7': dict(**{'LS-A': sens(False)}, sensitive=False)}),
    'qualified': doc('synthetic-b',
        {'C1': three('materially higher'), 'C2': three('materially higher'), 'C3': three('materially higher'),
         'C4': three('materially lower'), 'C5': c5('subtracts', [1.0, 7.0], 4.0),
         'C6': c6('unassessable: fewer than 80% of runs traded', trading=20),
         'C7': three('equivalent'),
         'C8': c8('outperforms all informed controls', [0.01, 0.02, 0.015, 0.005, 0.03])},
        {'LS-B': 'mixed' + Q, 'LT-B': 'adds', 'LL-B': 'price: subtracts',
         'LS-U': 'discipline: unassessable: fewer than 80% of runs traded',
         'Tier B minus Tier A (LS-B against LS-A)': 'equivalent' + Q,
         'LS-B against the informed controls': 'outperforms all informed controls' + Q},
        {**{f'C{i}': 'not checked at T=0: the temperature-zero screen failed: 9 unusable replies in 240 (the pass rule '
                     'allows at most 4)' for i in (1, 2, 3, 4, 5, 8)},
         'C6': 'no temperature-zero cell', 'C7': 'no temperature-zero cell'},
        robustness=dict(t0_screen=dict(outcome='failed', passed=False, unusable=9, prompts=240, cutoff=4)),
        side=dict(finer_grid=dict(runs=30, planned=30, d_spacing_5=4.0, d_spacing_1=-1.0, agree=False,
                                  note='point-estimate agreement, not an independent replication')),
        collapse_sensitivity={'C1': sens(True), 'C3': sens(False),
                              'C7': dict(**{'LS-B': sens(True), 'LS-A': sens(False)}, sensitive=True), 'C8': sens(True)}),
    'incomplete': doc('synthetic-c',
        {**{c: dict(classification='not completed: LS-B has 30 of 40 planned runs') for c in ('C1', 'C2')},
         'C3': three('unassessable: fewer than two defined observations', n_llm=1), 'C4': three('equivalent'),
         'C5': dict(classification='not completed: LL-B has 10 of 40 planned runs'),
         'C6': c6('unassessable: no defined exposure_share'),
         'C7': dict(classification='not completed: LS-B has 30 of 40 planned runs; LS-A has 20 of 40 planned runs'),
         'C8': dict(classification='not completed: LS-B has 30 of 40 planned runs')},
        {'LS-B': 'not completed', 'LT-B': 'follows on price; efficiency unassessable',
         'LL-B': 'price: not completed: LL-B has 10 of 40 planned runs', 'LS-U': 'discipline: unassessable: no defined exposure_share',
         'Tier B minus Tier A (LS-B against LS-A)': 'not completed: LS-B has 30 of 40 planned runs; LS-A has 20 of 40 planned runs',
         'LS-B against the informed controls': 'not completed: LS-B has 30 of 40 planned runs'},
        # a vocabulary sampler: these labels exercise every robustness string, not one consistent screen outcome
        {'C1': 'T=1 not completed', 'C2': 'not checked at T=0: the temperature-zero screen has no recorded outcome',
         'C3': 'not checked at T=0: LT-B-t0 is not declared in the configuration',
         'C4': 'not checked at T=0: LT-B-t0 has 12 of 60 runs',
         'C5': 'not checked at T=0: the temperature-zero screen was not completed: synthetic closure',
         'C6': 'no temperature-zero cell', 'C7': 'no temperature-zero cell', 'C8': 'T=1 not completed'},
        robustness=dict(t0_screen=dict(outcome='not completed', reason='synthetic closure'),
                        cells={'LT-B-t0': dict(runs=12, required=60, declared=True)}),
        side=dict(finer_grid=dict(runs=30, planned=30, agree=None,
                                  note='unavailable: no defined price errors in a required sample')),
        interaction=None,
        incomplete_cells={'LS-B': dict(present=30, planned=40, missing=list(range(500031, 500041)), eff_mean=0.9,
                                       note='descriptive only'),
                          'LL-B': dict(present=10, planned=40, missing=list(range(520011, 520041)), eff_mean=0.8,
                                       note='descriptive only'),
                          'LS-A': dict(present=0, planned=40, missing=list(range(530001, 530041)), eff_mean=None,
                                       note='no runs')}),
    'decisions_only': doc('synthetic-d',
        {'C1': three('unresolved'), 'C2': three('materially lower'), 'C3': three('equivalent'), 'C4': inactive(),
         'C5': c5('adds materially', [-12.0, -6.0], -9.0),
         'C6': c6('disciplined', {'exposure_share': rate(0.01, 0.05, 0.4, 0.3),
                                  'realized_loss_share': rate(0.005, 0.03, 0.3, 0.2)}),
         'C7': three('unresolved'),
         'C8': c8('unassessable: fewer than two defined observations')},
        {'LS-B': 'adds on price; efficiency unresolved', 'LT-B': 'follows on efficiency; price unassessable',
         'LL-B': 'price: adds materially', 'LS-U': 'discipline: disciplined',
         'Tier B minus Tier A (LS-B against LS-A)': 'unresolved',
         'LS-B against the informed controls': 'unassessable: fewer than two defined observations'},
        {f'C{i}': 'no T=0 variant' for i in range(1, 9)},
        collapse_sensitivity={'C3': sens(False)},
        departure=dict(label='argmax check within one reporting unit (0.01): recorded departure of 24 Oct 2026',
                       record='plan/T5-1-DEPARTURE-jev-argmax-0.01.md', record_sha256='e' * 64,
                       plan_frozen_under=CODE, analyzed_under=CODE),
        decisions_only_argmax=dict(replies_checked=1000, unverifiable=2, reporting_unit=0.01, below_argmax_within_unit=3,
                                   below_argmax_by_phase_cell={'confirmatory LS-B': 2, 'pilot LT-B': 1},
                                   strict_check='stops: 3 of 1000 checked replies returned an option below the argmax',
                                   note='every checked choice is within 0.01 (one reporting unit) of the highest recorded '
                                        'probability; the registered check is strict (see strict_check); T5-1 departure '
                                        'of 24 Oct 2026')),
}


def main():
    rows = ['| Model | Analysed under | Analysis code | `ANALYSIS.json` SHA-256 |', '|---|---|---|---|']
    for name, d in VARIANTS.items():
        os.makedirs(os.path.join(OUT, name), exist_ok=True)
        raw = (json.dumps(d, indent=1) + '\n').encode()
        open(os.path.join(OUT, name, 'ANALYSIS.json'), 'wb').write(raw)
        rows.append(f"| {d['model']} | synthetic | `{CODE}` | `{hashlib.sha256(raw).hexdigest()}` |")
    open(os.path.join(OUT, 'HASHES.md'), 'w').write('\n'.join(rows) + '\n')


if __name__ == '__main__':
    main()
