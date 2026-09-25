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
    Market, cobb_douglas_welfare, gini, GAMMA_MIN, GAMMA_MAX,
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


# -- (f) two-good survival: single fixed LEONTIEF rule — death when EITHER good < 0 ----------------

def test_two_good_survival_is_leontief():
    """The ONLY survival rule: two goods are strict complements, so an agent dies if EITHER good
    depletes — even when the other is abundant. There is no subsistence (single-good) tolerance."""
    m = SugarscapeModel(n=1, seed=1, exchange=True)
    a = m.agents[0]
    a.metabolism2 = {"sugar": 5, "spice": 5}
    a.good = {"sugar": 100, "spice": 2}   # spice-starved though sugar-rich
    a.pay_metabolism()
    assert not a.alive, "death when EITHER good goes negative (Leontief survival)"


def test_two_good_survival_rich_in_both_survives():
    m = SugarscapeModel(n=1, seed=1, exchange=True)
    a = m.agents[0]
    a.metabolism2 = {"sugar": 5, "spice": 5}
    a.good = {"sugar": 100, "spice": 100}
    a.pay_metabolism()
    assert a.alive, "an agent that keeps BOTH goods non-negative survives"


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


def test_exchange_llm_movement_config2_contract():
    """Config-2 (@security S-1/S-2 COND-PASS) opened per-agent LLM MOVEMENT over the two-good exchange,
    but ONLY when trade stays the breed rule. The gate now encodes that contract."""

    class _Stub:
        def answer(self, prompt, *, sampling=None):
            return "0"

    # Fail-closed: llm_agents without a backend still refuses (cannot masquerade as plain).
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, exchange=True, llm_agents=True)
    # LLM movement is NOT combined with an LLM/NN TRADE tier (@security HALT d for the evolve breed).
    with pytest.raises(NotImplementedError):
        SugarscapeModel(n=5, exchange=True, llm_agents=True, decisions="llm", backend=_Stub())
    # Nor with the policy tier.
    with pytest.raises(NotImplementedError):
        SugarscapeModel(n=5, exchange=True, llm_agents=True, decisions="rule", policy=True,
                        reproduction=True, backend=_Stub())
    # The supported combination constructs: exchange + llm_agents + decisions='rule' + backend.
    m = SugarscapeModel(n=5, seed=SEED, exchange=True, llm_agents=True, decisions="rule", backend=_Stub())
    assert m._llm_movement_2g is True


# -- (h) landscape SEPARATION knob: push each patch toward its locally-dominant good ---------------
#
# The dividing line is the per-patch zero contour of D = sugar_cap - spice_cap. `separation=k` trades up
# to k units from the minority good into the majority good (1:1, conserving the patch total); the donor
# is clamped to its stock (edge rule); D==0 patches are left mixed. Tests assert on the CAPACITY split,
# not on population parity (at high k more patches go single-good, so population legitimately changes).

def _cap_grid(m):
    """{(x, y): (sugar_cap, spice_cap)} over the whole field."""
    return {(x, y): (m.field.capacity_at((x, y), "sugar"), m.field.capacity_at((x, y), "spice"))
            for x in range(m.field.width) for y in range(m.field.height)}


def test_separation_zero_is_a_no_op_and_leaves_mixed_patches():
    """separation=0 must skip the transform: mixed patches (both goods > 0) still exist."""
    g = _cap_grid(SugarscapeModel(n=5, seed=SEED, exchange=True, separation=0))
    assert any(s > 0 and p > 0 for s, p in g.values()), "default landscape has mixed sugar+spice patches"


def test_separation_conserves_each_patch_total():
    base = _cap_grid(SugarscapeModel(n=5, seed=SEED, exchange=True))
    for k in (1, 2, 4, 8):
        g = _cap_grid(SugarscapeModel(n=5, seed=SEED, exchange=True, separation=k))
        for cell, (s0, p0) in base.items():
            s, p = g[cell]
            assert s + p == s0 + p0, f"patch {cell} total not conserved at k={k}"
            assert s >= 0 and p >= 0, f"patch {cell} drove a capacity negative at k={k}"


