"""fixtures/results-exp1/: the SYNTHETIC Experiment 1 shapes imported by baseagent.analytics.adapters.exp1 (metaplan P1,
lane L-A), so the pages' tests open an imported experiment (eager runs table, inline periods, `llm`, `checks`).

A results root with three experiments, all marked synthetic (release null, `source.synthetic` true, tag "synthetic",
study "exp1-synthetic"): the control record controls_v99 (4 cells x 25 runs; the two runs with event files have them
copied, `--events`) and the T51 folder, one experiment per (phase, tier, cohort) (confirmatory, pilot; 2 cells x 6 runs
each). The values are the invented ones of fixtures/exp1-shapes/ (exp1_shapes.py); nothing here comes from
Experiment 1's results.

AFTER = ("exp1_shapes",): make_fixtures runs exp1_shapes first and rewrites fixtures/index.json after each plugin, so
the import finds the shapes listed there (the adapter's synthetic exemption needs that listing) and records the
sha256s of the committed files, which tests/test_analytics_exp1_adapter.py checks. The results server withholds these
experiments (they name no release); the pages' tests open them as static fixture files.
"""
from __future__ import annotations

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from analytics.fixtures_gen import shapes  # noqa: E402
from baseagent.analytics.adapters import exp1, exp1_t51  # noqa: E402

AFTER = ("exp1_shapes",)


def generate(fix: pathlib.Path) -> None:
    src = fix / "exp1-shapes"
    root = fix / "results-exp1"
    root.mkdir()
    exp1.import_controls(src / "controls_v99.json", root, events=True, turn_paths=src / "turn_paths_v99.json")
    exp1_t51.import_t51(src / "t51" / shapes().MODEL, root, turn_paths=src / "t51" / f"turn_paths_{shapes().MODEL}.json")
