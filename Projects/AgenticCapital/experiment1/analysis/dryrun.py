#!/usr/bin/env python3
"""dryrun.py: the A10 decision procedure applied to the non-LLM controls, as if they were LLM cells.

Every control cell's 1,000 runs are split by seed parity: odd seeds form the comparator (500 runs), even seeds the
pool a pseudo-LLM cell is drawn from (500 runs), so comparator and pseudo-LLM runs are independent. For each
scenario and cell size n, 4,000 pseudo-LLM cells of n runs are drawn from the pool (with replacement) and
classified exactly as an LLM cell would be, with the studentized bootstrap of analysis.py (here B = 1,999 per
draw, 2,000 draws per scenario and size; the comparator's bootstrap is computed once per scenario because the
comparator sample is fixed across draws). This reports the procedure's behaviour on the actual (bounded,
non-normal) outcome distributions: how often it declares conformity when the truth is conformity, how often it
wrongly declares equivalence at the margin, and how often it detects GD-sized and TAKE-sized differences.
Writes results/analysis_dryrun_v5.json."""
import os, sys, json, gzip, math, time
import numpy as np
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analysis as A

CFG = json.load(open(os.path.join(ROOT, 'config', 'experiment1_v5.json')))
AN = A.AN
rng = np.random.default_rng(20260929)
DRAWS = 2000
BDRY = 1999
NS = (30, 60, 120, 240)

runs = {}
with gzip.open(os.path.join(ROOT, 'results', 'controls_v5_runs.jsonl.gz'), 'rt') as f:
    for line in f:
        r = json.loads(line)
        runs.setdefault((r['arm'], r['world'], r['Q']), []).append((r['seed'], r['measures']))
for k in runs:                                      # the runner writes rows in completion order; fix the order
    runs[k].sort(key=lambda t: t[0])


def split(arm, world, key, Q=None):
    rows = runs[(arm, world, Q)]
    ref = np.array([m[key] for s, m in rows if s % 2 == 1 and m[key] is not None], float)
    pool = np.array([m[key] for s, m in rows if s % 2 == 0 and m[key] is not None], float)
    return ref, pool


def yboot(y, B=None):
    B = B or BDRY
    yb = y[rng.integers(0, len(y), size=(B, len(y)))]
    return yb.mean(1), yb.var(1, ddof=1) / len(y)


def classify_many(X, y, fn, B=None):
    yb = yboot(y, B)
    counts = {}
    for row in X:
        c = fn(A.BootT(row, y, B=B or BDRY, seed=int(rng.integers(1 << 31)), yboot=yb))
        counts[c] = counts.get(c, 0) + 1
    return {k: v / len(X) for k, v in counts.items()}


def three_way_rates(X, y, delta, level=A.LEVEL):
    def fn(bt):
        eq = bt.interval(1 - 2 * level); dr = bt.interval(1 - level)
        if dr[0] > delta: return 'materially_higher'
        if dr[1] < -delta: return 'materially_lower'
        if eq[0] > -delta and eq[1] < delta: return 'equivalent'
        return 'unresolved'
    r = classify_many(X, y, fn)
    return {k: r.get(k, 0.0) for k in ('equivalent', 'materially_higher', 'materially_lower', 'unresolved')}


def directional_rates(X, y, material, level=A.LEVEL):
    def fn(bt):
        lo, hi = bt.interval(1 - level)
        if hi < -material: return 'adds_materially'
        if hi < 0: return 'adds'
        if lo > 0: return 'subtracts'
        return 'unresolved'
    r = classify_many(X, y, fn)
    return {k: r.get(k, 0.0) for k in ('adds_materially', 'adds', 'subtracts', 'unresolved')}


def draw(pool, n):
    return pool[rng.integers(0, len(pool), size=(DRAWS, n))]


out = dict(draws=DRAWS, bootstrap_resamples=BDRY, level=A.LEVEL, family_size=A.M, comparator='odd seeds of the evaluation block (500 runs)',
           pool='even seeds (500 runs)', scenarios={})
t0 = time.time()
dE, dP, mat = AN['delta_efficiency'], AN['delta_price_equivalence'], AN['price_materiality']

def boundary_shift(pool, ref, target):
    """Shift that puts the pseudo-LLM population exactly `target` away from the comparator (the comparator sample
    is fixed across draws, so this is the true gap each draw is judged against)."""
    return target - (pool.mean() - ref.mean())


# C1-like: symmetric efficiency against ZI-C
refE, _ = split('ZI-C', 'symmetric', 'eff')
_, poolZ = split('ZI-C', 'symmetric', 'eff')
for arm, shift, label in (('ZI-C', 0.0, 'follows (ZI-C against ZI-C)'),
                          ('ZI-C', boundary_shift(poolZ, refE, dE), 'at the margin, gap exactly +0.02 (equivalence false)'),
                          ('ZIP-tuned', 0.0, 'tuned ZIP'), ('GD', 0.0, 'GD'), ('TAKE', 0.0, 'TAKE')):
    _, pool = split(arm, 'symmetric', 'eff')
    true_gap = float(pool.mean() + shift - refE.mean())
    out['scenarios'][f'C1 symmetric efficiency: {label}'] = dict(
        true_gap_in_pool=true_gap, by_n={n: three_way_rates(draw(pool, n) + shift, refE, dE) for n in NS})

