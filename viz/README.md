# viz — the language-neutral D3 visualization template

One D3 template (`index.html`) renders **any** model run from **any** language, because every port
emits the same trace format. The template knows nothing about the producing language — it reads the
`baseagent-trace/v1` *data* contract, exactly as WIT is the language-neutral *interface* contract.

```
 model (any language)  ──emits──▶  *.trace.json  ──rendered by──▶  viz/index.html (D3)
 Python / C / Endo.js /                (baseagent-trace/v1)          categorical grid
 C++ / Rust / Julia                                                  scalar heatmap
                                                                     series + events
```

## Files

| Path | Role |
|---|---|
| `trace-schema.md` | the `baseagent-trace/v1` data contract every language emits |
| `index.html` | the D3 template — loads one trace, renders grid + series + events, with playback |
| `vendor/d3.v7.min.js` | D3 v7, vendored so the template runs **offline** (no CDN, no network) |
| `make_samples.py` | runs the three Python models and writes the sample traces below |
| `check_render.mjs` | validates every render computation (scales, ramp, line, bisector, events) against all sample traces, with the vendored d3 loaded browser-style — `node viz/check_render.mjs` |
| `samples/python-*.trace.json` | real traces from the Python reference (one per D3 render mode) |

The C and Endo.js anchors emit the same schema (`ports/c/`, `ports/endojs/`) and write their traces
to `samples/c-*.trace.json` / `samples/endojs-*.trace.json`; the C++/Rust/Julia ports author the
same emitter, run operator-OOB.

## Run it

The browser blocks `fetch` over `file://`, so serve the folder (or use the in-page file picker):

```bash
python3 viz/make_samples.py          # (re)generate the Python sample traces
cd viz && python3 -m http.server     # then open http://localhost:8000/
```

Pick a sample from the dropdown, or load any `*.trace.json` with the file picker. Press **play** to
animate the frames; drag the scrubber to a tick.

### Interactivity

The template is not a static render — hover conveys the model detail behind each mark:

- **Grid cell** → a tooltip with the cell's `(x, y)` and its value (the `legend` label for a
  categorical model, or the scalar reading for a heatmap model).
- **Legend entry** → spotlights only that kind's cells (dims the rest), so you can read one
  population out of a crowded frame.
- **Line chart** → a crosshair + focus dot follows the cursor and reports the series value at the
  nearest tick.
- **Event dot** (ZI trades) → the trade's tick, price, and signed deviation from the CE price.

## The three render modes (one per model, so the template is exercised end-to-end)

| Sample | `cell_kind` | What the template does |
|---|---|---|
| `schelling` | `categorical` | grid cells colored by `legend` (type A / type B); segregation + unhappy series |
| `sugarscape` | `scalar` | grid cells ramped by sugar level (heatmap); population + Gini series |
| `zi_traders` | *(no grid)* | series panel only: trade **events** scatter (price vs time) with the CE line |

## Emitting a trace from a new language

Write JSON matching `trace-schema.md` — `schema` + `model` are the only required fields. Minimal
spatial example:

```json
{ "schema": "baseagent-trace/v1", "model": "mymodel",
  "grid": { "width": 10, "height": 10 }, "cell_kind": "categorical",
  "legend": { "1": { "label": "A", "color": "#1f77b4" } },
  "frames": [ { "t": 0, "cells": [[2,3,1]], "scalars": { "metric": 0.5 } } ] }
```

Drop the file in `samples/` (or load it with the picker) and it renders — no template changes.

## Honest ceiling

The **data path is validated in-session**: `make_samples.py` produces real traces from the tested
Python models (Schelling 0.50→0.91 segregation; Sugarscape 400→225 carrying capacity, Gini→0.36; ZI
274 trades, mean price ~102.6 vs CE 105); `index.html`'s inline JS + the vendored D3 parse clean
under `node --check`; and `check_render.mjs` replays every d3 render computation (scales, scalar
ramp, line generator, hover bisector, events + CE line) against **all 9 sample traces** with the
same d3 the page ships — clean. The **visual render itself is operator-OOB** — the in-session
sandbox blocks a browser (chromium/playwright), so the pixels were not captured here. Open the page
in any browser to view it.
