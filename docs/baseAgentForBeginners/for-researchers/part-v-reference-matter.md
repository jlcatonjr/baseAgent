# Part V — Reference matter

## Glossary {#S10}

Concept-first definitions for readers new to ABM and to object-capabilities.

**Modeling terms**
- **Agent-based model (ABM)** — a model built from many interacting agents, each following local rules;
  the aggregate behaviour is studied rather than assumed.
- **Agent** — the unit: some state plus a `step()` rule applied each tick.
- **Step / tick** — one advance of the simulation clock; every scheduled agent acts once per tick.
- **Scheduler** — decides the order agents act (all at once, or one-by-one in random order).
- **Emergence** — collective behaviour (segregation, equilibrium prices, a carrying capacity) that no
  single agent was programmed to produce.
- **Carrying capacity** — the population level an environment can sustain; an emergent equilibrium in
  Sugarscape.
- **Competitive equilibrium** — the price that clears a market; ZI traders converge to it without
  strategy.
- **Gini coefficient** — a 0–1 measure of inequality; emerges in Sugarscape (~0.37).

**Security terms**
- **POLA (Principle of Least Authority)** — give each agent exactly the authority it needs, no more.
- **Object-capability (ocap)** — authority *is* a reference: you can act only through channels you were
  handed, and you share authority by handing the channel on.
- **Capability** — one narrow, tamper-proof channel (a neighbourhood view, a market channel, "ask a
  model").
- **Endowment** — the bundle of capabilities a model grants an agent; its entire reachable world.
- **Attenuation** — narrowing a channel to expose only the minimum (counts, not neighbours). Can be
  narrowed further, never widened.
- **Authority root** — the model; it creates and hands down every channel.
- **Ambient authority** — power available implicitly (globals, back-references). baseAgent has none —
  every influence is declared.
- **Augmentation** — adding the "ask a model" channel to an agent; makes it an (untrusted) LLM agent.
- **Mediation** — routing every use of an untrusted channel through a trusted checkpoint that verifies
  before trusting.
- **Confinement** — preventing code from reaching authority it wasn't granted; strength depends on the
  layer (discipline → SES → WASM sandbox).
- **SES** — "hardened" JavaScript that makes capabilities tamper-proof within one program, nearly for
  free.
- **WASM sandbox** — a virtual machine that runs an agent in a sealed room with no ambient access to the
  host.

## Sources & further reading {#S11}

The claims here are grounded in the framework's design documents and its runnable reference. The
complete, sourced account — with the exact files and the measured numbers — is the
[Reference edition](../reference/); the design documents live in
`Projects/CapabilityArchitecture/` (notably 01, the agent model; 04–05, the WASM/SES layers; 06/07, the
policy direction), and the runnable models and tests in `baseagent/`. Consolidated provenance:
[`../SOURCES.md`](../SOURCES.md).
