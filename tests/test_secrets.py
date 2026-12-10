"""Acceptance gates for the app-tier secrets broker (serve/secrets.py, OP2 / A2 reference).

These prove the broker's cooperative-path behaviour AND — per the serve/ convention — its honest
ceiling: the mandated reflection-bypass test shows the secret IS reachable in-process, so nothing here
implies an address-space guarantee the app tier cannot provide. No credential-shaped literal is
committed; fake secrets are built at runtime.
"""
import pytest

from serve.secrets import (
    BrokeredBackend, EnvSecretProvider, FileSecretProvider, RedactedSecret,
    SecretsBroker, SecretUnavailable,
)

# built at runtime — never a committed credential-shaped literal, and not a serve/egress DLP shape
FAKE_SECRET = "broker-cred-" + "9" * 12
SECRET_ID = "backend_api"


class AuthBackend:
    """A reference backend that refuses to answer until a credential is set — so a test can prove the
    broker actually authenticated the call, and prove fail-closed means no unauthenticated answer."""

    def __init__(self):
        self.credential = None
        self.calls = []

    def set_credential(self, value):
        self.credential = value

    def answer(self, prompt: str) -> str:
        if not self.credential:
            raise RuntimeError("unauthenticated call reached the backend")
        self.calls.append(prompt)
        return f"ok:{prompt}"


def _broker(env, monkeypatch):
    for k, v in env.items():
        monkeypatch.setenv("SECRET_" + k, v)
    return SecretsBroker(EnvSecretProvider())


def test_broker_injects_credential_and_backend_answers(monkeypatch):
    be = AuthBackend()
    broker = _broker({SECRET_ID: FAKE_SECRET}, monkeypatch)
    bb = BrokeredBackend(be, broker, SECRET_ID)
    assert bb.answer("hello") == "ok:hello"
    assert be.credential == FAKE_SECRET          # the brokered credential reached the backend
    assert be.calls == ["hello"]


def test_redacted_handle_never_renders_the_value(monkeypatch):
    broker = _broker({SECRET_ID: FAKE_SECRET}, monkeypatch)
    h = broker.handle(SECRET_ID)
    assert isinstance(h, RedactedSecret)
    assert FAKE_SECRET not in repr(h) and FAKE_SECRET not in str(h)
    assert "redacted" in repr(h).lower()
    assert h.reveal() == FAKE_SECRET             # value available only via explicit reveal (host path)


def test_missing_secret_fails_closed_no_unauthenticated_call(monkeypatch):
    be = AuthBackend()
    broker = SecretsBroker(EnvSecretProvider())  # env not set
    bb = BrokeredBackend(be, broker, SECRET_ID)
    with pytest.raises(SecretUnavailable) as ei:
        bb.answer("hello")
    assert FAKE_SECRET not in str(ei.value)      # message never leaks a value
    assert be.calls == [] and be.credential is None   # backend never touched


def test_rotation_is_observed_on_next_call(monkeypatch):
    be = AuthBackend()
    broker = _broker({SECRET_ID: FAKE_SECRET}, monkeypatch)
    bb = BrokeredBackend(be, broker, SECRET_ID)
    bb.answer("a")
    assert be.credential == FAKE_SECRET
    rotated = "broker-cred-" + "7" * 12
    monkeypatch.setenv("SECRET_" + SECRET_ID, rotated)   # provider value changes
    bb.answer("b")
    assert be.credential == rotated              # per-call read picked up the rotation


def test_revoke_fails_closed(monkeypatch):
    be = AuthBackend()
    broker = _broker({SECRET_ID: FAKE_SECRET}, monkeypatch)
    bb = BrokeredBackend(be, broker, SECRET_ID)
    bb.answer("a")
    broker.revoke(SECRET_ID)
    with pytest.raises(SecretUnavailable):
        bb.answer("b")


def test_access_log_records_id_and_time_never_value(monkeypatch):
    seen = []
    broker = SecretsBroker(EnvSecretProvider(), on_access=lambda sid, ts: seen.append((sid, ts)))
    monkeypatch.setenv("SECRET_" + SECRET_ID, FAKE_SECRET)
    broker.reveal(SECRET_ID)
    broker.reveal(SECRET_ID)
    assert [sid for sid, _ in broker.accesses] == [SECRET_ID, SECRET_ID]
    assert [sid for sid, _ in seen] == [SECRET_ID, SECRET_ID]
    assert all(FAKE_SECRET != sid for sid, _ in broker.accesses)   # value never in the log