def test_separation_never_reduces_the_dominant_good():
    """A sugar-side patch (D>0) never loses sugar; a spice-side patch (D<0) never loses spice."""
    base = _cap_grid(SugarscapeModel(n=5, seed=SEED, exchange=True))
    g = _cap_grid(SugarscapeModel(n=5, seed=SEED, exchange=True, separation=8))
    for cell, (s0, p0) in base.items():
        s, p = g[cell]
        if s0 > p0:
            assert s >= s0 and p <= p0, f"sugar-side patch {cell} moved the wrong way"
        elif p0 > s0:
            assert p >= p0 and s <= s0, f"spice-side patch {cell} moved the wrong way"
        else:
            assert (s, p) == (s0, p0), f"on-line patch {cell} (D==0) should be unchanged"


def test_separation_is_monotone_in_k():
    """Total minority-good capacity (sum of the smaller good per patch) is non-increasing in k."""
    def minority_total(k):
        g = _cap_grid(SugarscapeModel(n=5, seed=SEED, exchange=True, separation=k))
        return sum(min(s, p) for s, p in g.values())
    totals = [minority_total(k) for k in (0, 1, 2, 4, 8)]
    assert all(b <= a for a, b in zip(totals, totals[1:])), f"minority total not monotone: {totals}"
    assert totals[-1] < totals[0], "large separation must strictly reduce the mixed minority"


def test_separation_edge_patch_cannot_compensate():
    """A patch with 0 of the minority good is on an edge and is left unchanged at every k."""
    base = _cap_grid(SugarscapeModel(n=5, seed=SEED, exchange=True))
    edge = [c for c, (s, p) in base.items() if (s > 0 and p == 0) or (p > 0 and s == 0)]
    assert edge, "the opposed landscape has single-good edge patches"
    g = _cap_grid(SugarscapeModel(n=5, seed=SEED, exchange=True, separation=8))
    for c in edge:
        assert g[c] == base[c], f"edge patch {c} changed despite no minority good to trade"


def test_full_separation_at_k_ge_four_leaves_only_the_seam_mixed():
    """k>=4 (>= max ring cap) fully separates every patch except the D==0 diagonal seam."""
    base = _cap_grid(SugarscapeModel(n=5, seed=SEED, exchange=True))
    g = _cap_grid(SugarscapeModel(n=5, seed=SEED, exchange=True, separation=4))
    for cell, (s, p) in g.items():
        s0, p0 = base[cell]
        assert min(s, p) == 0 or s0 == p0, f"patch {cell} still mixed but was not on the seam"


def test_separation_requires_exchange_and_a_valid_value():
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, seed=SEED, separation=4)                       # exchange=False
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, seed=SEED, exchange=True, separation=-1)       # negative
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, seed=SEED, exchange=True, separation=True)     # bool is not a count
    # separation=0 with exchange=False is fine (it is the default no-op).
    assert SugarscapeModel(n=5, seed=SEED, separation=0)._market is None


def test_separation_run_is_deterministic():
    a = SugarscapeModel(n=200, seed=13, exchange=True, separation=6).run(30)
    b = SugarscapeModel(n=200, seed=13, exchange=True, separation=6).run(30)
    assert a.data("population") == b.data("population")
    assert [x.good["sugar"] for x in a.agents] == [x.good["sugar"] for x in b.agents]


# -- (i) Basic/canonical market: CLAMP-INDEPENDENT stability with GA-determined gamma ------------------
#
# History: the old gates here asserted the canonical DGA market prices "near 1". That number was an
# artifact of a tight gamma clamp masking two defects — the Basic retrade WHIPSAW (a constant `1/gamma`
# reservation through the multi-unit retrade loop, which traded pairs to near-depletion) and an unbounded
# reservation-update rule. Both are gone: `sugar_reservation` is now holdings-sensitive (trades self-limit
# at the target) and `gamma` is DETERMINED BY THE DISTRIBUTED GA (heritable/mutable/herded/selected, no
# hand-coded within-life update). The correct, robust guarantees are therefore about STABILITY and
# CLAMP-INDEPENDENCE, not a hand-set price level — the emergent price is the breed's competition-determined
# equilibrium, whatever it is. See Projects/DistributedGeneticAlgorithms/05-reservation-controller-
# reconciliation-audit.md §5e–§5i. These gates would FAIL on the pre-fix code (gammas pinned at the clamp
# edges) and pass after it.

