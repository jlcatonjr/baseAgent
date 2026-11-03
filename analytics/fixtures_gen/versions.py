"""fixtures/results-versions/: a SYNTHETIC results root for the versions page (P7).

Six small recorded experiments of the plain Schelling model (`results.record`, tiny designs), linked by `study` and
`supersedes` the way a study's reruns and revisions are:

    Synthetic study A:  baseline  <-  rerun  <-  revision      (a chain of three; the revision lists one more code file)
    Synthetic study B:  probe  ;  probe revised -> supersedes an experiment that is not in the root (a broken link)
    no study:           an unfiled sweep

The `checks` blocks (determinism and regression) are added to the manifests afterwards and are INVENTED: each says
"SYNTHETIC" in its note. They describe no real check. The specs list their code files (`code_files`), so every run
record carries `code.files` and `code.identity`; the files listed are this generator and the package's
`__init__.py`, which change only when the fixtures do, so the fixtures stay byte-identical across branches.

A separate root (not results-root/) because the results page's tests count results-root's experiments.
"""
from __future__ import annotations

import json
import pathlib
from types import SimpleNamespace

from models.analytics_specs import SCHELLING

SPEC_V1 = SimpleNamespace(factory=SCHELLING.factory, declaration=SCHELLING.declaration,
                          code_files=("analytics/fixtures_gen/versions.py",))
SPEC_V2 = SimpleNamespace(factory=SCHELLING.factory, declaration=SCHELLING.declaration,
                          code_files=("analytics/fixtures_gen/versions.py", "analytics/fixtures_gen/__init__.py"))
TARGET = "analytics.fixtures_gen.versions:"
TINY = {"steps": 5, "every": 1, "levels": ["model"], "seeds": {"base": 1, "replications": 2},
        "params": {"base": {"width": 8, "height": 8, "threshold": 0.4}}}
NOTE = "SYNTHETIC fixture values: invented to exercise the versions page; no check was run."
MISSING = "20261001-000000-density-probe-draft"


def _add_checks(root: pathlib.Path, rel: str, checks: dict) -> None:
    p = root / rel / "manifest.json"
    m = json.loads(p.read_text())
    m["checks"] = checks
    p.write_text(json.dumps(m, indent=1, allow_nan=False))


def generate(fix: pathlib.Path) -> None:
    from baseagent.analytics.results import record
    root = fix / "results-versions"
    root.mkdir()

    def rec(name, spec, *, study=None, supersedes=None, threshold=0.4):
        design = {**TINY, "params": {"base": {**TINY["params"]["base"], "threshold": threshold}}}
        s = record(str(root), name=name, spec_target=TARGET + spec, design=design, study=study, supersedes=supersedes,
                   question="Synthetic: exercises the versions page.", tags=("synthetic", "versions"))
        return s["rel"], s["rel"].rsplit("/", 1)[-1]

    a1, id1 = rec("Baseline", "SPEC_V1", study="Synthetic study A")
    a2, id2 = rec("Baseline rerun", "SPEC_V1", study="Synthetic study A", supersedes=id1)
    a3, _ = rec("Baseline revision", "SPEC_V2", study="Synthetic study A", supersedes=id2, threshold=0.45)
    rec("Density probe", "SPEC_V1", study="Synthetic study B")
    rec("Density probe revised", "SPEC_V1", study="Synthetic study B", supersedes=MISSING)
    rec("Unfiled sweep", "SPEC_V1")
    _add_checks(root, a1, {"determinism": {"note": NOTE, "sampled_runs": 2, "rerun_mismatches": 0}})
    _add_checks(root, a2, {"determinism": {"note": NOTE, "sampled_runs": 2, "rerun_mismatches": 0},
                           "regression": {"note": NOTE, "against": id1, "compared": 2, "largest_difference": 0.0}})
    _add_checks(root, a3, {"regression": {"note": NOTE, "against": id2, "compared": 2, "largest_difference": 0.0125,
                                          "differs": ["threshold"]}})
