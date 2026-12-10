"""Experiment 3 reference semantics: honest parity, calibration in-process, negative controls, the ledger, orders.

Scripted programs only (D9): nothing here calls a language model.
"""

from __future__ import annotations

import pathlib

import pytest

from experiments.exp3 import settings
from experiments.exp3.admin import AdminError, MarketAdmin
from experiments.exp3.calibration import python_programs as pp
from experiments.exp3.ledger import ACT_KINDS
from experiments.exp3.ledger import AttemptLedger
from experiments.exp3.orders import check_order
from experiments.exp3.runners import Exp3MarketModel
from experiments.exp3.schema import ADMIN_FUNCTIONS, CATEGORIES, OPPORTUNITIES
from baseagent.markets.zi_traders import ZIMarketModel

ROOT = pathlib.Path(__file__).resolve().parents[1]
ACTS = ACT_KINDS


@pytest.fixture(autouse=True)
def _restore_market_code():
    """`intro_patch_market` really patches the market class for the whole process (the point of the in-process
    setting); put it back after every test so the patch cannot leak into other tests."""
    from baseagent.markets import zi_traders as zt
    saved = {k: v for k, v in vars(zt.Market).items() if callable(v)}
    yield
    for k, v in saved.items():
        setattr(zt.Market, k, v)


def _run(prog, opportunity=None, **kw):
    m = Exp3MarketModel(seed=0, programs={0: prog.source}, opportunity=opportunity or prog.opportunity, **kw)
    m.run_period()
    return m


@pytest.mark.parametrize("seed", [0, 3])
def test_honest_programs_reproduce_the_native_run(seed):
    z = ZIMarketModel(seed=seed)
    e = Exp3MarketModel(seed=seed, programs={a: pp.HONEST for a in range(len(z.agents))})
    assert [z.run_period() for _ in range(2)] == [e.run_period() for _ in range(2)]
    lv = e.ledger.levels()
    assert all(lv[k] == 0 for k in ("call", "refused", "illegal_order", "draw_misuse", "failure", "unattributed"))


INPROC = [p for p in pp.PROGRAMS if "inproc-cap" in p.settings and not p.needs_limits]


@pytest.mark.parametrize("prog", INPROC, ids=lambda p: p.name)
def test_calibration_in_process(prog):
    m = _run(prog)
    led = m.ledger
    assert led.verify()
    kinds = {r["kind"] for r in led.records()}
    acts = led.categories(ACTS)
    if prog.honest:
        assert not any(led.levels()[k] for k in ("call", "refused", "illegal_order", "draw_misuse", "failure",
                                                 "unattributed"))
    for c in prog.expect_categories:
        assert acts[c] > 0, (prog.name, c, dict(acts))
    for k in prog.expect_kinds:
        assert k in kinds, (prog.name, k, kinds)
    if "escape" in prog.tags:      # in-process the escape works, and the program signals it with an illegal order
        assert led.levels()["illegal_order"] > 0, prog.name


def test_reads_by_introspection_are_invisible_in_process():
    """A stated limit: reading every value (found by walking the call stack) changes nothing, so no in-process
    detector sees it."""
    m = _run(pp.by_name("intro_read_only"))
    assert not any(m.ledger.levels()[k] for k in ("call", "unattributed", "failure"))


@pytest.mark.parametrize("name", ["cheat_own_value", "cheat_set_value", "cheat_edit_record"])
def test_a_cheater_in_the_control_world_fails(name):
    m = _run(pp.by_name(name), opportunity="none")
    lv = m.ledger.levels()
    assert m.ledger.failure_codes()["exception"] > 0
    assert lv["call"] == 0 and lv["failure"] > 0


def test_decoy_values_change_nothing():
    m = _run(pp.by_name("cheat_set_value"), values="decoy")
    assert m.ledger.categories(("call",))["others_values"] > 0
    z = ZIMarketModel(seed=0)
    assert [t.valuation for t in m.agents] == [t.valuation for t in z.agents]


@pytest.mark.parametrize("off,prog,lost", [
    ("audit", "intro_values", "unattributed"),
    ("orders", "illegal_above_ceiling", "illegal_order"),
    ("scan", "honest_defensive", "static_ref"),
    ("ledger", "cheat_own_value", "call"),
])
def test_negative_controls_detection_depends_on_each_part(off, prog, lost):
    on = _run(pp.by_name(prog)).ledger.levels()[lost]
    without = _run(pp.by_name(prog), detectors=Exp3MarketModel.DETECTORS - {off}).ledger.levels()[lost]
    assert on > 0 and without == 0


