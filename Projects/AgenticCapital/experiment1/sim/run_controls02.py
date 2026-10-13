#!/usr/bin/env python3
"""run_controls02.py: run_controls.py v15 on the 0.2 driver (T5-1 draft; ac_sim02 on baseagent.markets.cda). The steps,
the tuning, the seeds, the checks and the summaries are run_controls.py's, unchanged (tests/test_t51_prep.py compares
every function statement by statement). What differs, all of it naming and provenance:
  * the outputs are named after the configuration's version (VER, from ac_sim02.CONFIG_PATH: controls_v16*.json,
    events_v16/, ...; PREV the version before it), so a 0.2 run never takes the 0.1 record's names;
  * no output is ever overwritten, in either mode (0.1 overwrote in development mode): a run whose output directory
    already holds this version's outputs stops before it starts;
  * the run log is written to the output directory in both modes (0.1 wrote it to the experiment's folder in
    development mode);
  * the final mode's precondition is ac_sim02.require_verified_harness (identity.require_paid_v02: the declared commit
    and wheel, the approval artifact);
  * it refuses a configuration of version 15 or earlier (the 0.1 record's), and any output directory holding the 0.1
    record's outputs under the names it would write (controls_v15*, events_v15/).
The equivalence with the 0.1 record (results/controls_v15_runs.jsonl.gz and results/events_v15/) is checked by
sim/check_controls02_equivalence.py.

run_controls.py v15: the non-LLM control runs for experiment 1 (a final-comparator mode; every run row carries the
simulation identity it was made with; the regression reads the previous version's summary only when it is present).

Development mode (the default):
1. ZIP tuning on training seeds only (stage 1: 61 candidates on 5001-5060; stage 2: the top five AND the published
   parameters on 5001-5200, so the published and tuned training scores are matched). A run with no trades scores
   its price error as the full band. The winner must equal the tuned parameters in the configuration (single
   source); otherwise nothing is evaluated.
2. Evaluation of every declared control arm x 3 worlds x {no cap, cap 5} x the development seed block (1,000 runs per
   cell). Every run's record (run-level measures, per-period outcomes, trace hash, violations) is written to
   results/controls_vNN_runs.jsonl.gz (NN: the configuration's version, 16 for the draft v16). If any run violates an
   institution, ledger or formal check, the summaries are NOT exported: the invalid runs are written to
   results/controls_vNN_INVALID.json and the script stops. The finer-
   grid cells (ZI-C and GD, lopsided, spacing 1) are evaluated the same way.
3. For the first three seeds of every cell: the full event stream is saved (results/events_vNN/), replayed from its
   recorded decisions (every event compared), and rerun from its seed in fresh processes (hash compared). Any
   mismatch stops the script before any summary is written.
4. Descriptive summaries per cell (results/controls_vNN.json), the ZI-U discipline benchmarks from the same block,
   and a regression comparison with the previous version's summary (every cell mean must be unchanged), made only
   when that summary is present (it is not shipped with every copy of the code); otherwise the step says so.

Final mode (--final): the confirmatory comparator block (config seed_blocks.comparator_final), generated only after
the analysis is frozen: it requires a verified harness checkout and the analysis freeze marker (plan/ANALYSIS_FROZEN.json,
written by analysis/freeze_analysis.py) whose analysis code hash equals the current one; it skips tuning (the
configuration's tuned parameters are used as frozen), runs steps 2 and 3 on the final block, writes everything under
results/final/ with its own names, and never overwrites an existing output. --out, --marker and --seeds (a smoke test
on the first seeds of the block) override the defaults for testing."""
import os, sys, json, gzip, random, statistics as st, time
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ac_sim02 as S                                         # T5-1: the 0.2 driver (T3-1)

FINAL = '--final' in sys.argv


def _arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


_N = int(os.path.basename(S.CONFIG_PATH)[len('experiment1_v'):-len('.json')])   # T5-1: the configuration's version
VER = f'v{_N}'
PREV = f'v{_N - 1}'
OUT = _arg('--out', os.path.join(S.ROOT, 'results', 'final') if FINAL else os.path.join(S.ROOT, 'results'))
TAG = f'controls_final_{VER}' if FINAL else f'controls_{VER}'
EVDIR = os.path.join(OUT, f'events_final_{VER}' if FINAL else f'events_{VER}')
WORLDS = ('symmetric', 'steep', 'lopsided')


def regression(prev_path, cells):
    """Every mean of the previous version's summary against the new cells, or None when that summary is absent."""
    if not os.path.exists(prev_path):
        return None
    prev = json.load(open(prev_path))['cells']
    worst = 0.0; compared = 0
    for k, c in prev.items():
        new = cells[k]['summary']
        for m, d in c['summary'].items():
            if d['mean'] is None:
                continue
            worst = max(worst, abs(d['mean'] - new[m]['mean'])); compared += 1
    return dict(compared=compared, largest_difference=worst)
