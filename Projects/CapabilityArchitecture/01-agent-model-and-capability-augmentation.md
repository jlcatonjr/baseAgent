# 01 — The Agent Model: a standard OOP agent, with capabilities (incl. LLM) as optional augmentation

**baseAgent's `Agent` is FIRST a standard object-oriented agent-based-modeling object — state +
behavior, scheduled by the model, exactly like NetLogo / MASON / MESA / Repast / Agents.jl. An LLM
and an agentic (Goose) harness are OPTIONAL CAPABILITIES an agent may be *endowed* with — an
augmentation, never the base. This is the foundational document; docs `03`–`14` specialize to the
*augmented* case. Design only; no implementation (guardrail).**

- **Project:** baseAgent — a secure, efficient, flexible POLA-enforcing ABM framework
- **Component:** Capability Architecture / `01-agent-model-and-capability-augmentation.md`
- **Reframes:** the "modeled agent = LLM + Goose, assumed adversarial" of `03`–`14` is the
  **augmented** case; this doc establishes the plain base and the augmentation relation.
- **Date:** 2026-08-27
- **Status:** FOUNDATIONAL DESIGN. Read before `03`.

---

## 1. The requirement and why it strengthens the architecture

The framework's three goals — **secure, highly efficient, flexible** — pull apart if "agent" means
"LLM agent." Most ABM agents are cheap numeric objects (millions of them); forcing every agent to
carry an LLM, a harness, and a confinement boundary would make the framework slow and rigid. The
resolution is to make the LLM an **augmentation**, expressed in the capability model the rest of the
architecture already uses:

- **EFFICIENT** — a *plain* agent is native code with **no LLM and no adversarial-confinement
  overhead**; it runs on the fast path (native / Route C, `08`). This is the common ABM case.
- **SECURE** — the confinement stack (`03` Layers A/B/C), the Capability-Manager enforcement site
  (`05`), and the caveat-policy layer (`06`/`07`) engage **only for agents endowed with the
  adversarial LLM/harness capability**. Security cost is paid where the risk is.
- **FLEXIBLE** — capabilities are **à la carte**: any agent may be plain, LLM-augmented, or hold any
  subset of capabilities; a single model mixes them freely, and the scheduler treats them all as
  ordinary objects.

**Augmentation *is* the security/efficiency tier boundary** (`11`): plain → fast native; augmented →
confined + mediated. The LLM is not special machinery — it is one capability governed by the same
POLA/ocap discipline as every other.

## 2. The base `Agent` (plain, OOP, fast)

A base agent is just an object:

- **State** — fields the modeler defines.
- **Behavior** — a `step()` (or event handlers) the model's scheduler invokes each tick.
- **Endowment (its capabilities)** — references it was *granted at construction* and nothing more.
  Even a plain agent obeys POLA: it holds only the handles the model gave it (a reference to the
  environment, to specific neighbours, an RNG stream, a scratch cell). "No ambient authority" is the
  baseline for *every* agent, not just LLM ones — there is no global registry an agent can reach to
  discover authority it was not handed.
- **Trust + performance** — a plain agent's behavior is **modeler-authored (trusted) code**, so it
  runs **native for speed** and does **not** require the Layer-B WASM sandbox or the caveat
  machinery. **Crucial honesty (adversarial review):** a plain native agent's POLA is **not
  runtime-enforced** — its grant-only discipline rests on **language discipline + trust**, not on a
  boundary. A native (Route-C) handle is a raw reference a *malicious or memory-unsafe* (C/C++) agent
  could forge or reach past (the Route-C forgeability of `08` §5 / `10` L1). This is exactly **why
  plain agents must be trusted**: the runtime boundary is reserved for the *augmented* (untrusted)
  tier, precisely because that is the tier whose POLA cannot rest on trust. So "plain agents obey
  POLA" is **design intent enforced by trust + language discipline**, not a runtime guarantee; a
  buggy plain agent is a *correctness* problem, not a caught confinement breach. (Layer-C OS
  confinement of the *process* may still apply at the deployment level — a real, if not per-agent,
  cost.)

This is deliberately the *same* mental model as classical ABM frameworks — an agent is an object with
state and a step function — so modelers coming from NetLogo/MASON/MESA/Repast/Agents.jl find the base
familiar, and the ocap discipline shows up only as "an agent can act on what it was handed."

## 3. Capabilities as endowments (the à-la-carte menu)

A **capability** is an unforgeable handle granting one specific authority. In the architecture these
are **WIT `resource` handles** (Route W) or attenuated native references (Route C) — the same objects
docs `04`/`05`/`08` describe. The menu an agent may be endowed with includes, among others:

| Capability | Authority | Confinement weight |
|---|---|---|
| **Ask the model (LLM)** | send a prompt, get a completion | HEAVY — adversarial; pulls the agent into the confined tier |
| **Agentic harness (Goose)** | run a tool-using agent loop | HEAVY — adversarial; Layer-C OS confinement of the harness process |
| Neighbour / environment reference | read/act on specific other agents or patches | light — ordinary object reference |
| RNG stream | draw randomness | light |
| Scratch file-write | write within a scoped directory | medium — attenuated, domain-confined (`03`, brief) |
| Message channel | send to a named agent/topic | light–medium |

POLA governs the *whole* menu: an agent receives exactly its declared endowment (its WIT `world`, or
its constructor arguments) and can reach nothing else. **Adding an LLM to an agent is adding one row
to its endowment** — not changing what kind of thing the agent is.

## 4. LLM augmentation (the opt-in adversarial capability)

