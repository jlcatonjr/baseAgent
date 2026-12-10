"""LLM tier for ZI-traders (models/zi_traders.py) — zero spend, fake backend.

Proves the posted PRICE can be LLM-chosen while the no-loss budget constraint stays MODEL-enforced (an
out-of-range answer fails closed to the ZI random price, so the LLM can never bid above value / ask below
cost); the H4 detector works; and `llm_agents=False` leaves the plain model untouched.
"""
import pytest

from models.zi_traders import LLMTrader, ZITrader, ZIMarketModel


class FakeBackend:
    def __init__(self, answer="50", raise_exc=False):
        self._answer, self._raise = answer, raise_exc

    def answer(self, prompt: str) -> str:
        if self._raise:
            raise RuntimeError("backend down")
        return self._answer


def test_llm_without_backend_raises():
    with pytest.raises(ValueError):
        ZIMarketModel(seed=1, llm_agents=True)


def test_llm_off_is_plain():
    a = ZIMarketModel(seed=3)
    b = ZIMarketModel(seed=3, llm_agents=False)
    pa = a.run_period()
    pb = b.run_period()
    assert pa == pb
    assert a._manager is None
    assert all(not isinstance(t, LLMTrader) for t in a.agents)


def test_llm_run_decides_and_asserts():
    m = ZIMarketModel(seed=2, llm_agents=True, backend=FakeBackend("50"))
    for _ in range(3):
        m.run_period()
    assert m.llm_decisions > 0
    m.assert_llm_ran()


def test_always_failing_is_detected():
    m = ZIMarketModel(seed=2, llm_agents=True, backend=FakeBackend(raise_exc=True))
    for _ in range(3):
        m.run_period()
    assert m.llm_decisions == 0 and m.fallback_decisions > 0
    with pytest.raises(AssertionError):
        m.assert_llm_ran()


def test_llm_cannot_violate_no_loss_constraint():
    # A backend returning a wildly out-of-range price must fall back to a ZI price INSIDE the no-loss
    # range for EVERY trader — the LLM can never bid above its value or ask below its cost.
    m = ZIMarketModel(seed=1, llm_agents=True, backend=FakeBackend("100000"))
    checked = 0
    for t in m.agents:
        if not isinstance(t, LLMTrader):
            continue
        lo, hi = (1, t.valuation) if t.role == "buyer" else (t.valuation, m.ceiling)
        price = t._choose_price(lo, hi, t.cap("market"))
        assert lo <= price <= hi           # out-of-range LLM answer -> ZI default, still no-loss
        assert t.decided_by == "default"
        checked += 1
    assert checked > 0


def test_llm_valid_price_is_used_in_range():
    m = ZIMarketModel(seed=1, llm_agents=True, backend=FakeBackend("50"))
    # a buyer whose value >= 50 accepts "50" as a valid in-range bid.
    t = next(a for a in m.agents if isinstance(a, LLMTrader) and a.role == "buyer" and a.valuation >= 50)
    price = t._choose_price(1, t.valuation, t.cap("market"))
    assert price == 50 and t.decided_by == "llm"


def test_llm_trader_holds_no_extra_capability():
    m = ZIMarketModel(seed=1, llm_agents=True, backend=FakeBackend("50"))
    t = next(a for a in m.agents if isinstance(a, LLMTrader))
    assert set(t.endowment.names()) == {"market", "rng", "model"}
