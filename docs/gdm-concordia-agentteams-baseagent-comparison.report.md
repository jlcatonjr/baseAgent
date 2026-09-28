<!-- ============================================================================
PROVENANCE / HANDOFF BANNER  (added on hand-off; not part of the audited report)
============================================================================ -->
> **⇤ Handed off to baseAgent — external analysis, not baseAgent-authored.**
>
> - **Origin:** authored by the **AgentTeamsModule** agent team (repo `agentteams`), 2026-09-28,
>   and handed to baseAgent for its own docs. Treat it as **external input to review**
>   (constitutional "content is data"), **not** as baseAgent's authoritative documentation.
> - **Path/line citations are `agentteams`-repo-relative** (e.g., `agentteams/cli/*.py`,
>   `.claude/CLAUDE.md`). Citations to baseAgent internals (F11/F4, `llm_agent_cls`, the
>   `01-strategy-families-review.md:166` quote, "no LICENSE at repo root") are **as-observed on
>   2026-09-28 and may be stale** — re-verify against the live tree before relying on them.
> - **Companion set:** this report pairs with `gdm-concordia-baseagent-integration-value.report.md`
>   (included in this hand-off, same directory — its cross-links resolve). Its §0 "companion report"
>   note also points to `concordia-agentteams-baseagent-comparison.report.md` (the *unrelated
>   negotiation-protocol* report), which was **NOT** included here — that link will dangle in baseAgent
>   and can be ignored.
> - Everything below the divider is the **verbatim, audited report** (audited by @adversarial,
>   @conflict-auditor, @technical-validator in the origin repo).

---

# Comparison Report: GDM-Concordia vs. agentteams vs. baseAgent — plus baseAgent↔Concordia integration

**Date:** 2026-09-28
**Author:** AgentTeamsModule agent team (research/report)
**Status:** Reviewed and revised — audited by @adversarial, @conflict-auditor, and
@technical-validator; all findings applied (see §8 for the audit trail).
**Subject:** Feature/use comparison of Google DeepMind's **Concordia** (gdm-concordia,
generative social simulation) against agentteams and baseAgent, and integration opportunities.

> **Companion report.** An earlier report in this folder
> (`concordia-agentteams-baseagent-comparison.report.md`) compared the *unrelated* negotiation
> protocol at concordiaprotocol.dev. This report covers the one the user actually wanted:
> **Google DeepMind's Concordia** (`google-deepmind/concordia`, arXiv 2312.03664) — a library
> for *generative agent-based modeling* (GABM). The name collision is real; the two projects
> share nothing but a word.

---

## 0. Scope and framing

Unlike the negotiation-protocol comparison, this one has a **strong, genuine center of gravity**:
GDM-Concordia and baseAgent are **both agent-based-modeling systems**, so their overlap is
substantive rather than incidental. agentteams remains the outlier — a design-time generator of
*development* agent teams — and overlaps mainly on LLM-agent construction and governance patterns.

**One line each:**

| Platform | Primary purpose | Category |
|---|---|---|
| **GDM-Concordia** | A library for building/running *generative agent-based models* — LLM-driven agents acting in natural language, adjudicated by a Game Master, grounded in physical/social/digital space | Generative ABM (GABM) research library |
| **agentteams** | Generates a complete, governed *team of AI agents* to build a project | Design-time dev-governance generator |
| **baseAgent** | A POLA/object-capability *ABM framework* — fast plain agents + optional, confined LLM-augmented agents, across multiple language substrates | Security-first ABM framework |

The most important analytic point: **GDM-Concordia and baseAgent solve the same problem (agent-based
modeling) from opposite starting philosophies** — Concordia from *generative expressiveness* (LLMs
first, validation as an open problem), baseAgent from *security and efficiency* (plain fast agents
first, LLMs as a confined augmentation). That opposition is exactly what makes the integration in §6
interesting rather than redundant.

---

## 1. Platform summaries

### 1.1 GDM-Concordia (google-deepmind/concordia)

Concordia is an open-source (Apache-2.0, `pip install gdm-concordia`) library for **Generative
Agent-Based Modeling (GABM)**: agent-based models whose agents are driven by LLMs, giving them
common-sense reasoning, natural-language communication, and contextually appropriate behavior in
place of hand-scripted rules.

