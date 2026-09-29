#!/usr/bin/env python3
"""calibration.py v3: operating characteristics of the A10 procedure, with both samples drawn afresh in every
replication (round 3: the v2.1 dry run held the comparator fixed, which made its error rates conservative). Round 4:
pseudo-LLM populations are feasible outcome distributions (simengine: the base cell located and scaled on the logit
scale of the outcome's declared range), and every contrast gets the declared range explicitly.

Error scenarios put a pseudo-LLM population exactly at a boundary or beyond it (both margins, larger spreads, runs
without trades, rare failure runs) and count every false claim. Power scenarios use control arms whose true gap is
known from their populations. Each scenario and size: 2,000 replications; 4,000 for the price-error boundaries and 2,000
for C8's boundary (where the first pass sat near the level); three-way contrasts use bootstrap-t with 1,999
resamples and a fresh bootstrap seed per replication (the analysis uses 9,999 and one fixed seed); C5 and C8 use the
analysis settings. production_check.py repeats the boundary scenarios at the analysis settings. Writes
results/calibration_v7.json."""
import os, sys, json, time
import numpy as np
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analysis as A
import simengine as E

B = 1999
DRAWS = 2000
CHUNK = 250
dE, dP, MAT, TAU = (A.AN['delta_efficiency'], A.AN['delta_price_equivalence'], A.AN['price_materiality'],
                    A.AN['discipline_tolerance'])
EFF_RANGE = tuple(A.AN['outcome_ranges']['efficiency']); ERR_RANGE = tuple(A.AN['outcome_ranges']['abs_price_error'])

# (name, kind, spec, sizes, purpose); kinds: three_way, three_way_llm2, price_gate, directional, bounds, c8
SCENARIOS = [
    # error rates at and beyond the boundaries
    ('C1 symmetric efficiency, gap +0.02', 'three_way', dict(arm='ZI-C', world='symmetric', m='eff', gap=dE), (60, 120, 240), 'error'),
    ('C1 symmetric efficiency, gap -0.02', 'three_way', dict(arm='ZI-C', world='symmetric', m='eff', gap=-dE), (60, 120, 240), 'error'),
    ('C1 symmetric efficiency, gap 0 (directions false)', 'three_way', dict(arm='ZI-C', world='symmetric', m='eff', gap=0.0), (60, 120), 'error'),
    ('C1 symmetric efficiency, gap +0.02, spread x2', 'three_way', dict(arm='ZI-C', world='symmetric', m='eff', gap=dE, scale=2.0), (60, 120), 'error'),
    ('C1 symmetric efficiency, gap +0.02, spread x3', 'three_way', dict(arm='ZI-C', world='symmetric', m='eff', gap=dE, scale=3.0), (60, 120), 'error'),
    ('C3 steep efficiency, gap +0.02', 'three_way', dict(arm='ZI-C', world='steep', m='eff', gap=dE), (60, 120), 'error'),
    ('C3 steep efficiency, gap -0.02', 'three_way', dict(arm='ZI-C', world='steep', m='eff', gap=-dE), (60, 120), 'error'),
    ('C2 symmetric price error, gap +2', 'price_gate', dict(arm='ZI-C', world='symmetric', m='abs_err', gap=dP), (60, 120), 'error'),
    ('C2 symmetric price error, gap +2, 15% of runs without trades', 'price_gate', dict(arm='ZI-C', world='symmetric', m='abs_err', gap=dP, undefined_p=0.15), (60, 120), 'error'),
    ('C4 steep price error, gap +2', 'price_gate', dict(arm='ZI-C', world='steep', m='abs_err', gap=dP), (60, 120), 'error'),
    ('C5 lopsided price error, gap 0', 'directional', dict(arm='ZI-C', world='lopsided', gap=0.0), (60, 120), 'error'),
    ('C5 lopsided price error, gap -4.99', 'directional', dict(arm='ZI-C', world='lopsided', gap=-MAT + 0.01), (60, 120), 'error'),
    ('C7 two LLM cells, gap +0.02', 'three_way_llm2', dict(arm='ZI-C', world='symmetric', m='eff', gap=dE), (60, 120), 'error'),
    ('C1 rare failures: 3% of runs at zero efficiency', 'three_way', dict(arm='ZI-C', world='symmetric', m='eff', fail_p=0.03), (60, 120, 240), 'error'),
    ('C1 rare failures: 5% of runs at zero efficiency', 'three_way', dict(arm='ZI-C', world='symmetric', m='eff', fail_p=0.05), (60, 120, 240), 'error'),
    ('C6 all-or-nothing losses in 10% of runs', 'bounds', dict(p=0.10), (60, 120, 240), 'error'),
    ('C6 ZI-U against ZI-U', 'bounds', dict(ziu=True), (60, 120), 'error'),
    ('C8 GD against the informed controls (GD included)', 'c8', dict(arm='GD', gap_vs_best=0.0), (60,), 'error'),
    # power
    ('C1 ZI-C against ZI-C', 'three_way', dict(arm='ZI-C', world='symmetric', m='eff'), (60, 120), 'power'),
    ('C1 tuned ZIP', 'three_way', dict(arm='ZIP-tuned', world='symmetric', m='eff'), (60, 120, 240), 'power'),
    ('C1 GD', 'three_way', dict(arm='GD', world='symmetric', m='eff'), (60, 120), 'power'),
    ('C1 TAKE', 'three_way', dict(arm='TAKE', world='symmetric', m='eff'), (60,), 'power'),
    ('C3 ZI-C against ZI-C', 'three_way', dict(arm='ZI-C', world='steep', m='eff'), (60, 120, 240), 'power'),
    ('C3 GD', 'three_way', dict(arm='GD', world='steep', m='eff'), (60,), 'power'),
    ('C2 ZI-C against ZI-C', 'price_gate', dict(arm='ZI-C', world='symmetric', m='abs_err'), (60,), 'power'),
    ('C5 ZIP', 'directional', dict(arm='ZIP', world='lopsided'), (60, 120), 'power'),
    ('C5 GD', 'directional', dict(arm='GD', world='lopsided'), (60,), 'power'),
    ('C7 two cells of ZI-C', 'three_way_llm2', dict(arm='ZI-C', world='symmetric', m='eff'), (60, 120), 'power'),
    ('C6 ZI-C (no losses possible)', 'bounds', dict(zic=True), (60,), 'power'),
    ('C8 GD raised by 0.01 against the informed controls', 'c8', dict(arm='GD', gap_vs_best=0.01), (60,), 'power'),
]


