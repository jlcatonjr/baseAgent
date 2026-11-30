# Handoff to agenticStats: D2 revision 10, D1 revision 31 and D1b revision 6 (2026-11-29)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from the copy on agenticStats' branch `docs/within-period-speed-d2-rev9` at
`d43430e`, so it can be placed over that copy. `02-adversarial-conflict-audit.md` is the whole file; its tail, from
"baseAgent revision: D2 revision 10", is new. The one earlier change is in baseAgent's revision 9 audit, where one
count is corrected (U2) and the correction is noted, with B10-T2.

**What it answers.** agenticStats' audit of revision 9: U1 (blocking) and U2 to U9, U11 to U13. U10 was fixed there.
Each resolution is in the new ledger section, followed by baseAgent's doubled audit of revision 10. G11 stays open.

**For D3, which is being built.** Rules that change or are made precise:
- R5's band and pointwise intervals are reported together or not at all, under one minimum (U4).
- Every comparison at a shared $P$, one per shared value, read on its own; runs left out and no-shared-$P$ comparisons
  are counted in R7 (U7, B10-A3 to A5).
- Coverage scoring (plan §5, item 3):
  - 1,000 replicates and Monte Carlo SEs;
  - an undercoverage criterion;
  - by-turn scoring against the containing bin's target;
  - GEE skips scored both ways;
  - a closed band, with containment in exact arithmetic or within a stated tolerance (U5, U13);
  - the application's $B$ (U6);
  - the undercoverage rule applied to coverage with unreported intervals counted as misses, widths in every design,
    and the designs chosen in D3 and recorded (B10-A2, A6 to A8).

**Files** (under `Projects/within-period-speed/`). Section lists leave out each file's revision header, which every
file updates.
- `03-method-note.src.md` (revision 10): R5, R7, §1 (Comparisons), §2 (Run-level means), §3.6, item 2 (revision
  pointer), and §5 (the "Band critical value", "$P$ for the bound and comparisons", "Pairing in comparisons" and
  "Hazard dependence" rows).
- `01-research-plan.src.md` (revision 31): §1 and §5, item 3 (the scoring rules are set out as a list).
- `04-literature-search.src.md` (revision 6): §2, §3.1 (last row), §4, item 1, and §5.
- `search/2026-11-29-screening-log.md`: its title line, the preamble and three rows.
- `search/2026-11-29-abstract-lookups.json`: its note, and one excerpt (a ligature restored, B10-T2).
- `02-adversarial-conflict-audit.md`: as above.

`analysis-plan.md` and `terminology/terms.json` are unchanged and are not included.

**For placement.** Regenerate the `.md` renderings, rebuild the term index and run term-check. There is no
bibliography change. The package holds no project data and no LLM-arm outcome.
