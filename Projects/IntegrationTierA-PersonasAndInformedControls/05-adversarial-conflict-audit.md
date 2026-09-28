# Adversarial / Conflict / Anti-Fabrication Audit — Tier A

**Project:** IntegrationTierA-PersonasAndInformedControls
**Date:** 2026-09-28 · **Author:** baseAgent research team (Claude, Opus 4.8)
**Scope:** `01-literature-review.md`, `02-analysis-and-integration.md`, `04-executive-summary.md`
(against `00-topic-scoping-and-research-plan.md`, `docs/integration-tier-a.plan.md`,
`Projects/LLMAgentStrategies/04-mechanism-validity-protocol.md`, and
`Projects/GLOSSARY-market-and-llm-experiments.md`).

The audit runs the standard chain: `@reference-manager` (anti-fabrication) → `@technical-validator`
(repo-fact claims) → `@adversarial` (interpretation) → `@conflict-auditor` (consistency). All
findings below are applied to the deliverables; this file is the record.

---

## 1. `@reference-manager` — anti-fabrication — CLEAN

- **10 of 10** distinct BibTeX keys cited across the deliverables, **all resolve** to
  `references/bibliography.bib`: `gode1993allocative`, `smith-1962-experimental-competitive-market`,
  `gjerstad-dickhaut-1998-price-formation`, `cliff-bruten-1997-zip`, `argyle2023oneofmany`,
  `march-olsen-1989-rediscovering-institutions`, `wu2025boundary`, `larooij2025do`,
  `axtell-emergence-of-firms`, `epstein-axtell-growing-artificial-societies`.
- **No** citation, DOI, author, or year invented. No in-text author-date pair lacks a matching
  bib entry; no bib entry is cited under a wrong author/year.
- Claims without a listed source are stated as baseAgent's own reasoning or as tier-plan design
  constraints, per protocol. **Verdict: CLEAN.** (WELL-FORMED ≠ claim-verified: resolution proves
  existence, not support; DOIs remain fail-closed where the bib marks them unresolved.)

## 2. `@technical-validator` — repo-fact claims — CONFIRMED

Repo-fact assertions checked against the plan and protocol on disk:
- α / `higher_is_better=False` binding for the ZI market — CONFIRMED
  (`04-mechanism-validity-protocol.md` per-model note; plan A-1).
- GD/ZIP as the *informed* control and ZI-C as the *random* control — CONFIRMED (protocol gate 3a/3b;
  glossary "theory-null vs informed control").
- Seams: `models/zi_traders.py`, `beats_informed`, `persona_regime` mirroring `prompt_regime`,
  `LLMFirmAgent` effort grid via `request_choice`, golden-section best-response as A-3 control,
  Invariant I — CONFIRMED against `docs/integration-tier-a.plan.md`.
- Apache-2.0 adoption — CONFIRMED (repo LICENSE; `docs/baseagent-license-recommendation.report.md`;
  recent commits `cf3d74f`/`3e60928`). **Verdict: CONFIRMED.**

## 3. `@adversarial` — interpretation — NO HIGH; three MED findings applied

- **[MED-1] ZI-C ~99% efficiency stated as universal.** It is **schedule-dependent**: ~99% holds on
  symmetric/linear schedules of the A-1 type (CE=105, q\*=10) and degrades under asymmetric
  schedules (Cliff and Bruten 1997). *Applied* in `01` §1.1, `02` Implication 1, and `04` (A-1
  paragraph), with the added point that schedule-fragility is itself a reason to discriminate on α
  rather than efficiency.
- **[MED-2] Argyle et al. (2023) over-claimed as behavioral enabling result.** Argyle tested
  attitudinal/survey response distributions ("algorithmic fidelity"), not economic-action divergence
  in a market/firm setting. The survey→economic-action transfer is now marked as **baseAgent's
  inference**, and behavioral divergence is something the inter-persona-variance gate must
  *establish*, not a granted premise. *Applied* in `01` §2.1 (and §4 synthesis), `02` Implication 4,
  and `04` (A-2 paragraph). Argyle is no longer called "the enabling result" unqualified.
- **[MED-3] Executive-summary opening overstated a split literature.** The claim that the project
  "grounds" that personas "can carry genuine heterogeneity" is reworded to grounding the
  **conditions under which** personas may carry heterogeneity **and the binding risk that they may
  not** (Argyle = possible-in-principle, survey setting; Wu et al. 2025 and Larooij and Törnberg
  2025 = may collapse/worsen). *Applied* in `04` opening.
- No HIGH findings. **Verdict: NO HIGH; three MED applied.**

## 4. `@conflict-auditor` — consistency — CLEAN

- Consistent with `docs/integration-tier-a.plan.md` (A-1 keystone/metric, A-2 variance gate as the
  binding risk, A-3 effort grid + golden-section control, sequencing).
- Consistent with the S4 protocol (three gates; informed control fail-closed to `beats_informed=False`
  when absent) and the glossary (random vs informed control; α not efficiency).
- No internal contradiction across the three deliverables after the MED edits; the Apache-2.0 clause
  (finding 4 / LOW) aligns with the plan's next-step 4. **Verdict: CLEAN.**

---

## Disposition

All findings applied to the deliverables. No HIGH findings; the three MED attribution/hedging fixes
and the one LOW licensing clause are incorporated. The literature review, analysis, and executive
summary may now be relied upon at the interpretive grain, subject to the standing caveat that
citation resolution is not claim verification. The mechanical citation audit
(`scripts/claude_researchteam_bridge.sh citation-audit`) plus the doubled semantic audit remain a
pre-compilation gate.
