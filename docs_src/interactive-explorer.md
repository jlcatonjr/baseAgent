# API explorer

[Open the explorer :material-arrow-right:](explorer/index.html){ .md-button .md-button--primary }

The explorer is one page that runs entirely in your browser: nothing is sent to a server. It has four views, and each
opens with a four-row strip (Question, What runs, How to read it, Try next).

## What runs

Every view that runs anything runs the real Endo.js port, not a re-implementation. The site ships a byte-identical
copy of `ports/endojs/` (the core, five models, their `genetics.mjs` helper and the `engines.mjs` adapter), and a test fails if the copy is stale.
The page only draws what a model reports through its public accessors.

The page loads SES first and calls `lockdown()`, as the viz app does, so every capability a model mints is
`harden()`ed (frozen). The status line on the Endowments and Models views says whether that happened. If SES fails to load, the page says so and runs
unhardened.

## API browser

Every public name, searchable and filterable by package and kind, with its signature, docstring and source. It reads
`explorer/api.json`, which the generator that writes the [API reference](api-reference/index.md) also writes. The
index lists exactly the names the [stability policy](stability.md) makes public. Nothing runs in this view.

## Endowments

This view answers one question: what can an agent reach, and what happens when it reaches for something it was not
given? You choose the agent in one of two ways.

- **A sandbox agent.** The page builds an agent `a1` and grants it any of `rng`, `locale` and `model`. Reaching for a
  name that was not granted throws `CapabilityError`, with the message the core produces. "Augment" returns a new,
  larger endowment and leaves the original unchanged. The `model` handle is a stand-in the page makes, and is labelled
  so: the Endo.js port has no `CapabilityManager`.
- **An agent from a model.** The view shows a real agent of the run the Models view shows; its own Model menu
  names that model, and picking another starts it there (the tabs share one run, so switching tabs keeps the model):
  its capabilities, and what each read-only method returns now. Only methods on a fixed read-only list are called (for
  example a census's counts, a market's best bid), and the agent's `rng` is never called, so looking never changes
  the run. Augmenting is offered only on sandbox agents.

So the Endowments view interacts with the models by reading, with one exception: picking another model in its Model
menu starts that model in the Models view with default settings, replacing the run there. Looking never changes a run,
and the sandbox agent is never placed in one. The inspector in the Models view links
here with the agent already chosen.

## Models

Choose a model from the menu; the URL records the model and any setting you changed, so a link reopens the same run.

| Model | Question | Steps by |
|---|---|---|
| [Schelling segregation](models/schelling.md) | Does a mild preference for similar neighbours produce strong segregation? | step |
| [Sugarscape](models/sugarscape.md) | How do population and wealth inequality settle when agents harvest a renewable resource? | step |
| [Sugarscape with trade (DGA)](models/sugarscape-exchange.md) | Do agents trading two goods, and passing on traits, find prices and specialise? | step |
| [Zero-intelligence traders](models/zi-traders.md) | Can traders who bid at random, within a no-loss budget, still find the competitive price? | period |
| [Axtell firms](models/axtell-firms.md) | Do firms of many sizes form, and free-ride, when agents choose effort and whom to work with? | period |

Each model shows:

- **its settings**, which rebuild the run when changed;
- **Step, Play and Reset to defaults**: Step calls the model's own `step()` once (for the markets and firms, one
  period); Reset to defaults restores the default settings and starts a new run;
- **the world**: a grid of agents, a resource field, the market's trades with the competitive price, or a table of
  firms. Click an agent, or move with the arrow keys and press Enter, to inspect it;
- **the agent inspector**: the agent's state, its endowment with each read-only method's current value, and its
  reach for the grid refused, as an agent's own code would see it;
- **the series**: one small chart per measure, each with its own axis, and the same numbers as a table. A measure the
  page computes rather than the model (for example the Gini of Sugarscape's sugar, or ZI's per-period efficiency) is
  marked so in the status line.

The [CDA market](models/cda-market.md) has no view here. Its v15 version has an Endo.js port (`ports/endojs/cda_v15/`),
but the explorer does not run it yet.

## Manuscripts

Lists every research manuscript registered in `docs_src/manuscripts/manifest.json` (exposed via `explorer/api.json`),
with links to open each paper's interactive HTML reader, compiled PDF, and LaTeX source where available. Direct links
of the form `explorer/index.html#/manuscripts/<slug>` highlight and scroll to a specific manuscript. Nothing runs in
this view.

!!! info "Limits"
    The explorer runs only the Endo.js port. The Python reference is documented in the API browser but not executed,
    and the ports use their own random generators, so these runs match the Endo.js port's own runs, not Python's bit
    for bit. A test steps each model in the browser and in Node and checks the two agree. For the other ports,
    use the viz app (`viz/`; see [Visualizing](guides/visualizing.md)), which runs models but does not open trace
    files. To replay a saved trace, use the trace replay in `analytics/` (see [Analysing results](guides/analytics.md)).
