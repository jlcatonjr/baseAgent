#!/usr/bin/env python3
"""Experiment 1, T5-1: the sensitivity analysis of the run-level reasoning rule (amendment, section 4.3, with
erratum 1 as Kevin confirmed it on 26 October 2026), for gemini-3.1-flash-lite, cohort 3.

Setting aside whole runs selects runs on an event that may be related to the market's state. This analysis adds the
set-aside runs' completed periods to the confirmatory analysis, beside the registered result, so that the selection's
effect can be judged. It changes no registered result.

What it does, in order (every check fails closed):
 1. Loads gemini's published confirmatory runs (cohort 3), its approved plan and the v20 final comparator block, and
    recomputes C6 and C7 with the registered functions exactly as analysis/analyze.py does. They must equal the
    registered ANALYSIS.json (classification, difference and intervals), or the script stops.
 2. Validates the partial replay: a complete published run, replayed with analysis's own replay (replay_run), must
    reproduce its published measures; and the same run replayed for its first k periods only (k = 1 to 4) must
    reproduce the recorded events of those k periods exactly.
 3. Replays each set-aside run for its completed periods only (the periods whose end is recorded before the
    triggering call), comparing every event with the record, and computes its run-level measures with the
    simulation's own run_measures over those periods. Each set-aside run enters as one run.
 4. Recomputes C6 (LS-U: the two set-aside runs added) and C7 (LS-A: the one set-aside run added) with the registered
    functions. No set-aside run is in LS-B, LT-B or LL-B, so C1 to C5 and C8 are unchanged by construction.
 5. Writes the result (JSON and a short report) with counts, contexts and hashes only: no prompt text and no journal
    content leaves this machine.

Run in the v20 environment (gemini's cohort 3 ran under v20's code), from the v20 run checkout:
  env -u OPENROUTER_API_KEY EXP1_CONFIG=experiment1_v20.json EXP1_FRAMEWORK=installed .venv-exp1-v20/bin/python -I \
    experiments/harness/t51_reasoning_sensitivity.py Projects/AgenticCapital/experiment1 <gemini model dir> <out dir>
"""
import gzip, hashlib, json, os, statistics as st, sys

# arguments: <runner's experiment1 directory (v20)> <gemini's model directory> <output directory>
if len(sys.argv) != 4:
    sys.exit('usage: t51_reasoning_sensitivity.py <v20 runner experiment1 dir> <gemini model dir> <output dir>')
RUNNER, G, OUT = (os.path.abspath(os.path.expanduser(a)) for a in sys.argv[1:4])
sys.path.insert(0, os.path.join(RUNNER, 'analysis')); sys.path.insert(0, os.path.join(RUNNER, 'sim'))
import analysis as A                                                       # noqa: E402
import analyze as Z                                                        # noqa: E402
import ac_sim02 as S                                                       # noqa: E402
from baseagent.production import decider as DC                             # noqa: E402

COHORT = 3
SET_ASIDES = [('LS-U', 540005), ('LS-U', 540057), ('LS-A', 530031)]


def fail(msg):
    sys.exit('STOPPED: ' + msg)


def sha_file(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def events_of(path):
    return [e for e in (json.loads(l) for l in open(path) if l.strip()) if 'k' in e]


def same(a, b, tol=1e-12):
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, (list, tuple)):
        return isinstance(b, (list, tuple)) and len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        return a is not None and b is not None and abs(a - b) <= tol * max(1.0, abs(a), abs(b))
    return a == b


class EndOnly(dict):
    """Matches exactly one event: the run's closing 'end' event."""
    def __ne__(self, other):
        return not (isinstance(other, dict) and other.get('k') == 'end')

    def __eq__(self, other):
        return not self.__ne__(other)

    __hash__ = None


