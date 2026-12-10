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

Same Schelling run (30×30, 720 agents, threshold 0.7, seed 42) on five engines: the pure-JS Endo.js
framework (no wasm, no lockdown), the **same** framework under a real **SES realm** (`lockdown()` +
`harden()`, no wasm), and the C / Rust / Endo.js-SES **components**. `ns/agent-step` normalizes for the
per-engine tick counts.

| engine | ns/agent-step | relative | boundary |
|---|---:|---:|---|
| Endo.js framework (pure JS, no lockdown) | 2,766 | ×1.00 | none (discipline only) |
| **Endo.js framework + SES lockdown (no wasm)** | **2,792** | **×1.01** | in-realm ocap (harden) |
| **C wasm component** | **34,171** | **×12.4** | wasm Component-Model |
| **Rust wasm component** | **34,979** | **×12.7** | wasm Component-Model |
| Endo.js/SES wasm component | 488,100 | ×176.5 | JS engine inside wasm |

**Reading it.** Two results, both central to the framework's plain-vs-confined thesis:

1. **The SES runtime ocap boundary is essentially free.** Locking down the realm and hardening every
   capability (transitive freeze — the genuinely tamper-proof in-realm confinement, `sesActive()` true)
   costs **~1%** per step. Frozen objects and closure-captured state are the same speed as plain ones
   under V8. So *confinement within a JS realm is nearly zero-cost*.
2. **The wasm boundary is the expensive one.** C and Rust are within ~1% of each other (a trivial
   actuator step is all boundary-crossing + host work, none language-specific), and both are ~12×
   *slower* than the in-realm framework. That ×12 is the Component-Model tax — resource handle
   acquire/borrow/drop + the `ask` round-trip — paid per agent per tick. The SES *component* (~×170) is
   a whole JS engine instantiated inside wasm.

The lesson: **you don't pay for confinement, you pay for the wasm boundary.** SES gives a real ocap
boundary in-realm for free; wasm buys you OS-grade isolation of untrusted/native guest code, at ~12×
per crossing. Which tier a model wants is a real, now-quantified trade — not a guess.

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
| `bench.mjs` | actuator throughput — five engines on the same Schelling run |
| `bench-lockdown-child.mjs` | the SES-lockdown framework row, measured in its own process (lockdown is process-global); spawned by `bench.mjs` |
| `bench-compute.mjs` | in-guest compute — the `y N` loop, slope = ns/iteration |

Both require the built components in `../wasm-artifacts/<lang>-augmented-transpiled/`
(`../scripts/build-*.sh`). The `y N` compute action lives in every guest
(`../ccpp/src/guest.c`, `../rust/src/lib.rs`, `../endojs/guest.mjs`) and the `compute` host mode in
`../demo/model-hosts.mjs`.
