"""Probe (E-OUT-11, specified by @abm-methodology-expert): across-seed distributions of the Sugarscape/DGA outcomes
that experiments/dga_experiments.py summarises by a mean or count (E1, E3, E6) at its --full profile (n=300, 120
ticks), over more seeds than its 6. Records per-seed values, extinctions and the shape screen. Plain agents only."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from _shape import shape  # noqa: E402
from models.sugarscape import SugarscapeModel, mean_welfare, gini  # noqa: E402

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/sugarscape_multimodality.json"
NSEEDS = int(sys.argv[sys.argv.index("--seeds") + 1]) if "--seeds" in sys.argv else 20
SEEDS = list(range(1, NSEEDS + 1))
REP = dict(exchange=True, reproduction=True)
ARMS = {"E1_base": {}, "E3_optimizer": dict(REP, breeds="optimizer"), "E3_basic": dict(REP, breeds="basic"),
        "E3_mixed": dict(REP, breeds=0.5), "E6_basic": dict(REP, breeds="basic", breed_mutation=True),
        "E6_optimizer": dict(REP, breeds="optimizer", breed_mutation=True), "E6_mixed": dict(REP, breeds=0.5, breed_mutation=True)}
BOUNDS = {"final_pop": (0, None), "welfare": (0.0, None), "gini": (0.0, 1.0), "basic_share": (0.0, 1.0)}


def last(m, key):
    try:
        s = m.data(key)
    except Exception:
        return None
    return s[-1] if s else None


res = {"probe": "sugarscape_multimodality", "errors": ["E-OUT-11"], "n": 300, "steps": 120, "seeds": SEEDS, "arms": {}}
for arm, kw in ARMS.items():
    per = {}
    for s in SEEDS:
        m = SugarscapeModel(n=300, seed=s, **kw).run(120)
        agents = list(m.agents)
        wealth = [a.sugar for a in agents] if arm == "E1_base" else [a.good["sugar"] + a.good["spice"] for a in agents]
        rec = {"final_pop": len(agents), "extinct": not agents, "gini": gini(wealth) if wealth else None}
        if arm != "E1_base":
            rec.update(welfare=mean_welfare(m), basic_share=last(m, "basic_share"))
        per[str(s)] = rec
    keys = [k for k in per[str(SEEDS[0])] if k != "extinct"]
    shapes = {k: shape([r[k] for r in per.values()], *BOUNDS.get(k, (None, None))) for k in keys}
    res["arms"][arm] = {"per_seed": per, "extinct_runs": sum(r["extinct"] for r in per.values()), "shape": shapes}
    print(arm, "extinct", res["arms"][arm]["extinct_runs"],
          {k: (round(v.get("mean", 0), 3), v.get("min"), v.get("max"), v.get("flag_multimodal")) for k, v in shapes.items()}, flush=True)
res["flagged"] = sorted(f"{a}.{k}" for a, v in res["arms"].items() for k, s in v["shape"].items()
                        if s.get("flag_multimodal") or s.get("flag_mean_in_gap"))
OUT.write_text(json.dumps(res, indent=1, sort_keys=True, default=repr) + "\n")
print("flagged:", res["flagged"])