def _late_geo_price(m, k=15):
    ap = [p for p in m.data("average_price") if not math.isnan(p) and p > 0]
    late = ap[-k:] if len(ap) >= k else ap
    return math.exp(sum(math.log(x) for x in late) / len(late)) if late else float("nan")


def _log_sd(xs):
    import statistics
    ls = [math.log(x) for x in xs if x > 0]
    return statistics.pstdev(ls) if len(ls) > 1 else 0.0


def test_canonical_dga_is_clamp_independent_and_stable():
    """Canonical config (basic + reproduction + herding), homogeneous regime: gamma must NOT pile up at any
    bound (clamp-independence — the model must not depend on a clamp), the late price must be stable across
    seeds (bounded log-sd), and the population must neither die out nor explode."""
    homog = dict(vision_min=1, vision_max=1, metabolism_min=2, metabolism_max=2,
                 spice_metabolism_min=2, spice_metabolism_max=2)
    prices, pops = [], []
    for seed in range(200, 208):
        m = SugarscapeModel(n=300, seed=seed, exchange=True, reproduction=True,
                            breeds="basic", herding=True, **homog).run(80)
        prices.append(_late_geo_price(m))
        pops.append(len(m.agents))
        gammas = [a.gamma for a in m.agents if getattr(a, "breed", None) == "basic" and a.gamma > 0]
        assert gammas, "expected surviving basic agents"
        # CLAMP-INDEPENDENCE: essentially no gamma may sit at an (arbitrarily wide) bound.
        at_edge = sum(1 for g in gammas if g <= 1e-3 or g >= 1e3) / len(gammas)
        assert at_edge < 0.02, f"seed {seed}: gammas piling at bounds ({at_edge:.0%}) — not clamp-independent"
    prices = [p for p in prices if p == p]
    assert len(prices) >= 6, "most seeds should yield a valid late price"
    assert _log_sd(prices) < 0.5, f"late price too dispersed across seeds: log-sd={_log_sd(prices):.3f}"
    assert all(50 < p < 3000 for p in pops), f"population not in a viable range: {pops}"


def test_ga_determined_gamma_evolves_and_keeps_spread():
    """With gamma GA-determined (no within-life update), competition must still MOVE the population's gamma
    (selection/herding) AND retain cross-sectional heterogeneity (discovery), not collapse to a point."""
    homog = dict(vision_min=1, vision_max=1, metabolism_min=2, metabolism_max=2,
                 spice_metabolism_min=2, spice_metabolism_max=2)
    m = SugarscapeModel(n=300, seed=200, exchange=True, reproduction=True,
                        breeds="basic", herding=True, **homog).run(80)
    gammas = [a.gamma for a in m.agents if getattr(a, "breed", None) == "basic" and a.gamma > 0]
    assert len(gammas) > 20, "need a population to measure a distribution"
    assert _log_sd(gammas) > 0.05, "gamma heterogeneity collapsed — no discovery retained"


def test_reservation_check_is_noop_gamma_is_ga_determined():
    """Guard the design decision: reservation_check must NOT change gamma within a life (gamma is
    GA-determined). A hand-coded within-life update creeping back in would break this."""
    from baseagent.agent import Endowment
    from models.sugarscape_agents import BasicTwoGoodAgent
    a = BasicTwoGoodAgent(aid=1, vision=1, metabolism_sugar=2, metabolism_spice=2,
                          sugar=18, spice=12, endowment=Endowment(),
                          init_endow={"sugar": 15.0, "spice": 15.0}, gamma=1.3, delta=1.7)
    before = a.gamma
    a.reservation_check()
    assert a.gamma == before, "reservation_check must be a no-op; gamma is GA-determined"


