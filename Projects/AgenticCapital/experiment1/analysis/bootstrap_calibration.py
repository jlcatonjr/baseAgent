#!/usr/bin/env python3
"""bootstrap_calibration.py: false-equivalence rate at the margin for Welch t and studentized-bootstrap intervals,
on pseudo-LLM cells drawn from ZI-C runs (even seeds) shifted to sit exactly at the margin, against the odd-seed
half as comparator. Writes results/bootstrap_calibration_v5.json."""
import json, gzip, sys, os, time, numpy as np
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analysis as A
rows = {}
with gzip.open(os.path.join(ROOT, 'results', 'controls_v5_runs.jsonl.gz'), 'rt') as f:
    for line in f:
        r = json.loads(line); rows.setdefault((r['arm'], r['world'], r['Q']), []).append((r['seed'], r['measures']))
for k in rows:                                      # the runner writes rows in completion order; fix the order
    rows[k].sort(key=lambda t: t[0])
def split(arm, w, key):
    rr = rows[(arm, w, None)]
    return (np.array([m[key] for s, m in rr if s % 2 == 1 and m[key] is not None]),
            np.array([m[key] for s, m in rr if s % 2 == 0 and m[key] is not None]))
rng = np.random.default_rng(11)
L = A.LEVEL; B = 4999
def boot_t_bounds(x, y, B, rng):
    """Studentized bootstrap for mean(x) - mean(y): returns (lower, upper) of the (1 - 2L) interval."""
    nx, ny = len(x), len(y)
    d = x.mean() - y.mean(); se = np.sqrt(x.var(ddof=1)/nx + y.var(ddof=1)/ny)
    xb = x[rng.integers(0, nx, size=(B, nx))]; yb = y[rng.integers(0, ny, size=(B, ny))]
    db = xb.mean(1) - yb.mean(1); seb = np.sqrt(xb.var(1, ddof=1)/nx + yb.var(1, ddof=1)/ny)
    t = (db - d) / np.where(seb > 0, seb, np.inf)
    qlo, qhi = np.quantile(t, [L, 1 - L])
    return d - qhi * se, d - qlo * se
def welch_bounds(x, y):
    nx, ny = len(x), len(y); a = x.var(ddof=1)/nx; b = y.var(ddof=1)/ny; se = np.sqrt(a+b)
    df = (a+b)**2/(a**2/(nx-1)+b**2/(ny-1)); d = x.mean()-y.mean(); t = stats.t.ppf(1-L, df)
    return d - t*se, d + t*se
out = {}
for w, key, delta, D in (('symmetric', 'abs_err', 2.0, 3000), ('steep', 'abs_err', 2.0, 3000), ('symmetric', 'eff', 0.02, 2000)):
    ref, pool = split('ZI-C', w, key)
    for n in (30, 60):
        t0 = time.time()
        for mode in ('boundary', 'null0'):
            shift = (delta if mode == 'boundary' else 0.0) - (pool.mean() - ref.mean())
            eq_b = eq_w = 0
            for _ in range(D):
                x = pool[rng.integers(0, len(pool), size=n)] + shift
                lo, hi = boot_t_bounds(x, ref, B, rng)
                eq_b += (lo > -delta) and (hi < delta)
                lo, hi = welch_bounds(x, ref)
                eq_w += (lo > -delta) and (hi < delta)
            out[f'{w} {key} n={n} {mode}'] = dict(bootstrap_t=eq_b / D, welch=eq_w / D, draws=D)
            print(w, key, n, mode, 'boot-t', eq_b / D, 'welch', eq_w / D, f'{time.time()-t0:.0f}s', flush=True)
json.dump(out, open(os.path.join(ROOT, 'results', 'bootstrap_calibration_v5.json'), 'w'), indent=1)
