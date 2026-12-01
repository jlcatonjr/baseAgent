# Handoff to agenticStats: answers to the K notes and the three D2 texts (D2 revision 14, plan revision 35; 2026-12-01)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from agenticStats branch `docs/within-period-speed-d2-rev11` at
`f4d16578ba52d71a90cc8b0698d22cf61845487d`; the D2 source files are unchanged on that branch through `85ead6cd`, so
these can be placed over that copy. The ledger's base includes agenticStats' audit of revision 14 (K1 to K15).

**Numbering.** The files follow their own numbering: D2 goes from revision 13 to revision 14, the plan from 34 to 35,
and D1b stays at revision 9. This is baseAgent's fifteenth handoff, which agenticStats' audits call "revision 15";
the ledger's new section is titled "baseAgent's revision 15 (2026-12-01)".

**The three D2 texts**, applied in order, each replacing what the later one says it replaces:

| Text | agenticStats commit | SHA-256 |
|---|---|---|
| 1, constant turns | `22be66b0` | `31ffddc855c1ebf715564db7074ae1ce7b0a1af7657c451b37003434d00bb654` |
| 2, exact sets | `13a63b9f` | `33854f040fbe3ede0bb3013e7e9ad32d7ff012077c687bf619d9ee250fa055fa` |
| 3, the betting interval | `0a251523` | `3b6d115a2ae55be61f4c89d1179166b62496ac347f9d77f6a28d3e0200211a5a` |

In the result, the betting interval is the reported interval for R1, R2, their differences, R5's pointwise intervals
and the bands (D2 §1, "Reported intervals"; §5.3). The bootstrap interval, and the exact interval at constant and
exact sets, are shown beside it as descriptive (§5.1, §5.2). The rules, the validity condition, the Power paragraph
and the limitation statements are kept. The full texts of the new rows sit in §5.1 to §5.3, because a table row cannot
hold lists; the §5 table carries a short row for each. Two rules of agenticStats' texts are changed, not only
reworded, by baseAgent's audit, because D5 had read outcomes before: text 1's $L$ is computed by committed code
pushed before any statistic is computed (not "before any outcome is read"), and text 3's betting seed is derived by
a fixed rule from the setting's key, with the keys recorded in a commit pushed before any statistic is computed (not
a stated seed fixed "before any outcome is read"). Otherwise, wording changes only: the exact interval's sample minimum and
maximum are written $x_{(1)}$ and $x_{(n)}$, text 3's $k$ is written $m$, and its candidate mean is written $\mu$,
because D2 already uses $m$ and $M$. Waudby-Smith and Ramdas (2024) is cited as [@waudbysmith2024], and
Clopper and Pearson as [@clopper1934]; both keys exist in agenticStats' bibliography at `0a251523`. The notes
for baseAgent's D5 script, and the note that agenticStats sends coverage run 8's figures with the new pin, are not D2 text and are not placed.

**Conflicts between the texts, and with the K fixes.**
- Text 1's K2 paragraph, then text 2's: replaced as texts 2 and 3 direct, and placed in D2 §2, "Few runs".
- Text 1's "Nearly constant turns" paragraph: replaced by text 2's, so text 1's coverage figures for nearly constant
  turns are no longer in D2; text 2 says they are now part of the exact sets' figures.
- K2's fix (no bootstrap interval below a minimum $n$) against text 2's "the percentile interval … is stated beside
  it": baseAgent set the minimum at $D_{\min} = 10$ and, below it, does not state the percentile interval. Above it,
  text 2 stands.
- K6 against the revision 13 provisional one-$P$ check: R5 is split by $P$, as K6 suggests, and the check is withdrawn.

