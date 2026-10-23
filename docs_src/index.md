# baseAgent

**A POLA-enforcing agent-based-modelling framework.** Every agent is first an ordinary object-oriented ABM agent, with
state and a `step()` the model schedules, as in NetLogo, MASON, Mesa, Repast and Agents.jl. What it can reach is
exactly its **endowment**: the capabilities the model granted it at construction. There is no global registry and no
back-reference to the model.

An LLM is not a special kind of agent. It is **one more capability** (`model`) that a model may grant to some agents
and not others. Agents without it run natively, with no LLM or confinement cost. Agents with it reach the model only
through a mediated, budgeted, revocable handle.

<div class="grid cards" markdown>

- **[Get started](getting-started.md)**: install from a checkout, run a first model, then the [tutorial](tutorial.md).
- **[Architecture](architecture.md)**: the pieces, one step of a run, and where each rule is enforced.
- **[Concepts](concepts.md)**: agents, endowments, the model as authority root, schedulers, space.
- **[The augmented tier](augmented-tier.md)**: giving an agent an LLM capability, and what mediates it.
- **[Security model](security-model.md)**: what least authority protects against, which layer enforces it, and what
  it does not cover.
- **[Models](models/index.md)**: the six reference models, what each agent is granted, and how to run them.
- **[Guides](guides/index.md)**: writing a model, designing capabilities, adding an LLM, reproducibility, porting,
  visualizing.
- **[Reference](api-reference/index.md)**: every public name, the command-line checks, the trace format, the WIT
  interface and a glossary.
- **[API explorer](interactive-explorer.md)**: search the API, inspect endowments, and run five models in your browser.
- **[Stability](stability.md)**: what is public, what is not, and the version policy; and the
  [known limitations](known-limitations.md).

</div>

## Three properties, and where each comes from

| Property | Mechanism | Where it is enforced |
|---|---|---|
| **Least authority** | An agent's authority is the closure of its endowment; `cap(name)` raises `CapabilityError` for anything not granted. | Python: by construction of the object graph, *discipline plus trust*. Endo.js: closure capture; under SES `lockdown()`, a runtime boundary. |
| **Efficiency** | Plain agents hold no LLM capability, so nothing mediates them. | The scheduler is capability-blind: one scheduler runs plain and augmented agents alike. |
| **Confused-deputy safety** | An augmented agent holds a `ModelAccess` handle bound to its own id and budget, never the backend. | `augment.CapabilityManager`, the single mediation site. The unforgeable boundary is the operator's OS/WASM confinement layer. |

The honest ceiling is stated wherever it applies: in Python, POLA is discipline plus trust, not a runtime boundary
(see [Stability → Honest ceiling](stability.md)).

## Status

The repository is **private**, and the package is never published to PyPI. These pages are prepared for when the
repository is made public. Until then, links to source files on GitHub only work for collaborators.
