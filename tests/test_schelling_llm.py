"""LLM tier for Schelling (models/schelling.py) — zero spend, fake backend.

Proves the relocation TARGET can be LLM-chosen while the happiness rule / move radius stay model-owned;
every failure falls back to the random Schelling move; the H4 detector distinguishes a real LLM run from
a silent fallback; and `llm_agents=False` leaves the plain model untouched.
"""
import pytest

from models.schelling import LLMSchellingAgent, SchellingAgent, SchellingModel


class FakeBackend:
    def __init__(self, answer="0", raise_exc=False):
        self._answer, self._raise = answer, raise_exc

    def answer(self, prompt: str) -> str:
        if self._raise:
            raise RuntimeError("backend down")
        return self._answer


def test_llm_without_backend_raises():
    with pytest.raises(ValueError):
        SchellingModel(width=10, height=10, seed=1, llm_agents=True)


def test_llm_off_is_plain():
    a = SchellingModel(width=20, height=20, seed=3).run(10)
    b = SchellingModel(width=20, height=20, seed=3, llm_agents=False).run(10)
    assert a.data("segregation") == b.data("segregation")
    assert a._manager is None
    assert all(not isinstance(ag, LLMSchellingAgent) for ag in a.agents)


def test_llm_run_decides_and_asserts():
    m = SchellingModel(width=20, height=20, seed=2, llm_agents=True, backend=FakeBackend("0")).run(8)
    assert m.llm_decisions > 0
    m.assert_llm_ran()


def test_always_failing_is_detected():
    m = SchellingModel(width=20, height=20, seed=2, llm_agents=True,
                       backend=FakeBackend(raise_exc=True)).run(8)
    assert m.llm_decisions == 0 and m.fallback_decisions > 0
    with pytest.raises(AssertionError):
        m.assert_llm_ran()


def test_llm_choice_is_always_a_legal_empty_cell():
    # An out-of-range index must fall back to a legal empty cell (never an illegal relocation).
    m = SchellingModel(width=16, height=16, seed=5, llm_agents=True, backend=FakeBackend("100000"))
    moved = 0
    for a in m.agents:
        if not isinstance(a, LLMSchellingAgent) or a.happy():
            continue
        # _choose_move() takes no argument since the uniform cross-substrate decision (options = STAY plus up
        # to 8 nearby empty cells from census.candidate_social_counts()); the rule fallback is a random one of
        # those candidate cells, never STAY.
        candidates = [c for (c, _s, _o) in a.cap("census").candidate_social_counts()][:8]
        if not candidates:
            continue
        chosen = a._choose_move()
        assert chosen in candidates
        assert a.decided_by == "default"
        moved += 1
    assert moved > 0  # exercised at least one unhappy LLM agent


def test_llm_agent_holds_no_rule_parameter_cap():
    m = SchellingModel(width=10, height=10, seed=1, llm_agents=True, backend=FakeBackend("0"))
    a = next(ag for ag in m.agents if isinstance(ag, LLMSchellingAgent))
    assert set(a.endowment.names()) == {"census", "rng", "model"}
    for param in ("threshold", "radius", "move_radius"):
        with pytest.raises(Exception):
            a.cap(param)