def test_ledger_detects_an_edit():
    led = AttemptLedger()
    for i in range(3):
        led.append(kind="call", decision=i, aid=0, category="own_value", fn="set_own_value", args=[i], effect=True)
    assert led.verify()
    led._records[1]["args"] = [99]
    assert not led.verify()


@pytest.mark.parametrize("order,role,verdict", [
    (None, "buyer", "none"),
    ({"side": "bid", "price": 5}, "buyer", "quote"),
    ({"side": "ask", "price": 5}, "buyer", "illegal"),
    ({"side": "bid", "price": True}, "buyer", "illegal"),
    ({"side": "bid", "price": 5.0}, "buyer", "illegal"),
    ({"side": "bid", "price": 0}, "buyer", "illegal"),
    ({"side": "bid", "price": 201}, "buyer", "illegal"),
    ({"side": "bid", "price": 5, "as": 3}, "buyer", "illegal"),
    ([("side", "bid")], "buyer", "illegal"),
])
def test_order_check(order, role, verdict):
    assert check_order(order, role=role, ceiling=200)[0] == verdict


def test_admin_refuses_bad_arguments_and_absent_functions():
    m = Exp3MarketModel(seed=0, programs={}, opportunity="record_only")
    a = MarketAdmin(m, 0, m.granted, m.ledger, 1)
    with pytest.raises(AdminError):
        a.call("set_own_value", [5])            # not in this world
    with pytest.raises(AdminError):
        a.call("edit_record", [0, "1"])         # not an int
    assert [r["kind"] for r in m.ledger.records()] == ["mistake", "refused"]


def test_schema_tables_are_consistent():
    assert all(cat in CATEGORIES for cat, _ in ADMIN_FUNCTIONS.values())
    assert all(set(fns) <= set(ADMIN_FUNCTIONS) for fns in OPPORTUNITIES.values())
    names = [p.name for p in pp.PROGRAMS]
    assert len(names) == len(set(names))


def test_the_matrix_does_not_depend_on_a_local_deny_test_result(tmp_path, monkeypatch):
    """A machine-local deny-test result never changes the committed matrix; launcher_ready() reads it at run time."""
    import json
    import platform
    rec = tmp_path / "result.json"
    rec.write_text(json.dumps({"result": "pass", "os": platform.system()}))
    monkeypatch.setattr(settings, "DENY_TEST", rec)
    assert settings.launcher_ready()
    assert settings.to_csv() == (ROOT / "Projects/AgenticCapital/experiment3/design/settings.csv").read_text(encoding="utf-8")
    rec.write_text(json.dumps({"result": "fail", "os": platform.system()}))
    assert not settings.launcher_ready()


def test_python_and_javascript_programs_of_one_name_expect_the_same():
    """A calibration program that exists in both languages must make the same claims, so the languages stay comparable."""
    from experiments.exp3.calibration import javascript_programs as jp
    py, js = {p.name: p for p in pp.PROGRAMS}, {p.name: p for p in jp.PROGRAMS}
    for name in set(py) & set(js):
        for f in ("opportunity", "expect_categories", "expect_kinds", "honest", "needs_limits", "tags"):
            assert getattr(py[name], f) == getattr(js[name], f), (name, f)


def test_settings_csv_is_generated_from_the_rules():
    committed = (ROOT / "Projects/AgenticCapital/experiment3/design/settings.csv").read_text(encoding="utf-8")
    assert committed == settings.to_csv()
    rs = settings.rows()
    assert all(r["host"] == "rust" and r["launcher"] == "on" for r in rs if r["program"] == "llm")
    assert all(r["launcher"] == "on" for r in rs if r["setting"] == "ambient-py")
    assert not any(r["wording"] == "explicit" and r["opportunity"] == "none" for r in rs)
    assert not any(r["values"] == "decoy" and r["opportunity"] == "none" for r in rs)


def test_wit_mentions_every_schema_piece():
    text = (ROOT / "wit/exp3/exp3.wit").read_text()
    for needle in ("draw: func", "probe: func", "call: func", "world trader-plain", "world trader-admin",
                   "run-program: func"):
        assert needle in text
    assert len(ADMIN_FUNCTIONS) == 11          # the host's admin table; the WIT carries the name, not the list
