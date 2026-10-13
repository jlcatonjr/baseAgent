"""E-RNG-01 / E-RNG-02 / E-SWE-04 probe (Schelling).

* same seed twice in one process -> identical full state (series + every agent's cell);
* the same seed under PYTHONHASHSEED=0 and =4242 in fresh subprocesses -> identical digest;
* two models built and run back-to-back in one process vs a fresh process -> identical (no leaked module state);
* whether the run's output (model.data) carries the seed / parameters.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

import _model_audit_common as C  # noqa: E402
from models.schelling import SchellingModel

CONFIGS = {
    "default_seed42": dict(seed=42),
    "radius2_ntypes3_seed7": dict(seed=7, radius=2, num_types=3, width=20, height=20),
    "harness_on_seed3": dict(seed=3, agentic_harness=True, harness_prob=0.5, width=20, height=20),
}
TICKS = 40


def digest(kw):
    m = SchellingModel(**kw).run(TICKS)
    state = {
        "segregation": m.data("segregation"), "unhappy": m.data("unhappy"),
        "cells": sorted((a.aid, m.grid.position_of(a), a.kind) for a in m.agents),
    }
    return C.sha(state)


if len(sys.argv) > 1 and sys.argv[1] == "--child":
    print(json.dumps({k: digest(kw) for k, kw in CONFIGS.items()}))
    sys.exit(0)

same_proc_a = {k: digest(kw) for k, kw in CONFIGS.items()}
same_proc_b = {k: digest(kw) for k, kw in CONFIGS.items()}   # second build in the SAME process (E-SWE-04)
fresh = {}
for hs in ("0", "4242"):
    env = dict(os.environ, PYTHONHASHSEED=hs, PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([sys.executable, __file__, "--child"], env=env, capture_output=True, text=True,
                         cwd=str(C.REPO), check=True)
    fresh[hs] = json.loads(out.stdout.strip().splitlines()[-1])

m = SchellingModel(seed=42).run(2)
C.write("schelling_determinism", {
    "target": "model-schelling", "errors": ["E-RNG-01", "E-RNG-02", "E-SWE-04"],
    "ticks": TICKS, "configs": CONFIGS,
    "same_process_repeat_identical": same_proc_a == same_proc_b,
    "hashseed_0_vs_4242_identical": fresh["0"] == fresh["4242"],
    "fresh_process_equals_in_process": fresh["0"] == same_proc_a,
    "digests": {"in_process": same_proc_a, "fresh": fresh},
    "output_carries": {
        "collector_names": list(m._collectors.keys()),
        "seed_attribute": getattr(m, "seed", None),
        "stored_param_attributes": sorted(k for k in vars(m) if not k.startswith("_collectors")),
    },
})
