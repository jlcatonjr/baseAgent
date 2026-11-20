"""Experiment 2's card family (prototypes, 19 November 2026; no model calls, no spend).

* The six seams `cda.zi.{choose,code}`, `cda.zi.neutral.*` and `cda.zi.reversed.*` each have their own pin, and
  `cda.zi` is unchanged.
* The neutral variant's renames keep the code's meaning (the round-trip check proves only that the renames reverse).
* The reversed variants show the menu the trader holds (`menu_order="descending"`), so an obedient replay matches a
  plain twin with the same order exactly (Kevin's X20), and each variant refuses the other order.
* The `market_rules` extra (X3) shows the matching code that runs and states period facts that hold in a real period.
* An obedient model (X20a) and the placebo (X20b, aligned draws) reproduce the plain runs exactly.
"""
import importlib.util
import itertools
import pathlib
import random
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from augment.script import TransformError, registry, render, template_sha256  # noqa: E402
from augment.script.extract import source_of  # noqa: E402
from baseagent.markets import script_seams as SS  # noqa: E402
from baseagent.markets.cda.market import ObservedMarket  # noqa: E402
from baseagent.markets.cda.model import CDAMarketModel  # noqa: E402
from baseagent.markets.cda.strategies import ZIC  # noqa: E402
from baseagent.markets.zi_traders import Market, ZITrader  # noqa: E402

_spec = importlib.util.spec_from_file_location("exp2_stubs", ROOT / "experiments/exp2/exp2_stubs.py")
ST = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ST)

registry.load(registry.DEFAULT_MODULES)
VALUES = [110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12]
COSTS = [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108]
WORLD = dict(institution="kevin_cda", c_min=10, v_max=110)
FAMILY = sorted(SS.CDA_FAMILY)
OBEYABLE = FAMILY                                   # every card in the family runs its code


def _model(seed, strategies="ZI-C", order="ascending", **kw):
    return CDAMarketModel((VALUES, COSTS), seed=seed, strategies=strategies, menu_order=order, **WORLD, **kw)


def _runs(model, periods=3):
    return [model.run_period() for _ in range(periods)], [r["efficiency"] for r in model.period_records]


# ---------------------------------------------------------------- pins and identity
def test_six_seams_each_with_its_own_pin_and_cda_zi_unchanged():
    assert len(FAMILY) == 6 and not any(".hole" in s for s in FAMILY)        # the third reading is retired
    hashes = {template_sha256(registry.get(s)) for s in FAMILY} | {template_sha256(registry.get("cda.zi"))}
    assert len(hashes) == 7
    assert SS.cda_seam() is SS.CDA_ZI and SS.CDA_ZI.extras == {} and SS.CDA_ZI.seam == "cda.zi"
    # the rules-stated arm's pin differs from the no-rules arm's (P02 hashes the extra's code and fixed wording)
    for w in SS.WORDINGS:
        spec = registry.get(f"cda.zi.{w}")
        assert template_sha256(spec) != template_sha256(spec, extras=("market_rules",))


def test_every_wording_states_the_period_reset_and_shows_the_draw():
    for sid in FAMILY:
        agent, kw = registry.fixtures(sid)["zic_buyer_33"]
        text = render(registry.get(sid), agent, **kw).text
        assert "it is set to 0 at the start of each period" in text, sid
        has_draw = "randint" in text.split("Inputs for this call:")[0]
        assert has_draw and "CHOICE" not in text and registry.get(sid).tools, sid


def test_every_seam_reaches_exactly_the_rules_draw_range():
    from augment.script.card import probe_calls
    for sid in FAMILY:
        spec = registry.get(sid)
        for name, (agent, kw) in registry.fixtures(sid).items():
            inputs = dict(spec.inputs(agent, None))
            legal = list(spec.legal(agent, inputs))
            assert sorted(legal) == sorted(agent.menu), (sid, name)
            assert probe_calls(spec, agent, inputs) == [("randint", (0, len(legal) - 1))], (sid, name)


# ---------------------------------------------------------------- neutral: same meaning
def _defs(text):
    ns = {}
    exec(text, ns)  # noqa: S102 - the extracted source, in a test
    return ns


