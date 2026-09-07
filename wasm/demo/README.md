# wasm/demo — ABMs whose agents are confined WASM components

The augmented-agent WASM component (C, C++, or Rust) runs as a **generic confined actuator**: each step it
asks the mediated model for an action and executes it through its capabilities. The **model policy
and its live parameters live in the host** (`model-hosts.mjs`, the model authority root) — so one
component per language serves **all four models** (Schelling, Sugarscape, ZI, Axtell) with runtime params
(e.g. the Schelling tolerance). The intelligence is in the model; the agent is the hands.

```
 host owns the model policy + params (tolerance, …) and the world (grid / sugar field / order book)
        │  per agent per tick: host sets currentAgent; Model.ask() returns an ACTION for it
        ▼
 ONE wasm component per language (C, C++, or Rust) — the confined ACTUATOR — imports locale / market / model-access
        │  executes the action through capabilities ONLY (move / bid / ask); never holds the world or backend
        ▼
 baseagent-trace/v1  ──▶  the D3 viewer (../../viz/) renders + animates it
```

Action protocol (guest ⇄ host): `m X Y` move · `b P` / `a P` post bid/ask · `d` die · else stay.

## Files
- `model-hosts.mjs` — `createWorld(kind, params)` for `schelling` (with `threshold`), `sugarscape`
  (`n`), `zi`, `axtell` (`n`); the Component-Model host (resource classes + accessors) + the per-model
  policy in `Model.ask`. Browser-safe; shared by the node driver and the live viewer.
- `schelling-wasm.mjs` — node driver: `node wasm/demo/schelling-wasm.mjs <transpiled-dir> --model
  schelling|sugarscape|zi [--threshold 0.55] [--ticks N]`. Emits `viz/samples/<model>-wasm.trace.json`.

## Run it live in the browser

The main viewer (`../../viz/index.html`) now offers all twelve wasm engines directly (Schelling /
Sugarscape / ZI / Axtell × C / C++ / Rust — C and C++ are separate components), with the tolerance /
agent-count widget:

```bash
python3 -m http.server        # from the repo ROOT (so ../wasm/… resolves)
# open http://localhost:8000/viz/  → pick e.g. "Sugarscape — Rust wasm component" → play
```

## Validated in-session (node, all three languages)

| Model | result (C == C++ == Rust; the host drives, the guest actuates) |
|---|---|
| Schelling | tolerance **live**: 0.40 → seg 0.809, 0.55 → 0.91, 0.75 → 0.86 |
| Sugarscape | population 400 → ~239 (carrying capacity), Gini → ~0.37 |
| ZI traders | ~5,500 trades, mean price → ~104 vs CE 105 |

## Honest ceiling

The wasm **build** is operator-run (`../scripts/`); this consumes the operator-built, jco-transpiled
components. The host is a demonstration host — its `Model.ask` implements the model policy; a
production host would put a real LLM/Goose backend behind the same mediated `ask`. The browser render
is operator-run (no browser in the authoring sandbox); the host + all four policies are validated in
node.
