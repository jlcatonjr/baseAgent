# Tier B Implementation Plan — Flagship Modeling (baseAgent × Concordia integration)

**Date:** 2026-09-28 · **Author:** baseAgent (Claude, Opus 4.8) · **Status:** Plan for operator review.
**Parent:** `docs/baseagent-concordia-agentteams-model-development.report.md` §5 Tier B.
**Governance:** each cell opens its own Rule-9 plan + `steps.csv`; DGA-B2 and any boundary tier additionally
need an `@security` clearance row.
**Audit:** @technical-validator (corrected `delegate_child` to a `ModelAccess` method; other seams
confirmed), @adversarial (no HIGH; effort framing made honest — two new seams over a shared scaffold, not
"mostly existing plumbing"), @conflict-auditor (dependency parity with Tiers A/C) — all findings applied.

Tier B = the **flagship modeling development**. Honest scope: it is **two new seams over one shared
scaffold, plus a memory store** — (i) a new **P7 stateful-harness scaffold** (P7 has no builder today),
(ii) a new **per-agent-LLM decision path inside the two-good exchange GA** (DGA has no P2 branch), and
(iii) the associative-memory store/component that rides on (i). The *capability* plumbing it reuses
(grant/attenuate/`delegate_child`) is tested and real; the *seams* are new. It builds the first *stateful*
(P7) augmented-agent capability and the first *agentic-with-harness distributed-GA*. All of it lives in the
**Python, augmented tier only**.

---

## Non-negotiable constraint conformance

| Constraint | How Tier B conforms |
|---|---|
| **Augmented tier only, Python-first** | B-1 (memory) and B-2 (DGA-W3) are Python/augmented-tier. The plain fast path and native ports gain nothing and pay nothing. |
| **Bounded, parseable choice only** | B-2's per-agent decision remains a `request_choice` over a host-enumerated set; the memory in B-1 conditions the prompt but the *action* stays a bounded choice. No free-form proposal reaches the gate. |
| **Resolve licensing before vendoring** | B-1 ports Concordia's associative-memory *design*; B-2 uses Concordia agents as cognition. Under Apache-2.0 (license report) both may vendor Concordia code; **do not vendor until the license is adopted.** |
| **Invariant II is now in play** | Memory (B-1) is exactly where **Invariant II leaves the model** — the memory content is unvalidated LLM-authored state. It must be carried as a capability-scoped, revocable handle and argued safe at the institution level, not trusted. This is the bridge to Tier C. |
| **S4 validity / RAN-critical** | B-2 is the highest fallback-storm / budget-exhaustion risk in the whole program; the S4 **RAN** gate is load-bearing here. |

---

## Research grounding (updated 2026-09-28)

Grounded by the research project **`Projects/IntegrationTierB-StatefulAndEvolutionaryCognition/`** (15
verified sources; audit chain clean). Findings that refine this plan:

- **B-1 memory design confirmed, believability ≠ safety.** Park et al.'s (2023) memory-stream + retrieval
  + reflection is the design template, but their *believability* result is **not** a safety result — the
  stored text is uninspected LLM-authored state (Invariant II). The capability wrap (attenuated, revocable
  handle) is grounded in the object-capability lineage (Dennis and Van Horn 1966; Miller 2006; the
  "least authority"/POLA reframing is Miller's, while Saltzer and Schroeder 1975 give least *privilege* and
  complete mediation). The macaroon offline-attenuation vs use-time-revocation trade-off is **baseAgent's
  reading** of Birgisson et al. (2014), not a claim that paper makes.
- **B-2 scientific basis is a hedge, not a settled premise.** The market-as-distributed-GA identity is the
  *as-yet-unrefereed mapping proposed by Johnson et al. (2025)* (working paper), which B-2 **tests** — it
  is a framing choice, not established fact. Whether *informed* variation beats *blind* variation under
  market selection is the open question (Alchian 1950; Holland 1962; Hayek 1945).