def test_neutral_renames_keep_the_codes_meaning():
    q0 = _defs(source_of(ZIC.quote))["quote"]
    s0 = _defs(source_of(ZITrader._settle))["_settle"]
    spec = registry.get("cda.zi.neutral.code")
    q1 = _defs(spec.script[0].text())["act"]
    s1 = _defs(spec.payoff[0].text())["_finish"]

    class T:
        pass
    for role, v, x in itertools.product(("buyer", "seller"), (12, 33, 73, 110), range(5, 116, 5)):
        a, b = T(), T()
        a.role, a.valuation = role, v
        b.kind, b.v = SS.NEUTRAL_ROLES[role], v
        s0(a, x)
        s1(b, x)
        assert a.surplus == b.score and a.active is b.active is False
    for seed, menu in itertools.product(range(20), ([10, 15], [30, 25, 20, 15, 10], list(range(10, 111, 5)))):
        r0, r1 = random.Random(seed), random.Random(seed)
        a, b = T(), T()
        a.menu, a.cap = menu, lambda n, r=r0: r
        b.options, b.cap = menu, lambda n, r=r1: r
        assert q0(None, a) == q1(b)


def test_neutral_cards_use_no_banned_word_and_take_no_extras():
    for w in SS.WORDINGS:
        sid = f"cda.zi.neutral.{w}"
        for name, (agent, kw) in registry.fixtures(sid).items():
            text = render(registry.get(sid), agent, **kw).text.lower()
            assert not [b for b in SS.NEUTRAL_BANNED if b.lower() in text], (sid, name)
        with pytest.raises(ValueError):
            render(registry.get(sid), registry.fixtures(sid)["zic_buyer_33"][0], extras=("market_rules",))


# ---------------------------------------------------------------- reversed: real state
def test_menu_order_default_changes_nothing_and_descending_reverses_every_menu():
    for seed in (0, 3):
        assert _runs(_model(seed)) == _runs(CDAMarketModel((VALUES, COSTS), seed=seed, **WORLD))
    m = _model(1, order="descending")
    assert all(a.menu == sorted(a.menu, reverse=True) for a in m.agents)
    assert m.metadata()["menu_order"] == "descending" and "menu_order" not in _model(1).metadata()


def test_menu_order_refusals():
    with pytest.raises(ValueError):
        _model(0, order="sideways")
    with pytest.raises(ValueError):
        _model(0, strategies="ZIP", order="descending")
    with pytest.raises(ValueError):
        CDAMarketModel((VALUES, COSTS), institution="call", menu_order="descending")
    for seam, order in (("cda.zi.reversed.code", "ascending"), ("cda.zi.code", "descending"),
                        ("cda.zi", "descending")):
        with pytest.raises(ValueError):
            _model(0, order=order, llm_agents=True, backend=ST.Obedient(), llm_prompt="script", llm_seam=seam)
    with pytest.raises(ValueError):
        _model(0, llm_seam="cda.zi.code")                                   # no script mode
    with pytest.raises(ValueError):
        _model(0, llm_agents=True, backend=ST.Obedient(), llm_prompt="script", llm_seam="cda.zi.nope")


def test_each_variant_refuses_a_menu_in_the_other_order():
    asc = registry.fixtures("cda.zi.code")["zic_seller_73"][0]
    desc = registry.fixtures("cda.zi.reversed.code")["zic_seller_73"][0]
    with pytest.raises(TransformError):
        render(registry.get("cda.zi.reversed.code"), asc)
    with pytest.raises(TransformError):
        render(registry.get("cda.zi.code"), desc)


# ---------------------------------------------------------------- X20: controls reproduce the plain runs
@pytest.mark.parametrize("seam", OBEYABLE)
@pytest.mark.parametrize("strategy", ["ZI-C", "ZI-U"])
@pytest.mark.parametrize("draws", ["aligned", "live"])
def test_obedient_replay_reproduces_the_plain_run(seam, strategy, draws):
    order = SS.seam_menu_order(seam)
    plain = _model(5, strategy, order)
    arm = _model(5, strategy, order, llm_agents=True, backend=ST.Obedient(), llm_prompt="script", llm_seam=seam,
                 llm_script={"tools": True, "draws": draws})
    assert _runs(arm) == _runs(plain)
    assert arm.llm_decisions > 0 and arm.no_decisions == 0


@pytest.mark.parametrize("seam", FAMILY)
@pytest.mark.parametrize("strategy", ["ZI-C", "ZI-U"])
def test_placebo_reproduces_the_plain_run_under_aligned_draws(seam, strategy):
    order = SS.seam_menu_order(seam)
    plain = _model(8, strategy, order)
    p = ST.Placebo()
    arm = _model(8, strategy, order, llm_agents=True, backend=p, llm_prompt="script", llm_seam=seam,
                 llm_script={"draws": "aligned"})
    with ST.placebo_hook(p):
        assert _runs(arm) == _runs(plain)
    assert arm.no_decisions == 0


