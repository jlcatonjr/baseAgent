# Plan — compare AgenticCapital ⇄ LLMAgentStrategies, audit/revise, recommend reconciliation

**Slug:** `agenticcapital-llmstrategies-reconciliation` · **Week:** 2026-W36 · Claude (Opus 4.8) · Rule-9.

**Ask.** Put `Projects/AgenticCapital/` in conversation with `Projects/LLMAgentStrategies/`; determine
whether they duplicate work; write a comparison report; audit and revise it; recommend reconciliation.

## Findings that ground the report (from the review)
- AgenticCapital = Lean/Agda machine-checked formal layer for a ZIT **uniform-price call auction with
  endogenous entry/exit** (carrying capacity, Alchian selection, 2×2 incl. "LLM cells"). No harness code.
- LLMAgentStrategies = arXiv-grounded LLM-integration taxonomy + POLA integration paths + S4
  mechanism-validity protocol, over three canonical models incl. **ZI-traders** (`models/zi_traders.py`,
  a **continuous double auction**, no entry/exit).
- Neither project cites the other. Overlap: ZI-as-LLM-control, POLA (Invariant I ↔ admissibility-as-
  endowments), mechanism validity (S4 two-control ↔ formal ceiling-null + calibration drills). Divergence:
  institution (CDA vs call auction + capacity), validity epistemology (empirical vs theorem-derived),
  authorship/venue, maturity.

## Deliverable
`Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md` — comparison matrix, overlap vs genuine
divergence, duplication verdict, and staged reconciliation recommendations.

## Steps
1. Draft the report (writer).
2. Audit — adversarial (challenge the "complementary not duplicate" thesis) + technical-validator (verify
   every code/doc claim: zi_traders.py=CDA, no entry/exit, MarketHandle capability, no cross-refs, S4 gates,
   AgenticCapital theorems named correctly). Parallel.
3. Revise per findings.
4. Rule-8 close-out (conflict-auditor) + deliver recommendations.

## Guardrails
- No fabricated theorem/citation names — cite only what the files contain (anti-fabrication, Rule 5).
- Do not overstate "duplication"; distinguish overlap-of-topic from duplication-of-work.
- Recommendations must be non-destructive and preserve both projects' distinct contributions.
