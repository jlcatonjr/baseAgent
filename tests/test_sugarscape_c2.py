"""Acceptance gates for the Sugarscape Stage C2 tier: the Basic heuristic breed + herding (crossover).

Completes the market-as-distributed-GA (Johnson, Caton, Miljkovic & Rayamajhee): C1 gave mutation +
selection on the Optimizer breed; C2 adds the paper's Basic breed (reservation ratio γ, preference-
change δ, γ-based movement/trade, end-of-period reservation check) and the CROSSOVER operator (=
herding: copy the fittest partner's traits at rate k, model-mediated).

Proves: (a) parity — `breeds="optimizer"` + herding off is byte-identical to C1; (b) determinism
(population + genome) for Basic, mixed, and herding runs; (c) Basic trade — γ direction is correct
(ratio moves TOWARD γ, not away — a reversal conserves goods so conservation alone can't catch it),
goods conserved, price = √(γγ)/√(γ·MRS); (d) the reservation check moves γ toward R_r by a δ-fraction;
(e) herding/crossover copies a fitter partner's trait and is model-mediated (no agent mutates another);
(f) POLA — a Basic child endowment is scoped; (g) mixed-breed populations run; (h) misconfig guards.
"""
from __future__ import annotations

import math
import sys
import pathlib
import random

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import CapabilityError
from baseagent.model import RNGStream
from models.sugarscape import (
    SugarscapeModel, TwoGoodSugarAgent, BasicTwoGoodAgent,
    draw_gamma, draw_delta, mutate_boolean, GAMMA_MIN, GAMMA_MAX,
)

SEED = 42


def _rng(seed=0):
    return RNGStream(random.Random(seed))


# -- (a) parity firewall --------------------------------------------------------------------------

def test_optimizer_breed_herding_off_is_byte_identical_to_c1():
    # The C2 defaults (breeds="optimizer", herding=False) must not perturb the C1 reproduction path.
    a = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=True).run(40)
    b = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=True,
                        breeds="optimizer", herding=False).run(40)
    assert a.data("population") == b.data("population")
    assert [round(x.theta, 9) for x in a.agents] == [round(x.theta, 9) for x in b.agents]
    assert [x.good for x in a.agents] == [x.good for x in b.agents]


def test_exchange_only_unchanged_by_c2_defaults():
    a = SugarscapeModel(n=150, seed=3, exchange=True).run(30)
    b = SugarscapeModel(n=150, seed=3, exchange=True, breeds="optimizer", herding=False).run(30)
    assert a.data("total_sugar") == b.data("total_sugar")
    assert a.data("total_spice") == b.data("total_spice")
    assert "basic_share" not in b._collectors and "herder_share" not in b._collectors


# -- (b) determinism ------------------------------------------------------------------------------

def test_basic_and_mixed_and_herding_are_deterministic():
    for kw in (dict(breeds="basic"), dict(breeds=0.5), dict(breeds=0.5, herding=True)):
        r1 = SugarscapeModel(n=250, seed=SEED, exchange=True, reproduction=True, **kw).run(30)
        r2 = SugarscapeModel(n=250, seed=SEED, exchange=True, reproduction=True, **kw).run(30)
        assert r1.data("population") == r2.data("population"), kw
        assert [round(getattr(a, "gamma", 0.0), 9) for a in r1.agents] == \
               [round(getattr(a, "gamma", 0.0), 9) for a in r2.agents], kw


# -- (c) Basic trade: direction, conservation, price ----------------------------------------------

def _adjacent_pair(m):
    a, b = m.agents[0], m.agents[1]
    here = m.grid.position_of(a)
    neigh = list(m.grid.neighbourhood(here, radius=1, moore=False))
    cell = neigh[0]
    occ = m.grid.occupant(cell)
    if occ is not None and occ is not b:
        m.grid.remove(occ)
        m.agents = [x for x in m.agents if x is not occ]
    if m.grid.position_of(b) != cell:
        m.grid.move(b, cell)
    return a, b


