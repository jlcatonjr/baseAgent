# Part III — How languages interface with the architecture

## The binding model (how a guest speaks the contract) {#W5}
<!-- dial: R=Full -->

A guest **binds `world augmented-agent`** (or `plain-agent`) from
[`wit/baseagent-abm.wit`](../../../wit/baseagent-abm.wit). In `step()` it acquires each capability
through the accessor and then calls the resource's methods:

```
step():
    view   = locale.get-view()          # host mints THIS agent's scoped view
    stream = rng.get-stream()
    mkt    = market.get-handle()
    model  = model-access.get-model()   # augmented world only — already mediated
    … use view.census(), model.ask(), mkt.post-bid(), … ; return still-alive
```

The guest **never fabricates a handle** — every one comes from the host through an accessor.

**Guests do not speak a plain-JS ABI — they speak the Canonical ABI.** A compiled component's imports
and exports are lowered to the **Canonical ABI**: scalar params are **flattened**, allocation goes
through **`cabi_realloc`**, and strings are **lifted out of linear memory**. This matters concretely:
`wasm/host/host.mjs`'s plain `getView()` / `getModel()` functions can satisfy a *hand-written plain-JS*
import shape directly, but they **cannot** directly satisfy a `wit-bindgen` / `cargo-component` **core
module**, which expects the Canonical ABI. That mismatch is exactly why validation has two levels (W7).

**Two componentize-js binding rules the Endo.js guest surfaced — both isolated with 2-line repros and
fixed** (`Projects/CapabilityArchitecture/development/G-validation-evidence.md`):

1. **Versioned import specifiers.** componentize-js 0.22 matches the guest's JS import module to the WIT
   world import **by exact string**, so a `@0.1.0` package needs the version *in the JS specifier*:

   ```js
   import { getView } from "baseagent:abm/locale@0.1.0";   // ✅
   import { getView } from "baseagent:abm/locale";         // ✗ misleading "No such file or directory"
   ```

   This is **not** resource-specific — a plain-function import failed the same way when unversioned.

2. **Lazy guest construction.** Imported functions may **not** be called during **Wizer pre-init** (the
   ahead-of-time instantiation componentize-js runs). So the guest object is built on the **first
   `step()`** (runtime), never at module top level. This is the second of the two fixes that turned the
   SES-in-wasm result from an (incorrect) "REFUTED" into **AFFIRMED** (W10).

## The language guests (C, Rust, Endo.js/SES; + Julia/Route-C) {#W6}
<!-- dial: R=Full -->

**All three canonical Route-W augmented-agent components are VALIDATED — C, Rust, and Endo.js/SES.** The
operator's toolchain (rustc 1.98, cargo-component 0.21.1, wasm-tools 1.220, wit-bindgen 0.61.1, wasi-sdk
24, jco 1.32) built each; each **world-binds** (`wasm-tools validate`) and passes **live conformance**
(`step()→bool`; all four caps called via the Canonical ABI; `ask()` mediated; backend unreachable)
(`Projects/CapabilityArchitecture/development/G-validation-evidence.md`, Route-W table).

| Guest | Endowment realized as | Import surface beyond the 4 caps | Boundary claim |
|---|---|---|---|
| **C / C++** | **opaque handles** | **none** — no `rng`, no `wasi:*` (WASI-free) | **cleanest** — egress closed by the import surface itself |
| **Rust** | **owned fields** (`own`=move, `borrow`=`&mut`) — POLA at compile time | `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:clocks` (from std) | egress closed only by host WASI stubs / Layer-C grant |
| **Endo.js/SES** | **hardened SES ocap closures** inside the component | `wasi:http/outgoing-handler` (**network!**), `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:random`, `wasi:clocks` | egress closed only by host WASI policy (W11) |

- **C** is the **efficiency anchor** and the reference for a clean boundary claim: because it imports
  *only* the four caps, "the import surface closes egress" is literally true for it (W11).
- **Rust** gives a genuine **compile-time** POLA guarantee — the borrow checker refuses a program that
  reaches un-owned authority — but its `std`-derived `wasi:*` imports mean its egress story is
  host-contingent, not intrinsic to the component.
- **Endo.js/SES** is the **managed-ocap / confined anchor**: a JavaScript guest that runs
  `lockdown()` / `harden()` **inside** the component (on the StarlingMonkey engine). It is validated
  **both** as plain-JS under Node/browser SES (7/7 conformance + the deny-probe) **and** as a real wasm
  component (W10, W13). Its network-capable import surface is the reason W11 insists on stating the
  contingency for it.

