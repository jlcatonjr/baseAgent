# 02 — The Trace Schema, the Execution Modes, and the Render Check `[INTERNAL]`

**Project:** `Projects/VisualizationAndTrace/` · **Author:** Claude (Opus 4.8, ResearchTeam
primary-producer role) · **Created:** 2026-09-07

This document is an `[INTERNAL]` deep read of three source-of-record files:
`viz/trace-schema.md`, `docs/viz-execution-modes-report.md`, and `viz/check_render.mjs`. Every claim
cites a file and line. Nothing here is characterized from memory; the verifier can open each cited line.

---

## 1. The `baseagent-trace/v1` data contract

### 1.1 What it is and why it exists

Every language port emits its model run as a **trace**: one JSON document conforming to the schema, and
the D3 template renders *any* conforming trace — "that is how visualization is **integrated regardless
of the implementation language**" (`viz/trace-schema.md`:3–5 `[INTERNAL]`). The schema is framed as the
language-neutral *data* spine, the dual of WIT as the language-neutral *interface* spine
(`viz/trace-schema.md`:5–8 `[INTERNAL]`). The design consequence is stated directly: the D3 template
loads one `*.trace.json` and needs **no knowledge of the producing language**
(`viz/trace-schema.md`:69 `[INTERNAL]`).

### 1.2 Document shape

The document (`viz/trace-schema.md`:11–42 `[INTERNAL]`) is an object with these fields:

| Field | Required? | Meaning (source line) |
|-------|-----------|------------------------|
| `schema` | **required**, exact string `"baseagent-trace/v1"` | `viz/trace-schema.md`:13, :46 |
| `model` | **required**, free-text model name | `viz/trace-schema.md`:14, :46 |
| `seed` | optional | RNG seed for reproducibility (`viz/trace-schema.md`:15) |
| `grid` | optional; present for **spatial** models | `{width, height}` (`viz/trace-schema.md`:16) |
| `legend` | optional | maps a cell value → `{label, color}` (`viz/trace-schema.md`:17–21) |
| `cell_kind` | — | `"categorical"` (legend) or `"scalar"` (heatmap ramp) (`viz/trace-schema.md`:22) |
| `frames` | **required** | one per recorded tick (`viz/trace-schema.md`:23–33) |
| `series` | optional | named time-series arrays aligned to frames (`viz/trace-schema.md`:34–37) |
| `events` | optional | point events, e.g. ZI trades (`viz/trace-schema.md`:38–41) |

Within a frame (`viz/trace-schema.md`:24–32 `[INTERNAL]`): `t` is the tick index; `cells` is an
optional spatial array of `[x, y, value]` for occupied/notable cells; `agents` is an optional spatial
array of `[x, y]` positions drawn as **markers on top of `cells`** — used by Sugarscape, whose `cells`
are the sugar heatmap, so agents need their own layer to be visible
(`viz/trace-schema.md`:26–30 `[INTERNAL]`); and `scalars` is an optional per-tick metrics object.

### 1.3 The rules that keep every language emitting the same thing

Five rules govern emission (`viz/trace-schema.md`:44–57 `[INTERNAL]`):

1. `schema` and `model` are required; everything else is optional. A non-spatial model (e.g. ZI
   traders) omits `grid`/`cells` and uses `series`/`events` only (`viz/trace-schema.md`:46–47).
2. `frames[].cells` lists only cells worth drawing (occupied, or non-zero resource cells) as
   `[x, y, value]`; `value` keys into `legend` (categorical) or is a number the D3 ramps (scalar);
   absent cells render as background (`viz/trace-schema.md`:48–50).
3. `series` arrays are aligned to `frames` order, or standalone if no frames
   (`viz/trace-schema.md`:51–52).
4. `events` are optional point records the D3 can overlay — used by ZI traders as a scatter of
   transaction prices over time (`viz/trace-schema.md`:53–54).
5. **Reproducibility:** include `seed`; the same seed must yield the same trace. This is an *internal*
   determinism obligation — a C and a Python Schelling with the same seed+params need not match
   bit-for-bit, but each must be internally deterministic (`viz/trace-schema.md`:54–57 `[INTERNAL]`).

### 1.4 Who emits it