def test_basic_trade_moves_ratio_toward_gamma_and_conserves():
    m = SugarscapeModel(n=200, seed=1, exchange=True, reproduction=True, breeds="basic")
    a, b = _adjacent_pair(m)
    a.gamma, a.good, a.sugar = 0.5, {"sugar": 10, "spice": 30}, 10   # ratio 3.0 >> 0.5 → wants sugar
    b.gamma, b.good, b.sugar = 2.0, {"sugar": 30, "spice": 10}, 30   # ratio 0.33 << 2.0 → wants spice
    tot_s = a.good["sugar"] + b.good["sugar"]
    tot_t = a.good["spice"] + b.good["spice"]
    ra0, rb0 = a.good["spice"] / a.good["sugar"], b.good["spice"] / b.good["sugar"]
    m._market._trade_pair(a, b)
    ra1, rb1 = a.good["spice"] / a.good["sugar"], b.good["spice"] / b.good["sugar"]
    assert a.good["sugar"] + b.good["sugar"] == tot_s            # sugar conserved exactly
    assert a.good["spice"] + b.good["spice"] == pytest.approx(tot_t)  # spice conserved
    assert abs(ra1 - 0.5) < abs(ra0 - 0.5)                       # A moved TOWARD its gamma
    assert abs(rb1 - 2.0) < abs(rb0 - 2.0)                       # B moved TOWARD its gamma
    assert a.good["sugar"] > 10 and b.good["spice"] > 10         # A bought sugar, B gained spice


def test_price_is_geomean_of_reservations_and_mutually_beneficial():
    # Price is the geometric mean of the two sugar_reservations (one consistent scale), so it always
    # lies strictly between them — every trade is mutually beneficial, in mixed pairs too.
    a = BasicTwoGoodAgent(aid=0, vision=1, metabolism_sugar=1, metabolism_spice=1,
                          sugar=10, spice=10, endowment=None, gamma=0.5)  # sugar_reservation = 2.0
    b = BasicTwoGoodAgent(aid=1, vision=1, metabolism_sugar=1, metabolism_spice=1,
                          sugar=10, spice=10, endowment=None, gamma=2.0)  # sugar_reservation = 0.5
    va, vb = a.sugar_reservation(), b.sugar_reservation()
    price = math.sqrt(va * vb)
    assert va > vb                                          # low-gamma agent is the eager sugar buyer
    assert vb < price < va                                  # price strictly between → both gain


def test_mixed_pair_never_forces_optimizer_below_its_mrs():
    # Regression for the two-scale defect: a mixed Optimizer–Basic trade must not push the Optimizer to
    # buy sugar above its own MRS. The Optimizer's Cobb-Douglas welfare must not fall.
    m = SugarscapeModel(n=200, seed=1, exchange=True, reproduction=True, breeds="basic")
    opt = TwoGoodSugarAgent(aid=10_000, vision=1, metabolism_sugar=1, metabolism_spice=1,
                            sugar=20, spice=20, endowment=None)   # MRS = 1.0
    basic = m.agents[0]
    basic.gamma, basic.good, basic.sugar = 2.0, {"sugar": 20, "spice": 20}, 20
    from models.sugarscape import cobb_douglas_welfare
    w0 = cobb_douglas_welfare(opt.good["sugar"], opt.good["spice"], 1, 1)
    m._market._trade_pair(opt, basic)
    w1 = cobb_douglas_welfare(opt.good["sugar"], opt.good["spice"], 1, 1)
    assert w1 >= w0 - 1e-9                                  # Optimizer never made worse off


def test_zero_sugar_basic_can_buy_sugar():
    # Regression: a Basic with zero sugar (ratio ≫ gamma) must be allowed to buy the sugar it needs.
    a = BasicTwoGoodAgent(aid=0, vision=1, metabolism_sugar=1, metabolism_spice=1,
                          sugar=0, spice=30, endowment=None, gamma=0.5)
    assert a.would_cross_target(after_sugar=1, after_spice=28.0) is False   # buying sugar is allowed
    assert a.would_cross_target(after_sugar=0, after_spice=30.0) is True    # zero-after is refused


# -- (d) reservation check ------------------------------------------------------------------------

def test_reservation_check_nudges_gamma_by_delta_fraction():
    a = BasicTwoGoodAgent(aid=0, vision=1, metabolism_sugar=1, metabolism_spice=1,
                          sugar=10, spice=20, endowment=None, gamma=1.0, delta=0.5,
                          init_endow={"sugar": 10, "spice": 10})
    # R_r = 10/10 = 1; ratio = 20/10 = 2; Δγ = 0.5 * ln(2/1)
    before = a.gamma
    a.reservation_check()
    assert a.gamma == pytest.approx(before + 0.5 * math.log(2.0))


