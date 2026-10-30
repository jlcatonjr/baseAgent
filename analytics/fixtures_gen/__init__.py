"""Fixture generator plugins for analytics/make_fixtures.py: each module here has `generate(fixtures_dir)`; a module
declaring AFTER = ("other", ...) runs after those (make_fixtures.plugins).

`shapes()` is the one loader of exp1_shapes.py (the synthetic Experiment 1 shapes) for the plugins and tests that need
its names; it loads the file once per process.
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
_SHAPES = "fixtures_gen_exp1_shapes_shared"


def shapes():
    """The exp1_shapes module (MEASURES, PERIOD_FIELDS, MODEL, write_controls, gz_lines, generate, ...)."""
    mod = sys.modules.get(_SHAPES)
    if mod is None:
        spec = importlib.util.spec_from_file_location(_SHAPES, HERE / "exp1_shapes.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sys.modules[_SHAPES] = mod
    return mod