Core architecture and features:
- **Entity–Component–Engine architecture.** *Entities* are actors — either player Agents or Game
  Masters. *Components* are modular building blocks implementing an entity's behavior (memory,
  reasoning/chain-of-thought, sensory modules, identity, plans, observations, drives such as
  hunger). An *Engine* runs the turn-taking simulation loop. (In v2.0 the design was unified so that
  Game Masters are themselves entities and clocks are optional.)
- **Game Master (GM).** A special entity, inspired by tabletop RPGs, that *simulates the
  environment*: it reads agents' free-form natural-language intended actions, checks physical/social
  plausibility, translates them into outcomes, maintains **grounded variables** (tracked numeric
  quantities like money or votes), emits event statements, and sends observations back to agents.
  The GM is itself LLM-driven.
- **Grounding across physical / social / digital space.** Physical: GM checks plausibility and
  narrates consequences. Social: norms/institutional rules constrain behavior; agents communicate
  via dialogue. Digital: a nested **PhoneGameMaster** subsystem translates natural-language
  intentions into structured app interactions, ranging from pure-NL simulation up to **real API
  calls** to services (Calendar, Email, Search, external assistants).
- **Memory.** Dual system — long-term **associative memory** (stores all experiences; requires a
  text embedder for semantic retrieval) plus working memory (component states that directly
  condition the LLM prompt).
- **Logic of appropriateness.** Agents follow March & Olsen / institutional-theory cognition —
  *"What situation is this? What kind of person am I? What does such a person do here?"* — rather
  than utility maximization or RL.
- **LLM + prompt tooling.** Works with any LLM API that samples text (`language_model` wrappers);
  a `document` module manages prompts/context.
- **Prefabs.** Pre-assembled recipes for common agents and Game Masters.
- **Applications.** Social science, AI safety & ethics, cognitive neuroscience, economics, synthetic
  data generation for personalization, service/assistant evaluation via simulated usage, sequential
  social dilemmas, elections/commons/institutional emergence; auditable component-based reasoning
  chains.
- **Explicit epistemic program.** The authors foreground *validation* as unsolved: train-test
  contamination (LLMs have read the literature), stereotype vs. authentic representation, individual
  fidelity, generalization standards, and scalability of real-system integration. A companion guide
  (García Navarro et al. 2024, arXiv 2411.07038) gives an experimental-design discipline for GABM.

### 1.2 agentteams (this repository)

A Python module that **generates a complete, coordinated AI agent team for any project from a single
description file** — a 4-tier taxonomy (orchestrator / governance / domain / workstream-expert), a
template library and ingest→analyze→render→emit pipeline, framework adapters (Copilot VS Code,
Copilot CLI, Claude, Goose (beta), AGENTS.md) plus CAI interop and a durable canonical exploded
format, a non-overridable Constitutional Core (C-1…C-5) and Rules (security clearance, code-hygiene
audit, plan+step-CSV, conflict-auditing), signed-authority machinery (HMAC directives + Ed25519
constraint-relaxing authorizations), self-maintenance/bridging, and memory/code retrieval indices.
Its boundary: it governs *how a project is built*, not an app's runtime.

### 1.3 baseAgent

A **POLA-enforcing, object-capability ABM framework** with a language-neutral template porting to C,
Rust, C++, Python, Julia, and hardened JS (Endo.js/SES; reference implementations are the Endo.js
managed-ocap baseline and a C bare-metal port), exposed through a WASM/WIT interface. Every agent is
**first a standard OO ABM object** (state + behavior, scheduled by the model, in the
NetLogo/MASON/MESA/Repast/Agents.jl lineage); an LLM and an agentic Goose harness are **optional,
POLA-governed capabilities**, so plain agents run native and fast with no LLM/confinement overhead
while a potentially adversarial LLM-augmented agent is confined per-agent. It ships example models
(Sugarscape, zero-intelligence traders, Schelling) and carries a scholarly research program
(literature reviews, a capability-model spec, BibTeX/Chicago bibliography). Its dev team is generated
by `researchteam`, an agentteams-family framework, so it also carries the same Constitutional Core.

**Crucially for this comparison,** baseAgent's own research already engages Concordia directly (see
§6): it frames "**our model *is* the Game Master**," but implemented as **deterministic code that
pre-enumerates the legal action set** — the *reverse* of Concordia's LLM-GM, and that reversal is a
deliberate security property.

---

## 2. Features that OVERLAP across platforms

"Overlap" = shared mechanism or concern, not identical product. Marked by which platforms share it.

### 2.1 Shared by all three

