"""E-RNG-01 / E-RNG-02 / E-SWE-04 probe (Sugarscape): the same seed in one process twice, in fresh processes
under PYTHONHASHSEED=0 and =31337, and after other models have run in the same process. Configurations cover
the single-good default, the two-good market, the full GA (reproduction + evolve breeds + herding) and the
split landscape. Also lists what a run's output carries (collector names, seed, parameters)."""
from __future__ import annotations

import json
import os
import subprocess
import sys

import _model_audit_common as C  # noqa: E402
from models.sugarscape import SugarscapeModel

CONFIGS = {
    "single_good_default_seed42": (dict(n=400, seed=42), 100),
    "exchange_seed7": (dict(n=300, seed=7, exchange=True), 60),
    "ga_evolve_herding_seed3": (dict(n=300, seed=3, exchange=True, reproduction=True, breeds="evolve",
                                     herding=True), 60),
    "split_policy_seed5": (dict(n=200, seed=5, exchange=True, landscape="split", reproduction=True,
                                policy=True), 40),
}


def digest(kw, ticks):
    m = SugarscapeModel(**kw).run(ticks)
    st = {name: m.data(name) for name in m._collectors}
    st["agents"] = sorted((a.aid, m.grid.position_of(a), repr(getattr(a, "good", a.sugar)),
                           repr(getattr(a, "theta", None)), getattr(a, "breed", None)) for a in m.agents)
    return C.sha(st)


if len(sys.argv) > 1 and sys.argv[1] == "--child":
    print(json.dumps({k: digest(*v) for k, v in CONFIGS.items()}))
    sys.exit(0)

first = {k: digest(*v) for k, v in CONFIGS.items()}
second = {k: digest(*v) for k, v in CONFIGS.items()}       # same process, after all configs ran once
fresh = {}
for hs in ("0", "31337"):
    env = dict(os.environ, PYTHONHASHSEED=hs, PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([sys.executable, __file__, "--child"], env=env, capture_output=True, text=True,
                         cwd=str(C.REPO), check=True)
    fresh[hs] = json.loads(out.stdout.strip().splitlines()[-1])

m = SugarscapeModel(n=50, seed=9, exchange=True, reproduction=True).run(1)
C.write("sugarscape_determinism", {
    "target": "model-sugarscape", "errors": ["E-RNG-01", "E-RNG-02", "E-SWE-04"],
    "configs": {k: {"kwargs": v[0], "ticks": v[1]} for k, v in CONFIGS.items()},
    "same_process_repeat_identical": first == second,
    "hashseed_0_vs_31337_identical": fresh["0"] == fresh["31337"],
    "fresh_process_equals_in_process": fresh["0"] == first,
    "per_config_hashseed_identical": {k: fresh["0"][k] == fresh["31337"][k] for k in CONFIGS},
    "digests": {"in_process": first, "fresh": fresh},
    "output_carries": {"collector_names": list(m._collectors), "seed_attribute": m.seed,
                       "stores_n_width_vision_ranges": {k: hasattr(m, k) for k in
                                                        ("n", "width", "vision_max", "metabolism_max",
                                                         "sugar_min", "growback")}},
})
