#!/usr/bin/env python3
# Lifecycle: EVIDENCE (T5-1). Created: 2026-10-12. Retire with T5-1's execution, once its result is recorded in the
# amendment (spec/AMENDMENT-T5-1-0.2.0-draft.md) and the full-scale regression of run_controls02 replaces it.
"""check_controls02_equivalence.py (T5-1 draft): run_controls02.py's development-mode outputs on a seed subset against
the 0.1 record of run_controls.py v15. Offline; no model is called; nothing is written under results/.

1. runs `run_controls02.py --out <OUT>/run_controls02 --seeds N` in a subprocess (development mode: the full ZIP tuning,
   whose winner must equal the configuration's tuned parameters, then every control cell on the first N evaluation
   seeds, the sampled streams recorded, replayed and rerun in fresh processes);
2. compares every run row it wrote with the 0.1 row of the same (arm, world, Q, seed, grid_step) in
   results/controls_v15_runs.jsonl.gz: the run-level measures, the per-period outcomes, the violations, the wealth and
   the number of events must be equal, and the trace hash must equal the recorded one once the start event carries the
   recorded 0.1 code identity (the recorded-identity substitution: each run is re-run here with ac_sim02 to obtain its
   stream; that stream's own hash must also equal the row's 0.2 trace hash);
3. compares every saved stream (events_vNN/) with the 0.1 stream of the same name in results/events_v15/, event by event,
   the start event's code identity excepted;
4. compares every cell summary (controls_vNN.json) with ac_sim02.summarize_runs over the 0.1 rows of the same seeds.
The report is written to <OUT>/equivalence_report.json and printed; the exit status is 0 only if every comparison
holds. Exposure rule (D9): only results/controls_v15_runs.jsonl.gz and results/events_v15/ are read.

Usage: EXP1_CONFIG=experiment1_v16.json python3 sim/check_controls02_equivalence.py --out SCRATCH [--seeds N]
"""
import argparse
import gzip
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REC_RUNS = os.path.join(ROOT, 'results', 'controls_v15_runs.jsonl.gz')
REC_EVENTS = os.path.join(ROOT, 'results', 'events_v15')


def key(r):
    return (r['arm'] if isinstance(r['arm'], str) else r['arm']['label'], r['world'], r['Q'], r['seed'], r['grid_step'])