# C2-like: symmetric price error against ZI-C (delta_P)
refP, poolP = split('ZI-C', 'symmetric', 'abs_err')
for arm, target, label in (('ZI-C', None, 'follows (ZI-C against ZI-C)'),
                           ('ZI-C', dP, 'at the margin, gap exactly +2 (equivalence false)'), ('GD', None, 'GD')):
    _, pool = split(arm, 'symmetric', 'abs_err')
    shift = 0.0 if target is None else boundary_shift(pool, refP, target)
    out['scenarios'][f'C2 symmetric price error: {label}'] = dict(
        true_gap_in_pool=float(pool.mean() + shift - refP.mean()),
        by_n={n: three_way_rates(draw(pool, n) + shift, refP, dP) for n in NS})

# C3-like: steep efficiency
refS, poolS = split('ZI-C', 'steep', 'eff')
for arm, target, label in (('ZI-C', None, 'follows (ZI-C against ZI-C)'),
                           ('ZI-C', dE, 'at the margin, gap exactly +0.02 (equivalence false)'), ('GD', None, 'GD')):
    _, pool = split(arm, 'steep', 'eff')
    shift = 0.0 if target is None else boundary_shift(pool, refS, target)
    out['scenarios'][f'C3 steep efficiency: {label}'] = dict(
        true_gap_in_pool=float(pool.mean() + shift - refS.mean()),
        by_n={n: three_way_rates(draw(pool, n) + shift, refS, dE) for n in NS})

# C5-like: lopsided price discovery (LLM error minus ZI-C error)
refL, poolLZ = split('ZI-C', 'lopsided', 'abs_err')
for arm, target, label in (('ZI-C', 0.0, 'no difference, gap exactly 0 (adds and subtracts false)'),
                           ('ZI-C', -mat, 'gap exactly -5 (adds materially false)'), ('ZIP', None, 'ZIP'), ('GD', None, 'GD')):
    _, pool = split(arm, 'lopsided', 'abs_err')
    shift = 0.0 if target is None else boundary_shift(pool, refL, target)
    out['scenarios'][f'C5 lopsided price error: {label}'] = dict(
        true_gap_in_pool=float(pool.mean() + shift - refL.mean()),
        by_n={n: directional_rates(draw(pool, n) + shift, refL, mat) for n in NS})

# C7-like: two pseudo-LLM cells (ZI-C against ZI-C, both of size n, both resampled)
_, pA = split('ZI-C', 'symmetric', 'eff'); rB, _ = split('ZI-C', 'symmetric', 'eff')
c7 = {}
for n in NS:
    counts = {}
    for _ in range(DRAWS):
        x = pA[rng.integers(0, len(pA), size=n)]; y = rB[rng.integers(0, len(rB), size=n)]
        bt = A.BootT(x, y, B=BDRY, seed=int(rng.integers(1 << 31)))
        eq = bt.interval(1 - 2 * A.LEVEL); dr = bt.interval(1 - A.LEVEL)
        c = ('materially_higher' if dr[0] > dE else 'materially_lower' if dr[1] < -dE else
             'equivalent' if (eq[0] > -dE and eq[1] < dE) else 'unresolved')
        counts[c] = counts.get(c, 0) + 1
    c7[n] = {k: counts.get(k, 0) / DRAWS for k in ('equivalent', 'materially_higher', 'materially_lower', 'unresolved')}
out['scenarios']['C7 two cells of the same trader (ZI-C against ZI-C, equal n)'] = dict(by_n=c7)

# C6-like: discipline, ZI-C (constrained, so no inadmissible quotes) and ZI-U as pseudo-LLM against ZI-U
zi_u = [m for s, m in runs[('ZI-U', 'symmetric', None)] if s % 2 == 1]
for arm in ('ZI-C', 'ZI-U'):
    pool = [m for s, m in runs[(arm, 'symmetric', None)] if s % 2 == 0]
    res = {}
    for n in NS:
        counts = {}
        for _ in range(400):
            sample = [pool[i] for i in rng.integers(0, len(pool), size=n)]
            c = A.discipline(sample, zi_u, tau=AN['discipline_tolerance'])['classification']
            counts[c] = counts.get(c, 0) + 1
        res[n] = {k: v / 400 for k, v in counts.items()}
    out['scenarios'][f'C6 symmetric discipline: {arm} against ZI-U (400 draws)'] = dict(by_n=res)

out['seconds'] = time.time() - t0
json.dump(out, open(os.path.join(ROOT, 'results', 'analysis_dryrun_v5.json'), 'w'), indent=1)
for k, v in out['scenarios'].items():
    print(k, '| gap', round(v.get('true_gap_in_pool', float('nan')), 4))
    for n, r in v['by_n'].items():
        print('   n =', n, {a: round(b, 3) for a, b in r.items()})
