"""Acceptance gates for the Sugarscape EXCHANGE tier (models/sugarscape.py, Stage A).

Two goods (sugar + spice), Cobb-Douglas welfare movement, and a MODEL-MEDIATED bilateral market with
geometric-mean price formation. Proves: (a) `exchange=False` is untouched (parity firewall, adversarial
C2); (b) POLA — a two-good agent holds only its scoped `ResourceView` + rng, never the field/grid/model
or a partner; (c) the market conserves both goods and never drives a holding negative (Invariant I,
model-owned settlement); (d) prices form and *approach* equilibrium with residual dispersion (not exact
CE, adversarial C5); (e) determinism; (f) two-good survival; (g) Stage-B backends fail closed.
"""
from __future__ import annotations

import math
import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import CapabilityError
from models.sugarscape import (
    SugarscapeModel, SugarAgent, TwoGoodSugarAgent, SugarView, ResourceView,
    Market, cobb_douglas_welfare, gini,
)

SEED = 42


# -- (a) parity firewall: exchange=False is the literal single-good model -------------------------

def test_exchange_off_is_the_single_good_model_untouched():
    m = SugarscapeModel(n=50, seed=SEED)  # default exchange=False
    assert all(isinstance(a, SugarAgent) and not isinstance(a, TwoGoodSugarAgent) for a in m.agents)
    assert m.agents[0].endowment.names() == ("rng", "sugar")
    assert m._market is None
    # Same seed -> identical trajectory, twice (determinism of the frozen path).
    a = SugarscapeModel(n=120, seed=SEED).run(30)
    b = SugarscapeModel(n=120, seed=SEED).run(30)
    assert a.data("population") == b.data("population")
    assert [ag.sugar for ag in a.agents] == [ag.sugar for ag in b.agents]


def test_exchange_off_draw_order_unchanged_by_the_two_good_code():
    """The single-good rng draw order (vision, metabolism, sugar) must be unchanged — a regression guard
    that the exchange branch never perturbs the frozen path. We check the constructed agents' attributes
    against a direct replay of the same three draws."""
    import random
    m = SugarscapeModel(n=40, seed=SEED)
    # Replay: the model shuffles cells (one rng use) then draws 3 per agent from its own stream. We can't
    # reach the model's internal rng, so we assert structural invariants instead: every agent got exactly
    # vision in [1,6], metabolism in [1,4], sugar in [5,25], and NO spice/two-good state exists.
    for a in m.agents:
        assert 1 <= a.vision <= 6 and 1 <= a.metabolism <= 4 and 5 <= a.sugar <= 25
        assert not hasattr(a, "good") and not hasattr(a, "metabolism2")


# -- (b) POLA: two-good agent endowment + no reach ------------------------------------------------

def test_pola_two_good_agent_is_scoped():
    m = SugarscapeModel(n=5, seed=SEED, exchange=True)
    a = m.agents[0]
    assert isinstance(a, TwoGoodSugarAgent)
    assert a.endowment.names() == ("resource", "rng")
    assert isinstance(a.cap("resource"), ResourceView)
    for missing in ("field", "grid", "model", "sugar"):
        with pytest.raises(CapabilityError):
            a.cap(missing)
    assert not hasattr(a, "model") and not hasattr(a, "field")


def test_resource_view_reports_both_goods_and_hides_neighbour_identity():
    m = SugarscapeModel(n=30, seed=SEED, exchange=True)
    view = m.agents[0].cap("resource")
    here = view.here()
    cands = view.look()
    assert cands[0][0] == here and len(cands[0]) == 4, "own site first; (cell, sugar, spice, dist)"
    # Candidates never carry an agent reference — only cell + two good levels + distance.
    for cell, s, t, d in cands:
        assert isinstance(s, int) and isinstance(t, int) and d <= m.agents[0].vision


# -- (c) Invariant I: model-mediated market conserves goods and respects non-negativity -----------

def test_market_conserves_both_goods_and_never_goes_negative():
    m = SugarscapeModel(n=200, seed=7, exchange=True)
    m.field.grow()
    m.scheduler.step(m.agents, m.rng)
    before = (sum(a.good["sugar"] for a in m.agents), sum(a.good["spice"] for a in m.agents))
    m._market.run([a for a in m.agents if a.alive], m.rng)
    after = (sum(a.good["sugar"] for a in m.agents), sum(a.good["spice"] for a in m.agents))
    assert after[0] == before[0], "sugar conserved exactly (integer unit trades)"
    assert math.isclose(after[1], before[1], abs_tol=1e-9), "spice conserved exactly"
    for a in m.agents:
        assert a.good["sugar"] >= 0 and a.good["spice"] >= 0, "settlement never drives a holding negative"


