"""serve/secrets_providers.py — production-shaped SecretProviders (OP2 / operational-plane A2 reference).

⚠ APP-TIER REFERENCE, NOT A BOUNDARY — read this before believing it protects a credential. These
providers extend `serve.secrets.SecretProvider` with the *shapes* a real deployment fills in (a Vault
KV backend, a systemd-creds mount). They keep a credential out of the *cooperative* agent's scope, and
they fail closed. They do **not** remove the secret from the process address space.

A secret resolved through either provider **is in the agent's address space**: an in-process adversary
reaches it by reflection (`brokered._broker.reveal(id)`, `broker._provider.get(id)`, the transport's
in-memory store, the inner backend's credential) exactly as `tests/test_secrets_providers.py`'s mandated
bypass test reaches it. That makes the secret *cooperative-safe*, not *adversary-safe*.

The real guarantee — the secret is simply *not in the agent's address space* — is **operator-OOB, W8**
(host-tcb hardening: the agent runs in its own WASM instance / OS process, Layers B/C), and rides on
`per-tenant-sandbox` (OP4). ABSENT in-session. Wiring either provider to a *real* Vault (AppRole/token
auth, TLS, lease renewal) or a real systemd `LoadCredential=` mount is likewise operator-OOB and needs a
recorded PROVISIONAL `@security` clearance (C-5) first.

None of this closes T6 (LLM-endpoint exfiltration stays ⛔ bounded, never closed) and none of it is a
secrets boundary. It bounds *cooperative* credential handling and gives a real deployment a shape to fill.

Design (mirrors the choices already in `serve/secrets.py`):
- Both implement the EXISTING `SecretProvider` Protocol (`def get(self, secret_id) -> str`) and slot into
  the EXISTING `SecretsBroker` / `BrokeredBackend` unchanged (INNERMOST, downstream of egress DLP).
- The Vault transport is a PLUGGABLE seam: production passes an HTTP-KV client; tests pass an in-memory
  fake. No Vault SDK is imported here, so the reference has no network dependency to smoke-test.
- `SystemdCredsProvider` is a thin specialization of `FileSecretProvider` keyed on the systemd-creds
  contract (`$CREDENTIALS_DIRECTORY/<secret_id>`).
- Fail-closed everywhere: unreachable transport / missing key / empty value → `SecretUnavailable`. The
  message names the `secret_id` only, never the value.
"""
from __future__ import annotations

import os
from typing import Protocol, runtime_checkable

from serve.secrets import FileSecretProvider, SecretUnavailable


@runtime_checkable
class VaultTransport(Protocol):
    """The pluggable seam a `VaultSecretProvider` reads through. Production supplies an HTTP-KV client;
    tests supply an in-memory fake. `read(path)` returns the stored object for `path` (a str value, or a
    KV-style mapping), `None` when the path is absent, and *raises* when the backend is unreachable —
    all three of which the provider turns into a fail-closed outcome, never a blank credential."""

    def read(self, path: str) -> object: ...


class VaultSecretProvider:
    """Reads a secret value from a Vault-style KV store through a pluggable `transport`. The transport is
    injected (not constructed here), so this reference has no Vault SDK dependency and no network to reach
    — the real transport, its auth, and its TLS are operator-OOB.

    The path is `mount/[path_prefix/]secret_id`. The transport may return either the raw string value or a
    KV mapping; a mapping is unwrapped through the common KV-v2 envelope (`{"data": {"data": {...}}}`) and
    the configured `field` (default ``"value"``) is extracted. Anything that is missing, empty, non-string,
    or that makes the transport raise becomes `SecretUnavailable(secret_id)` — fail-closed, value never in
    the message. NOT A BOUNDARY: the resolved value is reflection-reachable in-process (see module header).
    """

    def __init__(self, transport: VaultTransport, *, mount: str = "secret",
                 path_prefix: str = "", field: str = "value") -> None:
        self._transport = transport
        self._mount = mount
        self._prefix = path_prefix
        self._field = field

    def _path(self, secret_id: str) -> str:
        return "/".join(p for p in (self._mount, self._prefix, secret_id) if p)

    @staticmethod
    def _unwrap(raw: object, field: str) -> object:
        """Pull the value out of a KV mapping (handling the KV-v2 `data.data` envelope), or return a raw
        scalar unchanged."""
        if not isinstance(raw, dict):
            return raw
        data = raw
        # KV v2 nests the payload under data.data; unwrap up to two levels defensively.
        for _ in range(2):
            inner = data.get("data")
            if isinstance(inner, dict):
                data = inner
            else:
                break
        return data.get(field)

    def get(self, secret_id: str) -> str:
        path = self._path(secret_id)
        try:
            raw = self._transport.read(path)
        except SecretUnavailable:
            raise  # already fail-closed with an id-only message
        except Exception as exc:  # unreachable transport, auth failure, timeout → fail closed
            raise SecretUnavailable(f"secret {secret_id!r}: vault transport unreachable") from exc
        if raw is None:
            raise SecretUnavailable(f"secret {secret_id!r} not present at its vault path")
        value = self._unwrap(raw, self._field)
        if not isinstance(value, str) or not value:
            raise SecretUnavailable(f"secret {secret_id!r} resolved empty from vault")
        return value


class SystemdCredsProvider(FileSecretProvider):
    """Reads a secret from a systemd credentials mount: `$CREDENTIALS_DIRECTORY/<secret_id>`. A unit with
    `LoadCredential=`/`ImportCredential=` gets this directory pointed at a tmpfs the service manager owns;
    this provider is a thin specialization of `FileSecretProvider` keyed on that contract.

    The directory is resolved **per call** (from `directory` if given, else the `env_var` — default
    ``CREDENTIALS_DIRECTORY``) so a late-set mount is observed. An unresolved directory, a missing file, or
    an empty file all fail closed via `SecretUnavailable` — never a blank credential. NOT A BOUNDARY: the
    file's contents land in this process and are reflection-reachable (see module header).
    """

    def __init__(self, directory: str | None = None, *, env_var: str = "CREDENTIALS_DIRECTORY") -> None:
        self._explicit = directory
        self._env_var = env_var
        super().__init__(directory or "")

    def get(self, secret_id: str) -> str:
        directory = self._explicit if self._explicit is not None else os.environ.get(self._env_var)
        if not directory:
            raise SecretUnavailable(
                f"secret {secret_id!r}: no systemd credentials directory (${self._env_var} unset)")
        self._dir = directory  # feed the resolved mount to FileSecretProvider.get
        return super().get(secret_id)
