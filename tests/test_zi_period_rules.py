"""The ZI market's opt-in period rules and LLM-membership stream (since 1.2).

`period_rules="booked"`: the quiet stop counts tradeless ticks whatever the book, and every outstanding fill is booked
at the end of the period (KF-06; E-SCH-05, E-SCH-07). `llm_membership="substream"`: a fractional `llm_agents` draws
each trader's membership from its own `("llm", aid)` substream, leaving the model stream untouched. Defaults
unchanged (the default goldens live in tests/test_cda_model.py and are not edited). Zero spend: stub backends only.
"""
import json

import pytest

import baseagent.markets.cda.model as cda_model
from baseagent.markets.cda.model import CDAMarketModel
from baseagent.markets.zi_traders import LLMTrader, ZIMarketModel, make_schedule


class Stub:
    def answer(self, prompt):
        return "50"


def _zi_periods(m, n, max_ticks=200):
    out = []
    for _ in range(n):
        t0, l0 = m.ticks, m.late_bookings
        prices = m.run_period(max_ticks=max_ticks)
        out.append(dict(prices=prices, gains=sum(a.surplus for a in m.agents), ticks=m.ticks - t0,
                        late=m.late_bookings - l0))
    return out


# -- period_rules ------------------------------------------------------------------------------------------------
def test_late_fill_is_lost_by_default_and_booked_under_booked():
    """The deterministic reproduction: seed 0, a 3-tick period. Buyer aid 6 (value 140) is filled at 124 after its
    last step; the default rules never book it (684 of 700), the booked rules do."""
    m = ZIMarketModel(seed=0)
    m.run_period(max_ticks=3)
    implied = sum(abs(a.valuation - m.market.fill_for(a)) for a in m.agents if m.market.fill_for(a) is not None)
    assert implied == 700 and sum(a.surplus for a in m.agents) == 684
    assert m.agents[6].active and m.market.fill_for(m.agents[6]) == 124

    b = ZIMarketModel(seed=0, period_rules="booked")
    b.run_period(max_ticks=3)
    assert sum(a.surplus for a in b.agents) == 700 and b.late_bookings >= 1
    assert not b.agents[6].active and b.agents[6].surplus == 16


def test_default_rules_run_to_the_cap_and_booked_stops_quiet():
    for seed in range(3):
        d, b = ZIMarketModel(seed=seed), ZIMarketModel(seed=seed, period_rules="booked")
        assert all(r["ticks"] == 200 for r in _zi_periods(d, 3))
        assert all(8 <= r["ticks"] < 200 for r in _zi_periods(b, 3))


@pytest.mark.parametrize("seed", [0, 1, 7, 42, 2026])
def test_golden_booked_harness_matches_zimarketmodel(seed):
    """`CDAMarketModel(institution="harness", period_rules="booked")` runs `ZIMarketModel(period_rules="booked")` step
    for step: prices, per-period surplus sums, stop reasons, ticks and late bookings."""
    ref = _zi_periods(ZIMarketModel(seed=seed, period_rules="booked"), 25)
    ours = CDAMarketModel(make_schedule(), institution="harness", strategies="ZI-C", seed=seed, period_rules="booked")
    recs = ours.run(25)
    assert json.dumps([r["prices"] for r in ref]) == json.dumps([r["prices"] for r in recs])
    assert [r["gains"] for r in ref] == [r["gains"] for r in recs]
    assert [r["ticks"] for r in ref] == [r["ticks"] for r in recs]
    assert [r["late"] for r in ref] == [r["late_bookings"] for r in recs]
    assert all(r["ticks"] < 200 for r in ref)                # independent: every booked period here ends quiet
    assert [r["stop"] for r in recs] == ["quiet"] * 25


def test_harness_books_a_cdatrader_late_fill_through_settle(monkeypatch):
    """Under the harness a non-ZI-C strategy builds a CDATrader; its late fill is booked through strategies.settle."""
    calls = []
    real = cda_model.settle
    monkeypatch.setattr(cda_model, "settle", lambda a, f: (calls.append(type(a).__name__), real(a, f)))
    late = 0
    for seed in range(10):
        m = CDAMarketModel(institution="harness", strategies="ZIP", seed=seed, max_ticks=3, period_rules="booked")
        m.run(3)
        late += m.late_bookings
        for a in m.agents:                                   # every fill booked by the end of the last period
            assert m.market.fill_for(a) is None or not a.active
    assert late > 0 and set(calls) == {"CDATrader"} and len(calls) == late


def test_period_rules_is_harness_only_and_validated():
    for inst in ("kevin_cda", "call"):
        with pytest.raises(ValueError, match="harness"):
            CDAMarketModel(institution=inst, period_rules="booked")
    with pytest.raises(ValueError):
        CDAMarketModel(period_rules="quiet")
    with pytest.raises(ValueError):
        ZIMarketModel(period_rules="booked_at_end")
    with pytest.raises(ValueError):
        ZIMarketModel(llm_membership="sub")


