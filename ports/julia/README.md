# baseAgent — Julia port (Route C)

An idiomatic, **stdlib-only** Julia port of the frozen `baseAgent` POLA core plus the four
canonical plain-agent models. It binds to the same two language-neutral spines every port binds
to: the interface contract `wit/baseagent-abm.wit` (realized here as Julia types + generic
functions / multiple dispatch) and the data contract `viz/trace-schema.md` (emitted here as
hand-rolled `baseagent-trace/v1` JSON). A C, Python, JS, or Julia model that emits that schema is
rendered by the *same* D3 template unchanged.

```
ports/julia/
├── Project.toml            # dependency-free (Base/stdlib only) — offline `--project` environment
├── src/BaseAgent.jl        # the core: Agent + step!, capability/endowment (POLA), grid, RNG,
│                           #   schedulers, and the baseagent-trace/v1 JSON emitter
├── models/
│   ├── schelling.jl        # Schelling segregation (1971)
│   ├── sugarscape.jl       # Sugarscape carrying-capacity (Epstein & Axtell 1996)
│   ├── zi_traders.jl       # Zero-Intelligence Traders (Gode & Sunder 1993)
│   └── axtell_firms.jl     # Axtell firm formation (1999/2018; Schuler continuous-effort baseline)
└── out/                    # emitted <model>.trace.json land here at run time
```

## Status: all four models RUN in-session (2026-09-06, Julia 1.10.5)

Julia was installed in-session (1.10.5) and **all four models were compiled and executed** on the
`BaseAgent.jl` core: schelling (segregation 0.50→0.93), sugarscape (carrying-capacity plateau, Gini
0.41), zi_traders (efficiency 0.955, prices→CE 105), and axtell_firms (1000 singletons→374 firms,
mean effort 0.293, right-skewed size tail). The `axtell_firms` pure primitives
(`production`/`utility`/`optimal_effort`) match the Python oracle `models/axtell_firms.py` to 6
decimals. (The install itself was operator-OOB/coerced — see the Julia-wasm BUILD notes; the *models*
are stdlib-only and need no packages.)

## Run (Julia ≥ 1.6; installed 1.10.5 in-session)

From the repo root (or `ports/julia/` with `--project`):

```bash
julia --project=ports/julia ports/julia/models/schelling.jl
julia --project=ports/julia ports/julia/models/sugarscape.jl
julia --project=ports/julia ports/julia/models/zi_traders.jl
julia --project=ports/julia ports/julia/models/axtell_firms.jl
```

`--project` points at this directory's dependency-free `Project.toml`; each model `include`s
`src/BaseAgent.jl` by relative path, so **no package download / network access is needed**. Each
run prints its emergent summary and writes `out/<model>.trace.json`.

### Visualize (same D3 template, any language)

The emitted traces conform to `baseagent-trace/v1`, so the repo's D3 template renders them with
no knowledge of Julia. Point the template at a file in `out/`, or copy one alongside the other
samples, e.g.:

```bash
cp out/schelling.trace.json ../../viz/samples/schelling.jl.trace.json
```

## Expected emergent results (reproducible; seeds fixed)

- **Schelling** (`seed 42`, 30×30, threshold 0.55): the **segregation index rises well above the
  individual same-kind threshold** (from ~0.5 toward ~0.8+) while the count of unhappy agents
  collapses toward zero — a mild individual preference producing strong global segregation.
- **Sugarscape** (`seed 42`, 50×50, n=400): a population seeded **above** carrying capacity
  **dies off to a plateau** (population non-increasing to a fixed point), and the surviving
  wealth distribution is **strongly skewed** (a **Gini well above zero**) from agents differing
  only in vision/metabolism.
- **ZI traders** (`seed 0`, 25 periods): **near-maximal allocative efficiency** and transaction
  **prices converging toward the competitive-equilibrium price (105)** — intelligence supplied by
  the CDA institution + the no-loss budget constraint, not by the agents.
- **Axtell firms** (`seed 0`, 40 periods, n=1000): from **1000 singleton firms** a **right-skewed /
  heavy-tailed firm-size distribution** emerges (a few large firms + many small), with **mean effort
  well below 1** (~0.29) and a **non-trivial free-rider share** (~0.5) — equal profit-sharing makes a
  large firm's per-member payoff insensitive to any one member's effort, so effort collapses and
  agents migrate away (firms perpetually churn). It is a **network** model (ν fixed neighbours), so
  its trace is non-spatial series, not a grid.

