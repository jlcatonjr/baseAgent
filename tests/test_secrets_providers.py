"""Acceptance gates for the production-shaped SecretProviders (serve/secrets_providers.py, OP2 / A2).

These prove the Vault and systemd-creds providers' cooperative-path behaviour — inject, fail-closed,
rotation, revocation — AND, per the serve/ convention, their honest ceiling: the mandated
reflection-bypass test shows the secret IS reachable in-process, so nothing here implies an address-space
guarantee the app tier cannot provide (that is W8 / OP4, operator-OOB, ABSENT in-session).

No credential-shaped literal is committed: every fake secret is built at runtime and injected into a fake
source, and each is prefixed so it matches none of serve/egress.py's DLP fingerprints
(AKIA…/sk-…/ghp_…/xox…/PEM). No real Vault, no network, no real systemd mount is touched.
"""
import secrets as _secrets

import pytest

from serve.secrets import BrokeredBackend, SecretsBroker, SecretUnavailable
from serve.secrets_providers import SystemdCredsProvider, VaultSecretProvider

SECRET_ID = "backend_api"


def _mk_secret(tag: str = "vault") -> str:
    """Build a fresh, non-credential-shaped fake secret at runtime (never a committed literal, never a
    serve/egress DLP shape)."""
    return f"{tag}-cred-" + _secrets.token_hex(8)


class FakeVault:
    """In-memory stand-in for a Vault KV transport — no network. Values are injected at runtime via
    `put`. `read` returns the stored KV mapping, `None` for an absent path, and raises when marked
    unreachable, exercising each fail-closed branch of VaultSecretProvider."""

    def __init__(self) -> None:
        self._store: dict[str, dict] = {}
        self.reachable = True
        self.reads: list[str] = []

    def put(self, path: str, value: str) -> None:
        self._store[path] = {"data": {"data": {"value": value}}}  # KV-v2 envelope

    def delete(self, path: str) -> None:
        self._store.pop(path, None)

    def read(self, path: str) -> object:
        self.reads.append(path)
        if not self.reachable:
            raise ConnectionError("vault unreachable")
        return self._store.get(path)


class AuthBackend:
    """A reference backend that refuses to answer until a credential is set — lets a test prove the broker
    actually authenticated the call, and that fail-closed means no unauthenticated answer."""

    def __init__(self) -> None:
        self.credential = None
        self.calls: list[str] = []

    def set_credential(self, value) -> None:
        self.credential = value

    def answer(self, prompt: str) -> str:
        if not self.credential:
            raise RuntimeError("unauthenticated call reached the backend")
        self.calls.append(prompt)
        return f"ok:{prompt}"


def _vault_broker(vault: FakeVault, mount: str = "secret") -> SecretsBroker:
    return SecretsBroker(VaultSecretProvider(vault, mount=mount))


# == VaultSecretProvider ============================================================================
def test_vault_provider_injects_credential_and_backend_answers():
    secret = _mk_secret()
    vault = FakeVault()
    vault.put("secret/" + SECRET_ID, secret)
    bb = BrokeredBackend(AuthBackend(), _vault_broker(vault), SECRET_ID)
    assert bb.answer("hello") == "ok:hello"
    assert bb._inner.credential == secret          # the brokered credential reached the backend
    assert vault.reads == ["secret/" + SECRET_ID]   # resolved through the pluggable transport


def test_vault_missing_path_fails_closed():
    be = AuthBackend()
    bb = BrokeredBackend(be, _vault_broker(FakeVault()), SECRET_ID)  # nothing put
    with pytest.raises(SecretUnavailable):
        bb.answer("hello")
    assert be.calls == [] and be.credential is None  # backend never touched


def test_vault_unreachable_transport_fails_closed():
    secret = _mk_secret()
    vault = FakeVault()
    vault.put("secret/" + SECRET_ID, secret)
    vault.reachable = False                          # transport raises on read
    be = AuthBackend()
    bb = BrokeredBackend(be, _vault_broker(vault), SECRET_ID)
    with pytest.raises(SecretUnavailable) as ei:
        bb.answer("hello")
    assert secret not in str(ei.value)               # message never leaks a value
    assert be.calls == []


def test_vault_empty_value_fails_closed():
    vault = FakeVault()
    vault.put("secret/" + SECRET_ID, "")             # present but empty
    broker = _vault_broker(vault)
    with pytest.raises(SecretUnavailable):
        broker.reveal(SECRET_ID)


