"""A small plain-ZI batch of the double-auction market, generated locally (metaplan P6; lane L-E).

Writes fixtures/cda-market/: `models.analytics_specs:CDA` (CDAMarketModel, institution "kevin_cda", the v15
symmetric world) run for 3 periods, strategies ZI-C and ZI-U by seeds 1 to 3, with model tables and market traces
(quotes, trades and the end-of-period book). Every number comes from running the model here; no Experiment 1 file is
read.

Run-level `time_unit` and `reference` (contract C1). `record.run_one` has no hook for them yet, so this generator
adds them to each run record after the batch, from the model itself (`cda_reference`: `metadata()`'s CE price and
quantity, and the schedule's competitive interval), to `manifest.json` and to each `run.json` alike, so the runs check
still passes. The trace carries the same values in `metadata.reference`. Once the record writer takes a run-meta
hook from the spec, this step goes.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DESIGN = {"steps": 3, "every": 1, "levels": ["model"], "seeds": {"base": 1, "replications": 3},
          "params": {"base": {"world": "symmetric"}, "factorial": {"strategy": ["ZI-C", "ZI-U"]}}}


def generate(fix: pathlib.Path) -> None:
    from baseagent.analytics import OutputDir
    from baseagent.analytics.batch import run_batch
    from models.analytics_specs import CDA, cda_reference

    out = fix / "cda-market"
    m = run_batch(CDA, DESIGN, OutputDir(out))
    for rec in m["runs"]:
        rec["time_unit"] = "period"
        rec["reference"] = cda_reference(CDA.factory(dict(rec["params"]), rec["seed"]))
        own = {k: v for k, v in rec.items() if k != "config_index"}
        (out / "runs" / rec["run_id"] / "run.json").write_text(json.dumps(own, indent=1, allow_nan=False))
    (out / "manifest.json").write_text(json.dumps(m, indent=1, allow_nan=False))
