"""G1 provenance registry (experiments/harness/provenance.py): every declared (abm,tier) BUILDS AND
DEMONSTRABLY DECIDES (not merely constructs), unavailable tiers raise, registry.csv `built` rows are a
subset of the real seams, and augmented tiers refuse without a backend. Zero-spend stub only.
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pytest

from experiments.harness import provenance as G1
from experiments.harness.spec import load_registry

_BETWEEN = re.compile(r"between (-?\d+) and (-?\d+)")


class FixedStub:
    """Always yields a LEGAL decision: `lo` for a bounded-value prompt, index 0 for a choice prompt."""

    def answer(self, prompt: str) -> str:
        m = _BETWEEN.search(prompt)
        return m.group(1) if m else "0"


# Per-ABM run scale tuned so an augmented tier demonstrably decides (DGA birth-based tiers need the
# proven n=150/steps=30 scale from tests/test_live_runner.py).
CFG = {"SCH": dict(width=20, height=20), "SUG": dict(n=80, width=25, height=25),
       "ZI": {}, "AX": dict(n_max=60), "DGA": dict(n=150)}
STEPS = {"SCH": 6, "SUG": 6, "ZI": 3, "AX": 6, "DGA": 30}


def test_registry_built_rows_are_a_subset_of_real_seams():
    for s in load_registry():
        if s.status == "built":
            assert G1.is_available(s.abm, s.provenance), \
                f"{s.id} ({s.abm} {s.provenance}) marked built but has no seam in provenance.AVAILABLE"


def test_every_available_tier_builds_and_decides():
    for abm, tiers in G1.AVAILABLE.items():
        for tier in sorted(tiers):
            backend = None if tier == "P0" else FixedStub()
            h = G1.build(abm, tier, seed=1, backend=backend, budget=100, **CFG[abm])
            h.run(STEPS[abm])
            if tier == "P0":
                assert h.decided() == 0
            else:
                assert h.decided() > 0, f"{abm} {tier}: configured tier decided 0 (silent fallback / H4)"
                h.assert_ran()                        # must not raise


def test_unavailable_tier_raises():
    with pytest.raises(G1.UnavailableTier):
        G1.build("SCH", "P3", seed=1, backend=FixedStub())
    with pytest.raises(G1.UnavailableTier):
        G1.build("SUG", "P4", seed=1, backend=FixedStub())   # P4+ are DGA-only


def test_augmented_tier_requires_backend():
    with pytest.raises(ValueError):
        G1.build("SCH", "P2", seed=1, backend=None)


def test_unknown_abm_raises():
    with pytest.raises(ValueError):
        G1.build("XYZ", "P0")
