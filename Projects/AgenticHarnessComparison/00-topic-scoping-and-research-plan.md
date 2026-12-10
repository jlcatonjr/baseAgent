# Topic Scoping and Research Plan: Agentic Harnesses vs. agentteams

Prepared by: Claude Code (ResearchTeam topic-scoping-expert / primary-producer roles, baseAgent)
Date: 2026-09-03
Citation style: Chicago Author-Date (17th edition)
Status: **Phase-0 scoping draft.** Binds later phases; itself subject to `@adversarial` and
`@conflict-auditor`. External-framework claims are deferred (see §5, §7).

---

## 0. Research question

> Among contemporary agentic harnesses and multi-agent systems, which provide the features that
> **agentteams** provides, and how do they compare on **security**, **division of labor**,
> **structured coordination**, and the further features agentteams treats as first-class?

The unit of comparison is the **feature/mechanism**, not a product ranking. The deliverable is a
mechanism-level map: for each agentteams feature, whether a comparable mechanism exists in each
surveyed system, what form it takes, and where the designs genuinely differ.

> **RQ framing caveat (folded from the `@adversarial` audit, 2026-09-03).** The question as posed —
> "which systems provide the features *agentteams* provides" — presupposes agentteams' feature set
> as the axis list, which strawmans systems that optimize for things agentteams has no column for
> (emergent/stateful coordination, model-agnostic graph execution, latency/cost). The rubric is
> therefore made **two-sided**: §3 adds **D5**, a required open dimension where each surveyed system
> nominates ≥1 capability agentteams lacks, and §4 adds an **overhead/cost** treatment so "has the
> feature" is not silently equated with "better."

## 1. Why this is a research project and not an opinion

agentteams is the home infrastructure of this repository, so the central methodological risk is
**self-referential bias** (plan §8, R1): describing agentteams generously and competitors
thinly. The project defends against this three ways:

1. **Neutral, mechanism-level dimensions** defined *before* any system is scored (§3).
2. **Symmetric verification bar.** agentteams claims are grounded in on-disk repo files
   (`[INTERNAL]`, verifiable by a reader); external claims are held to the ResearchTeam
   anti-fabrication standard (peer-reviewed / official docs, read where fetchable, stamped).
3. **agentteams gaps are in scope.** Where a surveyed system does something agentteams does not
   (or does better), that is a finding to record, not to suppress.

## 2. Definitions (fix the terms before comparing)

- **Agentic harness** — a runtime that drives one or more LLM-backed agents through a
  tool-use / act / observe loop, mediating the agent's access to tools, files, and network.
- **Multi-agent system (MAS)** — a harness that coordinates two or more distinct agent roles
  toward a shared task, with some mechanism for routing work between them.
- **agentteams** — the agent-infrastructure generator used by this repository (installed as
  `agentteams` 1.0.0rc6; ref: `python -m pip show agentteams`). It *generates and governs* a team
  of role-specialized agents plus the constitutional, security, coordination, and
  citation-integrity machinery around them. Its runtime governance surface is what this project
  compares. Feature source of record: this repository (`CLAUDE.md`, `.claude/CLAUDE.md`,
  `.github/agents/**`, `.github/agents/references/**`).

## 3. Comparison dimensions (D1–D4) — fixed before scoring

The dimensions and their agentteams referents are inventoried with path citations in
`01-agentteams-feature-inventory.md`; summarized here as the comparison rubric.

- **D1 — Security.** Instruction-authority ordering vs. fact-authority ordering; a final HALT
  primitive; capability declarations as binding limits; signed, scoped, time-/use-bounded waivers;
  decision signing / fail-closed authorization; destructive-and-cross-repo clearance; treating all
  *read* content as inert data (prompt-injection stance).
- **D2 — Division of labor.** Role specialization: how many distinct roles, how their
  responsibilities and tool capabilities are declared and bounded, and whether roles are
  first-class artifacts or ad-hoc prompts.
- **D3 — Structured coordination.** How work is routed and sequenced: an orchestrator/router; a
  required plan + machine-readable step ledger; dependency/parallelization analysis; mandatory
  consistency closeout; escalation and cross-orchestrator channels.
- **D4 — Other features worthy of comparison.** (a) anti-fabrication citation/claim auditing;
  (b) generated/living agent infrastructure with preserved-vs-regenerated regions; (c)
  cross-framework portability (adapters for Claude Code / Copilot); (d) memory and code retrieval
  indices; (e) provenance/reproducibility (decision + security logs, work summaries from plan
  artifacts and git).

- **D5 — Each system's own optimization target (competitor-nominated, symmetry axis).** For each
  surveyed system, record ≥1 capability it treats as first-class that agentteams lacks a column for
  (e.g. stateful graph execution, emergent multi-agent dialogue, model-agnosticism, low-latency
  handoffs). This axis exists so the map is not purely agentteams-shaped; agentteams is scored
  **Absent/weak** on these where that is true, symmetrically with how competitors score on D1–D4.