def test_file_provider_fails_closed_when_missing(tmp_path):
    broker = SecretsBroker(FileSecretProvider(str(tmp_path)))
    with pytest.raises(SecretUnavailable):
        broker.reveal(SECRET_ID)
    (tmp_path / SECRET_ID).write_text(FAKE_SECRET, encoding="utf-8")
    assert broker.reveal(SECRET_ID) == FAKE_SECRET


def test_no_auth_hook_fails_closed(monkeypatch):
    class BareBackend:
        def answer(self, prompt): return prompt
    broker = _broker({SECRET_ID: FAKE_SECRET}, monkeypatch)
    bb = BrokeredBackend(BareBackend(), broker, SECRET_ID)  # no set_credential, no auth callable
    with pytest.raises(SecretUnavailable):
        bb.answer("hello")


# == MANDATED BYPASS / NEGATIVE TEST — the broker is NOT a boundary in-process ======================
def test_secret_is_reachable_by_reflection(monkeypatch):
    """The honest ceiling: a secret resolved into this process is in the agent's address space. An
    in-process adversary reaches it by reflection through the broker/provider — the broker prevents
    accidental logging, not an attacker. Address-space exclusion (W8) needs Layers B/C, ABSENT here.
    Mirrors tests/test_serve.py::test_egress_is_bypassable_by_reflection."""
    be = AuthBackend()
    broker = _broker({SECRET_ID: FAKE_SECRET}, monkeypatch)
    bb = BrokeredBackend(be, broker, SECRET_ID)
    bb.answer("hi")
    # reflection reaches the secret three ways — none of which the app tier can prevent:
    assert bb._broker.reveal(bb._secret_id) == FAKE_SECRET     # via the broker object
    assert bb._broker._provider.get(SECRET_ID) == FAKE_SECRET  # via the provider
    assert be.credential == FAKE_SECRET                        # it landed on the backend in-process


# == P1.2 — credential-injection concurrency contract ==============================================
def test_auth_path_passes_secret_per_call_no_shared_state(monkeypatch):
    """The concurrency-safe `auth` path passes the secret PER CALL and stores nothing on the inner, so
    two calls for different secrets over a SHARED inner cannot cross credentials."""
    monkeypatch.setenv("SECRET_a", "AAA"); monkeypatch.setenv("SECRET_b", "BBB")
    broker = SecretsBroker(EnvSecretProvider())
    seen = []
    auth = lambda inner, prompt, secret: (seen.append(secret), f"{secret}:{prompt}")[1]
    shared_inner = object()  # never mutated — the auth path carries the secret per call
    bb_a = BrokeredBackend(shared_inner, broker, "a", auth=auth)
    bb_b = BrokeredBackend(shared_inner, broker, "b", auth=auth)
    assert bb_a.answer("x") == "AAA:x"
    assert bb_b.answer("y") == "BBB:y"
    assert seen == ["AAA", "BBB"]   # each call carried its own secret; no shared state on the inner


def test_set_credential_fallback_shares_mutable_state(monkeypatch):
    """Honest-ceiling demonstration (finding #2): the set_credential fallback stores the credential on
    the SHARED inner, so a later different-secret call overwrites it. Under concurrency this is a TOCTOU
    credential-bleed; the safe path is `auth` (above) or `require_auth`."""
    monkeypatch.setenv("SECRET_a", "AAA"); monkeypatch.setenv("SECRET_b", "BBB")
    broker = SecretsBroker(EnvSecretProvider())
    inner = AuthBackend()  # one shared inner
    BrokeredBackend(inner, broker, "a").answer("x")
    assert inner.credential == "AAA"
    BrokeredBackend(inner, broker, "b").answer("y")
    assert inner.credential == "BBB"   # A's credential was overwritten on the shared inner — the hazard


def test_require_auth_refuses_the_single_threaded_fallback(monkeypatch):
    """`require_auth=True` fails closed rather than take the single-threaded set_credential path — the
    right setting for a shared-process concurrent deployment."""
    monkeypatch.setenv("SECRET_a", "AAA")
    broker = SecretsBroker(EnvSecretProvider())
    inner = AuthBackend()  # has set_credential, but require_auth forbids that fallback
    bb = BrokeredBackend(inner, broker, "a", require_auth=True)  # no auth callable supplied
    with pytest.raises(SecretUnavailable):
        bb.answer("x")
    assert inner.calls == []   # never reached the backend (fail-closed)