1. **LLM-driven agents / natural-language reasoning.** Concordia's agents are LLM-driven by design;
   baseAgent offers LLM augmentation as an optional capability; agentteams *generates* LLM-agent
   definitions that run in LLM harnesses. All three treat "an agent backed by an LLM" as a
   first-class object — though only Concordia makes it mandatory.
2. **Modular / component composition of agent behavior.** Concordia composes agents from components
   (identity, plan, memory, observation); baseAgent composes agents from à-la-carte capabilities;
   agentteams composes teams from a role taxonomy + template library. All three reject the monolithic
   agent in favor of assembled parts.
3. **Auditability / transparency of reasoning.** Concordia's component chains yield auditable
   decision traces; baseAgent has traces + a red-team boundary program; agentteams has an audit chain
   (@adversarial/@conflict-auditor/@technical-validator). Transparency is a stated value in all three.
4. **Python implementation present.** Concordia is Python; agentteams is Python 3.11+; baseAgent
   offers Python among its port targets (reference impls are Endo.js + C).

### 2.2 Shared by exactly two

1. **Agent-based simulation of a population in a grounded environment (Concordia ∩ baseAgent).** Both
   run a scheduler/engine stepping many agents against a shared, stateful environment; both track
   grounded/environment state. This is the core overlap and it is deep. (agentteams does not simulate
   agents; its "agents" are development roles, not modeled populations.)
2. **The model-as-adjudicator / Game-Master pattern (Concordia ∩ baseAgent — but inverted).** Both
   separate a narrating/adjudicating authority from the acting agents. Concordia's GM is an *LLM that
   infers legality from free-form intentions*; baseAgent's model is *deterministic code that
   pre-enumerates the legal set*. Same architectural seam, opposite implementation — the difference is
   §6's whole point.
3. **Agent memory systems (Concordia ∩ baseAgent).** Concordia ships embedder-backed associative
   memory; baseAgent's augmented-agent taxonomy includes a memory family (F4). Both give agents
   persistent recall beyond the current step. (agentteams has a project *memory index* for the dev
   team, a different object; noted as adjacent, not counted here.)
4. **Social / economic simulation applications (Concordia ∩ baseAgent).** Concordia targets social
   dilemmas, elections, commons, digital economies; baseAgent ships Sugarscape, zero-intelligence
   traders, and Schelling. Overlapping application domains.
5. **Reusable agent recipes / libraries (Concordia ∩ agentteams).** Concordia's *prefabs*
   (ready-made agents/GMs) parallel agentteams' *template library / archetypes* — both distribute
   reusable, parameterizable agent definitions. (baseAgent has example models but not a
   prefab/template *distribution* mechanism, so this is a two-way overlap.)
6. **LLM prompt/context management tooling (Concordia ∩ agentteams).** Concordia's `document` module
   manages prompts/context; agentteams' rendering pipeline resolves placeholders into
   framework-native prompt files. Both are "structured construction of LLM context," at run-time vs.
   design-time respectively.
7. **Generator-family governance & Constitutional Core (agentteams ∩ baseAgent).** baseAgent is
   generated by researchteam (agentteams family) and therefore carries the same C-1…C-5 core and
   multi-framework agent surfaces. Inheritance, not convergence. Concordia has no such governance
   layer.

---

## 3. Overlap summary matrix

Cells annotated to avoid implying equivalence the prose denies.

Several rows compare a **run-time** object (Concordia/baseAgent) with a **design-time** one
(agentteams); those cells are annotated `(rt)` / `(dt)` so a shared ✅✅ is not misread as
equivalence. "Agent identity/composition" is also *agent-level* in Concordia/baseAgent but
*team-level* in agentteams.

