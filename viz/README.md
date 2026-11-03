# viz — the live, interactive D3 viewer (runs the framework under SES)

`index.html` runs the baseAgent models **live in the browser** and renders them tick-by-tick. It does
**not** replay a pre-baked file: it constructs the chosen model with the Endo.js framework port
(`../ports/endojs/`), steps it under **SES `lockdown()`** (so every capability is a hardened ocap —
the real managed-ocap runtime boundary), draws each tick to a canvas + live D3 charts, and **records
the run** as a `baseagent-trace/v1` trace you can download.

```
 SES lockdown()  ─▶  Endo.js framework (hardened)  ─▶  step() each tick  ─▶  canvas + live D3 charts
   (viz/vendor)        (../ports/endojs, our anchor)      live drive           + ⤓ recorded trace
```

This mirrors the canonical Endo/SES live-viz pattern (secure execution first, then the animation
loop drives the UI). The model code **never touches the DOM** — it computes; the trusted host renders
— so the confined tier holds: the sandboxed model has zero DOM authority, which is stronger than
handing it scoped DOM functions.

## Files

| Path | Role |
|---|---|
| `index.html` | the live viewer — lockdown → framework → per-tick canvas + charts, with playback + trace export |
| `vendor/d3.v7.min.js` | D3 v7, vendored so the page runs **offline** |
| `vendor/ses.umd.js` | SES 1.13, vendored — `lockdown()` runs offline; no CDN |
| `trace-schema.md` | the `baseagent-trace/v1` format the viewer records + exports |
| `check_render.mjs` | validates every render computation against saved traces — `node viz/check_render.mjs` |
| `make_samples.py` | (re)generates the Python reference sample traces below |
| `samples/*.trace.json` | reference traces from the ports (Python/C/C++/Rust/Julia/Endo.js); the live viewer exports the same format |
| `live-server.mjs` | **local backend** — serves the viz AND runs the native implementations LIVE as OS processes (the "native" tier). `node viz/live-server.mjs`, then open `http://localhost:8777/viz/`. Binds loopback only; spawns unsandboxed processes, so run it only on a trusted machine. |
| `xaxis.mjs` | the viewer's part of the chart axes and the ensemble view (the cumulative-exchanges clock, burn-in, the geometric mean for prices, the cubic fit, final values), on the shared model-agnostic math in `../analytics/lib/xaxis.js` (pairing by sample index, path vs line, the mean at a common x); no DOM |
| `check_xaxis.mjs` | checks that math on synthetic cases and on every DGA fixture and ensemble run — `node viz/check_xaxis.mjs` |
| `make_ensemble.py` | (re)generates `samples/ensemble/`: 16 seeds × 3 breed sets × 1,000 ticks of the Python DGA, one series-only `baseagent-trace/v1` file per run, 5.0 MB in all — `python3 viz/make_ensemble.py` (`--check` verifies that every file parses and holds the expected series; it doesn't re-run). Deterministic per seed: on 2 November 2026 two runs regenerated under Python 3.12 matched their files byte for byte |
| `../tests/e2e/viz_xaxis_e2e.mjs` | Playwright end-to-end test of the chart axes and the ensemble panel, served by `live-server.mjs` on a free port (including the native C column) — `AXE_PATH=… node tests/e2e/viz_xaxis_e2e.mjs` (report: `tmp/viz-xaxis-e2e.json`) |
| `stream_model.py` | Python `--stream` entrypoint the backend spawns — runs a model tick-by-tick, emitting one `baseagent-stream/v1` NDJSON frame per tick (with per-tick compute time) |

## Running native models live (speed comparison)

The native columns (Python / C / C++ / Rust / Julia) run the real implementation **live** as an OS
process so you can compare per-implementation execution speed. This needs the local backend:

```bash
node viz/live-server.mjs          # serves the viz + spawns native binaries; loopback :8777
# then open http://localhost:8777/viz/  (NOT a file:// URL)
```

Each native binary/script has a `--stream` mode emitting `baseagent-stream/v1` (one NDJSON frame per
tick, tagged with its own `dt_us` compute time); the backend relays them over Server-Sent Events and
the viewer shows a live `ticks/sec` readout. **Security:** the backend runs unsandboxed OS processes
with browser-supplied argv (validated to numbers/enums) — it is a local-dev tool, loopback only, for a
trusted machine; it is not a production server.

**Continuous runs.** Native columns run continuously — like the in-browser engines — rather than
stopping at a fixed ~100-tick trace default. The viewer sends a large step ceiling; each binary stops
early at its own quiescence (Schelling once no agent is unhappy; the DGA on extinction) or when you
switch model/language/params (which SIGKILLs the child). Two memory bounds keep an unbounded fast run
safe: the backend applies SSE backpressure (it pauses the child's stdout when the socket buffer is
full and resumes on drain), and the viewer caps its unshown-frame queue (dropping the oldest frames if
the renderer falls behind — the `ticks/sec` readout stays representative as an EMA of each frame's own
`dt_us`).

## The models (each exercises a different render mode)

| Model | render | live behaviour you watch |
|---|---|---|
| **Schelling** | categorical grid (canvas) | clusters form; segregation climbs 0.5 → ~0.9, unhappy → 0, `percentSatisfied` rises → 1 |
| **Sugarscape** | scalar heatmap (canvas) | landscape depletes/regrows; population dies to carrying capacity, Gini rises |
| **Zero-intelligence traders** | series + trade scatter | trade prices converge to CE 105 tick by tick |
| **Sugarscape + Exchange (DGA)** | sugar/spice blended heatmap (amber↔violet) + series | two-good market: price converges, population/capital grow via reproduction, Gini rises, `mean_r` evolves (distributed genetic algorithm); `exchanges` and `price_dispersion` give transactions time |

The dropdown also offers the **WASM-component engines** — Schelling / Sugarscape / ZI / Axtell / DGA ×
**C** / **C++** / **Rust** / **Endo.js** (C and C++ are separate components; Endo.js is a JS-in-wasm
component; DGA additionally offers a **Julia** wasm column; Axtell shares ZI's series render) — with
the **tolerance** (Schelling) / **agent-count** (Sugarscape / Axtell / DGA) widget live. Each agent's
decision runs inside the operator-built (Endo.js rebuilt + node-validated 2026-09-08), `jco`-transpiled
augmented-agent component (a generic confined actuator); the model policy + live params live in the
host (`../wasm/demo/model-hosts.mjs`, validated
in node by `wasm/demo/schelling-wasm.mjs`), which mediates every `ask`. These require the built
artifacts in `wasm/wasm-artifacts/<lang>-augmented-transpiled/` (`wasm/scripts/build-*.sh`) and the
server rooted at the repo; if absent, the viewer shows a "build the artifacts" message.

## Controls & interactivity

- **model / seed / param** — reconstruct the model live (threshold for Schelling, agent count for
  Sugarscape).
- **play / pause / step / reset**, a **speed** slider — dragging it to the far right (**max (∞)**)
  removes the throttle entirely: a `requestAnimationFrame` loop then runs as many ticks as fit a fixed
  per-frame time budget (so it's CPU-bound yet the UI never blocks) — and a **refresh** slider that
  controls the *redraw* cadence independently of speed: far left redraws every frame, far right
  **never** redraws during play (run without drawing; pausing shows the result). Speed × refresh let
  you run a model to convergence at full tilt without paying for rendering. While a reset loads (a
  native process or a Wasm build can take a moment) the tick reads "loading…" and play and step are
  held; they stay held once a run converges or a reset fails to load, and a line beside the tick says
  why and what to press. A live tolerance change on a converged Schelling run releases them.
- **Live parameters:** the tolerance / agent-count widget applies **without resetting** — for
  Schelling, dragging the tolerance mid-run re-tunes every agent's comfort threshold live (in both the
  Endo.js and C/C++/Rust engines); init-only params (e.g. Sugarscape agent count) take effect on the next
  reset. Nothing re-inits the model on a parameter change.
- **Schelling panel (ALL Schelling columns)** — following the "Round 2" tutorial spec
  (`viz/docs/schelling-round2-reference.md`), selecting **Schelling** (in any language) reveals two
  extra init-only knobs: **types** (`numTypes` 2–10) and **% vacant** (`percentVacant`), plus a
  **period** readout. `numTypes>2` colours the grid by `hsl(((type)/numTypes)*360,70%,50%)` with a
  legend built to match — and the 2-type default now uses that same HSL pair (red/cyan) across every
  column. The controls are threaded to each engine: the endojs live model and the wasm-component hosts
  build an N-kind population at the chosen density directly; the native columns pass `--num-types` /
  `--pct-vacant` to the binaries (which build N kinds and emit the matching HSL legend in `--stream`
  mode). Tolerance still uses the shared threshold input; play/step/reset and speed are the shared
  controls. The canonical (non-`--stream`) trace fixtures keep the classic 2-kind palette, so
  `check_render.mjs` is unaffected; `check_stream.mjs` guards the live `--stream` data contract.
- **DGA panel (every DGA column)** — selecting **Sugarscape + Exchange (DGA)** reveals
  two init-only knobs: **crossover** (herding rate) and **% basic** (fraction of the Basic breed). % basic is exact in
  Endo.js, the wasm columns and Python; the native C and C++ ignore it, and native Rust and Julia reduce it to
  all-Basic (≥ 1) or evolving (< 1). The
  grid colours each cell by **blending amber (sugar) ↔ violet (spice)** in proportion to the two goods
  (each cell packs `sugar*1000 + spice`), so the anti-correlated sugar (NE/SW) and spice (NW/SE)
  mountains read as distinct warm/cool regions; hovering a cell reports `sugar S · spice P` (and `🧍
  agent` when one stands there). The two-good economics is also read from the series (price convergence,
  Gini on sugar+spice wealth, TFP, `mean_r`, capital, births). The DGA is offered as **Endo.js (live)**,
  **Python / C / C++ / Rust / Julia (native, live through `viz/live-server.mjs`)**, and the live wasm-component columns **C / C++ / Rust /
  Endo.js** (full string/resource ABI) plus **Julia** (Route-W scalar-ABI component); the Endo.js
  port's fidelity to the Python source of record is gated by `node viz/check_dga.mjs`, and
  `viz/docs/dga-integration.md` documents the operator build path for the wasm columns.
- **Satisfaction charts:** the live Schelling run plots `percentSatisfied` and `numSatisfied` (from the
  model's own convention — an isolated agent is content) alongside `segregation`/`unhappy`, one D3 line
  chart each. The one intentional deviation from the source tutorial (its isolated-agent handling) is
  documented in `viz/docs/schelling-round2-reference.md`.
- **Chart axes** (the bar above the panels): **x-axis** is the tick, **cumulative exchanges** (the running total of
  `exchanges`, the paper's "transactions time"; DGA only), or **any recorded series**, so every chart plots its series
  against that one. **log x** / **log y** switch the scales; points ≤ 0 are left out and each chart says how many.
  **skip first N ticks** drops a burn-in (the paper's figures skip the first 50–100 periods). When x never decreases a
  chart is a line; when it rises and falls (population, `mean_r`), the chart is a path in time order with its points
  shaded dark (early) to light (late). Hover finds the nearest point and gives its tick. Values are paired by tick:
  the recorder keeps one value per series per recorded tick, and records a tick once even when a native column's
  reset peeks its first frame. Design and the reference it follows: `Projects/DistributedGeneticAlgorithms/08-*.md`.
- **DGA ensembles** (the panel below, shown for any DGA column; loads on first open) — 16 runs per breed set of the
  Python source of record (all Basic, all Optimizer, and a mixed set whose breed changes by mutation at birth), each run faint and the cross-run
  mean bold, in the paper's form. The mean is taken at a common x (on a grid when x is not the tick, geometric for
  `average_price`); when x rises and falls within runs there is no mean line, and the panel says why. **cubic fit**
  adds a least-squares cubic per breed set in the axes' own scale. Below: the last value of each run as a strip and a
  table. The runs are much shorter and smaller than the paper's (1,000 ticks from 250 agents, against 60,000–100,000
  periods from 2,000), and the panel says so.
- **⤓ trace** — download the live-recorded `baseagent-trace/v1` JSON of the current run.
- **Hover:** a grid cell → `(x, y)` + label/value (Schelling live also shows 😊/😞 + `% similar`
  neighbours); a legend entry → spotlight that kind; a line chart → crosshair + value at the nearest
  tick; a trade dot → price + signed CE deviation.
- **SES badge** — 🔒 when lockdown succeeded (hardened ocap runtime boundary); ⚠ if SES could not
  load/lock, in which case the page degrades to the discipline-only path and still runs.

## Run it

Serve **from the repo root** (so `../ports/endojs` and `./vendor` both resolve):

```bash
python3 -m http.server        # in the repo root
# open http://localhost:8000/viz/
```

## Honest ceiling — what is validated, and what is browser-only

Validated in-session (node): the framework **runs correctly under real `lockdown()`** (`sesActive()`
true, `harden()` active) and the **full live pipeline** — framework drive → per-tick record →
`baseagent-trace/v1` → render math — is clean for the three models then in the viewer (Schelling → 0.917 segregation at the time; 0.928 since `8b906111`,
`ports/endojs/README.md`;
Sugarscape → carrying-capacity plateau, Gini ~0.37; ZI mean price → CE 105). `index.html`'s module
(top-level await + dynamic import), the vendored d3, and ses all parse clean; `check_render.mjs`
replays the render math against every saved trace; `check_schelling.mjs` checks the Endo.js Schelling
"Round 2" model logic directly (N-type population, satisfaction series, the extended cell tuple,
`agentStates`, and the shared `schellingLegend()` HSL builder); `check_dga.mjs` cross-checks the
Endo.js two-good DGA port's economics against numbers computed by the real Python modules
(Cobb-Douglas welfare, MRS, one geometric-mean Market settlement, reproduction criteria, mutation
magnitude, crossover keys) plus emergent bands.

Browser-only (not captured in-session — the sandbox has no browser): the literal canvas/SVG pixels
and the pointer interactions — including the live Schelling parameter panel's DOM, the multi-type HSL
grid as painted, and the enriched hover tooltip. The canonical Endo/SES example this mirrors demonstrates d3 + SES
coexisting in a real browser. **WASM:** Endo.js *is* the wasm-lineage anchor (Endo/SES is the JS
subset that compiles to a WASM component), and the `LiveEngine` seam is wasm-ready — a wasm-compiled
C/Endo engine drops in with the same interface. Compiling that component is operator-OOB: the authoring sandbox
had no clang-wasm backend ("No available targets ... wasm32") and no emscripten/wasi-sdk when this was written; the
components are now built on the operator's machine (`wasm/scripts/`) and run in the wasm columns above.
