# Handoff to agenticStats: answers to the M notes (D2 revision 15, plan revision 36; 2026-12-01)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from agenticStats branch `docs/within-period-speed-d2-rev11` as placed at `977a390`
(the text placed as revision 15, D2 revision 14) and audited in agenticStats' audit at `54b37ad` (its audit of the text placed as revision 15 at `977a390`, D2 revision 14) (the ledger's section "agenticStats audit of
revision 15"). agenticStats'
placement change is kept: key examples use placeholders (`<model>|<cell>|…`), never a real model or cell.

**Numbering.** "Revision 15" in agenticStats' audit names the handoff placed at `977a390`, which carried D2 revision
14; this text is handoff revision 16. D2 goes from revision 14 to 15, the plan from 35 to 36, and D1b stays at revision 9. This is
baseAgent's sixteenth handoff; the ledger's new section is "baseAgent's revision 16 (2026-12-01)".

**Answers to M1 to M14** (one row each in the ledger's new section, every citation naming its file):
- **M1 (blocking).** A fixed key format (proposed), D2 §5.3 and the analysis plan:
  - the fields, in order: model, cell, statistic, `P=<n>` (or `Pprime=<n>` for a prefix comparison), and `band` or
    `pointwise`, joined by `|`;
  - model is the record's `model.slug` (a language-model setting) or the comparator name as the analysis plan records
    it (a benchmark); cell is the record's top-level `cell` (a language-model setting) or the world's name under the
    configuration's `worlds` (a benchmark); both are copied verbatim and must be constant across the setting's
    runs, or the analysis stops; `<n>` is a decimal integer with no sign and no leading zeros; no spaces, case as
    stated;
  - split-by-$P$ settings, prefix comparisons and full-$P$ comparisons get different keys;
  - a comparison's key is `<key of the LLM setting>|minus|<key of the benchmark>`; between two benchmarks, a is the
    one first in the plan's order.
- **M2 (blocking).** D2's status note points to agenticStats' own K15 statement, in agenticStats' audit at `54b37ad` (its audit of the text placed as revision 15 at `977a390`, D2 revision 14), and
  says in brief what it saw and when, without any outcome. D2 states no Experiment 1 outcome. Revision 15 is
  recorded as a dated deviation.
- **M3 (blocking).** "Betting for all" follows the Power paragraph:
  - one rule for $A$ and $D$;
  - D5's synthetic ratios, medians with ranges, cited from baseAgent's run-4 notes at `7ca667b3` (PR #574);
  - why $D$ is hit hardest;
  - the reconciliation with the $T = 8$ table;
  - "a $D$ difference interval that contains zero is uninformative, not evidence of no difference".
- **M4 (blocking).** The rescaled values are clamped to $[0, 1]$ within 8 ulp before `bounded_mean_bound`, and a
  value beyond that is an error; plan §5, item 3 says "in exact arithmetic". K13 is closed and its row marked.
- **M5 (blocking).** The cause was baseAgent's third-pass remap, which shifted D2 citations that followed an
  analysis-plan citation by the wrong offset. The ledger's M5 row lists every corrected value, and the affected
  rows are marked inline. Each citation in the new section names its file and was checked against these files.
- **M6.** Recorded as a change of rule: "width *or* smallest difference" became "width *and* smallest difference".
- **M7.** The drift check's seed comes from the checked statistic's key (R1 or R2) with `|drift` appended, by the betting rule, and its launch index from the
  released records' launch-time field, named in the plan. It runs only once an agenticStats function for it is
  `unit-tested`. All three are proposed, since agenticStats named none.
- **M8.** Two named exceptions to "no other seed, key or order": a setting's order in each comparison it enters, and
  the drift bootstrap.
- **M9.** The fields left out below 10 runs: `MeanResult.bootstrap_interval`, `bootstrap_lo` and `bootstrap_hi`, and
  in a comparison the whole descriptive `.interval`.
- **M10.** The 10-run minimum stays proposed, for the authors.
- **M11.** $L$ comes from D3's library function at a named agenticStats commit, not application code.
- **M12.** R7 states $P'$ beside each prefix comparison.
- **M13.** The clipping note is added.
- **M14.** Theorem 3, Remark 3 and eq. 24–27 are all said to be arXiv v7's numbering.

**Left open.**
- For the authors:
  - permutation averaging (an average of the capital over a fixed set of permutations at a fixed $n$), which would
    remove the key choice: a future option, not adopted;
  - the key format, the drift check's specification, the 10-run minimum, the rule for $P'$, and every other revision
    14 and 15 rule (D2 §7, item 8);
  - W8 in part, B10-A11, and the rest of the authors' review.
- For agenticStats:
  - name D3's library function for $L$ and the commit to pin (M11 names neither, so D2 cites D3's merge `53e11aaf`);
  - write and unit-test the drift-check function, and confirm that the launch-time field and the `<key>|drift` seed
    suit it (M7);
  - confirm that clamping rescaled values within 8 ulp before `bounded_mean_bound` fits the code, or add the tolerance
    there (M4);
  - re-sync ast:0012, ast:0013 and ast:0017, as agenticStats offered, now that the §5 rows are fixed.
- M3's figures were checked against the run-4 notes at baseAgent `7ca667b3` (the merge of PR #574) by baseAgent's
  technical audit.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 15): header; status note (M2); §1, the drift check (M7); R7 (M12); §2, "Few
  runs" (M9, M10) and the split-by-$P$ and prefix keys (M1); §5, the $L$ row (M4); §5.1 (M11); §5.3, the citation
  (M14), the key format and exceptions (M1, M8), the clipping note (M13) and "Betting for all" (M3); §7, item 8.
