# baseAgent trace schema (`baseagent-trace/v1`) — the language-neutral viz data contract

Every language port emits its model run as a **trace**: one JSON document conforming to this schema.
The D3 template (`viz/index.html`) renders *any* conforming trace — that is how visualization is
**integrated regardless of the implementation language**. The trace is the language-neutral *data*
spine, exactly as WIT is the language-neutral *interface* spine (doc `08` §2): a C, Rust, Julia,
Endo.js, or Python model that emits this schema is visualized by the same D3 template unchanged.

## Document shape

```jsonc
{
  "schema": "baseagent-trace/v1",         // required, exact string
  "model":  "schelling",                   // required: model name (free text)
  "seed":   42,                             // optional: RNG seed for reproducibility
  "grid":   { "width": 30, "height": 30 }, // optional: present for SPATIAL models
  "legend": {                               // optional: maps a cell value -> {label, color}
    "0": { "label": "empty", "color": "#eeeeee" },
    "1": { "label": "type A", "color": "#1f77b4" },
    "2": { "label": "type B", "color": "#d62728" }
  },
  "cell_kind": "categorical",               // "categorical" (legend) or "scalar" (heatmap ramp)
  "frames": [                               // required: one per recorded tick
    {
      "t": 0,                               // tick index
      "cells": [[0,0,1],[3,4,2], ...],      // optional (spatial): [x, y, value] for occupied/notable cells
      "agents": [[7,3],[12,9], ...],        // optional (spatial): [x, y] agent positions, drawn as
                                            //   MARKERS on top of `cells`. Used by Sugarscape, whose
                                            //   `cells` are the sugar heatmap, so agents need their
                                            //   own layer to be visible.
      "scalars": { "segregation": 0.50, "unhappy": 407,   // optional: per-tick metrics; the Schelling
                   "percentSatisfied": 0.71, "numSatisfied": 993 }  //   live engine also emits satisfaction
    }
  ],
  "series": {                               // optional: named time-series (arrays aligned to frames)
    "segregation": [0.50, 0.61, ...],
    "population":  [400, 388, ...]
  },
  "events": [                               // optional: point events (e.g. ZI trades)
    { "t": 3, "kind": "trade", "price": 104.0 }
  ]
}
```

## Rules (so every language emits the same thing)

1. **`schema` and `model` are required.** Everything else is optional; a non-spatial model (e.g.
   ZI traders) omits `grid`/`cells` and uses `series`/`events` only.
2. **`frames[].cells`** lists only the cells worth drawing (occupied cells, or non-zero resource
   cells) as `[x, y, value]`. `value` keys into `legend` (categorical) or is a number the D3 ramps
   (scalar, e.g. sugar level). Absent cells render as background.
   - **Optional per-cell extension (backward compatible).** A categorical cell MAY carry extra
     trailing fields: `[x, y, value, satisfied, intPercentSame]`. Renderers and `check_render.mjs`
     read only `c[2]`, so the extra fields never affect rendering; they carry per-agent detail for a
     richer hover tooltip. The Endo.js **Schelling** live engine emits this form (`satisfied` 0/1,
     `intPercentSame` = integer % same-kind neighbours, `-1` when the agent has no occupied
     neighbours). Fixed 2-kind Schelling trace fixtures keep the plain `[x, y, value]` form.
3. **`series`** are named arrays of numbers (or `null`). A series lifted from per-frame `scalars` is
   aligned to `frames` (one value per frame); a standalone series (`Trace.series()` in
   `baseagent/trace.py`) has its own length and may appear whether or not the trace has frames (e.g.
   a per-tick series beside frames recorded every other tick). The D3 line-chart panel plots each
   named series.
4. **`events`** are optional point records the D3 can overlay (used by ZI traders: a scatter of
   transaction prices over time).
5. **Reproducibility:** include `seed`; the same seed must yield the same trace (a cross-language
   conformance point — a C and a Python Schelling with the same seed+params need not match bit-for-
   bit, but each must be internally deterministic).
6. **Legend conventions (two, both valid).** A `legend` maps `value → {label, color}`. Fixed-palette
   traces use hex colours (the shipped 2-kind Schelling / language fixtures). The Endo.js Schelling
   live engine, which supports `numTypes` 2–10, builds the legend programmatically instead: key `0` is
   the dark empty cell (`#1a1d26`, matching the app's `--empty`), and key `k` (1..numTypes) is the
   0-based type `k-1` coloured `hsl(((k-1)/numTypes)*360, 70%, 50%)` (see `schellingLegend()` in
   `ports/endojs/models/schelling.mjs`, shared with the viz engine). Both are ordinary `legend`
   objects to the renderer; the palette source differs, the contract does not.

7. **`metadata`** (optional object) carries model-specific run metadata, such as the CDA market's
   institution, grid and competitive equilibrium (`CDATrace` in `baseagent/markets/cda/model.py`).
   Renderers ignore it. Before 2026-10-30 the schema did not list it, so CDA traces failed
   `python -m baseagent.checks.trace`; the schema now allows it (report
   VisualizationAndTrace doc 06, F4). <!-- source: Projects/VisualizationAndTrace/06-analytics-applications-for-baseagent.md -->

## How a port emits it

Any language writes this JSON to a file (or stdout). In-session validated emitters:
- **Python:** `baseagent/trace.py` (`Trace` builder) — used by `viz/make_samples.py` to produce
  `viz/samples/*.trace.json`, including `make_dga()` → `python-dga.trace.json` (the two-good
  Sugarscape-with-exchange **distributed genetic algorithm**: a `scalar` grid whose cell value **packs
  both goods as `sugar*1000 + spice`** (the viewer unpacks it to colour sugar amber vs spice violet and
  to report both in the tooltip), plus the DGA series `population`, `average_price`, `gini_wealth`, `tfp`,
  `capital`, `mean_r`, `mean_theta`, `births`, `basic_share`, `mean_gamma`, `herder_share`, `exchanges` (units settled
  that tick) and `price_dispersion` (the population standard deviation of that tick's unit prices; null
  when none traded). Every port emits the same 13 names.
  `viz/make_ensemble.py` writes **series-only** DGA traces (no frames, like the Axtell traces) under
  `viz/samples/ensemble/`, one per run, with index i = tick i. Non-finite scalars —
  e.g. `average_price` before the first trade — are emitted as JSON `null`, never a bare `NaN` token
  (which `JSON.parse`/`r.json()` reject). See `viz/docs/dga-integration.md`.
- **C / JS:** the C and Endo.js anchors emit the same shape (see `ports/`); C is validated in-session
  (clang), JS logic in-session (node), SES-hardening operator-OOB.
- **C++ / Rust / Julia:** emitters authored in `ports/`; build/run is operator-OOB (toolchains
  blocked in-session).

The D3 template loads one `*.trace.json` and needs **no knowledge of the producing language**.
