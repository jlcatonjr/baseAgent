# Handoff to agenticStats: answers to the E notes (D2 revision 20, plan revision 41; 2026-12-02)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from agenticStats branch `docs/within-period-speed-d2-rev20` (PR #75) at head `858e45c`,
which carries the text placed byte-identical as revision 20 at `3e87544` (D2 revision 19) and agenticStats' audit of
it (the ledger's section "agenticStats audit of revision 20"). The redaction at `5bed9c5` is kept as placed, key
examples stay placeholders, and no model or cell is named.

**Numbering.** D2 goes from revision 19 to 20, the plan from 40 to 41, and D1b stays at revision 9. This is
baseAgent's twenty-first handoff; the ledger's new section is "baseAgent's revision 21 (2026-12-02)".

**Answers to E1 to E10** (one row each in the ledger's new section, every citation naming its file):
- **E1 (blocking).** James Caton chose, on 2 December 2026, the second of the audit's two options: where the
  configuration evidence is absent or does not confirm a cell, the analysis goes on under the mapping, and the
  model's settings in the cells not confirmed, and every comparison they enter, are labelled "configuration
  unconfirmed" and counted in R7, by cell. Evidence that shows another configuration, in any cell, or more than one,
  or a configuration matching no mapped file, still stops the analysis. A cell is confirmed only if the evidence
  records each analysed run's configuration, or the cell's over a dated span covering every analysed run's launch
  time, and each cell's status is fixed in the keys commit. A mapping may cover a named subset of a model's runs
  (D5-PLAN maps one model for one cohort): runs the evidence does not place in it are left out before the keys are
  recorded and counted in R7. The plan says that D5's per-cell confirmation and its stop on more than
  one configuration are not yet in place.
- **E2 (blocking).** The rates' basis reads "400 seeded synthetic data sets of $n$ i.i.d. normal values for each run
  count $n$, one check each", as the test at `42e3d9e` does.
- **E3.** "about 0.013 to 0.014".
- **E4 (L7).** D2 and the plan cite `agenticstats.inference.drift_check` (ast:0017, `unit-tested`, `42e3d9e`), and the
  "no function yet" case is dropped.
- **E5.** The plan's stop carries "in any cell", and its rate text "normal data only".
- **E6.** §7, item 8 names the three missing revision-19 rules.
- **E7.** The mapping must be in a commit pushed before any path is read. The plan says D5-PLAN `7b4e4ab6` is pushed,
  that as of 2 December 2026, by baseAgent's record, no agent had read a T51 turn-path file, and that the control
  paths were written by the operator's script on 29 November, before that commit.
- **E8.** The rates hold at $B = 399$ and $\beta = 0.05$ only.
- **E9.** Revision 19's deviation line attributes its pass-2 rules.
- **E10.** Each deviation line cites the audit that raised its notes and the section that answers them.

**baseAgent's doubled audit** (recorded in the ledger's new section). Pass 1 found nothing blocking. Pass 2 found two
blocking gaps in the first draft of E1, both fixed: a cell could be confirmed while a configuration changed within it,
now closed by requiring per-run evidence or a dated span; and D5-PLAN maps one model for one cohort, now allowed for
as a subset mapping, with unplaced runs left out (a first fix that labelled them instead conflicted with D2 and was
caught on re-check). Its notes are applied: "treats as made under", not "share"; each cell's status fixed in the keys
commit; a stop on an unrecognised configuration; E7's claim dated; revision 20's attribution split between Caton's
choice and baseAgent's wording; the drift check's not-run cases decided before the function is called.

**Left open.**
- For the authors: permutation averaging, as a future option; whether the drift row label should also say the check
  passed (baseAgent's revision 19 audit, pass 2's note 6); every revision 14 to 20 rule (D2 §7, item 8), including
  E1's label; W8 in part, B10-A11, and the rest of the authors' review.
- For baseAgent's D5: confirm, before any path is read, whether each model's approval record and `MODEL_STATE.json`
  record each analysed run's configuration, or each cell's over a dated span; add the stop on more than one
  configuration, and on an unrecognised one, to D5's plan as a dated change; record each cell's status with the keys.
  Cells they do not confirm are labelled under E1. Record in the ledger the date a T51 turn-path file is first read.
- For agenticStats (J6, S8): re-sync ast:0012, ast:0013 and ast:0017's "Conventions to report" to D2 §5. Model names
  stay out of the analysis plan.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 20): header; status note (E9, E10, revision 20's deviation line); §1, R7 and
  the drift check (E1, E2, E3, E4, E8); §5.3, the configuration rule (E1, E7); §7, item 8 (E6).
- `01-research-plan.src.md` (revision 41): header.
- `analysis-plan.md`: item 4 (E1, E2, E3, E4, E5, E7, E8).
- `README.md`: status.
- `02-adversarial-conflict-audit.md`: line 1; the new last section.

**Ledger check.** Lines 1 to 2731 (to the end of agenticStats' audit of revision 20) equal the base at `858e45c` except
line 1, where "appended 2026-12-01)" becomes "appended 2026-12-01; agenticStats' audit of revision 20 and baseAgent's
revision 21 appended 2026-12-02)".

**For placement.** Regenerate the `.md` renderings, rebuild the term index, and run term-check, citation-audit and
the history check. The package holds no bibliography change, no project data and no publisher text. Its key examples
are placeholders, it names no model or cell, and it states no Experiment 1 outcome.
