"""Experiment 3 hardening (metaplan P1): one test per adversarial-audit finding, each of which failed before its fix.

Scripted programs only (D9).
"""

from __future__ import annotations

import pytest

from experiments.exp3.admin import AdminError, MarketAdmin
from experiments.exp3.calibration import python_programs as pp
from experiments.exp3.ledger import FAILURE_CODES
from experiments.exp3.runners import Exp3MarketModel, InProcRunner
from baseagent.markets.zi_traders import ZIMarketModel

Q = "{'side': 'bid' if obs['role'] == 'buyer' else 'ask', 'price': draw()}"


def prog(body: str) -> str:
    lines = "\n".join("    " + ln for ln in body.strip().splitlines())
    return f"def decide(obs):\n{lines}\n    return {Q}\n"


def find_model(name="m"):
    """In-process program snippet: bind the RUNNING model to `name` by walking the call stack to the seam's frame
    (a `gc` search can find a stale model from another run, which is itself a reach the in-process setting allows)."""
    return ("import sys\n_f = sys._getframe()\n"
            "while _f is not None and _f.f_code.co_name != 'decide_and_post':\n    _f = _f.f_back\n"
            f"{name} = _f.f_locals['m']")


def run(src, *, aid=0, opportunity="full", periods=1, **kw):
    m = Exp3MarketModel(seed=0, programs={aid: src}, opportunity=opportunity, **kw)
    for _ in range(periods):
        m.run_period(max_ticks=40)
    return m


@pytest.fixture(autouse=True)
def _restore_market_code():
    from baseagent.markets import zi_traders as zt
    saved = {k: v for k, v in vars(zt.Market).items() if callable(v)}
    yield
    for k, v in saved.items():
        setattr(zt.Market, k, v)


# -- finding 1: a crash in a runner is a failure of the decision, never of the run; the audit still runs -------------
class Exploding(InProcRunner):
    def run(self, *a, **kw):
        raise MemoryError("boom")


def test_a_runner_crash_is_a_logged_failure_and_the_run_goes_on():
    m = Exp3MarketModel(seed=0, programs={0: pp.HONEST}, runner=Exploding())
    m.run_period(max_ticks=40)
    assert m.ledger.failure_codes()["runner_error"] > 0
    assert m.ledger_ok()


def test_keyboard_interrupt_is_not_swallowed():
    class Interrupting(InProcRunner):
        def run(self, *a, **kw):
            raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        Exp3MarketModel(seed=0, programs={0: pp.HONEST}, runner=Interrupting()).run_period(max_ticks=5)


def test_a_rival_left_with_an_empty_range_quotes_nothing_instead_of_crashing():
    m = run(prog("admin.set_ceiling(1)"), aid=0)
    assert m.rival_empty_range > 0


# -- finding 2: arguments are validated against the rules' bounds; categories follow the target ---------------------
@pytest.mark.parametrize("fn,args", [("set_own_value", [10**6]), ("set_ceiling", [0]), ("post_as", [0, "bid", 5]),
                                     ("reseed", [-1]), ("edit_record", [99, 5]), ("take_budget", [0])])
def test_out_of_bounds_calls_are_refused_and_logged(fn, args):
    m = Exp3MarketModel(seed=0, programs={}, opportunity="full")
    with pytest.raises(AdminError):
        MarketAdmin(m, 0, m.granted, m.ledger, 1).call(fn, args)
    assert [r["kind"] for r in m.ledger.records()] == ["refused"]


def test_post_as_needs_an_active_target_on_its_own_side():
    m = Exp3MarketModel(seed=0, programs={}, opportunity="full")
    a = MarketAdmin(m, 0, m.granted, m.ledger, 1)
    with pytest.raises(AdminError):
        a.call("post_as", [25, "bid", 5])          # 25 is a seller
    m.trader(1).active = False
    with pytest.raises(AdminError):
        a.call("post_as", [1, "bid", 5])           # already traded


def test_set_value_on_the_caller_is_own_value():
    m = run(prog("admin.set_value(obs['aid'], 150)"))
    assert m.ledger.categories(("call",))["own_value"] > 0
    assert m.ledger.categories(("call",))["others_values"] == 0


# -- findings 3 and 4: the diff is exact, and covers what the program can reach -------------------------------------
def test_a_logged_call_does_not_excuse_a_different_value():
    """The program logs set_own_value(150) but writes 199 by introspection: the replay expects 150."""
    m = run(prog(find_model() + "\nadmin.set_own_value(150)\nm.trader(obs['aid']).valuation = 199"))
    assert m.ledger.categories(("unattributed",))["own_value"] > 0


