"""The code examples of docs/migration-0.1-to-0.2.md, run (integration plan item T2-9).

Each test below is one example of the guide, under the guide's section name, and checks what the guide says it does.
Every example runs offline: no network, no key, scripted backends only. None reads Experiment 1's results; the one
equivalence example takes its run parameters and expected hash from the specification's vectors
(docs/specs/cda-v15-vectors/vectors.json), not from the record. A test fails if the guide's example stops working, so
the guide and the code cannot drift apart silently.
"""
import hashlib
import importlib
import json
import pathlib
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

GUIDE = ROOT / "docs" / "migration-0.1-to-0.2.md"

# The v15 symmetric world (docs/specs/cda-v15.spec.md §2; baseagent/markets/cda/v15.py WORLDS).
VALUES = [110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12]
COSTS = [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108]


class ScriptedBackend:
    """A scripted model: answers every prompt with a fixed reply (no network, no key)."""

    def __init__(self, reply="0"):
        self.reply, self.prompts = reply, []

    def answer(self, prompt):
        self.prompts.append(prompt)
        return self.reply


# ------------------------------------------------------------------------------------------ W1: the constructor rebuild
def test_w1_schedule_is_a_constructor_argument():
    """0.1: ac_sim.market_model re-ran ZIMarketModel.__init__'s code with make_schedule swapped in its globals.
    0.2: CDAMarketModel takes the schedule (and every period rule) as arguments."""
    from baseagent.markets.cda.model import CDAMarketModel

    m = CDAMarketModel((VALUES, COSTS), institution="kevin_cda", seed=7, grid_low=10, grid_step=5, turns=20,
                       quiescence=8, initial_wealth=100)
    assert (m.values, m.costs) == (VALUES, COSTS)
    assert [a.valuation for a in m.agents] == VALUES + COSTS          # buyers first, then sellers, as in 0.1
    assert (m.c_min, m.v_max, m.ceiling) == (10, 110, 110)


def test_w1_v15_run_builds_experiment_1s_market():
    from baseagent.markets.cda import v15

    events = v15.run("symmetric", "ZI-C", None, 1)
    assert events[0]["k"] == "start" and events[0]["code"] is None
    assert events[-1]["k"] == "end" and len(events[-1]["wealth"]) == 30


# ------------------------------------------------------------------------------------------ W2: the class swap
def test_w2_strategies_are_chosen_by_name():
    """0.1: every trader's __class__ was swapped for a run-bound RunTrader whose step() called the driver.
    0.2: the strategy is a constructor argument, one name for all or one per trader."""
    from baseagent.markets.cda.model import CDAMarketModel

    mix = ["ZIP"] * 15 + ["GD"] * 15                                    # buyers ZIP, sellers GD
    m = CDAMarketModel((VALUES, COSTS), institution="kevin_cda", strategies=mix, seed=3, grid_low=10,
                       strategy_params={"ZIP": {"learning": "posted"}})
    assert [a.strategy.name for a in m.agents] == mix
    assert all(type(a).__name__ == "CDATrader" for a in m.agents)       # no class was swapped
    m.run(2)
    assert len(m.period_records) == 2


def _exp1_trader_class():
    """The guide's example: an LLM trader that renders Experiment 1's prompt from its granted views and records an
    unusable reply as a no-quote. Passed to the model through llm_agent_cls (a constructor argument, not a swap)."""
    from augment.llm_choice import NO_QUOTE, request_choice
    from baseagent.markets.cda.exp1_prompt import render_prompt
    from baseagent.markets.cda.strategies import settle
    from baseagent.markets.zi_traders import LLMTrader

    class Exp1LLMTrader(LLMTrader):
        __slots__ = ()
        READS_EXP1_VIEWS = True                     # it renders with render_prompt, so exp1:A/B views may be minted

        def step(self):
            self.decided_by = None
            if not self.active:
                return
            market = self.cap("market")
            fill = market.my_fill()
            if fill is not None:                    # a standing quote was hit: book it on this turn
                settle(self, fill)
                return
            text, options = render_prompt(self)     # from the views only (own_valuation, rules, book, ...)
            choice = request_choice(self.cap("model"), options, prompt=text, on_unusable=NO_QUOTE)
            self.decided_by, self.decide_reason = choice.decided_by, choice.reason
            if choice.value is None:                # an unusable reply: a no-quote, nothing substituted
                return
            res = market.post_bid(choice.value) if self.role == "buyer" else market.post_ask(choice.value)
            if res is not None:
                settle(self, res)

    return Exp1LLMTrader


def test_w2_an_llm_trader_class_is_passed_not_swapped():
    from baseagent.markets.cda.model import CDAMarketModel

    cls = _exp1_trader_class()
    be = ScriptedBackend("3")
    m = CDAMarketModel((VALUES, COSTS), institution="kevin_cda", seed=4, grid_low=10, information="exp1:B",
                       llm_agents=True, backend=be, llm_agent_cls=cls, llm_budget=50)
    assert all(type(a) is cls and a.endowment.has("model") for a in m.agents)
    m.run(1)
    m.assert_llm_ran()
    assert be.prompts and be.prompts[0].startswith("You are a ")