- **Anti-Hayekian homogenization is a reportable finding, not a bug.** A shared LLM prior may homogenize
  the distributed population, contradicting Hayekian distributed discovery (Hayek 1945); this is grounded
  as an *experiment to run and report*, not a defect to hide.
- **Planning-stage caveat reinforced:** Valmeekam et al. (2023) show LLMs are poor autonomous planners
  absent external verification — a hard ceiling on what per-agent cognition may be credited with.

---

## B-1 · F4 associative memory as a POLA capability (the first P7 seam)

*(= parent report §5 item 5; sequenced first here — see Next steps #2.)*

- **Goal.** Realize baseAgent's contemplated-but-unshipped **F4 memory family** by porting Concordia's
  embedder-backed **associative memory** design, wrapped as an **attenuated, revocable capability handle**.
  This is the first genuine **P7 (stateful harness)** seam — and the prerequisite for F5 (reflection) and
  F6 (planning) later.
- **Seam / attach point (capability plumbing existing; P7 builder new).** `augment/manager.py`
  `CapabilityManager.grant(..., budget=…)` + `caveat.py` attenuation are tested and reused as-is; the
  `llm_agent_cls` per-agent seam exists. But `augment/backends/augmented_goose_backend.py` is only the P7
  *attach point* — **P7 has no builder**, so this item builds the first stateful harness, not merely wires
  an existing one.
- **What to build.** (1) A memory store + text embedder exposed as a **capability**: the store/embedder is
  handed in as a scoped, budgeted, revocable handle (never ambient), so an agent's *recall itself* is
  capability-scoped. (2) A memory component conditioning the described-index prompt. (3) Python/augmented
  tier only, behind an **optional extra** so plain installs stay lean (no embedder dependency by default).
- **Effort.** Medium–high (new stateful component + capability wrapping + dependency isolation).
  **Dependencies.** Benefits from an explicit P7 harness scaffold (see planning insight). **Spend.**
  Live-LLM + embedder calls, budgeted.
- **Done when.** An augmented agent in one canonical model recalls past observations through a
  capability-scoped handle; revoking the handle degrades recall to none (fail-closed), demonstrated by a
  test mirroring `tests/test_augment.py`'s revoke pattern.
- **Risk.** (a) Embedder dependency weight — isolate as an extra. (b) **Invariant II**: the memory is
  uninspected LLM-authored state; it must not be treated as trusted — its safety argument is deferred to
  the institution level and is the *subject* of Tier C's narration-poisoning probe.

## B-2 · DGA-W3 · per-agent LLM cognition inside the distributed-GA

*(= parent report §5 item 4; sequenced after B-1 — see Next steps #2.)*

- **Goal.** Run the first **genuinely agentic-with-harness GA**: a reproducing two-good Sugarscape
  population whose agents carry **per-agent LLM trade/movement decisions** *and* reproduce/mutate/herd.
- **Existing seam (the necessary half).** `ModelAccess.delegate_child(child_id, *, budget, token_id=…)`
  — a method on the *handle*, which calls `CapabilityManager.delegate(...)` under the hood — with
  parent-debited budget and monotonic caveat narrowing (`augment/manager.py:143`, tested in
  `tests/test_capability_inheritance.py`) supplies the **scoped, budgeted, revocable born-child
  `model-access` grant** that the POLA discipline requires for a dynamically-born child. (The handle only
  *names* authority it already holds; the manager remains the TCB — the very distinction this seam relies
  on.)
- **The new seam (the sufficient half — the real work).** DGA is a **P2** registry cell whose `AVAILABLE`
  set **withholds P2** (`experiments/harness/provenance.py`; `_build_dga` has no P2 branch). So the bulk of
  B-2 is **building a new per-agent-LLM decision seam inside the two-good exchange GA** — today per-agent
  LLM decisions and the GA are mutually exclusive. The born-child grant is **necessary but not
  sufficient**; budget B-2 as a new-seam build, not a plug-in.
- **Cognition supplier.** Concordia's population-scale generative agents (persona/component vocabulary from
  Tier A / B-1) are the natural per-agent cognition; baseAgent's plain/augmented tiering keeps a mostly-plain
  population affordable with a few generative actors.
- **Effort.** High (new decision seam × the GA's reproduction/mutation/herding phases). **Dependencies.**
  B-1's capability-handle discipline; Tier A's persona content; the shared P7 scaffold. **Spend.**
  Live-LLM at population scale — **the most expensive item in Tiers A–B**; RAN-critical.
- **Done when.** A reproducing population runs with per-agent LLM decisions under budgeted child grants;
  the S4 **RAN** gate confirms the tier actually decided (did not fallback-storm), then MOVED/WHY are
  assessed on the DGA search dynamics.
- **Risk.** (a) **Budget-exhaustion / fallback storms** as the population grows — the born-child budget
  arithmetic must conserve aggregate authority; test the parent-debited transfer under reproduction load.
  (b) Per-agent cognition may *collapse* the DGA (homogenization) rather than enrich it — that is itself a
  reportable finding, gated by RAN first.
- **Flagship reading.** DGA-W3 is the substrate for the **silent-cartel** political-economy study (Tier C
  DGA-B1): a cognitively coordinated population holding itself *below* carrying capacity to preserve rents.

---

## Sequencing

```
B-1 (F4 memory + P7 scaffold) ──> B-2 (DGA-W3: new decision seam, reuses the P7 scaffold + capability discipline)
        ^                               ^
   Tier A persona content ──────────────┘  (both consume the reusable persona library)
```

B-1 precedes B-2: both need the same **stateful P7 harness scaffold** and the same capability-handle
discipline, and it is cheaper to build that once for memory (B-1) and reuse it for the DGA decision seam
(B-2) than to build the harness twice.

## Cost & operational notes

- Both items are live-LLM, operator-OOB, budgeted; B-2 is population-scale — model the spend before running.
- ≥6 seeds, distributions not single numbers; report the S4 `MechanismReport` verdict, never one number.
- B-2's born-child grants must be exercised under the tested delegation arithmetic; add a load test for
  budget conservation under reproduction.

---

## Next steps (informed by planning)

1. **Extract a shared "P7 stateful harness" scaffold as its own first sub-task, with its own estimate.**
   Planning reveals B-1 and B-2 both depend on the same missing piece (a stateful, capability-scoped
   augmented-agent harness above the single-call seam). Build it once; it also unlocks F5/F6 later. This is
   the true unlock of Tier B and should carry a **separate medium-effort estimate** in the Rule-9 plan —
   it is not free inside B-1, even though B-1 is the cheapest vehicle to stand it up.
2. **Re-sequence: B-1 before B-2, deliberately.** The earlier report listed memory *after* DGA-W3; planning
   shows the harness dependency runs the other way — memory (B-1) is the cheaper vehicle to stand up and
   validate the P7 scaffold that B-2 then reuses.
3. **DGA-W3 is a new-seam build, not a grant wiring.** Re-scope any downstream estimate: `delegate_child`
   is done and tested, but the per-agent-LLM decision path in the two-good GA does not exist. Open its
   Rule-9 plan around *that* seam.
4. **Invariant II becomes real here and hands off to Tier C.** B-1's memory is the first uninspected
   LLM-authored state in a baseAgent model; its safety cannot be argued at the per-call gate. This is
   precisely the surface Tier C's narration-poisoning probe measures — Tier B *creates* what Tier C
   *tests*. Coordinate the two plans.
5. **Budget model owed before B-2 spend.** Produce a population-scale cost projection (agents × ticks ×
   calls × model price) and an S4 RAN pre-check on a tiny run before authorizing the full B-2 budget.
6. **Licensing gate:** B-1/B-2 may *vendor* Concordia only after Apache-2.0 (or another compatible license)
   is adopted; until then, restrict to design-porting and arm's-length calls.
