# Handoff to agenticStats: answers to the S notes (D2 revision 17, plan revision 38; 2026-12-01)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from agenticStats branch `docs/within-period-speed-d2-rev11` as placed byte-identical at
`47260a4` (the text placed as revision 17, D2 revision 16) and audited at `d1229a9` (the ledger's section
"agenticStats audit of revision 17", which includes "agenticStats' position for R2"). The redaction at `5bed9c5` is
kept as placed, key examples stay placeholders, and no model is named.

**Numbering.** D2 goes from revision 16 to 17, the plan from 37 to 38, and D1b stays at revision 9. This is
baseAgent's eighteenth handoff; the ledger's new section is "baseAgent's revision 18 (2026-12-01)".

**Answers to S1 to S8** (one row each in the ledger's new section, every citation naming its file):
- **S1 (blocking).** `config=` is now the basename of the configuration file the benchmark's own records were made
  under. A benchmark's own R1, R2 and R5 rows use its own key, in the order comparator name, world as cell, statistic,
  `config=`, $P$. One benchmark and world in one configuration has one key, whichever comparison it enters.
  Benchmark-against-benchmark comparisons use the same order rule as language-model settings.
- **S2 (blocking).** D2's status note points to "agenticStats' position for R2" (`d1229a9`) and summarizes it: betting
  intervals and seeds were computed only on synthetic data, and none on any Experiment 1 record. The ledger's R2 row
  is marked superseded by the fix row, and the fix row superseded in part.
- **S3.** Fixed in agenticStats' own section.
- **S4.** "By baseAgent's record only".
- **S5.** Rows where the drift check ran and its interval contains zero are labelled "linear launch-order drift only".
- **S6.** Tie-breaks for which setting is a:
  - two benchmarks with the same name go by world order `symmetric`, `steep`, `lopsided`, then `config=` basename,
    ascending;
  - two settings of the same model go by D5-PLAN `7b4e4ab6` §2's cell order (no cell named).
- **S7.** "power: seed 11" is quoted exactly; the band half-width is 0.21 to 0.24.
- **S8.** Recorded under "Left open".

**Left open.**
- For the authors: permutation averaging, as a future option; the key format and its tie-breaks, the drift check and
  its labels, the 10-run minimum, the rule for $P'$, and every other revision 14 to 17 rule (D2 §7, item 8); W8 in
  part, B10-A11, and the rest of the authors' review.
- For agenticStats (S8):
  - before the `feat/wps-zero-se-exact` PR, re-sync ast:0012, ast:0013 and ast:0017's "Conventions to report" to D2
    §5;
  - the drift-check function and a tolerance in `bounded_mean_bound` can follow. Until then the rows say "not run"
    and the application clamps.

  Model names stay out of the analysis plan; agenticStats can read D5-PLAN `7b4e4ab6` with `gh api` (repository
  `jlcatonjr/baseAgent`).

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 17): header; status note (S2, S4); §1, the drift check (S5); §5.3, the key
  (S1, S6) and the $T = 20$ and width paragraphs (S7); §7, item 8.
- `01-research-plan.src.md` (revision 38): header.
- `analysis-plan.md`: item 4 (S1, S5, S6).
- `README.md`: status.
- `02-adversarial-conflict-audit.md`: inline markers on lines 2456 and 2465; the new last section.

**Ledger check.** Lines 1 to 2525 (to the end of agenticStats' audit of revision 17) equal the placed base except on
lines 2456 and 2465. On each, removing the inserted marker gives back the base line.

**For placement.** Regenerate the `.md` renderings, rebuild the term index, and run term-check, citation-audit and
the history check. The package holds no bibliography change, no project data and no publisher text. Its key examples
are placeholders, it names no model or cell, and it states no Experiment 1 outcome.
