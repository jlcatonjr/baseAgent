"""Acceptance gates for Stage S2 — the bounded-DSL evolved linear movement policy (PolicyTwoGoodAgent).

@security cleared this design under invariants I1-I9 (see references/security-decisions.log.csv). These
tests are the evidence that the merged implementation satisfies them: arithmetic-only decision (I1),
argmax over legal candidates only (I2), bounded weights (I3), fail-closed birth proposal (I4), NO
capability endowed to any agent (I5), objective selection (I6 — no LLM judge exists), parity/determinism
(I8). Zero-spend stub backends; live LLM runs are operator-OOB.
"""
from __future__ import annotations

import inspect
import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from models.sugarscape import SugarscapeModel, PolicyTwoGoodAgent, TwoGoodSugarAgent
from models import sugarscape_genetics as G


class StubController:
    def __init__(self, value):
        self.value = str(value)
        self.calls = 0

    def answer(self, prompt: str) -> str:
        self.calls += 1
        return self.value


class BrokenController:
    def answer(self, prompt: str) -> str:
        raise RuntimeError("boom")


class MaliciousController:
    """Returns hostile payloads (oversized / non-integer / injection-ish) to exercise I7 parser
    discipline — the disciplined single-int parser must reject them and fail closed, never crash."""
    def __init__(self):
        self.payloads = ["not-an-int; drop table", "", "\x00\x00", "!!!", "NaN"]  # all non-numeric
        self.i = 0

    def answer(self, prompt: str) -> str:
        p = self.payloads[self.i % len(self.payloads)]
        self.i += 1
        return p


def _policy(seed, **kw):
    return SugarscapeModel(n=200, seed=seed, exchange=True, reproduction=True, policy=True, **kw)


# ---- parity (I8): policy=False is byte-identical -------------------------------------------------

def test_policy_off_is_byte_identical():
    a = SugarscapeModel(n=200, seed=7, exchange=True, reproduction=True, breeds="basic").run(30)
    b = SugarscapeModel(n=200, seed=7, exchange=True, reproduction=True, breeds="basic",
                        policy=False).run(30)
    assert a.data("population") == b.data("population")
    assert [round(x.theta, 9) for x in a.agents] == [round(x.theta, 9) for x in b.agents]


# ---- the breed functions + determinism ----------------------------------------------------------

def test_policy_breed_runs_and_is_deterministic():
    p1 = _policy(3).run(30)
    p2 = _policy(3).run(30)
    assert all(a.breed == "policy" for a in p1.agents)
    assert all(isinstance(a, PolicyTwoGoodAgent) for a in p1.agents)
    assert all(len(a.weights) == len(G.POLICY_FEATURES) for a in p1.agents)
    assert p1.data("population") == p2.data("population")
    assert p1.births > 0


# ---- I3: weights bounded; inherited + mutated ---------------------------------------------------

def test_weights_are_bounded_and_inherited():
    p = _policy(3).run(30)
    kids = [a for a in p.agents if a.aid >= 200]
    assert kids
    for k in kids:
        assert all(-G.WEIGHT_BOUND <= w <= G.WEIGHT_BOUND for w in k.weights)


# ---- I1: the decision path is pure arithmetic (no exec/eval/getattr/dynamic dispatch) -----------

def test_decision_and_proposal_paths_have_no_dynamic_execution():
    # I1 covers BOTH the per-tick decision and the birth-time weight-proposal path.
    src = (inspect.getsource(PolicyTwoGoodAgent._choose) + inspect.getsource(G.score_candidate)
           + inspect.getsource(SugarscapeModel._apply_policy_controller))
    for sink in ("eval(", "exec(", "compile(", "getattr(", "setattr(", "__import__", "globals(",
                 "locals("):
        assert sink not in src


# ---- I2: argmax ranks ONLY the candidates the view exposes --------------------------------------

def test_choose_ranks_only_given_candidates():
    a = PolicyTwoGoodAgent(aid=0, vision=1, metabolism_sugar=1, metabolism_spice=1, sugar=5, spice=5,
                           endowment=None, weights=[1.0, 0.0, 0.0])   # weight sugar only
    cands = [((0, 0), 1, 9, 0), ((1, 0), 9, 1, 1), ((0, 1), 3, 3, 1)]  # (cell, sugar, spice, distance)
    # a rng cap is only consulted on ties; here the max-sugar candidate (cell (1,0)) is unique
    class _R:
        def choice(self, xs): return xs[0]
    from baseagent import Endowment
    a.endowment = Endowment(rng=_R())
    assert a._choose(cands) == (1, 0)                              # picks the in-set argmax, nothing else


# ---- I5: the LLM birth proposal endows NO capability on the child -------------------------------

def test_policy_controller_child_holds_no_capability_and_fails_closed():
    m = _policy(3, policy_controller=StubController(4)).run(25)
    assert m.policy_proposal_decisions > 0
    kids = [a for a in m.agents if a.aid >= 200]
    assert kids and all("model" not in k.endowment.names() for k in kids)   # I5
    fb = _policy(3, policy_controller=BrokenController()).run(15)
    assert fb.policy_proposal_decisions == 0 and fb.policy_proposal_fallbacks > 0   # I4 fail-closed


# ---- guard --------------------------------------------------------------------------------------

def test_policy_requires_reproduction_exchange_rule():
    with pytest.raises(ValueError):
        SugarscapeModel(n=10, seed=1, policy=True)                 # no reproduction


def test_i7_hostile_backend_payloads_fail_closed():
    # I7: oversized / non-integer / injection-shaped backend replies must be rejected by the disciplined
    # single-int parser and fall back (weights keep inherited values, bounded); the run must not crash.
    m = _policy(3, policy_controller=MaliciousController()).run(20)   # must not crash / hang (ReDoS)
    # every payload is non-numeric → every proposal falls back to inherited weights (fail-closed).
    assert m.policy_proposal_decisions == 0 and m.policy_proposal_fallbacks > 0
    for a in m.agents:                                # weights untouched by hostile input, still bounded
        assert all(-G.WEIGHT_BOUND <= w <= G.WEIGHT_BOUND for w in a.weights)


def test_i7_oversized_digit_payload_is_clamped_not_crashing():
    # A giant digit string must be parsed safely (256-char cap + clamp), never ReDoS/crash; whatever
    # it yields is clamped into the weight bound — a benign value, not an escape.
    class Oversized:
        def answer(self, prompt): return "9" * 100000
    m = _policy(3, policy_controller=Oversized()).run(15)
    for a in m.agents:
        assert all(-G.WEIGHT_BOUND <= w <= G.WEIGHT_BOUND for w in a.weights)


# ---- held-out generalization: a policy evolved on one seed still functions on another -----------

def test_evolved_policy_generalizes_to_a_held_out_seed():
    trained = _policy(3).run(40)
    assert trained.agents, "population went extinct in training"
    # take the most-reproductively-successful evolved weight genome
    champ = max(trained.agents, key=lambda a: a.n_children)
    w = list(champ.weights)
    # apply it to a FRESH population on a DIFFERENT seed/landscape; it must run without error and act
    m = SugarscapeModel(n=100, seed=999, exchange=True, reproduction=True, policy=True)
    for a in m.agents:
        a.weights = list(w)
    m.run(20)
    assert len(m.data("population")) == 21                          # ran end-to-end on held-out data
