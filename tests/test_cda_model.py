"""P4 model core: golden identity with ZIMarketModel, quote lifecycle, POLA endowments, hook, trace, seeds."""
from __future__ import annotations

import dataclasses
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import CapabilityError
from models.cda.capabilities import ShoutFeed
from models.cda.market import OUTCOMES, ShoutEvent
from models.cda.model import CDAMarketModel
from models.zi_traders import MarketHandle, ZIMarketModel, ZITrader, make_schedule

# Kevin's symmetric world (config/experiment1_v8.json), used for the kevin_cda tests.
SYM = dict(values=[110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
           costs=[10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108])


def kevin(strategies="ZI-C", seed=1, Q=None, **kw):
    return CDAMarketModel((SYM["values"], SYM["costs"]), institution="kevin_cda", strategies=strategies,
                          seed=seed, c_min=10, v_max=110, grid_low=10, grid_step=5, Q=Q, **kw)


@pytest.mark.parametrize("seed", [0, 1, 7, 42, 2026])
def test_golden_harness_matches_zimarketmodel_byte_for_byte(seed):
    ref = ZIMarketModel(seed=seed)
    ours = CDAMarketModel(make_schedule(), institution="harness", strategies="ZI-C", seed=seed)
    a = [ref.run_period() for _ in range(25)]
    b = [ours.run_period() for _ in range(25)]
    assert json.dumps(a).encode() == json.dumps(b).encode()
    assert [x.surplus for x in ref.agents] == [x.surplus for x in ours.agents]
    assert ref.ticks == ours.ticks
    assert all(type(t) is ZITrader for t in ours.agents)


def test_trade_log_matches_transactions_and_lifecycle_is_consistent():
    m = kevin("ZI-C", seed=3)
    m.run(5)
    mk = m.market
    assert [t["price"] for t in mk.trades] == [p for r in m.period_records for p in r["prices"]]
    statuses = {q["status"] for q in mk.quotes}
    assert statuses <= {"crossed", "taken", "cleared", "displaced", "standing", "ignored", "expired"}
    assert "standing" not in statuses                       # every standing quote was resolved or expired
    assert sum(q["status"] == "crossed" for q in mk.quotes) == len(mk.trades)
    for t in mk.trades:
        assert mk.quotes[t["crossing_qid"]]["status"] == "crossed"
        assert mk.quotes[t["standing_qid"]]["status"] == "taken"


def test_public_events_carry_no_identity_or_valuation():
    fields = {f.name for f in dataclasses.fields(ShoutEvent)}
    assert fields == {"seq", "period", "turn", "kind", "qid", "side", "price", "outcome", "trade_price"}
    m = kevin("GD", seed=2)
    m.run(2)
    assert m.market.events and all(ev.outcome in OUTCOMES for ev in m.market.events)
    assert all(ev.kind in ("shout", "resolve") for ev in m.market.events)


def test_endowments_are_minimal():
    m = kevin(["ZI-C"] * 15 + ["ZIP"] * 15, seed=0)
    for t in m.agents:
        want = ("market", "rng") if t.strategy.name == "ZI-C" else ("feed", "market", "rng")
        assert t.endowment.names() == want
        assert isinstance(t.cap("market"), MarketHandle)
        for forbidden in ("model", "book", "quotes", "trades"):
            with pytest.raises(CapabilityError):
                t.cap(forbidden)
    zip_trader = m.agents[-1]
    assert isinstance(zip_trader.cap("feed"), ShoutFeed)
    with pytest.raises(RuntimeError):
        zip_trader.cap("feed").subscribe(lambda ev: None)     # one listener per grant


def test_institution_validation():
    with pytest.raises(NotImplementedError):
        CDAMarketModel(institution="posted_offer")
    with pytest.raises(ValueError):
        CDAMarketModel(institution="nope")
    with pytest.raises(ValueError):
        CDAMarketModel(institution="call", strategies="ZIP")
    with pytest.raises(ValueError):
        CDAMarketModel(strategies=["ZI-C"] * 3)


@pytest.mark.parametrize("strategy", ["ZI-C", "ZI-U", "TAKE", "ZIP", "GD"])
def test_seed_reproducibility(strategy):
    def quotes(seed):
        m = kevin(strategy, seed=seed)
        m.run(3)
        return [(q["aid"], q["price"], q["status"]) for q in m.market.quotes]

    assert quotes(11) == quotes(11)
    assert quotes(11) != quotes(12)


@pytest.mark.parametrize("strategy", ["ZI-C", "TAKE", "ZIP", "GD"])
def test_no_loss_for_constrained_strategies(strategy):
    for seed in range(5):
        m = kevin(strategy, seed=seed)
        m.run(5)
        vals = {a.aid: a.valuation for a in m.agents}
        for q in m.market.quotes:
            v = vals[q["aid"]]
            assert (q["price"] <= v) if q["side"] == "bid" else (q["price"] >= v)
        for t in m.market.trades:
            assert vals[t["seller"]] <= t["price"] <= vals[t["buyer"]]


def test_zi_u_quotes_span_the_band():
    m = kevin("ZI-U", seed=0)
    m.run(5)
    prices = {q["price"] for q in m.market.quotes}
    assert min(prices) >= 10 and max(prices) <= 110
    vals = {a.aid: a.valuation for a in m.agents}
    assert any((q["side"] == "bid" and q["price"] > vals[q["aid"]]) or
               (q["side"] == "ask" and q["price"] < vals[q["aid"]]) for q in m.market.quotes)


def test_capacity_stop():
    m = kevin("ZI-C", seed=4, Q=5)
    m.run(5)
    for r in m.period_records:
        assert r["trades"] <= 5
        if r["trades"] == 5:
            assert r["stop"] == "capacity"


def test_trace_is_baseagent_trace_v1_with_information_metadata():
    m = kevin("ZIP", seed=0)
    m.run(3)
    doc = m.trace().to_dict()
    assert doc["schema"] == "baseagent-trace/v1"
    assert doc["metadata"]["information"] == "none"
    assert doc["metadata"]["institution"] == "kevin_cda"
    assert len(doc["frames"]) == 3 and "efficiency" in doc["series"]
    assert sum(1 for e in doc["events"] if e["kind"] == "trade") == sum(r["trades"] for r in m.period_records)
    json.dumps(doc)


def test_shoutfeed_recent_returns_public_events_oldest_first():
    m = kevin("ZIP", seed=0)
    feed = m.agents[0].cap("feed")
    assert feed.recent() == ()
    m.run(1)
    allev = feed.recent()
    assert allev == tuple(m.market.events) and len(allev) > 3
    assert feed.recent(3) == allev[-3:]
    assert feed.recent(0) == ()
    assert [e.seq for e in allev] == list(range(len(allev)))


def test_late_bookings_recorded_per_period():
    m = kevin("ZI-C", seed=3)
    m.run(5)
    assert sum(r["late_bookings"] for r in m.period_records) == m.late_bookings
    assert m.last_call is None


@pytest.mark.parametrize("k", ["1/2", "1/3"])
def test_call_market_records_and_trace_round_trip_json(k):
    from fractions import Fraction
    m = CDAMarketModel((SYM["values"], SYM["costs"]), institution="call", seed=2, c_min=10, v_max=110,
                       k=Fraction(k))
    m.run(4)
    assert m.last_call is not None and isinstance(m.last_call.price, Fraction)
    for doc in (m.period_records, m.trace().to_dict()):
        assert json.loads(json.dumps(doc)) == doc
    for r in m.period_records:
        assert all(type(p) in (int, float) for p in r["prices"]) and type(r["gains"]) in (int, float)


# ---------------------------------------------------------------------------------------------
# Information hook contract (independent of whichever information.py is installed: P4 stub or P3)
# ---------------------------------------------------------------------------------------------
class _Probe:
    """A stand-in capability a recorder mint grants."""


def _recorder(monkeypatch, grant):
    import models.cda.information as info
    calls = []

    def mint(model, trader, treatment):
        calls.append((model, trader, treatment, model.rng.getstate(), trader.cap("rng")._rng.getstate()))
        return grant(trader)

    monkeypatch.setattr(info, "mint", mint)
    return calls


@pytest.mark.parametrize("treatment", ["none", "private", "complete:aggregate", "complete:named", "anything-else"])
def test_hook_called_once_per_trader_with_treatment_verbatim(monkeypatch, treatment):
    calls = _recorder(monkeypatch, lambda trader: {"probe": _Probe()})
    m = kevin(["ZI-C"] * 15 + ["ZIP"] * 15, seed=5, information=treatment)
    assert [c[1] for c in calls] == m.agents                       # once per trader, construction order
    assert all(c[0] is m and c[2] == treatment for c in calls)      # (model, trader, treatment), string unchanged
    for t in m.agents:
        assert isinstance(t.cap("probe"), _Probe)                   # whatever mint returns is attached
    m.run(1)
    assert m.trace().to_dict()["metadata"]["information"] == treatment


def test_hook_attaches_nothing_extra_when_mint_returns_empty(monkeypatch):
    _recorder(monkeypatch, lambda trader: {})
    m = kevin("ZIP", seed=5, information="none")
    assert all(t.endowment.names() == ("feed", "market", "rng") for t in m.agents)


def test_hook_makes_no_random_draws(monkeypatch):
    """Granting (or not granting) through the hook leaves every RNG stream untouched: outcomes are identical."""
    def outcome(grant):
        calls = _recorder(monkeypatch, grant)
        m = kevin(["ZIP"] * 15 + ["GD"] * 15, seed=8, information="private")
        import random
        for model, trader, _, mstate, tstate in calls:          # no draw precedes the hook at construction
            assert mstate == random.Random(8).getstate()
            assert tstate == model.rng_substream(trader.aid)._rng.getstate()
        m.run(3)
        return [(q["aid"], q["price"], q["status"]) for q in m.market.quotes], m.rng.getstate()

    assert outcome(lambda t: {}) == outcome(lambda t: {"probe": _Probe()})
