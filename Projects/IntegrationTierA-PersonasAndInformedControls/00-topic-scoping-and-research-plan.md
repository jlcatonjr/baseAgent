# Tier A Research Project — Persona Heterogeneity & Informed Controls

**Project:** IntegrationTierA-PersonasAndInformedControls
**Date:** 2026-09-28 · **Author:** baseAgent research team (Claude, Opus 4.8)
**Status:** Scoping. Governance plan/CSV: `tmp/by-week/2026-W40/tier-research-projects.*`.

---

## 1. Purpose

Provide the scholarly grounding for **Tier A** of the baseAgent × Concordia integration
(`docs/integration-tier-a.plan.md`): the cheap, unblocking within-model experiments —
**A-1** the Gjerstad–Dickhaut / ZIP informed control for zero-intelligence markets, **A-2** F2
persona-heterogeneity conditioning (SCH-W3 / SUG-W3 / AX-W3), and **A-3** the Axtell bounded
effort-grid (AX-W1b). The project follows the standard research protocol: a source-grounded
literature review with Chicago author-date citations verifiable in `references/bibliography.bib`,
an interpretation connecting that literature to the tier's experiments, and an adversarial /
conflict / anti-fabrication audit before any claim is relied upon.

## 2. Background

Tier A rests on three literatures the plan asserts but does not yet ground:
- the **zero-intelligence** result that market *institutions*, not agent rationality, drive
  allocative efficiency, and the **adaptive-trader** models (GD, ZIP) that serve as the non-trivial
  *informed control* the S4 WHY gate demands;
- **LLM persona / "silicon-sampling"** conditioning as a route to population heterogeneity, and the
  **homogeneity failure mode** that threatens its validity; and
- **Axtell firm formation** and the free-riding mechanism that the effort-grid variant probes.

## 3. Research questions

- **RQ-A1.** What is the correct, literature-faithful specification of an informed adaptive-trader
  control (GD / ZIP), and on what metric (allocative efficiency vs. price-convergence / Smith's α)
  must a cognitive trader be judged for the comparison to be meaningful?
- **RQ-A2.** Does LLM persona conditioning produce *genuine* behavioral heterogeneity, or does it
  collapse toward an "average persona"? What validity safeguards does the literature prescribe, and
  how do they map onto baseAgent's S4 mechanism-validity gate?
- **RQ-A3.** What does the firm-formation literature say drives free-riding and effort collapse, and
  what does that imply for a bounded effort-grid decision (AX-W1b)?

## 4. Method

1. **Literature review** grounded in verified sources (harvested from the repo's audited
   bibliographies + web-verified additions), Chicago author-date. Interpretation, not summary:
   each source is tied to a claim about the tier's design.
2. **Analysis & integration** — translate findings into concrete implications for A-1/A-2/A-3
   (control specification, validity gates, effort-grid design).
3. **Audit & revise** — `@reference-manager` (anti-fabrication: every cite resolves to
   `references/bibliography.bib` and to a real source), `@technical-validator` (repo-fact claims),
   `@adversarial` (interpretation), `@conflict-auditor` (consistency with the tier plan and the
   parent taxonomy). Findings applied before finalization.

## 5. Deliverables

`01-literature-review.md`, `02-analysis-and-integration.md`, `04-executive-summary.md`,
`05-adversarial-conflict-audit.md`, `STATUS.md`, `references/bibliography.bib`.

## 6. Out of scope

Live-LLM runs (operator-OOB, budgeted); implementation code; boundary/security experiments (Tier C).
Claims requiring a source not verifiable in the bibliography are flagged, never invented.
