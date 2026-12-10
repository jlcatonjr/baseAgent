"""Validation tests for the Zero-Intelligence Traders model (Gode & Sunder 1993).

Asserts the classic result: despite ZERO intelligence (random prices under a no-loss budget
constraint), the continuous double auction yields (a) HIGH allocative efficiency and (b) transaction
prices that converge toward the competitive-equilibrium price. Also checks POLA endowment structure
and determinism. Run: python3 tests/test_zi_traders.py
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import CapabilityError
from models.zi_traders import MarketHandle, ZIMarketModel, ZITrader, run_simulation


def test_pola_endowment_is_market_handle_and_rng_only():
    """Each trader is endowed with ONLY {market, rng}; it cannot reach the model or the book."""
    m = ZIMarketModel(seed=0)
    t = m.agents[0]
    assert t.endowment.names() == ("market", "rng"), t.endowment.names()
    assert isinstance(t.cap("market"), MarketHandle)
    # POLA-by-name: capabilities the trader was NOT granted are unreachable, not merely denied.
    for forbidden in ("model", "book", "order_book", "traders"):
        try:
            t.cap(forbidden)
            assert False, f"reached un-endowed capability {forbidden!r}"
        except CapabilityError:
            pass


def test_market_handle_hides_private_valuations():
    """The market never learns any trader's private value/cost; the handle exposes only prices."""
    m = ZIMarketModel(seed=0)
    handle = m.agents[0].cap("market")
    # The handle's surface is post/observe/ceiling/my_fill — no accessor for any valuation exists.
    surface = {n for n in dir(handle) if not n.startswith("_")}
    assert surface == {"post_bid", "post_ask", "best_bid", "best_ask", "ceiling", "my_fill"}, surface
    # The market's own recorded state carries prices + fills, never a value/cost field.
    assert not hasattr(m.market, "values") and not hasattr(m.market, "costs")


def test_allocative_efficiency_is_high():
    """Gode-Sunder (a): ZI-C efficiency is high (> 0.9) despite zero intelligence."""
    r = run_simulation(seed=0, periods=25)
    assert r["efficiency"] > 0.9, f"efficiency {r['efficiency']:.4f} not > 0.9"
    assert r["efficiency"] <= 1.0 + 1e-9, "efficiency cannot exceed the maximum surplus"


def test_prices_converge_to_competitive_equilibrium():
    """Gode-Sunder (b): transaction prices sit near the CE price (mean + last period)."""
    r = run_simulation(seed=0, periods=25)
    ce = r["ce_price"]
    # Mean transaction price across all periods is within a modest band of CE (105).
    assert abs(r["mean_price_all"] - ce) <= 15, (r["mean_price_all"], ce)
    # The final period's mean is likewise near CE — convergence, not drift.
    assert abs(r["mean_price_last_period"] - ce) <= 20, (r["mean_price_last_period"], ce)


def test_deterministic_for_fixed_seed():
    """Same seed -> identical transaction trajectory (reproducibility via per-agent RNG streams)."""
    a = run_simulation(seed=0, periods=25)
    b = run_simulation(seed=0, periods=25)
    assert a["period_prices"] == b["period_prices"], "same seed must reproduce trades exactly"
    assert a["efficiency"] == b["efficiency"]


if __name__ == "__main__":
    test_pola_endowment_is_market_handle_and_rng_only()
    test_market_handle_hides_private_valuations()
    test_allocative_efficiency_is_high()
    test_prices_converge_to_competitive_equilibrium()
    test_deterministic_for_fixed_seed()
    r = run_simulation(seed=0, periods=25)
    print("zi_traders: 5/5 tests PASS")
    print(f"  ALLOCATIVE EFFICIENCY = {r['efficiency']:.4f}  "
          f"(realized {r['realized_surplus']} / max {r['max_possible_surplus']})")
    print(f"  CE price = {r['ce_price']:.1f}  |  mean(all) = {r['mean_price_all']:.2f}  "
          f"|  mean(last period) = {r['mean_price_last_period']:.2f}")
    print(f"  mean trades/period = {r['trades_per_period_mean']:.2f}  (CE quantity = {r['ce_quantity']})")
