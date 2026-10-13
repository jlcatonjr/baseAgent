"""Probe (E-OUT-11, specified by @abm-methodology-expert): across-seed distributions of the Axtell outcomes the
project reports as 8-seed means (n firms, largest firm, mean effort, free-rider share, singleton share) after 50
periods, over 20 seeds, plus the shape of the per-seed slopes in data/probes/axtell_scaling_robust.json (read only)."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from _shape import shape  # noqa: E402
from models.axtell_firms import AxtellModel, ModelParams  # noqa: E402

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/axtell_multimodality.json"
SCALING = ROOT / "Projects/ABMBestPracticesAudit/data/probes/axtell_scaling_robust.json"
NSEEDS = int(sys.argv[sys.argv.index("--seeds") + 1]) if "--seeds" in sys.argv else 20
BOUNDS = {"mean_effort": (0.0, 1.0), "free_rider_share": (0.0, 1.0), "singleton_share": (0.0, 1.0)}
per = {}
for s in range(NSEEDS):
    m = AxtellModel(seed=s, params=ModelParams(n_max=1000))
    for _ in range(50):
        m.run_period()
    sizes = sorted(m.firm_sizes().values(), reverse=True)
    per[str(s)] = {"n_firms": len(sizes), "largest": sizes[0], "mean_effort": m.mean_effort(),
                   "free_rider_share": m.free_rider_share(), "singleton_share": sum(1 for x in sizes if x == 1) / len(sizes)}
res = {"probe": "axtell_multimodality", "errors": ["E-OUT-11"], "n_max": 1000, "periods": 50, "seeds": list(range(NSEEDS)),
       "per_seed": per, "shape": {k: shape([r[k] for r in per.values()], *BOUNDS.get(k, (None, None))) for k in per["0"]}}
sc = json.loads(SCALING.read_text())
res["slope_shape"] = {}
for sweep in ("doc_sweep_8x50", "schuler_20x40"):
    for est in ("ols_n3", "wls_n", "ols_n30", "logbin_n30"):
        vals = [v[est] for v in sc[sweep]["per_seed"].values() if v.get(est) is not None]
        sh = shape(vals); sh["n_negative"] = sum(1 for x in vals if x < 0)
        res["slope_shape"][f"{sweep}.{est}"] = sh
res["flagged"] = sorted([k for k, s in res["shape"].items() if s.get("flag_multimodal") or s.get("flag_mean_in_gap")]
                        + [k for k, s in res["slope_shape"].items() if s.get("flag_multimodal") or s.get("flag_mean_in_gap")])
OUT.write_text(json.dumps(res, indent=1, sort_keys=True, default=repr) + "\n")
print({k: (round(v["mean"], 3), round(v["sd"], 3), v["min"], v["max"]) for k, v in res["shape"].items()})
print("flagged:", res["flagged"])
