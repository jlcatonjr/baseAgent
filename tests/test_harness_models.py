"""Minimal-harness acceptance gates for the NON-reproduction models: Schelling, ZI-traders, Axtell.

Each applies the shared `augment/harness.py` strategy: an `agentic_harness` master switch + `harness_prob`
slider; a per-agent `uses_harness` flag set once at construction from a dedicated off-sequence substream;
the model's ONE decision seam (relocation target / quote price / tie-break) routed through
`minimal_decide` when `uses_harness`. Because it applies the model's own rule, the minimal harness is a
PLACEBO — byte-identical to no harness. These models have no reproduction, so the flag is set-once (never
inherited/mutated) and the master switch's "cannot mutate to True" invariant holds trivially.
"""
from __future__ import annotations

import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from models.schelling import SchellingModel, SchellingAgent
from models.zi_traders import ZIMarketModel
from models.axtell_firms import AxtellModel, ModelParams


# ================================================================================================
# Schelling
# ================================================================================================

def test_schelling_minimal_harness_is_byte_identical_to_off():
    off = SchellingModel(seed=42).run(40)
    on = SchellingModel(seed=42, agentic_harness=True, harness_prob=1.0).run(40)
    assert off.data("segregation") == on.data("segregation")
    assert off.data("unhappy") == on.data("unhappy")


def test_schelling_partial_share_is_also_a_placebo():
    off = SchellingModel(seed=7).run(30)
    on = SchellingModel(seed=7, agentic_harness=True, harness_prob=0.5).run(30)
    assert off.data("segregation") == on.data("segregation")


def test_schelling_master_switch_and_telemetry():
    with pytest.raises(ValueError):
        SchellingModel(harness_prob=0.5)                         # switch off, prob>0 → contradiction
    with pytest.raises(ValueError):
        SchellingModel(agentic_harness=True, harness_prob=1.5)  # invalid probability
    off = SchellingModel(seed=1).run(5)
    assert all(a.uses_harness is False for a in off.agents)
    assert "harness_share" not in off._collectors
    on = SchellingModel(seed=1, agentic_harness=True, harness_prob=1.0).run(5)
    assert on.data("harness_share")[-1] == pytest.approx(1.0)


def test_schelling_slider_sets_initial_share():
    for prob in (0.0, 0.3, 0.8):
        m = SchellingModel(width=40, height=40, seed=42, agentic_harness=True, harness_prob=prob)
        share = sum(1 for a in m.agents if a.uses_harness) / len(m.agents)
        assert abs(share - prob) < 0.06


def test_schelling_harness_adds_no_capability():
    m = SchellingModel(seed=1, agentic_harness=True, harness_prob=1.0)
    a = m.agents[0]
    assert a.uses_harness is True and isinstance(a, SchellingAgent)
    assert a.endowment.names() == ("census", "rng")


# ================================================================================================
# ZI-traders (run_period / run_simulation, not base step)
# ================================================================================================

def _zi_prices(**kw):
    m = ZIMarketModel(seed=0, **kw)
    prices = []
    for _ in range(10):
        prices.extend(m.run_period())
    return prices, m


def test_zi_minimal_harness_is_byte_identical_to_off():
    p_off, _ = _zi_prices()
    p_on, m_on = _zi_prices(agentic_harness=True, harness_prob=1.0)
    assert p_off == p_on, "the ZI quote-price placebo must reproduce the exact transaction sequence"
    assert m_on.harness_share() == pytest.approx(1.0)


def test_zi_partial_share_is_also_a_placebo():
    p_off, _ = _zi_prices()
    p_on, _ = _zi_prices(agentic_harness=True, harness_prob=0.5)
    assert p_off == p_on


def test_zi_master_switch_and_share():
    with pytest.raises(ValueError):
        ZIMarketModel(harness_prob=0.3)
    with pytest.raises(ValueError):
        ZIMarketModel(agentic_harness=True, harness_prob=-0.1)
    off = ZIMarketModel(seed=0)
    assert all(a.uses_harness is False for a in off.agents)
    assert off.harness_share() == 0.0


def test_zi_harness_adds_no_capability():
    m = ZIMarketModel(seed=0, agentic_harness=True, harness_prob=1.0)
    a = m.agents[0]
    assert a.uses_harness is True
    assert a.endowment.names() == ("market", "rng")


# ================================================================================================
# Axtell firms (event activation with replacement; exact-pathwise-recovery gate)
# ================================================================================================

def _ax_snapshot(**kw):
    m = AxtellModel(seed=0, params=ModelParams(n_max=200), **kw)
    for _ in range(5):
        m.run_period()
    snap = sorted((aid, m.registry._records[aid].firm_id) for aid in m.registry._records)
    return snap, m


def test_axtell_minimal_harness_is_byte_identical_to_off():
    """The tie-break placebo must leave the exact per-agent firm assignment unchanged — the same
    byte-identity the exact-pathwise-recovery gate protects."""
    s_off, _ = _ax_snapshot()
    s_on, m_on = _ax_snapshot(agentic_harness=True, harness_prob=1.0)
    assert s_off == s_on
    assert m_on.harness_share() == pytest.approx(1.0)


def test_axtell_explicit_off_matches_default():
    """agentic_harness explicit-False ≡ the default construction (no rng perturbation)."""
    s_default, _ = _ax_snapshot()
    s_off, _ = _ax_snapshot(agentic_harness=False, harness_prob=0.0)
    assert s_default == s_off


def test_axtell_master_switch_and_slider():
    with pytest.raises(ValueError):
        AxtellModel(harness_prob=0.3)
    with pytest.raises(ValueError):
        AxtellModel(agentic_harness=True, harness_prob=2.0)
    off = AxtellModel(seed=0, params=ModelParams(n_max=100))
    assert all(a.uses_harness is False for a in off.agents)
    assert off.harness_share() == 0.0
    for prob in (0.0, 0.5, 1.0):
        m = AxtellModel(seed=0, params=ModelParams(n_max=1000), agentic_harness=True, harness_prob=prob)
        assert abs(m.harness_share() - prob) < 0.05


def test_axtell_harness_adds_no_capability():
    m = AxtellModel(seed=0, params=ModelParams(n_max=50), agentic_harness=True, harness_prob=1.0)
    a = m.agents[0]
    assert a.uses_harness is True
    assert a.endowment.names() == ("firm", "rng")


if __name__ == "__main__":
    import subprocess
    raise SystemExit(subprocess.call(["python3", "-m", "pytest", __file__, "-q"]))
