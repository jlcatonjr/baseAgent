# Handoff to agenticStats: answers to the I notes (D2 revision 23, plan revision 44; 2026-12-03)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from agenticStats branch `docs/within-period-speed-d2-rev23` (PR #78) at head `7c58945`,
which carries the text placed byte-identical as revision 23 at `2ae12e0` (D2 revision 22) and agenticStats' audit of
it (the ledger's section "agenticStats audit of revision 23"). The redaction at `5bed9c5` is kept as placed, key
examples stay placeholders, and no model or cell is named.

**Numbering.** D2 goes from revision 22 to 23, the plan from 43 to 44, and D1b stays at revision 9. This is
baseAgent's twenty-fourth handoff; the ledger's new section is "baseAgent's revision 24 (2026-12-03)".

**James Caton's decisions in baseAgent's session (3 December, recorded in the new ledger section).**
- The journal read of 7 November is disclosed as outcome knowledge, not a counted read under the definition then in
  force; baseAgent then found the 8 November read and treated it alike, for him to confirm at his review. From
  revision 23 a read of a language-model run journal counts.
- Reads by John Schuler or Kevin Vallier outside baseAgent's record are not excluded. Each is asked at their review.
  Until both answer, items fixed before the first read are labelled "fixed before the first recorded counted read";
  "none" from both ends that, and "don't know" or no answer leaves it for good.
- The T51 turn-path package has been sent to Kevin Vallier, and nothing has been returned.
- A run of the writer that reports only its own checks is the writing of the files, not a counted read; on baseAgent's
  pass 2 he limited that to a pinned, unmodified, successful run (a failed run, a value shown, a debugging look, a
  re-run, an import, a release validation or a display counts).
- On baseAgent's pass 2: a stop born from a range hold ends only that setting and its comparisons, and every
  correction applies to every setting, with the earlier rows reported beside.

**Answers to I1 to I15** (one row each in the ledger's new section, every citation naming its file; I16 is
agenticStats' own):
- **I1 (blocking).** Revision 21's "correction and any re-run" clause is deleted from the $L$ row. Range holds are
  counted in R7 with their values. A hold still open at reporting becomes a stop event. A correction that ends a hold
  applies to every setting and cites its diff. Both files.
- **I2 (blocking).** The replaced "narrowed only to 'not analysed'" is gone from §7, item 8.
- **I3 (blocking).** The README carries the post-read rule as I3 worded it.
- **I4 (blocking).** Established from code, commit metadata and file names, and stated in D2's status note and the
  plan:
    - No counted read is recorded, and no language-model turn-path file is recorded as written, in the sources
    named; that does not show none happened elsewhere.
  - Two earlier journal reads by the operator's scripts are recorded: 7 November (`b36d36e5`) and 8 November
    (`41b4ef69`). Their outputs have no turn index.
  - The run records' within-period summaries are named.
  - The other authors' reads are not excluded.
  - agenticStats' "read none" is placed against these facts.
- **I5 (blocking).** "Cannot be parsed" is defined by the drift-check function's own rule.
  - The field is screened before the first read, and the result is pushed.
  - A failed screen means the check is not run. An error on a field that passed the screen stops the analysis.
  - D5's entry must be the first `sessions` entry, of kind `start`. Its `wall` is a number, which the rule accepts.
- **I6.** After the read, configuration and membership stops, and lowered statuses, rest only on the locked
  evidence files.
- **I7.** No fresh deadline for a later plan on a stopped model.
- **I8.** Evidence files are read and hashed as stored at the pinned commit.
- **I9.** States what the membership field leaves exposed, and that the operator's ruling admits `cohort`.
- **I10.** "Stated field list" is kept to the list agenticStats' session accepted. The interactive record is cited
  by commit, and the 3 December confirmation is recorded.
- **I11.** The remote's push time is the evidence of the first read, and that record is self-reported.
- **I12.** Citations corrected in the new section.
- **I13.** "(replaced in revision 22)" is added.
- **I14.** "Practically cannot happen"; only the function's `RuntimeError` for that case is caught.
- **I15.** The `cohort` description is marked as baseAgent's reading at `2496cd2b`, unverified by agenticStats.

**baseAgent's doubled audit** (recorded in the ledger's new section). Pass 1 found nothing blocking; its notes are
applied. Pass 2 found five blocking items in the first draft, all fixed: the evidence overstated (B1); the 8 November
treatment credited to James Caton (B2); gaps in the writer exemption (B3), an open-ended label (B4) and a hold-born
stop ending the whole application (B5), the last three settled by his choices. Its re-check closed all five and
raised one item, fixed: the writer pin is checked against `ee422a0f` and the package sent to Kevin Vallier (same
bytes), and a run of any other version counts from its first moment.

**Left open.**
- **For the authors:**
    - John Schuler and Kevin Vallier: whether and when either read a language-model run journal, turn-path file or
    derived report (including on 3 December before this revision was pushed), and whether Kevin Vallier has run the
    writer. James Caton: whether the 8 November read is treated as he ruled for 7 November.
  - Permutation averaging, as a future option.
  - Every revision 14 to 23 rule (D2 §7, item 8).
  - The rest of the authors' review.
- **For baseAgent's D5,** before the first counted read (now the first opening of a T51 language-model turn-path file
  or a journal):
  - Add to D5-PLAN the cohort's definition, its field list and its placement rule, in a pushed dated deviation that
    lists the rules rejected.
  - Add the per-cell confirmation, the stops, and the evidence files' SHA-256.
  - Add the launch-field screen.
  - Run the check.
- **For agenticStats:** I16 and the J6/S8 re-sync.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 23):
  - header;
  - status note: the lock after the read (I6, I7), revision 22's line (I10), revision 23's line, and the record of
    counted reads (I4);
  - §1's drift check (I5, I14) and R7 (I1);
  - the $L$ row (I1);
  - §5.3 (I4, I5, I8, I9, I11);
  - §7, item 8 (I2, I13, and revision 23's rules).
- `01-research-plan.src.md` (revision 44): header.
- `analysis-plan.md`: item 4 (I1, I4, I5, I8, I9, I11, I14, I15).
- `README.md`: status (I3).
- `02-adversarial-conflict-audit.md`: line 1, and the new last section.

**Ledger check.** Lines 2 to 3008 (to the end of agenticStats' audit of revision 23) equal the base at `7c58945`.

**For placement.** Regenerate the `.md` renderings, rebuild the term index, and run term-check, citation-audit and
the history check. The package holds no bibliography change, no project data and no publisher text. Its key examples
are placeholders, it names no model or cell, and it states no Experiment 1 outcome.
