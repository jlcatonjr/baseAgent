# 03 — Rendering Architecture, Vendoring, and Sample Generation `[INTERNAL]`

**Project:** `Projects/VisualizationAndTrace/` · **Author:** Claude (Opus 4.8, ResearchTeam
primary-producer role) · **Created:** 2026-09-07

An `[INTERNAL]` deep read of `viz/index.html`, `viz/vendor/`, `viz/make_samples.py`, and
`viz/samples/`. Every claim cites a file and line (source of record).

---

## 1. The page and its offline vendoring

`viz/index.html` is a single self-contained page: a `<head>` that loads two vendored scripts and an
inline `<style>`, then one `<script type="module">` that is the whole application
(`viz/index.html`:1–12, :190 `[INTERNAL]`). The two dependencies are vendored **locally** into
`viz/vendor/` "so the template runs offline — no CDN, no network"
(`viz/index.html`:7 `[INTERNAL]`):

- `./vendor/d3.v7.min.js` — D3 v7 (the file header identifies it as `d3js.org v7.9.0`)
  (`viz/index.html`:10 `[INTERNAL]`; `viz/vendor/d3.v7.min.js`:1 `[INTERNAL]`). The README frames it as
  "D3 v7, vendored so the page runs offline" (`viz/README.md`:24 `[INTERNAL]`).
- `./vendor/ses.umd.js` — SES (the file header identifies it as `ses@1.13.1`)
  (`viz/index.html`:11 `[INTERNAL]`; `viz/vendor/ses.umd.js`:1 `[INTERNAL]`). The README frames it as
  "SES 1.13, vendored — `lockdown()` runs offline; no CDN" (`viz/README.md`:25 `[INTERNAL]`).

**Load-order is load-bearing.** SES is loaded **before** the framework module so `lockdown()` can run
first and `harden()` is active when the models load — the canonical managed-ocap pattern
(`viz/index.html`:7–9 `[INTERNAL]`). The two `<script>` tags precede the module
(`viz/index.html`:10–11 vs :190 `[INTERNAL]`).

## 2. Lockdown first, then dynamic import of the framework

The module attempts SES lockdown before anything else. It calls `globalThis.lockdown({ errorTaming:
"unsafe", consoleTaming: "unsafe" })` when `lockdown` is a function, then sets `SES_ON` from whether
`globalThis.harden` is present; any throw degrades `SES_ON` to false
(`viz/index.html`:200–206 `[INTERNAL]`). The taming options match the canonical Sugarscape example so
d3 + console keep working post-lockdown (`viz/index.html`:198–199 `[INTERNAL]`). A header badge reports
the outcome: `🔒 SES active (hardened ocap)` or `⚠ SES off (discipline-only)`
(`viz/index.html`:207–209 `[INTERNAL]`).

Because `harden()` is read by the framework's `maybeHarden()` at **call** time, importing the models
**after** the lockdown attempt makes every capability a genuinely hardened (transitively frozen) ocap;
if SES is unavailable, `maybeHarden` becomes the identity and the page still runs the discipline-only
path (`viz/index.html`:194–199 `[INTERNAL]`). The framework is therefore pulled in by **dynamic
import** after lockdown: the four Endo.js live models
(`ports/endojs/models/{schelling,sugarscape,zi_traders,axtell_firms}.mjs`) are imported in parallel
(`viz/index.html`:211–217 `[INTERNAL]`), and the shared multi-model wasm host `createWorld` is imported
from `../wasm/demo/model-hosts.mjs` (`viz/index.html`:218–220 `[INTERNAL]`). The README notes the page
must be served **from the repo root** so `../ports/endojs` and `./vendor` both resolve
(`viz/README.md`:70–75 `[INTERNAL]`).

## 3. The `LiveEngine` interface — one contract, many engines