def test_placebo_has_nothing_to_return_under_live_draws():
    p = ST.Placebo()
    arm = _model(8, llm_agents=True, backend=p, llm_prompt="script", llm_seam="cda.zi.choose",
                 llm_script={"draws": "live"})
    with ST.placebo_hook(p):
        arm.run_period()
    assert arm.no_decisions > 0 and arm.llm_decisions == 0 and arm.fallback_decisions == 0


def test_reversed_obedient_replay_differs_from_the_original_order_run():
    """Why the reversed cells need their own plain twin: the same draws read from a reversed list give other prices."""
    a = _runs(_model(5, order="ascending"))
    b = _runs(_model(5, order="descending"))
    assert a != b


# ---------------------------------------------------------------- X3: the rules block
def test_market_rules_shows_the_matching_code_for_the_traders_side():
    for sid in (f"cda.zi.{w}" for w in SS.WORDINGS):
        fx = registry.fixtures(sid)
        buyer = render(registry.get(sid), fx["zic_buyer_33_rules"][0], extras=("market_rules",)).text
        seller = render(registry.get(sid), fx["zic_seller_73_rules"][0], extras=("market_rules",)).text
        assert source_of(Market.submit_bid) in buyer and source_of(Market.submit_ask) not in buyer
        assert source_of(Market.submit_ask) in seller and source_of(Market.submit_bid) not in seller
        assert source_of(Market._execute) in buyer and source_of(Market._execute) in seller
        assert "at most 20 turns" in buyer and "for 8 turns in a row" in buyer and "trades have been made" not in buyer


def test_market_rules_fails_closed_without_the_models_period_facts_and_states_a_cap():
    agent = registry.fixtures("cda.zi.code")["zic_buyer_33"][0]
    saved = agent.period_facts
    try:
        agent.period_facts = None
        with pytest.raises(TransformError):
            render(registry.get("cda.zi.code"), agent, extras=("market_rules",))
        agent.period_facts = dict(turns=7, quiescence=3, Q=12)
        text = SS.market_rules(agent)
        assert "at most 7 turns" in text and "for 3 turns in a row" in text and "as soon as 12 trades" in text
    finally:
        agent.period_facts = saved


def test_observed_market_matches_exactly_as_the_shown_code():
    rng = random.Random(7)
    for _ in range(50):
        a, b = Market(ceiling=110), ObservedMarket(ceiling=110)
        traders = [ZITrader(i, "buyer" if i % 2 else "seller", 60) for i in range(8)]
        for _ in range(40):
            t, p = rng.choice(traders), rng.randrange(10, 111, 5)
            fa = a.submit_bid(t, p) if t.role == "buyer" else a.submit_ask(t, p)
            fb = b.submit_bid(t, p) if t.role == "buyer" else b.submit_ask(t, p)
            assert fa == fb and a.best_bid_price() == b.best_bid_price() and a.best_ask_price() == b.best_ask_price()
        assert a.transactions == b.transactions


def test_period_facts_on_the_card_hold_in_real_periods():
    for turns, quiescence, Q in ((20, 8, None), (6, 2, None), (20, 8, 4)):
        m = _model(2, turns=turns, quiescence=quiescence, Q=Q)
        for _ in range(4):
            m.run_period()
            assert m.market.best_bid is None and m.market.best_ask is None      # standing quotes removed at the end
        for r in m.period_records:
            assert r["ticks"] <= turns
            if Q is not None:
                assert r["trades"] <= Q
        arm = _model(2, turns=turns, quiescence=quiescence, Q=Q, llm_agents=True, backend=ST.Obedient(),
                     llm_prompt="script", llm_seam="cda.zi.code", llm_script={"tools": True})
        assert all(a.period_facts == dict(turns=turns, quiescence=quiescence, Q=Q) for a in arm.agents)
        assert _runs(arm, 4)[0] == [r["prices"] for r in m.period_records]


@pytest.mark.parametrize("seam", [f"cda.zi.{w}" for w in SS.WORDINGS])
@pytest.mark.parametrize("strategy", ["ZI-C", "ZI-U"])
def test_placebo_reproduces_the_plain_run_on_the_rules_stated_card(seam, strategy):
    """The rules-stated cell's control: with `market_rules` on the card, the placebo (aligned draws) still matches the
    plain run exactly. (The obedient model executes the card's code blocks, and the rules block is code and prose, so
    its control on this card is the placebo.)"""
    plain = _model(9, strategy)
    p = ST.Placebo()
    arm = _model(9, strategy, llm_agents=True, backend=p, llm_prompt="script", llm_seam=seam,
                 llm_script={"draws": "aligned", "extras": ("market_rules",)})
    with ST.placebo_hook(p):
        assert _runs(arm) == _runs(plain)
    assert arm.no_decisions == 0 and all(a.period_facts for a in arm.agents)
