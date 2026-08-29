"""augment/backends/reference_adapter.py — a reference SHAPE for a real model/Goose backend.

⚠ REFERENCE SHAPE, NOT A WORKING BACKEND — the real model/Goose + credentials are operator-supplied.
Read this before believing it can answer anything. This class implements the host-side `ModelBackend`
Protocol (`augment/manager.py`: `def answer(self, prompt: str) -> str`) so an operator can see *where*
a real completion engine plugs in. By default it holds **no transport, no endpoint client, and no
credential**, so `answer()` raises `NotConfigured` — exactly mirroring `serve/egress.py`'s
`EgressProxy` (no forwarder ⇒ refuse). Wiring a real endpoint + a brokered credential + an SC1 pin is
**operator-OOB**; this file only marks the seams.

What this adapter is (and is NOT)
---------------------------------
* It IS the object that sits behind the mediation seam. `CapabilityManager` is the SOLE holder of the
  backend (doc 01 §4); an agent never touches this class. The manager's `_ask()` already does
  verify-before-trust, revocation, budget, and caveats, then one `self._backend.answer(prompt)` call
  inside a fail-closed `try` — so **any exception this adapter raises surfaces to the agent as
  `backend-unavailable`, never as a leak**. This adapter must therefore let transport errors PROPAGATE.
* It is NOT a credential holder. The adapter has **no credential slot** (see `__slots__`). Auth is
  applied host-side by OP2's `serve.secrets.BrokeredBackend`, which wraps this adapter INNERMOST
  (`MediatedBackend(TimeoutBackend(BrokeredBackend(adapter)))`) and injects a brokered secret **per
  call**. The secret arrives as a local parameter to `authorize(...)` and is passed straight into the
  request; it is deliberately never assigned to `self.*`. Keeping the secret out of this object is
  cooperative-safe only — an in-process adversary still reaches a resolved secret by reflection; true
  address-space exclusion (W8) is operator-OOB (Layers B/C). This adapter does not change that.
* It does NOT weaken the mediation seam, and it touches neither T6 nor the host-as-TCB posture. Those
  residuals stay ⛔ bounded, never closed, regardless of which backend is wired here.

The three seams an operator fills (all OOB)
-------------------------------------------
  SEAM 1 — endpoint / transport. Inject a `transport` with `request(endpoint, prompt, credential)`
           that performs the real HTTP/Goose call. `None` (the default) ⇒ `NotConfigured`.
  SEAM 2 — brokered credential. Do NOT read a secret here. Register this adapter as the inner backend
           of `BrokeredBackend(adapter, broker, secret_id, auth=adapter.authorize)`; the broker
           resolves + injects the credential per call (rotation/revocation observed immediately).
  SEAM 3 — supply-chain pin (SC1). Before this backend is trusted at deploy, the pinned identity
           (name + version + content digest) is verified by `scripts/supply_chain_pins.verify_pins`
           (kind `"backend"`). The digest is operator-supplied at pin time; NONE is embedded here.

See `docs/specs/backend-integration.spec.md` for the full integration contract.
"""
from __future__ import annotations

from typing import Protocol


class NotConfigured(RuntimeError):
    """Raised when the reference adapter is asked to `answer()` but no real transport is wired.

    This is the honest default: the SHAPE holds no backend. Because the `CapabilityManager` calls the
    backend inside a fail-closed `try`, this raise surfaces to the agent as `backend-unavailable` — the
    adapter never fabricates a completion. An operator removes this state by injecting a real transport
    (SEAM 1); until then, refusing is the correct behaviour.
    """


class BackendTransport(Protocol):
    """The pluggable seam a real adapter reads through (SEAM 1). Production supplies an HTTP/Goose
    client; tests supply an in-memory fake. `request(endpoint, prompt, credential)` returns the
    completion string, and **raises** on any transport failure — the adapter lets that propagate so the
    manager fails closed. `credential` is `None` unless the call arrived through `BrokeredBackend`."""

    def request(self, endpoint: str | None, prompt: str, credential: str | None) -> str: ...


class ReferenceBackendAdapter:
    """A `ModelBackend`-shaped reference: `answer(prompt) -> str`, raising `NotConfigured` by default.

    Holds NO real backend and NO credential. `__slots__` deliberately omits any credential field, so a
    secret can never be parked on this object. Construct with a real `transport` (and `endpoint`) to
    make it functional — that wiring is operator-OOB.
    """

    # No credential slot BY DESIGN — the adapter must not be able to retain an auth secret.
    __slots__ = ("_endpoint", "_transport")

    def __init__(self, *, endpoint: str | None = None, transport: BackendTransport | None = None) -> None:
        self._endpoint = endpoint
        self._transport = transport  # SEAM 1 — None ⇒ NotConfigured (mirrors EgressProxy's no-forwarder)

    def answer(self, prompt: str) -> str:
        """The `ModelBackend` contract. Only the manager calls this; there is no credential argument —
        auth (if any) is applied by `BrokeredBackend` wrapping this adapter, via `authorize()`. Any
        transport error propagates so the manager returns `backend-unavailable`."""
        return self._dispatch(prompt, credential=None)

    def authorize(self, inner: object, prompt: str, secret: str) -> str:
        """SEAM 2 hook for `BrokeredBackend(..., auth=adapter.authorize)`.

        `secret` is a LOCAL parameter passed straight into the request for THIS call only. It is
        deliberately never assigned to `self.*` — the adapter holds no credential slot, so there is no
        place to retain it (mirror of the reflection-honesty note in `serve/secrets.py`). `inner` is the
        adapter `BrokeredBackend` wraps and is unused; state lives on `self`."""
        return self._dispatch(prompt, credential=secret)

    def _dispatch(self, prompt: str, credential: str | None) -> str:
        if self._transport is None:
            raise NotConfigured(
                "ReferenceBackendAdapter has no transport wired (SEAM 1). This is a reference SHAPE, "
                "not a working backend; inject a real transport + endpoint (operator-OOB) to enable it."
            )
        # SEAM 1 (real call): the credential, if present, signs THIS request only and is not retained.
        # A transport exception is NOT swallowed here — it must reach the manager's fail-closed try.
        return self._transport.request(self._endpoint, prompt, credential)