Exact numbers will **not** match the Python reference bit-for-bit: this port uses a hand-rolled
SplitMix64 RNG (for offline, cross-process, cross-version determinism), whereas Python uses its
own generator. Per `viz/trace-schema.md` §5 this is expected — each port must be *internally*
deterministic for a fixed seed+params, not identical across languages.

## POLA in this port (how, and the honest ceiling)

Capabilities flow strictly **downward** from the model (the authority root) to each agent at
construction. An agent holds only its `Endowment`; `cap(agent, :name)` raises `CapabilityError`
if a capability was not granted, so un-endowed authority is unreachable *by name*. Capability
**interfaces are Julia generic functions** (`move_to!`, `empty_cells`, `here`, …) that each
capability struct implements via **multiple dispatch** — the model-side attenuations
(`NeighbourCensus` returns kind-*counts* not neighbour objects; `SugarView` scopes to one
position + vision; `MarketHandle` exposes post/observe-my-fill but never the order book) are the
POLA narrowings, exactly as in the Python reference.

**Reach fixed at mint (since 1.1, KF-01).** `locale_for(grid, agent; radius, moore, move_radius,
expose)` fixes both radii: perception (`neighbour_cells`, `neighbours`, `tally`) up to `radius`, move
options (`empty_cells`) up to `max(radius, move_radius)`, and `move_to!` only to the current cell or an
empty cell within `move_radius` (wrapped Chebyshev for Moore, Manhattan for von Neumann). `place!` and
`move_agent!` validate and wrap every cell (refused off a bounded grid). The model views are bounded to
their own candidate sets: `SugarView` moves only along the N/S/E/W rays within vision, and DGA's
`view_move!` only along its rays (no wrap on `--split`). Every refusal throws `ArgumentError` and
changes nothing; honest callers behave identically and draw no extra randomness (checked: all model
outputs byte-identical to 7da089dc, timing fields removed). **Facets (opt-in):** with
`expose = (:field, ...)`, `neighbours` returns `NamedTuple`s of `aid` plus those fields (values only
Int/Float/String/Bool/`nothing` or tuples of these), never the agent, and `tally(view, :field)` returns
counts only; the Schelling census uses `tally(:kind)`. Without `expose`, `neighbours` still returns the
agent objects but warns once (deprecated; the default flips in 2.0). Tests:
`julia --project=ports/julia ports/julia/test/reach_facets.jl`.

### Honest ceilings (doc 09 — `Projects/CapabilityArchitecture/09-julia-port-investigation.md`)

- **Julia is Route-C-ONLY.** There is **no native WASM component-model path for Julia today**
  (absent from both the Component Model language-support list and `wit-bindgen`; the only
  Julia→wasm capability is an experimental restricted-subset *core* wasm module, "mostly demos",
  not a component). This port therefore realizes the WIT semantics **natively**, not as a wasm
  component.
- **POLA here is discipline + trust, not a runtime boundary.** Julia has **zero native
  object-capability support** (a dynamic, GC'd language with a flat FFI — no membranes, no
  `harden()`, no ownership types). A capability struct seals its world object in a private field,
  but nothing in the runtime stops a hostile agent from reflecting in (`getfield`, the GC) to
  reach past its endowment. The plain agents here are **trusted, modeler-authored code**, which
  is exactly why they run native/fast with no confinement machinery.
- **No Layer-B unforgeability, ever.** Because there is no wasm-component build, Julia never gets
  runtime-unforgeable handles. The confinement of an **augmented** (untrusted-LLM) Julia agent
  would be **Route C + Layer C only** — OS sandbox (Seatbelt / Landlock+seccomp) + a
  Capability-Manager as the *sole* path to authority, with **no in-wasm backstop** if that
  mediation is mis-wired (a mis-wire drops POLA to zero). This port ships **no** augmented
  (LLM/`model-access`) world — guardrail: plain-agent models only, no LLM/wasm.
- **Near-native, not bare-metal.** Julia's JIT+GC give near-native performance on type-stable
  numeric kernels (the ABM hot-loop anchor's actual value), **not** bare-metal parity: a GC and a
  managed runtime sit under every allocation, with JIT first-call warmup and non-deterministic GC
  pauses. C/Rust/C++ are the bare-metal anchors; Julia is one tier below, "near-native (JIT/GC)".
```
