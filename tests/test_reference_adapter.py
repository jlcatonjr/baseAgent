"""Acceptance gates for the OP6 reference backend adapter SHAPE (augment/backends/reference_adapter.py).

These prove the honest defaults of the SHAPE — it holds no backend and no credential — AND, per the
serve/ convention, its ceiling: a secret handed to the auth seam is used for the call only and is never
parked on the adapter (mirror of the reflection-honesty note in serve/secrets.py). No credential-shaped
literal is committed; the synthetic auth marker is built at runtime.

Nothing here wires a real backend or claims T6 / host-as-TCB is anything but bounded, never closed.
"""
import pytest

from augment.backends.reference_adapter import NotConfigured, ReferenceBackendAdapter
from augment.manager import AskError, CapabilityManager

# built at runtime — never a committed credential-shaped literal
FAKE_CRED = "adapter-cred-" + "7" * 12


class RecordingTransport:
    """A configured fake transport (SEAM 1 injection): records what it was called with and returns a
    string, so a test can prove a wired adapter answers and that a credential reached the request as a
    local parameter (not via adapter state)."""

    def __init__(self):
        self.calls = []

    def request(self, endpoint, prompt, credential):
        self.calls.append((endpoint, prompt, credential))
        return f"ok:{prompt}"


class BoomTransport:
    """A transport that always raises — to prove the adapter lets transport errors PROPAGATE so the
    manager fails closed to backend-unavailable."""

    def request(self, endpoint, prompt, credential):
        raise RuntimeError("endpoint unreachable")


# -- default: unconfigured SHAPE refuses ------------------------------------------------------------

def test_default_adapter_raises_not_configured():
    adapter = ReferenceBackendAdapter()
    with pytest.raises(NotConfigured):
        adapter.answer("hello")


def test_default_adapter_holds_no_backend_or_credential():
    adapter = ReferenceBackendAdapter()
    # __slots__ has no credential field by design; there is nowhere to park a secret.
    assert "credential" not in ReferenceBackendAdapter.__slots__
    assert not any("cred" in s.lower() for s in ReferenceBackendAdapter.__slots__)
    assert not hasattr(adapter, "__dict__")  # slots-only: cannot grow an ad-hoc credential attribute


# -- configured fake answers via answer() -----------------------------------------------------------

def test_configured_adapter_returns_string_via_answer():
    transport = RecordingTransport()
    adapter = ReferenceBackendAdapter(endpoint="reference://endpoint", transport=transport)
    out = adapter.answer("hi")
    assert isinstance(out, str) and out == "ok:hi"
    # answer() carries no credential — auth is applied by BrokeredBackend, not here.
    assert transport.calls == [("reference://endpoint", "hi", None)]


def test_configured_subclass_returns_string_via_answer():
    class FixedAdapter(ReferenceBackendAdapter):
        def answer(self, prompt: str) -> str:
            return f"fixed:{prompt}"

    assert FixedAdapter().answer("q") == "fixed:q"


# -- auth seam: the secret is used for the call, never stored ---------------------------------------

def test_authorize_passes_credential_to_request_only():
    transport = RecordingTransport()
    adapter = ReferenceBackendAdapter(endpoint="reference://endpoint", transport=transport)
    # mimic BrokeredBackend(auth=adapter.authorize): inner is the adapter, secret is per-call
    out = adapter.authorize(adapter, "hi", FAKE_CRED)
    assert out == "ok:hi"
    assert transport.calls == [("reference://endpoint", "hi", FAKE_CRED)]  # reached the request


def test_authorize_never_stores_the_secret_on_the_adapter():
    transport = RecordingTransport()
    adapter = ReferenceBackendAdapter(endpoint="reference://endpoint", transport=transport)
    adapter.authorize(adapter, "hi", FAKE_CRED)
    # the secret is nowhere on the adapter's (slots-only) state — reflection cannot pull it back
    for slot in ReferenceBackendAdapter.__slots__:
        assert getattr(adapter, slot, None) != FAKE_CRED
    assert not hasattr(adapter, "__dict__")


# -- fail-closed: transport error propagates -> manager returns backend-unavailable -----------------

def test_transport_error_propagates_as_raise():
    adapter = ReferenceBackendAdapter(endpoint="reference://endpoint", transport=BoomTransport())
    with pytest.raises(RuntimeError):
        adapter.answer("hi")


def test_manager_fails_closed_on_unconfigured_adapter():
    # The mediation seam is unchanged: a raising backend surfaces as backend-unavailable, not a crash.
    mgr = CapabilityManager(ReferenceBackendAdapter())
    access = mgr.grant("agent-a")
    result = access.ask("hello")
    assert not result.is_ok
    assert result.error.kind == AskError.BACKEND_UNAVAILABLE