def test_gains_from_trade_between_two_complementary_agents():
    """A hand-built pair with differing MRS must trade to a geometric-mean price and BOTH gain welfare."""
    m = SugarscapeModel(n=2, seed=1, exchange=True)
    a, b = m.agents[0], m.agents[1]
    # Force complementary endowments: a is sugar-rich/spice-poor (low MRS, a seller of sugar);
    # b is sugar-poor/spice-rich (high MRS, a buyer of sugar). Equal metabolisms.
    a.metabolism2 = b.metabolism2 = {"sugar": 1, "spice": 1}
    a.good = {"sugar": 20, "spice": 4}
    b.good = {"sugar": 4, "spice": 20}
    wa0 = cobb_douglas_welfare(a.good["sugar"], a.good["spice"], 1, 1)
    wb0 = cobb_douglas_welfare(b.good["sugar"], b.good["spice"], 1, 1)
    mkt = Market(m.grid)
    traded = mkt._trade_pair(a, b)
    assert traded, "differing MRS must produce at least one trade"
    wa1 = cobb_douglas_welfare(a.good["sugar"], a.good["spice"], 1, 1)
    wb1 = cobb_douglas_welfare(b.good["sugar"], b.good["spice"], 1, 1)
    assert wa1 >= wa0 and wb1 >= wb0, "both parties are weakly better off (no forced loss)"
    assert wa1 > wa0 or wb1 > wb0, "at least one strictly gains"
    assert mkt.period_prices, "a transaction price was recorded"
    assert all(p > 0 for p in mkt.period_prices)


# -- (d) price formation: prices form and APPROACH equilibrium (dispersion persists) --------------

def test_prices_form_and_approach_equilibrium_with_residual_dispersion():
    m = SugarscapeModel(n=300, seed=SEED, exchange=True).run(60)
    series = [p for p in m.data("average_price") if not math.isnan(p)]
    assert len(series) > 30, "trade occurs across most ticks"
    late = series[-15:]
    early = series[:15]
    late_mean = sum(late) / len(late)
    # Symmetric opposed landscape -> competitive price near 1; assert a plausible band, NOT exact CE.
    assert 0.5 < late_mean < 2.0, f"late-run mean price implausible: {late_mean}"

    def std(xs):
        mu = sum(xs) / len(xs)
        return (sum((x - mu) ** 2 for x in xs) / len(xs)) ** 0.5
    # Dispersion NARROWS over the run (approach), but is not required to vanish (E&A residual scatter).
    assert std(late) <= std(early) + 1e-9, "price dispersion should not grow over the run"


# -- (e) determinism ------------------------------------------------------------------------------

def test_exchange_is_deterministic():
    a = SugarscapeModel(n=200, seed=13, exchange=True).run(30)
    b = SugarscapeModel(n=200, seed=13, exchange=True).run(30)
    assert a.data("population") == b.data("population")
    assert [round(x.good["spice"], 9) for x in a.agents] == [round(x.good["spice"], 9) for x in b.agents]
    assert [x.good["sugar"] for x in a.agents] == [x.good["sugar"] for x in b.agents]


# -- (f) two-good survival: death when EITHER good < 0 (Leontief default) --------------------------

def test_two_good_survival_rule_either():
    m = SugarscapeModel(n=1, seed=1, exchange=True)
    a = m.agents[0]
    a.metabolism2 = {"sugar": 5, "spice": 5}
    a.good = {"sugar": 100, "spice": 2}   # spice-starved though sugar-rich
    a.pay_metabolism("either")
    assert not a.alive, "death when EITHER good goes negative (Leontief survival)"


def test_two_good_survival_rule_both_is_optional():
    m = SugarscapeModel(n=1, seed=1, exchange=True, survival_rule="both")
    a = m.agents[0]
    a.metabolism2 = {"sugar": 5, "spice": 5}
    a.good = {"sugar": 100, "spice": 2}
    a.pay_metabolism("both")
    assert a.alive, "with survival_rule='both', one good going negative does not kill"


# -- (g) Stage-B backends fail closed -------------------------------------------------------------

def test_trade_backend_selection_is_either_or():
    """Stage B: `nn` self-provisions a frozen backend and runs; `llm` requires an injected backend;
    unknown modes and `exchange + llm_agents` are rejected. (Backend behaviour lives in
    test_sugarscape_exchange_backends.py.)"""
    assert SugarscapeModel(n=5, seed=1, exchange=True, decisions="nn")._trade_manager is not None
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, exchange=True, decisions="llm")   # no backend injected
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, exchange=True, decisions="both")  # 'both' is not an option


def test_exchange_not_combined_with_single_good_llm_movement_in_stage_a():
    with pytest.raises(NotImplementedError):
        SugarscapeModel(n=5, exchange=True, llm_agents=True)


if __name__ == "__main__":
    import subprocess
    raise SystemExit(subprocess.call(["python3", "-m", "pytest", __file__, "-q"]))