def test_w2_unusable_replies_are_no_quotes():
    from baseagent.markets.cda.model import CDAMarketModel

    be = ScriptedBackend("I would rather not say")
    m = CDAMarketModel((VALUES, COSTS), institution="kevin_cda", seed=4, grid_low=10, information="exp1:A",
                       llm_agents=True, backend=be, llm_agent_cls=_exp1_trader_class(), llm_budget=50)
    m.run(1)
    assert m.period_records[0]["trades"] == 0                          # nobody quoted, nothing was substituted
    assert {a.decide_reason for a in m.agents} == {"unparseable"}


# ------------------------------------------------------------------------------------------ W3: private fills, _settle
def test_w3_fills_are_read_through_public_calls():
    """0.1: the driver read market._fills and called a._settle. 0.2: Market.fill_for (model side),
    MarketHandle.my_fill (the trader's own), and baseagent.markets.cda.strategies.settle."""
    from baseagent.markets.cda.model import CDAMarketModel
    from baseagent.markets.cda.strategies import settle

    m = CDAMarketModel((VALUES, COSTS), institution="kevin_cda", seed=2, grid_low=10)
    buyer, seller = m.agents[0], m.agents[15]
    m.market.reset_period()
    for a in m.agents:
        a.reset_period()
    assert buyer.cap("market").post_bid(100) is None                   # stands
    assert seller.cap("market").post_ask(90) == 100                    # crosses at the standing bid
    assert m.market.fill_for(buyer) == 100 == buyer.cap("market").my_fill()
    settle(seller, 100)
    assert (seller.active, seller.surplus) == (False, 100 - 10)


# ------------------------------------------------------------------------------------------ W4: the direct book write
def test_w4_period_end_expiry_and_settlement_are_the_models():
    """0.1: end_period wrote mk.best_bid = None / mk.best_ask = None and settled open fills itself.
    0.2: institution="kevin_cda" expires the book and books every open fill at period end."""
    from baseagent.markets.cda.model import CDAMarketModel

    events = []
    m = CDAMarketModel((VALUES, COSTS), institution="kevin_cda", seed=5, grid_low=10,
                       recorder=lambda k, f: events.append(dict(k=k, **f)))
    m.run(3)
    assert m.market.best_bid is None and m.market.best_ask is None
    assert all(not (a.active and m.market.fill_for(a) is not None) for a in m.agents)
    pend = [e for e in events if e["k"] == "pend"]
    assert len(pend) == 3 and {e["stop"] for e in pend} <= {"turn_limit", "quiet", "capacity"}
    assert [r["stop"] for r in m.period_records] == [e["stop"] for e in pend]


def test_w4_driving_the_period_yourself_uses_public_market_calls():
    from baseagent.markets.cda.model import CDAMarketModel
    from baseagent.markets.cda.strategies import settle

    m = CDAMarketModel((VALUES, COSTS), institution="kevin_cda", seed=2, grid_low=10)
    mk = m.market
    mk.reset_period()
    for a in m.agents:
        a.reset_period()
    m.agents[0].cap("market").post_bid(50)
    expired = mk.expire_standing(clear_book=True)                     # in place of mk.best_bid = None
    assert expired == [0] and mk.best_bid is None and mk.quotes[0]["status"] == "expired"
    for a in m.agents:                                                 # in place of mk._fills / a._settle
        f = mk.fill_for(a)
        if f is not None and a.active:
            settle(a, f)


# ------------------------------------------------------------------------------------------ the information set
def test_information_views_default_deny():
    from baseagent import CapabilityError
    from baseagent.markets.cda import exp1_prompt
    from baseagent.markets.cda.model import CDAMarketModel

    plain = CDAMarketModel((VALUES, COSTS), institution="kevin_cda", seed=1, grid_low=10)
    with pytest.raises(CapabilityError):
        exp1_prompt.prompt_inputs(plain.agents[0])
    a_tier = CDAMarketModel((VALUES, COSTS), institution="kevin_cda", seed=1, grid_low=10, information="exp1:A")
    assert exp1_prompt.prompt_inputs(a_tier.agents[0])["tier"] == "A"
    assert not a_tier.agents[0].endowment.has("book")
    b_tier = CDAMarketModel((VALUES, COSTS), institution="kevin_cda", seed=1, grid_low=10, information="exp1:B")
    text, options = exp1_prompt.render_prompt(b_tier.agents[0])
    assert options == b_tier.menu_for("buyer", 110) and "110" in text


