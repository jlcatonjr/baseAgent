# Part III — How languages interface with the architecture

## The binding model (how a guest speaks the contract)  ✅ {#W5}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W5 -->
<!-- canonical facts to project:
  1. A guest **binds `world augmented-agent`** (or `plain-agent`) from the WIT and, in `step()`, acquires
  2. A compiled component does **not** speak a plain-JS import ABI — it speaks the **Canonical ABI**:
  3. **Two componentize-js binding rules the Endo.js guest surfaced (both fixed):** (a) **versioned import
-->

Bind `world augmented-agent` (or `plain-agent`) from
[`../../../wit/baseagent-abm.wit`](../../../wit/baseagent-abm.wit). The pattern to internalize: **in
`step()`, acquire each capability via its accessor, then call the resource's methods** — never fabricate a
handle.

```
step():
    view   = locale.get-view()          # host mints THIS agent's scoped view
    stream = rng.get-stream()
    mkt    = market.get-handle()
    model  = model-access.get-model()   # augmented world only — already mediated
    … use view.census(), model.ask(), mkt.post-bid(), … ; return still-alive
```

**A compiled component does not speak a plain-JS import ABI — it speaks the Canonical ABI:** scalar params
**flattened**, allocation through **`cabi_realloc`**, strings **lifted out of linear memory**. Concretely:
`wasm/host/host.mjs`'s plain `getView()`/`getModel()` satisfy a *hand-written plain-JS* import shape
directly, but **cannot** directly satisfy a `wit-bindgen`/`cargo-component` **core module**, which expects
the Canonical ABI. That mismatch is exactly why validation has two levels (W7).

**Two componentize-js binding rules the Endo.js guest surfaced — both isolated with 2-line repros and
fixed** ([`../../../Projects/CapabilityArchitecture/development/G-validation-evidence.md`](../../../Projects/CapabilityArchitecture/development/G-validation-evidence.md)).
If you author a JS guest you will hit both:

1. **Versioned import specifiers.** The JS import module string must carry the package version:

   ```js
   import { getView } from "baseagent:abm/locale@0.1.0";   // ✅
   import { getView } from "baseagent:abm/locale";         // ✗ misleading "No such file or directory"
   ```

   Not resource-specific — a plain-function import fails the same way when unversioned.

2. **Lazy guest construction.** Imported functions may **not** be called during **Wizer pre-init**. Build
   the guest object on the **first `step()`** (runtime), never at module top level.

Together these two fixes turned the SES-in-wasm result from an (incorrect) "REFUTED" into **AFFIRMED**
(W10).

## The language guests (C, Rust, Endo.js/SES; + Julia/Route-C)  ✅ {#W6}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W6 -->
<!-- canonical facts to project:
  1. **All three canonical Route-W augmented-agent components are VALIDATED — C, Rust, and Endo.js/SES**
  2. **C** — endowment as **opaque handles**; the guest imports **only the four caps, no `wasi:*` at all**
  3. **Rust** — endowment as **owned fields** (`own`=move, `borrow`=`&mut`); POLA checked at compile time.
  4. **Endo.js/SES** — the **managed-ocap / confined** anchor: a JS guest that runs `lockdown()`/`harden()`
  5. **Julia / Route-C** — Julia is the numeric-hot-loop port (discipline + trust), **Route-C only, no
-->

**All three canonical Route-W augmented-agent components are VALIDATED — C, Rust, and Endo.js/SES.** The
operator toolchain (rustc 1.98, cargo-component 0.21.1, wasm-tools 1.220, wit-bindgen 0.61.1, wasi-sdk 24,
jco 1.32) built each; each **world-binds** (`wasm-tools validate`) and passes **live conformance**
(`step()→bool`; four caps via the Canonical ABI; `ask()` mediated; backend unreachable) — see
[`../../../Projects/CapabilityArchitecture/development/G-validation-evidence.md`](../../../Projects/CapabilityArchitecture/development/G-validation-evidence.md),
Route-W table. Source trees: [`../../../wasm/ccpp/`](../../../wasm/ccpp/),
[`../../../wasm/rust/`](../../../wasm/rust/), [`../../../wasm/endojs/`](../../../wasm/endojs/).

### Tier-choice guide — which guest, and what its import surface costs you

| Guest | Endowment realized as | Extra imports beyond the 4 caps | Boundary claim | Cost (W14) |
|---|---|---|---|---|
| **C / C++** | **opaque handles** | **none** — no `rng`, no `wasi:*` (WASI-free) | **cleanest** — egress closed by the import surface itself | ~12× |
| **Rust** | **owned fields** (`own`=move, `borrow`=`&mut`) — POLA at compile time | `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:clocks` (from std) | egress closed only by host WASI stubs / Layer-C grant | ~12× |
| **Endo.js/SES** | **hardened SES ocap closures** inside the component | `wasi:http/outgoing-handler` (**network!**), `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:random`, `wasi:clocks` | egress closed only by host WASI policy (W11) | ~176× |

How to choose:

- **C** — the **efficiency anchor** and the reference for a clean boundary claim. It imports *only* the
  four caps, so "the import surface closes egress" is literally true (W11). Pick C when you want the
  tightest, most defensible boundary and native speed.
