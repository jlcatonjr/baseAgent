# wasm/bench — language speed battery (C vs Rust vs Endo.js, within the framework)

Two benchmarks that answer one question: **how fast is each language when it runs inside the
augmented-agent framework — and why is the difference so hard to see?** Both drive the *real*,
operator-built, `jco`-transpiled WASM components through the shared Component-Model host
(`../demo/model-hosts.mjs`); nothing is mocked. Warmup + median-of-N; every row is measured, never
asserted.

```bash
node wasm/bench/bench.mjs          # #1 actuator throughput  (why C ≈ Rust)
node wasm/bench/bench-compute.mjs  # #2 in-guest compute     (where the languages actually diverge)
```

## The short answer

The reason the three languages look the same in the viewer is **architectural, not a measurement
artifact**: in the generic-actuator design the *model work runs in the JS host*, identical for all
three components. Each agent step is dominated by the **wasm boundary crossing**, not by anything the
guest computes — so two AOT-compiled system languages (C, Rust) land on top of each other, and the only
large gap is the JS-in-wasm engine (SES). Move real work *into* the guest (benchmark #2) and the
languages separate exactly as first principles predict — and C still tracks Rust, because both are
LLVM→wasm.

## #1 — Actuator throughput (`bench.mjs`)

Same Schelling run (30×30, 720 agents, threshold 0.7, seed 42) on four engines: the pure-JS Endo.js
framework (no wasm boundary) and the C / Rust / Endo.js-SES **components**. `ns/agent-step` normalizes
for the per-engine tick counts.

| engine | ns/agent-step | relative |
|---|---:|---:|
| Endo.js framework (pure JS, no wasm) | 2,753 | ×1.00 |
| **C wasm component** | **34,828** | **×12.7** |
| **Rust wasm component** | **34,499** | **×12.5** |
| Endo.js/SES wasm component | 469,988 | ×170.7 |

**Reading it.** C and Rust are within **~1%** — indistinguishable, because a trivial actuator step
(acquire handle → `ask` → execute) is all boundary-crossing and host work, none of which is
language-specific. The pure-JS framework is ~12× *faster* than either wasm component: that ×12 is the
Component-Model boundary tax (resource handle acquire/borrow/drop + the `ask` round-trip) paid per
agent per tick — the price of confinement for a step that does almost no compute. The SES component
(~×173) is a full JS engine instantiated inside wasm, per step.

## #2 — In-guest compute (`bench-compute.mjs`)

The `compute` host hands every agent a `y N` action; each guest runs the **same** N-iteration 32-bit
integer-mix loop *in its own language* (C `uint32_t` / Rust `u32` / JS `Math.imul` + shifts) and posts
the result through a capability (a non-elidable sink — the loop cannot be optimized away; the `sink`
column confirms every step posted). Measuring at work=0 and work=W and taking the **slope** cancels the
fixed boundary/parse/sink cost, leaving **ns per loop-iteration** — raw per-language compute.

| engine | ns/step @0 | ns/step @20k | **ns/iter** | M iter/s | relative |
|---|---:|---:|---:|---:|---:|
| **C wasm** | 47,696 | 96,592 | **2.45** | 409 | ×1.00 |
| **Rust wasm** | 49,172 | 98,869 | **2.49** | 402 | ×1.02 |
| Endo.js/SES wasm | 548,451 | 3,280,492 | **136.6** | 7 | ×55.9 |

(20,000 iterations/agent-step at the high end; ns/iter = slope between work=0 and work=20k. `sink` = ok
on every engine: each agent-step posted its bid, so no loop was optimized away.)

**Reading it.** With the work in the guest, the boundary tax amortizes away and each language runs at
its own speed. C and Rust track each other (both AOT LLVM→wasm — the whole point: two systems languages
compile to near-identical wasm); the JS-in-wasm engine runs the same loop interpreted/JIT-compiled and
is the outlier. This is the honest shape of "language speed within the framework": for real per-agent
compute the language matters and is measurable; for a thin actuator it is invisible by construction.

## Files

| Path | Role |
|---|---|
| `bench.mjs` | actuator throughput — four engines on the same Schelling run |
| `bench-compute.mjs` | in-guest compute — the `y N` loop, slope = ns/iteration |

Both require the built components in `../wasm-artifacts/<lang>-augmented-transpiled/`
(`../scripts/build-*.sh`). The `y N` compute action lives in every guest
(`../ccpp/src/guest.c`, `../rust/src/lib.rs`, `../endojs/guest.mjs`) and the `compute` host mode in
`../demo/model-hosts.mjs`.
