# D5: the within-period speed analysis of Experiment 1 (plan, fixed before any data is read)

Plan of 29 November 2026, baseAgent. It is milestone D5 of agenticStats' research plan for the within-period speed
of convergence (`Projects/within-period-speed/`, D1 revision 31, D2 revision 10 at agenticStats `1a16d2d2`; the D3
functions at the commit agenticStats sends when D3's audit closes, pinned in §6). This analysis is **descriptive and
secondary**: it is not part of Experiment 1's registered analysis (`plan/ANALYSIS_FROZEN_*.json`), it makes no
confirmatory claim, and it changes nothing in the registered results.

**Why it is written now.** No turn-path file has been read by any agent when this plan is written. The control files
are being produced (`tmp/operator/exp1-turn-paths-controls.sh`), and the T51 files are produced on Kevin's machine. No
agent reads either until this plan and the coverage design (§5) are committed, and no agent reads a T51 file until a
release covers it (Experiment 1's exposure rule, D9). Any change after a file is read is recorded as a departure
(§8).

**Operator decisions (James Caton, 29 November 2026).** Every language-model cell is compared with every control arm
that has the same menu type. The five models with a completed, approved plan are analyzed.

## 1. Data

- **T51 turn paths** (`baseagent-turn-paths/v2`, kind `t51`), one file per model, written from the run journals by
  `experiments/harness/exp1_turn_paths.py` and covered by a release. Only **confirmatory** runs of the five core cells
  are analyzed. Extensions, robustness (temperature-zero), finer-grid and reversed-menu runs are not.
- **Control turn paths** (v2, kind `controls`): the final comparator blocks `controls_final_v16`, `_v19`, `_v20` and
  `_v22` (1,000 runs per cell, seeds 300001 to 301000), re-run under each configuration's pinned wheel and checked run
  by run against the recorded `trace_sha`.
- **Each model is compared only with the comparator block of its own configuration.** The expected mapping is:
  - v16: gpt-4o-mini and jev-1.13;
  - v19: gemma-4-31b-it-deepinfra;
  - v20: gemini-3.1-flash-lite, cohort 3;
  - v22: gpt-6-luna.

  D5 confirms the mapping from each model's approval record and `MODEL_STATE.json` before it reads any path, and stops
  on any difference.
- **Menus, values and costs** come from the configuration. D5 does not read them from the files. A trader's menu is
  `menu_for(role, valuation, unconstrained)` on the price grid (step 5). From the menus D5 builds each period's
  feasible-pair matrix, $M^{*}$, $E^{*}$ and $L$, with D3's `menu_summary`.
- **Checks before any statistic.** Every period's trades must reproduce its gains path (`speed.trades_match_gains`).
  Each path's final gains over $M$ must equal the run's recorded period efficiency, within `speed.TOLERANCE`. Each
  file's SHA-256 must equal the one its release names. A failure stops D5 for that file; it is never skipped.

## 2. Settings and comparisons

- **Settings.** A setting is one model in one core cell, or one control arm in one world.
  - The core cells are LS-B (symmetric), LT-B (steep), LL-B (lopsided) and LS-A (symmetric, tier A), all on
    constrained menus, and LS-U (symmetric, unconstrained). Every cell uses no trade cap and grid step 5.
  - The control settings are the arms of the same configuration in the same world, with no cap and grid step 5.
- **Comparisons** (operator decision):
  - LS-B, LT-B, LL-B and LS-A are each compared with ZI-C, TAKE, ZIP, ZIP-posted, ZIP-tuned and GD in the same world.
  - LS-U is compared with ZI-U in the symmetric world. That comparison is labelled "the model under LS-U's menu and
    wording, against ZI-U", never "the model without the no-loss rule". Removing the rule also changed the menu's
    content, length and order, the prompt's wording and the room for misread replies, and ZI-U is blind to all of
    these (`integration/menu-order-confound-2026-11-30/REPORT.md`). Within-period "divergence" in LS-U is described
    as a symptom, not read as a speed of convergence.
  - That is 4 × 6 + 1 = 25 comparisons per model, and 125 in all.
- **Models are never pooled, nor are benchmarks or worlds.** Each comparison is read on its own (D2 §4, item 2). No
  comparison is a test.
- **Number of periods.** Every Experiment 1 run has $P = 5$ periods, so every comparison is at the shared value of
  $P$ (D2 §2). A T51 run that ended with fewer periods is analyzed at its realised $P$ and counted (R7). A
  comparison at a value of $P$ the other setting lacks is not made, and is counted (R7).

## 3. Statistics (D2 §1, R1 to R7, with D2 §5's conventions)

- **Per setting:**
  - R1 and R2: time-weighted efficiency $A$ and delay loss $D$, with run-clustered bootstrap intervals and the
    bounded-mean bound, over all $T = 20$ turns;
  - R3 and R4: turns to threshold $\tau_q$ and $\kappa_q$ for $q \in \{0.5, 0.8, 0.9, 0.95\}$, with "never", $E^{*}$,
    and the unattainable flag;
  - R5: the mean level path, with the sup-t band and pointwise intervals, reported together or not at all;
  - R6: the trade-arrival hazard by turn bin, buyers and sellers separately, with the GEE comparison as a flag;
  - R7: every count D2 lists.
- **Per comparison:**
  - the differences in R1 and R2, with intervals;
  - R3 and R4 shown side by side;
  - the difference path, with its band and pointwise intervals.
- **Levels.** $\beta = \gamma = 0.05$ (nominal), $B = 2{,}000$. The seed for each setting and comparison is derived
  from its name, and the derivation is stated with the results.
- **The stopping turn in R6.** In these cells no period can stop partway through a turn: there is no cap, so the only
  stops are `quiet` and `turn_limit`, both checked at the end of a turn (cda v15 spec §3). So `stopped_partway` is
  false throughout. Quiet stops are driven by trading, so every comparison of hazards at and after the first turn at
  which a quiet stop can fall is flagged (D2 §3.1). A quiet stop can fall at the end of turn 8, after 8 quiet turns.
- **Losses.** Where a cell's menus make losses possible, the setting is flagged with its share of non-monotone paths,
  and R1 and R2 use the rescaled range ($L$ from the menus). This is computed from the configuration, not assumed.

## 4. What is reported

For each model, a table of R1, R2 and R7 by cell, and a table of the 25 comparisons' differences in $A$ and $D$, each
with its interval. The figures are:
- per cell, the mean level paths of the model and its benchmarks, each with its band;
- per comparison, the difference path with its band;
- the distributions of $\kappa_{0.9}$ and $\tau_{0.9}$, side by side;
- the hazard by turn bin, by side.

Every figure and table names the agenticStats commit, each function's catalogue id and status, $B$, the seeds and
the coverage verdicts (§5) for the run counts involved. The results go into the analytics app's Within-period speed
page, as released data only, and into a short report for the authors.

## 5. The coverage design (agenticStats D3 pass 2, and D1 §5, item 3)

D3's own coverage grid ($T = 8$, five buyers, equal gains) does not carry over to Experiment 1, so D5 runs its own
coverage study before reading any data. Its script is committed with this plan, before it is run, and its grid is
final once committed, except for the run-2 additions recorded under "Run 1 and run 2" below, which were made after
run 1's results and before any data was read. Every run's verdicts are reported. The latest run's are the ones
attached to results (run 4's, since 1 December 2026), and each earlier flag that a later run clears is listed beside
it, with the method change that cleared it. No further design is added: any change after run 2's commit is recorded
as §8 says.

- **The data-generating process** is Experiment 1's own rule-trader simulator (`sim/ac_sim02.run_one`), with the
  design's $T = 20$, 15 buyers, 15 sellers, $P = 5$, the three worlds' values and costs, the grid-5 menus and the
  stopping rules. It is the closest available stand-in for the markets analyzed, and it uses no model.
  - **Designs:** ZI-C, GD and ZI-U (symmetric world, the unconstrained case), each in every world it is compared in.
    There are 7 single-setting designs, plus every comparison pair among them that D5's comparisons use:
    - ZI-C against GD in each world;
    - ZI-U against itself (a null comparison).
  - **Capped designs:** ZI-C with $Q = 5$ in the symmetric world, to exercise partway stops in the hazard (not
    used by the analysis, but by D3's rule).
- **Truth.** For each design, a pool of 50,000 runs, with seeds 800001 to 850000, a block outside every block the
  experiment uses (`seed_blocks`). (The first version of this plan said 849999, which gives 49,999 seeds; corrected
  on 30 November 2026, before the study was run and before any data was read.) The true value of each estimand is its mean over the whole pool.
- **Replicates.** There are 1,000 replicates per design and run count. Each draws $n$ runs without replacement from
  the pool. At $n = 1{,}000$ the finite-population factor is $1 - n/50{,}000 = 0.98$ in variance. It makes coverage
  slightly conservative, and it is reported.
- **Run counts.** These are the application's own: $n = 1{,}000$ for a control setting, and for each model cell the
  confirmatory run count of the model's approved plan. Where the realised count differs from the planned one, both
  are run. The realised count is the number of a cell's confirmatory result files, counted by name only, before
  the study runs (no outcome is read); on 30 November 2026 it equalled the planned count in every cell. Comparisons use the pair ($n_{\text{model}}$, 1,000).
- **Scoring.** As plan §5, item 3 (D1 revision 31):
  - coverage is scored per interval, with intervals that are not reported counted as misses;
  - each coverage is given with its Monte Carlo SE;
  - a flag is raised when coverage plus 2 SE is below the nominal level;
  - every flag counts, and the number of flags is reported beside the number chance alone would give;
  - hazard coverage is reported by turn;
  - a band covers only if it contains the whole true path (closed, exact containment);
  - widths are reported in every design.
- **As committed (30 November 2026, before the run):** the script is `coverage/d5_coverage.py`, with tests in
  `tests/test_d5_coverage.py`. It fixes the following, which this section left open:
  - the simulator runs under `config/experiment1_v16.json`, with the framework taken from the checkout. The script
    stops unless v19, v20 and v22 define the same rule-trader market;
  - the capped design uses the run counts of the constrained symmetric cells, LS-B and LS-A;
  - every design's pool uses the same seeds, so a comparison's two settings can share a few seeds (about
    $n_a n_b / 50{,}000$ per replicate). This is disclosed, not corrected;
  - each pool records the code that built it, and a pool built by other code or seeds is refused, never reused;
  - each ZI-C against GD comparison puts ZI-C at the model's run count and GD at 1,000;
  - the bounded-mean bound of R1 and R2 is scored as a two-sided interval at $\beta/2$ per side;
  - hazard turns at which no trader is ever at risk in the pool are not scored, because there is no hazard there;
  - pools are written outside the repository, with their hashes in the provenance file;
  - the D3 files are checked by SHA-256 against the pin.
  A 20-replicate smoke run on pools of 2,000 runs was used only to test the script. No design or run count was
  changed after it. The scoring rule for turns where no trader is at risk was added after it, to stop such turns
  being counted as cells.
- **Run 1 and run 2.** Run 1 (30 November 2026, agenticStats `53e11aaf`) found that a band with zero width covers in
  0 of 1,000 replicates where every sampled run has the same value at a turn (ZI-U at every run count). agenticStats
  changed the method (D2 §5, "Constant values", proposed): such turns now take an exact interval. Run 1's results are
  kept, unchanged, as `coverage/d5-coverage.run1-53e11aaf.*`. Run 2 repeats run 1's grid on `22be66b0` (§6), and adds
  the following, all fixed on 30 November 2026, before run 2 and before any data was read:
  - **Bounds.** Every interval and band of R1, R2 and R5 and of their differences is given the variable's range from the menus, never from the sample: $[L, 1]$
    for $A$ and the level path, $[(T - 1)L/T,\ (T - 1)/T]$ for $D$, and the hull of both settings' ranges in a
    comparison.
  - **Mixture designs, for nearly constant turns.** agenticStats' coverage study found that where at most two runs
    differ at a turn, the bootstrap can cover as little as 0.068, depending on how usual near-constancy is at that turn
    at the run count used. agenticStats asked for a design calibrated to each setting's late-turn completion. The
    controls never reach that regime late in a period (97 to 99% of runs differ from the median at every late turn of
    every control pool), and calibrating to an LLM setting would need its outcomes before coverage is validated. So,
    by Jim's decision of 30 November 2026, D5 uses a grid instead: a population in which a run is a ZI-C run with
    probability $q$ and a ZI-U run otherwise (symmetric world; in run 1's pool, 0.18% of ZI-U's runs differ from the median at turn 10 and none from turn 15), for
    $q \in \{0.002, 0.005, 0.01, 0.02, 0.05\}$, at every model run count and 1,000, each also compared with ZI-U at
    1,000 (disjoint draws). The expected number of ZI-C runs, $nq$, runs from 0.12 to 50, so ZI-U's late turns range
    from constant to nearly constant to ordinary. The true values are the mixture of the two pools' means. They test
    R1, R2, R5, and the differences in $A$ and $D$ and the difference band against ZI-U; not the hazard.
    The mixture represents one shape of near-constancy: every deviant run comes from one benchmark (ZI-C) and lies
    far above the common value (in run 1's pools ZI-C's final level is about 0.95, ZI-U's about 0.07), and the common
    value is ZI-U's, far below the upper bound of 1. Every mixture comparison is against ZI-U, whose late turns are
    constant or nearly so. It does not cover a comparison whose other setting is ordinary, deviants on both sides of
    the common value, laggards that catch up at different turns,
    deviants a single trade away, deviants below the common value (the laggards of a setting whose runs mostly end
    fully efficient), a common value at 1, the steep and lopsided worlds, each model's 24 constrained comparisons in this regime, or the
    hazard. Coverage there is not established, and the report says so.
  - **Regimes.** Every pointwise cell is also scored by the turn's regime in each replicate. In run 2 these were
    constant, one constant (a comparison; agenticStats' tables have no such class and count those turns as few
    deviant or other), few deviant (at most two runs differing from the median) and other. From run 3 they are
    constant, exact (not constant, but fewer than 10 runs off the median, so the exact interval is reported), one
    exact (a comparison with one setting exact) and other; in a comparison, constant and exact mean both settings.
    Regime figures are descriptive: they set and clear no flag.
  - **Matching, after the data is read.** Once a release covers the turn-path files, every setting is matched, or
    none is; a comparison is not matched itself, and each of its two settings carries its own match.
    - **The statistic.** Late means turns 10 to 20. At each turn, count the runs whose level path (the run's mean
      over its periods of $E_p(t)$, as passed to the band) differs from the turn's median by more than the constancy
      tolerance of D2 §5, "Constant values" (`deviant_counts` of `mean_path_band`). That text is agenticStats'
      proposal; the tolerance used is the one in the pinned code, whether or not D2 adopts the text. The setting's statistic is the
      median of those 11 counts.
    - **The grid's values.** The latest coverage run (run 4) computes the same statistic, with its pinned code's
      tolerance, in every replicate of every mixture design and records
      its median over the 1,000 replicates, by design and run count (`median_late_deviants` on each mixture's "R5
      sup-t band" row of `d5-coverage.json`; difference rows carry a different statistic and are not used).
    - **The match.** Take the run count in the mixture grid nearest the setting's realised run count (ties to the
      smaller). At that run count, the match is the mixture, among those whose recorded value is above 0, whose recorded value is nearest the setting's statistic
      on the scale $\log(1 + x)$, with ties to the smaller $q$. If the setting's statistic is 0, it reads "constant",
      and no point is matched; if it exceeds the largest recorded value at that run count, it reads "outside the
      grid", and no point is matched.
    - **Use.** Only the matched point's single-setting coverages, from that same run, for both the bootstrap and the betting rows
      (R1, R2 and R5, by turn and by regime) are shown, as
      the simulated case the setting most resembles, never as the setting's coverage. Its difference-band coverage
      (against ZI-U) is shown only for LS-U against ZI-U. This is descriptive only: nothing is rerun, and no interval or setting is dropped because
      of it.
  - **Joint claims and $B$.** D5 records no joint claim (D2 §4, item 2): each interval, bound and band is read on
    its own, at $\beta = 0.05$ or $\gamma = 0.05$, and the tables of §4 are displays. A statement resting on several
    at once (for example, a count of the comparisons whose interval excludes zero) is labelled post hoc. Under D2 a
    post hoc joint claim either takes $m$ = every interval, bound and band in its table, or carries no level. D5 takes
    the second: such a statement carries no level. (If every true difference were zero, about 12 of the 250 intervals
    for differences in $A$ and $D$, at 0.05 each, would still exclude zero.) The minima D5 needs at its unsplit levels are 39 for a setting's band and intervals (D2 §5,
    "Bootstrap" and "Band critical value", revision 13, and agenticStats' proposed constant-turn text) and 79 for a
    difference interval or difference band (agenticStats' proposed constant-turn text of 30 November 2026, $B \ge 4/\beta - 1$, not yet in D2),
    both below $B = 2{,}000$.
- **How the verdicts are used.** A flag at an application's own run count is reported with that application's
  results as a limitation (D2 §3.2). No interval is dropped, and no setting is excluded, because of a flag. Every
  design uses rule traders only: no verdict, flagged or clean, establishes coverage for a language-model setting.
  A verdict at a model's run count is reported as what the method does with rule traders at that run count. Run 4's
  verdicts are reported with §8's caveats: the bootstrap rows carry run 3's (the exact-set threshold was set partly
  on this grid), and the betting rows carry the caveat that the method was adopted after run 3 exposed the failure on
  this grid. Flags, and the number expected by chance, are reported separately for bootstrap rows and betting rows,
  and never pooled. A betting interval that is uninformative (the whole range) covers trivially and counts as covered.
  Each betting row's coverage is shown beside its empty share and its width (for the pointwise rows, the widths are
  in the result JSON); for R1, R2 and the differences also its
  uninformative share, and for the pointwise rows the mean number of empty turns.

## 6. Software

- **The agenticStats commit:** `0a251523d607eb7674d4199e293110bfdb055c28`, on agenticStats' branch
  `feat/wps-zero-se-exact`, which adds the betting confidence interval (`inference/betting_ci.py`; Waudby-Smith and
  Ramdas 2024), decided by Jim on 30 November 2026. It was sent by agenticStats on 1 December 2026 and pinned here
  before any data was read. It replaces `13a63b9f` (the exact-set rule), which run 3 used; run 2 used `22be66b0` and
  run 1 `53e11aaf`. D5 now imports nine files, the eight before plus `betting_ci.py`, and the script checks all nine
  by SHA-256; the other eight are unchanged from `13a63b9f`. The
  commit was not yet merged to agenticStats' `main` when pinned. If it is merged as a different commit with the same
  nine files, the pin moves to that commit, which is not a departure. If any of the nine files differs, D5 reruns
  its coverage study on run 2's grid, unchanged, and that rerun's verdicts are the ones attached to results. Both
  rules hold only before step 4 of §7; from then on D5 stays on the pinned commit, and any change
  is a departure (§8). The commit's source archive is kept outside the repository, with its SHA-256 recorded in the
  provenance file of each run. Only the nine files are checked by hash; the script imports nothing else from
  agenticStats, and those modules import only one another, numpy, scipy and the standard library. Only catalogued functions are used, at their recorded status.
- **D5's own code** goes in `exploratory/within-period-speed/`: the coverage script, the analysis script and their
  tests. It runs D3's functions and adds no estimator of its own.

## 7. Order of work

1. **Pin.** agenticStats sends the D3 commit, the coverage results and its confirmation of the three B11-A6
   conditions (grid committed before the run, stated as final, every design reported). Pin the commit in §6.
2. **The batch.** It goes to agenticStats: the open D2 notes V6 to V13 and V15, W1 to W14, and agenticStats' Rule 8
   points. V11 and W13 are settled before step 4: truncated runs, and the realised $P$ as the default.
3. **Coverage.** Commit this plan and the coverage script, run the study, and commit its results.
4. **Check the data.** Read the control files and, once released, the T51 files. Run the §1 checks.
5. **Analyze, review and report.** Run the analysis, then the doubled audit, then the report and the app page.

## 8. Departures

Any change to this plan after run 2's commit (the commit that adds the mixture designs) is recorded here, with its
date, its reason and the outcome knowledge held when it was made (the files or commits read), before the result it
affects is reported. A change made after step 4 begins is also a departure in the sense of D2. The two pin rules of
§6 (moving the pin to a merged commit with the same files, and rerunning coverage if a file differs), applied before
step 4, are recorded here with their date and commit, but are not departures.

- **1 December 2026: the pin moves to `0a251523` (§6), and run 4 adds the betting interval.** agenticStats added
  the betting confidence interval for bounded means (Waudby-Smith and Ramdas 2024) after D5's run 3 showed that the
  exact-set rule does not fire for a varying majority with rare far-off runs; Jim decided it on 30 November 2026.
  `cluster_bootstrap.py` and the other pinned files are unchanged, so run 3's rows are computed exactly as before.
  Run 4 adds the betting interval beside every bootstrap statistic except the hazard, as scored rows of its own (R1,
  R2, R5 pointwise and band, the differences in A and D, and the difference path pointwise and band), on the same
  replicate draws, seeds and keys, with the share of betting intervals empty or uninformative recorded. An empty
  betting interval counts as reported and missed. The grid and the flag rule are unchanged; the new rows add cells to
  the betting flag count, reported separately from the bootstrap's. This is a departure under this plan, informed by run 3's coverage results; it was made before
  step 4, so it is not one in D2's sense. Outcome knowledge held: runs 1 to 3's synthetic results, agenticStats'
  coverage runs 8 and 9, and what the 30 November LS-U entry below lists; no turn-path file. Run 3's outputs are kept,
  unchanged, as `coverage/d5-coverage.run3-13a63b9f.*`, and `compare_runs.py` lists the run-3 flags that run 4 clears
  and the new betting cells; it also checks that every bootstrap row of run 4 reproduces run 3 exactly, and stops on
  any difference.
  - **Which interval leads, fixed before run 4.** D5 follows agenticStats' betting D2 text (at `0a251523`,
    `references/plans/within-period-speed-betting-ci.d2-text.md`, SHA-256 `3b6d115a…`): the betting interval is the
    reported one, and the bootstrap, constant-turn and exact-set intervals are descriptive, beside it. Both intervals
    are reported for every statistic that has a betting interval, each with its own run-4 verdict, whichever leads;
    the hazard has no betting interval and keeps the bootstrap. This choice is fixed in the commit that adds this
    entry, before run 4 runs. A later change on this point,
    in D2 or here, is a departure.
- **30 November 2026: the pin moves to `13a63b9f` (§6), and run 3 is run.** `inference/cluster_bootstrap.py` differs
  from `22be66b0`: it adds the exact-set rule (where fewer than 10 runs differ from the median, the exact interval is
  reported and the bootstrap shown beside it). The commit was chosen after run 2's coverage results (and
  agenticStats' own study on `22be66b0`) showed undercoverage when outlying runs are rare; Jim adopted the rule on 30
  November 2026. §6's pin rules do not cover this move: they concern `22be66b0` being merged as a different
  commit. Run 3 uses the same procedure, run 2's grid unchanged, but the choice of method was informed by coverage
  results, so this is a departure under this plan. It was made before step 4, so it is not one
  in D2's sense. Outcome knowledge held: run 2's synthetic results, agenticStats' coverage runs, and what the
  30 November LS-U entry below lists; no turn-path file.
  - **What it means for reading run 3.** The threshold of 10 was set by agenticStats, partly in light of run 2's
    finding that coverage recovers once about 10 outlying runs are present. Run 3 scores the rule on the same grid
    that exposed the failure, so its coverage here may be optimistic.
  - **Every run is reported.** Run 2's verdicts stay in the record, unchanged, as `coverage/d5-coverage.run2-22be66b0.*`,
    and each run-2 flag that run 3 clears is listed beside it, with the method change that cleared it, in a
    companion file to the run-3 report. A committed script generates that file from both runs' JSON, mapping run 2's
    statistic names to run 3's, and it is committed with the run-3 results; `d5-coverage.md` is not edited by hand.
- **30 November 2026: scoring additions for run 3.** The regimes become constant, exact, one exact and other (§5).
  For R1, R2 and their differences, run 3 also records the share of replicates whose interval is exact and the
  coverage of the bootstrap interval shown beside it, and for each band the mean number of exact turns, as
  agenticStats asked. R1 and R2 are named "R1 interval" and "R2 interval", since the reported interval is no longer
  always a bootstrap interval. The flag rule is unchanged, but it now scores the reported interval, which is the exact
  one at exact sets. Where the reported interval is wholly exact (in a difference, both settings exact), the bootstrap interval shown
  beside it has its own coverage recorded too, unflagged; in a difference with one setting exact the reported interval
  is a hybrid, and no beside coverage is recorded. The
  new regimes are not comparable with run 2's: run 2's "few deviant" meant at most 2 runs off the median, and run 3's
  "exact" means fewer than 10. The added records are descriptive and set no flag; the grid and the other statistics
  are unchanged. A departure under this plan, made before step 4, so not one in D2's sense. Outcome
  knowledge held: as in the 30 November LS-U entry below; run 2's synthetic results; no turn-path file.

- **30 November 2026: the LS-U label (§2).** The LS-U comparison is relabelled as the model under LS-U's menu and
  wording against ZI-U, and LS-U's within-period divergence is to be described, not read as speed. Reason: Kevin's
  and both referees' menu-order concern, and the report `integration/menu-order-confound-2026-11-30/REPORT.md`.
  It is a departure under this plan, recorded here; it was made before step 4, so it is not one in D2's sense.
  Nothing in the grid, the statistics or the scoring changes.
  - **Outcome knowledge held when it was made.** For that report, baseAgent read released run-level T51 records
    (`results/t51/<model>/runs.jsonl`, LS-B and LS-U confirmatory runs: efficiency, mean price, per-trader
    earnings, cost), the period audit's per-cell M5 values, the review-response package's role counts and reversed-menu table
    (`Statistics/review-response-2026-11-08/`), the 28 November period audit, and the manuscript.
  - **What was not read.** No turn-path file was read.
