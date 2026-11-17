"""The opt-in no-substitution setting for the prose `LLMTrader` (since 1.2): `llm_on_unusable="no_quote"`.

Under it an unusable reply posts nothing, draws nothing from the trader's own stream, and is recorded
`decided_by="none"` with its reason; valid replies give the same prices as the default mode. The setting is checked
against each LLM class's `NO_QUOTE_ENTRY` (fail closed). The default, `"default"`, is unchanged. Zero spend: stub
backends only.
"""
import ast
import pathlib

import pytest

from augment.manager import CapabilityManager
from baseagent import Endowment
from baseagent.markets.cda.information import InformedLLMTrader
from baseagent.markets.cda.model import CDAMarketModel
from baseagent.markets.cda.script_trader import ScriptCDATrader
from baseagent.markets.zi_traders import (LLMTrader, MarketHandle, ZIMarketModel, ZITrader, check_no_quote_entry)

ROOT = pathlib.Path(__file__).resolve().parents[1]


class Garbage:
    def answer(self, prompt):
        return "I would rather not say."


class Fixed:
    def __init__(self, answer):
        self._answer = answer

    def answer(self, prompt):
        return self._answer


class Sequence:
    """Replies from a list, in order (then the last one)."""
    def __init__(self, answers):
        self._answers, self._i = list(answers), 0

    def answer(self, prompt):
        a = self._answers[min(self._i, len(self._answers) - 1)]
        self._i += 1
        return a


def _state(trader):
    return trader.cap("rng")._rng.getstate()


def _one_decision(trader):
    """Run one decision of `trader`; return ((rng state, best bid, best ask) before, the same triple after)."""
    mk = trader.cap("market")
    before = (_state(trader), mk.best_bid(), mk.best_ask())
    trader.step()
    after = (_state(trader), mk.best_bid(), mk.best_ask())
    return before, after


# -- the trader ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("answer,reason", [("I would rather not say.", "unparseable"), ("", "empty"),
                                           ("100000", "out_of_range")])
def test_unusable_reply_posts_nothing_and_draws_nothing(answer, reason):
    m = ZIMarketModel(seed=0, llm_agents=True, backend=Fixed(answer), llm_on_unusable="no_quote")
    for t in m.agents:
        before, after = _one_decision(t)
        assert before == after                               # no draw, book unchanged
        assert t.decided_by == "none" and t.decide_reason == reason
    assert m.market.transactions == [] and m.market.best_bid is None and m.market.best_ask is None


def test_default_mode_substitutes_and_draws():
    m = ZIMarketModel(seed=0, llm_agents=True, backend=Garbage())
    t = m.agents[0]
    s0 = _state(t)
    t.step()
    assert _state(t) != s0 and t.decided_by == "default"
    assert m.market.best_bid is not None


def test_model_counts_no_decisions_and_h4_raises():
    m = ZIMarketModel(seed=1, llm_agents=True, backend=Garbage(), llm_on_unusable="no_quote")
    m.run_period(max_ticks=3)
    assert m.no_decisions > 0 and m.fallback_decisions == 0 and m.llm_decisions == 0
    assert m.no_decision_rate() == 1.0 and m.fallback_rate() == 0.0
    with pytest.raises(AssertionError):
        m.assert_llm_ran()


def test_no_decision_rate_is_zero_without_decisions():
    assert ZIMarketModel(seed=0).no_decision_rate() == 0.0
    assert CDAMarketModel(seed=0).no_decision_rate() == 0.0


def test_valid_replies_give_the_same_prices_in_both_modes():
    a = ZIMarketModel(seed=3, llm_agents=True, backend=Fixed("60"))
    b = ZIMarketModel(seed=3, llm_agents=True, backend=Fixed("60"), llm_on_unusable="no_quote")
    for _ in range(3):
        assert a.run_period() == b.run_period()
    assert [x.surplus for x in a.agents] == [x.surplus for x in b.agents]


