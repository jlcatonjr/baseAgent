# Julia models inside a WebAssembly guest (P0-JULIA-SPIKE)

**Written for:** whoever builds the Julia in-guest substrates of the battery
(`tmp/by-week/2026-W40/wasm-in-guest-models.plan.md`, rows P0-JULIA-SPIKE and julia-*).

## Verdict (2026-10-02)

A whole Julia battery model can run inside a wasm32 guest, as a **Julia-subset port** (route J-c). zi is done
and certified against native Julia. The other two routes do not give a whole-model guest:

| route | what it is | verdict for a whole model |
|---|---|---|
| J-a | Julia's LLVM IR, retargeted to wasm32 and lowered by wasi-sdk clang-18 | works only for code that never allocates; idiomatic model code calls the Julia runtime and GC (`ijl_gc_*`), which the guest does not have |
| J-b | WebAssemblyCompiler.jl | emits WasmGC with no linear memory, so it cannot become a WIT component (`wasm/julia/FEASIBILITY.md` §7.1) |
| **J-c** | **a restatement of the model in an allocation-free Julia subset, compiled through the J-a toolchain** | **works: zi passes** |

J-c's subset rules are:
- state lives in a static Int64 arena (`arena.c`), reached by raw pointer;
- no arrays, Dicts, Strings, Symbols or `Union{Nothing,…}`;
- no operation that can throw (raw `urem_int`, `reinterpret`, `x % Int32`).

The build checks the result. The core's only import must be the decision seam, so any leaked runtime call fails
the build.

## zi: result

`zi.core.wasm` is 2.6 KB. Its imports are exactly `$root."ask-zi"`, and its exports are `run`, `arena_base` and
`memory`.

Against native `julia ports/julia/models/zi_traders.jl --augmented`, it gives an identical END line and ask
count on **40 of 40** cells: seeds 0–9, 25 periods, and four stub answerers.
- **empty:** every decision falls back to the rule.
- **last:** the highest price in range.
- **hash:** sha256 of the exact `ASK … zi …` line, mod n. The answer then depends on every decision's
  inputs, including the standing bid and ask.
- **oob:** an out-of-range answer on every third decision, otherwise as hash. Both legs must fall back to the
  rule there.

Up to 190,050 decisions per cell all match.

## Files

| file | role |
|---|---|
| `zi_subset.jl` | the Julia-subset port; each function names the native function it restates |
| `arena.c` | the static state arena, linked into the core (not a host import) |
| `run-zi.mjs` | the equivalence check against native Julia |
| `../scripts/build-inguest-julia.sh` | IR → wasm32 core, plus the import gate, a Julia/clang LLVM-version check and provenance (SHA256SUMS, BUILD-INFO.json) |

```
bash wasm/scripts/build-inguest-julia.sh     # build + gate -> wasm/wasm-artifacts/inguest/julia/zi.core.wasm
node wasm/julia-inguest/run-zi.mjs             # seeds 0-9 x empty,last,hash,oob
```

## Not done yet

- **A component.** The core uses a scalar seam import. To join the battery it must be wrapped in the typed
  model world (`wit-model/`, P0-WIT) and run under `inguest_cell.mjs` (P0-HOST), then certified with the
  standard gate (P0-CERT). A component cannot pass strings across that scalar import, so its line-based
  decision has to come from the typed request.
- **Accuracy.** The seam already passes the rule's price. zi is scored by TAKE agreement, which needs only the
  book state the line carries.
- **schelling and sugarscape.** The same approach applies, but the grid, census and candidate lists need
  subset versions. They will be larger ports than zi's market. dga is deferred by the operator.
- **A Julia-subset port is a second implementation.** It is certified against native Julia, not compiled from
  it, and must be labelled that way in the battery.
