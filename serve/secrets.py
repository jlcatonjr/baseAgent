"""serve/secrets.py — app-tier secrets-broker reference (roadmap item OP2 / operational-plane A2).

⚠ APP-TIER REFERENCE, NOT A BOUNDARY — read this before believing it protects a credential. The broker
keeps a backend credential out of the *cooperative* agent's scope: it is resolved host-side, injected
into the outbound call by `BrokeredBackend`, and never placed in the agent's `ModelAccess` handle or in
a prompt. BUT a secret resolved into this process **is in the agent's address space**: an in-process
adversary reaches it by reflection (`brokered._broker.reveal(id)`, the provider, or the inner backend's
credential) exactly as `tests/test_serve.py`'s reflection-bypass test reaches the raw backend. The real
guarantee — the secret is simply *not in the agent's address space* — is **operator-OOB** (host-tcb
hardening W8: the agent runs in its own WASM instance / OS process, Layers B/C, ABSENT in-session).
`tests/test_secrets.py` includes a mandated bypass test that reaches the secret in-process, on purpose.

This bounds *cooperative* credential handling and gives a real deployment a shape to fill (swap the
provider for Vault / systemd-creds). It does **not** close T6 (LLM-endpoint exfiltration stays ⛔
bounded-never-closed) and it is **not** a secrets boundary.

Design choices (per the adversarial audit):
- secrets are read **per call** from the provider, so a rotation or revocation takes effect on the next
  call (no once-captured closure value);
- fail-closed everywhere — a missing/empty/revoked secret raises `SecretUnavailable` and a brokered call
  never proceeds unauthenticated;
- the secret value is **never** rendered by `repr`/`str`, put in an exception message, or embedded in a
  prompt, and is **not** registered as an egress-DLP fingerprint (that would duplicate the secret into a
  second location and echo its prefix through block messages — a disclosure surface, and trivially
  bypassed, so near-worthless as a T6 control; `serve/egress.py` already scans outbound payloads).
"""
from __future__ import annotations

import os
import time
from typing import Callable, Protocol


class SecretUnavailable(Exception):
    """Raised when a secret cannot be resolved — missing, empty, or revoked. Fail-closed: the broker
    never returns a blank credential, and a `BrokeredBackend` call never proceeds unauthenticated. The
    message names the secret_id only, never the value."""


class SecretProvider(Protocol):
    """Where secret *values* actually live. The reference ships env/file providers; a real deployment
    implements this against Vault / systemd-creds / a cloud secrets manager (operator-OOB)."""

    def get(self, secret_id: str) -> str: ...


class EnvSecretProvider:
    """Reference/dev provider: reads `PREFIX + secret_id` from the environment. Not for production — an
    env var is readable by anything in the process; a real provider fetches from a broker out-of-band."""

    def __init__(self, prefix: str = "SECRET_") -> None:
        self._prefix = prefix

    def get(self, secret_id: str) -> str:
        val = os.environ.get(self._prefix + secret_id)
        if not val:
            raise SecretUnavailable(f"secret {secret_id!r} not set in env ({self._prefix}{secret_id})")
        return val


class FileSecretProvider:
    """Reads a secret from `directory/secret_id` (e.g. a systemd-creds mount, a Docker/K8s secret file).
    The file's contents are the value (trailing whitespace stripped). Missing/empty → fail-closed."""

    def __init__(self, directory: str) -> None:
        self._dir = directory

    def get(self, secret_id: str) -> str:
        path = os.path.join(self._dir, secret_id)
        try:
            with open(path, encoding="utf-8") as fh:
                val = fh.read().strip()
        except OSError as exc:
            raise SecretUnavailable(f"secret {secret_id!r} unreadable at its path") from exc
        if not val:
            raise SecretUnavailable(f"secret {secret_id!r} is empty")
        return val


class RedactedSecret:
    """A handle app code can hold, pass, and log without leaking the value: `repr`/`str` render a redacted
    placeholder and only `.reveal()` returns the value (host path). Honest ceiling: `.reveal()` and the
    slot are reflection-reachable in-process — this prevents *accidental* logging, not an adversary."""

    __slots__ = ("_id", "_value")

    def __init__(self, secret_id: str, value: str) -> None:
        self._id = secret_id
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return f"<RedactedSecret {self._id!r} [redacted]>"

    __str__ = __repr__


