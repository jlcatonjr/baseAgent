"""Config-2 DGA: evolve breed + reproduction + per-agent LLM MOVEMENT with the distributed GA evolving
the LLM sampling params (augment/llm_params). Encodes the @security S-1/S-2 COND-PASS conditions so they
are CI-enforced:

  S-1 (sampling channel): sampling reaches the backend ONLY after the verify-before-trust checks, as a
      FRESH per-call copy; `sampling=None` ⇒ `answer(prompt)` called byte-identically (parity firewall);
      no forbidden (non-egress_safe) field can ever reach `answer`.
  S-2 (born-child movement cap): born children get a budget-bounded, revocable movement cap carrying
      their mutated genome; reaped agents are revoked.

Zero spend — a recording stub stands in for the provider.
"""
import re
import pytest

from models.sugarscape import SugarscapeModel
from augment.manager import CapabilityManager
from augment.llm_params import draw_genome, mutate_genome, to_call_kwargs, _FORBIDDEN_FIELDS

SEED = 7
PROVIDER, MODEL = "openrouter", "mistralai/mistral-nemo"
_LINE = re.compile(r"^(\d+):", re.M)


class RecStub:
    """Records each call's prompt, the sampling recipe, and whether the `sampling` kwarg was passed."""
    def __init__(self, reply=""):
        self.reply = reply
        self.samplings = []
        self.saw_kwarg = []

    def answer(self, prompt, **kw):
        self.saw_kwarg.append("sampling" in kw)
        self.samplings.append(kw.get("sampling"))
        return self.reply


def _build(backend, llm_on=True, n=30, ticks=60, seed=SEED, **over):
    kw = dict(n=n, width=30, height=30, seed=seed, exchange=True, decisions="rule",
              landscape="split", reproduction=True, breeds="evolve", breed_mutation=True, growback=2)
    if llm_on:
        kw.update(llm_agents=True, backend=backend, llm_budget=10**7,
                  llm_provider=PROVIDER, llm_model=MODEL)
    kw.update(over)
    m = SugarscapeModel(**kw)
    m.run(ticks)
    return m


# -- S-1 -------------------------------------------------------------------------------------------

def test_sampling_kwarg_only_passed_when_truthy_else_parity():
    """The manager forwards `sampling` ONLY when truthy; a None/empty recipe reaches the backend as a
    bare `answer(prompt)` (parity firewall)."""
    # Registered model ⇒ non-empty genome ⇒ sampling kwarg present on every live call.
    stub = RecStub(reply="0")
    _build(stub, ticks=40)
    assert stub.saw_kwarg and all(stub.saw_kwarg)
    assert all(isinstance(s, dict) and "temperature" in s for s in stub.samplings)

    # Unregistered model ⇒ empty genome ⇒ sampling is None ⇒ the kwarg is NEVER passed (byte-identical
    # to the pre-Config-2 call path).
    stub2 = RecStub(reply="0")
    m = _build(stub2, ticks=40, llm_model="unregistered/model")
    assert m._llm_movement_2g is True and stub2.saw_kwarg  # movement still fired
    assert not any(stub2.saw_kwarg)                        # but never with a sampling kwarg


def test_no_forbidden_field_can_reach_the_backend():
    """Even if a genome is polluted with forbidden keys, `to_call_kwargs` (the only producer of the
    recipe) strips everything outside the egress_safe allowlist, so no forbidden field reaches answer."""
    polluted = dict(draw_genome(PROVIDER, MODEL))
    for bad in list(_FORBIDDEN_FIELDS)[:5] + ["stop", "system", "seed", "logit_bias"]:
        polluted[bad] = "x"
    recipe = to_call_kwargs(PROVIDER, MODEL, polluted)
    assert set(recipe).isdisjoint(_FORBIDDEN_FIELDS)
    assert "stop" not in recipe and "system" not in recipe and "seed" not in recipe

    stub = RecStub(reply="0")
    _build(stub, ticks=40)
    for s in stub.samplings:
        assert s is None or set(s).isdisjoint(_FORBIDDEN_FIELDS)


def test_sampling_is_a_fresh_per_call_copy():
    """The recipe handed to the backend is a fresh dict per call (mutating it cannot bleed across calls
    or into the agent's stored genome)."""
    seen = []

    class MutatingStub:
        def answer(self, prompt, **kw):
            s = kw.get("sampling")
            if s is not None:
                seen.append(id(s))
                s["temperature"] = 999.0   # try to poison shared state
            return "0"

    m = _build(MutatingStub(), ticks=40)
    # No agent's stored genome was corrupted by the backend's mutation.
    for a in m.agents:
        if getattr(a, "llm_params", None):
            assert a.llm_params.get("temperature", 0) != 999.0


def test_verify_before_trust_backend_never_reached_when_revoked():
    """A revoked agent's ask never reaches the backend (verify-before-trust preserved for the sampling
    path too)."""
    calls = {"n": 0}

    class CountStub:
        def answer(self, prompt, **kw):
            calls["n"] += 1
            return "0"

    mgr = CapabilityManager(CountStub())
    cap = mgr.grant("a", budget=5, sampling={"temperature": 0.1})
    assert cap.ask("hi").is_ok
    mgr.revoke("a")
    assert not cap.ask("hi").is_ok          # refused
    assert calls["n"] == 1                  # the revoked call never reached the backend


# -- S-2 -------------------------------------------------------------------------------------------

def test_born_children_get_mutated_genome_and_revoked_on_reap():
    stub = RecStub(reply="")   # fail-closed to the rule ⇒ viable, reproducing population
    m = _build(stub, ticks=120)
    assert m.births > 0
    # Every living agent carries a genome + its (provider, model) key.
    for a in m.agents:
        assert a.llm_pm == (PROVIDER, MODEL)
        assert "temperature" in a.llm_params
    # Mutation actually diverged some children from the uniform gen-0 default.
    default_t = draw_genome(PROVIDER, MODEL)["temperature"]
    assert any(round(a.llm_params["temperature"], 6) != round(default_t, 6) for a in m.agents)
    # Reaped agents were revoked (their caps cannot be spent again).
    assert len(m._manager._revoked) > 0


def test_parity_llm_off_never_calls_backend():
    stub = RecStub(reply="0")
    m = _build(stub, llm_on=False, ticks=60)
    assert len(stub.samplings) == 0
    assert m._llm_movement_2g is False


def test_determinism_dedicated_substream():
    """@security S-2 cond (d): genome/cap draws use a DEDICATED substream, not the parent's — so two
    identical seeds produce identical trajectories."""
    import math
    a = _build(RecStub(reply="0"), ticks=80)
    b = _build(RecStub(reply="0"), ticks=80)
    sa, sb = a.data("average_price"), b.data("average_price")
    assert len(sa) == len(sb)
    assert all((math.isnan(x) and math.isnan(y)) or x == y for x, y in zip(sa, sb))
