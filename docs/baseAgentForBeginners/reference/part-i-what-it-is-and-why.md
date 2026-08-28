# Part I — What it is and why

## Vision & purpose {#S1}

baseAgent is a **secure, efficient, flexible, POLA-enforcing agent-based-modeling (ABM) framework**.
Read that as four commitments, because each one shapes the design:

- **Agent-based modeling** — the thing you build is a population of *agents*: objects with state and a
  `step()` the model runs each tick. Schelling segregation, Sugarscape, zero-intelligence traders — the
  classic ABMs — are the target, and the framework reproduces their textbook results (Part II, S4).
- **POLA — the Principle of Least Authority** — every agent reaches the world **only through
  capabilities it was explicitly granted**. It holds **no ambient authority**: no global registry, no
  back-reference to the model, nothing it can reach "for free."
- **Efficient** — a *plain* agent is a cheap native object. ABMs run millions of agents; the framework
  must not tax the common case.
- **Secure** — when an agent is *not* trusted (it is driven by an LLM), the framework can wrap it in a
  real confinement boundary — without making every other agent pay for it.

### Why the LLM is an *augmentation*, not the base

The three goals — secure, efficient, flexible — **pull apart the moment "agent" means "LLM agent."**
If every agent had to carry a language model, an agentic harness, and a sandbox, the framework would be
slow (you cannot run millions of them), rigid (every model inherits the confinement machinery), and no
more secure for the 99% of agents that are ordinary numeric objects.

baseAgent resolves this by making the LLM (and any agentic harness) an **optional capability** an agent
may be *endowed* with — an **augmentation**, never the base:

- The **base `Agent`** is a plain OOP ABM object — the same mental model as NetLogo, MASON, MESA,
  Repast, or Agents.jl.
- An **augmented agent is the *same base class*** whose endowment additionally includes a `model`
  capability ("ask the model"). Adding that one capability is what pulls the agent into the
  assumed-adversarial, confined tier — and nothing else changes.

```mermaid
flowchart LR
  Base["Base Agent<br/>(plain OOP object:<br/>state + step)"] -->|endow with<br/>locale / rng / market| Plain["Plain agent<br/>— trusted, native, fast"]
  Base -->|endow ALSO with<br/>model-access| Aug["Augmented agent<br/>— assumed adversarial,<br/>confined tier"]
  Plain -.same class.- Aug
```

This is the whole thesis in one line: **the augmentation changes the endowment, not the class.** Plain
agents stay cheap; only augmented agents carry a boundary; and both are described by the same
capability model — which is what keeps the framework simultaneously efficient and secure.

**Sources.** `Projects/CapabilityArchitecture/01-agent-model-and-capability-augmentation.md` §1–2;
`baseagent/README.md`; `.claude/CLAUDE.md`. *(Status: ✅ — the plain tier and the augmentation seam are
implemented and tested; see S2–S3, S6.)*