# -- llm_membership ----------------------------------------------------------------------------------------------
def test_substream_membership_leaves_the_plain_run_unchanged():
    """`llm_agents=1e-12` chooses no trader; with "substream" the run is byte-identical to the plain run, with "main"
    the membership draws shift the model stream."""
    plain = _zi_periods(ZIMarketModel(seed=0), 3)
    sub = ZIMarketModel(seed=0, llm_agents=1e-12, backend=Stub(), llm_membership="substream")
    main = ZIMarketModel(seed=0, llm_agents=1e-12, backend=Stub())
    assert not any(isinstance(a, LLMTrader) for a in sub.agents + main.agents)
    assert _zi_periods(sub, 3) == plain
    assert _zi_periods(main, 3) != plain
    c_plain = CDAMarketModel(seed=0).run(3)
    c_sub = CDAMarketModel(seed=0, llm_agents=1e-12, backend=Stub(), llm_membership="substream").run(3)
    assert [r["prices"] for r in c_plain] == [r["prices"] for r in c_sub]


def test_substream_membership_draws_nothing_from_the_model_stream():
    base = ZIMarketModel(seed=3).rng.getstate()
    for share in (0, False, 0.3, 0.7, 1, True):
        m = ZIMarketModel(seed=3, llm_agents=share, backend=Stub(), llm_membership="substream")
        assert m.rng.getstate() == base
    for share in (0, 1, True):                                # shares 0/1 draw nothing under "main" either
        assert ZIMarketModel(seed=3, llm_agents=share, backend=Stub()).rng.getstate() == base
    assert ZIMarketModel(seed=3, llm_agents=0.3, backend=Stub()).rng.getstate() != base


@pytest.mark.parametrize("seed", [0, 1, 2, 3, 4])
def test_substream_membership_is_nested_across_shares(seed):
    def chosen(cls, share, **kw):
        m = cls(seed=seed, llm_agents=share, backend=Stub(), llm_membership="substream", **kw)
        return {a.aid for a in m.agents if isinstance(a, LLMTrader)}
    for cls in (ZIMarketModel, CDAMarketModel):
        low, high = chosen(cls, 0.3), chosen(cls, 0.7)
        assert low <= high
    assert chosen(ZIMarketModel, 0.5) == chosen(CDAMarketModel, 0.5)   # one membership per (seed, aid)


def test_shares_compare_smoke():
    """Weak by design (RandomActivation shuffles every agent whatever its class, so the share is not isolated in the
    activation order): both runs complete, decide through the LLM tier, and start from the same model stream."""
    a = ZIMarketModel(seed=0, llm_agents=0.3, backend=Stub(), llm_membership="substream")
    b = ZIMarketModel(seed=0, llm_agents=0.7, backend=Stub(), llm_membership="substream")
    assert a.rng.getstate() == b.rng.getstate()
    for m in (a, b):
        m.run_period()
        m.assert_llm_ran()


def test_trace_frames_carry_stop_ticks_and_late_bookings():
    from baseagent.markets.cda.model import STOP_CODES
    for kw in ({}, {"period_rules": "booked"}):
        m = CDAMarketModel(seed=0, max_ticks=3, **kw)
        recs = m.run(3)
        doc = m.trace().to_dict()
        assert doc["metadata"]["stop_codes"] == STOP_CODES
        for f, r in zip(doc["frames"], recs):
            s = f["scalars"]
            assert (s["stop"], s["ticks"], s["late_bookings"]) == (STOP_CODES[r["stop"]], r["ticks"],
                                                                   r["late_bookings"])
    k = CDAMarketModel(institution="kevin_cda", seed=0)
    k.run(2)
    assert all(f["scalars"]["stop"] in STOP_CODES.values() for f in k.trace().to_dict()["frames"])


# -- the trace declares the rules ---------------------------------------------------------------------------------
def test_metadata_records_the_rules():
    md = CDAMarketModel(seed=0).metadata()
    assert (md["period_rules"], md["llm_membership"], md["llm_on_unusable"]) == (None, "main", "default")
    assert (md["quiescence"], md["max_ticks"], md["turns"]) == (8, 200, 20)
    md = CDAMarketModel(seed=0, period_rules="booked", llm_membership="substream", llm_agents=0.5, backend=Stub(),
                        llm_on_unusable="no_quote").trace().to_dict()["metadata"]
    assert (md["period_rules"], md["llm_membership"], md["llm_on_unusable"]) == ("booked", "substream", "no_quote")
    z = ZIMarketModel(seed=0)
    assert (z.period_rules, z.llm_membership, z.llm_on_unusable, z.late_bookings) == (None, "main", "default", 0)
