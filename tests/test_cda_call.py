"""P4 call market: clear_call against an independent brute-force reference of the rule in
HARNESS_ALIGNMENT.md §1-2 / Lean ZITCallAuction + ZITOwnedProfits (prefix count, Q truncation, k-price,
owner allocation, owners' profits summing to the aggregate), plus the model-level institution."""
from __future__ import annotations

import pathlib
import random
import sys
from fractions import Fraction

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from models.cda.institutions import clear_call
from models.cda.model import CDAMarketModel


# ---------------------------------------------------------------------------------------------
# Brute-force reference (no sorting of (price, owner) pairs; ranks and exhaustive search instead)
# ---------------------------------------------------------------------------------------------
def ref_mstar(bids, asks):
    """Largest m such that the m-th highest bid is >= the m-th lowest ask (equivalent to the crossing prefix by
    Lean `prefix_property`); checked exhaustively over every m."""
    bp = sorted((p for p, _ in bids), reverse=True)
    ap = sorted(p for p, _ in asks)
    best = 0
    for m in range(1, min(len(bp), len(ap)) + 1):
        if all(ap[i] <= bp[i] for i in range(m)):
            best = m
    return best


def ref_rank(orders, better):
    """Rank of each order: number of orders strictly ahead (better price, or equal price and earlier owner)."""
    return {o: sum(1 for p2, o2 in orders if better(p2, p) or (p2 == p and o2 < o)) for p, o in orders}


def ref_clear(bids, asks, Q, k, price_pair="breakeven"):
    ms = ref_mstar(bids, asks)
    m = ms if Q is None else min(ms, Q)
    if ms == 0 or m == 0:
        return ms, 0, None, set(), set()
    rb = ref_rank(bids, lambda a, b: a > b)
    ra = ref_rank(asks, lambda a, b: a < b)
    j = ms - 1 if price_pair == "breakeven" else m - 1
    bj = next(p for p, o in bids if rb[o] == j)
    aj = next(p for p, o in asks if ra[o] == j)
    price = Fraction(k) * bj + (1 - Fraction(k)) * aj
    return ms, m, price, {o for o in rb if rb[o] < m}, {o for o in ra if ra[o] < m}


def random_book(rng, nb, ns, lo=1, hi=12):
    """Small price range so ties are frequent. Owners are population indices: buyers 0..nb-1, then sellers."""
    bids = [(rng.randint(lo, hi), i) for i in range(nb)]
    asks = [(rng.randint(lo, hi), nb + j) for j in range(ns)]
    return bids, asks


CASES = [(Q, Fraction(1, 2)) for Q in (None, 0, 1, 2, 3)]
CASES += [(None, k) for k in (Fraction(0), Fraction(1), Fraction(1, 3))]


@pytest.mark.parametrize("Q,k", CASES)
def test_clear_call_matches_brute_force(Q, k):
    for seed in range(400):
        rng = random.Random(seed)
        bids, asks = random_book(rng, rng.randint(0, 6), rng.randint(0, 6))
        for pp in ("breakeven", "cleared"):
            got = clear_call(bids, asks, Q=Q, k=k, price_pair=pp)
            ms, m, price, bo, so = ref_clear(bids, asks, Q, k, pp)
            assert got.m_star == ms                                  # prefix count
            assert got.cleared == m <= (ms if Q is None else Q)      # Q truncation
            assert got.price == price                                # k-price on the marginal pair
            assert set(got.buyers) == bo and set(got.sellers) == so  # owner allocation (population-order ties)
            assert len(got.buyers) == len(got.sellers) == m


def test_owned_profits_sum_to_aggregate_and_price_in_every_spread():
    for seed in range(500):
        rng = random.Random(seed)
        nb, ns = rng.randint(1, 7), rng.randint(1, 7)
        values = [rng.randint(1, 12) for _ in range(nb)]
        costs = [rng.randint(1, 12) for _ in range(ns)]
        # ZI-C-style admissible quotes: bid <= value, ask >= cost.
        bids = [(rng.randint(1, values[i]), i) for i in range(nb)]
        asks = [(rng.randint(costs[j], 12), nb + j) for j in range(ns)]
        Q = rng.choice([None, 1, 2, 3])
        res = clear_call(bids, asks, Q=Q)
        val = {i: values[i] for i in range(nb)}
        cost = {nb + j: costs[j] for j in range(ns)}
        profits = {o: 0 for o in list(val) + list(cost)}
        for o in res.buyers:
            profits[o] = val[o] - res.price
        for o in res.sellers:
            profits[o] = res.price - cost[o]
        # Aggregate call profits (Lean callProfits): per cleared sorted pair, (value_b - p) + (p - cost_s).
        aggregate = sum(val[b] - cost[s] for b, s in zip(res.buyers, res.sellers))
        assert sum(profits.values()) == aggregate                   # mirrors ownedProfits_sum_eq_callProfits
        assert all(p >= 0 for p in profits.values())                # admissible quotes: no cleared trader loses
        for b, a in res.pairs:
            assert a <= res.price <= b                              # uniform_price_in_every_spread
        uncleared = set(profits) - set(res.buyers) - set(res.sellers)
        assert all(profits[o] == 0 for o in uncleared)


def test_tie_break_is_population_order():
    res = clear_call([(10, 3), (10, 1), (10, 2)], [(5, 7), (5, 4)], Q=None)
    assert res.m_star == 2 and res.buyers == (1, 2) and res.sellers == (4, 7)
    assert res.price == Fraction(15, 2)


def test_truncation_breakeven_vs_cleared_price():
    bids = [(10, 0), (9, 1), (8, 2)]
    asks = [(1, 3), (2, 4), (3, 5)]
    lean = clear_call(bids, asks, Q=1)
    alt = clear_call(bids, asks, Q=1, price_pair="cleared")
    assert lean.m_star == 3 and lean.cleared == 1
    assert lean.price == Fraction(8 + 3, 2) and alt.price == Fraction(10 + 1, 2)


# ---------------------------------------------------------------------------------------------
# Model-level call institution
# ---------------------------------------------------------------------------------------------
VALUES = [110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12]
COSTS = [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108]


@pytest.mark.parametrize("strategy,Q", [("ZI-C", None), ("ZI-C", 5), ("ZI-U", None), ("TAKE", None)])
def test_model_call_pays_exactly_the_cleared_owners(strategy, Q):
    m = CDAMarketModel((VALUES, COSTS), institution="call", strategies=strategy, seed=9, c_min=10, v_max=110,
                       grid_low=10, grid_step=5, Q=Q)
    for _ in range(10):
        m.run_period()
        res = m.last_call
        cleared = set(res.buyers) | set(res.sellers)
        for idx, a in enumerate(m.agents):
            if idx in cleared:
                expect = (a.valuation - res.price) if a.role == "buyer" else (res.price - a.valuation)
                assert a.surplus == expect and not a.active
            else:
                assert a.surplus == 0 and a.active
        gains = sum(m.agents[b].valuation - m.agents[s].valuation for b, s in zip(res.buyers, res.sellers))
        assert m.period_records[-1]["gains"] == gains
        if Q is not None:
            assert res.cleared <= Q
    assert m.efficiency() is not None and m.efficiency() <= 1.0


def test_model_call_is_seed_reproducible():
    def run(seed):
        m = CDAMarketModel((VALUES, COSTS), institution="call", seed=seed, c_min=10, v_max=110)
        m.run(5)
        return [r["prices"] for r in m.period_records]

    assert run(3) == run(3) and run(3) != run(4)
