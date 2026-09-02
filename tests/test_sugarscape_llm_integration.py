"""LLM-in-decision-loop integration tests (Track A). Currently covers Stage S10 — the adaptive
operator-rate controller — with ZERO-SPEND stub backends (live runs are operator-OOB). Shared stub +
parity + fail-closed scaffolding lives here so later Track-A.2 strategies (S3/S1) can extend it rather
than proliferate test files.
"""
from __future__ import annotations

import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from models.sugarscape import SugarscapeModel
from models import sugarscape_control as ctl


class StubController:
    """A ModelBackend (answer(prompt)->str) returning a fixed integer index for request_value."""
    def __init__(self, value):
        self.value = str(value)
        self.calls = 0

    def answer(self, prompt: str) -> str:
        self.calls += 1
        return self.value


class BrokenController:
    def answer(self, prompt: str) -> str:
        raise RuntimeError("boom")


def _repro(seed, **kw):
    return SugarscapeModel(n=200, seed=seed, exchange=True, reproduction=True, breeds="basic", **kw)


# ---- S10 parity: controller off is byte-identical to C3 -----------------------------------------

def test_operator_controller_off_is_byte_identical():
    a = _repro(7).run(30)
    b = _repro(7, operator_controller=None).run(30)
    assert a.data("population") == b.data("population")
    assert [round(x.theta, 9) for x in a.agents] == [round(x.theta, 9) for x in b.agents]
    assert "r_scale" not in b._collectors                     # no telemetry registered when off


# ---- S10 mechanism: the controller drives r_scale, deterministically ----------------------------

def test_controller_drives_r_scale_and_is_deterministic():
    m1 = _repro(3, operator_controller=StubController(4), controller_period=5).run(30)
    m2 = _repro(3, operator_controller=StubController(4), controller_period=5).run(30)
    assert m1.controller_decisions > 0 and m1.controller_fallbacks == 0
    assert m1.data("r_scale")[0] == 1.0 and m1.data("r_scale")[-1] > 1.0   # widened
    assert m1.data("population") == m2.data("population")                   # deterministic
    assert m1.data("r_scale") == m2.data("r_scale")


def test_widen_vs_shrink_diverge():
    wide = _repro(3, operator_controller=StubController(4), controller_period=5).run(30)
    shrink = _repro(3, operator_controller=StubController(-4), controller_period=5).run(30)
    assert wide.data("r_scale")[-1] > 1.0 > shrink.data("r_scale")[-1]      # opposite directions
    assert wide.data("r_scale")[-1] != shrink.data("r_scale")[-1]


def test_r_scale_is_clamped():
    m = _repro(3, operator_controller=StubController(5), controller_period=2).run(40)
    assert all(ctl.R_SCALE_MIN <= s <= ctl.R_SCALE_MAX for s in m.data("r_scale"))


# ---- S10 fail-closed: a broken backend leaves the scale unchanged, never crashes ---------------

def test_controller_fails_closed():
    m = _repro(3, operator_controller=BrokenController(), controller_period=5).run(20)
    assert m.controller_decisions == 0 and m.controller_fallbacks > 0
    assert set(m.data("r_scale")) == {1.0}                    # scale never moved off the identity


# ---- S10 POLA: the controller capability is model-owned; no agent holds it ----------------------

def test_controller_capability_is_not_granted_to_agents():
    m = _repro(3, operator_controller=StubController(2), controller_period=5).run(15)
    for a in m.agents:                                        # no agent ever gets a model cap
        assert "model" not in a.endowment.names()


# ---- S10 misconfig guard ------------------------------------------------------------------------

def test_operator_controller_requires_reproduction_exchange_rule():
    with pytest.raises(ValueError):
        SugarscapeModel(n=10, seed=1, operator_controller=StubController(1))   # no reproduction


# ---- S10 contamination hygiene: the signal carries no Sugarscape surface ------------------------

def test_population_signal_is_domain_abstract():
    sig = ctl.encode_population_signal(population=100, capital_delta=2.0, genome_diversity=0.5,
                                       recent_births=10)
    low = sig.lower()
    for surface in ("sugar", "spice", "price", "gamma", "theta", "landscape", "market"):
        assert surface not in low                             # scrambles cleanly (lowest contamination)


# ================================================================================================
# S3 — amortized param meta-controller (born-child one-shot). Model-owned; no child cap; budgeted.
# ================================================================================================

def test_param_controller_off_is_byte_identical():
    a = _repro(7).run(30)
    b = _repro(7, param_controller=None).run(30)
    assert a.data("population") == b.data("population")
    assert [round(x.theta, 9) for x in a.agents] == [round(x.theta, 9) for x in b.agents]


def test_param_controller_drives_child_theta_and_is_deterministic():
    m1 = _repro(3, param_controller=StubController(3)).run(25)
    m2 = _repro(3, param_controller=StubController(3)).run(25)
    assert m1.param_controller_decisions > 0 and m1.param_controller_fallbacks == 0
    assert m1.data("population") == m2.data("population")


def test_param_controller_child_holds_no_capability():
    m = _repro(3, param_controller=StubController(2)).run(15)
    for a in m.agents:
        assert "model" not in a.endowment.names()            # POLA: no leakage into the trade path
    kids = [a for a in m.agents if a.aid >= 200]
    assert kids and all(1.25 <= k.theta <= 5.0 for k in kids)  # one-shot kept theta legal


def test_param_controller_fails_closed():
    m = _repro(3, param_controller=BrokenController()).run(20)
    assert m.param_controller_decisions == 0 and m.param_controller_fallbacks > 0


def test_param_controller_run_level_budget_caps_calls():
    stub = StubController(3)
    _repro(3, param_controller=stub, param_controller_budget=10).run(30)
    assert stub.calls <= 10                                   # absolute run-level budget, not per-birth


def test_param_controller_requires_reproduction_exchange_rule():
    with pytest.raises(ValueError):
        SugarscapeModel(n=10, seed=1, param_controller=StubController(1))
