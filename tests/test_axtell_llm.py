"""Axtell P2 firm-choice LLM seam (models/axtell_firms.py): parity-when-off, fail-closed to the
mechanical choice, per-activation H4 accounting, and a decisive success path. Zero-spend stubs only.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pytest

from models.axtell_firms import AxtellAgent, AxtellModel, LLMFirmAgent, ModelParams


class FixedStub:
    """Always returns index 0 = the current firm (stay) — always a legal choice."""

    def answer(self, prompt: str) -> str:
        return "0"


class RefusingStub:
    """Always refuses (empty) → every decision fails closed to the mechanical argmax-welfare pick."""

    def answer(self, prompt: str) -> str:
        return ""


P = ModelParams(n_max=60)


def _dist(seed, periods=8, **kw):
    m = AxtellModel(seed=seed, params=P, **kw)
    for _ in range(periods):
        m.run_period()
    return sorted(m.firm_sizes().values(), reverse=True), m


def test_off_is_default_and_deterministic():
    d1, m1 = _dist(1)
    d2, _ = _dist(1)
    assert d1 == d2                                   # deterministic given seed
    assert m1._manager is None                        # off path pulls no manager
    assert all(type(a) is AxtellAgent for a in m1.agents)


def test_explicit_off_matches_default():
    # llm_agents=False must not perturb the RNG stream vs the default construction (P0 byte-identical).
    d_default, _ = _dist(3)
    d_off, _ = _dist(3, llm_agents=False)
    assert d_default == d_off


def test_failclosed_refusing_backend_matches_plain():
    # The fail-closed default IS the plain AxtellAgent behaviour (argmax welfare, same private tie-break
    # draw), so a fully-refusing LLM run is byte-identical to the plain run at the same seed.
    d_plain, _ = _dist(5)
    d_llm, m = _dist(5, llm_agents=True, backend=RefusingStub())
    assert d_llm == d_plain
    assert m.llm_decisions == 0 and m.fallback_decisions > 0
    with pytest.raises(AssertionError):
        m.assert_llm_ran()                            # H4: configured but zero LLM decisions


def test_success_path_decides_and_changes_dynamics():
    d_plain, _ = _dist(5)
    d_llm, m = _dist(5, llm_agents=True, backend=FixedStub())
    assert m.llm_decisions > 0                        # H4 satisfied — the tier actually decided
    m.assert_llm_ran()                                # does not raise
    assert all(type(a) is LLMFirmAgent for a in m.agents)
    # "always stay" suppresses migration → firms never grow → distribution differs from plain.
    assert d_llm != d_plain


def test_llm_set_without_backend_fails_closed():
    with pytest.raises(ValueError):
        AxtellModel(seed=1, params=P, llm_agents=True)