def test_streams_diverge_after_the_first_unusable_reply():
    """The common-random-number caveat: after an unusable reply the default mode has drawn once and no_quote has not."""
    def trader(mode):
        m = ZIMarketModel(seed=5, llm_agents=True, backend=Sequence(["70", "junk", "70"]), llm_on_unusable=mode)
        return m, m.agents[0]                                # a buyer (value 200): 70 is in range
    (ma, ta), (mb, tb) = trader("default"), trader("no_quote")
    for t in (ta, tb):
        t.step()                                             # valid: no draw in either mode
    assert _state(ta) == _state(tb)
    for m in (ma, mb):
        m.market.reset_period()
    ta.step()
    tb.step()                                                # unusable: default draws once, no_quote does not
    assert ta.decided_by == "default" and tb.decided_by == "none"
    assert _state(ta) != _state(tb)


def test_llmtrader_built_directly_defaults_to_substitution():
    t = LLMTrader(aid=0, role="buyer", valuation=100)
    assert t.on_unusable == "default"
    assert not hasattr(ScriptCDATrader, "on_unusable") and "on_unusable" not in ZITrader.__slots__


def test_modes_are_the_protocol_constants():
    from augment.llm_choice import NO_QUOTE, SUBSTITUTE
    from baseagent.markets.zi_traders import ON_UNUSABLE_MODES
    assert ON_UNUSABLE_MODES == (SUBSTITUTE, NO_QUOTE)


def test_unknown_value_is_refused():
    with pytest.raises(ValueError):
        ZIMarketModel(llm_on_unusable="skip")
    with pytest.raises(ValueError):
        CDAMarketModel(llm_on_unusable="no-quote")


def test_default_mode_sets_nothing_and_plain_runs_are_unchanged():
    a, b = ZIMarketModel(seed=7), ZIMarketModel(seed=7, llm_on_unusable="no_quote")
    assert a.run_period() == b.run_period()                   # no LLM trader: the setting has nothing to reach


# -- the CDA model ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("institution", ["harness", "kevin_cda"])
def test_cda_no_quote(institution):
    m = CDAMarketModel(seed=2, institution=institution, llm_agents=True, backend=Garbage(),
                       llm_on_unusable="no_quote")
    assert all(a.on_unusable == "no_quote" for a in m.agents)
    m.run(2)
    assert m.no_decisions > 0 and m.fallback_decisions == 0 and m.market.transactions == []
    with pytest.raises(AssertionError):
        m.assert_llm_ran()


def test_cda_mixed_population_keeps_plain_traders_trading():
    m = CDAMarketModel(seed=2, llm_agents=0.5, backend=Garbage(), llm_on_unusable="no_quote")
    llm = [a for a in m.agents if isinstance(a, LLMTrader)]
    assert llm and len(llm) < len(m.agents)
    m.run(2)
    assert m.no_decisions > 0 and m.fallback_decisions == 0
    llm_ids = {a.aid for a in llm}
    assert all(t["buyer"] not in llm_ids and t["seller"] not in llm_ids for t in m.market.trades)


def test_all_llm_decline_stops_quiet_at_quiescence():
    """P04's cross-reference: with every trader declining, the book stays empty and the harness stop fires."""
    m = CDAMarketModel(seed=0, llm_agents=True, backend=Garbage(), llm_on_unusable="no_quote")
    for r in m.run(3):
        assert (r["stop"], r["ticks"], r["trades"]) == ("quiet", 8, 0)
    z = ZIMarketModel(seed=0, llm_agents=True, backend=Garbage(), llm_on_unusable="no_quote")
    for _ in range(3):
        t0 = z.ticks
        assert z.run_period() == [] and z.ticks - t0 == 8


def test_informed_trader_no_quote():
    m = CDAMarketModel(seed=4, information="private+tierb", llm_agents=True, backend=Garbage(),
                       llm_agent_cls=InformedLLMTrader, llm_on_unusable="no_quote")
    t = m.agents[0]
    assert isinstance(t, InformedLLMTrader) and t.on_unusable == "no_quote"
    before, after = _one_decision(t)
    assert before == after and t.decided_by == "none" and t.decide_reason == "unparseable"


