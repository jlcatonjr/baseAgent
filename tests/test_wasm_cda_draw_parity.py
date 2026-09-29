"""Draw-level parity: Python models/cda (harness) vs the JS wasm `cda` world, with the JS random streams injected
into the Python model through a test-only subclass (experiments/harness/wasm_cda_draw_parity.py; models/cda is
unchanged). Every period's transaction prices, efficiency, stop reason and tick count must be equal. Skipped when
node is absent."""
from __future__ import annotations

import shutil

import pytest

from experiments.harness.wasm_cda_draw_parity import Mulberry32, compare

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def test_mulberry32_shim_matches_js_known_values():
    # first three draws of wasm/demo/model-hosts.mjs mulberry32(42), printed by node (toFixed(12))
    r = Mulberry32(42)
    assert [f"{r.random():.12f}" for _ in range(3)] == ["0.601103751920", "0.448290558998", "0.852465793490"]


@pytest.mark.parametrize("strategy", ["ZI-C", "ZIP", "mix"])
def test_cda_transactions_match_js_draw_for_draw(strategy):
    row = compare(strategy, seeds=5, periods=3)
    assert row["trades_compared"] > 0
    assert row["mismatches"] == [], row