# ------------------------------------------------------------------------------------------ the decision protocol
def test_classify_reply_is_in_the_protocol():
    from augment import llm_choice as LC

    assert LC.classify_reply("2", 5) == (2, None)
    assert LC.classify_reply("", 5) == (None, "empty")
    assert LC.classify_reply("9", 5) == (None, "out_of_range")
    assert LC.classify_reply("two", 5) == (None, "unparseable")


def test_request_choice_no_quote_mode():
    from augment.llm_choice import NO_QUOTE, request_choice
    from augment.manager import CapabilityManager

    handle = CapabilityManager(ScriptedBackend("seven")).grant("t0", budget=3)
    ch = request_choice(handle, [10, 15, 20], prompt="Pick 0, 1 or 2.", on_unusable=NO_QUOTE)
    assert (ch.value, ch.decided_by, ch.reason) == (None, "none", "unparseable")


# ------------------------------------------------------------------------------------------ model access custody
@pytest.fixture
def production():
    """Bind a stand-in simulation for the production layer, as tests/test_endowment_custody.py does, and restore."""
    import baseagent.production as PKG

    names = ("decider", "journal")
    saved = PKG._SCIENCE
    old = {n: sys.modules.pop(f"{PKG.__name__}.{n}", None) for n in names}
    S = types.ModuleType("migration_guide_stub_sim")
    S.__file__ = str(ROOT / "migration_guide_stub_sim.py")
    S.CFG = {"llm": {"infra_retries": 1}}
    S.CODE_ID = {"stub": 1}
    S.RUNTIME = {"stub": True}
    S.canon = lambda o: json.dumps(o, sort_keys=True, separators=(",", ":"))
    S.ReplayMismatch = type("ReplayMismatch", (Exception,), {})
    PKG._SCIENCE = None
    PKG.bind(S)
    try:
        yield importlib.import_module(f"{PKG.__name__}.decider")
    finally:
        PKG._SCIENCE = saved
        for n in names:
            sys.modules.pop(f"{PKG.__name__}.{n}", None)
            if old[n] is not None:
                sys.modules[f"{PKG.__name__}.{n}"] = old[n]


def test_endowment_custody(production):
    DC = production
    from augment.manager import ModelAccess
    from baseagent import Agent, Endowment

    class Trader(Agent):
        __slots__ = ()

    traders = [Trader(aid, Endowment(rng=object())) for aid in range(3)]
    run = types.SimpleNamespace(model=types.SimpleNamespace(agents=traders), pol="llm", calls_committed=0)
    client, manager = DC.endowment_custody(ScriptedBackend("1"), {"provider": "scripted"}, budget=5)
    client.attach_run(run)                                             # the one-shot grant into each endowment
    assert all(isinstance(t.cap("model"), ModelAccess) for t in traders)
    assert not any(isinstance(v, ModelAccess) for v in vars(client).values())
    assert manager.remaining_budget(0) == 5
    with pytest.raises(DC.CustodyError):
        DC.endowment_custody(ScriptedBackend(), {"provider": "scripted"})   # a finite budget, or a recorded opt-out


# ------------------------------------------------------------------------------------------ T2-7: mutate_boolean
def test_mutate_boolean_new_home_and_old_path():
    import random

    from baseagent.mutation import mutate_boolean
    from models.sugarscape_genetics import mutate_boolean as old_path

    assert old_path is mutate_boolean
    assert mutate_boolean(True, 0.0, random.Random(1)) is True


# ------------------------------------------------------------------------------------------ checking equivalence
def test_one_v15_stream_matches_the_specification_vector():
    """The guide's spot check: one saved-stream vector from the specification (no results file is read)."""
    from baseagent.markets.cda import v15

    V = json.loads((ROOT / "docs/specs/cda-v15-vectors/vectors.json").read_text())
    s = V["saved_streams"][0]
    ev = v15.run(s["world"], s["arm"], s["Q"], s["seed"], s["grid_step"])
    assert v15.canonical_sha(ev) == s["canonical_sha"]
    assert v15.recorded_sha(ev, V["recorded_code_identity"]) == s["trace_sha"]


# ------------------------------------------------------------------------------------------ the guide itself
def test_the_guide_exists_and_names_every_workaround():
    text = GUIDE.read_text()
    for w in ("W1", "W2", "W3", "W4"):
        assert f"### {w}" in text
    for needle in ("market_model", "RunTrader", "_fills", "_settle", "best_bid = None"):
        assert needle in text


def test_the_guides_file_line_citations_exist():
    """Every `path:N` or `path:N-M` the guide cites names an existing file with at least M lines."""
    import re

    text = GUIDE.read_text()
    cites = re.findall(r"`([A-Za-z0-9_./-]+\.(?:py|md|yml|json)):(\d+)(?:-(\d+))?`", text)
    assert cites, "the guide cites no file:line"
    for path, a, b in cites:
        p = ROOT / path
        assert p.is_file(), path
        n = len(p.read_text().splitlines())
        assert int(b or a) <= n, f"{path}:{a}-{b} beyond {n} lines"