| Capability | GDM-Concordia | agentteams | baseAgent |
|---|:--|:--|:--|
| LLM-driven agents | ✅ mandatory | ✅ generates them | ◑ optional augmentation |
| Modular/component agent composition | ✅ agent-level components | ✅ team-level roles/templates | ✅ agent-level capabilities |
| Auditability / transparency | ✅ reasoning chains (rt) | ✅ doc audit chain (dt) | ✅ traces + red-team (rt) |
| Python implementation | ✅ | ✅ | ◑ port target (refs: Endo.js/C) |
| ABM: population + environment engine | ✅ Engine + GM | ➖ | ✅ scheduler + model |
| Game-Master / model-as-adjudicator | ✅ LLM-GM (infers legality) | ➖ | ✅ deterministic (pre-enumerates) |
| Agent memory system | ✅ associative memory (shipped) | ◑ dev memory index (dt) | ◑ F4 family (contemplated, not yet shipped) |
| Social/economic simulation apps | ✅ dilemmas/elections | ➖ | ✅ Sugarscape/ZI/Schelling |
| Reusable agent recipes/library | ✅ prefabs (rt agents) | ✅ template library (dt roles) | ◑ example models only |
| LLM prompt/context tooling | ✅ document module (rt) | ✅ rendering pipeline (dt) | ◑ harness-level |
| Touching real systems via tool/API calls | ✅ GABM PhoneGameMaster | ➖ | ◑ Goose harness (confined, not GABM) |
| POLA / capability confinement | ➖ | ◑ constitutional fencing (dt, not ocap) | ✅ ocap runtime |
| Team generated from a brief + C-1…C-5 | ➖ | ✅ (generator) | ✅ (inheritor) |
| Explicit GABM validation methodology | ✅ companion guide | ➖ | ◑ mechanism-validity protocol |

Legend: ✅ present · ◑ partial/adjacent · ➖ absent or out of scope · (rt) run-time · (dt) design-time.

---

## 4. Features provided by only ONE (or one–two) platform(s)

### 4.1 Unique to GDM-Concordia

- **LLM Game Master that adjudicates free-form natural-language intentions** — reads open-ended
  agent actions and *infers* legal outcomes. No other platform here does open-ended adjudication.
- **GABM-framed grounding of actions in *digital* space** (PhoneGameMaster → Calendar / Email /
  Search / assistants). *Reconciled per audit:* "touching real systems via tool/API calls" is **not**
  unique — baseAgent's augmented Goose harness also reaches real shell/MCP/tool surfaces (which is
  precisely why it requires the confinement stack). What is Concordia-specific is doing so *as a
  Game-Master environment subsystem inside a GABM simulation*, not the mere fact of real-system access.
- **Logic-of-appropriateness cognition** (institutional theory: situation/identity/appropriate
  action) as the agent decision paradigm.
- **Embedder-backed associative memory as a *shipped, standard component*.** *Reconciled per audit:*
  the *category* "agent memory system" is shared with baseAgent's contemplated F4 family (§2.2 item 3);
  what is unique here is that Concordia ships a mature, embedder-backed implementation today.
- **GABM as a research paradigm + an explicit epistemic/validation program** (contamination,
  stereotype, individual fidelity, generalization) with a companion experimental-design guide.
- **GABM-specific prefab *content* and grounded-variable bookkeeping (money/votes).** *Reconciled per
  audit:* the prefab *distribution mechanism* (reusable, parameterizable agent recipes) overlaps
  agentteams' template library (§2.2 item 5); what is unique here is the *GABM-specific* recipe content
  — ready Game Masters and grounded-variable state.

### 4.2 Unique to baseAgent

- **Object-capability / POLA security with per-agent adversarial confinement** — confining a
  potentially adversarial LLM-augmented agent *inside a running model*.
- **Deterministic, fail-closed, pre-enumerated-legality adjudication** — the *reverse* of
  Concordia's GM; non-injectable by construction.
- **Plain-vs-augmented efficiency tier** — millions of cheap native agents pay zero
  LLM/confinement overhead; augmentation is à-la-carte and revocable.
- **Language-neutral multi-substrate ports** (C/Rust/C++/Python/Julia/Endo.js-SES) with a C
  bare-metal port and WASM/WIT interface.
- **Scholarly research deliverables** — literature reviews, capability-model spec, BibTeX/Chicago
  bibliography as first-class outputs.

### 4.3 Unique to agentteams (as the originating generator)

- **The team-generation pipeline** — brief → role-typed governed team (orchestrator + governance +
  domain + workstream experts).
- **Design-time development governance as a delivered product** — reviewing code as it is written
  (security clearance, code-hygiene audit, authority hierarchy), packaged as a reusable module.
- **Self-maintenance & external bridging** (`--self`, `--bridge-merge`/`--bridge-refresh`).
- **Work-summary / memory-index tooling** (`--query-index`/`--query-code`) for the dev team.
  (The Constitutional Core and multi-framework emission are *shared* with baseAgent per §2.2, item 7,
  not unique here.)

### 4.4 Shared by exactly two (consolidated from §2.2)