All engines bind the same interface: `meta() -> {model, grid?, legend?, cell_kind}`, `reset()`,
`snapshot() -> delta`, `advance() -> delta`, where a `delta` is `{ t, cells?, agents?, scalars?,
events?, done? }` (`viz/index.html`:240–243 `[INTERNAL]`). The comment states the design payoff
directly: "A wasm-compiled engine implements the SAME interface (operator-OOB to build); nothing else
changes" (`viz/index.html`:243 `[INTERNAL]`). The engines are:

- **`schellingEngine`** (`viz/index.html`:244–258 `[INTERNAL]`) — categorical grid; its `meta` carries a
  three-entry legend (empty / type A / type B); `advance()` sets `done` when unhappy reaches 0 after a
  few ticks; it implements `setParam(v)` to retune every agent's tolerance **live** without a reset
  (`viz/index.html`:256 `[INTERNAL]`).
- **`sugarscapeEngine`** (`viz/index.html`:259–280 `[INTERNAL]`) — scalar cell kind; `sugarCells()`
  emits `[x, y, v]` for cells with sugar `> 0`, and a **separate `agentCells()` overlay** because "the
  sugar heatmap is `cells`, so agents need their own layer to show"
  (`viz/index.html`:267–268 `[INTERNAL]`); `done` triggers on a population plateau
  (`viz/index.html`:276–278 `[INTERNAL]`).
- **`ziEngine`** (`viz/index.html`:281–303 `[INTERNAL]`) — non-spatial; emits `scalars` (`ce_price`,
  `mean_price`) and per-tick trade `events`; a period ends on quiescence (no trade for 8 ticks and an
  empty book) or the 200-tick cap, matching `runPeriod()` (`viz/index.html`:284–299 `[INTERNAL]`).
- **`axtellEngine`** (`viz/index.html`:304–330 `[INTERNAL]`) — a **non-spatial network** model; one
  tick is one reporting period; scalars-only (`n_firms`, `mean_firm_size`, `largest_firm_size`,
  `mean_effort`, `free_rider_share`, `total_output`), stopping at `MAX_PERIODS = 40`
  (`viz/index.html`:311–328 `[INTERNAL]`).

### 3.1 The trace-replay engine

`traceReplayEngine(p, file, modelName)` renders a prebuilt `baseagent-trace/v1` document from another
language port through the same pipeline — the concrete demonstration that visualization is
language-neutral (`viz/index.html`:331–334 `[INTERNAL]`). Two robustness details are documented in the
code: it branches on frame **count**, not mere presence, so an empty `frames: []` (the C / Rust /
Endo.js emitters always include the key) is treated as a non-spatial series-only trace rather than a
frame trace with an undefined frame 0 (`viz/index.html`:337–342 `[INTERNAL]`); and `meta()` is read
**twice** by `reset()` — once before the async `fetch` (doc still null → non-spatial) and again after
the doc loads, at which point a spatial trace's `grid`/`legend` become known and the grid can render
(`viz/index.html`:349–355 `[INTERNAL]`). `reset()` fetches the file and throws a "serve from the repo
root" error on a non-OK HTTP status (`viz/index.html`:356–361 `[INTERNAL]`).

> **Update (2026-10-23).** This describes the viewer as of 2026-09-07. Since `b588b104` (2026-09-18) the native
> columns (Python / C / C++ / Rust / Julia) no longer replay traces: they run live as OS processes through
> `viz/live-server.mjs`, and `trc()` routes to `liveNativeEngine`. `traceReplayEngine` is kept in `viz/index.html`
> but no menu entry uses it. See `docs/viz-execution-modes-report.md` (its native-live update) and `viz/README.md`.

### 3.2 The wasm-component engine and the model host

