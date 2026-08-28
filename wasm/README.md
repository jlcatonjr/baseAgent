# wasm/ — Route-W: the framework's WASM-baseline confinement path (Phase 0 = the frozen contract)

This directory is the **shared, main-owned contract** every Route-W language guest binds (metaplan
`../Projects/CapabilityArchitecture/16-wasm-baseline-metaplan.md`). Phase 0 is **frozen and validated
in-session**; the three language guests (Rust, C/C++, Endo.js) are Phase-1 spokes that consume it.

## What Phase 0 froze (and why)

| Path | Role | Audit fix it resolves |
|---|---|---|
| `../wit/baseagent-abm.wit` | the `augmented-agent` world — **now with resource accessors** (`get-view`/`get-stream`/`get-handle`/`get-model`) so a guest can actually acquire its handles | **B4** (the world was not instantiable) |
| `host/host.mjs` | the **one JS host**: provides ALL FOUR imports (locale/rng/market/model-access); mediates `model-access` per `../augment/manager.py` semantics; the backend lives ONLY in a host closure | **B2** (host is main-owned, not per-guest), **B3/B5** (all four imports, in JS) |
| `harness/conformance.mjs` | the **conformance harness**: liveness + mediation + a structural **confinement** check (backend unreachable from the guest's import surface) | **O1** (confinement proven, not asserted) |
| `harness/mock-guest.mjs`, `harness/run.mjs` | JS stand-ins so the host+harness validate in-session before any `.wasm` exists | — |
| `wasm-artifacts/` | drop-zone for operator-built `.wasm` (naming: `<lang>-augmented.core.wasm`, `<lang>-augmented.component.wasm`) | — |

Validate Phase 0 now: `node wasm/harness/run.mjs` → all conformance checks PASS against the mock guest.

## The two-level validation model (audit B1/O3 — the toolchain reality)

`node`/V8 runs **core** wasm modules only; it has **no Component Model support**, so a
`.component.wasm` must be `jco transpile`-d first. Hence:

- **Level 1 — core-module node gate (real, in-session on an operator artifact).** The operator builds
  a **core** wasm module of the guest; `node` instantiates it, `host/host.mjs` satisfies its imports,
  and `harness/conformance.mjs` asserts confinement *behaviour*. This is the primary gate.
- **Level 2 — component conformance.** The operator builds the `.component.wasm`, runs
  `wasm-tools validate` (this — **not** `node** — is what checks **world-binding**) and
  `jco transpile`; `node` then runs the transpiled bundle through the *same* harness.

`node` validates runtime *behaviour*, never world-binding and never a raw `.component.wasm`.

## How a guest binds (all three languages, identically)

1. Bind `world augmented-agent` from `../wit/baseagent-abm.wit`.
2. In `step()`, acquire each capability via its accessor (`locale.get-view()`, `rng.get-stream()`,
   `market.get-handle()`, `model-access.get-model()`) — the **host mints** the scoped handle.
3. Never hold the backend: it is not in the world. `model.ask()` is the only path, and it is mediated.
4. Build a **core module** (Level 1) and a **component** (Level 2) per the guest's `BUILD.md`; drop
   both in `wasm-artifacts/`; run the harness.

## Honest ceiling

The **build is operator-OOB** (no wasm builders in-session — no `cargo`/`rustc`, no clang `wasm32`
target, no `wasm-tools`/`jco`). What is validated in-session is the **host + harness logic** (against
the mock guest) and the WIT well-formedness by inspection. Every "the guest compiles / runs / is
confined" claim on a real `.wasm` is the operator's, produced by the guest's `BUILD.md` and checked
by this harness. Route-C is **not** built here and is deferred behind rigorous Rust + C Route-W
(operator directive).
