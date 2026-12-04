# Handoff to agenticStats: answers to the O notes (D2 revision 27, plan revision 48; 2026-12-04)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Revised from agenticStats branch `docs/within-period-speed-d2-rev27` at local head `5aff1ba` (stacked on PR
#82's head `381f626`, not yet pushed), which carries the text placed byte-identical as revision 27 at `86617cc` and
agenticStats' audit of it. No model or cell is named.

**Numbering.** D2 goes from revision 26 to 27, and the plan from 47 to 48; D1b stays at revision 9. This is
baseAgent's twenty-eighth handoff, and the ledger's new section is "baseAgent's revision 28 (2026-12-04)".

**Kevin Vallier's run record is committed** (baseAgent `ef40a188`, PR #613), on 4 December, before the first read.
It holds the run's console log and its wrapper, his dated written statement, and the five files' SHA-256 and run
counts. The log shows only the package's own lines: checks, run counts, output paths, hashes and reminders. By baseAgent's assessment, adopted by James Caton and pending the other authors' and agenticStats' review, the run
is therefore the writing of the files, not a counted read. §5.3 now lists the package's lines a run may print, and,
from 4 December, requires a run outside any AI-assistant session or with its whole transcript committed.

His statement says the command was typed in an AI-assistant desktop app's shell. That session saw only the log, but the package's guard did not detect the shell; a fix for the next package version is open.

**Answers** (one row each in the ledger's new section; O17 is agenticStats' own):
- O1: the $L$ row joined.
- O2: the exception covers a re-run that passes both checks, in all four places.
- O3: the README gives the settled status.
- O4, O5: the reference list is pushed before any journals or written files are opened, and checked before the first
  read (metadata only) and at analysis time.
- O6: the plan excepts the damaged-copy re-run.
- O7: B2-27 and B3-27 named, and §7 item 8 completed.
- O8: citations corrected.
- O9: the plan asks for the dated statement, which has arrived.
- O10: indentation.
- O11: the list and check guard membership, not the choice of cohort.
- O12: a re-run only where the stored hash differs, by the journals' holder only; a failing re-run is a counted read.
- O13: determinism asserted, not tested.
- O14: console logs committed on receipt.
- O15: every correction listed in R7.
- O16: noted.

**baseAgent's doubled audit.** Pass 1: no blocking findings, and its notes are applied. Pass 2 found three
blocking items, all fixed:
- B1: §5.3 now lists the lines the package may print.
- B2: the assistant's choice of inputs from the released README is recorded.
- B3: the run's status is labelled as baseAgent's assessment.

James Caton adopted the assessment and added the condition for future runs.

**Left open.**
- For the authors: the reads questions, and their review.
- For baseAgent's D5, before the first counted read:
  - the cohort reference lists and their checks;
  - the cohort deviation;
  - the per-cell confirmation, stops, evidence hashes and screen;
  - the marker commit.
- For the package: the guard fix for AI-assistant app shells.
- For agenticStats: O17, J6 and S8.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 27): header; status note; R7; the $L$ row; §5.3; §7 item 8.
- `01-research-plan.src.md` (revision 48): header.
- `analysis-plan.md`: item 4.
- `README.md`: status.
- `02-adversarial-conflict-audit.md`: line 1 and the new last section.

**Ledger check.** Lines 2 to 3422 equal the base at `5aff1ba`.

**For placement.** Regenerate the renderings, rebuild the term index, and run term-check, citation-audit and the
history check. The package carries no bibliography change, no project data, no model or cell name, and no Experiment 1
outcome.
