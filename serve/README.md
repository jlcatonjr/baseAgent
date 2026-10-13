# serve/ — the application-tier host reference

> **Readiness verdict, first, because it governs everything here** (production-readiness report §7):
> *"Use baseAgent to deploy agents on a server **as a security architecture and a head start on the hard
> decisions** — it is a genuinely sound foundation and it is honest about its own limits. **Do not deploy
> the reference implementation as-is as your safety boundary against untrusted agents**: the parts that
> make it unforgeable at runtime and operable as a service are the build-out, and two limits (T6 egress,
> host-as-TCB) are permanent and must be designed around, never claimed closed."*

`serve/` is the **application tier** of that build-out: the durable, mediating host logic that would sit
*inside* the trusted host, wrapped by the runtime boundary. It implements roadmap items 2–5 from the
report as tested Python, and marks item 1 (the runtime boundary) and item 6 (the policy engine) as
operator-OOB / guarded. See [`../docs/modeling-vs-production.md`](../docs/modeling-vs-production.md) for
which parts of the framework are the modeling medium and which are the secure-production medium.

## The one thing to understand

**Nothing in `serve/` is a runtime boundary.** It runs in the *same address space* as the agent, so
every control here is bypassable in-process — exactly as `tests/test_augment.py` shows that reflection
reaches `handle._manager._backend`. `tests/test_serve.py` proves this on purpose:
`test_egress_is_bypassable_by_reflection` egresses a secret straight past the DLP filter, and
`test_tenants_are_co_resident_not_isolated` enumerates every tenant's manager in one process. These
controls become *enforcement* only once Layers A/B/C (SES / WASM / OS — `wasmtime` is **absent**
in-session) confine the agent so it can reach the model **only** through this host. Until then they are
**app-tier discipline + durability for cooperative code**, not a defense against the doc-03 adversary.

## What it provides (roadmap items 2–5)

| Module | Item | What it is — and its honest status |
|---|---|---|
| `store.py` | 4 | **Durable** SQLite persistence of revocations, budgets, and an append-only audit ledger, with `PersistentCapabilityManager`. **Genuinely real at the app tier** (durability doesn't need the boundary) — closes the report's "restart forgets revocations" fail-open residual. |
| `egress.py` | 3 | `MediatedBackend`: outbound DLP + rate + size caps. **Bounds T6 only under the absent Layer C**; in-process it bounds nothing (bypass test). T6 stays ⛔ bounded-never-closed. |
| `limits.py` | 2 | `TimeoutBackend` (bounds **backend** latency, not agent CPU) + `TokenBudget` (volume accounting). **Not** preemptive resource control — that needs wasmtime fuel/epoch (OOB). |
| `tenancy.py` | 5 | `MultiTenantHost`: per-tenant managers/quotas. **Isolation-by-structure, not isolation** (cross-tenant reflection test). Real isolation = one instance per tenant (OOB). |
| `audit.py` | 4 | Structured events → the durable ledger + JSON-lines export. Observes only what flows through the host. |
| `llm_gateway.py` | T4-9 | **The shared LLM gateway** (decision D25): one process on a Unix-domain socket that serves the client protocol v1 to the ports and the Wasm host, built from `store.py`, `limits.py`, `audit.py` and `secrets_providers.py`; its configuration is checked by `gateway_config.py`. It meets the server conditions of the placement review (`docs/operator/gateway-0.2.md`). It separates users, not processes of one user: still not a boundary by itself. |
| `host.py` | 1 (harness) | `AppTierHost` wires it together and carries `BOUNDARY_NOTE` — the marker for where the operator-OOB runtime boundary must begin. |

## Not provided here (operator-OOB build-out — do not assume these exist)

The WASM/OS runtime boundary (wasmtime + kernel sandbox with `deny network*`), a secrets broker for
backend credentials, a request gateway (authN/Z), external telemetry/tracing, the Biscuit/Datalog policy
engine (**HARD STOP**, docs 06/13), and closing the fail-open residuals (`enforce_decision_signing`
rename; PreToolUse gate). **T6 (LLM-endpoint exfiltration) remains bounded, never closed.**

## Run

```bash
python3 -m pytest tests/test_serve.py -q     # 13 passed (incl. the two bypass/negative tests)
python3 -c "from serve import BOUNDARY_NOTE; print(BOUNDARY_NOTE)"
```

Gate-lift for this track is recorded in `Projects/CapabilityArchitecture/15-development-metaplan.md`
(operator instruction 2026-08-28); the design roadmap is `docs/baseAgentForBeginners/production-readiness-report.md` §5–6.
