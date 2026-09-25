# OP6 — real backend integration spec (behind the `ModelBackend` seam)

> **Scope and honest ceiling.** This spec says how an operator wires a **real model / Goose backend**
> behind the already-built, already-tested host-side `ModelBackend` Protocol
> (`augment/manager.py`). The mediation seam — the `CapabilityManager` — is **already built and
> tested** (`tests/test_augment.py`); OP6 adds no logic to it. What is delivered in-session is the
> **integration contract**, a **reference adapter SHAPE** (`augment/backends/reference_adapter.py`),
> and the **supply-chain pin hook** that ties the chosen backend into SC1. The real backend, its
> endpoint, and its credentials are **operator-supplied / OOB** — no live backend is wired here.
>
> This spec touches neither T6 (exfiltration through the one sanctioned LLM endpoint) nor the
> host-as-TCB residual. Both stay ⛔ bounded, never closed, no matter which backend is plugged in.

## The plug

The whole integration surface is one method (`augment/manager.py`):

```python
class ModelBackend(Protocol):
    def answer(self, prompt: str, *, sampling: object = None) -> str: ...
```

The `CapabilityManager` is the **SOLE holder** of the backend. An agent never receives it — an agent
holds only an unforgeable, attenuated `ModelAccess` handle whose every `ask()` re-enters the
manager's `_ask()`. `_ask()` already performs, in order: call-time revocation (agent + token), budget
attenuation, caveat policy, and only THEN a single `self._backend.answer(prompt)` inside a fail-closed
`try`. A real backend therefore has exactly one obligation and one guarantee to honour:

* **Obligation:** implement `answer(prompt) -> str`.
* **Guarantee it inherits:** any exception it raises is caught by the manager and returned to the
  agent as the `backend-unavailable` variant — never as a crash and never as a leak. So a real adapter
  must let transport/timeout/auth errors **propagate**; it must not manufacture a fallback completion.

## Placement invariant

The backend is imported **only** by the code that constructs the `CapabilityManager` (the authority
root / host wiring). It is never imported into agent-reachable modules. The host pipeline composes
wrappers around the real adapter, innermost-first:

```
MediatedBackend( TimeoutBackend( BrokeredBackend( ReferenceBackendAdapter(...) ) ) )
```

* `BrokeredBackend` is **INNERMOST** so the credential is applied *downstream* of the egress DLP scan
  (`serve/egress.py` still scans the agent's prompt; the broker never DLP-blocks its own auth).
* `TimeoutBackend` / `MediatedBackend` (host wrappers) bound latency and enforce host policy.
* The real adapter performs the endpoint call and nothing else.

## Credential path — brokered, never raw in the adapter

The adapter **never reads a secret**. Credentials flow through OP2's broker
(`serve/secrets.py`, operational-plane A2):

1. The host constructs a `SecretsBroker(provider)` where `provider` is `EnvSecretProvider` /
   `FileSecretProvider` in the reference, or `VaultSecretProvider` / `SystemdCredsProvider`
   (`serve/secrets_providers.py`) against a real Vault / systemd-creds mount (operator-OOB).
2. The host wraps the adapter: `BrokeredBackend(adapter, broker, secret_id, auth=adapter.authorize)`.
3. On each call, `BrokeredBackend` resolves the secret **per call** (rotation/revocation observed
   immediately, fail-closed if unavailable) and hands it to `adapter.authorize(inner, prompt, secret)`.
   `authorize` passes the secret straight into the request for that one call and **never assigns it to
   `self.*`** — the adapter has no credential slot (`__slots__` omits one by design).

**Honest ceiling of the credential path.** Keeping the secret out of the adapter and out of the
agent's `ModelAccess` handle removes it from the *cooperative* agent's scope only. A secret resolved
into this process is still reflection-reachable in-process; true **address-space exclusion of the
secret (W8)** — the agent running in its own WASM instance / OS process (Layers B/C) — is
**operator-OOB** and absent in-session. See `docs/specs/host-tcb-hardening.spec.md`. The broker is a
reference, **not a secrets boundary**.

**No secret-shaped literals.** Neither the adapter, this spec, nor the pin hook contains a credential
value. Any auth value in a test is built at runtime as a synthetic, non-secret marker.

## Supply-chain pin hook (SC1)

Before the wired backend is **trusted at deploy**, its identity is pinned and verified through SC1
(`scripts/supply_chain_pins.py`). The backend is one pin entry with `kind` `"backend"`:

```json
{ "name": "<backend-name>", "kind": "backend", "version": "<v>",
  "sha256": "<operator-supplied 64-hex content digest>", "source": "<origin>" }
```

`verify_pins(manifest, resolver)` is **fail-closed**: a digest mismatch, a missing pin, an
unresolvable artifact, or an unpinned-but-present backend all RAISE — there is no pass-by-default
path. It returns an **UNSIGNED** `AttestationRecord` (a *description of what was checked*, not proof of
provenance). The `sha256` digest is a **content digest, not a credential**; it is operator-supplied at
pin time, so **no digest is embedded in this repo**. Real signing / attestation (key custody,
sigstore/cosign, in-toto/SLSA, a transparency log) is **operator-OOB**. A clean `verify_pins` run
means the pinned backend matches the recorded digest — it is **not** proof of authenticity and does
**not** close supply-chain risk.

## Clearance & go-live (C-5)

Wiring a **real backend + real credentials on a target** is a destructive/privileged step that
requires a recorded **PROVISIONAL `@security` clearance** (UNSIGNED, operator-confirmed —
decision-signing is not active) **before** execution. No go-live happens in-session.

## What is delivered vs operator-OOB

| Piece | In-session (reference) | Operator-OOB (the real thing) |
|---|---|---|
| Mediation seam | ✅ `CapabilityManager` — built + tested | — (unchanged) |
| Adapter | ✅ `augment/backends/reference_adapter.py` SHAPE (raises `NotConfigured`; no creds) | the real model/Goose adapter + endpoint |
| Credential path | ✅ OP2 broker + `authorize` seam | real Vault / systemd-creds + W8 address-space exclusion |
| Supply-chain pin | ✅ SC1 manifest shape + fail-closed `verify_pins` (`kind:"backend"`) | real digests + signed attestation |

## Acceptance

* `python3 -m pytest tests/test_reference_adapter.py -q` green.
* `python3 scripts/check_no_closed_residual.py` exit 0 (no closure claim on a permanent residual).
* No secret-shaped literal in the adapter, this spec, or the pin manifest shape.
* The adapter raises by default and stores no credential; the mediation seam is unchanged.
