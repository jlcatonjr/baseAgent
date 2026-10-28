#!/usr/bin/env python3
"""Freeze scipy.stats.beta.ppf on a grid for tests/beta_parity.mjs (writes tests/fixtures/scipy_beta_ppf.json).

The grid covers k = 0, k = n, tiny and large n (up to 2e6), the cell sizes this page draws, and generic (p, a, b).
Also the stdin mode used by tests/page_e2e.mjs: reads JSON [[k, n], ...] and prints [[lo, hi], ...] (95%, Beta(1,1)).

    <python with scipy> tests/make_beta_fixture.py            # write the fixture
    <python with scipy> tests/make_beta_fixture.py --stdin    # e2e oracle
"""
import json
import sys
from pathlib import Path

import scipy
from scipy.stats import beta


def interval(k, n):
    return [float(beta.ppf(0.025, 1 + k, 1 + n - k)), float(beta.ppf(0.975, 1 + k, 1 + n - k))]


if "--stdin" in sys.argv:
    print(json.dumps([interval(k, n) for k, n in json.load(sys.stdin)]))
    sys.exit(0)

pairs = set()
for n in [1, 2, 3, 5, 10, 19, 20, 50, 100, 379, 400, 800, 1200, 4000, 8000, 10000, 12000, 50000, 200000, 2000000]:
    for k in {0, 1, 2, 3, n // 1000, n // 100, n // 20, n // 4, n // 2, n - 3, n - 1, n}:
        if 0 <= k <= n:
            pairs.add((k, n))
ints = [{"k": k, "n": n, "lo_hi": interval(k, n)} for k, n in sorted(pairs)]
gen = []
for p in [1e-12, 1e-6, 0.001, 0.025, 0.1, 0.5, 0.9, 0.975, 0.999, 1 - 1e-6]:
    for a, b in [(0.5, 0.5), (1, 1), (2, 5), (5, 2), (1, 3000), (3000, 1), (40, 9000), (250.5, 37.25), (1e4, 1e4)]:
        gen.append({"p": p, "a": a, "b": b, "x": float(beta.ppf(p, a, b))})
out = {"made_by": "tests/make_beta_fixture.py", "scipy": scipy.__version__, "intervals": ints, "ppf": gen}
Path(__file__).resolve().parent.joinpath("fixtures", "scipy_beta_ppf.json").write_text(json.dumps(out, indent=0) + "\n")
print(f"wrote {len(ints)} intervals and {len(gen)} ppf points (scipy {scipy.__version__})")
