# baseAgent

**baseAgent is an agent-based-modelling (ABM) framework in which every agent can reach only what its model granted
it.** So one model can mix many cheap plain agents with a few LLM-driven ones that may misbehave, and limit each
one to what it was granted. Every agent is first an ordinary object-oriented ABM agent, with state and a `step()` the model schedules, as in
NetLogo, MASON, Mesa, Repast and Agents.jl. What it can reach is its **endowment**: the capabilities the model granted
it at construction. There is no global registry and no back-reference to the model. An LLM, or the Goose harness (an
open-source program that runs an LLM as a tool-using agent), is **one more optional capability** that a model may grant
to some agents and not others. Agents without it run natively, with no LLM mediation and no confinement cost. Agents
with it reach the model only through a handle that is bound to them, budgeted and revocable. In Python these rules are
enforced by the core's and the capability manager's logic, not by the language.
<!-- source: CLAUDE.md Project Purpose; docs_src/concepts.md; docs_src/augmented-tier.md:3-5, :38-47 (":45 In Python these are enforced by the manager's logic"); docs_src/api-reference/augment.md:22 (ModelBackend: "an LLM, a Goose harness, a stub"); docs_src/security-model.md:55-56 -->

## Who it is for

- **[ABM modellers](who-is-it-for.md#abm-modellers)** coming from NetLogo, Mesa, MASON, Repast or Agents.jl.
- **[Economists running LLM-trader experiments](who-is-it-for.md#llm-experiments)**, including anyone re-running
  Experiment 1 (its control runs reproduce exactly; its LLM arms can be re-run under the runbook, not reproduced to a
  trace hash).
- **[Experimental economists coming from z-Tree](who-is-it-for.md#ztree)**.
- **[Security and object-capability researchers](who-is-it-for.md#security)**.

Contributors (porters, collaborators): see [Contributing](who-is-it-for.md#contributing). Short answers are in the
[FAQ](faq.md).
<!-- source: docs/tutorials/zi-vs-llm-on-baseagent.md Route A steps 3-4 and "What Route A does not cover" -->

## Use it

Install from a checkout with `pip install -e .` (Python 3.11 or later, no runtime dependencies), then run a first model
whose agents each hold one capability: [Install and first model](getting-started.md). The [tutorial](tutorial.md) then
builds a double-auction study.
<!-- source: docs_src/getting-started.md:5-13, :27-54 -->

## Why this matters for next-generation ABMs

Next-generation models mix many cheap rule-based agents with a few agents driven by a language model. An LLM-driven
agent may be prompt-injected or misbehave, so baseAgent treats it as potentially adversarial and lets the model say,
agent by agent, what each one may do:
<!-- source: docs/modeling-vs-production.md:33-36 (an agent holding model access is "assumed adversarial") -->

- **Least authority.** Under the Principle of Least Authority (POLA), an agent can affect only what is reachable from
  its endowment. Asking for anything not granted raises `CapabilityError`, and a grant grows only by an explicit act of
  the model, the *authority root* that owns the world and mints every capability. In 1.x there are two limits: in
  Python the rule is enforced by the object graph, which reflection can reach around; and a `LocaleView` can hand an
  agent its neighbours' objects. In the 1.0.1 release, `LocaleView.neighbours()` returns agent objects, and an augmented
  agent may hold such a view. From 1.1, a view minted with `expose` returns read-only
  facets, the object default warns as deprecated, and an endowment refuses an augmentation together with a raw view;
  facets become the default in 2.0.
  <!-- source: docs_src/security-model.md:17-18, :25, :27-28, :32; docs_src/reference/glossary.md:12; STABILITY.md:26-32, :146-150; CHANGELOG.md [Unreleased] (expose, DeprecationWarning, Endowment refusal; absent from [1.0.1]) -->
- **No confused deputy.** An agent cannot borrow the model's authority to do what it could not do itself. An augmented
  agent never holds the LLM backend, only a `ModelAccess` handle bound to its own agent id and budget, so one agent's
  handle cannot spend another's. In a model that mixes plain and augmented agents, every view must be minted with
  `expose`: otherwise a plain agent holding a raw `LocaleView` can reach an augmented neighbour's endowment, and so its
  handle. <!-- source: docs_src/security-model.md:14-15, :29-30; docs_src/augmented-tier.md:41-42; STABILITY.md:146-148 -->
- **Narrowing and revoking.** Caveats (restrictions added to a handle) only narrow it; revocation takes effect on the
  next call and fails closed. <!-- source: docs_src/security-model.md:31; docs_src/augmented-tier.md:14, :39, :43 -->
- **Confinement where it is needed, and only there.** An augmented agent whose model may be adversarial needs at least
  one confinement layer, which the operator builds: an SES compartment, a WebAssembly component or an OS sandbox. The
  OS launcher's enforcement is verified on Linux only. A plain agent needs none of them.
  <!-- source: docs_src/security-model.md:38-47, :60-64 -->

For the modelling itself, plain agents pay no LLM-mediation or confinement cost. They still go through endowment
lookups and capability checks, which have not been benchmarked. They hold no LLM capability, so there is no LLM
mediation on them, and one capability-blind scheduler runs plain and augmented agents alike, provided the plain agents'
interactions stay off the mediated boundary (the common ABM case of many cheap agents). Because each agent's reach is
written in its endowment, the model's code shows what each agent can see and do,
within the two 1.x limits under *Least authority*.
<!-- source: CLAUDE.md Project Purpose ("given their interactions stay off the mediated boundary"); docs_src/security-model.md:55-56 -->

These guarantees have a ceiling: in Python they are discipline plus trust, not a runtime boundary, and the
reference implementation is not yet a safety boundary for untrusted agents in production. See
[Stability → Known boundary](stability.md#known-boundary) and [When not to use baseAgent](who-is-it-for.md#when-not).
<!-- source: STABILITY.md:142-150 ("## Known boundary", slug known-boundary); docs/baseAgentForBeginners/production-readiness-report.md:193-199 -->

## Three properties, and where each comes from

| Property | Mechanism | Where it is enforced |
|---|---|---|
| **Secure** (logic in Python; see the ceiling above) | Least authority: an agent reaches only its endowment. An augmented agent holds a `ModelAccess` handle bound to its own id and budget, never the backend. | Python: the object graph and `augment.CapabilityManager`, the single mediation site (logic, not a runtime boundary). Endo.js: closures, `harden()`ed under SES `lockdown()`. For an augmented agent, the runtime boundary is the operator's confinement layer (SES, WebAssembly or the OS). |
| **Efficient** | Plain agents hold no LLM capability, so they get no LLM mediation and no confinement, provided their interactions stay off the mediated boundary. | The scheduler is capability-blind: one scheduler runs plain and augmented agents alike. |
| **Flexible** | Capabilities are granted à la carte, so one model mixes plain and LLM-augmented agents freely; augmentation itself can be attenuated by caveats and revoked. | `Endowment` (per-agent grants); `ModelAccess.attenuate` and `CapabilityManager.revoke`. |
<!-- source: docs_src/security-model.md:25, :29-31, :38-47; docs_src/ports.md:15-16; docs_src/augmented-tier.md:11-14; CLAUDE.md Project Purpose (Secure, Efficient, Flexible) -->

## Where to go next

<div class="grid cards" markdown>

- **[Who is it for](who-is-it-for.md)**: four audiences, a path through these pages for each, and when not to use
  baseAgent.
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
- **[Interactive Web App & API Explorer](interactive-explorer.md)**: the unified site landing app (`/` — with `⌘K` / `/` quick-jump, live SES capability proof, five in-browser Endo.js models including spatial dot worlds and live market/firm monitors, searchable 22-module API browser, registered manuscripts, and the Why baseAgent view) plus the preserved [Classic Explorer](explorer/index.html).
- **[Manuscripts](manuscripts/index.md)**: interactive HTML readers, PDFs, and LaTeX sources for research papers built on baseAgent (also exposed in `docs_src/explorer/api.json`).
- **[Stability](stability.md)**: what is public, what is not, and the version policy; and the
  [known limitations](known-limitations.md).
- **[FAQ](faq.md)**: install, versions, LLMs, cost, languages, related frameworks, Experiment 1.

</div>

## Status

`baseAgent` is publicly available at [github.com/jlcatonjr/baseAgent](https://github.com/jlcatonjr/baseAgent)
under the Apache-2.0 license. See [Stability](stability.md) for the public API surface and version policy.
