"""SYNTHETIC `baseagent-analysis/v2` (DRAFT) files for the comparison panel (metaplan lane L-C, plan P3).

Writes fixtures/:
    example.analysis.v2.json         the adapter (`baseagent.analytics.adapters.exp1_analysis`) run on the synthetic
                                     exp1-shapes/t51/synthetic-model/ANALYSIS.json: C1-C8, several interval kinds per
                                     contrast, every level null (the source states none), kind-specific details, a
                                     collapse-sensitivity qualifier. Invented values; the file says it is synthetic.
    example.analysis.v2-levels.json  a small hand-written file whose intervals DO state levels (two levels, and one
                                     not stated), so the panel's level labels are exercised. Invented values.

Plugins run in name order, so this one runs before exp1_shapes.py has written ANALYSIS.json. It therefore writes the
exp1-shapes folder itself (exp1_shapes.generate, seeded, so the bytes are the ones exp1_shapes writes next), converts
it, and removes the folder again for exp1_shapes' own run. tests/test_analytics_analysis_v2.py checks that the
committed v2 file equals the adapter's output on the committed ANALYSIS.json.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import shutil

AFTER = ("exp1_shapes",)   # make_fixtures runs exp1_shapes first; the fallback below covers a lone run

HERE = pathlib.Path(__file__).resolve().parent
ANALYSIS = pathlib.Path("exp1-shapes") / "t51" / "synthetic-model" / "ANALYSIS.json"

LEVELS = {
    "schema": "baseagent-analysis/v2",
    "title": "Synthetic example with stated interval levels: layout test only",
    "synthetic": True,
    "note": "Invented numbers for testing the comparison panel's level labels. They describe no model, run or experiment.",
    "produced_by": {"tool": "analytics/fixtures_gen/analysis_v2.py", "version": "1"},
    "declared_at": None, "data_at": None, "preregistered": None,
    "method": {"interval": None, "level": None},
    "sources": [],
    "comparisons": [
        {"id": "L1", "label": "Synthetic comparison with two levels", "band": "primary", "unit": "fraction",
         "estimate": 0.02, "n": 30, "verdict": "example label F",
         "intervals": [{"kind": "two_sided", "level": 0.95, "lo": -0.01, "hi": 0.05, "method": "synthetic"},
                       {"kind": "two_sided_narrow", "level": 0.9, "lo": 0.0, "hi": 0.04, "method": "synthetic"},
                       {"kind": "unstated", "level": None, "lo": -0.02, "hi": 0.06, "method": None}],
         "details": {"kind": "synthetic", "nested": {"a": [1, 2], "b": None}}, "qualifiers": ["synthetic qualifier"]},
        {"id": "L2", "label": "Synthetic comparison, v1 interval only", "band": "primary", "unit": "fraction",
         "estimate": -0.01, "interval": [-0.03, 0.01], "level": 0.95, "n": 30, "verdict": None},
    ],
    "details": {"generated_by": "analytics/fixtures_gen/analysis_v2.py"},
}


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"fixtures_gen_{name}_for_analysis_v2", HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def generate(fix: pathlib.Path) -> None:
    from baseagent.analytics.adapters.exp1_analysis import convert_file
    src = fix / ANALYSIS
    made = not (fix / "exp1-shapes").exists()
    if made:
        _load("exp1_shapes").generate(fix)
    try:
        doc = convert_file(src)
    finally:
        if made:
            shutil.rmtree(fix / "exp1-shapes")
    (fix / "example.analysis.v2.json").write_text(json.dumps(doc, indent=1) + "\n")
    (fix / "example.analysis.v2-levels.json").write_text(json.dumps(LEVELS, indent=1) + "\n")