def test_informed_trader_default_still_substitutes():
    m = CDAMarketModel(seed=4, information="private+tierb", llm_agents=True, backend=Garbage(),
                       llm_agent_cls=InformedLLMTrader)
    t = m.agents[0]
    s0 = _state(t)
    t.step()
    assert t.decided_by == "default" and _state(t) != s0


# -- the owner check ----------------------------------------------------------------------------------------------
class OverridesStep(LLMTrader):
    """Experiment 1's shape: renders its own prompt in `step` and never calls `_choose_price`."""
    __slots__ = ()

    def step(self):
        self.decided_by = None


class OverridesChoose(LLMTrader):
    __slots__ = ()

    def _choose_price(self, lo, hi, market):
        return lo


class DeclaresChoose(LLMTrader):
    __slots__ = ()
    NO_QUOTE_ENTRY = ("_choose_price",)

    def _choose_price(self, lo, hi, market):
        return None


class Plain(LLMTrader):
    __slots__ = ()


class InheritsInformed(InformedLLMTrader):
    __slots__ = ()


@pytest.mark.parametrize("cls", [LLMTrader, InformedLLMTrader, Plain, InheritsInformed, DeclaresChoose])
def test_owner_check_accepts(cls):
    check_no_quote_entry(cls(aid=0, role="buyer", valuation=10))
    CDAMarketModel(seed=0, llm_agents=True, backend=Garbage(), llm_agent_cls=cls, llm_on_unusable="no_quote")
    ZIMarketModel(seed=0, llm_agents=True, backend=Garbage(), llm_agent_cls=cls, llm_on_unusable="no_quote")


@pytest.mark.parametrize("cls,name", [(OverridesStep, "step"), (OverridesChoose, "_choose_price")])
def test_owner_check_refuses(cls, name):
    with pytest.raises(TypeError, match=name):
        check_no_quote_entry(cls(aid=0, role="buyer", valuation=10))
    with pytest.raises(TypeError, match=name):
        CDAMarketModel(seed=0, llm_agents=True, backend=Garbage(), llm_agent_cls=cls, llm_on_unusable="no_quote")
    with pytest.raises(TypeError, match=name):
        ZIMarketModel(seed=0, llm_agents=True, backend=Garbage(), llm_agent_cls=cls, llm_on_unusable="no_quote")
    # the default mode does not check: such a subclass keeps working as before
    CDAMarketModel(seed=0, llm_agents=True, backend=Garbage(), llm_agent_cls=cls)


def test_owner_check_refuses_non_llm_traders():
    with pytest.raises(TypeError):
        check_no_quote_entry(ZITrader(aid=0, role="buyer", valuation=10))


def test_experiment1_trader_overrides_step_without_declaring_it():
    """Experiment 1's `Exp1LLMTrader` (read, not imported or edited) overrides `step` and declares no
    `NO_QUOTE_ENTRY`, so it has `OverridesStep`'s shape, which the owner check refuses."""
    src = (ROOT / "Projects/AgenticCapital/experiment1/sim/ac_sim02.py").read_text()
    cls = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ClassDef) and n.name == "Exp1LLMTrader")
    defs = {n.name for n in cls.body if isinstance(n, ast.FunctionDef)}
    assigned = {t.id for n in cls.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    assert "step" in defs and "NO_QUOTE_ENTRY" not in assigned


def test_no_quote_with_a_direct_endowment():
    """A trader built and endowed by hand (as tests/test_cda_information.py does) honours its slot."""
    m = CDAMarketModel(seed=4)
    t = LLMTrader(aid=0, role="buyer", valuation=150)
    t.on_unusable = "no_quote"
    t.endowment = Endowment(market=MarketHandle(m.market, t), rng=m.rng_substream(0),
                            model=CapabilityManager(Garbage()).grant(0))
    assert t._choose_price(1, 150, t.cap("market")) is None and t.decided_by == "none"