In-session validated emitters (`viz/trace-schema.md`:60–68 `[INTERNAL]`): **Python** via
`baseagent/trace.py` (the `Trace` builder), used by `viz/make_samples.py` to produce
`viz/samples/*.trace.json` (`viz/trace-schema.md`:62–63); **C / JS**, where the C and Endo.js anchors
emit the same shape, C validated in-session with clang, JS logic in-session with node, SES-hardening
operator-OOB (`viz/trace-schema.md`:64–66); and **C++ / Rust / Julia**, whose emitters are authored in
`ports/` but whose build/run is operator-OOB because the toolchains are blocked in-session
(`viz/trace-schema.md`:67–68 `[INTERNAL]`).

## 2. The three execution modes (trace · live · wasm)

`docs/viz-execution-modes-report.md` is both the accuracy-audited explanation and the design spec for
the viewer's "Execution modes" tab, and it grounds every claim in the actual engine code in
`viz/index.html` (`docs/viz-execution-modes-report.md`:5–8 `[INTERNAL]`).

### 2.1 What the three modes ARE

The viewer's `MATRIX[model][language]` resolves each model/language pair to exactly one engine, and
every engine is one of three kinds (`docs/viz-execution-modes-report.md`:15–26 `[INTERNAL]`):

- **trace** — `traceReplayEngine(...)` replays a **pre-recorded** `baseagent-trace/v1` document; the
  model already ran offline as a native process (Python / C / C++ / Rust / Julia); the viewer only
  reads back its frames/series/events. **No model compute happens in the browser**
  (`docs/viz-execution-modes-report.md`:19 `[INTERNAL]`).
- **live** — `schellingEngine` / `sugarscapeEngine` / `ziEngine` / `axtellEngine` (Endo.js): the model
  computes each `step()` now, in the browser, in JavaScript, under SES `lockdown()`/`harden()` — the
  Layer-A managed-object-capability runtime boundary; parameters can change live
  (`docs/viz-execution-modes-report.md`:20 `[INTERNAL]`).
- **wasm** — `wasmEngine(...)` over `createWorld(...)`: the agent's `step()` decision runs now, inside
  an operator-built, jco-transpiled `augmented-agent` wasm **component** (a C or Rust guest) in the
  Layer-B wasm sandbox, while a JS host owns the model policy and mediates every capability call;
  requires the built `.wasm` artifacts (`docs/viz-execution-modes-report.md`:21 `[INTERNAL]`).

> **Update (2026-10-23).** This describes the viewer as of 2026-09-07. Since `b588b104` (2026-09-18) the native
> columns (Python / C / C++ / Rust / Julia) no longer replay traces: they run live as OS processes through
> `viz/live-server.mjs`, and `trc()` routes to `liveNativeEngine`. `traceReplayEngine` is kept in `viz/index.html`
> but no menu entry uses it. See `docs/viz-execution-modes-report.md` (its native-live update) and `viz/README.md`.

These are not arbitrary categories — they are the three engine constructors that exist in the app;
"trace" is replay of a past run, "live" and "wasm" are live computation differing in *where the code
runs and what confines it* (`docs/viz-execution-modes-report.md`:23–26 `[INTERNAL]`).

### 2.2 The layered model, core → outward

The report organizes the modes on one stack read from the core outward, because the inner layers are
where the modes are the *same* and the outer layers are where they diverge
(`docs/viz-execution-modes-report.md`:30–33 `[INTERNAL]`):

- **L0 — Core: the model (identical across all three).** The language-neutral base agent with `step()`
  and its POLA capability endowment, specified once in `wit/baseagent-abm.wit`. The model semantics are
  the same whether executed as a native trace, run live in JS, or run in a wasm component — "one model,
  many executions" (`docs/viz-execution-modes-report.md`:35–41 `[INTERNAL]`).
- **L1 — Execution: who runs `step()`, where, when.** trace: `step()` already ran, elsewhere, in a
  native process, at record time; the viewer advances a cursor over recorded frames. live: `step()`
  runs now, in the browser's JS engine. wasm: `step()`'s decision runs now as compiled WebAssembly
  inside the transpiled component, with the model policy in the JS host
  (`docs/viz-execution-modes-report.md`:43–50 `[INTERNAL]`).
