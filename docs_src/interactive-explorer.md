# Interactive Web App & API Explorer

[Open the unified landing app :material-arrow-right:](index.md){ .md-button .md-button--primary }
[Open the classic explorer](explorer/index.html){ .md-button }

The site root (`/`, authored in `docs_src/landing/`) subsumes both the `baseAgent` API entry and the interactive explorer into one zero-external-request browser application with dark/light themes, a `⌘K` / `/` command palette, and inline glossary tooltips. The standalone classic explorer remains preserved at `explorer/index.html`. Both run entirely in your browser: nothing is sent to a server.

The unified app organizes everything into six hash-routed views (`#/overview`, `#/why`, `#/models`, `#/endowments`, `#/api`, `#/manuscripts`), with shared live simulation state between the Overview hero stage and the full Models Lab.

The classic explorer has six views (API browser, Endowments, Models, Manuscripts, Message Bus and Why baseAgent),
and each opens with a four-row strip (Question, What runs, How to read it, Try next).

## What runs

Every view that runs anything runs the real Endo.js port, not a re-implementation. The site ships a byte-identical
copy of `ports/endojs/` (the core, five models, their `genetics.mjs` helper and the `engines.mjs` adapter), and a test fails if the copy is stale.
The page only draws what a model reports through its public accessors.

The page loads SES first and calls `lockdown()`, as the viz app does, so every capability a model mints is
`harden()`ed (frozen). The topbar status indicator (`SES // LOCKED`) confirms whether lockdown succeeded; if SES fails
to load, the indicator switches to `UNHARDENED` and the page runs unhardened.

## API browser

Every public name, searchable and filterable by package and kind, with its signature, docstring and source. It reads
`explorer/api.json`, which the generator that writes the [API reference](api-reference/index.md) also writes. The
index lists exactly the names the [stability policy](stability.md) makes public. Nothing runs in this view.

## Endowments

This view answers one question: what can an agent reach, and what happens when it reaches for something it was not
given? You choose the agent in one of two ways.

- **A sandbox agent.** The page builds an agent `a1` and grants it any of `rng`, `locale` (scoped `LocaleView` with
  `expose: ['kind']`, plus an optional raw 1.0.1 `LocaleView` toggle to test the 1.1+ refusal when paired with an
  augmentation), and `model`. Reaching for a name that was not granted throws `CapabilityError`, with the message the
  core produces. `endowment.augmented({model})` returns a new, larger endowment and leaves the original unchanged, and
  `peek()` proves that the private capability map is closure-captured and frozen under SES. The `model` handle is a
  stand-in the page makes, and is labelled so: the Endo.js port has no `CapabilityManager`.
- **An agent from a model.** The view loads a real agent from the active run in the Models view by agent ID (the tabs
  share one live run, so switching tabs keeps the model): its capabilities, and what each read-only method returns now.
  Only methods on a fixed read-only list are called (for example a census's counts, a market's best bid), and the
  agent's `rng` is never called, so looking never changes the run. Augmenting is offered only on sandbox agents.

So the Endowments view interacts with the active model by reading only (looking never changes a run, and the sandbox
agent is never placed in one). The inspector in the Models view links directly here (`Open in Endowments →`) with the
selected agent already loaded. *(The preserved Classic Explorer at `explorer/index.html` also offers a model selector
inside its Endowments tab.)*

## Models

Choose a model from the menu (or the Overview hero stage); **Copy link to run** encodes the active model and current
settings into a shareable `#/models/<id>?...` URL that hydrates the same configuration on load.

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
- **the world / monitor**: spatial dot worlds for Schelling, Sugarscape, and Sugarscape DGA (click an agent, or move
  with the arrow keys and press Enter, to inspect it); a dual SVG market monitor for ZI traders (transaction prices vs.
  competitive equilibrium $p^*$ and induced supply/demand step schedules); and a dual firm monitor for Axtell firms
  (rank-size distribution curve and top-10 headcount bars);
- **the agent inspector**: the agent's state, its endowment with each read-only method's current value, and its
  reach for the grid refused, as an agent's own code would see it;
- **the series**: live sparklines per measure and an accessible `<details>` data table twin (`Show series as accessible
  data table`).

The [CDA market](models/cda-market.md) has no view here. Its v15 version has an Endo.js port (`ports/endojs/cda_v15/`),
but the explorer does not run it yet.

## Manuscripts

Lists every research manuscript registered in `docs_src/manuscripts/manifest.json` (exposed via `explorer/api.json`),
with links to open each paper's interactive HTML reader, compiled PDF, and LaTeX source where available. Direct links
of the form `explorer/index.html#/manuscripts/<slug>` highlight and scroll to a specific manuscript. Nothing runs in
this view.

## Message Bus

A reference view of the host-side `agentteams-coord` Maildir bus that collaborating repositories use to exchange
structured handoffs: its transport cryptography, its write-policy guards and the five stages of a message's life.
Nothing runs in this view: the browser does no bus I/O.

## Why baseAgent

An interactive, audited catalog of all 42 baseAgent features across 8 architectural domains, paired with a failure-mode
diagnostic (`FM-1`–`FM-5` → positioning clusters `C-1`–`C-5`) and an honest-ceiling table of known limits (`R-1`–`R-9`). Filter
features by domain, cluster, search term, and canonical stability tier (`Public / SemVer`, `Experimental`,
`Outside SemVer`, `Internal / Not covered`, `Repository / Operator`), and jump directly into the corresponding symbols
in the API browser, the Endowments lab, the live Models view, or the Message Bus view. Nothing runs in this view.

!!! info "Limits"
    The explorer runs only the Endo.js port. The Python reference is documented in the API browser but not executed,
    and the ports use their own random generators, so these runs match the Endo.js port's own runs, not Python's bit
    for bit. A test steps each model in the browser and in Node and checks the two agree. For the other ports,
    use the viz app (`viz/`; see [Visualizing](guides/visualizing.md)), which runs models but does not open trace
    files. To replay a saved trace, use the trace replay in `analytics/` (see [Analysing results](guides/analytics.md)).
