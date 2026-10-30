"""fixtures/conformance.json: the `baseagent-conformance/v1` summary of the committed CDA v15 port evidence
(experiments/harness/evidence/cda_v15_port_*.json; @security cleared these files for display and fixture copy, W0),
built by the adapter itself, so the conformance page and its tests open exactly what the adapter writes."""
from __future__ import annotations

import pathlib


def generate(fix: pathlib.Path) -> None:
    from baseagent.analytics.adapters.conformance import summarise, write
    write(summarise(), fix / "conformance.json")
