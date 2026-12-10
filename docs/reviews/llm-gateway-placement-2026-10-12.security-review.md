# Security review: where the shared LLM gateway runs (T1-8)

**Integration plan item:** T1-8. **Decision:** D18 (choose the placement after a `@security` review).
**Date:** 2026-10-12. **Reviewer:** `@security` (read-only).
**Status:** PASS for the written review only. It clears no build, launch or key provisioning. **Jim chooses the
placement.**

**Files examined:**
- `serve/README.md`
- `serve/gateway.py`
- `serve/deploy/component-host/src/main.rs`
- `experiments/agenticcapital_production/decider.py`
- `augment/manager.py`
- `wit/baseagent-abm.wit`

## Recommendation: one Python gateway on a Unix-domain socket (option 2)

The gateway is a single Python process, built from parts of `serve/` and the production layer, on a Unix-domain
socket outside every port's address space.

| Option | Assessment |
|---|---|
| 1. 127.0.0.1 HTTP service | Any local process can connect, there are no peer credentials, and browser DNS rebinding or cross-site requests can reach localhost. A socket gives the same isolation with a smaller surface. |
| **2. Unix-domain socket** | **Recommended.** Filesystem permissions and peer credentials, no TCP listener. |
| 3. `serve/` as it stands | Not a server: `serve/gateway.py` is an in-process reference with a test-only `StaticAuthenticator`, and `serve/README.md` says nothing in it is a boundary. Reuse its parts (`store.py`, `limits.py`, `egress.py`, `audit.py`), not its placement. |
| 4. In-process (FFI, or the Wasm component hosted inside the gateway) | Native C, C++, Rust or Julia code would share an address space with the keys and the `CapabilityManager`. The reflection bypass in `tests/test_serve.py` already shows that this breaks mediation. Ports would inherit the gateway's authority (confused deputy). |
| Wasm guest | Reaches the gateway only through the existing `model-access` WIT import (`wit/baseagent-abm.wit:88`). The Wasm host implements `ask`, as `serve/deploy/component-host` already does, and forwards it over the socket with a session handle. The guest world imports no `wasi:sockets`, no `wasi:http` and no filesystem. |

## Conditions (each testable)

1. **No TCP listener.** The socket sits in a directory with mode 0700, and the socket itself has mode 0600. The gateway
   binds no TCP port; `lsof` or `netstat` shows no listener.
2. **Peer credentials.** Every connection's peer is checked (`getpeereid`/`LOCAL_PEERCRED` on macOS, `SO_PEERCRED` on
   Linux). A non-matching uid is refused, and the uid and pid are audited.
3. **A closed request shape.** A request carries only a session handle, `aid`, `oid`, `ps` and the prompt. A client
   cannot name a backend, model, endpoint, key or sampling setting. Extra fields are refused.
4. **One attenuated handle per session.** Each session gets its own `ModelAccess` from the `CapabilityManager`, with a
   finite budget and caveats. It is revocable through `store.py`, and revocation survives a gateway restart.
5. **Journal before every call.** The gateway, not the port, writes and syncs the journal before each call. If the
   journal write fails, the call is refused.
6. **Replay and live are separate.** A replay session's decider has `live=None`, so a missing recording raises
   `ReplayMismatch` and never falls through to a live call (`decider.py:355`). This is the riskiest line today.
7. **Exposure (D9).**
   - Tests use only the scripted backend.
   - CI never has the socket path, a key or network egress.
   - The sealed OpenRouter backend refuses to build when a CI marker is set. That refusal is tested.
8. **Configured limits (OWASP LLM10).** Each limit is set explicitly, not left at a default, and refuses once exhausted:
   - a per-session budget;
   - the run's call cap;
   - a global spend ceiling;
   - a concurrency cap;
   - a request size limit;
   - `TimeoutBackend`.
9. **Key custody.** Keys are loaded only by the gateway, through `serve/secrets_providers.py`, and never appear in
   socket replies, logs or the journal. `agentteams.scan` runs over the journal and audit exports.
10. **The Wasm host** holds a session handle, never a key.

## Residual risks

- Any process running as the same user can connect, and can ptrace or read the gateway's memory. A socket separates
  users, not processes of one user. A dedicated uid narrows this.
- T6 (exfiltration through the model endpoint, via prompt content) stays bounded, never closed.
- The host remains in the trusted computing base, and the gateway is a single point of failure.
- A leaked session handle works for whoever holds it until its budget runs out or it is revoked.
- The journal is unsigned, so accountability holds only up to host integrity.
- Cost exposure remains, up to the global ceiling.
