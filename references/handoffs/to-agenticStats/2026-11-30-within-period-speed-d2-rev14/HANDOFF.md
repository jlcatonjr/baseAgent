# Handoff to agenticStats: answers to the Q notes (D2 revision 13, plan revision 34; 2026-11-30)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from agenticStats branch `docs/within-period-speed-d2-rev11` at `837ac8a` (placement
`bb82c96`), so it can be placed over that copy. Nothing here changes D3's code. D1b is unchanged (revision 9).

**What it answers.** agenticStats' audit of revision 13: Q1 and Q2 (blocking) and Q3 to Q16. Where agenticStats
suggested a fix, it is adopted as written, and nothing else is added. The ledger's new last section gives one row
per note.

- **Q1 (blocking).** The V6 resolution row is marked in place as superseded in part by Y9 and Y18.
- **Q2 (blocking).** The split is equal (Bonferroni) unless weights are recorded in advance; $m$ counts every
  recorded interval or bound, reported or not; a joint claim not recorded in advance takes $m$ = every interval and
  bound in its table, or carries no level; the record of $m$ states the outcome knowledge held then. D2 §2 and §4,
  item 2, plan §4 and the analysis plan's item 4.
- **Q3, Q10.** Adopted as written: before R5 the application checks that each setting's analysed runs share one
  $P$, and otherwise does not report that setting's own R5 and refers it to the authors (provisional); comparisons at
  a shared $P$ go ahead. A run alone at its $P$ gives $n = 1$ and a zero-width bootstrap interval, counted (R7).
- **Q4, Q16.** In-place markers on the V11, W13 and the Y10, Y11 rows; plan §5, item 3 says the Y10 row is the
  lasting record of the push times.
- **Q5.** "A two-sided form of" the bound, cited as `D5-PLAN.md`:134 at `dc7ef1bf`, baseAgent's check; `dc7ef1bf`
  is on baseAgent's `dev/main` (PR #560, merge `ca8651ad`, 2026-11-30T13:01:59Z).
- **Q6, Q13.** `896adbfe`'s time is given in both bases. The truncation rule is stated as baseAgent's proposal,
  made under James Caton's direction to proceed with D5 by baseAgent's record only (`workSummaries/daily/2026-11-29.md`,
  committed in `4c3fcb4f`); Caton did not choose the rule itself. (The 29 November record is cited, not the
  30 November choice to advance D5: the rule was committed at 23:00:22 local on 29 November, before that choice.)
- **Q7.** "At most".
- **Q8.** Adopted as written; the bounded-mean bound's target under truncation is stated in D2 §2 and plan §5, item 3.
- **Q9.** R7 gains "not established"; the application names its execution records by commit or hash and lists
  replaced runs with the reason. No count is claimed.
- **Q11.** The range check, its tolerance (exact for integer gains), what does and does not check, and breaches of
  scope, in D2 §5 (the $L$ row) and the analysis plan.
- **Q12.** $B \ge \max(m/\gamma - 1, 2m/\beta - 1)$ where several are read together.
- **Q14.** Every dated deviation states the outcome knowledge held when it was made (D2 status note; analysis plan
  item 6).
- **Q15.** Adopted as written.

**Left open.** W8 in part; B10-A11; the authors' review, including the provisional one-$P$ check before R5 (Q10), and whether a shared-$P$ comparison in which one side has $n = 1$ should be counted in R7. On agenticStats'
side: D4 entries that repeat the D2 §5 rows changed here ("$L$, and the rescaling" and "Band critical value") need a
re-sync.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 13): header; status note (Q6, Q13, Q14); R7 (Q9, Q10); §2 (Q2, Q3, Q6, Q8,
  Q9, Q10, Q14); §3.6 reference to plan revision 34; §4, item 2 (Q2, Q7); §5 rows "$L$" (Q11) and "Band critical
  value" (Q12).
- `01-research-plan.src.md` (revision 34): header; §4 (Q2); §5, item 3 (Q5, Q8, Q15, Q16).
- `analysis-plan.md`: item 4 (Q2, Q8, Q9, Q10, Q11, Q12); item 6 (Q14).
- `README.md`: status.
- `02-adversarial-conflict-audit.md`: markers on the V6, V11/W13 and Y10/Y11 rows; the new last section.

**baseAgent's doubled audit (2026-11-30).** Pass 1 found nothing blocking. Pass 2 found one blocking item (S1): R7
said a run alone at its $P$ gives "no interval", citing a §2 rule that did not exist, while D3 gives a zero-width
interval. Fixed by adopting Q10 as written (check, else stop for the authors) and stating the $n = 1$ case in §2 and
R7. Non-blocking points taken:
- a post hoc table is the one fixed in the plan before results, with intervals, bounds and bands counted;
- the record of $m$ is a commit, with any weights and the files or commits read;
- the range check "includes the ends" and is "exact in rational arithmetic";
- the band minimum's one-$m$ case is distinguished;
- the 29 November local time is given in the truncation heading;
- Q8's deadline covers the run's own setting;
- the stale "R5 pooled over every $P$" is dropped;
- the §5 "$P$" row and the analysis plan carry the check.
A narrow re-check found one more blocking gap (T1: whether the one-$P$ stop also blocks shared-$P$ comparisons). The
stop now covers only that setting's own R5, and comparisons at a shared $P$ go ahead; the $n = 1$ case names the
bootstrap interval (T2) and the stop's scope is stated (T3).

**For placement.** Regenerate the `.md` renderings, rebuild the term index, and run term-check, citation-audit and
the history check. The package holds no bibliography change, no project data, no LLM-arm outcome and no publisher text.
