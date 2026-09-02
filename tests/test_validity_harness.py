"""Tests for the S4 mechanism-validity harness (augment/validity.py) — the three-gate falsification
protocol for augmented decision tiers. Pure, deterministic; also checks the layering rule (the module
imports nothing from models) and that the model's H4 detectors delegate to the single source.
"""
from __future__ import annotations

import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from augment import validity as V


# ---- Gate 1: RAN (H4) ---------------------------------------------------------------------------

def test_assert_tier_ran_raises_on_silent_fallback():
    with pytest.raises(AssertionError):
        V.assert_tier_ran(decided=0, configured=True)          # configured but never decided → H4


def test_assert_tier_ran_passes_when_it_ran_or_not_configured():
    V.assert_tier_ran(decided=5, configured=True)              # decided → ok
    V.assert_tier_ran(decided=0, configured=False)             # not configured → ok (rule model)


def test_fallback_share():
    assert V.fallback_share(0, 0) == 0.0
    assert V.fallback_share(3, 1) == pytest.approx(0.25)


# ---- Gate 2: MOVED ------------------------------------------------------------------------------

def test_outcome_shift_uses_injected_distance():
    called = {}
    def fake_distance(a, b):
        called["args"] = (a, b)
        return 0.42
    assert V.outcome_shift([1, 2], [3, 4], fake_distance) == 0.42
    assert called["args"] == ([1, 2], [3, 4])                  # injected, not imported from models


def test_exceeds_noise():
    assert V.exceeds_noise(2.0, 1.0) is True
    assert V.exceeds_noise(1.0, 1.0) is False                  # must strictly exceed
    assert V.exceeds_noise(1.5, 1.0, margin=0.6) is False      # margin not cleared
    assert V.exceeds_noise(None, 1.0) is False


# ---- Gate 3: WHY (two-control contamination bar) -----------------------------------------------

def test_two_control_requires_beating_both():
    assert V.two_control(10, 5, 8) == (True, True)             # beats random AND informed
    assert V.two_control(7, 5, 8) == (True, False)             # beats random, NOT informed
    assert V.two_control(4, 5, 8) == (False, False)


def test_two_control_unavailable_informed_is_not_beaten():
    # a NaN informed control (cannot be built — the S1 situation) yields beats_informed=False
    assert V.two_control(10, 5, float("nan")) == (True, False)


def test_two_control_lower_is_better():
    assert V.two_control(2, 5, 3, higher_is_better=False) == (True, True)


# ---- Orchestrated report ------------------------------------------------------------------------

def test_report_fails_at_first_unmet_gate():
    assert V.mechanism_report(decided=0, configured=True).verdict.startswith("FAIL-did-not-run")
    assert V.mechanism_report(decided=3, configured=True, shift=1.0, noise_floor=1.0
                              ).verdict.startswith("FAIL-no-change")
    assert V.mechanism_report(decided=3, configured=True, shift=2.0, noise_floor=1.0,
                              treatment=7, random_control=5, informed_control=8
                              ).verdict.startswith("FAIL-controls")


def test_report_supported_only_when_all_gates_pass():
    r = V.mechanism_report(decided=3, configured=True, shift=2.0, noise_floor=1.0,
                           treatment=10, random_control=5, informed_control=8)
    assert r.verdict == "SUPPORTED-necessary-not-sufficient"
    assert r.ran and r.moved and r.beats_random and r.beats_informed


def test_report_inconclusive_when_gates_pending():
    # ran, but no outcome/control data supplied → honestly INCONCLUSIVE, never upgraded to SUPPORTED
    r = V.mechanism_report(decided=3, configured=True)
    assert r.verdict.startswith("INCONCLUSIVE")


# ---- Layering + delegation ----------------------------------------------------------------------

def test_validity_imports_nothing_from_models():
    import augment.validity as mod
    src = pathlib.Path(mod.__file__).read_text()
    assert "import models" not in src and "from models" not in src


def test_model_h4_detectors_delegate_to_single_source(monkeypatch):
    # SugarscapeModel.assert_llm_ran / assert_trade_backend_ran must route through augment.validity.
    from models.sugarscape import SugarscapeModel
    calls = {"n": 0}
    real = V.assert_tier_ran
    def spy(decided, configured, *, tier="augmented"):
        calls["n"] += 1
        return real(decided, configured, tier=tier)
    monkeypatch.setattr(V, "assert_tier_ran", spy)
    m = SugarscapeModel(n=30, seed=1).run(3)   # plain model: not configured → no raise
    m.assert_llm_ran()
    assert calls["n"] >= 1                       # delegated, not a private re-implementation
