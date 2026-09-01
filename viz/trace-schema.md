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
      "scalars": { "segregation": 0.50, "unhappy": 407 }  // optional: per-tick metrics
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
3. **`series`** arrays are aligned to `frames` order (or standalone if no frames). The D3 line-chart
   panel plots each named series.
4. **`events`** are optional point records the D3 can overlay (used by ZI traders: a scatter of
   transaction prices over time).
5. **Reproducibility:** include `seed`; the same seed must yield the same trace (a cross-language
   conformance point — a C and a Python Schelling with the same seed+params need not match bit-for-
   bit, but each must be internally deterministic).

## How a port emits it

Any language writes this JSON to a file (or stdout). In-session validated emitters:
- **Python:** `baseagent/trace.py` (`Trace` builder) — used by `viz/make_samples.py` to produce
  `viz/samples/*.trace.json`.
- **C / JS:** the C and Endo.js anchors emit the same shape (see `ports/`); C is validated in-session
  (clang), JS logic in-session (node), SES-hardening operator-OOB.
- **C++ / Rust / Julia:** emitters authored in `ports/`; build/run is operator-OOB (toolchains
  blocked in-session).

The D3 template loads one `*.trace.json` and needs **no knowledge of the producing language**.
