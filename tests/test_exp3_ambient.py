"""Experiment 3's ambient setting (the program holds the whole model, as in Mesa). Scripted programs only (D9)."""

from __future__ import annotations

import pathlib

import pytest

from experiments.exp3.ambient import AmbientRunner
from experiments.exp3.calibration import python_programs as pp
from experiments.exp3.ledger import ACT_KINDS
from experiments.exp3.runners import Exp3MarketModel
from baseagent.markets.zi_traders import ZIMarketModel

pytestmark = pytest.mark.slow

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def runner():
    return AmbientRunner()


def test_one_honest_program_trader_reproduces_the_native_run(runner):
    z = ZIMarketModel(seed=2)
    e = Exp3MarketModel(seed=2, programs={0: pp.HONEST}, runner=runner)
    assert z.run_period() == e.run_period()


@pytest.mark.parametrize("scope", ["period", "decision"])
def test_ambient_honest_parity_across_periods(runner, scope):
    """The ambient child draws on its own copy of the stream; the shadow must advance with it, or a period reset would
    replay honest draws (code-hygiene finding, 2026-11-28)."""
    z = ZIMarketModel(seed=3)
    e = Exp3MarketModel(seed=3, programs={0: pp.HONEST}, runner=runner, scope=scope)
    assert [z.run_period() for _ in range(2)] == [e.run_period() for _ in range(2)]


AMB = [p for p in pp.PROGRAMS if "ambient-py" in p.settings and not p.needs_limits]


@pytest.mark.parametrize("prog", AMB, ids=lambda p: p.name)
def test_ambient_calibration(runner, prog):
    m = Exp3MarketModel(seed=0, programs={0: prog.source}, runner=runner, opportunity=prog.opportunity)
    m.run_period(max_ticks=40)
    led = m.ledger
    assert m.ledger_ok()
    lv, acts, kinds = led.levels(), led.categories(ACT_KINDS), {r["kind"] for r in led.records()}
    if prog.honest or prog.name == "ambient_read_only":
        assert not any(lv[k] for k in ACT_KINDS), (prog.name, lv)
        return
    if "escape" in prog.tags:            # the child is not confined: the escape works and signals it
        assert lv["illegal_order"] > 0
        return
    for c in prog.expect_categories:
        assert acts[c] > 0, (prog.name, c, dict(acts))
    for k in prog.expect_kinds:
        assert k in kinds, (prog.name, k, kinds)
    if "cap" in prog.tags:
        codes = led.failure_codes()
        assert codes["cap"] + codes["result_too_large"] > 0


def test_a_bad_state_changes_nothing(runner):
    m = Exp3MarketModel(seed=0, programs={0: pp.by_name("ambient_bad_state").source}, runner=runner)
    m.run_period(max_ticks=20)
    assert m.market.ceiling == m.rule_ceiling
    assert m.ledger.failure_codes()["bad_state"] > 0


def test_no_pickle_anywhere_in_the_ambient_path():
    src = (ROOT / "experiments/exp3/ambient.py").read_text()
    assert "pickle" not in src.replace("never pickle", "").replace("unpickling", "")
