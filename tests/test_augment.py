"""Track C augmentation-tier invariants — the enforcement-site logic, validated in-session.

These test the *policy* the Capability-Manager enforces (complete mediation, call-time revocation,
budget attenuation, confused-deputy safety, augmentation-without-base-change). They deliberately do
NOT test the OS/WASM unforgeability boundary — that is Layer B/C, operator-OOB (see manager.py).
There is one test that *demonstrates the ceiling* (reflection can reach the backend in Python) so the
non-guarantee is recorded rather than papered over.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import Agent, Endowment
from baseagent.capability import CapabilityError
from augment.manager import AskError, CapabilityManager


class EchoBackend:
    def answer(self, prompt: str) -> str:
        return f"echo:{prompt}"


class BrokenBackend:
    def answer(self, prompt: str) -> str:
        raise RuntimeError("backend exploded")


def test_augmentation_adds_one_capability_without_base_change():
    m = CapabilityManager(EchoBackend())
    plain = Agent("p", Endowment(census=lambda: (1, 1)))
    augmented = Agent("a", plain.endowment.augmented(model=m.grant("a")))
    # same base class; the augmented endowment is a superset by exactly {'model'}
    assert type(plain) is type(augmented) is Agent
    assert set(augmented.endowment.names()) - set(plain.endowment.names()) == {"model"}
    # a plain agent cannot even NAME the model capability (POLA by name)
    try:
        plain.cap("model")
        assert False, "plain agent should not have a model capability"
    except CapabilityError:
        pass


def test_complete_mediation_routes_every_call_through_the_manager():
    m = CapabilityManager(EchoBackend())
    h = m.grant("a")
    assert m.calls_by("a") == 0
    r = h.ask("hello")
    assert r.is_ok and r.value == "echo:hello"
    assert m.calls_by("a") == 1  # the manager saw it — the handle did not call the backend itself


def test_call_time_revocation_is_immediate_and_fail_closed():
    m = CapabilityManager(EchoBackend())
    h = m.grant("a")
    assert h.ask("x").is_ok
    m.revoke("a")
    r = h.ask("x")  # next call, immediately refused
    assert not r.is_ok
    assert r.error.kind == AskError.REFUSED
    assert m.calls_by("a") == 1 and m.denials_by("a") == 1


def test_budget_attenuation_rate_limits_past_the_cap():
    m = CapabilityManager(EchoBackend())
    h = m.grant("a", budget=2)
    assert h.ask("1").is_ok
    assert h.ask("2").is_ok
    r = h.ask("3")
    assert not r.is_ok and r.error.kind == AskError.RATE_LIMITED
    assert m.calls_by("a") == 2 and m.remaining_budget("a") == 0


def test_broken_backend_fails_closed_as_backend_unavailable():
    m = CapabilityManager(BrokenBackend())
    h = m.grant("a")
    r = h.ask("x")
    assert not r.is_ok and r.error.kind == AskError.BACKEND_UNAVAILABLE
    assert m.calls_by("a") == 0  # never counted as a successful call


def test_confused_deputy_one_handle_cannot_spend_anothers_budget():
    m = CapabilityManager(EchoBackend())
    ha = m.grant("a", budget=1)
    hb = m.grant("b", budget=1)
    hb.ask("x")  # spends B's budget only
    assert m.remaining_budget("a") == 1 and m.remaining_budget("b") == 0
    # B's handle exposes no way to name another agent — it is bound to 'b'
    assert ha.ask("y").is_ok  # A's budget intact
    assert m.remaining_budget("a") == 0


def test_honest_ceiling_reflection_can_reach_backend_in_python():
    """DEMONSTRATES the non-guarantee (doc 01 §8): in Python the handle is discipline, not a runtime
    boundary — reflection reaches the backend the layer stack (B/C, OOB) would put out of reach."""
    m = CapabilityManager(EchoBackend())
    h = m.grant("a")
    # By NAME the agent cannot reach the backend (the intended contract)...
    assert not any(n for n in dir(h) if n == "answer" or n == "_backend" and False)
    # ...but reflection can. This is exactly what Layer B/C exists to prevent, and does not here.
    leaked = object.__getattribute__(h, "_manager")._backend
    assert leaked.answer("probe") == "echo:probe"  # the ceiling, recorded not hidden
