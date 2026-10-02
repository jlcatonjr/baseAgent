# Running the in-guest model components under wasmtime: feasibility (report #17 §11.3 gap 2)

**Written for:** the operator and the agents deciding how to give the in-guest components a second engine and
resource bounds (Layer 3/4). **Date:** 2026-10-02. **Status:** feasibility note only. Nothing was installed or
built for it.

## The problem

Every in-guest component imports `baseagent:model/decide` (wit-model/baseagent-model.wit). Today the host side of
that import is JavaScript (`experiments/battery/inguest_cell.mjs`), so the components run only on node/V8, with no
fuel, timeout or memory bound. The `wasmtime` CLI can run a component, but it can supply only WASI, not a custom
import such as `decide`.

## What is available here (checked 2026-10-02)

| tool | status |
|---|---|
| wasmtime CLI 36.0.16 | installed (`~/.local/bin/wasmtime`); the command route already uses it with pinned `-W` limits |
| `wasmtime run --invoke <FUNCTION>` | present; for a component, export arguments are given as a WAVE value (to verify, step 1 below) |
| `wasm-tools compose` (1.220.0) | present; composes components, satisfying one component's import with another's export |
| `wac` | not installed |
| wasmtime-py | not installed in `.venv` |
| the `wasmtime` Rust crate | not in the offline cargo cache, so an embedder needs a network fetch |

## Options

**A. Compose a decide provider, then run on the wasmtime CLI. No install.**
- **How.** Write a small decide-provider component (C, wit-bindgen c) that exports `baseagent:model/decide`.
  `wasm-tools compose` plugs it into a model component. The result imports only WASI and runs as
  `wasmtime run -W fuel=…,timeout=…,max-memory-size=… -S <the command route's grant> --invoke 'run([...])'`.
- **What it reproduces.** The stub answers that need no prompt:
  - `empty`: every ask -1, which is also the `--no-ask` parity run;
  - `last`: n−1, or hi for zi.

  The END line can be compared with the native port exactly, as the command route does.
- **What it cannot reproduce.**
  - The `hash` stub, which keys on the host-rendered prompt, unless the provider re-implements
    `rebuildAskLine` and the prompt templates in C (a second copy of host code, so not recommended).
  - The host's per-agent accounting, mint cap, budget and revocation, unless restated in the provider.
- **What it gives.** A second engine (Cranelift) and Layer-4 bounds on the real model components, at no install
  cost.

**B. A wasmtime embedder in Python (wasmtime-py). Needs an install.**
- **How.** wasmtime-py would host `decide` in Python and could reach the existing mediation by calling a node helper
  per ask, or by porting `rebuildAskLine`.
- **Install.** `pip install wasmtime` (pinned) into `.venv`.
- **Risk.** Component-model host support in wasmtime-py has historically lagged the Rust API. Check the pinned
  version supports host-defined resources (`decider`) before relying on it.

**C. A wasmtime embedder in Rust. Needs an install (network fetch).**
- **How.** A small Rust host built on `wasmtime::component::bindgen!` for world `model-guest`, implementing
  `decide` (mint cap, budget, revocation, per-agent counters).
- **What it can reproduce.** Every stub: it calls a node helper per ask for the host prompt, or receives the
  rebuilt line and answers from the same stub table.
- **What it gives.** It is the closest match to `inguest_cell.mjs`, with full Layer-4 control (fuel,
  epoch interruption, memory limits via `ResourceLimiter`).
- **Install.** `cargo fetch` of the `wasmtime` crate and its dependencies, a large download.

## Recommendation

1. **Option A first.**
   - **Verify the invocation syntax.** First confirm that `wasmtime run --invoke 'run(["--steps","40","--seed","1"])'`
     accepts the list<string> argument for a component. If not, a two-line WASI `main` wrapper component can call
     `run` instead.
   - **Gate.** Run `empty` and `last` for each language's components under the command route's exact grant and
     limits, and compare the END line with native. This closes "no component has run under wasmtime" for parity
     and move-forcing runs, with no install.
2. **Option C only if per-agent accounting under wasmtime is needed** (for example, before a paid wasmtime run).
   It needs operator approval for the network fetch, via a script such as:

   ```bash
   # operator-run, after review; nothing in this repo runs it automatically
   cargo new --lib wasm/wasmtime-host && cd wasm/wasmtime-host && cargo add wasmtime@<pinned> && cargo fetch
   ```

3. **Not B.** Its component-model support is the least certain of the three for host resources.

## Effect on report #17 §11

After option A, §11.3 gap 2 would read: components run under wasmtime with Layer-4 bounds for prompt-free stub
answers. The full host semantics (budget, revocation, accounting) remain node-only until option C.
