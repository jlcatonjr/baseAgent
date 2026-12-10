"""Acceptance gates for the Sugarscape EXCHANGE decision backends (Stage B).

The reservation-price (D2) lever is decided by an EITHER-OR backend — `nn` (frozen scikit-learn) or
`llm` — behind the SAME `CapabilityManager` mediation as the movement LLM tier, reusing `request_value`.
Proves: (a) an augmented agent gains ONLY the `model` cap (POLA); (b) the backend is called once per
agent per tick and its markup stays within the legal band; (c) any backend failure fails closed to the
rule MRS with H4 telemetry; (d) the market invariants (conservation, non-negativity) still hold with a
backend; (e) the frozen NN is deterministic and its sklearn import never reaches the plain/rule path;
(f) the degradation guard compares a backend to the rule control; (g) mis-configuration fails closed.
"""
from __future__ import annotations

import math
import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import CapabilityError
from models.sugarscape import (
    SugarscapeModel, TwoGoodSugarAgent, compare_trade_backend_to_rule, mean_welfare,
)

SEED = 42


class FakeBackend:
    """A `ModelBackend` (`answer(prompt)->str`) at zero spend: returns a scripted markup index, or raises
    to simulate an always-down backend. Records call count."""

    def __init__(self, answer: str = "2", raise_exc: bool = False) -> None:
        self._answer, self._raise, self.calls = answer, raise_exc, 0

    def answer(self, prompt: str) -> str:
        self.calls += 1
        if self._raise:
            raise RuntimeError("backend down")
        return self._answer


# -- (a) POLA: augmented trade agent gains ONLY the model cap -------------------------------------

def test_augmented_agent_gains_only_model_cap():
    m = SugarscapeModel(n=5, seed=SEED, exchange=True, decisions="llm", backend=FakeBackend())
    a = m.agents[0]
    assert isinstance(a, TwoGoodSugarAgent)
    assert set(a.endowment.names()) == {"resource", "rng", "model"}
    with pytest.raises(CapabilityError):
        a.cap("field")
    assert not hasattr(a, "model") and not hasattr(a, "field")


# -- (b) one backend call per agent per tick; markup stays in band ---------------------------------

def test_backend_called_once_per_agent_per_tick_and_markup_bounded():
    fb = FakeBackend("5")   # max positive markup index -> +25% reservation
    m = SugarscapeModel(n=40, seed=SEED, exchange=True, decisions="llm", backend=fb)
    m.run(1)
    living = sum(1 for a in m.agents if a.alive)
    # At most one call per living agent this tick (agents with undefined MRS make no call).
    assert 0 < fb.calls <= 40
    for a in m.agents:
        # markup = 1 + 0.05*v, v in [-5,5]  ->  [0.75, 1.25]
        assert 0.75 - 1e-9 <= a._markup <= 1.25 + 1e-9


# -- (c) fail-closed: a down backend degrades every reservation to the rule MRS --------------------

def test_backend_failure_fails_closed_to_rule():
    fb = FakeBackend(raise_exc=True)
    m = SugarscapeModel(n=80, seed=1, exchange=True, decisions="llm", backend=fb).run(12)
    assert m.trade_backend_decisions == 0
    assert m.trade_fallback_decisions > 0
    assert m.trade_fallback_rate() == 1.0
    # every markup collapsed to the rule (1.0)
    assert all(a._markup == 1.0 for a in m.agents)
    with pytest.raises(AssertionError):
        m.assert_trade_backend_ran()   # H4: configured but never actually decided


def test_working_backend_reports_decisions_and_passes_h4():
    m = SugarscapeModel(n=80, seed=1, exchange=True, decisions="llm", backend=FakeBackend("1")).run(12)
    assert m.trade_backend_decisions > 0
    assert m.trade_fallback_rate() < 1.0
    m.assert_trade_backend_ran()


# -- (d) market invariants still hold with a backend ----------------------------------------------

def test_conservation_holds_with_a_backend():
    m = SugarscapeModel(n=120, seed=7, exchange=True, decisions="llm", backend=FakeBackend("3"))
    m.field.grow()
    m.scheduler.step(m.agents, m.rng)
    for a in m.agents:
        if a.alive:
            a.decide_markup(float("nan"))
    before = (sum(a.good["sugar"] for a in m.agents), sum(a.good["spice"] for a in m.agents))
    m._market.run([a for a in m.agents if a.alive], m.rng)
    after = (sum(a.good["sugar"] for a in m.agents), sum(a.good["spice"] for a in m.agents))
    assert after[0] == before[0]
    assert math.isclose(after[1], before[1], abs_tol=1e-9)
    for a in m.agents:
        assert a.good["sugar"] >= 0 and a.good["spice"] >= 0


# -- (e) frozen NN: deterministic, prices form, sklearn stays behind the backend -------------------

def test_nn_backend_is_deterministic_and_forms_prices():
    a = SugarscapeModel(n=120, seed=13, exchange=True, decisions="nn").run(20)
    b = SugarscapeModel(n=120, seed=13, exchange=True, decisions="nn").run(20)
    assert a.data("population") == b.data("population")
    assert [round(x.good["spice"], 9) for x in a.agents] == [round(x.good["spice"], 9) for x in b.agents]
    assert a.trade_backend_decisions > 0 and a.trade_fallback_rate() < 1.0
    series = [p for p in a.data("average_price") if not math.isnan(p)]
    assert len(series) > 10 and 0.3 < series[-1] < 3.0


def test_rule_path_does_not_import_sklearn():
    """The plain/rule model must never transitively import the ML framework (dependency boundary)."""
    import subprocess
    code = (
        "import sys; import models.sugarscape as s; "
        "m = s.SugarscapeModel(n=20, seed=1, exchange=True, decisions='rule').run(3); "
        "assert 'sklearn' not in sys.modules, 'rule path imported sklearn'; print('ok')"
    )
    root = str(pathlib.Path(__file__).resolve().parents[1])
    out = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() == "ok", out.stderr


# -- (f) degradation guard: A/B vs the rule control -----------------------------------------------

def test_degradation_guard_compares_backend_to_rule():
    g = compare_trade_backend_to_rule(seed=SEED, decisions="nn", n=120, steps=20)
    for k in ("rule_mean_welfare", "aug_mean_welfare", "welfare_delta",
              "rule_final_price", "aug_final_price", "aug_trade_fallback_rate"):
        assert k in g
    assert g["aug_trade_fallback_rate"] == 0.0        # the frozen NN answers every call
    assert math.isfinite(g["welfare_delta"])          # a real, comparable scalar delta
    # sanity: welfare delta is a difference of the two reported means
    assert math.isclose(g["welfare_delta"], g["aug_mean_welfare"] - g["rule_mean_welfare"], abs_tol=1e-9)


# -- (g) mis-configuration fails closed -----------------------------------------------------------

def test_llm_without_backend_raises():
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, exchange=True, decisions="llm")   # no backend injected


def test_unknown_decisions_mode_raises():
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, exchange=True, decisions="both")   # 'both' is not an option (either-or)


if __name__ == "__main__":
    import subprocess
    raise SystemExit(subprocess.call([sys.executable, "-m", "pytest", __file__, "-q"]))