`wasmEngine(p, kind, lang, base)` runs the agent decision inside the operator-built, jco-transpiled
`augmented-agent` component; the multi-model host `createWorld` owns the model policy + live params and
mediates every `ask()`, and one generic component per language serves all four models — the guest is a
pure confined actuator (`viz/index.html`:374–378, :391–412 `[INTERNAL]`). Its `reset()` is **async**:
it dynamically imports the transpiled `<base>.component.js` from
`../wasm/wasm-artifacts/<lang>-augmented-transpiled/` and compiles the core module via
`WebAssembly.compileStreaming(fetch(...))` (`viz/index.html`:396–403 `[INTERNAL]`). C and C++ are
**separate** wasm components (`ccpp-augmented` from `wasm/ccpp/src/guest.c` and `cxx-augmented` from
`wasm/cxx/src/guest.cpp`); both are pure actuators so their trajectories are identical — the split
demonstrates that each native language compiles to its own contained Route-W component
(`viz/index.html`:420–427 `[INTERNAL]`).

## 4. The two-axis MATRIX: model × language → engine

Selection is two dropdowns — a **model** dropdown and a **language** dropdown that jointly pick the
engine — instead of one flat menu of every pair; each `MATRIX` cell resolves to a **live** engine
(Endo.js, or the C/C++/Rust wasm components) or a **trace** replay of `samples/<lang>-<model>.trace.json`
(Python/C/C++/Rust/Julia native runs), and only cells that exist are offered so no selection can
silently break (`viz/index.html`:431–436, :448–492 `[INTERNAL]`). The four models are Schelling,
Sugarscape, Zero-intelligence traders, and Axtell firm formation
(`viz/index.html`:437–442 `[INTERNAL]`); the language menu spans Endo.js (live), Python/C/C++/Rust/Julia
(trace), and C/C++/Rust wasm-component (live) (`viz/index.html`:443–447 `[INTERNAL]`). Native-language
runs enter as **trace replays**, so they are not keyed as live engines
(`viz/index.html`:414–417 `[INTERNAL]`). Two helpers close the loop: `live(key, param)` wraps an
`ENGINES` entry; `trc(file, label)` wraps a `traceReplayEngine` over a `samples/` file
(`viz/index.html`:448–449 `[INTERNAL]`); `populateLanguages()` lists only the languages present for the
selected model and keeps the language across a model switch when possible
(`viz/index.html`:500–505 `[INTERNAL]`).

> **Update (2026-10-23).** `trc()` now routes to `liveNativeEngine`, not `traceReplayEngine`: see the update in §3.1.

## 5. Rendering: canvas grid, agent overlay, legend, and D3 charts

### 5.1 The canvas grid and scalar ramp

`sizeCanvas()` computes `cellPx` from a 440-px target divided by the larger grid dimension
(`viz/index.html`:525–531 `[INTERNAL]`). `scalarRamp(cells)` builds
`d3.scaleSequential(d3.interpolateYlOrRd).domain([0, vmax])`, with `vmax` from `legend.max.color` if
present else `d3.max` of the cells (`viz/index.html`:532–536 `[INTERNAL]`) — the exact computation
`check_render.mjs` re-derives (Doc 02 §3.3). `drawGrid(delta)` fills the empty background, then for each
cell paints the scalar ramp color (scalar) or the legend color with a `#888` fallback (categorical),
honoring a legend `spotlight` filter (`viz/index.html`:537–556 `[INTERNAL]`).

### 5.2 The agent overlay

Agent markers are drawn **on top of** the cell layer because Sugarscape's cells are the sugar heatmap
and its agents live in their own `agents:[[x,y]]` layer — otherwise they are invisible
(`viz/index.html`:557–563 `[INTERNAL]`). Each marker is a bright-cyan (`#22d3ee`) filled circle with a
dark outline, centered in its cell (`+cellPx/2`) with a radius capped under half a cell so it never
bleeds into a neighbour (`viz/index.html`:564–572 `[INTERNAL]`). The code notes this fixed the earlier
"agents not functioning / offset" appearance (`viz/index.html`:561–563 `[INTERNAL]`).

### 5.3 Legend and charts