- **L2 — Confinement / trust.** trace: **no view-time boundary** — nothing is confined while you watch
  because nothing is computing; the confinement that mattered was the native language's trust model at
  record time (Route-C: discipline + OS/compiler); a trace is *data* and carries no live authority
  (`docs/viz-execution-modes-report.md`:54–56 `[INTERNAL]`). live: **Layer A — SES.** `lockdown()`
  freezes the realm's intrinsics and `harden()` makes each capability a transitively-frozen,
  tamper-proof ocap — a genuine in-process runtime boundary
  (`docs/viz-execution-modes-report.md`:57–59 `[INTERNAL]`). wasm: **Layer B — the wasm sandbox.** The
  guest can name only the WIT-typed capability imports the host minted. Important caveat: in the browser
  the component runs as jco-transpiled JS over a core-wasm module in V8, so what is *demonstrated* is
  **behaviour-validated** confinement, with the engine-enforced part being the core module's
  linear-memory boundary; the **structural** component-boundary unforgeability that makes Layer B
  "Route-W proper" is proven only under a native Component-Model runtime (wasmtime), per
  `wasm/boundary-evidence.md`, not under V8 (`docs/viz-execution-modes-report.md`:60–70 `[INTERNAL]`).
- **L3 — Data contract: `baseagent-trace/v1` (the shared outer layer).** live and wasm **record** into
  it as they run; trace **replays** from it; because the schema is the same, one D3 template renders all
  three identically (`docs/viz-execution-modes-report.md`:72–83 `[INTERNAL]`). Two facts are kept
  distinct: the shipped fixtures (`viz/samples/<lang>-<model>.trace.json`) are frozen **native** runs,
  not recordings of the in-browser engines; but the recording mechanism is general — a live or wasm run
  can be downloaded as a `baseagent-trace/v1` file (`record()` → `downloadTrace`) and replayed, so
  `(live | wasm) → trace` is a real path (`docs/viz-execution-modes-report.md`:78–83 `[INTERNAL]`).
- **L4 — Interaction.** trace: deterministic playback (scrub, replay, exactly reproducible). live:
  interactive — change a parameter and watch the trajectory respond, then download the trace generated.
  wasm: interactive + sandboxed — real computation whose agent logic reaches the world only through
  host-mediated capability imports; needs the built artifacts
  (`docs/viz-execution-modes-report.md`:85–93 `[INTERNAL]`).

### 2.3 The mode × layer matrix and combinations

The report gives the compact mode × layer matrix the tab renders
(`docs/viz-execution-modes-report.md`:102–108 `[INTERNAL]`) and works all seven non-empty selections
core-outward under three composition rules (`docs/viz-execution-modes-report.md`:116–152 `[INTERNAL]`):
the core is always shared (L0); **trace is the data layer that composes with live/wasm** (live/wasm
*produce* traces, trace *consumes* them, so selecting trace *with* live/wasm is the record↔replay
relationship, not a rival execution); and **live vs wasm differ only at L1–L2**
(`docs/viz-execution-modes-report.md`:118–124 `[INTERNAL]`). The `live + wasm` selection is the purest
confinement comparison — identical live compute of one core model held by Layer A (SES, in-process)
vs Layer B (the wasm sandbox), with the entire lesson at L2
(`docs/viz-execution-modes-report.md`:146–148 `[INTERNAL]`); `trace + live + wasm` is the framework's
thesis in one screen: one core model, three executions, placed on the confinement spectrum from
data-only → Layer A → Layer B, all meeting at one data contract
(`docs/viz-execution-modes-report.md`:149–152 `[INTERNAL]`).

### 2.4 Honesty constraints the report binds into the copy

The report requires the tab's copy to hold four honesty constraints
(`docs/viz-execution-modes-report.md`:188–196 `[INTERNAL]`): trace ⇒ "no model compute in the browser,"
its boundary the native Route-C at record time, not a view-time boundary; wasm ⇒ needs the built
artifacts, confinement is Layer B (mediated imports, behaviour-validated in the browser, structural
guarantee only under wasmtime), not SES; live ⇒ Layer A SES, degrading to discipline-only if SES fails
to lock; and the three share L0 (core) and L3 (the data contract), which is why combinations are
meaningful.

## 3. The render check (`viz/check_render.mjs`)

### 3.1 What it validates and what it cannot

