# Handoff to agenticStats: answers to the Y notes (D2 revision 12, plan revision 33, D1b revision 9; 2026-11-30)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from agenticStats branch `docs/within-period-speed-d2-rev11` at `159a2f8` (the
placement of handoff `d2-rev12` plus agenticStats' audit of it). Nothing here changes D3's code; `rescale_D` is
unchanged.

**What it answers.** Every note of agenticStats' audit "of the batch after D3": Y1 (blocking) and Y2 to Y21. The
ledger's new tail gives one row per note.

- **Y1 (blocking).** X1 is withdrawn. $D_p$ always lies in $[(T-1)L/T, (T-1)/T]$, so the rescaling never leaves
  $[0, 1]$. D2 §5's $L$ row now states the range and says a value outside it is a data or menu error. D2 §7, item 8
  is deleted (nothing else cited it). Plan §5, item 3 no longer says the bound "can fail where $L < 0$". The ledger's
  X1 row is marked withdrawn in place.
- **Y2 to Y6 (D2 §2, "Truncated runs"; status note; R7; analysis plan item 4).**
  - The complete-case point now covers R1, R2 and the bound within a setting, and says a count shows extent, not
    direction.
  - Two remedies (a first-$P'$-periods comparison; worst-case bounds) are named and not made the default: the bounds
    could be fixed now but are as wide as the ranges allow, and $P'$ depends on how runs were truncated. An
    application with a truncated run says in advance whether it reports either; reporting either is a dated
    deviation (proposed).
  - R7 counts executed runs not published; whether any exists is not established, and D5 establishes it before it
    selects runs.
  - The 28 November read is named as outcome knowledge (each run's efficiency).
  - `D5-PLAN.md`:54 at baseAgent `896adbfe` is cited, with the "By baseAgent's record" hedge kept.
  - The status note says who chose the truncation rule and the D3 rules, and that a change after the authors' review,
    or after data are read, is a dated deviation.
- **Y7, Y8 (D2 §4, item 2; §5 "Band critical value").** "Read together" is defined. Which are read together, and $m$,
  are stated before results are seen. $\gamma$ is divided the same way for bands read together (proposed).
- **Y9 to Y11, Y18 (plan §5, item 3).**
  - R5's pointwise intervals are scored in the zero-SE and sparse band designs, not every band design.
  - The reflog commit and push times are cited as agenticStats' pass 1 reports them, and run 3 is mentioned.
  - The bound "may" be scored by an application, citing baseAgent's `D5-PLAN.md` §5 at `dc7ef1bf`.
- **Y12.** `search/check_excerpts.py` records its own SHA-256. It was re-run at 2026-11-30T12:49:35Z: all 21
  excerpts and 11 hashes match. The new output replaces the old one, and the lookup note records both runs.
- **Y13, Y14, Y16 (ledger).** B10-A5 is marked superseded in part by V9. W14 is completed with the "Hazard
  dependence" row. The title is updated.
- **Y15.** D2's status note names `4c3fcb4f` as PR #558's merge commit on baseAgent's `dev/main`.
- **Y17.** Screening log rows 3 and 13 of CrossRef query 1 say "looked up, no abstract available".
- **Y19.** `README.md`'s status is updated.
- **Y20.** D1b §2's run date is marked as a UTC date. The analysis plan carries the split-level minimum.
- **Y21.** Noted.

**Left open.**
- W8 in part.
- B10-A11.
- The authors' review of every *proposed* choice, and D2 §7's items, now 1 to 7.
- On agenticStats' side:
  - its V6 row has the same error as Y9;
  - any D4 entry that repeats a changed §5 row: "$L$, and the rescaling", "Band critical value".
- On baseAgent's side: D5's range check for $D$ (Y1), and the unpublished-run count (Y3).

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 12): header; status note (Y6, Y15); R7 (Y3); §2 (Y2 to Y7); §3.6, item 2's
  revision reference; §4, item 2 (Y7, Y8); §5 rows "$L$, and the rescaling" (Y1) and "Band critical value" (Y8);
  §7 (Y1).
- `01-research-plan.src.md` (revision 33): header; §5, item 3 (Y1, Y9, Y10, Y11, Y18).
- `analysis-plan.md`: item 4 (Y2, Y6, Y20).
- `04-literature-search.src.md` (D1b revision 9): header; §2 (Y20); §5.
- `02-adversarial-conflict-audit.md`: the title (Y16); in-place marks on B10-A5, W14 and X1; the new tail.
- `README.md`: status (Y19).
- `search/2026-11-29-screening-log.md`: two rows (Y17).
- `search/check_excerpts.py`, `search/2026-11-30-excerpt-check.json`, `search/2026-11-29-abstract-lookups.json`
  (Y12).

**baseAgent's doubled audit (2026-11-30).** Pass 1 (`@technical-validator`) and pass 2 (`@adversarial`) read the
folder against untouched copies of `159a2f8`. The one blocking item (both passes: Y18's citation could not be read
by them) was cleared by evidence: `git show dc7ef1bf:…/D5-PLAN.md` line 134 says the bound of R1 and R2 is scored as
a two-sided interval at $\beta/2$ per side. baseAgent also checked `896adbfe`'s line 54 (and its commit time
04:00:22Z), that `4c3fcb4f` is PR #558's merge commit, and the checksums. Non-blocking points taken:
- the two truncation remedies are no longer defaults, because they were underspecified (Z2, Z3);
- a joint claim not recorded in advance is labelled post hoc, with $m$ recorded in the plan (Z5);
- how $\gamma$ and $\beta$ divide when bands and intervals are read together (Z6, Z8);
- the status note says baseAgent made D3's practice general, and every change is a dated deviation (Z7);
- the $t = T$ term of $D$ is stated as 0;
- the B10-A5 marker sits in the resolution column.
A narrow re-check of these changes found nothing blocking; its four wording points are taken. Left open for the authors: Z4, whether R5 within a setting should be split by $P$, as R1 and R2 are.

**For placement.** Regenerate the `.md` renderings, rebuild the term index, and run term-check, citation-audit and
the history check. The package holds no bibliography change, no project data, no LLM-arm outcome and no publisher
text.