`drawLegend()` renders a scalar gradient swatch for scalar traces or a per-kind categorical legend with
hover-spotlight handlers that dim the other kinds and redraw (`viz/index.html`:582–599 `[INTERNAL]`).
`drawCharts()` rebuilds the panel live from the growing recorder arrays: a `lineChart` per series and,
if events exist, an `eventsChart` (`viz/index.html`:601–609 `[INTERNAL]`). `lineChart` builds x/y
linear scales, a `d3.line()` path, and a `d3.bisector(...).center(...)` crosshair-on-hover
(`viz/index.html`:610–634 `[INTERNAL]`). `eventsChart` scatters trade prices, draws a dashed **CE
reference line** from `rec.series.ce_price[0]`, and shows each dot's signed deviation from CE on hover
(`viz/index.html`:635–662 `[INTERNAL]`). A canvas `mousemove` handler maps the pointer to a grid cell
and shows its `(x, y)` + label/value tooltip (`viz/index.html`:664–677 `[INTERNAL]`).

## 6. The playback loop and the live recorder

### 6.1 Reset

`reset()` resolves the current spec, constructs the engine with `{ seed, param }`, reads `meta`, clears
the recorder and any inherited cells/markers/spotlight, then awaits `engine.reset()` (async for the
wasm engines, instant for JS). Its load-fail message tells the user to build the wasm artifacts
(`wasm/scripts/build-*.sh`) and serve from the repo root
(`viz/index.html`:684–703 `[INTERNAL]`). It then **re-reads `meta` after the load** so a trace-replay
engine's grid/legend (known only post-fetch) are picked up — without this, trace-backed spatial models
stay mis-classified as non-spatial and never render (the "no updates on language switch" bug)
(`viz/index.html`:704–711 `[INTERNAL]`).

### 6.2 The requestAnimationFrame loop

Playback is one `requestAnimationFrame` loop. Each frame advances as many ticks as the speed setting
allows within a fixed `FRAME_BUDGET_MS = 12` budget, then renders **once**, so the UI never blocks
(`viz/index.html`:713–718, :735–751 `[INTERNAL]`). The **speed** slider maps to a target delay per tick
(`SLOWEST_MS_PER_TICK = 240` at the low end; 0 at the max → unlimited, filling the frame budget)
(`viz/index.html`:719–724, :740–745 `[INTERNAL]`). The **refresh** slider decouples redraw cadence from
tick rate: 0 (far left) redraws every frame, `Infinity` (far right) never redraws during play, ramping
`0 → LONGEST_REFRESH_MS = 3000` in between (`viz/index.html`:720, :725–730, :747–748 `[INTERNAL]`).
This is the README's "speed × refresh" claim — run a model to convergence at full tilt without paying
for rendering (`viz/README.md`:52–57 `[INTERNAL]`). On end/convergence the loop renders the last delta
and appends " · converged" (`viz/index.html`:749, :752–756 `[INTERNAL]`).

### 6.3 The recorder and live parameter application

`record(delta)` accumulates a `baseagent-trace/v1` in `rec`: it pushes a frame (with the agent overlay
carried in) when `meta.grid` is set, appends each scalar into a named series, and appends events
(`viz/index.html`:510–520 `[INTERNAL]`). A parameter change is applied **live, without reset**: engines
that support it implement `setParam` (Schelling tolerance); others just update the input value the next
reset picks up — neither path re-inits mid-run (`viz/index.html`:800–803 `[INTERNAL]`). This is the
README's "live parameters apply without resetting" behaviour (`viz/README.md`:58–61 `[INTERNAL]`).

### 6.4 Downloading the recorded trace

`downloadTrace()` assembles a `baseagent-trace/v1` document from `meta` and the recorder — `schema`,
`model`, `seed`, `cell_kind`, then `grid`/`legend`/`frames`/`series`/`events` when present — and
triggers a client-side blob download named `<model>-live.trace.json`
(`viz/index.html`:776–790 `[INTERNAL]`). This is the `record()` → `downloadTrace` mechanism Doc 02 §2.2
cites as the `(live | wasm) → trace` path
(`docs/viz-execution-modes-report.md`:80–83 `[INTERNAL]`): a live or wasm run is emitted in exactly the
schema the trace engine replays.

## 7. Sample generation (`viz/make_samples.py`)

