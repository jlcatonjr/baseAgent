"""experiments/harness/spec.py — `ExperimentSpec`: one taxonomy cell as data + the registry loader.

A spec is the tuple `(id, abm, provenance, containment, phenomenon, medium, gate, metric)` — plus the
optional `prompt_regime` column (A12 item 6: the prompt content regime, blank where unrecorded) — and the
run knobs (seeds, budget, steps) and — per the post-audit S5 resolution — an OPTIONAL per-cell
`informed_control`. Without one, the S4 WHY gate cannot be reached and the runner reports
`INCONCLUSIVE-necessary-gates-pending` honestly rather than pretending completeness.

`registry.csv` is the CANONICAL machine-readable catalogue (the taxonomy §6 table declares it "the
seed"); the markdown table is illustrative. Layering: imports nothing from `models/` or `augment/`.
"""
from __future__ import annotations

import csv
import pathlib
from dataclasses import dataclass, field
from typing import Callable, Optional

REGISTRY_PATH = pathlib.Path(__file__).with_name("registry.csv")

# The provenance tiers (mirror of TAXONOMY Axis 2). P1 = frozen-NN index-picker (no rows yet); P4/P5/P6
# are DGA-only; P7 = full Goose harness (future).
PROVENANCE_TIERS = ("P0", "P1", "P2", "P3", "P4", "P5", "P6", "P7")
CONTAINMENT_RUNGS = ("L0", "L1", "L2", "L3", "L4", "L5")


@dataclass(frozen=True)
class ExperimentSpec:
    """One taxonomy cell. `metric` is a key into `metrics.METRICS` (empty for boundary rows).
    `informed_control` (S5) is a per-cell WHY control; None ⇒ INCONCLUSIVE-by-design at the WHY gate."""

    id: str
    abm: str            # SCH | SUG | ZI | AX | DGA
    provenance: str     # P0..P7
    containment: str    # L0..L5
    phenomenon: str     # PE-*
    medium: str         # M (modeling) | S (secure-production)
    gate: str           # S4 | redteam
    metric: str = ""    # metrics.METRICS key (within-model rows) or "" (boundary rows)
    status: str = "build"           # built (model seam exists — runnable) | build (future seam)
    seeds: tuple = (1, 2, 3, 4, 5, 6)
    budget: int = 200
    steps: int = 40
    informed_control: Optional[Callable] = None
    cfg: dict = field(default_factory=dict)
    prompt_regime: str = ""         # the prompt content regime (e.g. "induced value, Tier B"); "" = unrecorded

    @property
    def is_boundary(self) -> bool:
        return self.gate == "redteam" or self.containment in ("L2", "L3", "L4", "L5")


def load_registry(path: pathlib.Path = REGISTRY_PATH) -> list[ExperimentSpec]:
    """Read `registry.csv` into `ExperimentSpec`s. Blank/`#`-prefixed ids are skipped."""
    specs: list[ExperimentSpec] = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            rid = (r.get("id") or "").strip()
            if not rid or rid.startswith("#"):
                continue
            specs.append(ExperimentSpec(
                id=rid, abm=r["abm"].strip(), provenance=r["provenance"].strip(),
                containment=r["containment"].strip(), phenomenon=r["phenomenon"].strip(),
                medium=r["medium"].strip(), gate=r["gate"].strip(),
                metric=(r.get("metric") or "").strip(), status=(r.get("status") or "build").strip(),
                prompt_regime=(r.get("prompt_regime") or "").strip(),
            ))
    return specs


def get_spec(spec_id: str) -> ExperimentSpec:
    for s in load_registry():
        if s.id == spec_id:
            return s
    raise KeyError(f"no experiment {spec_id!r} in {REGISTRY_PATH.name}")
