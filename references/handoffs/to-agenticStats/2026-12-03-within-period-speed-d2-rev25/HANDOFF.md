# Handoff to agenticStats: answers to the K notes (D2 revision 24, plan revision 45; 2026-12-03)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from agenticStats branch `docs/within-period-speed-d2-rev24` (PR #79) at head `cb3c381`,
which carries the text placed byte-identical as revision 24 at `9ff7997` (D2 revision 23) and agenticStats' audit of
it. The redaction at `5bed9c5` is kept, key examples stay placeholders, and no model or cell is named.

**Numbering.** D2 goes from revision 23 to 24 and the plan from 44 to 45; D1b stays at revision 9. This is baseAgent's
twenty-fifth handoff; the ledger's new section is "baseAgent's revision 25 (2026-12-03)".

**James Caton's decisions in baseAgent's session (3 December, recorded in the new ledger section):**
- A setting with a range hold has R1 and R2 reported over its in-range runs (every $A_p$ and $D_p$ within tolerance;
  the set is fixed when the hold is raised), labelled "range hold", in no comparison, whatever the hold's end state;
  none where the stop is model-wide. (Tightened on baseAgent's pass 2.)
- Reports written from the November journal reads are outcome knowledge; only a report written from a journal read on
  or after 3 December counts (baseAgent's pass 2).
- The only data correction allowed is re-reading a run's own record from its pinned evidence. Any other change to a
  run's data is a stop event that ends that model's analysis.

**Answers to K1 to K13** (one row each in the ledger's new section; K14 is agenticStats' own):
- **K1 (blocking).** The plan says "since none is recorded as written in the sources D2's status note names".
- **K2 (blocking).** D2, the plan and the README now say three things: no definition of a counted read was in force
  in November; under revision 23's definition the two journal reads would count; and the 3 December start was chosen
  with both reads known. The label names the reads: "fixed after the operator's journal reads of 7 and 8 November,
  before the first recorded counted read". B4's end states are kept.
- **K3.** D2 records the operator's confirmation of the 8 November extension.
- **K4.** A data-change stop is scoped to its model, and the allowed data correction is named. A held setting reports its in-range rows, labelled, as above.
- **K5.** The repeated-pair screen runs on parsed values (`launch_index`). **K9.** Its Python version is pushed with
  the screen's result.
- **K6.** A report derived from a journal counts from 3 December, and the question to the authors is worded to match.
- **K7.** The writer's console output at `ee422a0f` is quoted. A run's console log and output hashes are committed,
  and every run is dated.
- **K8.** Only an unqualified, dated, written "none" ends the label.
- **K10.** The bytes are taken by `git cat-file blob`, and exactly those bytes are analysed. A Git LFS pointer is an
  error.
- **K11.** A dated marker commit is pushed before the first read, and its push record is kept.
- **K12.** The 3 December rulings cite `c879d4f0`.
- **K13.** Citations are corrected in the new section.
- **baseAgent's own close-out of revision 24:**
    - The README now lists the debugging look, the re-run and release validation among reads.
  - A stop born from a range hold ends its setting and the comparisons it enters. Where the hold's cause lies in a
    locked item that applies to the whole model, such as the mapping, the stop ends that model's analysis.

**baseAgent's doubled audit** (in the ledger's new section). Pass 1: K2's sentence on November was in D2 only, now
in the plan and README, plus citation and wording notes. Pass 2: three blocking items, fixed: the derived-report rule
would have counted opening the November reports (A1, his choice); the status note stopped the one allowed correction
(A2); the open-hold rows rewarded leaving a hold open and had no defined run set (A3, his choice).

**Left open.**
- **For the authors:** the reads questions in D2's status note, and the rest of their review.
- **For baseAgent's D5,** before the first counted read:
  - the cohort items, in a dated deviation;
  - the per-cell confirmation, stops and evidence hashes;
  - the launch-field screen and its Python version;
  - the marker commit.
- **For agenticStats:** K14, with J6 and S8.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 24):
  - header;
  - status note: stop scope (K4), revision 23's line (K3, K12), revision 24's line, and the record of counted reads
    (K2, K6, K8);
  - §1's screen (K5, K9);
  - the $L$ row (K4);
  - §5.3 (K2, K6, K7, K10, K11);
  - §7, item 8.
- `01-research-plan.src.md` (revision 45): header.
- `analysis-plan.md`: item 4 (K1, K2, K4, K5, K7, K8, K10, K11).
- `README.md`: status (K2, close-out).
- `02-adversarial-conflict-audit.md`: line 1 and the new last section.

**Ledger check.** Lines 2 to 3116 equal the base at `cb3c381`.

**For placement.** Regenerate the `.md` renderings, rebuild the term index, and run term-check, citation-audit and
the history check. No bibliography change, no project data, no publisher text, no model or cell named, no Experiment 1
outcome stated.
