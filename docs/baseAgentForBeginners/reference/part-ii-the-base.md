# Part II — The base

## The base agent {#S2}

An `Agent` in baseAgent is deliberately unremarkable as an object: an **identity**, an **endowment**,
and a **`step()`** the scheduler calls each tick. What makes it a *capability* agent is what it is
*missing* — any way to reach the world except through its endowment.

From [`baseagent/agent.py`](../../../baseagent/agent.py):

```python
class Agent:
    __slots__ = ("aid", "endowment")

    def cap(self, name: str) -> object:
        """Fetch a granted capability by name (raises CapabilityError if not endowed)."""
        return self.endowment.get(name)

    def step(self) -> None:
        raise NotImplementedError(...)   # subclasses implement one activation
```

Three properties fall out of this shape, and they are the base of everything security-related later:

1. **Authority is by-name and grant-only.** An agent obtains authority *only* via `self.cap(name)`,
   which **raises `CapabilityError` if that name was never endowed** — a capability the agent was not
   granted is *unreachable by name*, not merely "denied." There is no global and, critically, **no
   `self.model` back-reference**: the agent cannot climb from itself back to the world.
2. **The scheduler is capability-blind.** `RandomActivation` / `SimultaneousActivation`
   ([`scheduler.py`](../../../baseagent/scheduler.py)) decide *when* each agent acts; they grant
   *nothing*. Ordering and authority are separate concerns.
3. **The space is model-owned.** A grid ([`space.py`](../../../baseagent/space.py)) belongs to the
   model; it reaches an agent only as a **scoped `LocaleView`** — the agent sees its neighbourhood, not
   the whole grid.

The `Model` drives it all ([`model.py`](../../../baseagent/model.py)): `run(n)` advances `n` ticks,
each tick calling `scheduler.step(agents, rng)` then recording metrics. The agent is the object; the
model is the world.

## Capabilities & endowment {#S3}

A **capability** is a scoped, attenuated, **unforgeable** handle to one sliver of authority. An
**endowment** is the set of capabilities a `Model` grants an agent at construction. This is the POLA
heart of the framework, and Python makes it concrete in
[`baseagent/capability.py`](../../../baseagent/capability.py):

```python
class Endowment:
    def get(self, name):            # raises CapabilityError on an un-endowed name
        ...
    def augmented(self, **more):    # the augmentation seam: a NEW endowment = self + more
        ...                         # monotonic — never mutates, never removes authority
```

Four things are true of every capability, and they are what "least authority" *means* in practice:

- **Scoped** — it names one authority (a neighbourhood view, a private RNG stream, a market handle),
  not "the world."
- **Attenuated** — it exposes only the operations it should. The census capability returns `(same,
  other)` *counts*, never the neighbour objects; the market capability posts orders and reads best
  quotes, never the order book or other traders' private values.
- **Unforgeable** — you get one because the `Model` **minted** it and handed it down; an agent cannot
  fabricate authority it was not given.
- **Delegable by handing the handle** — passing a capability to another holder *is* delegation, and it
  is confused-deputy-safe: you pass the handle, not the underlying object.

### Capabilities flow *down* from the authority root

```mermaid
flowchart TD
  M["Model — the authority root<br/>(owns grid / market / RNG)"]
  M -->|mints + endows| E1["Agent A endowment<br/>{census, rng, market}"]
  M -->|mints + endows| E2["Agent B endowment<br/>{census, rng, market, model}"]
  E1 --> A1["Agent A · step()<br/>reaches ONLY these"]
  E2 --> A2["Agent B (augmented) · step()<br/>+ ask-the-model"]
  A1 -.x cannot reach.-> M
  A2 -.x cannot reach backend.-> M
```

The `Model` is the **authority root**: it owns the world and **mints each agent's scoped
capabilities** (`endow(**caps)`, `rng_substream(key)` in `model.py`). Authority flows **down** — from
the model to the agents — never sideways between agents and never ambiently.

### The augmentation seam

`Endowment.augmented(**more)` returns a **new** endowment equal to the old one plus more capabilities —
a **monotonic grant that never mutates the original and never removes authority**. This *is* the
augmentation of S1: "ask the model" (`model-access`) is just one more capability. A plain agent's
endowment lacks it; an augmented agent's endowment includes it; the class is identical. The security
consequences of holding that one capability are Part III's subject (S6.6).

**Honest ceiling (stated in the source itself).** In *Python*, this POLA is **discipline + trust, not
a runtime boundary** — a hostile or buggy agent could reach past its endowment via reflection (`gc`,
`__closure__`, module globals). The framework does not claim to catch that: **plain agents are trusted,
modeler-authored code**, which is exactly why the *augmented* (untrusted-LLM) tier gets a real runtime
boundary and plain agents do not (S6). The strength of "no ambient authority" depends on the tier
enforcing it — a theme that runs through all of Part III.

