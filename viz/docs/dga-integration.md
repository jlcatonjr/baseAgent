# DGA (two-good Sugarscape-with-exchange) in the viz app — integration & operator path

**Added:** 2026-09-07 · Plan of record: `tmp/by-week/2026-W37/dga-app-integration.{plan.md,steps.csv}`;
cross-language + wasm extension: `tmp/by-week/2026-W37/dga-all-languages.{plan.md,steps.csv}` (incl. the
2026-09-08 amendment that wired Julia + wasm once their toolchains were confirmed present).

The **distributed genetic algorithm** — two-good Sugarscape with exchange + reproduction + herding
(Johnson, Caton, Miljkovic & Rayamajhee, *The Market Algorithm as Distributed Genetic Algorithm*) — is
now a first-class model in the viewer: **"Sugarscape + Exchange (DGA)"**.

## What is wired (and why)

Following the app's own rule — *"only cells that exist are offered"* (`viz/index.html`,
`populateLanguages`) — the DGA `MATRIX` row lists every column whose port is **built and run in this
sandbox** (so a real fixture exists — no fabrication, Rule 5 / C-4):

| Column | Type | Source | Fidelity |
|---|---|---|---|
| **Endo.js (live)** | live engine | `ports/endojs/models/sugarscape_exchange.mjs` (`dgaEngine`) | `viz/check_dga.mjs` |
| **Python (native, live)** | `viz/live-server.mjs` process | `viz/stream_model.py` → `models/` (the fixture `viz/samples/python-dga.trace.json` is `make_dga()`'s) | source of record |
| **C (native, live)** | `viz/live-server.mjs` process | `ports/c/dga.c` (clang; `--stream`) | `viz/check_dga_native.mjs c` |
| **C++ (native, live)** | `viz/live-server.mjs` process | `ports/cpp/src/dga.cpp` (clang++; `--stream`) | `viz/check_dga_native.mjs cpp` |
| **Rust (native, live)** | `viz/live-server.mjs` process | `ports/rust/src/bin/dga.rs` (cargo; `--stream`) | `viz/check_dga_native.mjs rust` |
| **Julia (native, live)** | `viz/live-server.mjs` process | `ports/julia/models/dga.jl` (+ `dga.sh`; `--stream`) | `viz/check_dga_native.mjs julia` |
| **C / C++ / Rust wasm (live)** | live component | `createWorld("dga")` in `wasm/demo/model-hosts.mjs` + pre-built `{ccpp,cxx,rust}-augmented` guests | node harness + `_dgaInternals` self-check |
| **Julia wasm (live, Route W component)** | live jco Component (scalar ABI); J1b WasmGC fallback | `wasm/julia/component/guest.jl` → `julia-dga-augmented.component.wasm` (Julia IR → wasi-clang-18 → `wasm-tools component new`) under `juliaWasmEngine` + the same `createWorld("dga")` host; falls back to `wasm/julia/guest.jl` → `guest.wasm` (WasmGC) | `run-component.mjs` (component, all branches) / `run-julia.mjs` 6 checks (J1b) + **frame-equality vs c-wasm** |

The DGA row is now the **complete** language/type matrix — all ten columns built and verified here.
**C is the systems-language reference**; C++, Rust, and Julia are faithful translations of it, each gated
by the same `check_dga_native.mjs` deterministic oracle (below). Every trace cell packs `sugar*1000 +
spice` and emits the same 13 per-frame scalars (11 until 2 November 2026, when `exchanges` and
`price_dispersion` were added for the viewer's transactions-time axis), so all columns render with the same amber↔violet
two-good colouring and sugar/spice tooltip.

**wasm columns — movement-only confinement (stated honestly).** The pre-built generic guest actuates
each agent's **movement** (`"m X Y"`); the `createWorld("dga")` host owns Rule G + the two-good market +
reproduction + herding (via a minimal additive `afterAll` hook in `spatial()`). This is the same
confinement altitude as the sugarscape-wasm column (guest moves; host owns growback/reap). The wasm
guests are pure actuators, so all of c/cpp/rust/julia-wasm share one host and produce **frame-identical**
trajectories (verified by pixel-identity in Playwright).

**Julia wasm is now a GENUINE Route-W component, with an honest scalar-ABI boundary.** As of 2026-09-08
(`wasm/julia/FEASIBILITY.md` §7.3), Julia **does** compile to a real Component-Model component: Julia
1.12.7 ships LLVM 18, matching wasi-clang-18, so Julia IR lowers to a **linear-memory wasm32** core that
`wasm-tools component new` wraps into a validated WIT component and `jco` transpiles — the same Layer-B
pipeline as C/C++/Rust. `juliaWasmEngine` loads this component first (`wasm/wasm-artifacts/
julia-dga-augmented-transpiled/`), wiring the host policy into eight `$root` scalar imports.
The **honest boundary** (§7.4): its WIT world is **scalar-decomposed** (opcode + int args as `s32`, prices
as `f64`), where C/C++/Rust bind the **string/resource** world — hand-rolling the string/resource Canonical
ABI in Julia (no wit-bindgen Julia backend exists) is the remaining gap. The confinement contract (guest
names only host-minted WIT imports) is identical; only the ABI shape differs, and the `LANGS` label
("Julia (wasm component, live)"), the MATRIX comment and the Execution-modes explainer all say so.
**Fallback:** if only the older **Route-J1b** WasmGC guest is built (`build-julia-wasmgc.sh`; WebAssembly
Compiler.jl emits WasmGC under a trusted JS host — sandbox + host-shim confinement, not Layer-B), the
column degrades to that. Build the component with `bash wasm/scripts/build-julia-component.sh` (operator;
needs Julia 1.12.x + wasi-sdk clang-18 + wasm-tools + jco); its fidelity gate is `run-component.mjs`. Like
every wasm artifact both are git-ignored, so an absent build degrades to a build message, not a broken column.

**Toolchains** — all present this session (earlier "no wasm toolchain / no julia" was a misdiagnosis):
verify with `bash wasm/scripts/00-install-toolchain.sh --check` (wasi-sdk, cargo-component, wasm-tools,
wit-bindgen, jco) and install a persistent Julia with `bash ports/julia/install-julia.sh`.

## Rendering: differentiated sugar vs spice (packed two-good cell)

The two-good landscape puts sugar peaks NE/SW and spice peaks NW/SE (anti-correlated). A single-ramp
heatmap cannot tell the two goods apart. So each cell carries **both goods packed into one scalar
value — `sugar*1000 + spice`** (levels are small ints), which keeps the cell a plain 3-tuple
`[x, y, packed]` (schema- and `check_render`-compatible) while letting the viewer differentiate them.
The Endo.js engine and the Python producer (`make_dga`) pack identically, so the live and trace columns
render the same.

The viewer unpacks the value and colours each cell by **blending amber (sugar) ↔ violet (spice) in
proportion to the two levels**, intensity scaled by the total (floored so an occupied cell never fades
into the dark empty ground): sugar-rich land reads warm/amber, spice-rich land reads cool/violet, mixed
cells blend between. The legend shows sugar / mixed / spice / agent swatches. The two-good *economics*
is still told through the series: `average_price` (convergence), `gini_wealth` (on sugar+spice wealth),
`tfp`, `mean_r`, `mean_theta`, `capital`, `births`, `basic_share`, `mean_gamma`, `herder_share`, and transactions
time: `exchanges` (units settled per tick) and `price_dispersion` (the spread of that tick's prices).

**Hover tooltip** reports both goods and agent presence: `sugar S · spice P` (`· 🧍 agent` when an agent
stands on the cell). An agent standing on a cell it has harvested to zero reads as `sugar 0 · spice 0 ·
🧍 agent`, not "empty" — only a cell with no resource *and* no agent reads "empty".

This rendering was verified against a real Chromium render (Playwright, `--single-process` to clear the
sandbox's Mach-port block): sugar (amber) and spice (violet) regions are visibly distinct, and the
tooltip differentiates the goods and shows agents. A per-good sugar/spice *toggle* remains a possible
follow-up.

## Fidelity: how every port is trusted

Non-bit-exact across languages is expected (RNG differs; `trace-schema.md` permits this). Fidelity is
established by two deterministic oracles, both keyed to values computed by the *real Python modules*:

- **Endo.js** → `viz/check_dga.mjs`.
- **C / C++ / Rust** → `viz/check_dga_native.mjs <lang> <binary> <fixture>` — each native port has a
  `--selftest` mode that prints its primitive computations; the driver hard-codes the Python-derived
  expected values (each with its reproducing `python3.12 -c` one-liner in a comment) and asserts a match.

Both oracles work in two layers:

1. **Deterministic primitive cross-checks (the fidelity gate).** Fixed RNG-free inputs whose expected
   values are Python-computed and hard-coded. Because the shipped config is **`breeds="basic"`**, the
   native driver pins the **Basic** path specifically — a `_trade_pair` with the `1/gamma` reservation +
   `would_cross_target` satiation, and a `reservation_check` γ-nudge — as well as the Optimizer
   welfare/MRS/geometric-mean settlement, the **reproduction gift-split** (`gift=crit/2`, `int()`
   truncation, parent debit, conservation), and a **mutual-benefit refuse**. Tolerance: ≤1e-12 for
   `sqrt`/arithmetic (correctly-rounded), looser for `pow`/`exp`/`log` (not cross-libm correctly-rounded).
2. **Emergent bands (a *non-discriminating* smoke test).** `average_price` finite; no NaN; Gini rises;
   population/capital grow (on the default fixture: the `--split` fixtures start at 2,000 agents and shrink, so they
   fail this band, as they did before the 13-scalar change); all 13 scalars present. These are RNG-path-sensitive across three independent
   generators, so they can pass a subtly-wrong port — **fidelity rests on layer 1**, not the bands.

Run: `node viz/check_dga.mjs` (endojs) and `node viz/check_dga_native.mjs {c|cpp|rust|julia} <bin> <fixture>`
(for julia, `<bin>` is the `ports/julia/dga.sh` wrapper; set `JULIA=<path>` if julia isn't on PATH).
`node viz/check_render.mjs` replays every fixture's render math.

## Rebuilding the fixtures (operator)

All ten columns are already wired. To regenerate the committed trace fixtures with your own toolchain
(e.g. after changing the economics), rebuild + re-run each port and re-pass its gate:

- **C:** `clang -std=c11 -O2 -I ports/c ports/c/dga.c ports/c/core/ba_core.c ports/c/core/ba_trace.c -lm -o ports/c/build/dga && ports/c/build/dga` → `viz/samples/c-dga.trace.json`.
- **C++:** `clang++ -std=c++17 -O2 -I ports/cpp/include ports/cpp/src/dga.cpp -o ports/cpp/build/dga && ports/cpp/build/dga`.
- **Rust:** `cargo build --release --offline --manifest-path ports/rust/Cargo.toml --bin dga && ports/rust/target/release/dga`.
- **Julia:** `bash ports/julia/install-julia.sh` (once), then `ports/julia/dga.sh`.
- Gate each: `node viz/check_dga_native.mjs <lang> <binary-or-wrapper> viz/samples/<lang>-dga.trace.json`.
- **wasm** columns are live (no fixture): the `createWorld("dga")` host in `wasm/demo/model-hosts.mjs`
  runs in-browser over the pre-built `{ccpp,cxx,rust}-augmented` guests; rebuild the guests only if you
  change the guest actuator (`bash wasm/scripts/00-install-toolchain.sh --check` verifies the toolchain).

## Honest ceiling

Browser canvas pixels, the DGA panel DOM, and pointer interactions are operator-OOB (no browser in the
build sandbox). In-session proof is the model logic + the fidelity gate + the render math — not the
rendered image.
