# Tier B — Adversarial & Conflict Audit

**Project:** IntegrationTierB-StatefulAndEvolutionaryCognition
**Date:** 2026-09-28 · **Author:** baseAgent research team (Claude, Opus 4.8)
**Scope:** `01-literature-review.md`, `02-analysis-and-integration.md`, `04-executive-summary.md`, `STATUS.md`.

---

## Audit chain summary

| Stage | Agent | Verdict |
|---|---|---|
| Anti-fabrication | `@reference-manager` | **CLEAN** — all 15 citations resolve in `references/bibliography.bib`; no invented citation, DOI, author, or year; no `[source needed]` flags outstanding |
| Technical accuracy | `@technical-validator` | **CONFIRMED** — repo-facts verified (below) |
| Adversarial critique | `@adversarial` | **No HIGH** after the two MED attribution fixes below were applied |
| Consistency | `@conflict-auditor` | **CLEAN** — cross-deliverable claims consistent (01/02/04 now uniform on the market-as-GA and macaroon hedges) |

## Reference-manager (anti-fabrication) — CLEAN / 15 citations resolve

Distinct keys cited, all present in `references/bibliography.bib`: `park2023generative`, `li2023econagent`, `shinn2023reflexion`, `yao2022react`, `valmeekam2023planning`, `Miller2006`, `MillerYeeShapiro2003`, `DennisVanHorn1966`, `Birgisson2014`, `johnson-et-al-market-algorithm-as-distributed-genetic-algorithm`, `hayek-use-of-knowledge-in-society`, `alchian-uncertainty-evolution-economic-theory`, `holland-outline-logical-theory-adaptive-systems`, `vezhnevets2023generative`, `SaltzerSchroeder1975`. No out-of-bibliography key appears. WELL-FORMED ≠ claim-verified; this stage confirms resolvability, not truth of the underlying claims.

## Technical-validator — repo-facts CONFIRMED

- **`delegate_child` is a `ModelAccess` method** on the handle, calling `CapabilityManager.delegate(...)` under the hood with parent-debited budget and monotonic caveat narrowing (`augment/manager.py`, tested in `tests/test_capability_inheritance.py`) — as stated in 01/02.
- **DGA withholds P2**: the registry cell's `AVAILABLE` set is `{P0, P3, P4, P5, P6}` — it does **not** include P2 (`experiments/harness/provenance.py`; `_build_dga` has no P2 branch). The deliverables' claim that "per-agent LLM decisions and the GA are mutually exclusive today" and that B-2's bulk is a **new per-agent-LLM decision seam** (not grant wiring) is accurate.
- **P7 has no builder** today; `augmented_goose_backend.py` is the attach point only — consistent with the deliverables framing B-1 as building the first stateful harness.
- Handle-vs-TCB distinction (handle only *names* authority; manager remains TCB) correctly represented.

## Adversarial — findings applied (2 × MED, 1 × LOW); no HIGH remaining

**[MED-1] Market-as-GA identity was stated too strongly (01, RQ-B3).** The claim that the two-good Sugarscape population *is* a GA presented an **unpublished, unrefereed, no-DOI working paper's proposal** (Johnson et al. 2025 — plausibly the team's own) as a settled premise.
*Fix applied:* 01 RQ-B3 now frames it as the "(as-yet unrefereed) mapping *proposed* by Johnson et al. (2025)" that **B-2 tests** rather than assumes; the population is "*read as* a GA" under that mapping. 02 §3 aligned ("proposed, unrefereed market-as-GA mapping"); 04 already hedged to "the frame … unpublished working paper." Cross-deliverable now consistent.

**[MED-2] Macaroon attenuation-vs-revocation tension mis-attributed to the source (01 RQ-B2; 02 §2).** The text read as if Birgisson et al. (2014) *assert* an unsolved tension. The paper primarily *offers* revocation mechanisms (revocation / third-party caveats, short-lived mint-and-refresh).
*Fix applied:* both passages now state that Birgisson et al. (2014) *offer* revocation mechanisms and explicitly attribute the offline-attenuation / prompt-revocation trade-off to **baseAgent's reading** ("baseAgent reads … out of the Birgisson et al. design"), noting each remedy reintroduces a use-time check or mint round-trip. The 01 synthesis line was reworded to match.

**[LOW-1] "least authority"/POLA mis-attributed to Saltzer & Schroeder (01 RQ-B2; 02 §2, §3).** Saltzer and Schroeder (1975) coined "least *privilege*"; "least authority"/POLA is the object-capability reframing (Miller 2006).
*Fix applied:* Saltzer and Schroeder (1975) is now cited only for **least privilege / complete mediation**; **least authority / POLA** is attributed to Miller (2006). Corrected at 01 §RQ-B2, 02 §2 (attenuation bullet), and 02 §3 (born-child grant).

*Adversarial residual:* the honest-scope framing (Invariant II leaves the model at memory; born-child grant necessary-but-not-sufficient; anti-Hayekian homogenization as a *reportable finding* not a bug; science left falsifiable) was checked and stands — no overclaim of a "win." No HIGH findings.

## Conflict-auditor — CLEAN

Cross-deliverable consistency verified after fixes: the market-as-GA hedge, the macaroon-tension attribution, and the least-privilege-vs-least-authority split now read uniformly across 01, 02, and 04. Repo-facts in 01/02 match the technical-validator record. No internal contradictions.

## Disposition

All applied fixes were **attribution/hedging edits, not rewrites**; substantive argument unchanged. Distinct citations: **15**, all resolving. Mechanical citation audit (`scripts/claude_researchteam_bridge.sh citation-audit`) and the doubled semantic audit (`docs/citation-claim-audit-protocol.md`) remain owed before compilation (fail-closed).
