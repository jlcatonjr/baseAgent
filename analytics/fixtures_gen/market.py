"""A small plain-ZI batch of the double-auction market, generated locally (metaplan P6; lane L-E).

Writes fixtures/cda-market/: `models.analytics_specs:CDA` (CDAMarketModel, institution "kevin_cda", the v15
symmetric world) run for 3 periods, strategies ZI-C and ZI-U by seeds 1 to 3, with model tables and market traces
(quotes, trades and the end-of-period book). Every number comes from running the model here; no Experiment 1 file is
read.

Run-level `time_unit` and `reference` (contract C1) come from the CDA declaration (`time_unit`, `run_meta`).
"""
from __future__ import annotations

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
    from models.analytics_specs import CDA

    run_batch(CDA, DESIGN, OutputDir(fix / "cda-market"))   # time_unit and reference come from the declaration
