# Runtime-boundary tier — authority-confinement evidence (Layer B), and its honest ceiling

> **This demonstrates the boundary TIER (Layer B authority-confinement) via a `jco`→`node` conformance
> harness. It does NOT make baseAgent production-ready.** Production remains gated on: wasmtime resource
> limits, the Layer C OS sandbox, the egress proxy, secrets, persistence, multi-tenancy, and
> orchestration; **T6 (LLM-endpoint exfiltration) and host-as-TCB are permanent.**

This artifact captures what the existing harnesses prove about the augmented-agent runtime boundary, in
the precise terms it actually holds — the tier that converts the `augment/`+`serve/` controls from
*discipline* (bypassable in-process, see `tests/test_serve.py`) toward *enforcement* for a wasm-hosted
guest. It builds no new runner; it runs the harnesses that already exist and states the claim exactly.

## What is proven in-session (behaviour / conformance)

Real C component through the Component-Model host (`node wasm/harness/run-component.mjs
wasm/wasm-artifacts/ccpp-augmented-transpiled`):

```
PASS  liveness:real-component-step-returns-bool  (step()=true)
PASS  liveness:calls-capabilities-through-canonical-ABI  (locale,model-access)
PASS  mediation:ask-reached-the-host-backend  (backend called 1x)
PASS  confinement:guest-holds-no-backend-ref
REAL component ran live + mediated + confined (Level-2).
```

Full mediation-fail-closed + hostile-guest confinement (`node wasm/harness/run.mjs`):

```
PASS  confinement:backend-unreachable-from-imports  (backend is closed over in the host; no import path leads to it)
PASS  mediation:ask-ok-before-revoke
PASS  mediation:ask-refused-after-revoke
PASS  mediation:budget-first-ok
PASS  mediation:budget-exhausted-rate-limited
confinement holds even for a HOSTILE guest:
  backend reachable from imports: false  -> PASS (unreachable)
  backend.answer invoked by hostile guest directly: 0 times
```

**Exactly what this proves — two separate properties, kept separate:**

1. **Host import-surface confinement (ocap — structural, sandbox-independent).** The harness BFS-searches
   the object graph reachable from the guest's `imports` and asserts the backend is absent. This is
   *host-wiring hygiene*: the host author placed the backend in a closure with no property path into the
   imports. It **holds even in plain node with no sandbox at all** — `wasm/endojs/deny-probe.mjs` states
   this explicitly. So it is evidence the host is wired correctly, **not** evidence a sandbox is
   enforcing anything.
2. **Fail-closed mediation.** `revoke()`→`refused`, past budget→`rate-limited`, a hostile guest's direct
   backend calls = 0. Real, and independent of the sandbox.

## What provides the guest's isolation (and what only wasmtime would prove)

The guest's inability to reach *outside* its imports — to fabricate authority, read host memory, or run
reflection over host objects the way Python `serve/` can — is provided by the **wasm sandbox**: **V8
core-wasm in-session, `wasmtime` in production.** The harness **trusts** that sandbox; it does not test
world-binding (doc 16 §0: "`node` validates *behaviour*, never world-binding"). So `jco`→`node` is a
**behaviour / conformance gate, not the runtime boundary itself.**

> **Update — the real runtime boundary is now demonstrated too.** `serve/deploy/component-host/` runs the
> real C component under **wasmtime 48** (a genuine Component-Model runtime): it world-binds and runs,
> model-access is **mediated** (revoke → `backend-calls=0`, backend not reached), the backend is a host
> closure the guest has no WIT path to, and the activation runs under fuel + memory limits. The property
> this node harness could only *trust* is now *shown* under wasmtime. The Python reflection bypass that
`serve/` cannot stop is closed for a wasm-hosted guest because a wasm guest cannot execute Python
reflection over host objects — a property of the guest execution model, **shown by this behaviour
harness and enforced at runtime by the sandbox**, not "proven enforced" by the BFS.

## It confines authority, not resources

**These controls confine authority (the import surface), NOT resources.** In the node conformance path
there is no CPU / wall-clock / memory bound; a runaway or memory-bomb guest is not stopped. Resource
confinement is the **runtime's** job — and that is now demonstrated: **`wasmtime` 48.0.1 enforces fuel
(CPU) and `StoreLimits` (memory)**, killing a runaway guest and containing a memory-bomb while the host
survives ([`../serve/deploy/`](../serve/deploy/), roadmap item 2). So resource confinement is no longer
OOB at the runtime tier — but it lives in `wasmtime`, not in this node harness.

## The import surface, accurately (from `wasm-tools component wit`, not memory)

| Component | Imports beyond `locale/market/model-access` | Egress closed by… |
|---|---|---|
| **C/C++** | none (no `rng`, no `wasi:*`) | **the import surface** — genuinely closed |
| **Rust** | `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:clocks` | **host inert WASI stubs** (`wasi-stub.mjs`) / operator WASI grant (Layer C) — *not* the import surface |
| **Endo.js** | **`wasi:http/outgoing-handler`** (network!), `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:random`, `wasi:clocks` | host inert stubs / operator WASI grant (Layer C) — the network import is *present* |

So "the import surface closes egress" is true **for the C component only**. For Rust and Endo.js the
egress is closed in-session **only because the host wires inert/throwing WASI stubs**; under wasmtime it
is closed or open per the operator's WASI grant — a Layer-C policy decision, not a property of the
component. Use the C component for a clean boundary claim; state the contingency for the others.

## The conversion, concretely (vs the Python `serve/` tier)

| | Python `serve/` (app tier) | wasm-hosted guest (this tier) |
|---|---|---|
| Reflection to the backend | **works** — `test_egress_is_bypassable_by_reflection` reaches `handle._manager._backend` | a wasm guest cannot run reflection over host objects; harness shows backend unreachable + mediation holds |
| Nature | discipline (bypassable in-process) | behaviour-validated confinement, **enforced at runtime by the sandbox** (V8 / wasmtime) |
| Egress besides model-access | none blocked (in-process) | closed by import surface (C) or host WASI policy (rust/endojs) |

`serve/`'s app-tier policy (DLP, budgets, persistence) and this boundary are **complementary tiers**: the
boundary makes the mediation unbypassable for a confined guest; `serve/` supplies the host-side policy the
boundary carries. Neither replaces the other.

## Reproduce

```bash
node wasm/harness/run-component.mjs wasm/wasm-artifacts/ccpp-augmented-transpiled   # real C component
node wasm/harness/run.mjs                                                           # mediation + hostile-guest
```

## Still the operator's build (OOB / permanent)

wasmtime resource-limit runtime (fuel/epoch/memory), the Layer C OS sandbox (`deny network*` around the
host process), a live egress proxy + real LLM backend, a secrets broker, persistence/telemetry, and
multi-instance orchestration — all operator-OOB (wasmtime/OS absent in-session). The Biscuit/Datalog
policy engine is a **HARD STOP**. **T6 and host-as-TCB are permanent ⛔.** See
[`../docs/modeling-vs-production.md`](../docs/modeling-vs-production.md) and the production-readiness report.
