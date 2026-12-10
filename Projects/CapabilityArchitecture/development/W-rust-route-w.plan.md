# W-rust — Rust augmented-agent as a WASM component (Route-W reference spoke)

**Builds the reference Route-W integration: a Rust *guest* that binds `world augmented-agent` from
`wit/baseagent-abm.wit`, compiled to a WebAssembly component with `cargo-component`/`wit-bindgen`, run
by the shared host (the Capability-Manager). Proves the host + conformance harness before the
weaker-enforcement languages arrive. Ownership gives compile-time POLA; the wasm sandbox gives runtime
isolation — belt-and-suspenders.**

- **Parent:** `16-wasm-baseline-metaplan.md` · **Realizes:** `08` §4.1 (Rust dual-axis), Track C.
- **Status:** DEVELOPMENT PLAN. Authoring + static checks in-scope now; the `cargo component build`
  step is operator-OOB (no Rust toolchain in-session, probed 2026-08-28).

## 1. Scope
- A Rust **guest crate** (`wasm/rust/`) that implements `world augmented-agent`: exports `step() ->
  bool`; imports `locale`, `rng`, `market`, `model-access`. The Schelling/ZI logic already in
  `ports/rust/` is the behavior; this plan is the *component binding* of it, not new model logic.
- `wit-bindgen`-generated bindings from the frozen WIT (guest side), wired so the endowment = the
  component's imports (link-time binding, doc 15 §4 Route-W).
- A `Cargo.toml` + `cargo-component` metadata. **Target is version-fragile (audit O4):** the runbook
  documents both `wasm32-wasip2` (newer cargo-component) and the historical `wasm32-wasip1` + WASI
  adapter path, and **pins the `cargo-component`/`wit-bindgen`/adapter versions** rather than
  asserting one target as canonical.
- A build runbook (operator) and the conformance inputs the shared node harness needs.

## 2. Deliverables
| Artifact | What | Validated |
|---|---|---|
| `wasm/rust/wit/` (copy of frozen WIT-with-accessors) | the contract the guest binds | in-session (WIT well-formed) |
| `wasm/rust/src/lib.rs` | guest: `impl Guest { fn step()->bool }`, acquires handles via the accessors, calls imported caps | in-session (source review vs wit-bindgen conventions) |
| `wasm/rust/Cargo.toml` + `[package.metadata.component]` | cargo-component config; target pinned + fallback (see §5 O4) | in-session (structure) |
| `wasm/rust/BUILD.md` | runbook: **(core)** `cargo build --target wasm32-wasip1` core module for the Level-1 node gate, **and (component)** `cargo component build --release` → `.component.wasm` + `wasm-tools validate` + `jco transpile` for Level-2 | operator runs |
| `wasm-artifacts/rust-augmented.core.wasm` | Level-1 core module | **operator builds; node harness runs (in-session)** |
| `wasm-artifacts/rust-augmented.component.wasm` (+ transpiled bundle) | Level-2 component | operator builds + `wasm-tools validate` (world-binding); node runs the transpiled bundle |

## 3. Dependencies & coordination
- **Phase 0 gate (blocking):** the main-owned `wasm/wit/` (WIT-with-accessors), `wasm/host/` (JS host,
  all four imports), and `wasm/harness/` must exist and their import signatures be ratified. STOP if
  not. **W-rust does NOT produce the host or harness** (audit B2) — those are Phase-0/main-owned.
- **Reference exerciser:** W-rust is the *first* guest to run against the Phase-0 host+harness,
  surfacing contract bugs early; report them to `main` (the Phase-0 owner) via `SendMessage`, do not
  fork the host.
- **Consumes:** `ports/rust/` model logic (behavior), the Phase-0 host (which mediates `ask` per
  `augment/manager.py` semantics).

## 4. Decision gates (step 0)
1. Operator go for Route-W build authoring (this metaplan) — held.
2. Phase-0 contract frozen — else STOP.
3. `wasm32-wasip2` + `cargo-component` are the current component target — confirm in the runbook; if
   the operator's toolchain differs (wasip1 + adapter), the runbook documents the fallback.

## 5. Honest ceilings
- **Not built in-session** (no `cargo`/`rustc`); the component is authored + runbooked. Compile/run is
  the operator's, then the node harness validates the artifact.
- Ownership gives compile-time POLA *in the guest source*; the *unforgeable* boundary is the wasm
  sandbox at runtime — the plan must not conflate the two (source review ≠ sandbox proof).
- `wit-bindgen`/component-model API surface evolves; pin versions in `Cargo.toml` + runbook.

## 6. Steps → `development/W-rust-route-w.steps.csv`.