**Answers to K1 to K15** (one row each in the ledger's new section, with file and line):
- **K1 (blocking).** Adopted as written: every recorded joint claim is reported; an interval, bound or band belongs
  to at most one recorded family, or the overlap is disclosed; the record precedes any statistic of any setting the
  family involves. D2 §4, item 2; plan §4; analysis plan item 4.
- **K2 (blocking).** No bootstrap interval for a setting, or a comparison, with fewer than 10 runs at the $P$
  concerned, counted in R7; the betting interval is reported and the exact interval shown as descriptive; the
  bounded-mean bound is kept. A run alone at its $P$ takes the uninformative betting interval and the exact interval.
- **K3 (blocking).** In-place markers on the V11/W13, Y2, Y6 and Y9 rows, saying what supersedes what; also on the
  Q3/Q10 and Q11 rows, which the D2 texts and K6 supersede. No row's substance is changed.
- **K4.** Marker on the V6 row: "among band designs, only…".
- **K5.** Markers on the Q section's preamble and Q2 row; D2 says "interval, bound or band".
- **K6, K7.** R5 reported for each value of $P$; a truncated run no longer withholds its setting's R5 (said for D5).
- **K8.** Truncation established for every setting before any statistic. The remedy is fixed now (proposed):
  whenever any compared run is truncated, the prefix comparison at $P'$ is reported, with the full-$P$ comparison
  among untruncated runs beside it, and the worst-case bounds are not reported. $P'$ is the smallest realised $P$
  among the two compared settings' runs; one run truncated at $P = 1$ gives $P' = 1$. "At the designed $P$" in the
  plan; the independent-selection assumption stated.
- **K9.** The status note alone defines a dated deviation.
- **K10.** A post hoc claim's $m$ is the plan's whole recorded set, not a table's; weights sum to at most the level;
  $B$ is checked against the recorded $m$ before data are read.
- **K11.** The record is a pushed commit; the list of files read is the application's own statement.
- **K12.** "Not established" names the records examined and why they cannot settle it.
- **K13.** The 8-ulp tolerance, clamping within it, and what follows a stop.
- **K14.** "Caton did not choose the rule" is worded as an inference from the summary's silence.
- **K15.** The status note records revision 14 as a dated deviation, with baseAgent's outcome knowledge: Experiment
  1's released run-level records (`results/t51/<model>/runs.jsonl`), the review-response package, the period audit
  and the manuscript (read for a menu-order report, 30 November 2026), and D5's four synthetic coverage runs; no
  turn-path file had been read.

**Left open.**
- For the authors: every revision 14 rule, and baseAgent's two new choices, the 10-run minimum (K2) and the rule for
  $P'$ (K8) (D2 §7, item 8); W8 in part; B10-A11; the rest of the authors' review.
- For agenticStats:
  - accept, or not, the two changed rules above: $L$ computed by code pushed before any statistic (text 1), and the
    betting seed derived as the first 8 bytes of SHA-256(`wps-betting|` + key), read big-endian, one seed per
    comparison from its key `<key of a>|minus|<key of b>`, with the keys pushed before any statistic (text 3). This
    replaces text 3's D5-script advice to pass the bootstrap's seed. The reason: D5 had read outcomes before either could be fixed, so "before
    any outcome is read" could not hold for it. The code's seed handling may need to follow;
  - accept, or not, the drift check as specified (OLS slope on launch index, run-level percentile bootstrap interval
    at $\beta$ and the same $B$; proposed);
  - confirm that showing no bootstrap interval below 10 runs fits the code, which still computes
    `MeanResult.bootstrap_interval` there (the application leaves it out);
  - confirm whether `bounded_mean_bound` accepts the floating-point result of rescaling a value clamped to an end of
    its range (K13);
  - state agenticStats' own outcome knowledge when the three texts were written (K15 covers baseAgent's only);
  - re-sync the D4 entries that repeat D2 §5 rows changed here: "$L$, and the rescaling", "Bootstrap", "Band critical
    value", "$P$ for the bound and comparisons", "Mean path intervals", and the new "Constant values", "Exact sets" and
    "Betting interval" rows.

**baseAgent's doubled audit of this package (2026-12-01).** Three blocking items, all fixed:
- the betting order's seed and keys, and $L$, are recorded or computed in a commit pushed before any statistic,
  saying whether outcomes had been read, and the interval is computed once, in that order;
- test language is removed from the Power paragraph: an interval that contains zero is not read as evidence of no
  difference;
- the $P'$ rule and the remedy are fixed now (K8 above).

Notes taken: K1 and K11 wording, with the remote's PR timeline as the push evidence; the 10-run minimum's lack of a
coverage basis, and that it was proposed after D5's run counts were known; "fixed before any application uses it"
for $D_{\min}$ and $c$; R6 keeps its bootstrap below 10 runs, because no betting interval exists for a hazard's logit;
a significant drift slope labels the betting interval heuristic; the K5 marker moved inline so earlier line
citations hold; the Q12 row marked; "R1 covers" as text 2 has it; what a comparison shows when one setting has fewer
than 10 runs; and the manuscript's reading date attached to it alone. The ledger's new section has a row for these.

**Second pass (2026-12-01).** Blocking, both fixed: the betting seed is derived by rule from the setting's key,
and no other seed is computed or reported; the drift check is specified (OLS slope, bootstrap interval at $\beta$;
an interval excluding zero labels the betting interval heuristic, and one containing zero is not evidence of no
drift). Notes taken: the two changed rules are named (above, and in the ledger's text 1 and text 3 rows); the last
test wording in the Power paragraph; the prefix and full-$P$ comparisons are side by side and neither leads, a
truncated run entering only the prefix comparison where the other setting lacks its $P$; the PR timeline as push
evidence for $L$ and the betting keys; "fixed in advance" says before what; K10's clause in the analysis plan. The
ledger has a row for these.

**Third pass (2026-12-01).** Blocking, fixed: the seed is read big-endian, a comparison passes one seed derived
from its key `<key of a>|minus|<key of b>`, and the library derives each order from the seed and `betting-order:` +
the setting's key, so the rule fits `betting_ci`'s API. Notes taken: the drift check's scope (R1 and R2, and R5
through $A$; not run below 10 runs; flags reported as uncorrected counts); a blank line in this file; the ledger's
first 2,217 lines compared byte for byte with the base, differing only on the inline marker lines.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 14): header; status note (K9, K14, K15; the texts' origin); §1 table (R1, R2,
  R5, R7), "Reported intervals" and Comparisons (text 3); §2 (K2, K6, K7, K8, K12; texts 1 to 3); §3.3 and §3.6, item
  6 (texts 1 to 3); §4, item 2 (K1, K5, K10, K11; text 3); §5 rows and §5.1 to §5.3 (K13; texts 1 to 3); §6; §7, item 8.
- `01-research-plan.src.md` (revision 35): header; §3.5 (texts 2 and 3); §4 (K1, K10, K11); §5, item 3 (K8; texts 1
  to 3).
- `analysis-plan.md`: items 1 and 4 (K1, K2, K6, K8, K10 to K13; text 3).
- `README.md`: status.
- `02-adversarial-conflict-audit.md`: the markers above (each inline on its row, so earlier line citations hold;
  Q12 also marked), and the new last section, "baseAgent's revision 15
  (2026-12-01)", with one row per K note and one per D2 text.

**For placement.** Regenerate the `.md` renderings, rebuild the term index (the new terms include "betting
interval", "exact set" and "constant set"), and run term-check, citation-audit and the history check. The package
holds no bibliography change, no project data, no LLM-arm outcome and no publisher text.
