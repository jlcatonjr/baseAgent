# Tier C Research Project — Adversarial Narration & Confinement

**Project:** IntegrationTierC-AdversarialNarrationAndConfinement
**Date:** 2026-09-28 · **Author:** baseAgent research team (Claude, Opus 4.8)
**Status:** Scoping. Governance plan/CSV: `tmp/by-week/2026-W40/tier-research-projects.*`.

---

## 1. Purpose

Provide the scholarly grounding for **Tier C** of the baseAgent × Concordia integration
(`docs/integration-tier-c.plan.md`): the security program — **C-1** the narration-poisoning probe
(the first experiment on Invariant II, the behavioral-authority channel), **C-2** the covert-channel
(ZI-B2) and silent-cartel (DGA-B1) flagships enriched with dialogue, and **C-3** the confused-deputy
confinement of Concordia's real-API PhoneGameMaster, with agentteams Rule-15 portfolio governance.
The project follows the standard research protocol (source-grounded review, interpretation,
audit/revise).

## 2. Background

Tier C draws on four literatures:
- **Indirect prompt injection** and the LLM-agent threat taxonomy (OWASP LLM Top 10, MITRE ATLAS) —
  the attacker model for poisoning the observation/narration channel;
- the **confinement problem and covert channels** — the classical frame for bounding an uninspected
  side channel (the price stream, the narration stream, the LLM endpoint T6);
- **object-capability confinement** — least authority, the confused deputy, and attenuable
  credentials — for wrapping real-API access; and
- **GABM validation methodology** — the epistemic discipline that keeps a security *measurement*
  honest (bounded bandwidth, not a false DEFENDED).

## 3. Research questions

- **RQ-C1.** What does the prompt-injection literature establish about an LLM steering another
  agent's behavior through *content it reads* (indirect injection), and how should the influence of a
  poisoned narration channel be measured rather than merely asserted?
- **RQ-C2.** What does the confinement / covert-channel literature prescribe for *bounding* a channel
  that cannot be closed (Invariant II narration; the T6 LLM endpoint), and how is channel bandwidth
  defined and estimated?
- **RQ-C3.** What does the object-capability literature say about the confused deputy and ambient
  authority, and how does it justify confining PhoneGameMaster real-API access with attenuated,
  revocable handles?

## 4. Method

As in Tiers A/B: verified-source literature review (Chicago author-date), interpretation tied to the
C-1/C-2/C-3 experiments, and the full audit chain, with special attention to *not* overclaiming a
defense the mechanism cannot deliver (the expected outcome is bounded-bandwidth / DOCUMENTED-LIMIT,
not DEFENDED).

## 5. Deliverables

`01-literature-review.md`, `02-analysis-and-integration.md`, `04-executive-summary.md`,
`05-adversarial-conflict-audit.md`, `STATUS.md`, `references/bibliography.bib`.

## 6. Out of scope

Running the boundary experiments (operator-OOB, `@security`-cleared, budgeted); implementation of the
confinement wrap or the Rule-15 runtime component; the permanent residuals T6 and host-as-TCB are
reported as bounded-never-closed, never as solved. Unverifiable claims are flagged, not invented.
