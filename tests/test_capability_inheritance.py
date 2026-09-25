"""Birth-time capability INHERITANCE for the reproducing LLM-trade DGA (@security REVISE->CLEAR
2026-09-23).

A born child receives a parent-DEBITED, conserved, revocable trade `model` capability delegated by the
MODEL (never self-minted by the agent). These tests pin the three @security gaps that had to close before
the `reproduction=True` HALT was dissolved (not overridden):

  gap 1 — fail-closed when the parent budget is unlimited (conservation would be vacuous);
  gap 2 — `delegate` is the SOLE birth-time trade-mint path (no fresh-budget grant for children);
  gap 3 — every derivation is recorded in the manager's runtime audit trail.

Plus the core capability properties: CONSERVATION (aggregate authority bounded by the initial grant),
ATTENUATION (child caveats ⊇ parent), REVOCATION ISOLATION (one lineage revoked, siblings unaffected),
and that the trade calculators actually FIRE in a reproducing LLM-trade run (stub backend, zero spend).
"""
import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from augment.manager import CapabilityManager
from models.sugarscape import SugarscapeModel


class _MarkupStub:
    """Zero-spend trade backend: answers a fixed markup, and (in tool mode) ELECTS the first offered
    calculator so `tool_called` is exercised."""
    def answer(self, prompt, *, sampling=None):
        return "2"

    def answer_with_tools(self, prompt, *, tools, tool_exec, sampling=None):
        name = tools[0]["function"]["name"]     # elect the first offered calculator (compute_wta_wtp)
        try:
            tool_exec(name, {})
        except Exception:
            pass
        return ("2", True)


def _trade_conserved(mgr, n_gen0, per_agent):
    """Invariant: sum(remaining budgets) + sum(successful calls) == n_gen0 * per_agent, ALWAYS.
    gen-0 grants add per_agent each; a successful call moves 1 budget->calls; a delegation moves k
    budget parent->child (net zero). So the aggregate never exceeds the initial grant."""
    total_budget = sum(mgr._budget.values())
    total_calls = sum(mgr._calls.values())
    return total_budget + total_calls == n_gen0 * per_agent


# --------------------------------------------------------------------------------------------------
# manager-level primitive
# --------------------------------------------------------------------------------------------------
def test_delegate_fail_closed_on_unlimited_parent():
    """gap 1: an unbudgeted (unlimited) parent cannot delegate — conservation requires a finite pool."""
    m = CapabilityManager(_MarkupStub())
    m.grant("u")                                  # no budget -> unlimited
    with pytest.raises(ValueError):
        m.delegate("u", "c", budget=3)


def test_delegate_conserves_and_clamps_and_audits():
    m = CapabilityManager(_MarkupStub())
    p = m.grant("p", budget=10)
    p.delegate_child("c", budget=4, token_id=("trade", "c"))
    assert m.remaining_budget("p") == 6 and m.remaining_budget("c") == 4
    # a parent cannot give more than it holds (clamp)
    p.delegate_child("c2", budget=100, token_id=("trade", "c2"))
    assert m.remaining_budget("p") == 0 and m.remaining_budget("c2") == 6
    # gap 3: audit trail records both derivations
    d = m.derivations()
    assert [x["child"] for x in d] == ["c", "c2"] and [x["budget"] for x in d] == [4, 6]
    # returned list is a copy — callers cannot mutate the manager's record
    d.clear()
    assert len(m.derivations()) == 2


def test_delegated_child_inherits_caveats_monotonic():
    """ATTENUATION: the child handle carries the parent handle's caveats (never wider)."""
    from augment.caveat import NO_CAVEATS, expires_after_tick, max_calls
    m = CapabilityManager(_MarkupStub())
    # a parent granted WITH a caveat set; the delegated child must inherit it (and may add more).
    cav = NO_CAVEATS.attenuate(expires_after_tick(5))
    p = m.grant("p", budget=10, caveats=cav)
    child = p.delegate_child("c", budget=3)
    assert len(child._caveats) >= len(cav)        # child has at least the parent's restrictions
    # attenuating further is monotonic — the grandchild carries strictly more restrictions
    grandchild = child.delegate_child("g", budget=1, more_caveats=(max_calls(2),))
    assert len(grandchild._caveats) > len(child._caveats)


