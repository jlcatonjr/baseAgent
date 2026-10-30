"""Regenerate analytics/fixtures/ (the example data the pages and their tests open).

    python3 analytics/make_fixtures.py

* `schelling-sweep/`: a real batch of the plain Schelling model (`models.analytics_specs:SCHELLING`), four
  configurations by four seeds. The fourth configuration (density 1.5) is invalid on purpose: its runs fail with the
  model's own exception, so run accounting has real failed runs to show. Threshold 0.7 runs are censored by the step
  limit. Model tables and traces only (no agent tables), to keep the fixture small.
* `example.analysis.json`: a SYNTHETIC `baseagent-analysis/v1` (DRAFT) file for the comparison panel. Its numbers are
  invented to exercise the layout (two bands, a margin, a comparison declared after its data, one with no interval)
  and are labelled "Synthetic comparison N"; they describe no model and no experiment, and list no sources.
* `hostile.trace.json`: a trace whose legend colour is `url(...)` pointing at another host; the replay must draw it
  with the fallback colour and make no request (analytics/tests/e2e.mjs, page "replay-hostile").
* `results-root/`: a results root as `python -m baseagent.analytics.results` lays it out: two experiments recorded with
  `record` (a threshold sweep and a density sweep, small), a plain batch folder with no `experiment.json` (found by
  discovery), and an experiment that has an `experiment.json` but no manifest (as an interrupted one would). The
  results page and its tests serve it through `results serve` with a temporary registry.
* `index.json`: every fixture file with its sha256 and size, rewritten after each plugin and last (the tests check it;
  the Experiment 1 adapters exempt a synthetic shapes file only when it is listed there).

Run with BASEAGENT_FIXED_TIME set (main() sets 2026-10-30T00:00:00Z when it is unset), so every record carries a fixed
time, zero wall time, no commit and a fixed host: the fixtures regenerate byte-identically on any branch and machine.
Lanes add generators in analytics/fixtures_gen/ (metaplan W0).
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from baseagent.analytics import OutputDir  # noqa: E402
from baseagent.analytics.batch import run_batch  # noqa: E402
from baseagent.analytics.results import record  # noqa: E402
from models.analytics_specs import SCHELLING  # noqa: E402

FIX = HERE / "fixtures"

DESIGN = {
    "steps": 30, "every": 1, "levels": ["model"],
    "seeds": {"base": 1, "replications": 4},
    "params": {"base": {"width": 16, "height": 16},
               "rows": [{"threshold": 0.3, "density": 0.8}, {"threshold": 0.5, "density": 0.8},
                        {"threshold": 0.7, "density": 0.8}, {"threshold": 0.5, "density": 1.5}]},
}

ANALYSIS = {
    "schema": "baseagent-analysis/v1",
    "title": "Synthetic example: layout test only",
    "synthetic": True,
    "note": "Invented numbers for testing the comparison panel. They describe no model, run or experiment.",
    "produced_by": {"tool": "analytics/make_fixtures.py", "version": "1"},
    "declared_at": "2026-10-01", "data_at": "2026-10-15", "preregistered": True,
    "method": {"interval": "percentile bootstrap", "level": 0.95},
    "sources": [],
    "comparisons": [
        {"id": "A1", "label": "Synthetic comparison 1", "band": "primary", "unit": "fraction",
         "estimate": 0.081, "interval": [0.062, 0.110], "n": 8, "margin": [-0.05, 0.05], "reference": 0,
         "verdict": "example label A"},
        {"id": "A2", "label": "Synthetic comparison 2", "band": "primary", "unit": "fraction",
         "estimate": 0.012, "interval": [-0.030, 0.061], "n": 8, "margin": [-0.05, 0.05], "reference": 0,
         "verdict": "example label B"},
        {"id": "A3", "label": "Synthetic comparison 3 (90% interval)", "band": "secondary", "unit": "ticks",
         "estimate": 9.5, "interval": [4.0, 15.0], "level": 0.9, "method": "percentile bootstrap", "n": 8,
         "margin": None, "reference": 0, "verdict": None},
        {"id": "A4", "label": "Synthetic comparison 4 (no interval)", "band": "secondary", "unit": "fraction",
         "estimate": 0.21, "interval": None, "n": 4, "margin": None, "reference": None, "verdict": None,
         "note": "no interval reported"},
        {"id": "A5", "label": "Synthetic comparison 5 (declared after the data)", "band": "secondary",
         "unit": "fraction", "estimate": 0.66, "interval": [0.64, 0.68], "n": 4, "margin": None, "reference": None,
         "verdict": None, "declared_at": "2026-10-20"},
    ],
}


HOSTILE = {"schema": "baseagent-trace/v1", "model": "hostile-legend", "seed": 0, "grid": {"width": 2, "height": 2},
           "cell_kind": "categorical",
           "legend": {"0": {"label": "empty", "color": "#eeeeee"},
                      "1": {"label": "beacon", "color": "url(http://198.51.100.7/beacon.png)"}},
           "frames": [{"t": 0, "cells": [[0, 0, 1], [1, 1, 1]], "scalars": {"x": 1}},
                      {"t": 1, "cells": [[1, 0, 1]], "scalars": {"x": 2}}]}


def plugins() -> list:
    """The generator modules in analytics/fixtures_gen/ (each has generate(fixtures_dir)): in name order, except that a
    module declaring AFTER = ("other", ...) runs after those modules (an unknown name or a cycle is an error)."""
    import importlib.util
    mods = []
    for f in sorted((HERE / "fixtures_gen").glob("*.py")):
        if f.name.startswith("_"):
            continue
        spec = importlib.util.spec_from_file_location(f"fixtures_gen_{f.stem}", f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mods.append(mod)
    by = {m.__name__.removeprefix("fixtures_gen_"): m for m in mods}
    order, seen = [], set()

    def visit(name, path=()):
        if name in seen:
            return
        if name in path:
            raise SystemExit(f"fixture plugins: a cycle through {name}")
        for dep in getattr(by[name], "AFTER", ()):
            if dep not in by:
                raise SystemExit(f"fixture plugin {name}: unknown AFTER {dep!r}")
            visit(dep, path + (name,))
        seen.add(name)
        order.append(by[name])
    for name in by:
        visit(name)
    return order


def _sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_index() -> list:
    """Write fixtures/index.json (every fixture file but the index itself, with its sha256 and size); return the files."""
    files = sorted(p for p in FIX.rglob("*") if p.is_file() and p != FIX / "index.json")
    index = {"schema": "baseagent-fixture-index/v1", "generated_by": "analytics/make_fixtures.py",
             "files": [{"path": p.relative_to(FIX).as_posix(), "sha256": _sha(p), "bytes": p.stat().st_size}
                       for p in files]}
    (FIX / "index.json").write_text(json.dumps(index, indent=1) + "\n")
    return files


def main() -> int:
    import os
    os.environ.setdefault("BASEAGENT_FIXED_TIME", "2026-10-30T00:00:00Z")
    if FIX.exists():
        shutil.rmtree(FIX)
    FIX.mkdir()
    m = run_batch(SCHELLING, DESIGN, OutputDir(FIX / "schelling-sweep"))
    (FIX / "example.analysis.json").write_text(json.dumps(ANALYSIS, indent=1) + "\n")
    (FIX / "hostile.trace.json").write_text(json.dumps(HOSTILE) + "\n")
    root = FIX / "results-root"
    small = {"steps": 20, "every": 1, "levels": ["model"], "seeds": {"base": 1, "replications": 3}}
    record(str(root.mkdir() or root), name="Threshold sweep", spec_target="models.analytics_specs:SCHELLING",
           design={**small, "params": {"base": {"width": 12, "height": 12}, "factorial": {"threshold": [0.3, 0.5]}}},
           question="Does segregation rise with the threshold?", tags=("example", "threshold"))
    record(str(root), name="Density sweep", spec_target="models.analytics_specs:SCHELLING",
           design={**small, "params": {"base": {"width": 12, "height": 12, "threshold": 0.4},
                                       "factorial": {"density": [0.6, 0.9]}}},
           question="Does a denser grid settle faster?", tags=("example", "density"), notes="Synthetic example data.")
    run_batch(SCHELLING, {**small, "params": {"base": {"width": 12, "height": 12}}},
              OutputDir(root / "older" / "plain-batch"))
    inc = root / "experiments" / "20261030-000000-interrupted"
    inc.mkdir(parents=True)
    (inc / "experiment.json").write_text(json.dumps({"schema": "baseagent-experiment/v1", "id": inc.name,
        "name": "Interrupted example", "question": None, "tags": ["example"], "notes": "No manifest: never finished.",
        "started": "2026-10-30T00:00:00Z", "spec": {"target": "models.analytics_specs:SCHELLING", "model": "schelling"}},
        indent=1) + "\n")
    write_index()
    for gen in plugins():   # metaplan W0: each lane adds a generator module instead of editing this file
        gen.generate(FIX)
        write_index()       # after each plugin, so a later one finds the earlier ones' files listed (exp1 adapters)
    files = write_index()
    print(json.dumps({"counts": m["counts"], "files": len(files),
                      "bytes": sum(p.stat().st_size for p in files)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
