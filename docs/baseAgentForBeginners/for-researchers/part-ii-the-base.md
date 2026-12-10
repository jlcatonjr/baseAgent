# Part II — The base

## The base agent {#S2}

An agent here is the familiar ABM object: it has **state**, and it has a **`step()`** — the rule it
applies each tick. A **scheduler** decides the order in which agents act each time step (all at once, or
one-by-one in random order); a **model** owns the environment and runs the clock.

The one unusual feature is what an agent *cannot* do. It has **no back-reference to the model** and **no
access to any global state**. It can reach the world only through the specific channels it was handed —
its *endowment* (S3). Methodologically, this means: if an agent influences or is influenced by something,
that channel is **explicit in the model's construction**, never implicit. There are no hidden couplings.
Implementation detail: [Reference S2](../reference/part-ii-the-base.md#S2).

## Capabilities & endowment {#S3}

This is the object-capability idea, in modeling terms. A **capability** is a narrow, tamper-proof
*permission-plus-mechanism*: a single channel through which an agent can do exactly one kind of thing.
An agent's **endowment** is the bundle of capabilities the model gave it — and that bundle is the
agent's entire reachable world.

Two properties matter, and both are worth an example:

- **Scoped** — a capability names *one* authority, not "everything." A Schelling agent gets a
  *neighbourhood view*, not the whole grid.
- **Attenuated** — a capability exposes only the minimum. The neighbourhood view answers "how many of my
  neighbours are like me?" as **counts** — it never hands the agent the neighbours themselves. A market
  capability lets a trader *post an order* and *see the best quote*, but never the full order book or
  other traders' private valuations.

```mermaid
flowchart TD
  M["The model<br/>(owns the environment)"] -->|grants a narrow channel| C["census capability<br/>answers: (same, other) counts"]
  C --> A["agent · step()<br/>decides from counts alone"]
  A -.cannot see.-> N["the actual neighbours<br/>or the whole grid"]
```

Why this is a *scientific* virtue, not just a security one: attenuation forces you to state exactly what
information an agent's decision depends on. A Schelling agent that can only see same/other counts
**cannot** accidentally depend on a neighbour's identity or a global variable — so the emergent result
is attributable to the mechanism you declared, and nothing else. The **model is the authority root**: it
mints these channels and hands them down; agents never create authority or pass it sideways ambiently.
Adding the "ask a model" channel to an endowment is the LLM *augmentation* (S6.6). Detail:
[Reference S3](../reference/part-ii-the-base.md#S3).

## Three canonical models {#S4}

> Corrected 2026-10-28: baseAgent now ships six models (Schelling segregation, Sugarscape, Sugarscape
> with exchange (DGA), zero-intelligence traders, the CDA market and Axtell firms). This section covers
> the original three (Schelling, Sugarscape, ZI traders); the site's [Models page](../../../docs_src/models/index.md) is authoritative.

These are the evidence that the capability discipline **reproduces textbook science** — each is a
classic result, produced by agents endowed only with narrow channels.

### Schelling segregation
Two kinds of agents share a grid. An agent is content while the fraction of its neighbours that are the
same kind is at least a **tolerance threshold**; if not, it relocates. The famous finding: even a *mild*
same-kind preference (a threshold well below "a majority") produces **strong global segregation** — mean
same-kind-neighbour fraction climbs from ~0.50 to **~0.91**. Segregation is emergent, not desired by any
agent. Its endowment: the census (counts), a view of nearby empty cells, and the ability to move.

### Sugarscape (rules Growback + Metabolism)
Agents live on a landscape of regenerating "sugar," harvest it, pay a metabolic cost each tick, and die
if they run out. The population falls to the landscape's **carrying capacity**, and wealth inequality
(the **Gini coefficient ~0.36**) emerges from identical rules plus positional luck. Its endowment: a
scoped view of nearby sugar, and movement.

### Zero-intelligence traders (Gode–Sunder ZI-C)
Traders post **random** bids and asks, constrained only by their budget (a buyer never bids above its
value; a seller never asks below its cost). With no strategy at all, prices converge to the
**competitive equilibrium (~105)** at high allocative efficiency (~0.95). The lesson is the architecture's
thesis in miniature: **the guarantee comes from the *structure* (the budget constraint at the
enforcement point), not from agent intelligence.** Its endowment: a market channel to post and observe
best quotes — never the book.

All three are validated in the reference implementation's test suite (**46 tests, passing**). Detail:
[Reference S4](../reference/part-ii-the-base.md#S4).

## One framework, many languages {#S5}

The same model can be written in several languages because baseAgent fixes two **language-neutral
contracts**: an *interface* contract (what an agent and its capabilities look like) and a *data* contract
(the trace every run emits, so one viewer renders results from any language). A capability takes a
different concrete form in each language — a hardened object in JavaScript, an owned value in Rust, an
opaque handle in C — but it is always the same channel. For a researcher this means results are portable
and comparable across implementations. Detail: [Reference S5](../reference/part-ii-the-base.md#S5).
