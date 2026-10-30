"""fixtures/results-exp1/: the SYNTHETIC Experiment 1 shapes imported by baseagent.analytics.adapters.exp1 (metaplan P1,
lane L-A), so the pages' tests open an imported experiment (eager runs table, inline periods, `llm`, `checks`).

A results root with three experiments, all marked synthetic (release null, `source.synthetic` true, tag "synthetic",
study "exp1-synthetic"): the control record controls_v99 (4 cells x 25 runs; the two runs with event files have them
copied, `--events`) and the T51 folder, one experiment per tier (confirmatory, pilot; 2 cells x 6 runs each). The
values are the invented ones of fixtures/exp1-shapes/ (exp1_shapes.py); nothing here comes from Experiment 1's results.

make_fixtures runs the plugins in name order, so this one runs BEFORE exp1_shapes.py. It therefore writes
fixtures/exp1-shapes/ itself when it is missing, imports it, and removes it again; exp1_shapes.py then writes it once
more. Both writes are seeded and timestamp-free, so the bytes (and the sha256s the import records) are the same, which
tests/test_analytics_exp1_adapter.py checks.
"""
from __future__ import annotations

import importlib.util
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from baseagent.analytics.adapters import exp1  # noqa: E402

AFTER = ("exp1_shapes",)   # make_fixtures runs exp1_shapes first; the fallback below covers a lone run


def _shapes():
    spec = importlib.util.spec_from_file_location("fixtures_gen_exp1_shapes_for_import", HERE / "exp1_shapes.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def generate(fix: pathlib.Path) -> None:
    shapes = fix / "exp1-shapes"
    made_here = not shapes.exists()
    if made_here:
        _shapes().generate(fix)
    root = fix / "results-exp1"
    root.mkdir()
    exp1.import_controls(shapes / "controls_v99.json", root, events=True)
    exp1.import_t51(shapes / "t51" / exp1_model(), root)
    if made_here:
        shutil.rmtree(shapes)        # exp1_shapes.py, later in name order, writes the same bytes again


def exp1_model() -> str:
    return _shapes().MODEL
