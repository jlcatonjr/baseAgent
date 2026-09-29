"""P3 — Hayek information treatments as capability grants (`models/cda/information.py`).

Treatment grammar, placebo (no perturbation), manipulation check (scripted backend), authority surface, history
retention, golden prompt fragments, the silent-null-treatment guard, and end-to-end runs of `InformedLLMTrader`
inside `CDAMarketModel`'s LLM tier. Zero spend: every backend is a scripted stub.

Honest ceiling: Python confinement is discipline, not a runtime boundary (`baseagent/capability.py`). The
authority-surface test checks what the views' PUBLIC methods return; the market and schedule stay reachable
through private attributes, and a real boundary is the WASM or SES tier.
"""
import dataclasses
import inspect
import re

import pytest

from augment.manager import CapabilityManager
from baseagent import Endowment
from models.cda import information as info
from models.cda.information import (MAX_SHOUTS, MAX_TRADES, TREATMENT_STRINGS, HistoryView, InformedLLMTrader,
                                    OwnQuoteView, OwnValuationView, ScheduleView, ShoutView, mint,
                                    parse_treatment, render_information)
from models.cda.market import ObservedMarket, ShoutEvent
from models.cda.model import CDAMarketModel
from models.zi_traders import LLMTrader, MarketHandle

SMITH = ("none", "private", "complete:aggregate", "complete:named")