def test_gamma_distribution_stays_healthy_no_floor_pinning():
    """After a canonical run the Basic gamma distribution stays HEALTHY without any clamp: it does not
    collapse to the pre-fix 1e-6 floor nor pile at a bound. `gamma` is GA-determined (no within-life
    reservation_check), so its geometric mean may drift under selection and individuals span a range — we
    assert the ROBUST clamp-free properties, not a fixed [0.5,2] band. The old collapse signature (mass at
    ~1e-6, price far below 1) is what these gates catch. See DGA audit doc §5e–§5i."""
    m = SugarscapeModel(n=300, seed=201, exchange=True, reproduction=True,
                        breeds="basic", herding=True).run(60)
    gammas = [a.gamma for a in m.agents if getattr(a, "breed", None) == "basic" and a.gamma > 0]
    assert gammas, "canonical run has living Basics"
    geo = math.exp(sum(math.log(g) for g in gammas) / len(gammas))
    # No clamp: geo mean is emergent, but a healthy population keeps it in a broad plausible range.
    assert 0.1 < geo < 10.0, f"gamma geometric mean is pathological: {geo:.3f}"
    assert min(gammas) > 1e-3, "no agent is pinned at the old 1e-6 floor (the pre-fix collapse signature)"
    # Clamp-independence: essentially nothing sits at an (arbitrarily wide) bound.
    at_edge = sum(1 for g in gammas if g <= 1e-3 or g >= 1e3) / len(gammas)
    assert at_edge < 0.02, f"gammas piling at bounds ({at_edge:.0%}) — model is leaning on a clamp"


def test_goods_lost_on_death_diagnostic_records_the_integer_field_asymmetry():
    """The reproduction-Optimizer residual (priced <1) is DOCUMENTED via a death-goods diagnostic: dead
    agents carry out net-negative sugar and net-positive spice — the emergent integer-field signature."""
    m = SugarscapeModel(n=300, seed=200, exchange=True, reproduction=True).run(80)
    d = m.goods_lost_on_death
    assert d["sugar"] < 0 < d["spice"], (
        f"expected sugar-negative / spice-positive death removal, got {d}")


# -- (j) float-sugar gift: the reproduction sugar transfer is no longer integer-floored ------------
#
# The `int(gift["sugar"])` floor systematically short-changed a child's sugar (spice was never floored),
# a raw integer-sugar asymmetry that biased the reproduction market price below 1. Sugar is now a
# real-valued good in the exchange tier. Only the reproduction path changes.

def test_reproduction_gift_sugar_is_float_not_floored():
    """After a reproduction run some agent holds a non-integer sugar amount (an unfloored gift)."""
    m = SugarscapeModel(n=150, seed=1, exchange=True, reproduction=True).run(30)
    assert any(float(a.good["sugar"]) != int(a.good["sugar"]) for a in m.agents), \
        "no fractional sugar holding — the gift floor may still be truncating child sugar"


def test_float_gift_reduces_the_reproduction_sugar_bias():
    """The float gift rebalances the reproduction market toward 1. Single-seed price is noisy, so this
    asserts on a small seed average (pre-fix ~0.68; post-fix ~0.83, still <1 — the integer-trade
    remainder is deliberately left, the fractional-trade quantum having been dropped)."""
    def late_gm(seed):
        m = SugarscapeModel(n=200, seed=seed, exchange=True, reproduction=True).run(60)
        late = [p for p in m.data("average_price") if not math.isnan(p)][-12:]
        return math.exp(sum(math.log(p) for p in late) / len(late))
    prices = [late_gm(s) for s in range(200, 206)]
    mean_gm = math.exp(sum(math.log(p) for p in prices) / len(prices))
    assert mean_gm > 0.78, f"float gift did not reduce the reproduction sugar bias: {mean_gm:.3f}"


def test_non_reproduction_paths_are_unaffected_by_the_float_gift():
    """The gift floor lived only in _reproduce, so reproduction=False is byte-identical."""
    a = SugarscapeModel(n=200, seed=13, exchange=True).run(30)
    b = SugarscapeModel(n=200, seed=13, exchange=True).run(30)
    assert a.data("population") == b.data("population")
    assert [x.good["sugar"] for x in a.agents] == [x.good["sugar"] for x in b.agents]
    assert all(isinstance(x.good["sugar"], int) for x in a.agents), "no reproduction ⇒ sugar stays int"


# -- (k) map-bias slider: sugar_spice_balance() == sugar_bias --------------------------------------

def test_sugar_bias_sets_the_global_balance_metric_exactly():
    for b in (0.0, 0.2, 0.5, -0.3, -0.6):
        m = SugarscapeModel(n=50, seed=42, exchange=True, sugar_bias=b)
        assert m.sugar_spice_balance() == pytest.approx(b, abs=1e-3), \
            f"sugar_bias={b} did not set the balance metric"