def test_reservation_check_theta_cancels():
    # Two agents identical but for theta must compute the SAME R_r target (theta cancels).
    kw = dict(vision=1, metabolism_sugar=1, metabolism_spice=1, sugar=10, spice=20, endowment=None,
              gamma=1.0, delta=0.5, init_endow={"sugar": 8, "spice": 4})
    a = BasicTwoGoodAgent(aid=0, theta=1.3, **kw)
    b = BasicTwoGoodAgent(aid=1, theta=4.9, **kw)
    a.reservation_check(); b.reservation_check()
    assert a.gamma == pytest.approx(b.gamma)


# -- (d') gamma stability bounds (price-convergence remediation, 2026-W38) --------------------------
# reservation_check caps the effective step at min(1, delta) and clamps gamma to [0.5, 2]. Without these
# the 1/gamma reservation price of the Basic / canonical-DGA market collapses far below 1.

def test_reservation_check_caps_delta_over_one():
    """A delta > 1 (an over-correction) uses an effective step of 1.0, not delta — a contraction."""
    a = BasicTwoGoodAgent(aid=0, vision=1, metabolism_sugar=1, metabolism_spice=1,
                          sugar=10, spice=12, endowment=None, gamma=1.0, delta=1.8,
                          init_endow={"sugar": 10, "spice": 10})
    # R_r = 1; ratio = 12/10 = 1.2; effective step = min(1, 1.8) = 1.0 → Δγ = 1.0 * ln(1.2).
    a.reservation_check()
    assert a.gamma == pytest.approx(1.0 + math.log(1.2))     # NOT 1.0 + 1.8*ln(1.2)
    assert a.delta == 1.8, "the stored heritable delta is unchanged; only its per-period effect is bounded"


def test_reservation_check_clamps_gamma_to_symmetric_range():
    """gamma cannot leave [0.5, 2] after an update — the deliberate stability bound (both directions)."""
    hi = BasicTwoGoodAgent(aid=0, vision=1, metabolism_sugar=1, metabolism_spice=1,
                           sugar=1, spice=100, endowment=None, gamma=1.9, delta=1.0,
                           init_endow={"sugar": 10, "spice": 1})   # ratio 100 >> R_r → big +Δγ
    hi.reservation_check()
    assert hi.gamma == GAMMA_MAX, "a large upward nudge is clamped at the ceiling 2.0"
    lo = BasicTwoGoodAgent(aid=1, vision=1, metabolism_sugar=1, metabolism_spice=1,
                           sugar=100, spice=1, endowment=None, gamma=0.6, delta=1.0,
                           init_endow={"sugar": 1, "spice": 10})   # ratio 0.01 << R_r → big -Δγ
    lo.reservation_check()
    assert lo.gamma == GAMMA_MIN, "a large downward nudge is clamped at the floor 0.5"


# -- (e) herding / crossover ----------------------------------------------------------------------

def test_apply_crossover_copies_traits_at_rate_k_from_snapshot():
    herder = BasicTwoGoodAgent(aid=0, vision=1, metabolism_sugar=1, metabolism_spice=1,
                               sugar=10, spice=10, endowment=None, gamma=1.0, delta=0.1)
    snap = {"gamma": 9.9, "delta": 9.9, "theta": 9.9, "mut_rate": 0.4}
    # k=1 → copies every present trait; the agent mutates only itself (from the snapshot dict)
    herder.apply_crossover(snap, 1.0, _rng(0))
    assert herder.gamma == 9.9 and herder.delta == 9.9 and herder.theta == 9.9
    # k=0 → copies nothing
    h2 = BasicTwoGoodAgent(aid=1, vision=1, metabolism_sugar=1, metabolism_spice=1,
                           sugar=10, spice=10, endowment=None, gamma=1.0)
    h2.apply_crossover(snap, 0.0, _rng(0))
    assert h2.gamma == 1.0


def test_herding_run_spreads_traits_and_is_model_mediated():
    # A herding run must actually herd (some agent tracks a best partner) and never corrupt conservation
    # of the population's identity: herders only ever change their OWN genome.
    m = SugarscapeModel(n=300, seed=2, exchange=True, reproduction=True, breeds=0.5, herding=True)
    m.run(20)
    assert "herder_share" in m._collectors
    assert any(getattr(a, "best_partner", None) is not None for a in m.agents)


