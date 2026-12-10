# Part I — What it is and why

## Vision & purpose {#S1}

baseAgent is a framework for building **agent-based models (ABMs)** — simulations in which a population
of simple agents, each following local rules, produces collective behaviour no single agent was
programmed to create. It is designed around three commitments that usually trade off against each other,
and a single idea that lets them coexist.

**What an ABM is (if this is new).** Instead of writing equations for aggregates, you write the
behaviour of one *agent* — an object with some state and a rule it applies each time step (a `step()`).
You place many of them in an environment, run the clock, and study what *emerges*. Segregated
neighbourhoods, market prices near equilibrium, populations settling at a carrying capacity — these are
not coded directly; they arise from many local decisions. Emergence is the object of study (S4).

**The three commitments.**

- **Secure** — when an agent's behaviour is driven by an external, untrusted process (a large language
  model), the framework can *contain* it, so it cannot reach anything the modeler didn't grant.
- **Efficient** — ordinary agents are cheap; you can run very many of them.
- **Flexible** — the same framework spans a plain numeric agent and an LLM-driven one.

**The idea that reconciles them.** Treat the LLM as an **optional augmentation**, not the definition of
"agent." The base agent is an ordinary modeling object; giving it the capability to "ask a model" is one
extra grant that moves *that* agent — and only that agent — into a contained, assumed-untrusted mode.
Plain agents stay cheap; only the risky ones are confined; and both are described the same way.

**Why a modeler should care beyond security.** The organizing principle — **least authority**, meaning
an agent can act *only* through explicitly granted channels — is also good scientific hygiene. Every
influence in the model is *declared*; there are no hidden global couplings a result could secretly
depend on. That makes models easier to reason about and to reproduce. Full framing:
[Reference S1](../reference/part-i-what-it-is-and-why.md#S1).
