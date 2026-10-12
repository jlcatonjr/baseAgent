"""E-OUT-05 / E-SCH-05 / E-VAL-03 / E-OUT-06 / E-OUT-03 probe (Schelling).

* series length vs ticks across repeated `run()` calls on one model;
* the "mild preference" claim: segregation rise at thresholds 0.30, 0.375, 0.50 and the default 0.55 (20 seeds);
* the stopping rule: segregation and unhappy count at tick 40 (the tests' cap) vs tick 200;
* the metric's neighbourhood: `mean_same_kind_fraction` hard-codes radius 1; with `radius=2` compare it with the
  same index computed over the radius the agents actually use.
"""
from __future__ import annotations

import _model_audit_common as C  # noqa: E402
from models.schelling import SchellingModel

# ---- series length -------------------------------------------------------------------------------
m = SchellingModel(width=10, height=10, seed=1)
m.run(10)
len_after_first = len(m.data("segregation"))
m.run(5)
series = {"ticks": m.ticks, "len_segregation": len(m.data("segregation")), "len_after_first_run10": len_after_first,
          "expected_len_ticks_plus_1": m.ticks + 1,
          "baseline_duplicated": m.data("segregation")[10] == m.data("segregation")[11]}

# ---- threshold sweep + cap -----------------------------------------------------------------------
SEEDS = list(range(20))
sweep = {}
for thr in (0.30, 0.375, 0.50, 0.55):
    rows = []
    for s in SEEDS:
        mm = SchellingModel(seed=s, threshold=thr).run(200)
        seg, unh = mm.data("segregation"), mm.data("unhappy")
        rows.append({"seg0": seg[0], "seg40": seg[40], "seg200": seg[200], "unhappy40": unh[40],
                     "unhappy200": unh[200]})
    sweep[str(thr)] = {
        "seg0_mean": C.mean_sd([r["seg0"] for r in rows])[0],
        "seg40_mean_sd": C.mean_sd([r["seg40"] for r in rows]),
        "seg200_mean_sd": C.mean_sd([r["seg200"] for r in rows]),
        "unhappy40_mean": C.mean_sd([r["unhappy40"] for r in rows])[0],
        "unhappy200_mean": C.mean_sd([r["unhappy200"] for r in rows])[0],
        "seeds_with_seg40_gt_0.85": sum(1 for r in rows if r["seg40"] > 0.85),
        "seeds_with_rise_gt_0.30_at_40": sum(1 for r in rows if r["seg40"] - r["seg0"] > 0.30),
    }

# ---- metric radius mismatch ----------------------------------------------------------------------


def seg_at_radius(model, r):
    fr = []
    for a in model.agents:
        cell = model.grid.position_of(a)
        same = tot = 0
        for nb in model.grid.neighbourhood(cell, radius=r, moore=True):
            o = model.grid.occupant(nb)
            if o is not None:
                tot += 1
                same += o.kind == a.kind
        if tot:
            fr.append(same / tot)
    return sum(fr) / len(fr)


mism = []
for s in range(5):
    mm = SchellingModel(seed=s, radius=2).run(40)
    mism.append({"seed": s, "reported_index_r1": mm.data("segregation")[-1],
                 "index_at_agent_radius_r2": seg_at_radius(mm, 2), "unhappy_final": mm.data("unhappy")[-1]})

C.write("schelling_series_threshold", {
    "target": "model-schelling", "errors": ["E-OUT-05", "E-SCH-05", "E-VAL-03", "E-OUT-06", "E-OUT-03"],
    "series_length": series, "threshold_sweep_20_seeds": sweep, "metric_radius_mismatch_radius2": mism,
})
