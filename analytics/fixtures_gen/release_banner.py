"""SYNTHETIC fixtures for the release banner (plan P2, lane L-B; analytics/tests/pages/release.mjs).

Writes fixtures/release-banner/{with-terms,no-terms}/: two tiny real batches of the plain Schelling model whose
manifests carry a `release` field (metaplan C2). The release ids name no release record and nothing is released: the
field only drives the banner's wording. `with-terms` states publication terms; `no-terms` states none, so the banner
must fall back to "collaborators only; not for publication". Comparing a family from each names both releases.

Also writes fixtures/example.analysis.v2-release.json: a tiny SYNTHETIC `baseagent-analysis/v2` (DRAFT) file whose
one source names the release `synthetic-banner-example`, as the analysis adapter writes `sources[].release`, so the
comparison panel must show the banner. Invented numbers; its one interval lies away from its estimate, so the panel's
"as written" flag is exercised too.
"""
from __future__ import annotations

import json
import pathlib

from baseagent.analytics import OutputDir
from baseagent.analytics.batch import run_batch
from models.analytics_specs import SCHELLING

DESIGN = {"steps": 4, "every": 1, "levels": ["model"], "seeds": {"base": 1, "replications": 2},
          "params": {"base": {"width": 8, "height": 8, "threshold": 0.5, "density": 0.8}}}
RELEASES = {
    "with-terms": {"id": "synthetic-banner-example", "publication": "Synthetic terms for the banner example only."},
    "no-terms": {"id": "synthetic-banner-example-2"},
}

ANALYSIS = {
    "schema": "baseagent-analysis/v2",
    "title": "Synthetic example naming a release: banner test only",
    "synthetic": True,
    "note": "Invented numbers for testing the release banner. They describe no model, run or experiment.",
    "produced_by": {"tool": "analytics/fixtures_gen/release_banner.py", "version": "1"},
    "declared_at": None, "data_at": None, "preregistered": None,
    "method": {"interval": None, "level": None},
    "sources": [{"path": "synthetic/ANALYSIS.json", "sha256": None, "release": "synthetic-banner-example"}],
    "comparisons": [
        {"id": "R1", "label": "Synthetic comparison under a release", "band": "primary", "unit": "fraction",
         "estimate": 0.08, "n": 12, "verdict": None,
         "intervals": [{"kind": "two_sided", "level": None, "lo": -0.02, "hi": 0.03, "method": None}]},
    ],
}


def generate(fix: pathlib.Path) -> None:
    for name, release in RELEASES.items():
        d = fix / "release-banner" / name
        d.parent.mkdir(parents=True, exist_ok=True)
        run_batch(SCHELLING, DESIGN, OutputDir(d))
        p = d / "manifest.json"
        man = json.loads(p.read_text(encoding="utf-8"))
        man["release"] = release
        p.write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
    (fix / "example.analysis.v2-release.json").write_text(json.dumps(ANALYSIS, indent=1) + "\n", encoding="utf-8")