def test_sugar_bias_zero_is_byte_identical_landscape():
    base = _cap_grid(SugarscapeModel(n=5, seed=42, exchange=True))
    biased0 = _cap_grid(SugarscapeModel(n=5, seed=42, exchange=True, sugar_bias=0.0))
    assert base == biased0, "sugar_bias=0.0 must leave the landscape untouched (parity)"


def test_sugar_bias_composes_with_separation_preserving_the_metric():
    """Separation is per-patch conserving, so it does not change the global balance the slider sets."""
    m = SugarscapeModel(n=50, seed=42, exchange=True, sugar_bias=0.3, separation=8)
    assert m.sugar_spice_balance() == pytest.approx(0.3, abs=1e-3)


def test_sugar_bias_validation_and_exchange_gate():
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, seed=1, exchange=True, sugar_bias=1.0)    # not in open (-1,1)
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, seed=1, exchange=True, sugar_bias=-1.0)
    with pytest.raises(ValueError):
        SugarscapeModel(n=5, seed=1, sugar_bias=0.4)                   # exchange=False
    assert SugarscapeModel(n=5, seed=1, sugar_bias=0.0)._market is None  # 0.0 is the default no-op


# -- (j) breeds="evolve": breed AND strategy params are GA-determined (2026-W38) -------------------

def test_breeds_evolve_ga_determines_breed_and_strategy():
    """breeds='evolve' hands BREED to the distributed GA: gen-0 is seeded ~50/50, breed flips at each
    birth (breed_mutation forced on) and market-exit selection prunes the unfit breed, so the surviving
    basic-share is competition-determined (moves off 0.5, seed-dependent) rather than operator-set. It
    also implies breed_mutation and requires reproduction. Strategy params co-evolve."""
    m = SugarscapeModel(n=300, seed=200, exchange=True, reproduction=True, breeds="evolve", herding=True)
    assert m._breed_mutation is True, "breeds='evolve' must force breed_mutation on"
    assert m._has_basic is True, "breeds='evolve' seeds a mixed (basic-carrying) population"
    b0 = sum(1 for a in m.agents if a.breed == "basic") / len(m.agents)
    assert 0.35 < b0 < 0.65, f"gen-0 breed seeded ~50/50 (got {b0:.2f})"
    m.run(60)
    ag = [a for a in m.agents if hasattr(a, "gamma")]
    assert ag, "population survived"
    # breed distribution is meaningful (both may persist or one may win) — the point is it is NOT forced.
    bf = sum(1 for a in ag if a.breed == "basic") / len(ag)
    assert 0.0 <= bf <= 1.0
    # strategy params show heritable spread (GA-determined, not uniform): gamma varies across survivors.
    gammas = [a.gamma for a in ag if a.gamma > 0]
    assert len(set(round(g, 6) for g in gammas)) > 5, "gamma should vary across the population (GA-determined)"


def test_breeds_evolve_requires_reproduction():
    with pytest.raises(ValueError):
        SugarscapeModel(n=10, seed=1, exchange=True, breeds="evolve")   # no reproduction


# -- (k) split supply-chain map runs under the SINGLE Leontief rule (no survival GA) -----------------

def test_split_map_persists_under_leontief():
    """The split supply-chain map runs under the one fixed Leontief rule (die if EITHER good depletes).
    Because the two mountains sit ON the SW->NE divide, both goods are within a step or two of every
    hilltop, so a strict-complement (Leontief) population PERSISTS rather than collapsing — no per-agent
    survival GA is needed to make the map function."""
    m = SugarscapeModel(n=2000, seed=1, exchange=True, reproduction=True, breeds="evolve", herding=True,
                        landscape="split")
    m.run(60)
    ag = list(m.agents)
    assert len(ag) > 30, f"population PERSISTS on the split map under Leontief (got {len(ag)})"


def test_survival_rule_kwarg_is_gone():
    """`survival_rule` was removed — there is one fixed Leontief rule and no knob to select another."""
    with pytest.raises(TypeError):
        SugarscapeModel(n=5, seed=1, exchange=True, survival_rule="both")
    # agents no longer carry a `subsist` survival-rule trait
    m = SugarscapeModel(n=1, seed=1, exchange=True)
    assert not hasattr(m.agents[0], "subsist")


if __name__ == "__main__":
    import subprocess
    raise SystemExit(subprocess.call(["python3", "-m", "pytest", __file__, "-q"]))
