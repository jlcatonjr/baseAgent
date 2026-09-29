"""P4 strategies: ZIP margin direction, GD belief monotonicity, TAKE, menus."""
from __future__ import annotations

import pathlib
import random
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from models.cda.model import CDAMarketModel
from models.cda.strategies import GD, ZIP, grid_menu

VALUES = [110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12]
COSTS = [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108]


def model(strategies, seed=0, **kw):
    return CDAMarketModel((VALUES, COSTS), institution="kevin_cda", strategies=strategies, seed=seed,
                          c_min=10, v_max=110, grid_low=10, grid_step=5, **kw)


def test_grid_menu_matches_kevin():
    assert grid_menu(10, 103, 10, 5) == list(range(10, 101, 5))
    assert grid_menu(17, 110, 10, 5) == list(range(20, 111, 5))
    assert grid_menu(11, 14, 10, 5) == []


def test_zip_initial_margins_in_range_and_signed():
    m = model("ZIP")
    for t in m.agents:
        s = t.strategy
        assert 0.1 <= s.beta <= 0.5 and 0.0 <= s.gamma <= 0.1
        if t.role == "buyer":
            assert -0.35 <= s.margin <= -0.05
        else:
            assert 0.05 <= s.margin <= 0.35


def test_zip_margin_direction():
    m = model("ZIP", seed=3)
    buyer = m.agents[0]                    # value 110
    seller = m.agents[15]                  # cost 10
    # Seller: a trade at a price at or above its current price raises its price (margin up).
    p0 = seller.strategy.latent(seller)
    seller.strategy.react(seller, True, "bid", p0 + 20.0)
    assert seller.strategy.latent(seller) > p0 and seller.strategy.margin > 0
    # Buyer: a trade at a price at or below its current price lowers its price (margin more negative).
    b0 = buyer.strategy.latent(buyer)
    buyer.strategy.react(buyer, True, "ask", b0 - 20.0)
    assert buyer.strategy.latent(buyer) < b0 and -1.0 <= buyer.strategy.margin < 0
    # Buyer, available: a standing bid above its price makes it raise its price.
    b1 = buyer.strategy.latent(buyer)
    buyer.strategy.react(buyer, False, "bid", b1 + 10.0)
    assert buyer.strategy.latent(buyer) > b1
    # Seller, available: a standing ask below its price makes it lower its price.
    s1 = seller.strategy.latent(seller)
    seller.strategy.react(seller, False, "ask", s1 - 10.0)
    assert seller.strategy.latent(seller) < s1


def test_zip_margins_keep_their_sign_through_a_run():
    m = model("ZIP", seed=5)
    m.run(5)
    for t in m.agents:
        assert (-1.0 <= t.strategy.margin < 0) if t.role == "buyer" else (t.strategy.margin > 0)


def test_zip_posted_price_is_nearest_menu_point_ties_low():
    m = model("ZIP")
    t = m.agents[0]
    t.strategy.margin = (52.5 / t.valuation) - 1.0         # latent 52.5: tie between 50 and 55 -> 50
    assert t.strategy.posted(t) == 50


def _random_window(rng, n):
    W = []
    for _ in range(n):
        W.append(dict(side=rng.choice(["bid", "ask"]), price=rng.randrange(10, 111, 5),
                      status=rng.choice(["accepted", "rejected"]), episode=0))
    return W


@pytest.mark.parametrize("seed", range(25))
def test_gd_belief_monotone_on_grid(seed):
    rng = random.Random(seed)
    W = _random_window(rng, rng.randint(1, 30))
    grid = list(range(10, 111, 5))
    sell = [GD.belief("seller", x, W) for x in grid]
    buy = [GD.belief("buyer", x, W) for x in grid]
    assert all(a >= b - 1e-12 for a, b in zip(sell, sell[1:])), "seller belief must not rise with the ask"
    assert all(a <= b + 1e-12 for a, b in zip(buy, buy[1:])), "buyer belief must not fall with the bid"
    assert all(0.0 <= p <= 1.0 for p in sell + buy)


def test_gd_window_memory_and_resolution():
    g = GD()
    g.msgs = [dict(side="bid", price=50, status="accepted", episode=0),
              dict(side="ask", price=60, status="pending", episode=7),
              dict(side="ask", price=70, status="rejected", episode=6)]
    g.trades_so_far = 11
    assert g.window() == [g.msgs[2]]        # episode 0 too old; pending excluded


def test_gd_cold_start_takes_profitable_cross_else_menu():
    m = model("GD", seed=0)
    buyer, seller = m.agents[0], m.agents[15]            # value 110, cost 10
    assert buyer.decide() in buyer.menu                  # empty window, empty book: a ZI menu draw
    m.market.submit_ask(seller, 60)                      # a profitable standing ask for the buyer
    q = buyer.decide()
    assert q >= 60 and q in buyer.menu


def test_take_takes_strictly_profitable_standing_quote():
    m = model("TAKE", seed=0)
    buyer, seller = m.agents[0], m.agents[15]            # value 110, cost 10
    m.market.submit_ask(seller, 60)
    assert buyer.decide() == 60                          # strictly profitable: take it
    m.market.reset_period()
    m.market.submit_ask(m.agents[29], 110)               # cost 108 asks 110: not strictly profitable (110 < 110 false)
    assert buyer.decide() in buyer.menu
