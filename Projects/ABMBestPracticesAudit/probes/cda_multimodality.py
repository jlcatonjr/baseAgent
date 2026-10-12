"""Probe (E-OUT-11, specified by @abm-methodology-expert): across-run distribution of models/cda run efficiency per
institution x strategy cell, 200 seeds from 100001, 5 periods, Kevin's symmetric 15+15 world (the quantity whose
cell mean experiments/harness/cda_parity_check.py compares). Plain traders only. Run from the repository root."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from _shape import shape  # noqa: E402
from models.cda.model import CDAMarketModel  # noqa: E402

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/cda_multimodality.json"
SYM = ([110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
       [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108])
CELLS = [("harness", "ZI-C"), ("harness", "ZIP"), ("kevin_cda", "ZI-C"), ("kevin_cda", "ZI-U"), ("kevin_cda", "TAKE"),
         ("kevin_cda", "ZIP"), ("kevin_cda", "GD"), ("call", "ZI-C"), ("call", "ZI-U")]
PERIODS = 5
NSEEDS = int(sys.argv[sys.argv.index("--seeds") + 1]) if "--seeds" in sys.argv else 200
SEEDS = list(range(100001, 100001 + NSEEDS))
res = {"probe": "cda_multimodality", "errors": ["E-OUT-11"], "periods": PERIODS, "seeds": [SEEDS[0], SEEDS[-1]],
       "n_seeds": len(SEEDS), "cells": {}}
for inst, strat in CELLS:
    effs, undef = [], 0
    for s in SEEDS:
        m = CDAMarketModel(SYM, institution=inst, strategies=strat, seed=s, c_min=10, v_max=110)
        m.run(PERIODS)
        effs.append(m.efficiency())
        undef += sum(1 for r in m.period_records if r.get("efficiency") is None)
    sh = shape(effs, 0.0, 1.0)
    res["cells"][f"{inst}|{strat}"] = {"runs_undefined": sum(e is None for e in effs), "periods_undefined": undef, "shape": sh}
    print(f"{inst}|{strat}", round(sh.get("mean", 0), 4), round(sh.get("sd", 0), 4), sh.get("flag_multimodal"), sh.get("flag_mean_in_gap"))
res["flagged"] = sorted(c for c, v in res["cells"].items() if v["shape"].get("flag_multimodal") or v["shape"].get("flag_mean_in_gap"))
OUT.write_text(json.dumps(res, indent=1, sort_keys=True, default=repr) + "\n")
print("flagged:", res["flagged"])