class ScriptedBackend:
    """Records every prompt; answers a fixed integer."""

    def __init__(self, answer="50"):
        self.answer_text = answer
        self.prompts = []

    def answer(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.answer_text


def _informed(model, treatment, *, role="buyer", valuation=150, aid=10_000, backend=None):
    """A single InformedLLMTrader over `model`'s market, endowed as `CDAMarketModel._make_trader` would endow it
    (market handle, RNG substream, mediated model handle, then `mint`), but NOT added to the model, so a unit test
    can call `_choose_price` once against a market with known history."""
    backend = backend or ScriptedBackend()
    t = InformedLLMTrader(aid=aid, role=role, valuation=valuation)
    t.endowment = Endowment(market=MarketHandle(model.market, t), rng=model.rng_substream(aid),
                            model=CapabilityManager(backend).grant(aid))
    extra = mint(model, t, treatment)
    if extra:
        t.endowment = t.endowment.augmented(**extra)
    return t, backend


class _T:
    def __init__(self, aid, role, valuation=0):
        self.aid, self.role, self.valuation = aid, role, valuation


# -- treatment grammar ----------------------------------------------------------------------------
def test_treatment_grammar_is_strict():
    assert TREATMENT_STRINGS == ("none", "private", "complete:aggregate", "complete:named", "private+tierb",
                                 "complete:aggregate+tierb", "complete:named+tierb")
    assert parse_treatment("none") == ("none", None, False)
    assert parse_treatment("private") == ("private", None, False)
    assert parse_treatment("complete:named") == ("complete", "named", False)
    assert parse_treatment("complete:aggregate+tierb") == ("complete", "aggregate", True)
    assert parse_treatment("private+tierb") == ("private", None, True)
    for bad in ("complete", "complete+tierb", "complete:", "complete:curves", "bogus", "private:named",
                "none+tierb", "private+TierB", "private+tierb+tierb", " private", None):
        with pytest.raises(ValueError):
            parse_treatment(bad)
    with pytest.raises(ValueError) as e:
        CDAMarketModel(information="complete")          # no content choice -> error (no default)
    assert "unverified" in str(e.value) and "Smith" not in str(e.value)
    with pytest.raises(ValueError):
        ScheduleView({0: [1]}, {1: [1]}, content=None)
    with pytest.raises(TypeError):
        ScheduleView({0: [1]}, {1: [1]})                 # content is required


_GRANTS = {
    "none": set(),
    "private": {"own_valuation", "history"},
    "complete:aggregate": {"own_valuation", "history", "schedule"},
    "complete:named": {"own_valuation", "history", "schedule"},
}


def test_mint_grants_per_treatment():
    for t in TREATMENT_STRINGS:
        arm, tierb = (t[:-len("+tierb")], True) if t.endswith("+tierb") else (t, False)
        names = _GRANTS[arm] | ({"shouts", "own_quote"} if tierb else set())
        m = CDAMarketModel(information=t, seed=1)
        for a in m.agents:
            assert set(a.endowment.names()) - {"market", "rng", "feed"} == names, t
        assert m.metadata()["information"] == t           # the trace records the treatment verbatim
        if "complete" in t:
            assert m.agents[0].cap("schedule").content == arm.split(":")[1]
            assert m.agents[0].cap("own_valuation").trader_id() == (0 if arm == "complete:named" else None)


# -- the silent-null-treatment guard -----------------------------------------------------------------------
@pytest.mark.parametrize("treatment", [t for t in TREATMENT_STRINGS if t != "none"])
def test_plain_llm_trader_with_a_treatment_raises(treatment):
    with pytest.raises(TypeError, match="InformedLLMTrader"):
        CDAMarketModel(information=treatment, llm_agents=True, backend=ScriptedBackend())   # default LLMTrader
    plain = LLMTrader(aid=0, role="buyer", valuation=100)
    with pytest.raises(TypeError):
        mint(CDAMarketModel(seed=0), plain, treatment)


def test_plain_llm_trader_under_none_is_fine():
    m = CDAMarketModel(information="none", llm_agents=True, backend=ScriptedBackend())
    assert all(type(a) is LLMTrader for a in m.agents)


# -- placebo / no perturbation ----------------------------------------------------------------------
@pytest.mark.parametrize("institution", ["harness", "kevin_cda"])
def test_placebo_zic_outcomes_identical_across_treatments(institution):
    runs = []
    for t in TREATMENT_STRINGS:
        m = CDAMarketModel(information=t, institution=institution, seed=7)
        m.run(4)
        runs.append(([dict(r) for r in m.period_records], dict(m.wealth), list(m.market.events)))
    assert all(r == runs[0] for r in runs[1:])


def test_placebo_with_learners():
    runs = []
    for t in TREATMENT_STRINGS:
        m = CDAMarketModel(information=t, institution="kevin_cda", strategies="ZIP", seed=3)
        m.run(3)
        runs.append([dict(r) for r in m.period_records])
    assert all(r == runs[0] for r in runs[1:])


# -- history retention --------------------------------------------------------------------------------
def test_history_retained_across_periods_and_matches_trades():
    m = CDAMarketModel(information="private+tierb", seed=5)
    h = m.agents[0].cap("history")
    m.run(1)
    h.recent_trades()                                   # scan part of the log, then continue (incremental cache)
    m.run(2)
    by = h.trades_by_period()
    assert list(by) == [r["period"] for r in m.period_records if r["prices"]]
    for r in m.period_records:
        assert by.get(r["period"], ()) == tuple(r["prices"])
    assert h.trades_this_period() == tuple(m.period_records[-1]["prices"])
    assert [p for _, p in h.recent_trades()] == [tr["price"] for tr in m.market.trades]
    assert h.recent_trades(2) == h.recent_trades()[-2:]
    assert h.recent_trades(0) == ()
    fresh = HistoryView(info.ShoutFeed(m.market), m.market)
    assert fresh.recent_trades() == h.recent_trades()   # the cache agrees with a one-shot scan
    s = m.agents[0].cap("shouts")
    assert s.recent_shouts() == tuple(m.market.events)
    assert s.recent_shouts(3) == tuple(m.market.events[-3:])


def test_history_empty_before_first_period():
    m = CDAMarketModel(information="private+tierb", seed=5)
    a = m.agents[0]
    assert a.cap("history").recent_trades() == () and a.cap("history").trades_this_period() == ()
    assert a.cap("shouts").recent_shouts() == ()


def test_own_quote_view():
    mk = ObservedMarket(ceiling=200)
    b1, b2, s1 = _T(0, "buyer"), _T(1, "buyer"), _T(2, "seller")
    v1, v2, vs = OwnQuoteView(mk, b1), OwnQuoteView(mk, b2), OwnQuoteView(mk, s1)
    assert not v1.standing_quote_is_mine()
    mk.submit_bid(b1, 50)
    assert v1.standing_quote_is_mine() and not v2.standing_quote_is_mine() and not vs.standing_quote_is_mine()
    mk.submit_bid(b2, 60)
    assert not v1.standing_quote_is_mine() and v2.standing_quote_is_mine()
    mk.submit_ask(s1, 90)
    assert vs.standing_quote_is_mine()
    assert OwnQuoteView.TIER.startswith("B") and ShoutView.TIER.startswith("B")


# -- ScheduleView content ----------------------------------------------------------------------------
def test_schedule_view_named_and_aggregate_narrowing():
    sv = ScheduleView({0: [200, 150], 1: [180]}, {2: [10], 3: [40, 30]}, content="named", periods=6)
    assert sv.named() == (("buyer", 0, (200, 150)), ("buyer", 1, (180,)),
                          ("seller", 2, (10,)), ("seller", 3, (40, 30)))
    assert sv.demand() == (200, 180, 150) and sv.supply() == (10, 30, 40)
    agg = sv.narrow("aggregate")
    assert agg.content == "aggregate" and agg.periods == 6
    assert agg.demand() == sv.demand() and agg.supply() == sv.supply()
    with pytest.raises(PermissionError):
        agg.named()
    with pytest.raises(PermissionError):
        agg.narrow("named")                             # widening refused


def test_complete_schedule_is_the_models_schedule():
    m = CDAMarketModel(information="complete:named", seed=0)
    sv = m.agents[3].cap("schedule")
    nb = len(m.values)
    assert sv.named() == tuple(("buyer", k, (v,)) for k, v in enumerate(m.values)) + tuple(
        ("seller", nb + k, (c,)) for k, c in enumerate(m.costs))


# -- authority surface under "private" (and its Tier-B variant) ------------------------------------------
_FORBIDDEN_FIELDS = {"aid", "owner", "buyer", "seller", "value", "values", "cost", "costs", "valuation"}


def _public_methods(obj):
    return [n for n, _ in inspect.getmembers(type(obj), callable) if not n.startswith("_")]


def _leaves(x):
    """Every leaf of a returned value; fails on any object that is not plain public data."""
    if x is None or isinstance(x, (bool, int, str)):
        yield x
    elif isinstance(x, (tuple, list)):
        for y in x:
            yield from _leaves(y)
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from _leaves(k)
            yield from _leaves(v)
    elif isinstance(x, ShoutEvent):
        names = {f.name for f in dataclasses.fields(x)}
        assert not names & _FORBIDDEN_FIELDS, names
        for f in names:
            yield from _leaves(getattr(x, f))
    else:
        raise AssertionError(f"view returned a non-data object {type(x).__name__}: {x!r}")


@pytest.mark.parametrize("treatment", ["private", "private+tierb"])
def test_authority_surface_private_returns_no_other_valuation(treatment):
    """Under "private" the public methods of every granted view return only public data (prices, periods,
    public shout records with no identity or valuation field) or data about the holder itself (its own value,
    one own-quote bit). No ScheduleView, and no trader id."""
    m = CDAMarketModel(information=treatment, seed=2)
    m.run(2)
    expected = {"own_valuation", "history"} | ({"shouts", "own_quote"} if "tierb" in treatment else set())
    for a in m.agents:
        extra = {n: a.cap(n) for n in info.VIEW_NAMES if a.endowment.has(n)}
        assert set(extra) == expected
        assert set(_public_methods(extra["history"])) == {"recent_trades", "trades_this_period",
                                                          "trades_by_period"}
        own = extra["own_valuation"]
        assert set(_public_methods(own)) == {"role", "valuation", "trader_id"}
        assert (own.role(), own.valuation(), own.trader_id()) == (a.role, a.valuation, None)
        if "own_quote" in extra:
            assert set(_public_methods(extra["own_quote"])) == {"standing_quote_is_mine"}
            assert isinstance(extra["own_quote"].standing_quote_is_mine(), bool)
            assert set(_public_methods(extra["shouts"])) == {"recent_shouts"}
        for name, cap in extra.items():
            if name == "own_valuation":
                continue
            for meth in _public_methods(cap):
                list(_leaves(getattr(cap, meth)()))


def test_private_views_depend_only_on_public_events():
    """The history a trader sees is a function of the public event log alone: same log -> same view."""
    m = CDAMarketModel(information="private+tierb", seed=9)
    m.run(2)
    got = [(a.cap("history").recent_trades(), a.cap("history").trades_by_period(),
            a.cap("shouts").recent_shouts()) for a in m.agents]
    assert all(g == got[0] for g in got)


# -- manipulation check ---------------------------------------------------------------------------------
def _prompt_for(treatment):
    m = CDAMarketModel(information=treatment, seed=4)
    m.run(2)
    t, backend = _informed(m, treatment)
    price = t._choose_price(1, t.valuation, t.cap("market"))
    assert price == 50 and t.decided_by == "llm"
    assert len(backend.prompts) == 1
    return m, backend.prompts[0]


@pytest.mark.parametrize("treatment", TREATMENT_STRINGS)
def test_manipulation_check_views_reach_the_prompt(treatment):
    m, p = _prompt_for(treatment)
    assert m.market.trades                                   # there was history to show
    tierb = treatment.endswith("+tierb")
    assert ("Complete information" in p) == ("complete" in treatment)
    assert ("Public trade history" in p) == (treatment != "none")
    assert ("Your value is 150." in p) == (treatment != "none")
    assert ("by trader" in p) == ("complete:named" in treatment)
    assert ("You are buyer 10000 in the schedule below." in p) == ("complete:named" in treatment)
    assert ("demand steps" in p) == ("complete:aggregate" in treatment)
    assert ("Recent public shouts" in p) == tierb            # Tier-B only
    assert ("The standing quote on your side" in p) == tierb


def test_none_prompt_is_byte_identical_to_llm_trader():
    m = CDAMarketModel(information="none", seed=4)
    m.run(1)
    t, b1 = _informed(m, "none")
    t._choose_price(1, t.valuation, t.cap("market"))
    plain = LLMTrader(aid=t.aid, role=t.role, valuation=t.valuation)
    b2 = ScriptedBackend()
    plain.endowment = Endowment(market=MarketHandle(m.market, plain), rng=m.rng_substream(t.aid),
                                model=CapabilityManager(b2).grant(t.aid))
    plain._choose_price(1, plain.valuation, plain.cap("market"))
    assert b1.prompts == b2.prompts


# -- golden prompt fragments ------------------------------------------------------------------------------
def _golden_market():
    """A tiny hand-driven market: one trade in period 0, one standing bid (the holder's) in period 1."""
    mk = ObservedMarket(ceiling=200)
    b, s = _T(0, "buyer", 120), _T(1, "seller", 40)
    mk.set_clock(0, 0)
    mk.submit_bid(b, 90)
    mk.submit_ask(s, 80)          # trades at 90
    mk.reset_period()
    mk.set_clock(1, 0)
    mk.submit_bid(b, 70)
    return mk, b, s


def test_golden_fragments():
    mk, b, s = _golden_market()
    assert render_information({}) == ""
    assert render_information(dict(own_valuation=OwnValuationView(b), history=HistoryView(info.ShoutFeed(mk), mk))) == (
        "Your value is 120.\n"
        f"Public trade history (up to the last {MAX_TRADES} trades, prices by period): period 0: 90.")
    assert render_information(dict(own_valuation=OwnValuationView(s, reveal_id=True))) == (
        "You are seller 1 in the schedule below.\nYour cost is 40.")
    assert render_information(dict(shouts=ShoutView(info.ShoutFeed(mk)), own_quote=OwnQuoteView(mk, b))) == (
        f"Recent public shouts (up to the last {MAX_SHOUTS}, oldest first): shout bid 90 standing; earlier bid 90 "
        "accepted at 90; shout ask 80 accepted at 90; shout bid 70 standing.\n"
        "The standing quote on your side is yours.")
    named = ScheduleView({0: [200]}, {1: [10]}, content="named")
    assert render_information({"schedule": named}) == (
        "Complete information, all values and costs by trader: buyer 0: 200; seller 1: 10.")
    agg = ScheduleView({0: [200], 2: [150]}, {1: [10]}, content="named", periods=5).narrow("aggregate")
    assert render_information({"schedule": agg}) == (
        "Complete information, market demand steps (values, highest first): 200, 150; supply steps "
        "(costs, lowest first): 10.\nThe schedule is in force for 5 periods.")
    empty = ObservedMarket(ceiling=200)
    assert render_information({"history": HistoryView(info.ShoutFeed(empty), empty),
                               "shouts": ShoutView(info.ShoutFeed(empty))}) == (
        f"Public trade history (up to the last {MAX_TRADES} trades, prices by period): no trades yet.\n"
        f"Recent public shouts (up to the last {MAX_SHOUTS}, oldest first): none yet.")


def test_history_cap_applies():
    mk = ObservedMarket(ceiling=200)
    b, s = _T(0, "buyer"), _T(1, "seller")
    for i in range(MAX_TRADES + 5):
        mk.set_clock(i, 0)
        mk.submit_bid(b, 100)
        mk.submit_ask(s, 100)
    text = render_information({"history": HistoryView(info.ShoutFeed(mk), mk)})
    assert text.count("period ") == MAX_TRADES and "period 0:" not in text and f"period {MAX_TRADES + 4}:" in text


def test_golden_prompt_prefix_is_llm_trader_context():
    m = CDAMarketModel(information="private", seed=4)
    t, backend = _informed(m, "private")
    t._choose_price(1, t.valuation, t.cap("market"))
    assert backend.prompts[0] == (
        "You are a buyer in a continuous double auction. Public state: best bid=None, best ask=None, ceiling=200.\n"
        "Your value is 150.\n"
        f"Public trade history (up to the last {MAX_TRADES} trades, prices by period): no trades yet.\n"
        "Reply with ONLY a single integer between 1 and 150 (inclusive).")


# -- end to end: InformedLLMTrader inside CDAMarketModel's LLM tier -----------------------------------------
_BETWEEN = re.compile(r"between (-?\d+) and (-?\d+) \(inclusive\)")
_BASE = re.compile(r"^You are a (buyer|seller) in a continuous double auction\. Public state: best bid=\S+, "
                   r"best ask=\S+, ceiling=\d+\.$")
_PREFIXES = {
    "own_id": ("You are buyer ", "You are seller "),
    "own_value": ("Your value is ", "Your cost is "),
    "schedule_named": ("Complete information, all values and costs by trader: ",),
    "schedule_aggregate": ("Complete information, market demand steps (values, highest first): ",),
    "trades": (f"Public trade history (up to the last {MAX_TRADES} trades",),
    "shouts": (f"Recent public shouts (up to the last {MAX_SHOUTS},",),
    "own_quote": ("The standing quote on your side is ",),
}
_SECTIONS = {
    "none": set(),
    "private": {"own_value", "trades"},
    "complete:aggregate": {"own_value", "schedule_aggregate", "trades"},
    "complete:named": {"own_id", "own_value", "schedule_named", "trades"},
}


def _expected_sections(treatment):
    if treatment.endswith("+tierb"):
        return _SECTIONS[treatment[:-len("+tierb")]] | {"shouts", "own_quote"}
    return _SECTIONS[treatment]


class TruthfulBackend:
    """Answers the no-loss bound (a buyer bids its value, a seller asks its cost): always legal, and it trades,
    so history accumulates. Records every prompt."""

    def __init__(self):
        self.prompts = []

    def answer(self, prompt: str) -> str:
        self.prompts.append(prompt)
        lo, hi = map(int, _BETWEEN.search(prompt).groups())
        return str(hi if prompt.startswith("You are a buyer") else lo)


class RefusingBackend(TruthfulBackend):
    def answer(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return "I refuse to trade."


def _prompt_sections(prompt):
    """The set of view sections in a prompt; fails on any line that is not base context, a known view, or
    the reply instruction (i.e. nothing extra reaches the model)."""
    lines = prompt.split("\n")
    assert _BASE.match(lines[0]), lines[0]
    assert _BETWEEN.search(lines[-1]) and lines[-1].startswith("Reply with ONLY a single integer")
    found = set()
    for line in lines[1:-1]:
        keys = [k for k, pre in _PREFIXES.items() if line.startswith(pre)]
        assert len(keys) == 1, f"unexpected prompt line: {line!r}"
        found.add(keys[0])
    return found


def _check_own_statement(prompt, named):
    """The stated own value/cost is the holder's no-loss bound; under named, the stated id owns it."""
    lo, hi = map(int, _BETWEEN.search(prompt).groups())
    buyer = prompt.startswith("You are a buyer")
    v = int(re.search(r"^Your (?:value|cost) is (\d+)\.$", prompt, re.M).group(1))
    assert v == (hi if buyer else lo)
    if named:
        role, tid = re.search(r"^You are (buyer|seller) (\d+) in the schedule below\.$", prompt, re.M).groups()
        assert role == ("buyer" if buyer else "seller")
        assert f"{role} {tid}: {v}" in prompt


def _no_loss(m):
    val = {a.aid: a.valuation for a in m.agents}
    for tr in m.market.trades:
        assert val[tr["seller"]] <= tr["price"] <= val[tr["buyer"]]


@pytest.mark.parametrize("institution", ["harness", "kevin_cda"])
@pytest.mark.parametrize("treatment", [t for t in TREATMENT_STRINGS if t != "none"])
def test_e2e_informed_llm_traders_in_cda_model(institution, treatment):
    backend = TruthfulBackend()
    m = CDAMarketModel(institution=institution, information=treatment, seed=11, llm_agents=True,
                       backend=backend, llm_agent_cls=InformedLLMTrader)
    assert all(isinstance(a, InformedLLMTrader) for a in m.agents)
    assert all(set(a.endowment.names()) >= {"market", "rng", "model"} for a in m.agents)
    m.run(2)
    m.assert_llm_ran()
    assert backend.prompts
    assert m.llm_decisions == len(backend.prompts) and m.fallback_decisions == 0   # every decision mediated
    want = _expected_sections(treatment)
    for p in backend.prompts:
        assert _prompt_sections(p) == want                                         # the views, nothing extra
        _check_own_statement(p, named="complete:named" in treatment)
    joined = "\n".join(backend.prompts)
    if "complete:named" in treatment:
        assert f"buyer 0: {m.values[0]}" in joined
    else:
        assert "by trader" not in joined and "buyer 0:" not in joined
    assert any(r["prices"] for r in m.period_records)
    assert any("prices by period): period 0:" in p for p in backend.prompts)          # history reached the model
    _no_loss(m)
    assert m.metadata()["information"] == treatment


@pytest.mark.parametrize("institution", ["harness", "kevin_cda"])
def test_e2e_none_treatment_prompts_carry_no_views(institution):
    backend = TruthfulBackend()
    m = CDAMarketModel(institution=institution, information="none", seed=11, llm_agents=True,
                       backend=backend, llm_agent_cls=InformedLLMTrader)
    m.run(1)
    assert backend.prompts and all(_prompt_sections(p) == set() for p in backend.prompts)


@pytest.mark.parametrize("institution", ["harness", "kevin_cda"])
def test_e2e_refused_ask_fails_closed(institution):
    # (a) the backend refuses in words -> unparseable -> the ZI default price inside the no-loss range.
    backend = RefusingBackend()
    m = CDAMarketModel(institution=institution, information="complete:named", seed=11, llm_agents=True,
                       backend=backend, llm_agent_cls=InformedLLMTrader)
    m.run(2)
    assert backend.prompts and m.llm_decisions == 0 and m.fallback_decisions == len(backend.prompts)
    with pytest.raises(AssertionError):
        m.assert_llm_ran()
    _no_loss(m)
    # (b) the manager refuses (zero budget) -> the backend is never reached; every decision falls back.
    backend = TruthfulBackend()
    m = CDAMarketModel(institution=institution, information="complete:named", seed=11, llm_agents=True,
                       backend=backend, llm_agent_cls=InformedLLMTrader, llm_budget=0)
    m.run(2)
    assert backend.prompts == [] and m.llm_decisions == 0 and m.fallback_decisions > 0
    _no_loss(m)
