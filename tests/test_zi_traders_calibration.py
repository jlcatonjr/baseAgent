"""Calibration drills for the ZI-trader market (reconciliation R4 + R2.B(i)).

Turns AgenticCapital's calibration drills (HARNESS_ALIGNMENT.md §5) into pytest checks so the
theory<->code correspondence is enforced on every change. Only the drills that apply to the CURRENT
model — a continuous double auction with NO evolutionary layer — are live here:

  * R2.B(i)  the id(agent)->aid _fills refactor stays deterministic (parity de-risk for the future
             entry/exit build);
  * R4.A     within-period CONSERVATION on the current Market (with a settle guard).

The three drills that need the Axis-2 evolutionary layer (entry/exit/rent/capacity), and the wave-1
single-pair fidelity table (whose kernel-checked counts need the call-auction matching to reproduce),
are scaffolded as skips that name the theorem each will check — they go live when R2.B (and, for
fidelity, the call-auction pole) is built. See
Projects/LLMAgentStrategies/docs/reconciliation/{METAPLAN,R4-calibration-ci-report}.md.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from models.zi_traders import ZIMarketModel, run_simulation


# --- R2.B(i): the aid-keyed _fills refactor is deterministic (parity de-risk) ---------------------
def test_fills_keyed_by_aid_not_object_id():
    """_fills must be keyed by the stable integer aid, so a future spawned agent cannot collide with a
    GC'd agent's fill (id() recycling). Structural guard for the refactor."""
    m = ZIMarketModel(seed=0)
    m.run_period()
    # every recorded fill key is an aid present in the population, never a Python id()
    live_aids = {a.aid for a in m.agents}
    assert m.market._fills, "expected some fills after a trading period"
    assert set(m.market._fills).issubset(live_aids), "fills must be keyed by agent.aid"


def test_aid_refactor_preserves_determinism_and_efficiency():
    """The refactor must not change any observable output (parity): same seed -> identical trades, and
    the Gode-Sunder efficiency result still holds."""
    a = run_simulation(seed=0, periods=25)
    b = run_simulation(seed=0, periods=25)
    assert a["period_prices"] == b["period_prices"]
    assert a["efficiency"] == b["efficiency"]
    assert a["efficiency"] > 0.9


# --- R4.A: within-period conservation (with settle guard, adversarial F8) --------------------------
def _filled(model):
    return {a: model.market.fill_for(a) for a in model.agents if model.market.fill_for(a) is not None}


def test_within_period_conservation():
    """Conservation on the current CDA: each trade fills exactly one buyer and one seller at one price,
    so realized surplus = sum(matched buyer value) - sum(matched seller cost), and buyer/seller fill
    prices each sum to the transaction total. Computed from the Market's own fill record."""
    m = ZIMarketModel(seed=0)
    trades = m.run_period()
    filled = _filled(m)
    buyers = [a for a in filled if a.role == "buyer"]
    sellers = [a for a in filled if a.role == "seller"]

    # structural conservation: one buyer + one seller filled per trade
    assert len(buyers) == len(sellers) == len(trades), (len(buyers), len(sellers), len(trades))

    # price conservation: buyer fills and seller fills each total the transaction sum (same price/trade)
    assert sum(filled[b] for b in buyers) == sum(filled[s] for s in sellers) == sum(trades)

    # surplus conservation, computed from fills, independent of agent settle timing
    surplus_from_fills = (sum(b.valuation - filled[b] for b in buyers)
                          + sum(filled[s] - s.valuation for s in sellers))
    assert surplus_from_fills == sum(b.valuation for b in buyers) - sum(s.valuation for s in sellers)
    assert surplus_from_fills >= 0  # no-loss budget rule => nonnegative realized surplus


def test_settle_guard_every_fill_is_settled():
    """F8 settle guard: a passively-filled agent settles only on a LATER step via my_fill. After a
    quiescence-terminated period every filled agent must have settled, and its self-computed surplus
    must equal the fill-implied surplus — otherwise the agent-level accounting silently disagrees with
    the market's fill record."""
    m = ZIMarketModel(seed=0)
    m.run_period()
    filled = _filled(m)
    for a, price in filled.items():
        assert a.active is False, f"filled agent {a.aid} never settled (F8 straggler)"
        expected = (a.valuation - price) if a.role == "buyer" else (price - a.valuation)
        assert a.surplus == expected, (a.aid, a.role, a.surplus, expected)
    # agent-level total must match the model's realized-surplus accounting
    assert sum(a.surplus for a in m.agents) == sum(
        (a.valuation - p) if a.role == "buyer" else (p - a.valuation) for a, p in filled.items())


# --- Axis-2 / call-auction drills: gated on R2.B (evolutionary layer) / R2.C (call auction) --------
_AXIS2 = "gated on R2.B — the evolutionary layer (entry/exit/rent/capacity) is not built yet"
_CALL = "gated on R2.C — the concrete call-auction pole is not built yet"


@pytest.mark.skip(reason=_AXIS2)
def test_extinction_drill():
    """AgenticCapital `extinction`: with c > Q*(vMax-cMin), population reaches zero within
    W0/(c - Smax) + 1 rounds, permanently. Assert against the computed bound once R2.B exists."""


@pytest.mark.skip(reason=_AXIS2)
def test_conservation_with_exit_drill():
    """Full conservation incl. rent c and exit write-offs: total wealth changes by exactly
    realized surplus - n*c per round (R2.B(v) pins the exit-accounting rule so this is a determinate
    bound, not the 'up to one rent tick' fudge)."""


@pytest.mark.skip(reason=_AXIS2)
def test_carrying_capacity_ceiling_drill():
    """AgenticCapital `carrying_capacity`: long-run average population <= 2*Q*(vMax-cMin)/c. Assert the
    multi-seed average sits at/below the COMPUTED closed-form bound (not a magic number)."""


@pytest.mark.skip(reason=_CALL)
def test_wave1_fidelity_tables_drill():
    """AgenticCapital wave-1 single-pair fidelity: reproduce the kernel-checked trade counts
    (10/16, 0/16, 10/16, 3/16 at n=3) on the two canonical environments at fixed seeds."""


if __name__ == "__main__":
    test_fills_keyed_by_aid_not_object_id()
    test_aid_refactor_preserves_determinism_and_efficiency()
    test_within_period_conservation()
    test_settle_guard_every_fill_is_settled()
    print("zi_traders calibration: 4 live tests PASS; 4 Axis-2/call-auction drills scaffolded (skip)")
