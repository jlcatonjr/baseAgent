# wasm/demo — the capstone: a real ABM whose agents are confined WASM components

`schelling-wasm.mjs` runs a full **Schelling segregation** model in which **every agent's decision is
executed by the validated augmented-agent WASM component** — the same confined component the Route-W
build produces — driven by the Capability-Manager host. It connects every validated piece into one
runnable thing.

```
 model owns the world (grid, RNG, mediated model backend)
        │  per agent, per tick: host sets `currentAgent`, mints its scoped caps, calls component.step()
        ▼
 ONE wasm component (the C or Rust augmented agent)  ──imports──▶  locale / rng / market / model-access
        │  reaches the world ONLY through those host-minted imports; never holds the grid or the backend
        ▼
 baseagent-trace/v1  ──▶  the D3 viewer (viz/) renders it
```

## Run it live in the browser

`index.html` runs the **same** wasm component + host in the browser and **animates** the model —
each agent's decision executed by the confined component, live on a canvas.

```bash
python3 -m http.server        # from the repo root
# open http://localhost:8000/wasm/demo/  — pick the C or Rust component, press play
```

It fetches + `WebAssembly.compileStreaming`s the transpiled component's core modules, supplies the
host imports from the shared `schelling-host.mjs`, and drives the population per tick. Requires the
operator-built artifacts in `wasm/wasm-artifacts/<lang>-augmented-transpiled/` (from
`wasm/scripts/build-*.sh`). The host logic is shared with the node driver below and validated there;
the browser render itself is operator-run (no browser in the authoring sandbox).

## Run it in node (validated in-session)

```
node wasm/demo/schelling-wasm.mjs wasm/wasm-artifacts/ccpp-augmented-transpiled --ticks 40
node wasm/demo/schelling-wasm.mjs wasm/wasm-artifacts/rust-augmented-transpiled --ticks 40
```

| Component | segregation (seed 42, 40 ticks) | mediated `model.ask()` calls |
|---|---|---|
| **C** (WASI-free; imports only the 4 caps) | 0.496 → **0.860** | 28,800 — every agent, every tick, through the host |
| **Rust** (std → wasi stubs supplied) | 0.496 → **0.922** | 1,057 — the guest asks only when unhappy |

Both reproduce Schelling's textbook result **with the agent behaviour running as a confined wasm
component**, and every model consultation routes through the host's mediated `ask` (the augmented
tier's whole point). The run writes `viz/samples/wasm-schelling.trace.json`, which passes
`check_render` and the D3 viewer renders unchanged.

## Why this is the capstone

- **POLA end to end:** the component's entire authority is its four host-minted imports; it cannot
  reach the grid, the RNG's seed, the order book, or the model backend — the backend lives only in a
  host closure, structurally unreachable (the confinement `run-component.mjs` proves).
- **The confinement is real, not asserted:** the agent code runs in wasm linear memory; the host is
  the sole provider of every capability and the sole mediator of `ask`.
- **Language-neutral:** the *same host* drives the C and Rust components identically — the WIT + trace
  contracts made concrete.

## Honest ceiling

The wasm **build** is operator-run (see `../scripts/`); this demo consumes the operator-built,
`jco`-transpiled component. The host here is a demonstration host (a real grid + a stub "stay" model
backend); a production host would supply a real LLM backend behind the same mediated `ask`. The
Endo.js component is not driven here — its Route-W packaging is blocked upstream (componentize-js
resource-import limit, §F3); it runs under Node/browser SES instead.