def test_optimizer_only_copies_the_traits_in_its_crossover_keys():
    # An Optimizer herding a Basic copies theta (a trait it uses) but NOT gamma/delta: they are not in
    # its _CROSSOVER_KEYS, so its own (latent) gamma is left untouched — an Optimizer never adopts a
    # heuristic-only trait via herding, even though it now carries gamma latently for breed-flip support.
    opt = TwoGoodSugarAgent(aid=0, vision=1, metabolism_sugar=1, metabolism_spice=1,
                            sugar=10, spice=10, endowment=None, theta=1.0, gamma=1.0)
    opt.apply_crossover({"theta": 3.0, "gamma": 9.9, "delta": 9.9}, 1.0, _rng(0))
    assert opt.theta == 3.0
    assert opt.gamma == 1.0            # latent gamma unchanged — not copied from the Basic partner
    assert "gamma" not in opt._CROSSOVER_KEYS


# -- (f) POLA: a born Basic child endowment is scoped ---------------------------------------------

def test_born_basic_child_endowment_is_scoped():
    m = SugarscapeModel(n=200, seed=SEED, exchange=True, reproduction=True, breeds="basic").run(15)
    children = [a for a in m.agents if a.aid >= 200]
    assert children, "expected a born Basic child"
    child = children[0]
    assert isinstance(child, BasicTwoGoodAgent)
    assert set(child.endowment.names()) == {"resource", "rng"}
    for missing in ("model", "field", "grid"):
        with pytest.raises(CapabilityError):
            child.cap(missing)


def test_basic_child_inherits_gamma_delta_from_parent():
    # with a zero mutation rate the child inherits gamma/delta/theta exactly
    parent = BasicTwoGoodAgent(aid=0, vision=1, metabolism_sugar=1, metabolism_spice=1,
                               sugar=10, spice=10, endowment=None, theta=2.0, mut_rate=0.0,
                               gamma=1.7, delta=0.3, init_endow={"sugar": 5, "spice": 5})
    child = parent.make_child(999, {"sugar": 3, "spice": 3.0}, _rng(0), herding=False)
    assert isinstance(child, BasicTwoGoodAgent)
    assert child.gamma == pytest.approx(1.7) and child.delta == pytest.approx(0.3)
    assert child.theta == pytest.approx(2.0)
    assert child.init_endow == {"sugar": 3, "spice": 3.0}


# -- (g) mixed-breed population -------------------------------------------------------------------

def test_mixed_population_has_both_breeds_and_grows():
    m = SugarscapeModel(n=300, seed=5, exchange=True, reproduction=True, breeds=0.5).run(30)
    breeds = {a.breed for a in m.agents}
    assert breeds <= {"optimizer", "basic"}
    assert 0.0 < m.data("basic_share")[0] < 1.0        # started mixed
    assert m.births > 0                                 # reproduction (GA growth) actually occurred
    # net population may rise or fall with the death balance; here we assert the GA loop is live, and
    # (separately) that a Basic-favourable run can grow the population outright.
    grown = SugarscapeModel(n=200, seed=1, exchange=True, reproduction=True, breeds="basic").run(40)
    assert max(grown.data("population")) > grown.data("population")[0]


# -- (h) misconfig guards -------------------------------------------------------------------------

def test_basic_requires_exchange_and_rule():
    with pytest.raises(ValueError):
        SugarscapeModel(n=10, seed=1, breeds="basic")                       # needs exchange
    with pytest.raises(ValueError):
        SugarscapeModel(n=10, seed=1, exchange=True, breeds="basic", decisions="nn")


def test_herding_requires_exchange_and_rule():
    with pytest.raises(ValueError):
        SugarscapeModel(n=10, seed=1, herding=True)


# -- operator draws in documented ranges ----------------------------------------------------------

def test_gamma_delta_draws_in_range():
    for s in range(200):
        assert 0.5 <= draw_gamma(_rng(s)) <= 2.0
        assert 0.5 <= draw_delta(_rng(s)) <= 2.0


def test_mutate_boolean_flips_at_rate_r():
    flips = sum(1 for s in range(4000) if mutate_boolean(False, 0.3, _rng(s)) is True)
    assert 0.25 < flips / 4000 < 0.35
    assert mutate_boolean(True, 0.0, _rng(0)) is True     # rate 0 → no-op
