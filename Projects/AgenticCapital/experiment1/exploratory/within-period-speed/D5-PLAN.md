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
  - LS-U is compared with ZI-U in the symmetric world.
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
final once committed. Every design in it is reported.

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
  are run. Comparisons use the pair ($n_{\text{model}}$, 1,000).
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
- **How the verdicts are used.** A flag at an application's own run count is reported with that application's
  results as a limitation (D2 §3.2). No interval is dropped, and no setting is excluded, because of a flag.

## 6. Software

- **The agenticStats commit:** `53e11aafa3b0b0bfe8a9e81f00539d7cb9e39d32`, the merge of agenticStats PR #68 (D3 and
  D4), sent by agenticStats on 30 November 2026 and pinned here before any data was read. agenticStats PR #69
  (`3b6d1d59`) added records only and changed no code. Only catalogued functions are used, at their recorded status.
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

Any change to this plan after step 4 begins is recorded here, with its date and reason, before the result it affects
is reported.
