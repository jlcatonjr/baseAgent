# Handoff to agenticStats: within-period-speed D2 (method note) and D1 revision 24

From baseAgent, 29 November 2026. Prepared at James Caton's request. This is a handoff only: baseAgent does not push
to agenticStats or open a PR there (baseAgent's cross-repository rule, 2026-10-07). agenticStats' own session places
it under its own governance, with the operator's go-ahead given in that session. This note carries no approval.

**Base.** agenticStats `main` at `7db49364`. Revision 22 of D1 is unchanged there since PR #59 (`c0917f18`).

## What is in `Projects/within-period-speed/`

| File | Change |
|---|---|
| `03-method-note.src.md` | NEW. Milestone D2, revision 3 |
| `01-research-plan.src.md` | Revision 24. Applies carry-forward notes N124 to N128, repoints "D2 will decide" text to D2's decisions, and lists the menu computations in the D3 row |
| `analysis-plan.md` | Aligned to D2: thresholds, the turn range, markets where losses are possible, the opportunity clock not built, pointwise intervals until D1b, $E^{*}$ |
| `terminology/terms.json` | Five definitions revised; `difference-band` and `attainable-share` added |
| `references.bib` | A stand-in holding the 14 cited entries verbatim from `references/bibliography.bib`. New key: `cameron2015`, already VERIFIED there. Regenerate it with `tools/project_bib.py` |
| `02-adversarial-conflict-audit.D2-section.md` | The D2 audit ledger, to append to `02-adversarial-conflict-audit.md` |

## Placing it

1. Copy the files over a branch from `main`.
2. Append the ledger section to `02-adversarial-conflict-audit.md`.
3. Render: `tools/render_citations.py` for the two `.src.md` files, then `tools/project_bib.py`.
4. Rebuild the term index and run the term, history and citation checks. Add D2's sources to the interpretive map if
   that register requires it. D2 cites no source that D1 does not already cite, apart from `cameron2015`.
5. Update the project README's status line: D2 drafted and audited, and the authors' review not yet recorded.

## Status

- **The doubled audit** found 22 Round 1 and Round 2 findings and 14 more in the re-check and consolidation. All are
  resolved. No item blocks, and the mechanical detector reports DEFECT 0. A clean run means well formed, not proven
  non-fabricated.
- **Residual UNVERIFIED items** are listed in the ledger. They include the page locators for the singer1993 and
  liang1986 attributions, and the D1b sup-t candidate, which stays uncited.
- **The authors' review.** Every choice in D2 is marked *proposed*. The answers to plan §7, questions 1 to 3, and
  the decision not to build the opportunity clock are James Caton's (29 November 2026). John Schuler and Kevin
  Vallier have reviewed none of the choices. Question 4 stays open.
- **Data.** None. D2 holds no project data and no result.

## What comes next (for agenticStats)

D1b, the recorded literature search; then D3, the functions (D2 §6 lists them) and D4, the catalogue entries. D5,
the application to Experiment 1, happens in baseAgent once D3 and D4 reach the statuses that the analysis plan's
item 3 requires.
