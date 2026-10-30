"""SYNTHETIC fixtures for the release banner (plan P2, lane L-B; analytics/tests/pages/release.mjs).

Writes fixtures/release-banner/{with-terms,no-terms}/: two tiny real batches of the plain Schelling model whose
manifests carry a `release` field (metaplan C2). The release ids name no release record and nothing is released: the
field only drives the banner's wording. `with-terms` states publication terms; `no-terms` states none, so the banner
must fall back to "collaborators only; not for publication".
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


def generate(fix: pathlib.Path) -> None:
    for name, release in RELEASES.items():
        d = fix / "release-banner" / name
        d.parent.mkdir(parents=True, exist_ok=True)
        run_batch(SCHELLING, DESIGN, OutputDir(d))
        p = d / "manifest.json"
        man = json.loads(p.read_text(encoding="utf-8"))
        man["release"] = release
        p.write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
