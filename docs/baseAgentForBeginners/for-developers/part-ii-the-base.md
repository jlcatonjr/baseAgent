# Part II — The base

## The base agent {#S2}

The whole API surface of an agent is three things — see
[`baseagent/agent.py`](../../../baseagent/agent.py):

```python
class Agent:
    __slots__ = ("aid", "endowment")
    def cap(self, name):      # -> the granted capability, or raises CapabilityError
        return self.endowment.get(name)
    def step(self):           # you override this: one activation per tick
        ...
```

What you **can't** do is the point:

- `self.cap("grid")` **raises `CapabilityError`** if the model never granted `"grid"` — un-granted
  authority is unreachable *by name*, not merely denied.
- There is **no `self.model`** back-reference. An agent can't climb back to the world.
- The **scheduler grants nothing** (`RandomActivation` / `SimultaneousActivation` in
  [`scheduler.py`](../../../baseagent/scheduler.py)); it only orders activations.

The `Model` runs the loop: `model.run(n)` → each tick `scheduler.step(agents, rng)` then metric
collection ([`model.py`](../../../baseagent/model.py)).

## Capabilities & endowment {#S3}

A **capability** is a scoped, unforgeable handle to one sliver of authority. An **endowment** is the set
a `Model` grants an agent at construction ([`capability.py`](../../../baseagent/capability.py)):

```python
endowment = model.endow(
    census = NeighbourCensus(view),      # returns (same, other) counts — NOT the neighbours
    rng    = model.rng_substream(aid),   # a private, reproducible RNG
    market = MarketHandle(book),         # post orders + best quotes — NOT the book
)
agent = SchellingAgent(aid, endowment)
```

Design rules you'll follow when writing capabilities:

- **Scope + attenuate.** Expose the *minimum*. `census` hands back counts, never neighbour objects;
  `market` posts orders, never the order book. Least authority is a property of the *handle you design*.
- **Mint in the model, hand down.** The `Model` is the authority root; capabilities flow **down** to
  agents, never sideways. `model.endow(**caps)` and `model.rng_substream(key)` are the tools.
- **Augment monotonically.** `endowment.augmented(model=ModelAccess(...))` returns a **new** endowment =
  old + more; it never mutates or removes. That's the LLM seam (S6.6).

**Honest ceiling (from the source):** in Python this POLA is **discipline, not a runtime boundary** —
`gc`/`__closure__` can pierce it. Plain agents are *trusted* code, so that's acceptable; the untrusted
(LLM) tier gets the real boundary (S6). Full detail:
[Reference S3](../reference/part-ii-the-base.md#S3).

## Three canonical models {#S4}

> Corrected 2026-10-28: baseAgent now ships six models (Schelling segregation, Sugarscape, Sugarscape
> with exchange (DGA), zero-intelligence traders, the CDA market and Axtell firms). This section covers
> the original three (Schelling, Sugarscape, ZI traders); the site's [Models page](../../../docs_src/models/index.md) is authoritative.

Read these as worked examples of endowment design — each is a POLA endowment reproducing a textbook
result:

| Model | Endowment (what the agent holds) | Result |
|---|---|---|
| **Schelling** | census (counts) + empty-cells + move | segregation ~0.50 → ~0.91 |
| **Sugarscape** | scoped sugar-view + move | population → carrying capacity (400 → 235); Gini ~0.36 |
| **ZI traders** | market handle (post + best-quote) | price → CE ~105; efficiency ~0.95 |

`pytest tests/` runs all of it — **46 tests, ~2s** (core + models + the augmentation/caveat layers).
More: [Reference S4](../reference/part-ii-the-base.md#S4).

## One framework, many languages {#S5}

Two contracts make the ports one framework:

- **`wit/baseagent-abm.wit`** — the interface: `step`, five interfaces (capabilities
  `locale`/`rng`/`market`/`firm`, plus `model-access`), and three **worlds** — `plain-agent`,
  `firm-agent` (Axtell firms) and `augmented-agent`.
- **`viz/trace-schema.md`** — the `baseagent-trace/v1` data format every port emits, so one D3 viewer
  renders any of them.

Ports: **Python** (reference/oracle), **C** (efficiency + C-ABI seam), **Endo.js** (confined anchor,
SES), **Rust**, **C++**, **Julia**. The same capability is a hardened SES closure, an owned Rust field,
an opaque C handle, or a wasm resource — always the same interface. That's why the next part's tiers are
*choices over one contract*, not different frameworks. More:
[Reference S5](../reference/part-ii-the-base.md#S5).