## Three canonical models {#S4}

> Corrected 2026-10-28: baseAgent now ships six models (Schelling segregation, Sugarscape, Sugarscape
> with exchange (DGA), zero-intelligence traders, the CDA market and Axtell firms). This section covers
> the original three (Schelling, Sugarscape, ZI traders); the site's [Models page](../../../docs_src/models/index.md) is authoritative.

Three classic ABMs are built on the core. They exist to show two things at once: that the capability
structure is **expressive enough** to write real models, and that their results are **consistent with the
textbook results at seed 42** — each reproduces its textbook emergent result.

| Model | Mechanism | Emergent result | POLA endowment |
|---|---|---|---|
| **Schelling** | two kinds on a grid; an agent is content while its same-kind neighbour fraction ≥ a tolerance threshold; unhappy agents relocate | even a *mild* preference drives global segregation — mean same-kind fraction **~0.50 → ~0.91** | a `census` (counts, not neighbours) + empty-cell view + move |
| **Sugarscape (G+M)** | agents harvest sugar, pay a metabolism, and die if starved; sugar regrows | population falls to the landscape's **carrying capacity** (seed 42: 400 → 235); wealth **Gini ~0.36** | a scoped sugar-view + move |
| **Zero-intelligence traders** (Gode–Sunder ZI-C) | agents post *random, budget-bounded* bids/asks | prices converge to the **competitive equilibrium (~105)** at high allocative efficiency (~0.95) | a market handle: post + best-quote, never the book |

The lesson of ZI-traders is worth stating: near-optimal market prices emerge from agents with **no
intelligence at all** — the structure (budget-bounded bids at the enforcement site), not agent
cleverness, produces the result. That is a preview of the whole architecture's stance: put the
guarantees in the *structure*, not in the agent.

Each model uses a **POLA endowment** — a census / sugar-view / market-handle plus a private RNG stream
— **never the whole world**. Together they are validated in-session by the test suite: **46 `pytest`
tests, all passing** (core + the three models + the augmentation and caveat layers; run 2026-08-28).

> Note for maintainers: the verified figure is **46** (a stale "21 passed", predating the `augment/`
> suites, was corrected across `baseagent/README.md`, `ports/README.md`, and doc 15 this session).

## One framework, many languages {#S5}

baseAgent is not one program — it is one *contract* realized in several languages. Two
**language-neutral contracts** are what make the ports one framework rather than lookalikes:

- **The interface spine — [`wit/baseagent-abm.wit`](../../../wit/baseagent-abm.wit).** A WIT (WebAssembly
  Interface Types) description of the base agent's `step` and five interfaces: the à-la-carte
  capabilities (`locale`, `rng`, `market`, `firm`) and the `model-access` augmentation. It declares
  three **worlds**: `plain-agent` (imports only the non-adversarial capabilities), `firm-agent` (the
  Axtell firms world: `firm` + `rng`, no `model-access`) and `augmented-agent` (adds `model-access`). The
  plain-vs-augmented split of S1 is written directly into the type surface.
- **The data spine — [`viz/trace-schema.md`](../../../viz/trace-schema.md).** Every port emits the same
  `baseagent-trace/v1` trace, so the single D3 viewer renders any of them **unchanged** — proven with
  9 traces (3 models × {Python, C, Endo.js}).

### The ports and their roles

| Port | Role | POLA property |
|---|---|---|
| **Python** (`baseagent/`) | the **runnable reference & test oracle** | discipline (honest ceiling: not a runtime boundary) |
| **C** (`ports/c/`) | the **efficiency anchor + the C-ABI/FFI seam** | opaque handles; forgeable → OS/compiler backstop |
| **Endo.js** (`ports/endojs/`) | the **confined / augmented anchor** (SES) | hardened closures — the strongest in-realm ocap |
| **Rust** (`ports/rust/`) | systems port | endowment = owned fields; POLA at compile time |
| **C++** (`ports/cpp/`) | systems port | RAII handles; memory-unsafe → Route-C ceiling |
| **Julia** (`ports/julia/`) | numeric-hot-loop port | discipline + trust (Route-C only) |

The pattern to carry into Part III: **the same contract, at different strengths.** A capability is a
hardened SES closure in Endo.js, an owned field in Rust, an opaque handle in C, and a wasm resource
across the ABI in a component — but it is always the *same* `locale` / `rng` / `market` /
`model-access` surface. That is what lets one viewer, one trace format, and one mental model span six
languages and four security tiers.

**Sources.** `baseagent/agent.py`, `scheduler.py`, `space.py`, `capability.py`, `model.py`;
`baseagent/README.md`; `tests/` (46 tests); `wit/baseagent-abm.wit`; `viz/trace-schema.md`;
`ports/README.md`; doc 01 §2–4; doc 08. *(Status: ✅ throughout.)*
