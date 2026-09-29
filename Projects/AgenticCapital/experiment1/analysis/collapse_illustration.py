#!/usr/bin/env python3
"""collapse_illustration.py: what the collapse-sensitivity report (A10) typically shows for an LLM cell that truly
equals ZI-C, at the planned sizes. For each size, 200 samples drawn afresh from ZI-C's development runs (the LLM
cell) and 1,000 comparator runs; each classified by the production three-way rule (analysis settings); for every
'equivalent' result, the tipping share p* of collapsed runs that would reverse it and the probability (1 - p*)^n that
n runs would contain none. Writes results/collapse_illustration_v7.json."""
import os, sys, json
import numpy as np
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analysis as A
import simengine as E

REPS = 200
CASES = [('symmetric', n) for n in (60, 120, 240, 400)] + [('steep', n) for n in (70, 140, 280, 400)]


def job(case):
    world, n = case
    rng = np.random.default_rng([20261006, n, len(world)])
    comp = E.values('ZI-C', world, 'eff')
    p, q, eq = [], [], 0
    for _ in range(REPS):
        x = E.draw(rng, comp, n); y = E.draw(rng, comp, 1000)
        r = A.three_way(x, y, A.AN['delta_efficiency'], bounds=(0.0, 1.0))
        if r['classification'] == 'equivalent':
            eq += 1
            s = A.collapse_sensitivity(r['equivalence_interval'][0], -A.AN['delta_efficiency'], float(np.mean(x)), n)
            p.append(s['tipping_share']); q.append(s['probability_unseen'])
    return dict(world=world, n=n, samples=REPS, equivalent=eq, median_tipping_share=float(np.median(p)),
                median_probability_unseen=float(np.median(q)), share_labelled_approximate=float(np.mean([v >= 0.05 for v in q])))


if __name__ == '__main__':
    with Pool(6) as pool:
        rows = pool.map(job, CASES, chunksize=1)
    for r in rows:
        print(r)
    json.dump(dict(reps=REPS, settings=f'analysis defaults (B = {A.BOOT_B})', rows=rows),
              open(os.path.join(ROOT, 'results', 'collapse_illustration_v7.json'), 'w'), indent=1)
