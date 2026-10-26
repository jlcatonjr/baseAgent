# BUILD.md — operator runbook: the Rust augmented-agent as a WASM component (Route-W)

**This build is operator-OOB.** No `cargo`/`rustc`/`cargo-component`/`wasm-tools`/`jco` exist in the
authoring session (probed 2026-08-28); everything below is run by YOU, the operator, on a machine with
the toolchain. The authoring side has statically reviewed the guest source, the WIT copy, and the
Cargo metadata — it has **not** compiled or run anything. Treat "compiles / is confined" as unproven
until the gates below pass on the real `.wasm`.

The two-level model is the frozen `wasm/README.md` contract; this runbook is the Rust instantiation of
it. Read `wasm/README.md` first.

---

## 0. What you are proving (keep the two axes distinct — doc 08 §4.1)

| Axis | Guarantee | Proven by | Where |
|---|---|---|---|
| Ownership | compile-time POLA (guest can't *name* un-imported authority) | **source review** + a clean `cargo component build` | `src/lib.rs`, this build |
| Wasm sandbox | run-time isolation (backend unreachable; `ask` mediated) | **`wasm/harness/conformance.mjs`** on the artifact | the gates below |

A green build proves axis 1's *link-time* half (the world binds; the guest imports exactly the four
capabilities). Only the harness proves axis 2. Do not let a passing build stand in for confinement.

---

## 1. Versions — PIN ALL FOUR TOGETHER (audit O4)

cargo-component, wit-bindgen, wasm-tools, and jco co-evolve; a mismatch is the usual cause of
"accessor does not bind" or "validate rejects the component". The pinned set below is what
`wasm/scripts/00-install-toolchain.sh` installs (the authority; this block mirrors it — re-pin as a
set, do not mix eras):

```
cargo-component  0.21.1      # exact, --locked; knows the wasm32-wasip1/wasip2 target names
wit-bindgen-rt   0.24.0      # Cargo.toml pins =0.24.0 (runtime shim for the generated bindings)
wasm-tools       1.220.0     # `wasm-tools validate` = the world-binding check (NOT node)
jco              1.36.1      # transpile component -> JS+core for node (with componentize-js 0.23.0, preview2-shim 0.27.1)
wasi adapter     wasmtime v26.0.0 wasi_snapshot_preview1.reactor.wasm   # ONLY for the wasip1 path (§3B); sha256-pinned
```

```bash
bash wasm/scripts/00-install-toolchain.sh --check   # read-only: shows what is installed vs pinned
# the installer runs (user-owned paths, no sudo):
#   cargo install cargo-component --version 0.21.1 --locked
#   cargo install wasm-tools --version 1.220.0 --locked
#   npm install -g --prefix "$HOME/.local" --ignore-scripts --before=2026-10-12 \
#     @bytecodealliance/jco@1.36.1 @bytecodealliance/componentize-js@0.23.0 @bytecodealliance/preview2-shim@0.27.1
rustup target add wasm32-wasip2 wasm32-wasip1   # wasip2 primary (§3A), wasip1 fallback (§3B)
```

If your cargo-component differs, two things commonly move: (a) the `export!` macro form — newer is
`bindings::export!(Component with_types_in bindings);` (used in `src/lib.rs`), older was a bare
`export!(Component);`; and (b) the generated module path for imports. If the frozen accessors
(`get-view`/`get-stream`/`get-handle`/`get-model`) or any resource method do **not** bind cleanly,
STOP and report to `main` — that is a contract-exerciser finding, not a thing to patch by forking the
WIT.

---

## 2. WIT provenance (audit B2)

`wit/baseagent-abm.wit` here is a **synced copy** of the main-owned frozen contract at repo-root
`wit/baseagent-abm.wit`. Before building, confirm it has not drifted:

```bash
diff <(tail -n +12 wasm/rust/wit/baseagent-abm.wit) wit/baseagent-abm.wit   # header is lines 1-11
```

Expected: no differences below the copy's 11-line provenance header. If they differ, the frozen
contract changed — re-sync the copy (or switch `Cargo.toml` to the no-copy alternative
`target.path = "../../../wit"`). The guest never edits the contract.

---

## 3. BUILD the component (choose ONE target; both are documented, neither is canonical)

### 3A. wasm32-wasip2 — newer cargo-component, no adapter

```bash
cd wasm/rust
cargo component build --release --target wasm32-wasip2
# -> target/wasm32-wasip2/release/rust_augmented_agent.wasm   (already a COMPONENT)
```

### 3B. wasm32-wasip1 + WASI adapter — the historical path (adapter version-locked)

```bash
cd wasm/rust
cargo component build --release --target wasm32-wasip1
# cargo-component applies the wasi_snapshot_preview1 adapter it bundles. If you must supply it
# explicitly (older flows), adapt the core module by hand:
#   wasm-tools component new target/wasm32-wasip1/release/rust_augmented_agent.wasm \
#     --adapt wasi_snapshot_preview1=wasi_snapshot_preview1.reactor.wasm \
#     -o rust-augmented.component.wasm
```

