"""Control-only check of Experiment 1's decision procedure across numpy/scipy versions (I1). Reads only
results/controls_v15_runs.jsonl.gz (D9 allowlist); writes only to the path given. For each (arm, world, Q) group of the control record, the
first 60 even-seed runs stand in for an LLM cell and the odd-seed runs are the comparator; the analysis's own
three_way (efficiency) and price_discovery are applied with its defaults (B = 9,999, seed 20261001)."""
import sys, os, json, gzip, platform
EXP, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(EXP, 'analysis'))
import numpy, scipy
import analysis as A
runs = {}
with gzip.open(os.path.join(EXP, 'results', 'controls_v15_runs.jsonl.gz'), 'rt') as f:
    for line in f:
        r = json.loads(line)
        runs.setdefault((r['arm'], r['world'], r['Q']), []).append((r['seed'], r['measures']))
res = {}
for k in sorted(runs, key=str):
    rows = sorted(runs[k], key=lambda t: t[0])
    x = [m for s, m in rows if s % 2 == 0][:60]; y = [m for s, m in rows if s % 2 == 1]
    key = '|'.join(map(str, k))
    def safe(fn):
        try:
            return fn()
        except A.AnalysisRangeError as e:
            return {'refused': 'AnalysisRangeError'}
    res[key] = dict(
        efficiency=safe(lambda: A.three_way([m['eff'] for m in x], [m['eff'] for m in y], A.AN['delta_efficiency'],
                                            bounds=A.AN['outcome_ranges']['efficiency'])),
        price_equivalence=safe(lambda: A.three_way([m['abs_err'] for m in x], [m['abs_err'] for m in y],
                                                   A.AN['delta_price_equivalence'],
                                                   bounds=A.AN['outcome_ranges']['abs_price_error'])),
        price=safe(lambda: A.price_discovery(x, y, bounds=A.AN['outcome_ranges']['abs_price_error'])))
json.dump(dict(runtime=dict(python=platform.python_version(), numpy=numpy.__version__, scipy=scipy.__version__),
               results=res), open(OUT, 'w'), indent=1, default=repr)
print(platform.python_version(), numpy.__version__, scipy.__version__, len(res), 'cells')