def replay_periods(events, k):
    """Replay a recorded run for its first k periods, comparing every event with the record."""
    start = dict(events[0])
    ends = [i for i, e in enumerate(events) if e['k'] == 'pend']
    if len(ends) < k:
        fail(f'the record has {len(ends)} completed periods, not {k}')
    cut = events[:ends[k - 1] + 1]
    # the shortened run closes with an 'end' event that the full record has only after period 5; that one closing
    # event is accepted (checked to be an 'end' event), and every other event must equal the record
    expect = [dict(start, periods=k)] + cut[1:] + [EndOnly()]
    if start['code'] != S.CODE_ID:
        fail('the record was made with different code or configuration than this runner')
    kw = S._start_kwargs(start); kw['periods'] = k
    opps = [e for e in cut if e['k'] == 'opp']
    r = S.Run(kw.pop('world'), kw.pop('arm'), kw.pop('Q'), kw.pop('seed'), record=True,
              client=DC.RecordedClient(opps), expect=expect, **kw)
    return r.run()


def contrast_summary(k):
    keep = ('classification', 'diff', 'equivalence_interval', 'directional_interval', 'n_llm', 'n_comparator')
    if k.get('kind') == 'bounds':
        return dict(classification=k['classification'], runs=k['runs'], runs_trading=k['runs_trading'],
                    rates={r: {x: v[x] for x in ('llm_mean', 'llm_ucb', 'llm_n', 'ziu_lcb', 'ziu_mean')}
                           for r, v in k['rates'].items()})
    return {x: k[x] for x in keep if x in k}


