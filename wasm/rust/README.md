# wasm/rust — Rust augmented-agent as a WASM component (Route-W reference spoke)

The **reference** Route-W guest: a Rust crate that binds `world augmented-agent` from the frozen
`baseagent:abm` WIT and compiles (operator-side) to a WebAssembly **component** run by the shared
Phase-0 host. It re-expresses one augmented Schelling/ZI agent's `step()` — the behaviour already in
`ports/rust/` — over the component's imports. It is the *component binding* of that model logic, not
new model logic. Parent: `Projects/CapabilityArchitecture/16-wasm-baseline-metaplan.md`; plan:
`.../development/W-rust-route-w.plan.md`.

## Files
| Path | Role |
|---|---|
| `wit/baseagent-abm.wit` | **synced copy** of the main-owned frozen contract (`../../wit/`) — provenance in its header |
| `src/lib.rs` | the guest: `impl Guest { fn step() -> bool }`; acquires each cap via its host-minted accessor |
| `Cargo.toml` | cargo-component config; `[package.metadata.component]`; versions pinned (audit O4) |
| `BUILD.md` | operator runbook — both build targets, both validation levels, the core-module caveat |
| `.gitignore` | excludes generated `src/bindings.rs` + `target/` |

## The doc-08 §4.1 dual axis (kept distinct)
- **Ownership = compile-time POLA** — the guest's authority *is* the world's four imports; it cannot
  name the backend/grid/order-book at all. Proven by **source review of `src/lib.rs`** + a clean
  `cargo component build`.
- **Wasm sandbox = runtime isolation** — the backend is unreachable and `model.ask` stays mediated.
  Proven only by **`wasm/harness/conformance.mjs` on the operator's `.wasm`**, never by the source.

Source review proves the former; the harness proves the latter. Do not conflate them.

## Honest ceilings
- **Not built/run in-session** — cargo/rustc/cargo-component/wasm-tools/jco are operator-OOB (probed
  2026-08-28). Authoring did static review only.
- **Version-fragile** (cargo-component/wit-bindgen/wasm-tools/jco/adapter) — pinned, not asserted
  canonical; both `wasm32-wasip2` and `wasm32-wasip1 + adapter` documented.
- **This crate consumes, does not own, the Phase-0 host + harness** (audit B2). Contract issues go to
  `main`, never a fork of the WIT.

Build + validate: see **`BUILD.md`**.