- **Rust** — a genuine **compile-time** POLA guarantee (the borrow checker refuses a program that reaches
  un-owned authority), but its `std`-derived `wasi:*` imports make its egress story **host-contingent**,
  not intrinsic. Pick Rust for memory safety + ergonomics when you accept the WASI-stub contingency.
- **Endo.js/SES** — the **managed-ocap / confined anchor**: a JS guest running `lockdown()`/`harden()`
  **inside** the component (StarlingMonkey). Validated **both** as plain-JS under Node/browser SES (7/7 +
  deny-probe) **and** as a real wasm component (W10, W13). Pick it when the guest *is* JavaScript or you
  want in-realm hardening stacked on the VM — but its **network-capable** import surface means you must
  state the W11 contingency, and you pay ~176×.

**Julia / Route-C.** Julia is the numeric-hot-loop port — discipline + trust, **Route-C only, no native
wasm component**. Route-C (native binary + OS sandbox) is now **unblocked as a future option** — *earned*
by the green Rust + C Route-W baselines per operator directive, not before.

## The two-level validation model  ✅ {#W7}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W7 -->
<!-- canonical facts to project:
  1. `node`/V8 runs **core** wasm modules only and has **no Component-Model support**, so a
  2. **Level 1 — plain-import node gate (in-session, no `.wasm` needed).** For a guest whose imports are
  3. **Level 2 — Canonical-ABI component conformance (the real Rust/C/Endo path).** The operator builds
  4. **`node` validates runtime *behaviour*, never world-binding and never a raw `.component.wasm`.** Read
-->

`node`/V8 runs **core** wasm modules only and has **no Component-Model support**, so a `.component.wasm`
must be **`jco transpile`-d** before `node` can touch it. Validation therefore splits by **how a guest's
imports are shaped** (`wasm/README.md`; doc 16 §0):

- **Level 1 — plain-import node gate (in-session, no `.wasm` needed).** For a guest whose imports are the
  plain-JS namespace — the **mock guest**, and the **Endo.js guest run as plain JS** —
  [`../../../wasm/host/host.mjs`](../../../wasm/host/host.mjs) satisfies imports directly and
  `wasm/harness/conformance.mjs` asserts confinement **behaviour**. Runs *now*; validates the **host +
  harness contract surface**. Does **not** cover a Canonical-ABI (`wit-bindgen`) core module.
- **Level 2 — Canonical-ABI component conformance (the real Rust/C/Endo path).** The operator builds the
  `.component.wasm`, runs **`wasm-tools validate`** — this, **not `node`**, checks **world-binding** — then
  **`jco transpile`** → a JS bundle the harness drives with `node` for runtime **behaviour**.

Stated precisely: **`node` validates runtime *behaviour*, never world-binding and never a raw
`.component.wasm`.** `wasm-tools` proves the component satisfies the world; `jco`→`node` proves it runs,
mediates, and confines *behaviourally*; the guest's **isolation** is the **sandbox's** job (V8 in-session,
**wasmtime in production**), which the harness **trusts** rather than tests (W13).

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

## The host and the conformance harness  ✅ {#W8}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W8 -->
<!-- canonical facts to project:
  1. `wasm/host/host.mjs` is the **one, main-owned JS host**: it provides **all four imports**
  2. `wasm/harness/conformance.mjs` runs **liveness + mediation + a structural confinement check**: it
  3. `wasm/harness/mock-guest.mjs` + `run.mjs` are JS stand-ins so the **host + harness validate in-session
  4. **Honest ceiling:** the import-surface BFS is **host-wiring hygiene** — it holds even in plain node
-->

**One main-owned host.** [`../../../wasm/host/host.mjs`](../../../wasm/host/host.mjs) is the *single* JS
host: it provides **all four imports** (locale/rng/market/model-access), **mediates `model-access`** per
[`../../../augment/manager.py`](../../../augment/manager.py) semantics (revoke → budget → caveats →
backend), and keeps the **backend ONLY in a host closure** — never in the guest's world. (One main-owned
host resolved audit findings B2 and B3/B5.)

**The harness proves confinement, not asserts it.**
[`../../../wasm/harness/conformance.mjs`](../../../wasm/harness/conformance.mjs) runs **liveness +
mediation + a structural confinement check**: it BFS-searches the object graph reachable from the guest's
`imports` and asserts the **backend is absent** (audit O1). `wasm/harness/mock-guest.mjs` + `run.mjs` are
JS stand-ins so the **host + harness validate in-session before any `.wasm` exists**;
`wasm/harness/run-component.mjs` drives a real jco-transpiled component through the **same** harness.

**Honest ceiling — the single most important caveat about the harness.** The import-surface BFS is
**host-wiring hygiene**: it confirms the host author put the backend in a closure with no property path
into the imports, and it **holds even in plain node with no sandbox at all**. So it is evidence the **host
is wired correctly**, *not* evidence a sandbox is enforcing anything. The sandbox's actual enforcement — a
guest that cannot fabricate authority, read host memory, or run reflection over host objects — is a
separate claim, demonstrated under wasmtime in W12–W13.
