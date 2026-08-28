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
progress toward the in-wasm verdict, each error resolved in turn:
1. WIT `stream` keyword → renamed `stream-handle` (shared fix; unblocked all three guests).
2. `entry.mjs` top-level-await/dynamic-import → static import (StarlingMonkey Wizer pre-init forbids it).
3. bare `import "ses"` unresolved → pre-bundle with esbuild (WIT imports external, ses inlined),
   anchored by `wasm/endojs/package.json`. **Bundle validated in-session.**
4. **CURRENT BLOCKER (not yet the SES verdict):** `componentize-js 0.10.0` fails to generate an
   import wrapper for our **resource-based** WIT interfaces — it looks for a non-existent
   `baseagent__abm$locale.js` and traps. Every capability is a `resource` + accessor; 0.10's
   import-wrapper generation does not cover that. This is a **toolchain-maturity** limit, not a
   contract defect (Rust + C bind the same resource-rich WIT and validate cleanly).

**Next step to clear it:** upgrade to current `jco` (≥ 1.11) + `componentize-js` (≥ 0.18), which
support resource imports (`00-install-toolchain.sh` now installs/force-upgrades to latest). If the
current toolchain still cannot package the resource-rich guest, that is a valid **§F3 refutation**:
the Endo.js anchor stays validated under browser/Node SES (7/7 + deny-probe) and Route-W-for-JS
awaits toolchain maturity. Either way, **the Rust + C WASM baseline is unaffected and validated.**

## Toolchain / environment notes (for reproducibility)
- All builders are absent in the authoring sandbox; these results are the operator's. In-session the
  authoring side independently built + validated + ran the **C** component end-to-end (same result).
- cargo-component must be current (≥ 0.21); 0.13.x requests the retired `wasm32-wasi` target and fails
  on rustc ≥ 1.82.
- `stream` is a reserved WIT keyword (WASI 0.3) — the rng resource is `stream-handle`.
- Run builds **without `sudo`** (only `00-install-toolchain.sh` needs it, for `/opt`); mixing leaves
  root-owned artifacts.