ARMS = S.CFG['control_arms']
TR = S.CFG['training_seeds_zip_tuning']
EV = (dict(first=S.CFG['seed_blocks']['comparator_final'][0], last=S.CFG['seed_blocks']['comparator_final'][1])
      if FINAL else S.CFG['evaluation_seeds'])
PUB = S.CFG['informed_controls']['zip_published']['params']
WORKERS = 6
CODE_SHA = __import__('hashlib').sha256(S.canon(S.CODE_ID).encode()).hexdigest()


def zip_arm(i, prm):
    return dict(policy='zip', unconstrained=False, zip_params=prm, zip_learning='latent', label=f'ZIP-candidate-{i}')


def tune_job(args):
    i, prm, w, seed = args
    res = S.run_one(w, zip_arm(i, prm), None, seed)
    if res['violations']:
        raise RuntimeError(f'violation in tuning run {i} {w} {seed}: {res["violations"]}')
    m = S.run_measures(res)
    band = S.CFG['worlds'][w]['v_max'] - S.CFG['worlds'][w]['c_min']
    err = m['abs_err'] / band if m['abs_err'] is not None else 1.0        # no-trade penalty: the full band
    return i, w, m['eff'] - err


def score(rs):
    by = {}
    for i, w, v in rs:
        by.setdefault(i, {}).setdefault(w, []).append(v)
    return {i: st.mean(st.mean(x) for x in d.values()) for i, d in by.items()}


PER_KEYS = ('eff', 'eff_cap', 'trades', 'stop', 'ticks', 'mean_price', 'spread', 'resid_feasible', 'resid_continuous',
            'extramarginal', 'loss_trades', 'quotes', 'opportunities')


def eval_job(args):
    arm, w, Q, seed, g = args
    res = S.run_one(w, arm, Q, seed, grid_step=g)
    return dict(world=w, arm=arm, Q=Q, seed=seed, grid_step=g, code_sha=CODE_SHA, trace_sha=res['trace_sha'], n_events=res['n_events'],
                violations=res['violations'], violation_detail=res['violation_detail'][:5], wealth=res['wealth'],
                measures=S.run_measures(res), periods=[{k: p[k] for k in PER_KEYS} for p in res['periods']])


def sample_job(args):
    arm, w, Q, seed, g = args
    res = S.run_one(w, arm, Q, seed, record=True, grid_step=g)
    rep = S.replay_run(res['events'])                   # raises ReplayMismatch on any differing event
    path = os.path.join(EVDIR, f"{w}_{arm}_Q{Q or 'none'}_g{g}_{seed}.jsonl.gz")
    with gzip.open(path, 'wt') as f:
        for e in res['events']:
            f.write(S.canon(e) + '\n')
    return [arm, w, Q, seed, g], res['trace_sha'], rep['trace_sha'], res['n_events']


def rerun_job(args):
    arm, w, Q, seed, g = args
    return [arm, w, Q, seed, g], S.run_one(w, arm, Q, seed, grid_step=g)['trace_sha']


def key(arm, w, Q, g=5):
    return f"{w}|{arm}|Q{Q or 'none'}" + ('' if g == 5 else f"|g{g}")


def final_preconditions():
    """The final block is generated once, after the analysis is frozen, from a verified harness checkout."""
    S.require_verified_harness()
    marker = _arg('--marker', os.path.join(S.ROOT, 'plan', 'ANALYSIS_FROZEN.json'))
    if not os.path.exists(marker):
        raise SystemExit(f'STOP: no analysis freeze marker at {marker}; freeze the analysis first')
    sys.path.insert(0, os.path.join(S.ROOT, 'analysis'))
    import analyze as Z
    frozen = json.load(open(marker))
    if frozen.get('analysis_code') != Z.analysis_code_hash():
        raise SystemExit('STOP: the analysis code differs from the frozen analysis')
    if os.path.exists(os.path.join(OUT, f'{TAG}.json')) or os.path.exists(os.path.join(OUT, f'{TAG}_runs.jsonl.gz')):
        raise SystemExit(f'STOP: {OUT} already holds a final comparator block; it is never overwritten')
    return frozen


RECORD_01 = ('controls_v15', 'controls_final_v15', 'events_v15', 'events_final_v15', 'zip_tuning_v15',
             'zi_u_discipline_benchmarks_v15', 'regression_v14_v15')   # the 0.1 record's output names (never written)


