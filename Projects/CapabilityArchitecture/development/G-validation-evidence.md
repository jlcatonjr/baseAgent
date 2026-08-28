# G — Validation Evidence (Track-G record)

The metaplan (`../16-wasm-baseline-metaplan.md` §5) defines Track G's deliverable as *this* record:
per gated claim, what was run, on what artifact, and which gate it discharges. Filled from the
operator's runs of `../../../wasm/scripts/` on a machine with the toolchain the authoring sandbox
blocks (rustc 1.98, cargo-component 0.21.1, wasm-tools 1.220, wit-bindgen 0.61.1, wasi-sdk 24, jco
1.4). Command: `bash wasm/scripts/run-all.sh`.

## Route-W baseline — DISCHARGED (operator directive precondition met)

The operator directive: *WASM is the baseline; Route-C is developed only after rigorous Rust and C
Route-W baselines.* Both are now green.

| Guest | Build | World-binding (`wasm-tools validate`) | Live conformance (real component, `run-component.mjs`) | Verdict |
|---|---|---|---|---|
| **Rust** (`wasm/rust`) | ✅ `cargo component build` → component | ✅ VALID — imports the 4 caps (+ wasi from std) + exports `step` | ✅ PASS — `step()→bool`; all 4 caps called via Canonical ABI; `ask()` mediated; backend unreachable | **VALIDATED** |
| **C** (`wasm/ccpp`) | ✅ wasi-sdk clang → core → component | ✅ VALID — imports **only** the 4 caps, **no `wasi:*`** (WASI-free guest) + exports `step` | ✅ PASS — same four assertions | **VALIDATED** |

What each gate proves:
- **World-binding (build-time, `wasm-tools validate`)** — the component actually satisfies
  `world augmented-agent`: its entire import surface is the endowment (locale/rng/market/model-access);
  the C guest imports nothing else at all.
- **Live conformance (`node` on the jco-transpiled component)** — the *compiled* wasm runs, calls its
  capabilities through the Canonical ABI, `ask()` reaches the mediated host backend, and the backend
  is structurally unreachable from the guest. This is confinement *behaviour*, proven not asserted.
- **Containment (C, `containment-probe.c`)** — the memory-unsafe guest compiles to a component whose
  blast radius is its own linear memory; its forged-handle/wild-pointer escape attempts cannot name
  host memory or un-imported authority. Built as a standalone diagnostic core module.

**Consequence:** per the directive, Route-C (native + OS sandbox) is now *unblocked as a future
option* — earned by the Rust + C Route-W baselines, not before.

## SES-in-wasm (§F3) — OPEN (node evidence in; StarlingMonkey verdict pending)

| Claim | Evidence | Status |
|---|---|---|
| The Endo.js guest is a conformant, confined augmented agent | `run-conformance.mjs` — 7/7 PASS (all 4 accessors, mediation, backend unreachable) | ✅ |
| SES `lockdown()` gives a real boundary **under node/V8** | `deny-probe.mjs` — baseline LEAKS ambient authority + mutable intrinsics; under lockdown+Compartment all three escapes BLOCKED | ✅ (node only) |
| SES `lockdown()` holds **inside StarlingMonkey** (the wasm component) | `jco componentize` of the bundled `entry.mjs`, then the in-wasm deny-probe | ⏳ **PENDING** |

Honest status (doc 05 §F3): node-passing does **not** imply StarlingMonkey-passing. Operator-run
progress toward the in-wasm verdict — every plumbing/toolchain gate cleared, each error resolved:
1. WIT `stream` keyword → renamed `stream-handle` (shared fix; unblocked all three guests).
2. `entry.mjs` top-level-await/dynamic-import → static import (StarlingMonkey Wizer pre-init forbids it).
3. bare `import "ses"` unresolved → `jco componentize --bundle` (jco's built-in Rolldown bundler),
   `ses` in `wasm/endojs/node_modules` (anchored by `wasm/endojs/package.json`).
4. jco 1.4/componentize-js 0.10 too old → upgraded to jco 1.32 / componentize-js 0.22 (+ the
   `@bytecodealliance/preview2-shim` runtime dep). Cleared root-owned `~/.npm` + global node_modules
   from earlier `sudo` runs.

**§F3 VERDICT — REFUTED (for our capability model, current toolchain).** With all plumbing cleared,
componentize-js **0.22** (StarlingMonkey) does **not provide our resource-based WIT world imports as
loadable modules** to the guest: `import { getView } from "baseagent:abm/locale"` fails at Wizer
top-level eval — `Error loading module "baseagent:abm/locale": No such file or directory`. Every
capability is a `resource` + accessor returning a resource; componentize-js's import registration does
not cover resource-bearing imported interfaces (the README itself: *"experimental, no guarantees"*).
Confirm with `jco componentize … --bundle --debug-bindings` (prints the `IMPORT{i}_NAME` list — our
four interfaces are absent).

**Consequences (all honest, none affecting the baseline):**
- The **naive SES-in-wasm-via-componentize path does not work for a resource-rich capability WIT** in
  jco 1.32 / componentize-js 0.22. This is exactly the outcome doc 05 §F3 flagged as possible.
- The **Endo.js anchor remains fully validated under Node/browser SES** (`run-conformance.mjs` 7/7 +
  `deny-probe.mjs`: baseline leaks, lockdown+Compartment blocks all three). Route-W-for-JS awaits
  componentize-js resource-import support, OR a WIT-import shape componentize supports today (a
  JS-only, non-resource import surface — a separate design question, not a change to the frozen
  contract Rust + C validate).
- **Rust + C Route-W remain green** — the WASM baseline is unaffected.

## Toolchain / environment notes (for reproducibility)
- All builders are absent in the authoring sandbox; these results are the operator's. In-session the
  authoring side independently built + validated + ran the **C** component end-to-end (same result).
- cargo-component must be current (≥ 0.21); 0.13.x requests the retired `wasm32-wasi` target and fails
  on rustc ≥ 1.82.
- `stream` is a reserved WIT keyword (WASI 0.3) — the rng resource is `stream-handle`.
- Run builds **without `sudo`** (only `00-install-toolchain.sh` needs it, for `/opt`); mixing leaves
  root-owned artifacts.
