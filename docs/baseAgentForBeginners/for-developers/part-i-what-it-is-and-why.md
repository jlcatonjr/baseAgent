# Part I — What it is and why

## Vision & purpose {#S1}

baseAgent is a **secure, efficient, flexible, POLA-enforcing ABM framework**. In developer terms:

- You build a **population of agents** (`class Agent` with a `step()`), scheduled each tick — the usual
  ABM shape (NetLogo / MESA / Agents.jl).
- Every agent reaches the world **only through capabilities you granted it** — no `self.model`,
  no globals. That's **POLA (Principle of Least Authority)**, and it is enforced structurally, not by
  code review.
- **Plain agents are cheap native objects** (run millions). An **LLM is optional** — it's just one more
  capability (`model-access`) in an agent's endowment, and holding it is what moves that agent into the
  confined, assumed-adversarial tier.

The design payoff you'll care about: **you don't bolt on security or pay for confinement everywhere.**
The plain path stays fast; only the agents you *don't* trust (LLM-driven) get a boundary, and you pick
how strong (S6). Same class, different endowment — nothing else changes.

For the full motivation see [Reference S1](../reference/part-i-what-it-is-and-why.md#S1). *(✅
implemented; the plain tier and the augmentation seam are tested.)*