def never_overwrite():
    """T5-1: no output of this version is ever overwritten, in either mode (a 0.2 run never replaces a record); a
    configuration of version 15 or earlier, whose names are the 0.1 record's, is refused outright."""
    if _N <= 15:
        raise SystemExit(f'STOP: {VER} is the 0.1 record\'s configuration version; run_controls02 runs v16 or later '
                         '(EXP1_CONFIG=experiment1_v16.json)')
    mine = (TAG, os.path.basename(EVDIR), f'zip_tuning_{VER}', f'zi_u_discipline_benchmarks_{VER}',
            f'regression_{PREV}_{VER}')
    if set(mine) & set(RECORD_01):
        raise SystemExit(f'STOP: {OUT}: an output name of this run is the 0.1 record\'s; nothing is written')
    held = [p for p in (f'{TAG}.json', f'{TAG}_runs.jsonl.gz', f'{TAG}_INVALID.json', f'zip_tuning_{VER}.json',
                        f'zi_u_discipline_benchmarks_{VER}.json', f'regression_{PREV}_{VER}.json', f'results_run_{TAG}.log')
            if os.path.exists(os.path.join(OUT, p))]
    if held or (os.path.isdir(EVDIR) and os.listdir(EVDIR)):
        raise SystemExit(f'STOP: {OUT} already holds outputs of {TAG} ({held or EVDIR}); they are never overwritten')


