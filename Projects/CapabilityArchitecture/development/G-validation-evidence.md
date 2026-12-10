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

## SES-in-wasm (§F3) — RESOLVED (node evidence + in-component deny-probe PASS; see the §F3 VERDICT and RB1 sections below)

| Claim | Evidence | Status |
|---|---|---|
| The Endo.js guest is a conformant, confined augmented agent | `run-conformance.mjs` — 7/7 PASS (all 4 accessors, mediation, backend unreachable) | ✅ |
| SES `lockdown()` gives a real boundary **under node/V8** | `deny-probe.mjs` — baseline LEAKS ambient authority + mutable intrinsics; under lockdown+Compartment all three escapes BLOCKED | ✅ (node only) |
| SES `lockdown()` holds **inside StarlingMonkey** (the wasm component) | `jco componentize` of the bundled `entry.mjs`, then the in-wasm deny-probe (RB1) | ✅ **AFFIRMED** — component validates & runs live; **in-wasm deny-probe PASSED 2026-08-30** (P1/P2/P3 DENY; see the §F3 VERDICT and RB1 sections below) |

Honest status (doc 05 §F3): node-passing does **not** imply StarlingMonkey-passing. Operator-run
progress toward the in-wasm verdict — every plumbing/toolchain gate cleared, each error resolved:
1. WIT `stream` keyword → renamed `stream-handle` (shared fix; unblocked all three guests).
2. `entry.mjs` top-level-await/dynamic-import → static import (StarlingMonkey Wizer pre-init forbids it).
3. bare `import "ses"` unresolved → `jco componentize --bundle` (jco's built-in Rolldown bundler),
   `ses` in `wasm/endojs/node_modules` (anchored by `wasm/endojs/package.json`).
4. jco 1.4/componentize-js 0.10 too old → upgraded to jco 1.32 / componentize-js 0.22 (+ the
   `@bytecodealliance/preview2-shim` runtime dep). Cleared root-owned `~/.npm` + global node_modules
   from earlier `sudo` runs.

**§F3 VERDICT — AFFIRMED. SES-in-wasm WORKS.** (Supersedes an earlier REFUTED note, which was wrong:
the blocker was not resources but two fixable issues, isolated with minimal `jco componentize` repros
run in-session.) The real SES-hardened Endo.js agent (`entry.mjs` → `ports/endojs/` core, `lockdown()`
at pre-init) **componentizes into a 14 MB StarlingMonkey wasm component, world-binding-VALIDATES**
(imports the four caps + exports `step`), and **runs live** through the Component-Model host:
`run-component.mjs` → `step()=true`, capabilities called via the Canonical ABI, `ask()` mediated,
backend unreachable. `lockdown()` ran inside StarlingMonkey's Wizer pre-init **without trapping** —
SES's realm-freezing machinery works there. The Phase-0 harness (mock host) still passes 7/7.

The two fixes (each isolated with a 2-line repro):
1. **Versioned import specifier.** componentize-js 0.22 matches the guest's import module to the WIT
   world import **by exact string**, so a `@0.1.0` package needs the version IN the JS specifier:
   `import { getView } from "baseagent:abm/locale@0.1.0"`. Unversioned failed with a misleading
   `No such file or directory`. (This is *not* resource-specific — a plain-function import failed the
   same way unversioned, and a resource import succeeded once versioned.)
2. **Lazy guest construction.** Imported functions may not be called during Wizer pre-init; the guest
   is built on the first `step()` (runtime), not at module top level.

**Consequence:** all **three** canonical Route-W augmented-agent components are validated — **C, Rust,
and Endo.js/SES** — the full WASM-baseline augmented tier across the managed-ocap and native anchors.
The Endo.js anchor is validated **both** under Node/browser SES (7/7 + deny-probe) **and** as a wasm
component. Remaining §F3 refinement (not blocking): an in-wasm run of the deny-probe (a guest that
*attempts* ambient-authority/intrinsic escapes from inside the component) to confirm the SES boundary
*denies* in StarlingMonkey, not just that `lockdown()` runs.

## Toolchain / environment notes (for reproducibility)
- All builders are absent in the authoring sandbox; these results are the operator's. In-session the
  authoring side independently built + validated + ran the **C** component end-to-end (same result).
- cargo-component must be current (≥ 0.21); 0.13.x requests the retired `wasm32-wasi` target and fails
  on rustc ≥ 1.82.
- `stream` is a reserved WIT keyword (WASI 0.3) — the rng resource is `stream-handle`.
- Run builds **without `sudo`** (only `00-install-toolchain.sh` needs it, for `/opt`); mixing leaves
  root-owned artifacts.

## RB1 — in-wasm SES deny-probe: VERDICT = PASS (deny-side shown in-component, 2026-08-30)

The §F3 refinement above is now **evidence-recorded**. The deny-probe was built and run **inside the
StarlingMonkey wasm component** on macOS (Apple Silicon), and every escape was **DENIED in-component**:

| probe | attempt (from in-guest code) | observed |
|---|---|---|
| P1 ambient-authority | `typeof process` / `typeof fetch` reachable? | **DENY** (absent) |
| P2 frozen-intrinsic | `Object.prototype.__x__ = 1` | **DENY** (throws — lockdown froze the primordials) |
| P3 backend-reach | BFS the `imports` surface for the model backend | **DENY** (unreachable) |

**Verdict: PASS** — the SES `lockdown()`/`harden()` boundary actually **denies** from inside
StarlingMonkey, not merely under node/V8. This closes the one genuine confinement *evidence gap* (RB1 /
B2.1). It is WELL-FORMED evidence, **not** total-containment proof, and closes **only** the B2.1 gap —
T6 and host-as-TCB stay ⛔ bounded, never closed.

- **Toolchain:** node v23.7.0, jco 1.32.1, componentize-js 0.22.0, ses (bundled), `@bytecodealliance/preview2-shim`.
- **Recipe (validated):** `jco componentize … --bundle` → `jco transpile … --map(4 WIT imports → probe-host-shims/*)` → `node serve/deploy/denyprobe/deny_probe.mjs`. The import shims are never called by the probe; they only satisfy the component's imports so `step()` runs.
- **Artifacts:** verdict `serve/deploy/denyprobe/denyprobe-verdict.json`; transcript `serve/deploy/transcripts/local/2026-08-30-rb1-denyprobe-inwasm-mac.txt`; harness `wasm/endojs/probe-entry.mjs`; runner `serve/deploy/denyprobe/run-denyprobe.sh`.
