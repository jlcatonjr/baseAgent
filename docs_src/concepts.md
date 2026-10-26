# Concepts

baseAgent has five core ideas. Each maps to one or two public names in [`baseagent`](api-reference/baseagent.md), and
each has a counterpart in the Endo.js port (`ports/endojs/core/`).

## Agent

[`Agent`](api-reference/baseagent.md#agent) is a standard ABM object: an identity (`aid`), state the subclass adds, and
`step()`, which the scheduler calls once per tick. It reaches the world only through `self.cap(name)`. There is no
`self.model`.

An LLM-augmented agent is the **same class**. Its endowment holds one more capability; the class does not change.

## Endowment and capabilities

An [`Endowment`](api-reference/baseagent.md#endowment) is the immutable set of named capabilities an agent is granted at
construction. Three rules follow from its definition:

- **POLA by name.** `get(name)` on a name that was not granted raises
  [`CapabilityError`](api-reference/baseagent.md#capabilityerror). The capability is unreachable, not merely denied.
- **No mutation after the grant.** The endowment copies what it is given, so the granter cannot change it later.
- **Augmentation only adds.** `augmented(**more)` returns a *new* endowment with the extra capabilities; the original
  is unchanged. A name the endowment already holds is refused with `ValueError` (since 1.1). To swap a capability, for
  example for an attenuated handle, the authority root calls `replaced(**caps)`, which accepts only names already
  held.

A [`Capability`](api-reference/baseagent.md#capability) is a handle that exposes a narrow authority through its
methods: a neighbourhood view, an RNG stream, a market handle. Passing a capability to another holder is delegation:
you hand over the handle, never the object behind it.

## The model is the authority root

[`Model`](api-reference/baseagent.md#model) owns the population, the scheduler, the RNG and any shared world (a grid, a
market). It constructs each agent and calls `endow(...)` to grant it exactly what it needs. Capabilities flow **down**,
from the model to the agents, never sideways or ambiently.

- `rng_substream(key)` mints a private, reproducible [`RNGStream`](api-reference/baseagent.md#rngstream) per agent. It
  is seeded from the string `f"{seed}\x00{key!r}"`, so for a key with a stable `repr` (a `str` or an `int`) the
  substream is identical across processes.
- `collect(name, fn)` registers a per-tick metric; `data(name)` returns its series.
- `run(n)` records a tick-0 baseline and then advances `n` ticks.

## Schedulers

A [`Scheduler`](api-reference/baseagent.md#scheduler) decides the order in which agents act. It is **capability-blind**:
it treats a plain agent and an augmented agent identically, as objects with `step()`. So one model can mix both.

| Scheduler | Regime |
|---|---|
| [`RandomActivation`](api-reference/baseagent.md#randomactivation) | every agent once per tick, in a fresh random order (Mesa's default) |
| [`SimultaneousActivation`](api-reference/baseagent.md#simultaneousactivation) | every agent `step()`s into a staged buffer, then every agent `advance()`s |

## Space

A [`Grid`](api-reference/baseagent.md#grid) belongs to the model and is never handed to an agent. An agent gets a
[`LocaleView`](api-reference/baseagent.md#localeview) bound to its own position, with its reach fixed when the model
mints it (since 1.1):

```python
locale = grid.locale_for(agent, radius=1, move_radius=6)   # see 1 cell around, move up to 6 cells
```

| Method | Reach |
|---|---|
| `neighbour_cells()`, `neighbours()`, `tally(name)`, `occupant(cell)` | up to `radius` |
| `empty_cells()` | up to `max(radius, move_radius)`: it says which cells are *empty* that far, not who occupies the others |
| `move_to(cell)` | the current cell, or an empty cell within `move_radius` (distance wraps on a torus) |

Anything beyond raises `ValueError`, as does a malformed cell or one off a bounded grid. `move_radius` defaults to
`radius`; `move_radius=0` grants perception without movement.

### What the agent learns about its neighbours

A view minted with `expose` (since 1.1) never hands out neighbour objects:

```python
locale = grid.locale_for(agent, radius=1, move_radius=6, expose=("kind",))
locale.neighbours()        # [Neighbour(aid=7, kind=1), ...]: read-only, no reference to the agent
locale.tally("kind")       # {0: 3, 1: 5}: counts only
```

A `Neighbour` facet carries the neighbour's `aid` and the attributes the model chose to expose, copied when
`neighbours()` is called. Only immutable plain values pass (numbers, strings, booleans, `None`, tuples of these); a
capability, a mutable object or a property is refused, so nothing of a neighbour's authority reaches the agent.
`expose` is fixed by the model when it mints the view, never by the agent.

!!! warning "The object default is deprecated"
    A view minted *without* `expose` still returns the neighbouring agent **objects**, whose `endowment` is a public
    attribute, so its holder could reach their capabilities. In 1.1 that path emits a `DeprecationWarning`, and an
    `Endowment` refuses it outright when it also holds an `Augmentation` such as an LLM handle. In 2.0, facets become
    the default.

The other language ports enforce the same reach: C, C++, Rust and Julia check every move in their own idiom, and the
WebAssembly hosts check every request a guest makes; see `ports/README.md`.

The Endo.js Schelling model grants a *census* that answers with same-kind and other-kind **counts**, nearby empty
cells, the same-kind share at a candidate cell, and a move. Neighbour objects never reach the agent, and its moves are
bounded by the locale it wraps. You can inspect that endowment in the [explorer](explorer/index.html#/models/schelling).

## The honest ceiling

In Python, POLA is **discipline plus trust, not a runtime boundary**. An agent reaches only its endowment by
construction of the object graph, but Python cannot stop code that chooses to reach around it, for example through
`gc` or a closure's cells. That is acceptable for plain agents, which are trusted code written by the modeller.

The runtime boundary belongs to the augmented tier: an SES compartment (Endo.js), a WebAssembly component, or the
operator's OS confinement layer. In the Endo.js port a capability's private state lives in a closure, which no
reflection can reach; the whole-realm guarantee needs SES `lockdown()`. See [Ports](ports.md).