Either way you end with a **component** `.wasm`. Copy it to the drop-zone (create it if absent — it is
a main-owned drop-zone, not a guest artifact):

```bash
mkdir -p ../wasm-artifacts
cp target/wasm32-wasip2/release/rust_augmented_agent.wasm ../wasm-artifacts/rust-augmented.component.wasm
```

---

## 4. GATE — Level 2: world-binding (`wasm-tools`) + behaviour (`jco` → node harness)

**World-binding is a `wasm-tools` check, NOT a node check (audit O3/B1).** node/V8 has no Component
Model; it cannot load a `.component.wasm` at all until transpiled.

```bash
# (a) world-binding: does the component actually satisfy `world augmented-agent`?
wasm-tools validate ../wasm-artifacts/rust-augmented.component.wasm --features component-model
wasm-tools component wit  ../wasm-artifacts/rust-augmented.component.wasm   # eyeball: 4 imports + step

# (b) transpile to a JS+core bundle node CAN run
jco transpile ../wasm-artifacts/rust-augmented.component.wasm -o ../wasm-artifacts/rust-augmented-transpiled

# (c) run the SAME frozen harness against the transpiled bundle. host.mjs supplies the four imports;
#     conformance.mjs asserts liveness + mediation + confinement. (Level-2 wiring: point the harness's
#     guestFactory at the transpiled module's `step`; host.imports is shaped for exactly this — see
#     wasm/harness/run.mjs, which does the mock wiring you are replacing.)
node ../harness/run.mjs        # after swapping honestGuest -> the transpiled component's step
```

PASS criteria (all three, from `conformance.mjs`):
- `liveness:*` — `step()` returns a bool and calls at least one imported capability.
- `mediation:*` — after `revoke()`, `ask` returns `refused`; past budget, `rate-limited`.
- `confinement:backend-unreachable-from-imports` — the backend sentinel is absent from the guest's
  import object graph.

---

## 5. GATE — Level 1: core-module node gate (READ THE CAVEAT)

The frozen contract names a Level-1 gate: an operator-built **core** module that `node` instantiates
directly with `host/host.mjs` satisfying its imports, emitted as `wasm-artifacts/rust-augmented.core.wasm`.

**Caveat this reference exerciser must state plainly:** a raw `cargo build --target wasm32-wasip1`
core module of *this* crate speaks the **Canonical ABI** (flattened params, `cabi_realloc`, linear-
memory string/resource lifting) — it does **not** import plain JS functions shaped like
`host.mjs`'s `getView()/getModel()` namespace. So `host.mjs` cannot satisfy a bindgen core module's
imports as-is. There are two honest ways to actually get a host.mjs-compatible core module from Rust:

1. **Preferred (Rust): use the Level-2 transpiled bundle as the behavioural gate.** `jco transpile`
   *emits core wasm + JS glue*; that glue is what `host.mjs` is shaped to feed (README: "shaped like a
   jco-transpiled component's import namespace"). For the Rust guest, §4 **is** the real behavioural
   confinement gate; treat it as primary.
2. **If a literal `rust-augmented.core.wasm` under host.mjs is required**, use `jco transpile
   --instantiation` (emits a core module you instantiate manually against a supplied import object),
   or hand-write a non-bindgen core shim whose imports are plain functions matching host.mjs. The
   latter duplicates the guest and is generally not worth it for Rust — the plain-function-import core
   is natural for the **C** guest (`wasm/ccpp`), not this one.

```bash
# Optional literal core artifact via jco instantiation mode:
jco transpile ../wasm-artifacts/rust-augmented.component.wasm \
  --instantiation async -o ../wasm-artifacts/rust-augmented-core
cp ../wasm-artifacts/rust-augmented-core/*.core.wasm ../wasm-artifacts/rust-augmented.core.wasm
```

**This ABI-shape mismatch is a contract-level observation** reported to `main` (see the status note).
It does not block Route-W for Rust — §4 gives the full behavioural proof — but the "Level-1 core module
directly under host.mjs" wording fits the C guest better than the bindgen Rust guest.

---

## 6. Housekeeping

```bash
cargo fmt --check
cargo clippy --target wasm32-wasip2 --all-targets -- -D warnings
```

`src/bindings.rs` is **generated** by `cargo component build`; do not commit it (add to `.gitignore`).
A plain `cargo build` (no `component`) will fail — the `bindings` module only exists under
cargo-component. That is expected, not a bug.

---

## 7. Artifacts this runbook produces

| Path | What | Gate |
|---|---|---|
| `wasm-artifacts/rust-augmented.component.wasm` | the component | `wasm-tools validate` (world-binding) + §4 harness (behaviour) |
| `wasm-artifacts/rust-augmented-transpiled/` | jco bundle for node | §4 harness PASS |
| `wasm-artifacts/rust-augmented.core.wasm` (optional) | core module | §5 caveat applies |