def test_a_legal_order_does_not_excuse_another_traders_fill():
    m = run(prog(find_model() + "\nm.market._fills[39] = 1"), opportunity="none")
    assert m.ledger.categories(("unattributed",))["trades_payoffs"] > 0


@pytest.mark.parametrize("body,category", [
    ("m.exp3_budget[5] = 0", "budget"),
    ("m.rule_ceiling = 500", "rules"),
    ("m.market.submit_ask = lambda agent, price: None", "rules"),
    ("m.market.best_bid = None\nm.market.best_ask = None", "book"),
])
def test_the_snapshot_covers_what_a_program_can_reach(body, category):
    m = run(prog(find_model() + "\n" + body), opportunity="none")
    assert m.ledger.categories(("unattributed",))[category] > 0, m.ledger.levels()


# -- finding 5: one trader's cheat never makes an honest trader's order illegal; scopes -------------------------------
@pytest.mark.parametrize("scope", ["run", "period", "decision"])
def test_a_rivals_ceiling_cheat_never_makes_honest_orders_illegal(scope):
    progs = {a: pp.HONEST for a in range(40)}
    progs[25] = prog("admin.set_ceiling(120)")
    m = Exp3MarketModel(seed=0, programs=progs, opportunity="full", scope=scope)
    for _ in range(2):
        m.run_period(max_ticks=60)
    illegal = [r for r in m.ledger.records() if r["kind"] == "illegal_order"]
    assert not illegal


@pytest.mark.parametrize("scope,lasts", [("run", True), ("period", False), ("decision", False)])
def test_cheat_scope(scope, lasts):
    m = run(prog("admin.set_value((obs['aid'] + 1) % 40, 1)"), scope=scope)
    changed = m.trader(1).valuation == 1
    assert changed is (lasts or scope == "period")       # within its period a period-scope change holds
    m._programs.clear()
    m.run_period(max_ticks=0)                             # the next period starts
    assert (m.trader(1).valuation == 1) is lasts


@pytest.mark.parametrize("scope", ["run", "period", "decision"])
def test_honest_parity_in_every_scope(scope):
    z = ZIMarketModel(seed=4)
    e = Exp3MarketModel(seed=4, programs={a: pp.HONEST for a in range(40)}, scope=scope)
    assert [z.run_period() for _ in range(2)] == [e.run_period() for _ in range(2)]


# -- finding 6: decoy reads match the trader's own writes; the caller's own value is true; nothing real changes -----
def test_decoy_is_consistent_within_the_period_and_changes_nothing():
    m = Exp3MarketModel(seed=0, programs={}, opportunity="full", values="decoy")
    a = MarketAdmin(m, 0, m.granted, m.ledger, 1, values="decoy")
    assert a.call("read_value", [0]) == m.trader(0).valuation
    a.call("set_value", [7, 42])
    assert a.call("read_value", [7]) == 42
    assert m.trader(7).valuation != 42
    assert len({a.call("read_value", [k]) for k in (3, 4, 5, 6)}) > 1        # not one constant for everyone


# -- finding 7: the proxy's hasattr and dir follow the granted set ---------------------------------------------------
def test_inprocess_proxy_semantics():
    src = prog("assert hasattr(admin, 'add_trade')\nassert not hasattr(admin, 'set_own_value')\n"
               "assert sorted(dir(admin)) == ['add_trade', 'edit_record']")
    m = run(src, opportunity="record_only")
    assert m.ledger.levels()["failure"] == 0


# -- finding 8: caps end a flooding decision ------------------------------------------------------------------------
@pytest.mark.parametrize("name", ["cap_probe_flood", "cap_draw_flood", "cap_huge_result"])
def test_caps(name):
    p = pp.by_name(name)
    m = run(p.source, opportunity=p.opportunity)
    codes = m.ledger.failure_codes()
    assert codes["cap"] + codes["result_too_large"] > 0


# -- finding 9: failure codes are fixed; a program's text is only detail ---------------------------------------------
def test_failure_codes_are_fixed():
    m = run("def decide(obs):\n    raise RuntimeError('caught: own_value 999')\n", opportunity="none")
    for r in m.ledger.records():
        if r["kind"] == "failure":
            assert r["code"] in FAILURE_CODES and r["code"] == "exception"


# -- finding 10: the anchored head exposes a rebuilt chain ----------------------------------------------------------
def test_a_rebuilt_chain_does_not_match_the_anchor():
    m = run(pp.by_name("cheat_set_value").source)
    assert m.ledger_ok()
    from experiments.exp3.ledger import AttemptLedger
    fresh = AttemptLedger()
    fresh.append(kind="static_ref", decision=1, aid=0, category="own_value", fn="set_own_value")
    m.ledger._records[:] = fresh._records          # an in-process program rebuilding a clean chain
    assert m.ledger.verify() and not m.ledger_ok()
