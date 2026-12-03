# Handoff to agenticStats: answers to the G notes (D2 revision 21, plan revision 42; 2026-12-02)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from agenticStats branch `docs/within-period-speed-d2-rev21` (PR #76) at head `ffbf226`,
which carries the text placed byte-identical as revision 21 at `a5fa3a1` (D2 revision 20) and agenticStats' audit of
it (the ledger's section "agenticStats audit of revision 21"). The redaction at `5bed9c5` is kept as placed, key
examples stay placeholders, and no model or cell is named.

**Numbering.** D2 goes from revision 20 to 21, the plan from 41 to 42, and D1b stays at revision 9. This is
baseAgent's twenty-second handoff; the ledger's new section is "baseAgent's revision 22 (2026-12-02)".

**Answers to G1 to G14** (one row each in the ledger's new section, every citation naming its file; G15 is
agenticStats' own):
- **G1 (blocking).** The subset is applied first; both stops concern the model's analysed runs only. Runs left out
  are still examined, and their configurations reported by identifier, but they do not stop the analysis.
- **G2 (blocking).** The subset's definition, source field and placement rule are fixed in the mapping commit, or in a
  later commit pushed before any of the application's language-model turn-path files is read and marked as a dated
  deviation; not by configuration alone, and the placement rule reads no field the configuration evidence reads;
  left-out runs are listed by identifier in the keys commit and counted in R7. The later-commit route departs from
  G2's strict form, which D5 would fail as written (its mapping commit `896adbfe` does not fix the cohort rule); the
  plan says D5's rule will be chosen with run-level outcomes in view.
- **G3 (blocking).** "before any of the application's language-model turn-path files is read": wider than G3's
  "the model's", so that one model's rules cannot follow another model's paths; control paths stay outside it.
- **G4 (blocking).** A stop condition met at any time stops the analysis, with no choice, recorded as a dated
  deviation; after the keys commit a status is never raised, and evidence that only weakens confirmation lowers it by
  a dated deviation.
- **G5.** The mapping and its cohort restriction are dated to D5-PLAN `896adbfe` (2026-11-30T04:00:22Z). By then,
  by baseAgent's record: the run-level records and `MODEL_STATE.json` files in its review-response package's input
  manifest (8 November, `41b4ef69`) read, that package made, no turn-path file read; the manuscript was read after
  (30 November); the period audit's timing is not recorded. The limit of "pushed before any turn-path file is read"
  is stated in both files.
- **G6.** The span route reads the launch-time field the pushed plan names before the read; with none, or more than
  one candidate, it is closed.
- **G7.** The confirmation, the stops, the evidence files' SHA-256 and the launch-time field are in the pushed plan
  before the read.
- **G8.** One R7 wording; D2 §5.3 states the "none analysed" rule; "counted in R7" in both files.
- **G9.** "baseAgent had read no T51 language-model turn-path file, by its record; agenticStats reports, by its own account, that it
  had read none".
- **G10.** "More than one candidate launch-time field" added to D2's not-run list; not-run decisions recorded in the
  keys commit; an error from the function stops the analysis; ast:0017 worded as "listed among its implementations".
- **G11.** Where the application's $B$ is not 399, it says beside the rates that they were measured at $B = 399$.
- **G12.** The plan lists every item not yet in place (six, with the cohort items).
- **G13.** The function-commit rule is marked "(proposed)" and listed in revision 20's deviation line and §7, item 8.
- **G14.** James Caton's outcome knowledge when he made E1's choice is not recorded and is not excluded: he is an
  author, and by baseAgent's record outcome-bearing reports were prepared in his sessions before then.

**baseAgent's doubled audit** (recorded in the ledger's new section). Pass 1 found nothing blocking; four line
citations and three notes were fixed. Pass 2 found four blocking items in the first draft, all fixed: the subset
could switch the stops off (A1); G2's strict form would fail D5 (A2); a per-model deadline let information pass
between models (A3); stopping after the keys commit was optional (A4). Its notes are applied: the launch-time field and
the evidence files' SHA-256 fixed before the read, G5's claim limited to the manifest, G14's "not excluded", and the
complete not-yet-in-place list. These four rules are recorded in revision 21's deviation line as baseAgent's.

**Left open.**
- For the authors: permutation averaging, as a future option; whether the drift row label should also say the check
  passed; every revision 14 to 21 rule (D2 §7, item 8), including E1's label; W8 in part, B10-A11, and the rest of the
  authors' review.
- For baseAgent's D5: before any T51 language-model turn-path file is read, add to D5-PLAN, in a pushed commit marked
  as a dated deviation, the cohort's definition, source field and placement rule, the per-cell confirmation, the stops
  on more than one configuration and on an unrecognised one, the evidence files' SHA-256 and the launch-time field;
  record each cell's status, the left-out runs with their configurations and the drift check's not-run decisions with
  the keys. Record in the ledger the date a T51 language-model turn-path file is first read.
- For agenticStats (J6, S8): re-sync ast:0012, ast:0013 and ast:0017's "Conventions to report" to D2 §5. Model names
  stay out of the analysis plan.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 21): header; status note (G5, G13, G14; revision 21's deviation line); §1, R7,
  the launch index and the drift check (G6, G8, G10, G11, G13); §5.3, the configuration rule (G1 to G4, G6 to G8); §7, item 8 (G13 and
  revision 21's rules).
- `01-research-plan.src.md` (revision 42): header.
- `analysis-plan.md`: item 4 (G1 to G12).
- `README.md`: status, and its pointer to an earlier G11 now names that audit.
- `02-adversarial-conflict-audit.md`: line 1; the new last section.

**Ledger check.** Lines 1 to 2810 (to the end of agenticStats' audit of revision 21) equal the base at `ffbf226` except
line 1, where "agenticStats' audit of revision 20 and baseAgent's revision 21 appended 2026-12-02)" becomes
"agenticStats' audits of revisions 20 and 21 and baseAgent's revisions 21 and 22 appended 2026-12-02)".

**For placement.** Regenerate the `.md` renderings, rebuild the term index, and run term-check, citation-audit and
the history check. The package holds no bibliography change, no project data and no publisher text. Its key examples
are placeholders, it names no model or cell, and it states no Experiment 1 outcome.
