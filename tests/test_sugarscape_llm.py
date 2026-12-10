"""Acceptance gates for the Sugarscape LLM movement tier (models/sugarscape.py, step-1 plumbing).

Zero spend: a FAKE `ModelBackend` stands in for Goose/OpenRouter. Proves (a) an LLM agent's choice is
always a legal candidate; (b) any backend failure degrades to the deterministic Rule-M default
(fail-closed); (c) POLA — the LLM cannot touch a movement parameter; (d) the H4 detector distinguishes a
real LLM run from a silent all-fallback run; (e) `llm_agents=False` leaves the plain model untouched.
"""
import pytest

from models.sugarscape import (
    LLMSugarAgent, SugarAgent, SugarscapeModel, rule_m_choice,
)


class FakeBackend:
    """A `ModelBackend` (`answer(prompt)->str`). Returns a scripted answer, or raises to simulate an
    always-failing backend. `index` mode returns the given index string for every call."""

    def __init__(self, answer="0", raise_exc=False):
        self._answer, self._raise = answer, raise_exc
        self.calls = 0

    def answer(self, prompt: str) -> str:
        self.calls += 1
        if self._raise:
            raise RuntimeError("backend down")
        return self._answer


# -- fail-closed: no backend but llm requested -----------------------------------------------------

def test_llm_agents_without_backend_raises():
    with pytest.raises(ValueError):
        SugarscapeModel(n=20, seed=1, llm_agents=True)  # backend=None


# -- plain model is untouched ----------------------------------------------------------------------

def test_llm_off_is_plain_and_deterministic():
    a = SugarscapeModel(n=60, seed=7).run(15)
    b = SugarscapeModel(n=60, seed=7, llm_agents=False).run(15)
    assert a.data("population") == b.data("population")
    assert a._manager is None and b._manager is None
    assert all(not isinstance(ag, LLMSugarAgent) for ag in a.agents)


# -- H4 detector: a real LLM run vs a silent all-fallback run ---------------------------------------

def test_llm_run_actually_decides_and_asserts():
    m = SugarscapeModel(n=40, seed=3, llm_agents=True, backend=FakeBackend("0")).run(10)
    assert m.llm_decisions > 0            # the LLM path actually executed
    assert m.fallback_rate() == 0.0       # a valid "0" every time -> never fell back
    m.assert_llm_ran()                    # H4: does not raise


def test_always_failing_backend_is_detected_not_silent():
    m = SugarscapeModel(n=40, seed=3, llm_agents=True, backend=FakeBackend(raise_exc=True)).run(10)
    assert m.llm_decisions == 0 and m.fallback_decisions > 0
    assert m.fallback_rate() == 1.0
    with pytest.raises(AssertionError):
        m.assert_llm_ran()                # H4: silent no-op is caught, not hidden


def test_garbage_backend_falls_back_but_runs():
    m = SugarscapeModel(n=40, seed=3, llm_agents=True, backend=FakeBackend("not an index")).run(8)
    assert m.llm_decisions == 0 and m.fallback_decisions > 0  # unparseable -> Rule-M default


# -- fraction: a mix of LLM and plain agents -------------------------------------------------------

def test_fraction_mixes_llm_and_plain():
    m = SugarscapeModel(n=200, seed=5, llm_agents=0.5, backend=FakeBackend("0"))
    n_llm = sum(1 for a in m.agents if isinstance(a, LLMSugarAgent))
    assert 0 < n_llm < 200                # roughly half, definitely a mix


# -- POLA: the LLM choice is always a legal candidate; params are not in the agent's reach ----------

def test_llm_choice_is_always_a_legal_candidate():
    # A backend returning a wildly out-of-range index must NOT move the agent off the candidate set.
    m = SugarscapeModel(n=30, seed=2, llm_agents=True, backend=FakeBackend("100000"))
    for a in m.agents:
        if not isinstance(a, LLMSugarAgent):
            continue
        view = a.cap("sugar")
        candidates = [c for c, _s, _d in view.look()]
        chosen = a._choose(view.look())
        assert chosen in candidates       # fell back to Rule M -> still a legal candidate
        assert a.decided_by == "default"


def test_llm_agent_holds_no_movement_parameter_capability():
    m = SugarscapeModel(n=10, seed=1, llm_agents=True, backend=FakeBackend("0"))
    a = next(ag for ag in m.agents if isinstance(ag, LLMSugarAgent))
    # its endowment grants only sugar (scoped view), rng, and model — never vision/metabolism/growback.
    assert set(a.endowment.names()) == {"sugar", "rng", "model"}
    for param in ("vision", "metabolism", "growback"):
        with pytest.raises(Exception):
            a.cap(param)


def test_llm_valid_choice_matches_encoded_index():
    # A backend returning "1" makes every LLM agent pick candidate index 1 when one exists.
    m = SugarscapeModel(n=30, seed=4, llm_agents=True, backend=FakeBackend("1"))
    a = next(ag for ag in m.agents if isinstance(ag, LLMSugarAgent))
    cands = a.cap("sugar").look()
    if len(cands) > 1:
        assert a._choose(cands) == cands[1][0] and a.decided_by == "llm"