class SecretsBroker:
    """Resolves secret_ids to values host-side, per call, with revocation and an access log.

    The access log records `(secret_id, timestamp)` for every resolve — never the value — so secret usage
    is auditable. `revoke(secret_id)` marks a compromised secret dead: subsequent resolves fail closed
    (rotation-on-compromise; the operator then rotates the underlying secret at the provider).
    """

    def __init__(self, provider: SecretProvider, *, on_access: Callable[[str, float], None] | None = None,
                 clock=time.time) -> None:
        self._provider = provider
        self._on_access = on_access
        self._clock = clock
        self._revoked: set[str] = set()
        self.accesses: list[tuple[str, float]] = []  # (secret_id, ts) — never the value

    def _resolve(self, secret_id: str) -> str:
        if secret_id in self._revoked:
            raise SecretUnavailable(f"secret {secret_id!r} revoked")
        val = self._provider.get(secret_id)  # per-call read → rotation observed; provider fails closed
        ts = self._clock()
        self.accesses.append((secret_id, ts))
        if self._on_access is not None:
            self._on_access(secret_id, ts)
        return val

    def reveal(self, secret_id: str) -> str:
        """Return the raw secret value (host path only)."""
        return self._resolve(secret_id)

    def handle(self, secret_id: str) -> RedactedSecret:
        """Return a redacted handle safe to pass/log; `.reveal()` yields the value on the host path."""
        return RedactedSecret(secret_id, self._resolve(secret_id))

    def revoke(self, secret_id: str) -> None:
        """Mark a secret revoked; subsequent resolves fail closed until the operator rotates it."""
        self._revoked.add(secret_id)


class BrokeredBackend:
    """A `ModelBackend` that injects a brokered credential into each outbound call, host-side.

    Placement: **INNERMOST** in the host pipeline — `MediatedBackend(TimeoutBackend(BrokeredBackend(real)))`
    — so auth is applied *downstream* of the egress DLP scan (the broker never DLP-blocks its own auth,
    and the DLP still scans the agent's prompt). Reads the secret **per call** (rotation/revocation take
    effect immediately) and **fails closed** if it is unavailable — the inner backend is never called
    unauthenticated.

    Two ways to apply the credential, and their concurrency contract matters:

    * **`auth(inner, prompt, secret) -> str` — the concurrency-safe path, and the recommended default for
      any shared or concurrent inner backend.** The secret is passed *per call*; nothing mutable is
      stored on the shared inner, so two overlapping calls cannot cross credentials.
    * **`inner.set_credential(secret)` then `inner.answer(prompt)` — the fallback, SINGLE-THREADED ONLY.**
      It mutates shared state on the inner between set and answer: with a *shared* inner handling
      concurrent calls for *different* secrets, call A's credential can be overwritten by call B before
      A's `answer` runs (a TOCTOU credential-bleed). Safe only when the inner is per-call/per-instance or
      the host is single-threaded. Pass `require_auth=True` to disable this fallback and fail closed
      unless an `auth` callable is supplied — the right setting for a shared-process concurrent deployment.

    The credential is applied out-of-band, never embedded in the prompt (embedding it would make it an
    outbound secret). NOT A BOUNDARY: the secret is resolved into this process and is reflection-reachable
    (see `tests/test_secrets.py`'s mandated bypass test).
    """

    def __init__(self, inner, broker: SecretsBroker, secret_id: str, *,
                 auth: Callable[[object, str, str], str] | None = None,
                 require_auth: bool = False) -> None:
        self._inner = inner
        self._broker = broker
        self._secret_id = secret_id
        self._auth = auth
        self._require_auth = require_auth

    def answer(self, prompt: str) -> str:
        secret = self._broker.reveal(self._secret_id)  # per-call; raises SecretUnavailable → fail-closed
        if self._auth is not None:
            return self._auth(self._inner, prompt, secret)  # concurrency-safe: secret passed per call
        if self._require_auth:
            raise SecretUnavailable(
                f"require_auth is set for {self._secret_id!r} but no auth callable was supplied "
                f"(the set_credential fallback is single-threaded-only; refusing it under require_auth)")
        setter = getattr(self._inner, "set_credential", None)
        if not callable(setter):
            raise SecretUnavailable(
                f"inner backend for {self._secret_id!r} has no set_credential hook and no auth callable")
        setter(secret)  # SINGLE-THREADED ONLY — mutates shared inner state (see class docstring)
        return self._inner.answer(prompt)