**Julia / Route-C.** Julia is the numeric-hot-loop port — discipline + trust, **Route-C only, with no
native wasm component**. Route-C (native binary + OS sandbox) is now **unblocked as a future option** —
but *earned* by the Rust + C Route-W baselines being green, per the operator directive ("WASM is the
baseline; Route-C is developed only after rigorous Rust and C Route-W baselines"), not before.

## The two-level validation model {#W7}
<!-- dial: R=Full -->

`node` / V8 runs **core** wasm modules only and has **no Component-Model support**, so a
`.component.wasm` must be **`jco transpile`-d** before `node` can touch it. Validation therefore splits
by **how a guest's imports are shaped**, not one-size-fits-all (`wasm/README.md`; doc 16 §0):

- **Level 1 — plain-import node gate (in-session, no `.wasm` needed).** For a guest whose imports are
  the plain-JS namespace — the **mock guest**, and the **Endo.js guest run as plain JS** —
  `wasm/host/host.mjs` satisfies the imports directly and `wasm/harness/conformance.mjs` asserts
  confinement **behaviour**. This validates the **host + harness contract surface** and runs *now*. It
  does **not** cover a Canonical-ABI (`wit-bindgen`) core module.
- **Level 2 — Canonical-ABI component conformance (the real Rust / C / Endo path).** The operator builds
  the `.component.wasm`, runs **`wasm-tools validate`** — this, **not `node`**, is what checks
  **world-binding** — then **`jco transpile`** produces a JS bundle the harness drives with `node` for
  runtime **behaviour**.

The split, stated precisely: **`node` validates runtime *behaviour*, never world-binding and never a raw
`.component.wasm`.** `wasm-tools` proves the component satisfies the world; `jco`→`node` proves it runs,
mediates, and confines *behaviourally*; the guest's **isolation** is the **sandbox's** job (V8
in-session, **wasmtime in production**), which the harness **trusts** rather than tests (W13).

```mermaid
flowchart TB
  src["guest source<br/>(C / Rust / Endo.js)"]
  subgraph L1["Level 1 — in-session, no .wasm"]
    mock["plain-JS mock / Endo-as-JS"] --> host1["host.mjs satisfies imports"] --> conf1["conformance.mjs<br/>behaviour PASS"]
  end
  subgraph L2["Level 2 — real component"]
    comp[".component.wasm"] --> wt["wasm-tools validate<br/>(world-binding)"]
    comp --> jco["jco transpile"] --> node["node + same harness<br/>(behaviour)"]
    comp --> sandbox["sandbox isolates guest<br/>V8 in-session · wasmtime in prod (TRUSTED)"]
  end
  src --> mock
  src --> comp
  classDef ok fill:#efe,stroke:#5a5; classDef tr fill:#ffd,stroke:#aa5;
  class conf1,wt,node ok; class sandbox tr;
```

## The host and the conformance harness {#W8}
<!-- dial: R=Full -->

**One main-owned host.** [`wasm/host/host.mjs`](../../../wasm/host/host.mjs) is the *single* JS host: it
provides **all four imports** (locale / rng / market / model-access), **mediates `model-access`** per
[`augment/manager.py`](../../../augment/manager.py) semantics (revoke → budget → caveats → backend), and
keeps the **backend ONLY in a host closure** — never in the guest's world. Placing all four imports in
one main-owned host resolved audit findings B2 (host is main-owned, not per-guest) and B3/B5 (all four
imports, in JS).

**The harness proves confinement, not asserts it.**
[`wasm/harness/conformance.mjs`](../../../wasm/harness/conformance.mjs) runs **liveness + mediation + a
structural confinement check**: it BFS-searches the object graph reachable from the guest's `imports`
and asserts the **backend is absent** (audit O1). `wasm/harness/mock-guest.mjs` + `run.mjs` are JS
stand-ins so the **host + harness validate in-session before any `.wasm` exists**;
`wasm/harness/run-component.mjs` drives a real jco-transpiled component through the **same** harness.

**Honest ceiling — this is the single most important caveat about the harness.** The import-surface BFS
is **host-wiring hygiene**: it confirms the host author put the backend in a closure with no property
path into the imports. It **holds even in plain node with no sandbox at all**. So it is evidence the
**host is wired correctly**, *not* evidence that a sandbox is enforcing anything. The sandbox's actual
enforcement — a guest that cannot fabricate authority, read host memory, or run reflection over host
objects — is a separate claim, demonstrated under wasmtime in W12–W13.