def read_stream(path):
    with gzip.open(path, 'rt') as f:
        return [json.loads(x) for x in f]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True, help='a scratch directory outside results/')
    ap.add_argument('--seeds', type=int, default=3)
    a = ap.parse_args()
    out = os.path.realpath(a.out)
    if out == os.path.realpath(os.path.join(ROOT, 'results')) or out.startswith(os.path.realpath(ROOT) + os.sep):
        raise SystemExit('STOP: --out must be a scratch directory outside the experiment (never results/)')
    os.makedirs(out, exist_ok=True)
    sys.path.insert(0, HERE)
    import ac_sim02 as S
    rc_out = os.path.join(out, 'run_controls02')
    t0 = time.time()
    proc = subprocess.run([sys.executable, os.path.join(HERE, 'run_controls02.py'), '--out', rc_out,
                           '--seeds', str(a.seeds)], env=dict(os.environ), capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(f'run_controls02 stopped ({proc.returncode}):\n{proc.stdout}\n{proc.stderr}')
    ver = 'v' + os.path.basename(S.CONFIG_PATH)[len('experiment1_v'):-len('.json')]
    tag = f'controls_{ver}'
    with gzip.open(os.path.join(rc_out, f'{tag}_runs.jsonl.gz'), 'rt') as f:
        new = {key(r): r for r in map(json.loads, f)}
    seeds = {k[3] for k in new}
    old = {}
    with gzip.open(REC_RUNS, 'rt') as f:
        for line in f:
            r = json.loads(line)
            if r['seed'] in seeds:
                old[key(r)] = r
    rep = dict(config=os.path.basename(S.CONFIG_PATH), seeds=sorted(seeds), runs=len(new),
               code_sha_02=hashlib.sha256(S.canon(S.CODE_ID).encode()).hexdigest(), mismatches=[])
    miss = sorted(set(new) ^ set(old), key=repr)
    if miss:
        rep['mismatches'].append(dict(what='run set', detail=[list(k) for k in miss[:20]]))
    recorded_code = None
    # 2. rows
    fields = ('measures', 'periods', 'violations', 'violation_detail', 'wealth', 'n_events')
    trace_ok = 0
    for k in sorted(set(new) & set(old), key=repr):
        n, o = new[k], old[k]
        for fld in fields:
            if n[fld] != o[fld]:
                rep['mismatches'].append(dict(what=fld, run=list(k)))
        res = S.run_one(n['world'], n['arm'], n['Q'], n['seed'], grid_step=n['grid_step'])
        if res['trace_sha'] != n['trace_sha']:
            rep['mismatches'].append(dict(what='0.2 trace hash (rerun vs row)', run=list(k)))
        if recorded_code is None:
            name = f"{n['world']}_{k[0]}_Q{n['Q'] or 'none'}_g{n['grid_step']}_{n['seed']}.jsonl.gz"
            p = os.path.join(REC_EVENTS, name)
            recorded_code = read_stream(p)[0]['code'] if os.path.exists(p) else None
        ev = list(res['events'])
        ev[0] = dict(ev[0], code=recorded_code)
        if hashlib.sha256(S.canon(ev).encode()).hexdigest() == o['trace_sha']:
            trace_ok += 1
        else:
            rep['mismatches'].append(dict(what='trace hash under the recorded identity', run=list(k)))
    rep['rows_compared'] = len(set(new) & set(old))
    rep['trace_hashes_equal_under_recorded_identity'] = trace_ok
    # 3. saved streams
    evdir = os.path.join(rc_out, f'events_{ver}')
    streams = sorted(os.listdir(evdir))
    same = 0
    for name in streams:
        mine, theirs = read_stream(os.path.join(evdir, name)), read_stream(os.path.join(REC_EVENTS, name))
        mine[0] = dict(mine[0], code=theirs[0]['code'])
        if mine == theirs:
            same += 1
        else:
            rep['mismatches'].append(dict(what='saved stream', file=name))
    rep['streams_compared'] = len(streams)
    rep['streams_equal'] = same
    # 4. cell summaries
    with open(os.path.join(rc_out, f'{tag}.json')) as f:
        summ = json.load(f)
    cells_ok = 0
    by = {}
    for k, r in old.items():
        arm, w, Q, seed, g = k
        ck = f"{w}|{arm}|Q{Q or 'none'}" + ('' if g == 5 else f"|g{g}")
        by.setdefault(ck, []).append((seed, r['measures']))
    for ck, rows in sorted(by.items()):
        want = S.summarize_runs([m for _, m in sorted(rows, key=lambda t: t[0])])
        if json.loads(json.dumps(want)) == summ['cells'].get(ck, {}).get('summary'):
            cells_ok += 1
        else:
            rep['mismatches'].append(dict(what='cell summary', cell=ck))
    rep['cells_compared'] = len(by)
    rep['cells_equal'] = cells_ok
    rep['determinism_02'] = summ['determinism']
    with open(os.path.join(rc_out, f'zip_tuning_{ver}.json')) as f:
        tun = json.load(f)
    want = S.CFG['informed_controls']['zip_tuned']['params']
    tuned_equal = set(want) == set(tun['tuned']) and all(abs(want[k] - tun['tuned'][k]) <= 1e-12 for k in want)
    if not tuned_equal:
        rep['mismatches'].append(dict(what='tuned parameters', tuned=tun['tuned'], configured=want))
    rep['tuning'] = dict(winner=tun['winner'], tuned_equals_configured=tuned_equal,
                         published_stage2=tun['published_stage2'], winner_stage2=tun['stage2'][str(tun['winner'])])
    rep['recorded_code_identity_sha'] = hashlib.sha256(S.canon(recorded_code).encode()).hexdigest()
    rep['seconds'] = round(time.time() - t0, 1)
    rep['passed'] = not rep['mismatches']
    with open(os.path.join(out, 'equivalence_report.json'), 'w') as f:
        json.dump(rep, f, indent=1)
    print(json.dumps(rep, indent=1))
    return 0 if rep['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