`make_samples.py` generates the **Python reference** sample traces from the three Python reference
models and records each run via `baseagent.trace.Trace`, writing
`viz/samples/python-<model>.trace.json` — one per D3 rendering mode: Schelling → categorical grid,
Sugarscape → scalar heatmap ramp, ZI traders → series + trade events
(`viz/make_samples.py`:1–12 `[INTERNAL]`). It imports the same POLA-structured `models/` used by the
test suite (`viz/make_samples.py`:4–5, :29–30, :67, :110 `[INTERNAL]`):

- **`make_schelling`** builds a 30×30 `SchellingModel`, a categorical `Trace` with the empty/type-A/
  type-B legend, and snapshots each tick's occupied cells plus `segregation`/`unhappy` scalars
  (`viz/make_samples.py`:28–62 `[INTERNAL]`).
- **`make_sugarscape`** builds a 400-agent `SugarscapeModel`, a **scalar** `Trace`, sets a
  `legend["max"]` ramp-domain hint, and — critically — records an `agents` overlay of positions on top
  of the sugar `cells`; the comment ties the missing overlay to the "agents not functioning" report
  (`viz/make_samples.py`:66–105 `[INTERNAL]`).
- **`make_zi`** builds a `ZIMarketModel`, runs periods to quiescence, records each trade as an `event`,
  and emits `ce_price` and `mean_price_per_period` series
  (`viz/make_samples.py`:109–146 `[INTERNAL]`).

`main()` writes the three Python traces and prints frame/event/series counts
(`viz/make_samples.py`:150–166 `[INTERNAL]`). The comment notes the C and Endo.js anchors emit the
*same* schema, so the D3 renders them unchanged — this script is only the Python reference producer
(`viz/make_samples.py`:11–12 `[INTERNAL]`).

## 8. What `viz/samples/` actually contains

`viz/samples/` holds **25** `*.trace.json` fixtures (`viz/samples/` listing `[INTERNAL]`). They follow
two naming conventions: the current `<lang>-<model>.trace.json` scheme the MATRIX references
(`viz/index.html`:453–490 `[INTERNAL]`) — e.g. `python-schelling.trace.json`, `c-sugarscape.trace.json`,
`cpp-zi_traders.trace.json`, `julia-sugarscape.trace.json`, `rust-axtell.trace.json`,
`endojs-schelling.trace.json` — plus a handful of older `<model>-wasm` / `wasm-<model>` fixtures
(`schelling-wasm.trace.json`, `sugarscape-wasm.trace.json`, `zi-wasm.trace.json`,
`wasm-schelling.trace.json`) that are **not** referenced by any current MATRIX cell
(`viz/index.html`:450–492 `[INTERNAL]`). The report's L3 note is the honest framing: these shipped
fixtures are frozen **native** runs across Python/C/C++/Rust/Julia (and Endo.js), *not* recordings of
the in-browser live/wasm engines, even though the recording mechanism could produce them
(`docs/viz-execution-modes-report.md`:79–83 `[INTERNAL]`).

## 9. Honest ceiling for this document

Everything above is a claim about the **source code and data as they sit on disk**, verifiable by
opening the cited line. What is **not** asserted here, matching the framework's own ceiling
(`viz/README.md`:77–91 `[INTERNAL]`): that any literal canvas/SVG pixel or pointer interaction renders
correctly in a browser (the build sandbox has no browser), and that the wasm components instantiate
(they require operator-built artifacts under `wasm/wasm-artifacts/`, absent in this reading). The
in-session validation is the data path (`viz/check_render.mjs`, Doc 02 §3), not the image.

## References

This document makes only `[INTERNAL]` claims, each cited inline against its file and line (source of
record). Files cited: `viz/index.html`, `viz/vendor/d3.v7.min.js`, `viz/vendor/ses.umd.js`,
`viz/make_samples.py`, `viz/samples/` (directory listing), `viz/README.md`, and cross-reference to
`docs/viz-execution-modes-report.md`. No external scholarly sources are introduced.
