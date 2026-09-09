# wasm/ — Route-W: the framework's WASM-baseline confinement path (Phase 0 = the frozen contract)

This directory is the **shared, main-owned contract** every Route-W language guest binds (metaplan
`../Projects/CapabilityArchitecture/16-wasm-baseline-metaplan.md`). Phase 0 is **frozen and validated
in-session**; the four language guests (Rust, C/C++, Endo.js, Python) are Phase-1 spokes that consume
it. (Python is a fourth guest admitted by operator directive, 2026-09-06 — a main-ratified metaplan
scope extension bounded to `python/` + `scripts/build-python.sh`; it edits no Phase-0 artifact.)

## What Phase 0 froze (and why)

| Path | Role | Audit fix it resolves |
|---|---|---|
| `../wit/baseagent-abm.wit` | the `augmented-agent` world — **now with resource accessors** (`get-view`/`get-stream`/`get-handle`/`get-model`) so a guest can actually acquire its handles | **B4** (the world was not instantiable) |
| `host/host.mjs` | the **one JS host**: provides ALL FOUR imports (locale/rng/market/model-access); mediates `model-access` per `../augment/manager.py` semantics; the backend lives ONLY in a host closure | **B2** (host is main-owned, not per-guest), **B3/B5** (all four imports, in JS) |
| `harness/conformance.mjs` | the **conformance harness**: liveness + mediation + a structural **confinement** check (backend unreachable from the guest's import surface) | **O1** (confinement proven, not asserted) |
| `harness/mock-guest.mjs`, `harness/run.mjs` | JS stand-ins so the host+harness validate in-session before any `.wasm` exists | — |
| `wasm-artifacts/` | drop-zone for operator-built `.wasm` (naming: `<lang>-augmented.core.wasm`, `<lang>-augmented.component.wasm`) | — |

Validate Phase 0 now: `node wasm/harness/run.mjs` → all conformance checks PASS against the mock guest.

## The two-level validation model (audit B1/O3; refined by the W-rust reference-exerciser finding)

`node`/V8 runs **core** wasm modules only; it has **no Component Model support**, so a
`.component.wasm` must be `jco transpile`-d first. But there is a second subtlety the Rust spoke
surfaced: **a `wit-bindgen`/`cargo-component` core module does NOT speak a plain-JS import ABI** — it
speaks the **Canonical ABI** (flattened params, `cabi_realloc`, linear-memory string lifting), which
`host/host.mjs`'s plain `getView()`/`getModel()` functions cannot satisfy directly. So the levels map
to guests by *how the guest's imports are shaped*, not one-size-fits-all:

- **Level 1 — plain-import node gate (in-session, no `.wasm` needed).** For a guest whose imports are
  the plain-JS namespace — the **JS mock guest** and the **Endo.js guest run as plain JS** —
  `host/host.mjs` satisfies the imports directly and `harness/conformance.mjs` asserts confinement
  *behaviour*. This is what validates the **host + harness contract surface in-session** (it runs
  now). It also covers a hypothetical hand-written-simple-ABI core module, but **not** a
  Canonical-ABI (`wit-bindgen`) core module.
- **Level 2 — Canonical-ABI component conformance (how the real Rust/C/Endo components validate).**
  The operator builds the `.component.wasm`, runs `wasm-tools validate` (this — **not** `node` — is
  what checks **world-binding**), then `jco transpile` → a JS bundle whose generated glue `host.mjs`
  feeds; `node` runs that bundle through the *same* harness for runtime *behaviour*. This is the real
  behavioural gate for the Canonical-ABI guests.

`node` validates runtime *behaviour*, never world-binding and never a raw `.component.wasm`. **Known
Level-2 reconciliation point (W-rust finding #2):** `jco` may surface a WIT `result<_, ask-error>` as
throw-on-error rather than the `{tag, val}` shape `host.mjs` returns for the mock; the guests are
clean either way, and the host/harness `result` handling is reconciled against `jco`'s actual
lowering when Level-2 is first run on an artifact.

## How a guest binds (all four languages, identically)

1. Bind `world augmented-agent` from `../wit/baseagent-abm.wit`.
2. In `step()`, acquire each capability via its accessor (`locale.get-view()`, `rng.get-stream()`,
   `market.get-handle()`, `model-access.get-model()`) — the **host mints** the scoped handle.
3. Never hold the backend: it is not in the world. `model.ask()` is the only path, and it is mediated.
4. Build a **core module** (Level 1) and a **component** (Level 2) per the guest's `BUILD.md`; drop
   both in `wasm-artifacts/`; run the harness.

## Honest ceiling

For the Rust/C/Endo.js spokes the **build was operator-OOB** in their authoring sessions (no wasm
builders present — no `cargo`/`rustc`, no clang `wasm32` target, no `wasm-tools`/`jco`); what those
sessions validated in-session was the **host + harness logic** (against the mock guest) and the WIT
well-formedness by inspection, with every "the guest compiles / runs / is confined" claim on a real
`.wasm` left to the operator via the guest's `BUILD.md`.

**Endo.js later joined Python as in-session-validated on a real `.wasm` — in a subsequent
baseAgent-rooted session (2026-09-08) where `jco 1.32.1` and `wasm-tools` *were* present.**
`build-endojs.sh` rebuilt the SES-in-wasm component from the generic-actuator `guest.mjs`, cleared
`wasm-tools validate` (world-binding) and the shared `harness/run-component.mjs` Level-2 gate (4/4:
liveness / capabilities-through-canonical-ABI / mediation / confinement), and the component was then
driven through the demo host across all five models (schelling segregation → 0.9115, == the Rust
column; sugarscape / ZI / Axtell / DGA dynamics all correct) and wired into the viewer as the
"Endo.js (JS-in-wasm component, live)" column. Two honesty bounds remain: (1) the **browser** render is
still operator-run (no browser in the sandbox), exactly as for the C/C++/Rust/Julia columns — node is
the in-session gate; (2) the **SES-in-wasm §F3** question (running the deny-probe *inside* the
component) is **still open** — the build proves the component builds/runs/mediates/confines at the WIT
boundary, not that `lockdown()`/`harden()` hold their in-realm guarantees inside StarlingMonkey.

**Python is the exception: it was built AND validated in a baseAgent-rooted session (2026-09-06)** —
`wasm/scripts/build-python.sh` cleared G0 (componentize-py binds the frozen resource imports), G1
(component built), G2 (`wasm-tools validate`), and G3 (Level-2 live/mediated/confined, 4/4 PASS) on
the real `.wasm`, graded by the **shared** `harness/run-component.mjs` — the same rig and the same
confinement/mediation/liveness assertions that grade the other guests. Because componentize-py embeds
CPython (the full WASI surface, sockets/filesystem included), the harness was upgraded (main-ratified
Phase-0 change, 2026-09-06) to pick a **guest-appropriate WASI backend**: it detects whether a guest
imports any WASI interface the no-op stub does not cover and, if so, feeds it real `preview2-shim` WASI
that is **authority-stripped** (no filesystem preopens, network denied — so real WASI grants no ambient
authority and the confinement claim holds); light guests (Rust/C/Endo.js) keep the unchanged no-op
stub, so their prior passes are untouched. The harness prints which backend it used. See
`harness/wasi-stub.mjs` (`buildWasiImports`) and `python/BUILD.md`.

Route-C is **not** built here and is deferred behind rigorous Rust + C Route-W (operator directive).
