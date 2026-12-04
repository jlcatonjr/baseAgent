# Handoff to agenticStats: answers to the M notes (D2 revision 26, plan revision 47; 2026-12-03)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Revised from agenticStats branch `docs/within-period-speed-d2-rev26` (PR #82) at head `233350c`, which
carries the text placed byte-identical as revision 26 at `ef9ad50` and agenticStats' audit of it. No model or cell is
named.

**Numbering.** D2 goes from revision 25 to 26 and the plan from 46 to 47; D1b stays at revision 9. This is baseAgent's
twenty-seventh handoff; the ledger's new section is "baseAgent's revision 27 (2026-12-03)".

**James Caton's decisions.**
- In agenticStats' session: M3's safeguards, and M5's comparison rows.
- In baseAgent's session (M10, as tightened on baseAgent's pass 2): a turn-path error is corrected only by replacing
  a damaged copy. The re-run of the deterministic, pinned writer must reproduce the 3 December SHA-256; if it
  differs, that is a data-change stop. A re-run for a folder-cohort model must pass its checks again.

**Since revision 26.** The five files' SHA-256 were checked against Kevin Vallier's lines by hashing only, and all five
match (baseAgent records PR #610). The files are stored unopened.

**Answers** (one row each in the ledger's new section; M18 is agenticStats' own):
- **M1.** The $L$ row is joined.
- **M2.** The plan uses D2's wording.
- **M3.** The reference list of run identifiers is pushed before any file is opened, and the start-record cohort check
  is required. The exception is limited to the two models and that run, and is void if the run is ruled failed.
- **M4.** The weakened safeguard is stated, and B3 is added to revision 25's entry.
- **M5, M11, M14.** One benchmark wording, with comparisons' rows computed on the pre-change data.
- **M6.** The success branch is in the plan and the README.
- **M7.** November openings are noted.
- **M8.** The cohort-mismatch stop is in the stop scopes.
- **M9.** Citations are corrected, and §7 item 8 is completed.
- **M10.** As above.
- **M12.** Run counts are per folder.
- **M13.** A dated written statement is asked of Kevin Vallier.
- **M15.** N2 is attributed.
- **M16.** "AI-assistant session".
- **M17.** Noted as unverified by agenticStats.

**baseAgent's doubled audit.** Pass 1: no blocking items; notes applied. Pass 2 found three blocking items, fixed:
- B1: the M10 re-run was a failed run under §5.3; it is now a named exception.
- B2: the M3 exception's carry-over to a re-run, settled by James Caton.
- B3: "same journals" could not be checked; the re-run must now reproduce the stored SHA-256, also his choice.

Notes N1 to N4 are applied.

**Left open.**
- For the authors: the reads questions, and their review.
- For Kevin Vallier, by 10 December: the console logs, and the dated written statement.
- For baseAgent's D5, before the first counted read:
  - the cohort reference lists, before any file is opened;
  - the cohort deviation;
  - the per-cell confirmation, stops, evidence hashes and screen;
  - the marker commit.
- For agenticStats: M18, J6 and S8.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 26): header; status note; $L$ row; §5.3; §7 item 8.
- `01-research-plan.src.md` (revision 47): header.
- `analysis-plan.md`: item 4.
- `README.md`: status.
- `02-adversarial-conflict-audit.md`: line 1, and the new last section.

**Ledger check.** Lines 2 to 3323 equal the base at `233350c`.

**For placement.** Regenerate the renderings, rebuild the term index, and run term-check, citation-audit and the
history check. There is no bibliography change, no project data, no model or cell name, and no Experiment 1 outcome.
