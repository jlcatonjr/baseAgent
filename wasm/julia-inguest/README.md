# Julia models inside a WebAssembly guest (P0-JULIA-SPIKE, julia-* pairs)

**Written for:** whoever maintains or extends the Julia in-guest substrates of the battery
(`tmp/by-week/2026-W40/wasm-in-guest-models.plan.md`).

## What this is

Each battery model (zi, schelling, sugarscape) runs **whole inside a wasm32 guest** as a **Julia-subset port**:
the model restated in an allocation-free subset of Julia and compiled with no Julia runtime. The ports are
certified against native Julia (`ports/julia/models/*.jl`), not compiled from it, and the battery must label them
"Julia-subset port". dga is deferred by the operator.

## Why a subset (the route verdict, 2026-10-02)

| route | what it is | verdict for a whole model |
|---|---|---|
| J-a | Julia's LLVM IR, retargeted to wasm32 and lowered by wasi-sdk clang-18 | works only for code that never allocates; idiomatic model code calls the Julia runtime and GC (`ijl_gc_*`) |
| J-b | WebAssemblyCompiler.jl | emits WasmGC with no linear memory, so it cannot become a component (`wasm/julia/FEASIBILITY.md` §7.1) |
| **J-c** | **the model restated in an allocation-free subset, compiled through the J-a toolchain** | **works for all three models** |

The subset rules are:
- state lives in a static Int64 arena (`arena.c`), reached by raw pointer;
- no arrays, Dicts, Strings, Symbols or `Union{Nothing,…}`;
- nothing that can throw: raw `urem_int`, `reinterpret`, `x % Int32`, `sqrt_llvm`, `rint_llvm`.

The build enforces this. A scalar core may import only its decision seam, so a leaked runtime call fails the
build.

## Results

**Scalar cores against native Julia** (`run-inguest.mjs`). The END line and decision count are identical on every
cell: seeds 0–9 × 4 stub answerers, so 40 cells per model.

| model | core size | seam import | cells |
|---|---|---|---|
| zi | 2.7 KB | `$root."ask-zi"` | 40/40 |
| schelling | 5.7 KB | `$root."ask-ctx"` | 40/40 |
| sugarscape | 4.7 KB | `$root."ask-desc"` | 40/40 |

The stubs are:
- **empty:** every decision falls back to the rule.
- **last:** the last option, or the highest price.
- **hash:** sha256 of the exact native ASK line, mod n. The answer then depends on every decision's inputs.
- **oob:** an out-of-range answer every third decision. Both sides must fall back to the rule there.

**Components** (world `model-guest`, `wit-model/baseagent-model.wit`).
`experiments/battery/compare_inguest_native.mjs --lang julia` gives **27/27** exact matches with native Julia
(3 models × seeds 1–3 × stubs empty/last/hash). It compares prompts, decision stream, accuracy counts and the END
line. Parity is **9/9** (`--no-ask` equals native rule-only), and the import policy passes (julia: decide + wasi:*).

## How a component is put together

- **Core.** The Julia IR with its seam imports turned into internal calls.
- **`julia_glue.c`.** It maps each seam call to the shared transport `wasm/inguest/common/decider_transport.c`,
  the same file the C and C++ components link. Minting (one decider per agent id), the typed request, `--no-ask`,
  the single-use rule and END capture are therefore shared code.
- **END line.** The glue formats it as Julia prints a Float64 (`jl_repr`, checked by `check-jl-repr.sh`).
- **Agent ids.** These follow the native conventions: zi trader aid; schelling and sugarscape creation index.

## Platform caveat (schelling)

Native Julia's `mean_same_kind_fraction` uses `sum`, which LLVM vectorises. Its order of additions therefore
depends on the CPU's vector width. `schelling_subset.jl` (`sum_like_base`) reproduces the aarch64 (NEON) order
of Julia 1.12 / LLVM 18. It was checked against `Base.sum` on 20,440 random vectors of length 2–1023 before it was
used. On an x86-64 machine, native Julia sums in a different order, so a cell can differ from it in the last
digit of `seg0`/`segF` without any modelling difference.

## Files

| file | role |
|---|---|
| `zi_subset.jl`, `schelling_subset.jl`, `sugarscape_subset.jl` | the subset ports; each function names the native function it restates |
| `subset_rt.jl` | shared by the ports: arena access, the SplitMix64 RNG, `round(x, digits=6)` |
| `arena.c` | the static state arena (16,384 Int64 slots), linked into each core |
| `julia_glue.c` | seam → shared transport; the model entry and the END line |
| `run-inguest.mjs` | scalar-core equivalence against native Julia |
| `check-jl-repr.sh` | `jl_repr` against Julia's `repr` on 3,028 values |
| `../scripts/build-inguest-julia.sh` | IR → scalar core (+ gate) → component (+ import policy, transpile) |

```
bash wasm/scripts/build-inguest-julia.sh                       # all three; or name models
node wasm/julia-inguest/run-inguest.mjs --model schelling      # seeds 0-9 x empty,last,hash,oob
node experiments/battery/compare_inguest_native.mjs --lang julia
bash wasm/julia-inguest/check-jl-repr.sh
```

## Limits

- **Second implementation.** A subset port is a second implementation of each model, held to native Julia by the
  gates above. A change to a native Julia model must be mirrored here.
- **Fixed configuration.** Each port fixes its native `--augmented` defaults (grid size, agent count, threshold).
  Only `--seed`/`--steps` vary.
- **Confinement.** One component instance holds every agent. It confines the model as a whole, not agents from
  one another (plan §6).
