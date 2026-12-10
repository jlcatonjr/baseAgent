#!/usr/bin/env python3
"""production_check.py: the boundary scenarios of the calibration repeated at the analysis's own settings (round 4:
the calibration's three-way contrasts use 1,999 resamples and a fresh bootstrap seed per replication, the analysis
9,999 and one fixed seed). Feasible populations (simengine), both samples drawn afresh, 2,000 replications per
scenario, every contrast classified by the production functions with their defaults (B = 9,999, seed 20261001) and
the declared ranges. Reports each false-claim rate with its one-sided 95% Clopper-Pearson upper bound, beside the
per-contrast target a = 0.625%. Writes results/production_check_v7.json."""
import os, sys, json, time
import numpy as np
from scipy import stats
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analysis as A
import simengine as E

DRAWS, CHUNK = 2000, 100
dE, dP, MAT = A.AN['delta_efficiency'], A.AN['delta_price_equivalence'], A.AN['price_materiality']
R_EFF = tuple(A.AN['outcome_ranges']['efficiency']); R_ERR = tuple(A.AN['outcome_ranges']['abs_price_error'])
SCEN = [  # name, kind, world, measure, gap, n
    ('C1 efficiency, gap +0.02', 'three_way', 'symmetric', 'eff', dE, 60),
    ('C1 efficiency, gap +0.02, 120 runs', 'three_way', 'symmetric', 'eff', dE, 120),
    ('C1 efficiency, gap -0.02', 'three_way', 'symmetric', 'eff', -dE, 60),
    ('C1 efficiency, gap 0 (directions false)', 'three_way', 'symmetric', 'eff', 0.0, 60),
    ('C3 efficiency, gap +0.02', 'three_way', 'steep', 'eff', dE, 60),
    ('C3 efficiency, gap -0.02', 'three_way', 'steep', 'eff', -dE, 60),
    ('C2 price error, gap +2', 'three_way', 'symmetric', 'abs_err', dP, 60),
    ('C4 price error, gap +2', 'three_way', 'steep', 'abs_err', dP, 60),
    ('C7 two LLM cells, gap +0.02', 'three_way_llm2', 'symmetric', 'eff', dE, 60),
    ('C5 price error, gap 0', 'directional', 'lopsided', 'abs_err', 0.0, 60),
    ('C5 price error, gap -4.99', 'directional', 'lopsided', 'abs_err', -MAT + 0.01, 60),
    ('C8 GD against the informed controls (GD included)', 'c8', 'symmetric', 'eff', 0.0, 60),
]


def job(args):
    si, chunk = args
    name, kind, world, m, gap, n = SCEN[si]
    rng = np.random.default_rng([20261005, si, chunk])
    bounds = R_EFF if m == 'eff' else R_ERR
    out = {}
    tally = lambda c: out.__setitem__(c, out.get(c, 0) + 1)                     # noqa: E731
    if kind in ('three_way', 'three_way_llm2'):
        comp = E.values('ZI-C', world, m)
        pop, g = E.llm_population(comp, comp, gap, 1.0, bounds=bounds)
        truth = E.truth_three_way(g, dE if m == 'eff' else dP)
        for _ in range(CHUNK):
            x = E.draw(rng, pop, n); y = E.draw(rng, comp, n if kind == 'three_way_llm2' else 1000)
            c = A.three_way(x, y, dE if m == 'eff' else dP, bounds=bounds)['classification']
            tally('FALSE' if E.false_claim(c, truth) else c)
    elif kind == 'directional':
        rows = E.rows('ZI-C', world); err = np.array([r['abs_err'] for r in rows])
        new, g = E.llm_population(err, err, gap, 1.0, bounds=R_ERR)
        truth = E.truth_directional(g, MAT)
        for _ in range(CHUNK):
            xi = rng.integers(0, len(rows), size=n); yi = rng.integers(0, len(rows), size=1000)
            x = [dict(rows[i], abs_err=float(new[i])) for i in xi]
            c = A.price_discovery(x, [rows[i] for i in yi], bounds=R_ERR)['classification']
            tally('FALSE' if E.false_claim(c, truth) else c)
    else:
        ctrl = {c: E.values(c, world, 'eff') for c in A.INFORMED}
        for _ in range(CHUNK):
            x = E.draw(rng, ctrl['GD'], n)
            ys = {c: E.draw(rng, v, 1000) for c, v in ctrl.items()}
            c = A.outperforms_all(x, ys, bounds=R_EFF)['classification']
            tally('FALSE' if E.false_claim(c, set()) else c)
    return si, out


if __name__ == '__main__':
    t0 = time.time()
    with Pool(6) as pool:
        parts = pool.map(job, [(si, k) for si in range(len(SCEN)) for k in range(DRAWS // CHUNK)], chunksize=1)
    agg = {}
    for si, out in parts:
        d = agg.setdefault(si, {})
        for k, v in out.items():
            d[k] = d.get(k, 0) + v
    rows = []
    for si, (name, kind, world, m, gap, n) in enumerate(SCEN):
        d = agg[si]; tot = sum(d.values()); f = d.get('FALSE', 0)
        rows.append(dict(name=name, n=n, draws=tot, false_claims=f, rate=f / tot,
                         upper95=float(stats.beta.ppf(0.95, f + 1, tot - f)), outcomes={k: v / tot for k, v in d.items()}))
        print(name, n, f'{f}/{tot}', f'{f / tot:.4f}', f"upper {rows[-1]['upper95']:.4f}", flush=True)
    json.dump(dict(settings=f'analysis defaults: B = {A.BOOT_B}, seed {A.BOOT_SEED}', target=A.LEVEL, draws=DRAWS,
                   scenarios=rows, seconds=time.time() - t0),
              open(os.path.join(ROOT, 'results', 'production_check_v7.json'), 'w'), indent=1)
    print(f'done in {time.time() - t0:.0f}s')
