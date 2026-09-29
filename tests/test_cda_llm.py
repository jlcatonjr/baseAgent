"""P4 opt-in LLM tier of CDAMarketModel (mirrors ZIMarketModel): zero spend, scripted backend."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from models.cda.model import CDAMarketModel
from models.zi_traders import LLMTrader, ZIMarketModel, make_schedule

VALUES = [110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12]
COSTS = [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108]


class ScriptedBackend:
    """Answers every prompt with a fixed string and records the prompts it was asked."""

    def __init__(self, answer="60"):
        self.answer_text, self.prompts = answer, []

    def answer(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.answer_text


def kevin(**kw):
    return CDAMarketModel((VALUES, COSTS), institution="kevin_cda", seed=4, c_min=10, v_max=110, **kw)


def test_llm_without_backend_fails_closed():
    with pytest.raises(ValueError):
        CDAMarketModel(llm_agents=True)
    with pytest.raises(ValueError):
        CDAMarketModel(institution="call", llm_agents=True, backend=ScriptedBackend())


@pytest.mark.parametrize("seed", [0, 3])
def test_llm_off_leaves_golden_identity(seed):
    ref = ZIMarketModel(seed=seed)
    ours = CDAMarketModel(make_schedule(), seed=seed, llm_agents=False)
    assert json.dumps([ref.run_period() for _ in range(5)]) == json.dumps([ours.run_period() for _ in range(5)])
    assert ours._manager is None and not any(isinstance(t, LLMTrader) for t in ours.agents)


@pytest.mark.parametrize("institution", ["harness", "kevin_cda"])
def test_llm_on_mediated_asks_happen(institution):
    be = ScriptedBackend("60")
    m = CDAMarketModel((VALUES, COSTS), institution=institution, seed=4, c_min=10, v_max=110,
                       llm_agents=True, backend=be)
    assert all(isinstance(t, LLMTrader) and "model" in t.endowment.names() for t in m.agents)
    m.run(2)
    assert be.prompts, "no mediated ask reached the backend"
    assert m.llm_decisions > 0
    m.assert_llm_ran()
    assert m.trace().to_dict()["metadata"]["llm_agents"] is True


def test_llm_refusal_falls_back_fail_closed():
    """With a one-call budget per trader, later asks are refused by the mediation layer and the trader falls back
    to its in-range ZI draw; the no-loss constraint still holds for every trade."""
    be = ScriptedBackend("60")
    m = kevin(llm_agents=True, backend=be, llm_budget=1)
    m.run(3)
    assert m.llm_decisions > 0 and m.fallback_decisions > 0
    assert len(be.prompts) <= len(m.agents)                    # at most one mediated call per trader
    vals = {a.aid: a.valuation for a in m.agents}
    for t in m.market.trades:
        assert vals[t["seller"]] <= t["price"] <= vals[t["buyer"]]


def test_llm_fraction_draws_only_when_on_and_custom_class_is_used():
    class MyLLM(LLMTrader):
        __slots__ = ()

    m = kevin(llm_agents=0.5, backend=ScriptedBackend(), llm_agent_cls=MyLLM)
    kinds = {type(t) for t in m.agents}
    assert MyLLM in kinds and len(kinds) == 2                   # a mix; the LLM class is the one passed in
