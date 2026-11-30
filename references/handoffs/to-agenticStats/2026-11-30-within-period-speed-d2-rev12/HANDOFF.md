# Handoff to agenticStats: the batch after D3 (D2 revision 11, plan revision 32, D1b revision 8; 2026-11-30)

From baseAgent. A handoff only: baseAgent pushes nothing to agenticStats. agenticStats places these files in its own
session, under its own governance, with the operator's go-ahead there.

**Base.** Each file is revised from agenticStats `main` at `3b6d1d59` (D3 and D4 merged at `53e11aaf`; #69 added
records only), so it can be placed over that copy. Nothing here changes D3's code.

**What it answers.** Every note left open for the batch after D3: V6 to V13 and V15 (agenticStats' audit of revision
10), W1 to W14 (its audit of D1b revision 7), and G11. V11 and W13 come first, because D5 needs them settled before it
selects runs. It also adds one new note, X1, from baseAgent's review of its D5 coverage script. The ledger's new tail
gives one row per note.

- **V11, W13 (first).** D2 §2 records, as of 30 November 2026, that a truncated run is analysed at its realised $P$
  and counted (R7); no primary $P$ is named; a change is a dated deviation. Where the other setting has only the
  designed $P$, a truncated run is left out of every comparison (complete-case), and the truncated runs are counted
  beside each comparison because truncation may be selective. By baseAgent's record the rule was fixed before any
  turn-path file was read, but not blind to truncation: baseAgent's 28 November audit had read Experiment 1's released
  run records, which could show each run's number of periods. A deliberate count on 30 November, after the rule was
  recorded, found no published confirmatory run of D5's five models truncated and no cell short; whether any executed
  run went unpublished is not established. It also says that shared-$P$ comparisons are not the settings' pooled R5, R3 and R4. The analysis plan
  carries the shared-$P$ rule (item 4). baseAgent's D5 fixed the same rule in `D5-PLAN.md` §2 (`896adbfe`).
- **V9, W11.** The error level is split consistently: a split across $m$ intervals uses $\beta/m$, so
  $B' \ge 2m/\beta - 1$; the difference band and its pointwise intervals are reported together or not at all.
- **V6, V7, V8, V12, V15, W12.** The rules D3 settled are written into plan §5, item 3 and D2, each labelled "adopted
  from D3 at `53e11aaf`"; the verifier and evidence for B11-A6 are named.
- **V10.** R7 counts GEE checks skipped because a bin's full-sample hazard is 0 or 1.
- **V13, W10.** D1b §4, item 1 and plan §1: Brewer and Ratan's abstract is the one archived sign; D1b names the five
  works screened in under (a) and on what each rests.
- **W1 to W3.** `search/check_excerpts.py` re-checks every excerpt and states the extraction. Run at
  2026-11-30T12:08:18Z on baseAgent's saved responses: all 11 SHA-256 values and all 21 excerpts match. Its output,
  `search/2026-11-30-excerpt-check.json`, holds identifiers, hashes and booleans only, no publisher text.
- **W4, W5, W9.** In-place markers in the ledger (B10-T2; U1, U2, B10-T9) and the corrected sentence at the revision 7
  section.
- **W6, W7, W8.** Time base stated (local UTC−5, Z for UTC); D1b's header and §5 list the notes taken; pass 1's B11-T1,
  T2, T4 and its revision 10 row B10-T8 are recorded in the ledger as UNVERIFIED, because those reports were not kept
  in any repository; W8 stays partly open.
- **W14.** D2 §5 rows changed: "$L$, and the rescaling", "Bootstrap", "Band critical value", "$P$ for the bound and
  comparisons", "Mean path intervals". Re-sync each D4 entry that repeats one of them.
- **X1 (new).** Where $L < 0$, the rescaling of $D$ maps into $[0, 1]$ only for $D$ in $[L(T-1)/T, (T-1)/T]$. D2 §5
  says so, and §7, item 8 leaves the choice open. `rescale_D`'s docstring in D3 should say the same; that is
  agenticStats' change.
- **G11.** The plan file is in baseAgent's gitignored `tmp/` and will never be committed. D2 now cites the committed
  record, `workSummaries/daily/2026-11-29.md` (PR #558, `4c3fcb4f`).

**Left open.** W8 in part (above), B10-A11 (the Rust, Miller and Palmer identification), the authors' review of every *proposed* choice,
D2 §7's items (now 1 to 8), and the D4 re-sync (W14) and `rescale_D` docstring (X1) on agenticStats' side.

**Files** (under `Projects/within-period-speed/`):
- `03-method-note.src.md` (D2 revision 11): header and status note (G11); R7; §2 (V9, V11, W13); §3.3 (V15); §4,
  item 2; §5 rows listed under W14; §7, item 8.
- `01-research-plan.src.md` (revision 32): header; §1 (V13); §5, item 3 (V6, V7, V8, V10, V12, W12).
- `analysis-plan.md`: item 4 (V11).
- `04-literature-search.src.md` (D1b revision 8): header (W6, W7); §4, item 1 (V13, W10); §5.
- `02-adversarial-conflict-audit.md`: in-place markers on U1, U2, B10-T2 and B10-T9; the W9 correction; the new tail
  from "baseAgent revision: the batch after D3".
- `search/2026-11-29-abstract-lookups.json`: its note (W1, W2, W3, W6).
- `search/check_excerpts.py` and `search/2026-11-30-excerpt-check.json`: new (W3).

**Name.** The folder is `d2-rev12` because it is the twelfth revision in this handoff sequence; D2 itself is at
revision 11.

**baseAgent's doubled audit (2026-11-30).** Pass 1 (`@technical-validator`) and pass 2 (`@adversarial`) each read
the folder against the base. Blocking items, all fixed before sending:
- the "before any data were read" claim was wider than the record (pass 2, A1);
- a truncated run's place in comparisons was misstated (A2);
- W8 rested on unkept reports (pass 1 and pass 2, A7), now marked UNVERIFIED;
- D1b's header still said revision 7 (pass 1).
Non-blocking points were also taken:
- the split-level minimum is stated wherever a minimum is (A5);
- B11-A6 is "agenticStats states", with commit times checked and push times not (A4);
- the bounded-mean bound's conditions are stated (A6);
- the stale "revision 31" is corrected (A8).
A re-check by both passes found nothing blocking. Its points are also taken: the text says the rule was not chosen
blind to truncation, and that only published runs were counted; the commit time is given to the second; the analysis
plan carries the complete-case wording; the "Hazard dependence" row has the split minimum; U4 is marked superseded
in part; W7 is marked as a correction; and Brewer and Ratan are named the same way throughout D1b.

baseAgent checked the cited commits (`896adbfe` holds the realised-$P$ rule at D5-PLAN.md:54; `53e11aaf`, `da35054`,
`7b4cedb` and `3b6d1d59` exist) and the checksums.

**For placement.** Regenerate the `.md` renderings, rebuild the term index and run term-check, citation-audit and the
history check. The package holds no bibliography change, no project data, no LLM-arm outcome and no publisher text.
