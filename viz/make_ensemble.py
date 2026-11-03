"""(Re)generate the DGA ensemble the viewer's "Ensembles" panel draws: runs × breed sets of the Python source of record.

Each run is an ordinary `baseagent-trace/v1` file holding series only (no frames, like the Axtell traces), so the viewer
loads it the way it loads every other sample. The breed set and seed are in the file name, by the same convention as
the DGA fixtures (`viz/samples/<lang>-dga[-split][-basic].trace.json`):

    viz/samples/ensemble/python-dga-ens-<breeds>-s<seed>.trace.json

Breed sets follow the paper's three (Johnson, Caton, Miljkovic & Rayamajhee, "Results and Discussion"): all Basic, all
Optimizer, and a mixed population (baseAgent's `breeds="evolve"`). The mixed set differs from the paper's
basic-optimizer runs in two ways: it starts 50/50 (`SugarscapeModel._select_basic`), and breed changes only by mutation
at birth, because baseAgent's herding copies traits but never breed (`models/sugarscape_agents.py` `_CROSSOVER_KEYS`);
in the paper a herder can also take a wealthier partner's breed (appendix, "Total Exchanges"). Series index = tick:
index 0 is the state before the first step; a run whose population dies out ends early.

The paper runs 100 simulations of 60,000-100,000 periods at 2,000 agents; this ensemble is far smaller (RUNS seeds,
STEPS ticks, n=250, the viewer's default) so that it regenerates in minutes and stays small in the repository.

    python3 viz/make_ensemble.py            # all breed sets x seeds, in parallel
    python3 viz/make_ensemble.py --check    # verify every expected file exists and parses (no regeneration)
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OUT = ROOT / "viz" / "samples" / "ensemble"
BREEDS = ("basic", "optimizer", "evolve")   # the viewer's ENSEMBLE.breeds must match
RUNS = 16                                   # seeds 1..RUNS; the viewer's ENSEMBLE.seeds must match
STEPS = 1000
N = 250
# Collector series carried into each run, in the fixtures' order, plus the per-tick wealth Gini computed here.
SERIES = ("population", "average_price", "tfp", "capital", "mean_r", "mean_theta", "births", "basic_share",
          "mean_gamma", "herder_share", "exchanges", "price_dispersion")


def path_for(breeds: str, seed: int) -> pathlib.Path:
    return OUT / f"python-dga-ens-{breeds}-s{seed}.trace.json"


def run_one(job: tuple[str, int]) -> str:
    breeds, seed = job
    from baseagent.trace import Trace
    from models.sugarscape import SugarscapeModel, gini
    from viz.make_samples import dga_series, dga_wealth, san

    m = SugarscapeModel(n=N, width=50, height=50, seed=seed, exchange=True, reproduction=True, herding=True,
                        decisions="rule", breeds=breeds, landscape="peaks")
    gini_s = [gini(dga_wealth(m))]
    for _ in range(STEPS):
        if not m.agents:
            break
        m.step()
        gini_s.append(gini(dga_wealth(m)))
    tr = Trace("dga", seed=seed)
    for name in SERIES:
        if name not in m._collectors:   # noqa: SLF001 — e.g. an all-Optimizer run has no Basics, so no basic_share
            continue
        vals = [san(v) for v in dga_series(m, name)]
        # index 0 = before the first step: collectors record after each step, so only the head count is known
        # there (`capital` is the model's alias of `population`, sugarscape.py `collect("capital", ...)`)
        head = N if name in ("population", "capital") else None
        tr.series(name, [head] + vals)
    tr.series("gini_wealth", gini_s)
    OUT.mkdir(parents=True, exist_ok=True)
    tr.write(str(path_for(breeds, seed)))
    return f"{breeds} s{seed}: {len(gini_s) - 1} ticks, final population {len(m.agents)}"


def check() -> int:
    bad = 0
    for b in BREEDS:
        for s in range(1, RUNS + 1):
            p = path_for(b, s)
            try:
                doc = json.loads(p.read_text())
                assert doc["schema"] == "baseagent-trace/v1" and doc["model"] == "dga" and doc["seed"] == s
                assert {"population", "exchanges", "gini_wealth"} <= set(doc["series"])
                assert all(any(v is not None for v in a) for a in doc["series"].values()), "an all-null series"
            except Exception as e:  # noqa: BLE001
                print(f"BAD {p.relative_to(ROOT)}: {e}")
                bad += 1
    print(f"{len(BREEDS) * RUNS} expected runs, {bad} bad")
    return 1 if bad else 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="verify the files instead of regenerating them")
    ap.add_argument("--procs", type=int, default=max(1, (mp.cpu_count() or 2) - 2))
    a = ap.parse_args()
    if a.check:
        sys.exit(check())
    jobs = [(b, s) for b in BREEDS for s in range(1, RUNS + 1)]
    with mp.Pool(a.procs) as pool:
        for line in pool.imap_unordered(run_one, jobs):
            print(line, flush=True)
    sys.exit(check())


if __name__ == "__main__":
    main()
