# component-host — the real component under wasmtime (item 1, the enforcing runtime)

Hosts the operator-built **augmented-agent C component** on a genuine **wasmtime 48** runtime (not
`jco`→`node`): satisfies the WIT imports (`locale/rng/market/model-access`) with a **mediated** host
whose model backend is a Rust closure the guest has **no WIT path to**, applies **fuel + memory
`StoreLimits`** to the agent's activation, and runs `step()`.

Build + run (writable cargo dirs):
```bash
CARGO_HOME=$TMPDIR/cargohome CARGO_TARGET_DIR=$TMPDIR/cht cargo run --release
```

Captured output (wasmtime 48.0.1, real C component `wasm/wasm-artifacts/ccpp-augmented.component.wasm`):
```
A normal:  step-alive=true  backend-calls=1  (mediated ask reached host backend)
B revoked: step-alive=true  backend-calls=0  (mediation refused -> backend NOT reached)
RESULT: real C component under wasmtime OK — world-binding valid, mediation enforced,
        backend a host closure, agent ran under fuel+memory limits.
```

**What this proves (stronger than the node behaviour harness):** under a real Component-Model runtime,
the guest instantiates and runs (world-binding), every `ask` is **mediated** (revoke → the backend is
**not reached**, `backend-calls=0` — verify-before-trust), the **backend is unreachable** from the guest
(a host closure, no import path — now behind wasmtime's real memory isolation, not a JS BFS), and the
activation runs **under fuel + memory limits**. This is item 1's *enforcing runtime* for the real agent,
not just its world-binding validation.

Ceiling: this runs the runtime tier; the **OS sandbox (Layer C)** that wraps the host process is proven
separately on Linux (`../layerc-escape-tests.sh`, 4/4). The full end-to-end = this host **inside** those
Layer-C gates on Linux (composition of two independently-proven tiers). T6 + host-TCB remain ⛔.