- `01-research-plan.src.md` (revision 36): header; §5, item 3 (M4).
- `analysis-plan.md`: item 4 (M1, M7, M8, M9).
- `README.md`: status.
- `02-adversarial-conflict-audit.md`: inline markers on the revision 15 section's rows; the new last section.

**Ledger check.** Lines 1 to 2348 (to the end of agenticStats' audit of revision 15) equal the placed base except on
lines 2233, 2240, 2242, 2245, 2247, 2250, 2251, 2252 and 2258. On each, removing the inserted marker gives back the
base line.

**baseAgent's doubled audit of revision 16 (2026-12-01).** Three blocking items, all fixed: the key leaves no choice
(`slug` or the comparator name, `cell`, constancy across runs or stop, `<n>` without sign or leading zeros, no spaces,
LLM setting as a, and between benchmarks the plan's order); D2 states no Experiment 1 outcome (its status note now
points to agenticStats' own account); and M3's notes are cited at `7ca667b3` (PR #574). Notes taken: the $T = 8$
reconciliation (mainly D5's smaller spread of run values); no single launch-time field means the drift check is not
run; R5's band and pointwise intervals use different keys; the M5 marker moved to the end of its paragraph. The
ledger's new section has a row for these.

**Second pass (2026-12-01).** Blocking, both fixed: the analysis plan lists the benchmark names and their order
(ZI-C, TAKE, ZIP, ZIP-posted, ZIP-tuned, GD, ZI-U, D5-PLAN §2's order), a benchmark's cell is its world's name under
`worlds`, and a language-model setting's fields are `model.slug` and the top-level `cell`, which must equal
`manifest.model.slug` and `manifest.cell`; and D2 and this file name agenticStats' audit by its commit, `54b37ad`.
Notes taken: the M3 reconciliation is labelled baseAgent's inference, with 8.2× at 60 runs against a median over 60
to 1,000; the drift check's field, tie and key rules; the operator attribution for "Betting for all"; "no Experiment
1 outcome" in D2's opening; and the 2258 marker names revision 15's D2. The ledger has a row for these.

**For placement.** Regenerate the `.md` renderings, rebuild the term index, and run term-check, citation-audit and
the history check. The package holds no bibliography change, no project data and no publisher text. Its key examples
are placeholders, and it states no Experiment 1 outcome.