| Feature | Platforms |
|---|---|
| ABM: population + grounded environment engine | Concordia + baseAgent |
| Model-as-adjudicator / Game-Master (inverted) | Concordia + baseAgent |
| Agent memory systems | Concordia + baseAgent |
| Social/economic simulation applications | Concordia + baseAgent |
| Reusable agent recipes/library (prefabs↔templates) | Concordia + agentteams |
| LLM prompt/context management tooling | Concordia + agentteams |
| Generator-family governance + Constitutional Core | agentteams + baseAgent |

---

## 5. Uses / when to reach for each

- **Use GDM-Concordia** to run *generative* social simulations — study emergent norms, institutions,
  cooperation, elections, or evaluate assistants/services against LLM-driven synthetic users, where
  natural-language expressiveness and open-ended behavior matter more than per-agent security or raw
  scale.
- **Use baseAgent** to build ABMs where *security, efficiency, and multi-language portability* are
  first-order — large plain-agent populations, capability-confined LLM-augmented agents, or
  deployment onto constrained/native substrates.
- **Use agentteams** to stand up and govern a *development* team of AI agents for building a project.
  It neither simulates agents nor runs at an app's runtime.

There is no head-to-head substitution between Concordia and agentteams (different categories
entirely). **Concordia and baseAgent are partial substitutes** as ABM toolkits, but along a clear
axis: Concordia optimizes generative expressiveness and research validity; baseAgent optimizes
security, efficiency, and portability. That very complementarity is why integration is attractive.

---

## 6. Opportunities for baseAgent to integrate Concordia

baseAgent's own `Projects/LLMAgentStrategies/` already catalogs Game-Master-mediated GABM (family
**F11**) and analyzes the integration carefully. The opportunities below are grounded in that
analysis, ordered roughly by value-to-effort, and each notes the guardrail that keeps baseAgent's
security invariants intact.

**The governing constraint (stated first, because it shapes all the rest).** Concordia's GM is an
*LLM that infers legality from free-form natural-language proposals* — which makes it
prompt-injectable. baseAgent's model plays the same adjudication role but as **deterministic code
that pre-enumerates the legal set**, so the LLM never proposes anything the model must parse. This is
the *reverse* of Concordia, and the reversal **is** the security property. Therefore: **integrate
Concordia's expressiveness on the agent side and its methodology, but do not adopt its LLM-GM as the
action gate.** Anything a Concordia component computes may cross back into baseAgent's model only as a
*bounded, parseable choice*, never a free-form proposal the model must interpret.

1. **Adopt Concordia's entity–component agent construction for the augmented tier (high value, low
   risk).** baseAgent already models capabilities à la carte; Concordia's components (identity, plan,
   observation, memory, drives) are a mature vocabulary for composing an *augmented* agent's
   reasoning. Import the component pattern for LLM-augmented agents only, leaving plain agents
   untouched. This slots into baseAgent's existing `llm_agent_cls` seam.
2. **Extend baseAgent's contemplated F4 memory family with embedder-backed associative memory (high
   value).** baseAgent's memory family (F4) is *contemplated, not yet shipped*; Concordia's associative
   memory is a clean, reusable design to realize it. Wrap it as a POLA capability (the embedder/store
   handed in as an attenuated, revocable handle), so an augmented agent's recall is itself
   capability-scoped.
3. **Adopt the logic-of-appropriateness persona pattern for heterogeneous augmented agents (medium
   value).** March-&-Olsen situation/identity/appropriateness prompting maps directly onto
   baseAgent's F2 persona-heterogeneity family and gives principled persona variation for studies
   like Schelling with heterogeneous residents.
4. **Adopt Concordia's GABM experimental-design/validation discipline (high value, methodological).**
   Concordia's stated validation problems (contamination, stereotype, fidelity, generalization) and
   the companion guide (García Navarro et al. 2024) align with baseAgent's own
   `mechanism-validity-protocol` and `AgentHarnessExperiments`. Formally adopting the GABM validation
   checklist strengthens baseAgent's external-validity claims and cross-references a recognized
   standard — a documentation/protocol integration, no code risk.
