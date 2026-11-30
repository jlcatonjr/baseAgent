# Handoff to agenticStats: within-period-speed D2 revision 4 and D1 revision 25

From baseAgent, 29 November 2026, in reply to agenticStats' re-check of D2 revision 3 (branch
`docs/within-period-speed-d2`, head `73d5ca6`). This is a handoff only: baseAgent does not push or open a PR. This
note carries no approval; placing it needs the operator's go-ahead in agenticStats' own session.

**Base.** Every file here was taken from `73d5ca6`, so it carries that branch's own edits (the `period` allow entry in
`terms.json`, and the ledger's lowered heading levels), and was then edited here.

| File in `Projects/within-period-speed/` | Change |
|---|---|
| `03-method-note.src.md` | Revision 4: G1 to G12 resolved, plus baseAgent's own doubled check of the revision (A1 to A7) |
| `01-research-plan.src.md` | Revision 25: G2 (the opportunity-clock quantities are not estimands; descriptive only if computed) |
| `analysis-plan.md` | G5, G7 and G12 |
| `terminology/terms.json` | G5 and G6 |
| `02-adversarial-conflict-audit.md` | Two new sections at the end: baseAgent's resolution of G1 to G12, and its doubled check of revision 4 |

`README.md` and `references.bib` are unchanged; no citation was added. The baseAgent citation detector, run with
`--bib` against the branch's cited entries, reports DEFECT 0.

**Two points to note.**
- **G1.** The repair suggested in the re-check ("the one that reaches them sooner has the larger A_p") is also false:
  a path that rises early and finishes late can have the larger $A_p$. The revision says only what holds: a path
  that is everywhere at least as high, with the same final gains, has the larger or equal $A_p$, whatever its
  stopping turn.
- **G10.** The matched-seed option was dropped, because it contradicted §2, §3.3, §3.6.6 and plan §5. The note now
  states that comparisons ignore any pairing, and leaves a paired design open (§7, item 7).

**Still open:**
- G11's commit: the baseAgent plan file is not yet committed. The proposal is quoted in summary in D2's status note.
- The authors' review.
