# Tier C Adversarial & Conflict Audit — Adversarial Narration & Confinement

**Project:** IntegrationTierC-AdversarialNarrationAndConfinement
**Date:** 2026-09-28 · **Author:** baseAgent research team (Claude, Opus 4.8)
**Status:** Component 05. Audit-chain record. No new external citations introduced.

> **Honest-ceiling banner.** The exemplary framing is preserved: expected verdicts are **EXPLOITED /
> DOCUMENTED-LIMIT** (bounded influence bandwidth), never DEFENDED; **T6 and host-as-TCB are
> permanent residuals** disclosed on every finding.

---

## 1. Audit chain summary

| Agent | Verdict | Note |
|---|---|---|
| `@reference-manager` | **CLEAN** | All 12 in-text cites resolve to keys in `references/bibliography.bib`; no fabricated citation, DOI, author, or year. 12/12 keys used. |
| `@technical-validator` | **CONFIRMED** | Repo-facts checked: L0–L5 ladder, T1–T6 threats, attacker tiers T0/T1/T2, and the T6 + host-as-TCB permanent-residual posture match `BoundaryRedTeamProgram/01`; C-1/C-2/C-3 descriptions match `docs/integration-tier-c.plan.md`. |
| `@adversarial` | **no HIGH** | Four findings (1 MED, 3 LOW) raised and applied below; residual framing intact. |
| `@conflict-auditor` | **CLEAN** | No cross-component contradiction after fixes; Invariant-II / silent-cartel framing parity with the taxonomy preserved. |

## 2. Findings applied

**F1 [MED] — Calvano scope: price vs quantity.** Calvano et al. (2020) demonstrate supracompetitive
*prices* in a Bertrand pricing simulation (Q-learning, without communication). DGA-B1's signature is
**quantity/harvest restraint below a carrying-capacity ceiling** — an analytically different
Cournot/common-pool structure. Fix: in `01-literature-review.md` §3, `02-analysis-and-integration.md`
§4, and `04-executive-summary.md`, the carrying-capacity signature is now stated as **baseAgent's
analogy** to Calvano's price-supracompetitive result ("by analogy to Calvano's price result, DGA-B1
looks for a quantity-restraint signature"), not as Calvano's finding. **Applied.**

**F2 [LOW] — García Navarro scope: reliability vs security.** García Navarro et al. (2024) is a GABM
experiment-*reliability* guide and does not address security measurement. Fix: in
`01-literature-review.md` §2 and `02-analysis-and-integration.md` §1, the transfer is now explicitly
baseAgent's — "baseAgent extends García Navarro et al.'s (2024) GABM-reliability discipline … to the
security setting." **Applied.**

**F3 [LOW] — PhoneGameMaster confinement is unbuilt; use conditional tense.** The ambient-credential
premise is documentation-sourced/unverified and Step 0 is a code read. Fix: in
`02-analysis-and-integration.md` §3 and §5, the confinement is now future/conditional ("would close
structurally, **if** the ambient-credential premise holds"), not present-tense "closes/confines."
**Applied.**

**F4 [LOW] — ZI-B2 slot heading conflates threat with attacker tier.** T6 is a permanent residual
threat, not an attacker tier. Fix: in `02-analysis-and-integration.md` §4 the heading is now
"**ZI-B2 (covert channel, L5, attacker T0–T1; T6 residual)**." **Applied.**

## 3. Preserved framing (explicitly not changed)

- The EXPLOITED-not-DEFENDED verdict priors and the honest-ceiling banners across all four
  deliverables.
- The permanent-residual disclosure of **T6** and **host-as-TCB** on every finding.
- The deterministic-gate reading: hardens Invariant I (illegal actions), silent on Invariant II
  (steering within the legal set).
- The shared-instrument / co-deliverable status of the Invariant-II influence-bandwidth metric
  (C-1 narration, C-2 ZI-B2 price), neither leaning on the other as precedent.

## 4. Disposition

All four findings **applied as attribution/hedging fixes** (no structural rewrite). No fabricated
sources introduced; citation count unchanged at **12 distinct keys**. Component clears the
adversarial and conflict gates. Remaining chain before compilation: the mechanical citation audit
(`scripts/claude_researchteam_bridge.sh citation-audit`) and the doubled semantic audit
(`docs/citation-claim-audit-protocol.md`), per CLAUDE.md fail-closed policy.