`check_render.mjs` validates the D3 template's render computations against the real sample traces. It
is explicit that the browser render itself is operator-OOB (no browser in the build sandbox), but the
**data path** — every d3 computation `index.html` performs (scales, the scalar ramp, the line
generator, the bisector hover, the events/CE scatter) — is validated here against all sample traces,
with the **same vendored d3** the page ships, loaded the **same way a browser `<script>` loads it**
(global attach, not CommonJS); this catches wrong-API / bad-data-shape / NaN bugs that a syntax check
cannot (`viz/check_render.mjs`:1–9 `[INTERNAL]`). The run contract is `node viz/check_render.mjs`,
exit 0 = all traces render clean (`viz/check_render.mjs`:9 `[INTERNAL]`).

### 3.2 How it loads d3 like a browser

It builds a bare VM context with no CommonJS `exports`/`module`, then runs the vendored
`vendor/d3.v7.min.js` UMD inside it so d3 attaches to the sandbox **global** — exactly the global
`index.html`'s inline code reads (`viz/check_render.mjs`:18–25 `[INTERNAL]`). If d3 fails to load or
`d3.scaleLinear` is not a function, it exits with code 2 (`viz/check_render.mjs`:23–25 `[INTERNAL]`).

### 3.3 The four render paths it exercises per trace

`checkTrace(trace)` (`viz/check_render.mjs`:29–84 `[INTERNAL]`) replays:

1. **Grid path** (categorical legend *or* scalar ramp), on a mid frame
   (`viz/check_render.mjs`:31–58 `[INTERNAL]`). It first validates the **agent overlay** — each entry
   must be `[x, y]` numbers or it throws (`viz/check_render.mjs`:36–40). For a **scalar** cell kind it
   builds `d3.scaleSequential(d3.interpolateYlOrRd).domain([0, vmax])` — where `vmax` comes from
   `legend.max.color` if present else `d3.max` of the frame cells — and asserts every ramped color is a
   non-empty string (`viz/check_render.mjs`:41–49). For **categorical** it resolves each cell's color
   from the legend or falls back to `d3.schemeCategory10` (`viz/check_render.mjs`:50–57).
2. **Series line charts** (`viz/check_render.mjs`:59–70 `[INTERNAL]`): it cleans each series to
   `[i, v]` dropping null/NaN, builds x/y linear scales, generates the `d3.line()` path and asserts it
   contains no `NaN`, then checks the `d3.bisector(...).center(...)` hover index is valid.
3. **Events scatter (ZI trades) + CE reference line** (`viz/check_render.mjs`:72–82 `[INTERNAL]`): it
   maps priced events to `[t, price]`, builds scales, and asserts no coordinate is `NaN`, including the
   CE reference line from `series.ce_price[0]`.

### 3.4 The driver and its schema gate

The driver reads every `*.trace.json` in `viz/samples/`, sorted, and **skips** any file whose `schema`
is not exactly `"baseagent-trace/v1"` (`viz/check_render.mjs`:86–91 `[INTERNAL]`) — the same required
exact-string invariant the schema doc states (`viz/trace-schema.md`:46 `[INTERNAL]`). Each trace prints
`OK` with per-path counts or `FAIL` with the thrown message; the process exits non-zero if any trace
fails (`viz/check_render.mjs`:92–100 `[INTERNAL]`).

### 3.5 The validation ceiling (well-formed ≠ rendered pixels)

`check_render.mjs` proves the **data path** is clean — that d3, given each real trace, produces
non-NaN scales, colors, paths, and hover indices — not that any pixel is correct. The README states the
matching ceiling: validated in-session is that the framework runs under real `lockdown()` and the full
live pipeline (framework drive → per-tick record → `baseagent-trace/v1` → render math) is clean for the
three live models, and `check_render.mjs` replays the render math against every saved trace; **browser-
only** and not captured in-session are the literal canvas/SVG pixels and the pointer interactions
(`viz/README.md`:79–91 `[INTERNAL]`). A clean render check is therefore *navigation*, not proof of a
correct visual result.

## References

This document makes only `[INTERNAL]` claims; each is cited inline against its file and line (the
source of record). It introduces no external scholarly sources. Files cited: `viz/trace-schema.md`,
`docs/viz-execution-modes-report.md`, `viz/check_render.mjs`, and `viz/README.md`.