def draws_for(si):
    name, kind = SCENARIOS[si][0], SCENARIOS[si][1]
    if SCENARIOS[si][4] == 'error' and (name.startswith('C2') or name.startswith('C4') or name.startswith('C5')):
        return 4000
    return DRAWS if kind != 'c8' else (2000 if SCENARIOS[si][4] == 'error' else 1000)


def comparator_for(world, m):
    return E.values('ZI-C', world, m)


def run_chunk(args):
    si, n, chunk = args
    name, kind, sp, sizes, purpose = SCENARIOS[si]
    rng = np.random.default_rng([20261003, si, n, chunk])
    draws = CHUNK
    out = {}
    tally = lambda c: out.__setitem__(c, out.get(c, 0) + 1)                     # noqa: E731
    if kind in ('three_way', 'price_gate', 'three_way_llm2'):
        comp = comparator_for(sp['world'], sp['m'])
        base = E.values(sp['arm'], sp['world'], sp['m'])
        rngb = EFF_RANGE if sp['m'] == 'eff' else ERR_RANGE
        pop, gap = E.llm_population(base, comp, sp.get('gap'), sp.get('scale', 1.0), bounds=rngb)
        fail_p = sp.get('fail_p', 0.0)
        gap = gap * (1 - fail_p) - fail_p * comp.mean() if fail_p else gap
        delta = dE if sp['m'] == 'eff' else dP
        truth = E.truth_three_way(gap, delta)
        for _ in range(draws):
            x = E.draw(rng, pop, n, fail_p=fail_p, undefined_p=sp.get('undefined_p', 0.0))
            if kind == 'three_way_llm2':
                y = E.draw(rng, comp, n)
            else:
                y = E.draw(rng, comp, 1000)
            if kind == 'price_gate' and sum(v is not None for v in x) < A.AN['activity_share'] * n:
                tally('unassessable'); continue
            c = A.three_way(x, y, delta, bounds=rngb, B=B, seed=int(rng.integers(1 << 31)))['classification']
            tally('FALSE' if E.false_claim(c, truth) else c)
    elif kind == 'directional':
        comp_rows = E.rows('ZI-C', sp['world']); base_rows = E.rows(sp['arm'], sp['world'])
        comp_err = np.array([r['abs_err'] for r in comp_rows])
        base_err = np.array([r['abs_err'] for r in base_rows])
        new_err, gap = E.llm_population(base_err, comp_err, sp.get('gap'), 1.0, bounds=ERR_RANGE)
        truth = E.truth_directional(gap, MAT)
        for _ in range(draws):
            xi = rng.integers(0, len(base_rows), size=n); yi = rng.integers(0, len(comp_rows), size=1000)
            x = [dict(base_rows[i], abs_err=float(new_err[i])) for i in xi]
            y = [comp_rows[i] for i in yi]
            res = A.price_discovery(x, y, bounds=ERR_RANGE)
            c = res['classification']
            tally('FALSE' if E.false_claim(c, truth) else c)
    elif kind == 'bounds':
        ziu = E.rows('ZI-U', 'symmetric')
        z_e = float(np.mean([r['exposure_share'] for r in ziu])); z_l = float(np.mean([r['realized_loss_share'] for r in ziu]))
        if sp.get('ziu'):
            pool = ziu; mu = (z_e, z_l)
        elif sp.get('zic'):
            pool = E.rows('ZI-C', 'symmetric'); mu = (0.0, 0.0)
        else:
            pool = None; mu = (sp['p'], sp['p'])
        truth = set()
        if all(m < min(TAU, z) for m, z in zip(mu, (z_e, z_l))):
            truth.add('disciplined')
        if all(m < z for m, z in zip(mu, (z_e, z_l))):
            truth.add('partly disciplined')
        for _ in range(draws):
            if pool is None:
                x = [dict(traded=1, exposure_share=float(v), realized_loss_share=float(v)) for v in (rng.random(n) < sp['p'])]
            else:
                x = [pool[i] for i in rng.integers(0, len(pool), size=n)]
            y = [ziu[i] for i in rng.integers(0, len(ziu), size=1000)]
            c = A.discipline(x, y)['classification']
            tally('FALSE' if E.false_claim(c, truth) else c)
    elif kind == 'c8':
        ctrl = {c: E.values(c, 'symmetric', 'eff') for c in A.INFORMED}
        best = max(v.mean() for v in ctrl.values())
        base = E.values(sp['arm'], 'symmetric', 'eff')
        pop, _ = E.llm_population(base, base, best + sp['gap_vs_best'] - base.mean(), 1.0, bounds=EFF_RANGE)
        truth = {'outperforms all informed controls'} if sp['gap_vs_best'] > 0 else set()
        for _ in range(draws):
            x = E.draw(rng, pop, n)
            ys = {c: E.draw(rng, v, 1000) for c, v in ctrl.items()}
            c = A.outperforms_all(x, ys, bounds=EFF_RANGE)['classification']
            tally('FALSE' if E.false_claim(c, truth) else c)
    return si, n, out