def test_vault_rotation_observed_on_next_call():
    first = _mk_secret("rotA")
    vault = FakeVault()
    vault.put("secret/" + SECRET_ID, first)
    be = AuthBackend()
    bb = BrokeredBackend(be, _vault_broker(vault), SECRET_ID)
    bb.answer("a")
    assert be.credential == first
    rotated = _mk_secret("rotB")
    vault.put("secret/" + SECRET_ID, rotated)        # operator rotates at the source
    bb.answer("b")
    assert be.credential == rotated                  # per-call read picked up the rotation


def test_vault_revoke_fails_closed():
    vault = FakeVault()
    vault.put("secret/" + SECRET_ID, _mk_secret())
    broker = _vault_broker(vault)
    bb = BrokeredBackend(AuthBackend(), broker, SECRET_ID)
    bb.answer("a")
    broker.revoke(SECRET_ID)
    with pytest.raises(SecretUnavailable):
        bb.answer("b")


def test_vault_accepts_flat_string_transport():
    """A transport that returns the raw string (not a KV mapping) also resolves — the unwrap is
    envelope-tolerant."""
    class FlatVault:
        def __init__(self, value): self._value = value
        def read(self, path): return self._value
    secret = _mk_secret("flat")
    broker = SecretsBroker(VaultSecretProvider(FlatVault(secret)))
    assert broker.reveal(SECRET_ID) == secret


# == SystemdCredsProvider ===========================================================================
def test_systemd_creds_reads_explicit_mount(tmp_path):
    secret = _mk_secret("sysd")
    (tmp_path / SECRET_ID).write_text(secret + "\n", encoding="utf-8")  # trailing newline stripped
    broker = SecretsBroker(SystemdCredsProvider(str(tmp_path)))
    assert broker.reveal(SECRET_ID) == secret


def test_systemd_creds_reads_from_env(monkeypatch, tmp_path):
    secret = _mk_secret("sysd")
    (tmp_path / SECRET_ID).write_text(secret, encoding="utf-8")
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", str(tmp_path))
    broker = SecretsBroker(SystemdCredsProvider())   # resolves the mount from the systemd env var
    assert broker.reveal(SECRET_ID) == secret


def test_systemd_creds_no_directory_fails_closed(monkeypatch):
    monkeypatch.delenv("CREDENTIALS_DIRECTORY", raising=False)
    broker = SecretsBroker(SystemdCredsProvider())   # no directory, env unset
    with pytest.raises(SecretUnavailable):
        broker.reveal(SECRET_ID)


def test_systemd_creds_missing_file_fails_closed(tmp_path):
    broker = SecretsBroker(SystemdCredsProvider(str(tmp_path)))  # dir exists, file does not
    with pytest.raises(SecretUnavailable):
        broker.reveal(SECRET_ID)


def test_systemd_creds_empty_file_fails_closed(tmp_path):
    (tmp_path / SECRET_ID).write_text("   \n", encoding="utf-8")  # whitespace only → empty
    broker = SecretsBroker(SystemdCredsProvider(str(tmp_path)))
    with pytest.raises(SecretUnavailable):
        broker.reveal(SECRET_ID)


# == MANDATED BYPASS / NEGATIVE TEST — the providers are NOT a boundary in-process ==================
def test_secret_is_reachable_by_reflection():
    """The honest ceiling: a secret resolved through a production-shaped provider is STILL in the agent's
    address space. An in-process adversary reaches it by reflection through the broker, the provider, the
    fake transport's store, and the backend — none of which the app tier can prevent. Address-space
    exclusion (W8) needs Layers B/C (per-tenant WASM/OS, OP4), ABSENT here. This provider is
    cooperative-safe, not adversary-safe; it does not close T6. Mirrors
    tests/test_secrets.py::test_secret_is_reachable_by_reflection."""
    secret = _mk_secret()
    vault = FakeVault()
    vault.put("secret/" + SECRET_ID, secret)
    broker = _vault_broker(vault)
    be = AuthBackend()
    bb = BrokeredBackend(be, broker, SECRET_ID)
    bb.answer("hi")
    # reflection reaches the secret four ways — none of which the app tier can prevent:
    assert bb._broker.reveal(bb._secret_id) == secret            # via the broker object
    assert bb._broker._provider.get(SECRET_ID) == secret         # via the provider
    assert bb._broker._provider._transport._store["secret/" + SECRET_ID]["data"]["data"]["value"] == secret
    assert be.credential == secret                               # it landed on the backend in-process
