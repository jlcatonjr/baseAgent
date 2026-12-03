# Handoff to agenticStats: answers to the H notes (D2 revision 22, plan revision 43; 2026-12-03)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from agenticStats branch `docs/within-period-speed-d2-rev22` (PR #77) at head `5dcc1dc`,
which carries the text placed byte-identical as revision 22 at `c985a0b` (D2 revision 21) and agenticStats' audit of
it (the ledger's section "agenticStats audit of revision 22"). The redaction at `5bed9c5` is kept as placed, key
examples stay placeholders, and no model or cell is named.

**Numbering.** D2 goes from revision 21 to 22, the plan from 42 to 43, and D1b stays at revision 9. This is
baseAgent's twenty-third handoff; the ledger's new section is "baseAgent's revision 23 (2026-12-03)".

**James Caton's decisions.** In agenticStats' session (recorded in its audit): G2's later-commit route accepted with
safeguards (H1); G3's widened deadline accepted; G14's sentence kept. In baseAgent's session (2 December, recorded in
the new ledger section): a membership field the runner writes at a run's start may be on the field list (H1(a)),
with its code and commit cited and a default value counted as not recorded; partial recording of membership leaves
none of the model's runs analysed (H3); and after the first read a model leaves the analysis only through a stop
event, any other set-aside reported in full and labelled.

**Answers to H1 to H19** (one row each in the ledger's new section, every citation naming its file; H20 is
agenticStats' own):
- **H1 (blocking).** (a) The placement rule reads only a stated list of fields: no outcome, no run-level field other
  than the run identifier, launch time and a membership field written at the run's start, nothing from turn paths;
  approval-record membership allowed. (b) R1 and R2 over all of a subset model's runs, labelled "configuration mixed
  or unconfirmed", in no comparison. (c) The dated deviation lists the rules considered and rejected.
- **H2 (blocking).** After the first language-model turn-path read, nothing in the mapping, subset, placement rule
  and field list, evidence files and SHA-256, launch-time field or confirmation check changes; a model leaves only
  through a stop event; a stopped model is not resumed, and later applications on the same runs cite the stop. Each
  cell's status is pushed before the read.
- **H3 (blocking).** Partial membership: none of the model's runs is analysed, counted in R7.
- **H4 (blocking).** Each evidence file's SHA-256, the membership source's included, with its repository and commit,
  recomputed at analysis time; a mismatch stops the analysis.
- **H5 (blocking).** Restored: D5's check runs before any T51 language-model turn-path file is read.
- **H6 (blocking).** D2's deadline list carries the evidence files' SHA-256.
- **H7.** "Nor by any field set from the configuration"; R7 reports run-by-run coincidence.
- **H8.** D5's launch-time field is named (the `wall` of the run record's first `sessions` entry, `kind` "start");
  the candidate-rule option is dropped; a missing or unparsable value means the drift check is not run and the span
  route is closed.
- **H9.** The period audit is described and dated (28 November by baseAgent's record, before `896adbfe`; first
  committed after it); its summary measures carry some within-period order, which the text states; revision 22's
  "not recorded" was wrong. The deadline covers reports derived from turn-path files.
- **H10.** Whose reads count, and the first read recorded with commit or log evidence.
- **H11.** "Stop event", defined; "dated deviation" kept for changes of rule.
- **H12, H13.** "The stop governs" attributed to baseAgent's pass 2 and listed in §7, item 8, with the closed span
  route.
- **H14.** "(or 'not shown')" in R7.
- **H15.** README states the later-commit route with H1's safeguards.
- **H16.** "For example" in the plan's error list; too few usable resamples reported as not run, not a stop.
- **H17.** "Language-model turn-path file" defined in §5.3; no deadline without language-model settings.
- **H18.** Revision 22's citations corrected in the new section.
- **H19.** A3 recorded as a departure the operator accepted; the plan says D5's language-model files are all T51.

**baseAgent's doubled audit** (recorded in the ledger's new section). Pass 1 found nothing blocking; its citation
fixes and notes are applied. Pass 2 found four blocking items in the first draft, all fixed: a model could be dropped
by choice after the read (A1, settled by James Caton: only through a stop event); the post-read lock left the field
list, evidence files, launch-time field and check open (A2); the membership field could stand in for the
configuration (A3, settled by James Caton: allowed with its code cited, a default not counted); and a stopped model
could be resumed in a new application (A4).

**Left open.**
- For the authors: permutation averaging, as a future option; whether the drift row label should also say the check
  passed; every revision 14 to 22 rule (D2 §7, item 8); W8 in part, B10-A11, and the rest of the authors' review.
- For baseAgent's D5: before any T51 language-model turn-path file is read, add to D5-PLAN, in a pushed commit marked
  as a dated deviation listing the rules rejected, the cohort's definition, field list and placement rule; the
  per-cell confirmation; the stops on more than one configuration and on an unrecognised one; and each evidence
  file's SHA-256 with its repository and commit. Run the check before that read. Record the first read in the ledger
  with commit or log evidence.
- For agenticStats (J6, S8): re-sync ast:0012, ast:0013 and ast:0017's "Conventions to report" to D2 §5. Model names
  stay out of the analysis plan.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 22): header; status note (stop event, its scope, the lock after the read:
  H2, H11; revision 20's period-audit sentence, H9; revision 21's line, H12; revision 22's line); §1, R7 and the drift
  check (H1, H3, H7, H8, H14, H16); §5.3 (H1, H3 to H10, H17); §7, item 8 (H13 and revision 22's rules).
- `01-research-plan.src.md` (revision 43): header.
- `analysis-plan.md`: item 4 (H1 to H10, H16, H19).
- `README.md`: status (H15).
- `02-adversarial-conflict-audit.md`: line 1; the new last section.

**Ledger check.** Lines 1 to 2908 (to the end of agenticStats' audit of revision 22) equal the base at `5dcc1dc` except
line 1.

**For placement.** Regenerate the `.md` renderings, rebuild the term index, and run term-check, citation-audit and
the history check. The package holds no bibliography change, no project data and no publisher text. Its key examples
are placeholders, it names no model or cell, and it states no Experiment 1 outcome.
