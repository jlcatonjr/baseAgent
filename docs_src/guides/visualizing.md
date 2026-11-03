# Visualizing

baseAgent has two browser tools. The **viewer** in `viz/` runs models live and records each run as a trace
(`baseagent-trace/v1`). The **explorer** on this site documents the API and runs five Endo.js models. Neither opens a
trace file.

## The viewer

`viz/index.html` runs the models live in the browser on the Endo.js port, under SES `lockdown()`, so every capability
is a hardened object capability. It draws each tick to a canvas and D3 charts, and records the run as a trace. The model
code never touches the page: it computes, and the host page renders.

Serve it from the repository root, so that `../ports/endojs` and `./vendor` both resolve:

```bash
python3 -m http.server        # in the repo root
# open http://localhost:8000/viz/
```

A model menu and a language menu pick what runs. Each pair is one of:

- **Endo.js, live in the page.**
- **a WebAssembly component** (C, C++, Rust, Endo.js; Julia for the DGA). The components need built artifacts in
  `wasm/wasm-artifacts/`; without them the viewer says so.
- **a native implementation** (Python, C, C++, Rust, Julia), run as a live process by the local backend below. Served by
  `http.server` alone, these columns have no backend to stream from.

Only pairs that exist are offered. A badge shows whether `lockdown()` succeeded; if SES could not load, the page still
runs, without the hardened boundary.

### Native ports, live

To run the native implementations as live processes and compare their speed, start the local backend instead:

```bash
node viz/live-server.mjs          # serves the viz + spawns native binaries; loopback :8777
# then open http://localhost:8777/viz/  (NOT a file:// URL)
```

It binds to loopback only and runs unsandboxed processes with arguments from the browser, which it validates to
numbers and enumerations. Run it only on a trusted machine; it is a development tool, not a server.

## The explorer

The [API explorer](../interactive-explorer.md) is a single page with an API browser, an Endowments view and a Models
view that runs five models on the real Endo.js port under SES `lockdown()`. It does not run the Python reference, and its
runs use the Endo.js PRNG, so they match the port's own runs, not Python's.

## Export a trace

From the viewer, the **⤓ trace** button downloads the current run as `baseagent-trace/v1` JSON.

From Python, the model records the trace with `baseagent.trace.Trace` ([Reproducibility](reproducibility.md#traces)).
This example records a spatial model's positions and a per-tick scalar, writes the file, and checks it:

```python
--8<-- "docs_src/snippets/guides/export_trace.py"
```

Output:

```text
['cell_kind', 'frames', 'grid', 'legend', 'model', 'schema', 'seed', 'series'] series: {'left_half': [5, 6, 5, 5, 4, 6]}
verdict: PASS exit: 0
```

The legend's key `0` is the empty cell, so each agent's `kind` is recorded as `kind + 1`, as `viz/make_samples.py`
does for Schelling. The `left_half` scalar from each frame became a series.

## View a trace

The viewer runs models; it does not open trace files. To scrub through a saved trace, or several seeds' traces side by
side, use the trace replay in `analytics/replay/` (see [Analysing results](analytics.md)). `viz/index.html` still
defines a trace-replay engine, but no entry in its menus uses it: the native columns, which once replayed
`viz/samples/*.trace.json`, now run live through `viz/live-server.mjs`. Check a trace before you share or replay it:

- `python -m baseagent.checks.trace PATH` checks the file against the schema and its invariants.
- `node viz/check_render.mjs` replays the viewer's render computations against every saved trace in `viz/samples/`.

After changing a Python reference model, regenerate its samples with `python3 viz/make_samples.py`, which overwrites
`viz/samples/python-<model>.trace.json`, and run both checks.
