# Architecture

baseAgent is an ordinary agent-based-modelling framework with one rule built in: an agent can reach only what its
model granted it. This page shows how the pieces fit, where each rule is enforced, and where the code lives.

## The pieces

<figure class="arch-diagram" markdown>
<svg viewBox="0 0 720 330" role="img" aria-labelledby="arch-title arch-desc" style="width:100%;height:auto;max-width:720px">
  <title id="arch-title">How authority flows in a baseAgent model</title>
  <desc id="arch-desc">The model owns the world, the scheduler and the random-number generator, and grants each agent its
    capabilities. A plain agent holds capabilities such as a locale view and an RNG stream. An augmented agent also holds a
    model-access handle; every call on it goes through the capability manager, the only holder of the LLM backend.</desc>
  <style>
    .b { fill: none; stroke: currentColor; stroke-width: 1.5; rx: 8; }
    .f { fill: var(--md-code-bg-color, #f2f2f2); }
    .t { fill: currentColor; font: 14px/1 var(--md-text-font-family, sans-serif); }
    .s { fill: currentColor; font: 12px/1 var(--md-text-font-family, sans-serif); opacity: 0.8; }
    .a { stroke: currentColor; stroke-width: 1.5; fill: none; marker-end: url(#arr); }
  </style>
  <defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
    <path d="M0,0 L10,5 L0,10 z" fill="currentColor"/></marker></defs>
  <rect class="b f" x="20" y="20" width="680" height="88"/>
  <text class="t" x="36" y="46">Model: the authority root</text>
  <text class="s" x="36" y="68">owns the world (grid, market, field), the scheduler and the RNG;</text>
  <text class="s" x="36" y="86">mints each agent's capabilities and grants them: endow(...)</text>
  <rect class="b" x="40" y="160" width="290" height="120"/>
  <text class="t" x="56" y="186">Plain agent</text>
  <text class="s" x="56" y="210">endowment: locale (or census), rng</text>
  <text class="s" x="56" y="230">reaches only these, by name: cap(name)</text>
  <text class="s" x="56" y="250">no LLM, no mediation, no confinement cost</text>
  <rect class="b" x="390" y="160" width="290" height="120"/>
  <text class="t" x="406" y="186">Augmented agent</text>
  <text class="s" x="406" y="210">the same class; endowment adds: model</text>
  <text class="s" x="406" y="230">model is a ModelAccess handle,</text>
  <text class="s" x="406" y="250">bound to this agent and its budget</text>
  <path class="a" d="M185,108 L185,158"/><path class="a" d="M535,108 L535,158"/>
  <text class="s" x="192" y="138">grants</text><text class="s" x="542" y="138">grants</text>
  <rect class="b f" x="430" y="296" width="250" height="28"/>
  <text class="s" x="442" y="315">CapabilityManager: sole holder of the backend</text>
  <path class="a" d="M555,280 L555,294"/>
</svg>
</figure>

| Piece | What it is | Where |
|---|---|---|
| Agent | State and a `step()`; reaches the world only through `self.cap(name)` | `baseagent/agent.py` |
| Endowment, Capability | The immutable set of granted capabilities; `get` on a name not granted raises `CapabilityError` | `baseagent/capability.py` |
| Model | The authority root: population, scheduler, RNG, world; `endow`, `rng_substream`, `collect`, `run` | `baseagent/model.py` |
| Scheduler | Activation order; blind to what an agent holds, so plain and augmented agents mix | `baseagent/scheduler.py` |
| Grid, LocaleView | The model's grid, and the per-agent view of it with reach fixed at mint | `baseagent/space.py` |
| CapabilityManager, ModelAccess | The LLM tier: one mediation site, per-agent handles with budgets, revocation and caveats | `augment/manager.py`, `augment/caveat.py` |

[Concepts](concepts.md) explains each piece; [The augmented tier](augmented-tier.md) explains the LLM side.

## One step of a run

1. `Model.step()` asks the scheduler for an order and calls each agent's `step()`.
2. An agent reads and acts only through its capabilities: a census or locale for its neighbourhood, an RNG stream for
   chance, a market handle for trades, and, if augmented, its model handle.
3. A capability enforces its own reach: a locale refuses a far move, a market handle posts only as its owner and shows
   only the best prices, never the book, and a model handle refuses a call past its budget.
4. The model records each collected measure, and a trace can carry the run to any viewer.

## Where each rule is enforced

| Layer | What holds the line | Strength |
|---|---|---|
| Python core and models | The object graph: an agent holds no reference it was not given | Discipline plus trust: reflection can reach around it ([Stability](stability.md), "Honest ceiling") |
| Endo.js core | Capabilities are closures, `harden()`ed once SES `lockdown()` has run; unhardened if SES fails to load | Closure state is unreachable by reflection; the confinement boundary for an agent is an SES `Compartment` (Layer A) ([Security model](security-model.md)) |
| Other ports (C, C++, Rust, Julia) | Each checks moves and reach in its own idiom | Rust: a `Result` the caller must handle; C++ and Julia: exceptions; C: return codes, an API contract only ([Ports](ports.md)) |
| WebAssembly hosts | The host checks every request a guest makes | Host-side validation; isolation is the WebAssembly sandbox's (V8; shown under wasmtime 48) ([Security model](security-model.md)) |
| Operator's OS confinement | The process running an LLM agent is sandboxed | Outside the library (`serve/`, `augment/README.md`) |

## Two contracts every port keeps

- **The interface**: [WIT](reference/wit.md), where the only difference between a plain and an augmented agent is the
  `model-access` import.
- **The data**: the [trace format](trace-format.md), which every port writes and every viewer reads.

## Code map

| Path | Contents | Packaged |
|---|---|---|
| `baseagent/` | The core, the markets (`baseagent.markets`), Experiment 1's production layer, the check runners, the JSON Schemas | yes |
| `augment/` | The LLM tier: manager, caveats, decision protocol, sealed backends, gateway client | yes |
| `models/` | The Python reference models (Schelling, Sugarscape, Axtell firms) | no: used from a checkout |
| `ports/` | The other languages: Endo.js, C, C++, Rust, Julia | no |
| `wasm/` | WebAssembly guests and hosts | no |
| `viz/` | The live viewer and the trace samples | no |
| `serve/` | The LLM gateway and its operator tooling | no |
| `experiments/` | Experiment harnesses and the battery | no |

What "packaged" covers, and what the stability promise covers, is in [Stability](stability.md).