An **"LLM agent"** = a base agent **+ the "ask the model" capability** (+ optionally the Goose-harness
capability). Two consequences follow directly from the capability model:

1. **It is confused-deputy-safe by construction.** The agent holds a *handle to* "ask the model",
   **never the model object** — invoking it cannot leak the model's authority back to the agent
   (`03` T2, `05`, `14` §7.2). Augmentation does not widen the agent's other authority.
2. **Holding the LLM capability is what makes the agent the "assumed adversarial" case.** Because an
   LLM (prompt-injected or misaligned) may drive hostile behavior, an agent that holds it is pulled
   into the **confined tier**: its authored/tool-driven actions run under Layer B (WASM) and/or Layer
   C (OS), and its capabilities are mediated by the Capability-Manager and **attenuated + revocable**
   via the caveat-policy layer (`06`/`07`) — budget, scope, call-time revocation. Augmentation is
   itself POLA-governed: an agent can be given a *narrowed* model facet, not unbounded access.

So the entire body of work in `03`–`14` is precisely **the specification of what happens when an
agent is LLM-augmented**. This document says: that is an *option on the base agent*, not the base.

## 5. The two tiers (the boundary is the augmentation boundary)

| | **Plain agent** | **Augmented (LLM/harness) agent** |
|---|---|---|
| What it is | OOP object; trusted modeler code | plain agent + adversarial capability |
| Authority | grant-only references (POLA) | grant-only references **+** mediated LLM/harness |
| Confinement | ordinary POLA; **native/fast** (`08` Route C) | Layer B/C + Capability-Manager + caveat-policy |
| Cost | ~none beyond object dispatch | engine embedding, per-call mediation (`11` D2/D3) |
| Threat model | cooperative | **assumed adversarial** |

This mirrors `11`'s partitioning result exactly: *untrusted/agent-authored code → confinement
boundary; trusted compute → native.* Here the discriminator is named: **the LLM/harness augmentation
is the untrust.** A model with a million plain agents and a handful of LLM-augmented ones pays the
confinement cost only for the handful.

## 6. How flexibility is integrated (mechanisms, not aspiration)

- **Per-agent endowment.** The model grants each agent its capabilities at creation; the base class
  requires none. Plain and augmented agents are constructed the same way, differing only in the
  endowment list.
- **One uniform capability model.** LLM, harness, file-write, messaging, neighbour access — all the
  same unforgeable-handle + (for adversarial ones) Capability-Manager + caveat-policy machinery.
  There is no separate "LLM subsystem"; augmentation reuses the ocap spine (`08` §2).
- **Mixed populations, one scheduler.** The scheduler sees objects with `step()`; it does not care
  which hold an LLM. Plain-agent interactions can be **direct object references** (fast, unmediated —
  they are trusted); only the adversarial LLM/harness path routes through the mediated boundary.
- **Language-neutral augmentation (`08`).** The base agent is expressible in every target language
  (C/Rust/C++/Python/Julia/JS); the LLM capability is a WIT `resource` the agent's `world` imports,
  so augmentation ports the same way the rest of the spine does — a Julia agent (Route C) can be
  plain (native, fast) or hold an LLM facet mediated at the boundary.
- **Attenuated augmentation.** Because the LLM arrives as a caveat-bounded handle (`07`), a modeler
  can endow an agent with a *budgeted, revocable, scoped* model capability — flexibility in the
  strength of the augmentation, not just its presence.

## 7. Mapping onto the existing architecture (nothing is discarded)

| Existing doc | Reads, under this model, as… |
|---|---|
| `03` "modeled agent = LLM+Goose, adversarial" | the **augmented** agent; plain agents are the cooperative-native default (`03` §1.1/§1.2, reframed accordingly) |
| `04`/`08` WIT resource handles + ports | capabilities an agent's `world` imports; a plain agent imports none of the adversarial ones |
| `05` Capability-Manager (enforcement site) | mediates the *adversarial* capabilities (LLM/harness); plain object references need no mediation |
| `06`/`07` caveat-policy | attenuates/revokes the LLM augmentation specifically |
| `11` partitioning | plain → native tier, augmented → confined tier — augmentation is the discriminator |
| `14` G2/G3 | the confined agent depicted is the *augmented* agent |

## 8. Honest ceilings

- **"Plain agents pay nothing" assumes the plain path stays off the mediated boundary.** Trusted
  inter-agent messaging and environment access should be direct references, not Capability-Manager
  calls; only the adversarial LLM/harness path takes the mediated (slower) route. If a deployment
  routes *everything* through the boundary for uniformity, the efficiency claim weakens (a
  partitioning choice, `11`).
- **Plain agents are POLA but TRUSTED.** They have no ambient authority, but their code is the
  modeler's; a buggy plain agent is a correctness problem, not a confinement breach. The adversarial
  guarantees (`03`–`07`) apply to the augmented tier.
- **Augmentation inherits the augmented tier's residuals** — complete-mediation-required, Route-C
  forgeability, caveat fact-vocabulary/termination, T6 exfiltration (see `14` §8). Endowing an agent
  with an LLM subjects it to those, honestly.
- **Design only** — this is the model, not an implementation.

## 9. References
Internal: `00-README.md`, `03`–`14`, `brief.json` (project goal). Bibliography:
`references/bibliography.bib`. ABM lineage (NetLogo/MASON/MESA/Repast/Agents.jl) per the brief's
Phase-1 literature-review scope.

---

*End. Establishes the plain OOP agent as the base and LLM/harness as optional, POLA-governed
augmentation — reconciling secure + efficient + flexible. Docs `03`–`14` are the specification of the
augmented case. Authors no code (guardrail HARD STOP).*