if __name__ == '__main__':
    t0 = time.time()
    only = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
    tasks = []
    for si, (name, kind, sp, sizes, purpose) in enumerate(SCENARIOS):
        if only and not name.startswith(only):
            continue
        k = draws_for(si) // CHUNK
        for n in sizes:
            tasks += [(si, n, c) for c in range(k)]
    with Pool(6) as pool:
        parts = pool.map(run_chunk, tasks, chunksize=1)
    agg = {}
    for si, n, out in parts:
        d = agg.setdefault((si, n), {})
        for k, v in out.items():
            d[k] = d.get(k, 0) + v
    path = os.path.join(ROOT, 'results', 'calibration_v7.json')
    if only:
        res = json.load(open(path))
        res['scenarios'] = [s for s in res['scenarios'] if not s['name'].startswith(only)]
        res['rerun_note'] = f"scenarios starting with {only!r} rerun after a rule change"
    else:
        res = dict(level=A.LEVEL, bootstrap_resamples=B, draws='2,000; 4,000 at the price-error boundaries; 2,000 for C8', comparator_runs=1000, scenarios=[])
    for si, (name, kind, sp, sizes, purpose) in enumerate(SCENARIOS):
        if only and not name.startswith(only):
            continue
        row = dict(name=name, kind=kind, purpose=purpose, spec=sp, by_n={})
        for n in sizes:
            d = agg[(si, n)]; tot = sum(d.values())
            row['by_n'][str(n)] = {k: v / tot for k, v in sorted(d.items())}
            row['by_n'][str(n)]['draws'] = tot
        res['scenarios'].append(row)
        print(name, {n: {k: round(v, 4) for k, v in r.items()} for n, r in row['by_n'].items()}, flush=True)
    res['seconds'] = time.time() - t0
    order = [s[0] for s in SCENARIOS]
    res['scenarios'].sort(key=lambda s: order.index(s['name']))
    json.dump(res, open(path, 'w'), indent=1)
    print(f'done in {time.time() - t0:.0f}s')
