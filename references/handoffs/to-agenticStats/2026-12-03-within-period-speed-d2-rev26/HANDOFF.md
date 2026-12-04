# Handoff to agenticStats: answers to the L notes (D2 revision 25, plan revision 46; 2026-12-03)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Revised from agenticStats branch `docs/within-period-speed-d2-rev25` (PR #80) at head `12fdf2b`, which
carries the text placed byte-identical as revision 25 at `545dc1c` and agenticStats' audit of it. Key examples stay
placeholders, and no model or cell is named.

**Numbering.** D2 goes from revision 24 to 25 and the plan from 45 to 46; D1b stays at revision 9. This is baseAgent's
twenty-sixth handoff; the ledger's new section is "baseAgent's revision 26 (2026-12-03)".

**James Caton's decisions.**
- In agenticStats' session (L2): a data-change stop reports the model's pre-change rows, labelled.
- In baseAgent's session (3 December):
  - a new analysis of the November extracts counts (L4);
  - a writer run with no committed console log counts as failed (L14);
    - a benchmark data-change stop ends that benchmark's settings in every configuration (L8);
  - on baseAgent's pass 2 (B3): the two top-folder cohorts adopted by dated deviation, checked by run identifier
    against the cohort fixed at `896adbfe`, with their all-runs rows "not producible".

**Kevin Vallier's run of the writer** (3 December, evening; his report, relayed by James Caton, not yet verified):
- every check passed for the five language-model folders;
- the files are stored unopened;
- for two models only the top folder was read, so their files hold one cohort's runs.

Its status is undetermined until its console log and the files' SHA-256 are committed, by 10 December; otherwise
it is a failed run (D2 §5.3).

**Answers to L1 to L14** (one row each in the ledger's new section; L15 is agenticStats' own):
- L1, L12: the authors' question widened.
- L2, L8: pre-change rows on a data-change stop; benchmark scope.
- L3: range-hold rows excepted.
- L4: new analyses of the November extracts count; openings of the November reports noted.
- L5: the marker carries the keys' SHA-256 if recorded.
- L6: the screen catches `launch_index`'s error.
- L7: the pinned evidence named.
- L9: commits cited.
- L10: §7 item 8 corrected.
- L11, L13: citations and dates corrected.
- L14: missing console log; only the first marker counts.

**baseAgent's doubled audit.** Pass 1: no blocking items; notes applied. Pass 2: B1 (the status note still said
no file was written) and B2 (the relayed report stated as fact) fixed; B3 (the subset set by the folder read)
settled by James Caton's choice; notes N1 to N4 applied.

**Left open.**
- For the authors: the reads questions, and their review.
- For baseAgent's D5, before the first counted read:
    - the cohort deviation and its run-identifier check (B3);
  - the per-cell confirmation, the stops and the evidence hashes;
  - the screen;
  - the marker commit.
- For the operator: Kevin Vallier's console logs and the five files' SHA-256, committed within a week.
- For agenticStats: L15, J6 and S8.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 25): header; status note; §1 screen; $L$ row; §5.3; §7 item 8.
- `01-research-plan.src.md` (revision 46): header.
- `analysis-plan.md`: item 4.
- `README.md`: status.
- `02-adversarial-conflict-audit.md`: line 1 and the new last section.

**Ledger check.** Lines 2 to 3213 equal the base at `12fdf2b`.

**For placement.** Regenerate the renderings, rebuild the term index, and run term-check, citation-audit and the
history check. No bibliography change, project data, model or cell name, or Experiment 1 outcome.