Each surveyed system will be scored per sub-mechanism as: **Native-Enforced** (a first-class
mechanism the runtime actually *enforces* in code), **Native-Declared** (a first-class mechanism
that exists only as instruction/convention the agent is asked to follow, with no runtime
enforcement), **Composable** (achievable by assembling the framework's primitives),
**Library-dependent** (needs an external add-on), or **Absent** — with a source for each judgment.

> **Enforced-vs-declared split (folded from `@adversarial`, 2026-09-03).** Comparing agentteams'
> *prose constitution* (C-1..C-5, Rules 8–10 — mostly instructions to the agent) against a
> competitor's *runtime-enforced guardrail code* as if both were "Native" is a category error. The
> inventory's own "Kind" column already flags most agentteams D1/D3 items as *Policy*; only D1.5
> (`enforce_decision_signing`) shows on-disk enforcement. The Enforced/Declared distinction must be
> applied to **every** system, agentteams included, before scoring — not deferred to Phase 3.

## 4. Scoring rubric (applied in Phase 3, defined now)

For every (system × sub-mechanism) cell: a level from the five above, a one-line mechanism
description, and a citation. **No cell is filled from memory.** A cell with no verifiable source is
left `UNVERIFIED`, never guessed. This rubric is frozen here so Phase 3 cannot redefine it to flatter
any system.

**Overhead is scored, not assumed away (folded from `@adversarial`, 2026-09-03).** For each
governance mechanism, Phase 3 also records its **cost/ceremony** (e.g. 37 role files to maintain;
mandatory plan+CSV on every ≥2-step request; per-step re-audit loops; closeout gates). A leaner
harness that deliberately omits a mechanism is scored **"Absent — by design"**, distinct from
**"Absent — gap"**; the map must not read the absence of ceremony as a defect by default.

## 5. Comparison universe (candidate systems — final set fixed in Phase 2)

Selection criterion: a system enters the comparison only if it plausibly provides **≥1 of D1–D4**,
so comparisons are like-for-like. Candidate groups (to be confirmed/pruned against source
availability in Phase 2 — **none characterized here**):

- **Multi-agent orchestration frameworks:** LangGraph; Microsoft AutoGen / AG2; CrewAI; MetaGPT;
  OpenAI Agents SDK (and its Swarm predecessor).
- **Single-harness agent runtimes:** the Claude Agent SDK; Claude Code; GitHub Copilot's agent
  surface.
- **Governance / guardrail layers:** capability-security and POLA sandboxes already surveyed in
  `Projects/SecurityPOLA/` (reused for D1, not re-surveyed).

> ⚠️ **NOT-YET-GROUNDED.** The names above are the *research target list*, not claims about those
> systems. Nothing about what any of them does is asserted until Phase 2 verifies it against
> official documentation or primary sources, with a fetch date. This mirrors the
> CapabilityArchitecture → SecurityPOLA placeholder-grounding pattern.

## 6. Methodology

1. **Baseline first (done, Phase 1).** Inventory agentteams' mechanisms from on-disk sources so the
   rubric is anchored to something concrete and checkable.
2. **Literature/documentation review (Phase 2).** For each candidate system, locate official docs
   and any primary literature; verify existence and read for the specific mechanism; record fetch
   dates; prune the universe to systems with adequate sourcing.
   **Break the grounding-density gradient (folded from `@adversarial`, 2026-09-03).** Because
   agentteams was inventoried first, in full mechanism detail, from easy-to-open local paths, while
   competitors are network-gated and prunable, agentteams cells will otherwise be dense and
   competitor cells sparse — a completeness gradient that *reads as* superiority. Mitigation: Phase 2
   must survey **at least one competitor to equal mechanism depth** (a full D1–D5 pass, not a
   headline) **before** the Phase-3 rubric is applied, and any dimension where competitor sourcing
   stays thin is reported as a *sourcing limitation of this study*, not as a capability gap of the
   system.
3. **Comparative analysis (Phase 3).** Fill the (system × sub-mechanism) matrix under the §4 rubric;
   write the dimension-by-dimension discussion; record where agentteams is behind (inventory gaps
   G1–G3) and where competitors lead on D5.
4. **Conclusion + executive summary (Phase 4).** Synthesize the parity map; state the honest
   position of agentteams; note threats to validity.

## 7. Audit gates (binding on every phase)

- **This scoping doc** → `@adversarial` (presupposition/bias) + `@conflict-auditor` (consistency,
  incl. Constitutional Core and cross-project).
- **Phase 2** → `@reference-manager` fail-closed verification; every external source stamped; the
  2-fold citation/claim audit (`docs/citation-claim-audit-protocol.md`).
- **Phase 3** → adversarial re-audit of scoring for bias; claim/source audit.
- **Phase 4 / any compile** → unresolved citation/claim findings **block compilation** (fail-closed
  per project Rule 6). Well-formed ≠ non-fabricated.

## 8. Out of scope

- Performance/benchmark racing of the systems (latency, token cost) — this is a governance-feature
  comparison, not a benchmark.
- Endorsement or ranking for procurement. The output is a mechanism map, not a recommendation.
- Re-doing the SecurityPOLA literature review; D1 cites it.

## 9. Deliverables and naming

| # | File | Phase |
|---|------|-------|
| 00 | `00-topic-scoping-and-research-plan.md` | 0 (this) |
| 01 | `01-agentteams-feature-inventory.md` | 1 |
| 02 | `02-literature-review.md` | 2 (deferred) |
| 03 | `03-comparative-analysis.md` | 3 (deferred) |
| 04 | `04-conclusion-and-executive-summary.md` | 4 (deferred) |
| — | `references/bibliography.bib`, `references/roadmap.md` | supporting |