def main():
    os.makedirs(OUT, exist_ok=True)
    st_ = json.load(open(os.path.join(G, 'MODEL_STATE.json')))
    if st_.get('cohort') != COHORT:
        fail(f"the directory is in cohort {st_.get('cohort')}, not {COHORT}")
    plan = json.load(open(os.path.join(G, st_['approved_plan']['path'])))
    registered_path = os.path.join(G, 'ANALYSIS.json')
    registered = json.load(open(registered_path))
    rows = [json.load(open(os.path.join(G, f))) for f in sorted(os.listdir(G)) if f.endswith('.result.json')]
    rows = [r for r in rows if r.get('cohort') == COHORT]
    by_cell = {c: sorted((r for r in rows if r['phase'] == 'confirmatory' and r['cell'] == c), key=lambda r: r['seed'])
               for c in Z.CORE}
    for c, rs in by_cell.items():
        if len(rs) != plan['cells'][c]['n']:
            fail(f'{c}: {len(rs)} published confirmatory runs, the plan has {plan["cells"][c]["n"]}')
    M = {c: [r['measures'] for r in rs] for c, rs in by_cell.items()}
    cpath = os.path.join(RUNNER, 'results/final/controls_final_v20_runs.jsonl.gz')
    controls = [json.loads(l) for l in gzip.open(cpath, 'rt')]
    ctrl = Z._comparators(controls, plan)
    dE = A.AN['delta_efficiency']

    def c6(ls_u):
        return A.discipline(ls_u, ctrl[('ZI-U', 'symmetric')])

    def c7(ls_a):
        k = A.three_way(Z._col(M['LS-B'], 'eff'), Z._col(ls_a, 'eff'), dE, bounds=Z.R_EFF)
        k['direction'] = 'Tier B minus Tier A'
        return k

    # 1. the registered C6 and C7, reproduced
    reg6, reg7 = c6(M['LS-U']), c7(M['LS-A'])
    for name, mine in (('C6', reg6), ('C7', reg7)):
        if not same(contrast_summary(mine), contrast_summary(registered['contrasts'][name])):
            fail(f'{name} recomputed here differs from the registered ANALYSIS.json')
    print('1. registered C6 and C7 reproduced exactly', flush=True)

    # 2. the partial replay, validated on a complete published run of each set-aside cell
    validation = []
    for cell in ('LS-U', 'LS-A'):
        r0 = by_cell[cell][0]
        jpath = os.path.join(G, f"{cell}_confirmatory_{r0['seed']}.journal.jsonl")
        ev = events_of(jpath)
        full = S.replay_run(ev)
        if not same(S.run_measures(full), r0['measures']):
            fail(f'{cell} seed {r0["seed"]}: the replayed measures differ from the published ones')
        for k in range(1, 5):
            replay_periods(ev, k)              # raises ReplayMismatch on any differing event
        validation.append(dict(cell=cell, seed=r0['seed'], full_replay_measures_equal=True,
                               partial_replays_k_1_to_4_event_exact=True))
    print('2. partial replay validated on', [(v['cell'], v['seed']) for v in validation], flush=True)

    # 3. the set-aside runs, replayed for their completed periods
    ledger = [json.loads(l) for l in open(os.path.join(G, 'REASONING_SET_ASIDE.jsonl')) if l.strip()]
    partial, details = {}, []
    for cell, seed in SET_ASIDES:
        names = [f for f in os.listdir(G) if f.startswith(f'{cell}_confirmatory_{seed}.journal.jsonl.reasoning-')]
        if len(names) != 1:
            fail(f'{cell} {seed}: expected one set-aside journal, found {len(names)}')
        jpath = os.path.join(G, names[0])
        ev = events_of(jpath)
        k = sum(1 for e in ev if e['k'] == 'pend')
        res = replay_periods(ev, k)
        m = S.run_measures(res)
        partial[(cell, seed)] = m
        details.append(dict(cell=cell, seed=seed, journal=names[0], journal_sha256=sha_file(jpath),
                            completed_periods=k, efficiency=m['eff'], trades_per_period=m['trades'],
                            exposure_share=m['exposure_share'], realized_loss_share=m['realized_loss_share']))
    print('3. set-aside runs replayed:', [(d['cell'], d['seed'], d['completed_periods']) for d in details], flush=True)

    # 4. C6 and C7 with the set-aside runs' completed periods added
    sens6 = c6(M['LS-U'] + [partial[('LS-U', 540005)], partial[('LS-U', 540057)]])
    sens7 = c7(M['LS-A'] + [partial[('LS-A', 530031)]])
    out = dict(
        what='T5-1 reasoning rule: sensitivity analysis (amendment 4.3, erratum 1), gemini-3.1-flash-lite cohort 3',
        registered_analysis=dict(path='results/t51/gemini-3.1-flash-lite/ANALYSIS.json', sha256=sha_file(registered_path),
                                 analysis_code=registered['analysis_code'], plan_sha=registered['plan_sha']),
        comparator=dict(runs_file='results/final/controls_final_v20_runs.jsonl.gz', sha256=sha_file(cpath)),
        runner=dict(code_id=S.CODE_ID, analysis_code=Z.analysis_code_hash()),
        per_cell=[dict(cell=c, planned=plan['cells'][c]['n'], published=len(by_cell[c]),
                       set_aside=sum(1 for x, _ in SET_ASIDES if x == c)) for c in Z.CORE],
        ledger_entries=len(ledger),
        validation=validation,
        set_aside_runs=details,
        contrasts=dict(
            C6=dict(registered=contrast_summary(reg6), with_set_asides=contrast_summary(sens6),
                    same_classification=reg6['classification'] == sens6['classification']),
            C7=dict(registered=contrast_summary(reg7), with_set_asides=contrast_summary(sens7),
                    same_classification=reg7['classification'] == sens7['classification'])),
        unchanged_by_construction=['C1', 'C2', 'C3', 'C4', 'C5', 'C8'],
        note='Each set-aside run enters as one run whose measures are computed over its completed periods. No prompt '
             'text or journal content is reported.')
    json.dump(out, open(os.path.join(OUT, 'T51_GEMINI_SENSITIVITY.json'), 'w'), indent=1)
    print('4.', json.dumps(dict(C6=[reg6['classification'], sens6['classification']],
                                C7=[reg7['classification'], sens7['classification']])), flush=True)
    print('written', os.path.join(OUT, 'T51_GEMINI_SENSITIVITY.json'))


if __name__ == '__main__':
    main()