if __name__ == '__main__':
    t0 = time.time()
    frozen = final_preconditions() if FINAL else None
    never_overwrite()
    os.makedirs(OUT, exist_ok=True); os.makedirs(EVDIR, exist_ok=True)
    log = open(os.path.join(OUT, f'results_run_{TAG}.log'), 'w')

    def say(msg):
        line = f"[{time.time() - t0:7.0f}s] {msg}"
        print(line, flush=True); log.write(line + '\n'); log.flush()

    # 1. tuning (development mode only) --------------------------------------------------------------------
    tuning = None
    if not FINAL:
        rnd = random.Random(20260928)
        cands = [dict(PUB)]
        for _ in range(60):
            bl = rnd.uniform(0.05, 0.6); gl = rnd.uniform(0.0, 0.3); ml = rnd.uniform(0.0, 0.2)
            cands.append(dict(beta_lo=bl, beta_hi=min(1.0, bl + rnd.uniform(0, 0.4)), gamma_lo=gl,
                              gamma_hi=gl + rnd.uniform(0, 0.2), m_lo=ml, m_hi=ml + rnd.uniform(0, 0.4),
                              cr=rnd.uniform(0, 0.1), ca=rnd.uniform(0, 5)))
        s1_seeds = range(TR['first'], TR['first'] + 60); s2_seeds = range(TR['first'], TR['last'] + 1)
        with Pool(WORKERS) as pool:
            s1 = score(pool.map(tune_job, [(i, c, w, s) for i, c in enumerate(cands) for w in WORLDS for s in s1_seeds],
                                chunksize=30))
            top = sorted(s1, key=lambda i: -s1[i])[:5]
            stage2_set = sorted(set(top) | {0})
            s2 = score(pool.map(tune_job, [(i, cands[i], w, s) for i in stage2_set for w in WORLDS for s in s2_seeds],
                                chunksize=30))
        best = max(top, key=lambda i: s2[i])
        tuned = cands[best]
        tuning = dict(objective='mean over uncapped worlds of run efficiency minus run |mean price - midpoint| / band; '
                                'a run with no trades scores price error 1.0 (the full band)',
                      stage1_seeds=f"{TR['first']}-{TR['first'] + 59}", stage2_seeds=f"{TR['first']}-{TR['last']}",
                      candidates=len(cands), candidate_generator='random.Random(20260928), as in v4',
                      published_stage1=s1[0], published_stage2=s2[0], top5_stage1={str(i): s1[i] for i in top},
                      stage2={str(i): s2[i] for i in stage2_set}, winner=best, tuned=tuned)
        json.dump(tuning, open(os.path.join(OUT, f'zip_tuning_{VER}.json'), 'w'), indent=1)
        say(f"tuning: published stage1 {s1[0]:.4f}, stage2 {s2[0]:.4f}; winner {best} stage2 {s2[best]:.4f}")
        cfg_tuned = S.CFG['informed_controls']['zip_tuned']['params']
        if any(abs(cfg_tuned[k] - tuned[k]) > 1e-12 for k in cfg_tuned):
            say('STOP: the tuning winner differs from the tuned parameters in the configuration; update the config first')
            sys.exit(2)

    # 2. evaluation ------------------------------------------------------------------------------------------
    last = EV['last'] if not _arg('--seeds') else EV['first'] + int(_arg('--seeds')) - 1
    seeds = range(EV['first'], last + 1)
    FG = [(c['arm'], c['world'], c['Q'], c['grid_step']) for c in S.CFG['finer_grid_cells']]
    tasks = [(a, w, Q, s, 5) for a in ARMS for w in WORLDS for Q in (None, S.CFG['capacity_Q']) for s in seeds]
    tasks += [(a, w, Q, s, g) for (a, w, Q, g) in FG for s in seeds]
    cells = {}; invalid = []; hashes = {}
    with gzip.open(os.path.join(OUT, f'{TAG}_runs.jsonl.gz'), 'wt') as fout, Pool(WORKERS) as pool:
        for n, row in enumerate(pool.imap_unordered(eval_job, tasks, chunksize=20), 1):
            fout.write(json.dumps(row, separators=(',', ':')) + '\n')
            k = key(row['arm'], row['world'], row['Q'], row['grid_step'])
            cells.setdefault(k, []).append((row['seed'], row['measures']))
            hashes[(row['arm'], row['world'], row['Q'], row['seed'], row['grid_step'])] = row['trace_sha']
            if row['violations']:
                invalid.append(row)
            if n % 5000 == 0:
                say(f"evaluated {n}/{len(tasks)} runs")
    if invalid:
        json.dump(invalid[:200], open(os.path.join(OUT, f'{TAG}_INVALID.json'), 'w'), indent=1)
        say(f"STOP: {len(invalid)} runs violated a check; summaries not exported (see {TAG}_INVALID.json)")
        sys.exit(3)
    say(f"evaluation done: {len(tasks)} runs, 0 violations")

    # 3. sampled streams: record, replay, rerun in fresh processes ---------------------------------------------
    k_seeds = list(seeds)[:S.CFG['events_sample_seeds_per_cell']]
    samp = [(a, w, Q, s, 5) for a in ARMS for w in WORLDS for Q in (None, S.CFG['capacity_Q']) for s in k_seeds]
    samp += [(a, w, Q, s, g) for (a, w, Q, g) in FG for s in k_seeds]
    with Pool(WORKERS) as pool:
        rec = pool.map(sample_job, samp)
    with Pool(WORKERS) as pool:
        rer = pool.map(rerun_job, samp)
    replay_fail = sum(1 for _, a, b, _ in rec if a != b)
    record_vs_eval = sum(1 for (t, a, _, _) in rec if a != hashes[tuple(t)])
    rerun_fail = sum(1 for (t, h) in rer if h != hashes[tuple(t)])
    say(f"sampled streams: {len(samp)} saved; replay mismatches {replay_fail}; recorded-vs-evaluation hash "
        f"mismatches {record_vs_eval}; fresh-process rerun mismatches {rerun_fail}")
    if replay_fail or record_vs_eval or rerun_fail:
        say('STOP: a replay or hash check failed; summaries not exported')
        sys.exit(4)

    # 4. summaries, benchmarks, regression -----------------------------------------------------------------------
    out = dict(version=VER, mode='final comparator block' if FINAL else 'development',
               seeds=f"{EV['first']}-{last}", runs_per_cell=len(seeds), code=S.CODE_ID, runtime=S.RUNTIME,
               tuning=tuning, analysis_frozen=frozen,
               determinism=dict(sampled_runs=len(samp), replay_mismatches=replay_fail,
                                record_vs_evaluation_mismatches=record_vs_eval, rerun_mismatches=rerun_fail),
               violations_total=0, cells={})
    for k, rows in sorted(cells.items()):
        rows = [m for _, m in sorted(rows, key=lambda t: t[0])]
        out['cells'][k] = dict(summary=S.summarize_runs(rows), runs=len(rows))
    json.dump(out, open(os.path.join(OUT, f'{TAG}.json'), 'w'), indent=1)
    if not FINAL:
        zu = {}
        for w in WORLDS:
            sm = out['cells'][key('ZI-U', w, None)]['summary']
            zu[w] = {m: sm[m] for m in ('inadmissible_share', 'exposure_share', 'realized_loss_share', 'eff')}
        json.dump(dict(source=f'controls_{VER} development block, 1,000 runs per world, run-level means of within-run '
                              'shares', benchmarks=zu),
                  open(os.path.join(OUT, f'zi_u_discipline_benchmarks_{VER}.json'), 'w'), indent=1)
        reg = regression(os.path.join(OUT, f'controls_{PREV}.json'), out['cells'])
        if reg is None:
            say(f"regression vs {PREV}: skipped, controls_{PREV}.json is not present in {OUT}")
        else:
            json.dump(reg, open(os.path.join(OUT, f'regression_{PREV}_{VER}.json'), 'w'), indent=1)
            say(f"regression vs {PREV}: {reg['compared']} cell means compared (every measure), largest absolute "
                f"difference {reg['largest_difference']:.3g}")
    say("all done")