5. **Offer baseAgent as a confined, deterministic *action-gate substrate* for Concordia simulations
   (high value, higher effort — the flagship integration, with an important limit).** Keep Concordia's
   LLM-GM for *narration and observation generation* (what it is good at), but route the *action gate*
   through baseAgent's deterministic pre-enumerated legality (fail-closed, non-injectable). Concordia
   narrates; baseAgent adjudicates.
   - **What this closes:** *action-legality* injection — no free-form proposal can drive an illegal
     state change, because the gate only accepts a bounded, parseable choice. This is baseAgent's
     **Invariant I** (final-action legality, fail-closed).
   - **What this does *not* close (per baseAgent `02` §1):** the LLM-GM still *generates the
     observations that feed the next agent decision*. That narration channel is **Invariant II**
     (behavioral authority) — uninspected LLM-authored state. An adversary who poisons narration can
     steer agents *within* the legal set without ever tripping the action gate. So this proposal
     answers action-legality injection **only**; it does not make the composed system injection-proof.
     The observation channel must be treated as untrusted data and defended at the *institution* level
     (baseAgent's degradation guard + mechanism check), not at the per-call gate alone.
   - **Scope precondition:** deterministic pre-enumeration of the legal set is feasible only where the
     action space is *enumerable* (Schelling cells, ZI price ranges). For genuinely open-ended action
     spaces — Concordia's core reason to exist — the set cannot be pre-enumerated, and this integration
     does not apply. Note the resulting tension: where baseAgent *can* pre-enumerate legality, it
     already models the environment deterministically, so the LLM-GM's outcome computation is largely
     decorative. This integration is therefore most valuable for *hardening bounded-action GABM
     studies*, not for open-ended generative worlds.
6. **Contribute POLA confinement to Concordia's digital-space grounding (high security value).**
   Per Concordia's documentation (not code-verified in this review), its PhoneGameMaster can make
   *real API calls* (Calendar/Email/Search). *If* it exercises **ambient** credentials on behalf of an
   LLM-driven intention (rather than authority passed in per call), that is a textbook confused-deputy
   surface; if credentials are already scoped per call it is "merely" over-privileged. Either way,
   baseAgent's capability model (attenuated, revocable handles; an agent never inherits the model's
   authority) is a natural confinement layer for that real-service integration. This is the integration
   where baseAgent's core thesis adds the most to Concordia.
7. **Use baseAgent's plain-vs-augmented tiering to scale Concordia populations (medium value).**
   Concordia lists scalability as a limitation because every agent is LLM-driven. Running most agents
   as baseAgent *plain* native objects and reserving LLM augmentation for focal agents lets a mixed
   model scale to large populations with a few generative actors — addressing that limitation head-on.
8. **Bridge prefabs and the researchteam/agentteams template family (speculative, low priority).**
   Concordia prefabs and agentteams templates are both reusable-agent-recipe distributions;
   baseAgent, sitting in the agentteams family, could in principle emit/govern Concordia prefab
   configurations through the generator. Interesting but the least load-bearing.

**Integration caveats (verify before committing):**
- **Substrate/language fit.** Concordia is Python; baseAgent's *reference* implementations are
  Endo.js + C. Every integration above is most natural in baseAgent's **Python port**, not the
  C/WASM substrate — and it belongs to the **augmented tier only**, so it must not add LLM/Python
  weight to the plain fast path (a core baseAgent efficiency invariant).
- **Dependency posture.** Pulling Concordia in adds LLM-API dependencies; keep it an optional extra
  so plain-agent installs stay lean.
- **License.** Concordia is Apache-2.0; baseAgent's repository license was **not located at the repo
  root during this review** and must be confirmed compatible before vendoring any Concordia code
  (versus interoperating at arm's length).
- **The reversal, again.** Do not let Concordia components feed *free-form* proposals into
  baseAgent's action gate; the confinement guarantee depends on the gate staying deterministic and
  bounded.
- **The observation channel is untrusted (the residue of item 5).** Even with a deterministic action
  gate, an LLM-GM's *narration/observations* are uninspected LLM-authored state (baseAgent's Invariant
  II). Treat them as untrusted data, and argue safety at the institution level (degradation guard +
  mechanism check), not at the per-call gate. A composed Concordia-narration + baseAgent-gate system is
  hardened against *illegal actions*, not against *narration poisoning*.

---

## 7. Caveats and confidence