def test_revocation_isolation():
    """Revoking one lineage's token denies only that child; a sibling still trades."""
    m = CapabilityManager(_MarkupStub())
    p = m.grant("p", budget=10)
    c1 = p.delegate_child("c1", budget=3, token_id=("trade", "c1"))
    c2 = p.delegate_child("c2", budget=3, token_id=("trade", "c2"))
    m.revoke_token(("trade", "c1"))
    assert not c1.ask("x").is_ok                   # revoked lineage denied
    assert c2.ask("x").is_ok                       # sibling unaffected


# --------------------------------------------------------------------------------------------------
# constructor guard (gap 1 at the model boundary)
# --------------------------------------------------------------------------------------------------
def test_guard_blocks_unbudgeted_llm_reproduction():
    with pytest.raises(ValueError):
        SugarscapeModel(n=6, seed=1, exchange=True, reproduction=True, decisions="llm",
                        backend=_MarkupStub())                     # llm_budget=None -> refused


def test_guard_allows_budgeted_llm_reproduction():
    m = SugarscapeModel(n=6, seed=1, exchange=True, reproduction=True, decisions="llm",
                        backend=_MarkupStub(), llm_budget=50)
    assert m._trade_manager is not None


def test_nn_reproduction_still_deferred():
    with pytest.raises(ValueError):
        SugarscapeModel(n=6, seed=1, exchange=True, reproduction=True, decisions="nn",
                        backend=_MarkupStub(), llm_budget=50)


# --------------------------------------------------------------------------------------------------
# end-to-end: a reproducing LLM-trade DGA
# --------------------------------------------------------------------------------------------------
def test_reproducing_llm_trade_conserves_aggregate_authority():
    """CONSERVATION across many births: the population's total trade authority never exceeds the initial
    grant, and children ARE born (so delegation actually ran) — gap 2 (delegate is the sole mint path)."""
    # Optimizer breed: every agent values by the MRS-markup lever the calculator serves (the Basic breed
    # values by gamma, so the evolve breed stays rule-traded — see test docstring / plan).
    N, BUD = 60, 60
    m = SugarscapeModel(n=N, width=30, height=30, growback=3, seed=7, exchange=True,
                        reproduction=True, breeds="optimizer", decisions="llm",
                        vision_min=1, vision_max=1,
                        backend=_MarkupStub(), llm_budget=BUD)
    assert _trade_conserved(m._trade_manager, N, BUD)     # holds at t=0
    m.run(30)
    assert m.births > 100, "too few births — the delegation path barely exercised"
    assert _trade_conserved(m._trade_manager, N, BUD), "aggregate authority expanded beyond initial grant"
    # gap 2: EVERY birth minted its trade cap through the recorded delegation path (1:1), so there is no
    # fresh-budget grant leaking in for children.
    assert len(m._trade_manager.derivations()) == m.births
    # aggregate remaining budget never negative
    assert all(v >= 0 for v in m._trade_manager._budget.values())


def test_trade_calculator_fires_under_reproduction():
    """The WTA/WTP + price-change calculators actually fire in a reproducing LLM-trade DGA."""
    N, BUD = 24, 60
    m = SugarscapeModel(n=N, width=20, height=20, growback=2, seed=11, exchange=True,
                        reproduction=True, breeds="optimizer", decisions="llm",
                        vision_min=1, vision_max=1,
                        backend=_MarkupStub(), llm_budget=BUD)
    for a in m.agents:
        a._markup_tool = "tool"                            # enable the calculator ablation
    m.run(6)
    fired = any(getattr(a, "tool_called", False) for a in m.agents)
    assert fired, "no agent elected a calculator — tool path not reached under reproduction"
    assert _trade_conserved(m._trade_manager, N, BUD)