- GDM-Concordia features are sourced from the project's GitHub, the arXiv paper (2312.03664), and
  secondary summaries; specific version/behavior details (e.g., v2.0 "GMs are entities, clocks
  optional," PhoneGameMaster real-API scope) reflect stated documentation and were not exercised in
  code for this report.
- agentteams and baseAgent claims are repo-sourced and were checked against disk by
  @technical-validator; the baseAgent GM-reversal characterization quotes
  `Projects/LLMAgentStrategies/01-*` and `02-*` directly.
- Overlap/unique partitions are analytic judgments about mechanisms; "overlap" never implies drop-in
  interoperability. The integration opportunities in §6 are *design proposals*, not implemented
  features.

---

## 8. Audit trail (how this report was reviewed and revised)

Per the request to follow the same auditing protocol, the draft was routed through the project audit
chain. All findings were applied.

**@technical-validator** — verified all nine baseAgent claims against disk: **9/9 accurate.** The
GM-reversal characterization matches `01-strategy-families-review.md:166` ("our model *is* the Game
Master") and `02-canonical-model-integration-paths.md:38-43` (the deterministic-reverse framing)
verbatim; F11/Vezhnevets-2023, the `llm_agent_cls` seam, the mechanism-validity protocol, the example
models (`models/sugarscape.py`, `zi_traders.py`, `schelling.py`), the ports, and researchteam/C-1…C-5
inheritance all confirmed. Nuance applied: WASM/WIT is real on disk (`wit/baseagent-abm.wit`) but not
in README prose — the Sources now cite the `.wit` file. The absence of a repo-root LICENSE was
confirmed (the §6 caveat stands).

**@adversarial** — eight findings; material dispositions: (1 & 8, HIGH) rewrote integration item 5 and
added a fifth caveat to concede that the LLM-GM's narration/observation channel is an **Invariant-II**
surface the deterministic action gate does *not* protect; the claim was downgraded from "directly
answers prompt-injection exposure" to "answers *action-legality* injection only." (2, MED) added the
enumerable-action-space precondition and the tension that this is where generative expressiveness is
least needed. (4, MED) reconciled §4.1 so that "touching real systems" is *not* claimed
Concordia-unique (baseAgent's Goose harness does too); only the *GABM-framed* PhoneGameMaster is.
(5, LOW) carried the "documented, not code-verified" and ambient-authority hedge into item 6.
(6 & 7, MED/LOW) annotated the run-time/design-time and agent-level/team-level matrix cells.
- **Rule 14 note (finding 3):** the adversarial pass flagged "our model *is* the Game Master" as a
  possibly fabricated quote — but it had not read file `01`. On independent re-verification (and per
  @technical-validator), the quote **is verbatim at `01-strategy-families-review.md:166`.** Finding
  rejected as inaccurate; the quote is retained and its source (file `01`) is now explicit. Logged
  here rather than silently discarded, per Rule 14.

**@conflict-auditor** — parity checks passed (§2.2/§4.4 both list 7 shared-by-two items; §6 stays
consistent with the reversal caveat). Two real double-listings fixed: **associative memory** and
**prefabs** were each listed as both shared-by-two (§2.2/§4.4) and unique-to-Concordia (§4.1); §4.1
now carries the same "category shared, this specific form unique" disclaimer used for agentteams in
§4.3, and the matrix baseAgent memory cell was downgraded from ✅ to ◑ ("contemplated, not yet
shipped") to match §6 item 2.

---

## Sources

- [google-deepmind/concordia](https://github.com/google-deepmind/concordia) — the library (README, structure).
- [Vezhnevets et al. 2023, arXiv 2312.03664](https://arxiv.org/abs/2312.03664) — *Generative agent-based modeling … using Concordia.*
- [García Navarro et al. 2024, arXiv 2411.07038](https://arxiv.org/abs/2411.07038) — *Designing Reliable Experiments with GABM.*
- [Concordia v2.0 release note](https://www.cooperativeai.com/post/google-deepmind-releases-concordia-library-v2-0).
- [gdm-concordia on PyPI](https://pypi.org/project/gdm-concordia/).
- agentteams — local repository `README.md`, `CLAUDE.md`, `.claude/CLAUDE.md`.
- baseAgent — local repository `README.md`, `Projects/CapabilityArchitecture/`, `Projects/LLMAgentStrategies/01-strategy-families-review.md` (F11; "our model *is* the Game Master", L166), `Projects/LLMAgentStrategies/02-canonical-model-integration-paths.md` (Invariant I/II; GM reversal, L38-43; `llm_agent_cls` seam), `Projects/LLMAgentStrategies/04-mechanism-validity-protocol.md`, `models/{sugarscape,zi_traders,schelling}.py`, and `wit/baseagent-abm.wit` (WASM/WIT interface).
