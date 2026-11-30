# Within-period speed of convergence: methods brief for the manuscript

For Kevin Vallier, from James Caton's agenticStats and baseAgent sessions. 30 November 2026.

**Status.** This brief covers methods only.
- **Nothing computed yet.** No within-period speed statistic has been computed on Experiment 1's data. Experiment
  1's registered results exist, and a count of periods per run was made from the published result files
  (Section 5, item 3).
- **Nothing read yet.** No agent has read the turn-path files the analysis will use.
- **Nothing settled yet.** Every choice below is *proposed*. It waits for your review and John Schuler's, and any
  change made after the data are read will be recorded as a dated departure.

Section 6 is a placeholder for the results.

## 1. What it adds to the paper

The manuscript lists within-period convergence as measure M5 (Appendix A.8, "Measures") but does not define it.

Allocative efficiency (M1), following Gode and Sunder (1993), records the share of a period's possible gains that
are realized by the end of the period. It does not say how quickly they arrive. Two markets can end a period at the
same efficiency, one reaching it within a few turns and the other only at the last turn. The measures below fill
M5: they describe how fast each kind of trader realizes a period's gains, separately for each language model and
each benchmark trader in each market world.

Our literature search is incomplete: several works that were found have not been read. It did not identify a
published statistic for how fast *gains* are realized within a period. The closest work found, LiCalzi and
Pellizzari (2007), follows the distance of an allocation from the efficient one across trading sessions, not within
one. Measures of how fast *prices* converge, within and across periods, are a separate literature not reviewed here;
these measures concern gains, not prices. The paper should make no novelty claim for them.

## 2. The measures

Each period runs at most $T = 20$ turns. For period $p$, the **level path** $E_p(t)$ is the share of the period's
maximum possible gains $M$ realized by the end of turn $t$. If a period stops early, its path stays at its final
value. From that path:

| Measure | Definition | Reading |
|---|---|---|
| Time-weighted efficiency $A$ | the mean of $E_p(t)$ over all 20 turns | high when gains arrive early |
| Delay loss $D$ | final efficiency minus $A$ | the efficiency lost to waiting; 0 if all gains arrive in turn 1; it can be negative where the menus allow losses |
| Turns to threshold $\tau_q$ | the first turn by which the period has realized a share $q$ of its *own final* gains (defined only for periods whose final gains are positive) | speed relative to where the period ends |
| Turns to threshold $\kappa_q$ | the first turn by which it has realized a share $q$ of the *maximum* gains $M$, or "never" | speed relative to what was possible |
| Mean path | the average of $E_p(t)$ over runs, turn by turn | the shape of convergence |
| Trade-arrival hazard | by turn, the chance that a buyer (or seller) who has not yet traded trades in that turn | where in the period trading happens |

The thresholds are $q = 0.5, 0.8, 0.9$ and $0.95$. Where the traders' menus cannot reach $M$, the highest attainable
efficiency $E^{*}$ is reported beside $\kappa_q$, and a threshold above it is flagged as unattainable. A run's value
of $A$ or $D$ is the mean over its periods. Every Experiment 1 run was designed for five periods; Section 5,
item 3 covers runs that ended early.

## 3. Comparisons

The unit of analysis is the run. Each language model's five core cells are compared with the benchmark traders on
the same menu type, each under that model's own configuration:
- The four constrained cells are compared with ZI-C, TAKE, ZIP, ZIP-posted, ZIP-tuned and GD.
- The unconstrained cell is compared with ZI-U.

That is 25 comparisons for each of the five models, 125 in all. Models, benchmarks and worlds are never pooled.

Each comparison is described on its own, and none is a hypothesis test.
- **"Significant".** An interval that excludes zero is not called significant.
- **Counting is not evidence.** Even if every true difference were zero, some of the 250 intervals for the
  differences in $A$ and $D$ would exclude zero: about 12 if every interval held its 95%, and more wherever the
  intervals fall short of it (Section 5). The intervals are not independent (each model's comparisons share its
  runs, and $D$ is built from $A$), so the actual count can vary widely around that figure. A count of such
  intervals is not evidence of an effect and carries no error level.
- **Not causal.** A difference between a model and a benchmark describes the two settings. It is not a causal effect
  of the trader type beyond what the experiment's design identifies.

## 4. How uncertainty is reported

- **Intervals for $A$, $D$ and their differences.** These are percentile intervals from a bootstrap that resamples
  whole runs (Davison and Hinkley 1997; Field and Welsh 2007), with 2,000 resamples and stated seeds.
  - Each setting's $A$ and $D$ also has a finite-sample bound for a bounded mean (Hoeffding 1963). It holds at any
    number of runs, given independent runs with the same number of periods, on the variable's known range rescaled
    to [0, 1]. Independence is assumed, not verified, for the language-model runs, whose traders each call a model service shared across runs.
  - The differences have the bootstrap interval only.
- **The mean path.** It carries a simultaneous band that contains the whole path at the stated level (Montiel Olea and
  Plagborg-Møller 2019), shown together with turn-by-turn intervals labelled as pointwise. A band for the difference
  between two settings' paths extends that construction, and the coverage studies are its only check.
- **Turns where every run agrees.** These occur where every sampled run stands at the same level at a turn: for
  example before any trade, or late in a period if every run ends at the same efficiency.
  - **Where they occur.** In baseAgent's simulations of the benchmark traders ZI-C (with and without a trade cap), GD and ZI-U, they occur
    only for ZI-U. Whether
    they occur for a language model is not yet known.
  - **The interval used.** The bootstrap has nothing to work with at such a turn. Such turns take an interval that is
    valid for any distribution on the variable's known range, by Markov's inequality. For a yes-or-no variable at
    zero or full success, it is the Clopper and Pearson (1934) interval.
  - **Why it is proposed.** It is proposed to replace an earlier rule, before any turn-path data are read. baseAgent's
    simulation of Experiment 1's markets showed that rule's band failing to contain the true path in every replicate
    of the one design where such turns
    occurred (ZI-U).
  - **Status.** The rule is agenticStats' proposal, not yet adopted in the method note. The code pinned for the
    analysis implements it; if the method note does not adopt it, the analysis plan changes before any turn-path data are
    read, and the change is recorded.
- **The hazard.** It is estimated by bins of turns, with run-clustered bootstrap intervals. A second estimate, by
  generalized estimating equations (Liang and Zeger 1986), serves only as a check: a disagreement is flagged.
- **Error levels.** These are 5% for each interval and each band. The analysis plan records no joint claim across
  comparisons, so it divides no level among them. Under the method note's rule, a statement resting on several
  intervals at once that was not recorded in advance is labelled post hoc, and in this analysis it carries no error
  level.
- **The distributions of $\tau_q$ and $\kappa_q$.** These are reported as distributions (median, quartiles, the full
  distribution), without intervals.

## 5. Limitations the manuscript should state

Every simulation behind these limitations uses rule traders only. No simulated result, clean or flagged,
establishes coverage for a language-model setting.

1. **The intervals are approximate.** agenticStats' simulation study (`validation/coverage/`) shows they fall short of
   95% in some cases:
   - with very few runs: the bootstrap intervals for $A$ and $D$ cover 0.754 to 0.840 at 3 and 5 runs;
   - in some sparse designs;
   - for some hazard turns.

   baseAgent's first simulation of Experiment 1's markets (run 1) also flagged shortfalls, chiefly in the pointwise
   intervals, the band and the hazard. It also flagged mild ones (0.930 to 0.934) in two of the 68 bootstrap cells for
   $A$ and $D$ and in four of the 26 cells for their differences. Few clusters are a known cause of such shortfalls (Cameron
   and Miller 2015).
2. **Nearly finished turns.** At a turn where every run but one or two stands at the same level, the bootstrap
   intervals can be far too narrow.
   - **How far too narrow.** In agenticStats' simulations, at turns with at least 20 such replicates and at least
     12 runs, they cover between 0.068 and 1.0, and 19 of 32 such cells fall below 0.935. The figure depends on how
     often that situation arises at that turn, and more runs do not reliably help.
   - **The decision.** James Caton decided to use the method and report this limitation rather than delay. Those
     turns are counted and reported, so a reader can see where the band is weakest.
   - **What baseAgent tests.** baseAgent's second simulation (run 2, committed but not yet run) uses only rule
     traders:
     - ZI-C and GD in each of the three worlds, ZI-U, and ZI-C with a trade cap (TAKE and the ZIP traders are not
       simulated);
     - mixtures of ZI-U and ZI-C runs that produce such turns at controlled rates, at the analysis's own run counts
       (symmetric world, compared with ZI-U, no hazard).
   - **What it cannot show.** As stated above, it cannot establish coverage for a language-model setting. After
     the turn-path data are read, each setting's count of such turns is reported beside the simulated case it
     most resembles, as a description only.
3. **Truncated runs.** A run that ended with fewer than five periods is analysed at the number it completed, and it is
   counted. Comparisons are made only at a number of periods both settings share. A count made after this rule was
   recorded found no published confirmatory run of the five models truncated; benchmark and pilot runs were not counted. Whether any executed run was not
   published is not yet established.
4. **Descriptive status.** The analysis is secondary and is not part of Experiment 1's registered analysis. It changes
   nothing in the registered results.

## 6. Results (placeholder)

To be written after the analysis (baseAgent's D5) runs on released data. Planned content:
- for each model, a table of $A$, $D$ and the counts by cell;
- a table of the 25 comparisons' differences in $A$ and $D$, with intervals;
- figures of the mean paths with their bands;
- the distributions of $\kappa_{0.9}$ and $\tau_{0.9}$;
- the hazard by turn and side;
- each simulation shortfall that applies, stated as a limitation.

## 7. Exploring the data: the analytics app

baseAgent's analytics app has a **Within-period speed** page (`analytics/speed/`). It is on the repository's
`dev/main` branch, not yet on `main`. To open it, check out `dev/main`, run
`python -m http.server -d analytics -b 127.0.0.1 8000` from the repository root, then go to
`http://127.0.0.1:8000/speed/`.

What it does now:
- **Measures by family:** for one or more families whose runs carry turn paths, it shows:
  - the share of gains realized by each turn;
  - turns to 50, 80, 90 and 95% of final gains;
  - the share of periods reaching a share of the maximum gains by each turn (and never);
  - time-weighted efficiency and delay loss.
- **Period 1 against later periods:** it compares them within each run. This is an exploratory view, outside the
  planned analysis.
- **Its own descriptive spreads:** it draws simple Student-t intervals for $A$ and $D$ and a 10th-to-90th-percentile
  band around the path. These are not the intervals or bands of Section 4.
- **Tested so far:** it has been built and tested on synthetic examples only.

What it does not do yet:
- **Data:** it has no Experiment 1 data, because the turn-path files await a release.
- **Inference:** it draws none of the intervals or bands of Section 4. Its measures follow agenticStats' measure
  definitions (D1) at `c0917f18`, not the code pinned for the analysis below.

Until those are added, the app is for looking at the shape of convergence, not for inference. The figures and tables
for the paper will come from the analysis in Section 6.

## 8. Where the method is recorded

- **The method.** The agenticStats repository, `Projects/within-period-speed/`, holds the research plan, the method
  note and the literature search, with a doubled audit of the plan and the method notes; some findings are still
  open. agenticStats' method catalogue holds an
  entry for each function used.
- **The code.** It is pinned for the analysis at agenticStats commit `22be66b` (branch `feat/wps-zero-se-exact`, not
  yet merged). If it is merged with different files before the turn-path data are read, the simulation study is rerun.
- **The analysis plan.** It is baseAgent's
  `Projects/AgenticCapital/experiment1/exploratory/within-period-speed/D5-PLAN.md`, drafted before any turn-path
  data were read; Experiment 1's registered end-of-period results were already published. It awaits your review and John Schuler's, and its run-2 additions are in PR #562, not yet merged.

## References

The entries are in `Projects/AgenticCapital/references/bibliography.bib`: Gode and Sunder (1993) as the existing
`GodeSunder1993`, the other eight copied from agenticStats' bibliography. Each was checked as its entry's note
records: against CrossRef for six, and by agenticStats' registry for Cameron and Miller (2015) and Davison and
Hinkley (1997).

- Cameron, A. Colin, and Douglas L. Miller. 2015. "A Practitioner's Guide to Cluster-Robust Inference." *Journal of
  Human Resources* 50 (2): 317–372. https://doi.org/10.3368/jhr.50.2.317
- Clopper, C. J., and E. S. Pearson. 1934. "The Use of Confidence or Fiducial Limits Illustrated in the Case of the
  Binomial." *Biometrika* 26 (4): 404–413. https://doi.org/10.1093/biomet/26.4.404
- Davison, A. C., and D. V. Hinkley. 1997. *Bootstrap Methods and their Application*. Cambridge University Press.
  https://doi.org/10.1017/CBO9780511802843
- Field, C. A., and A. H. Welsh. 2007. "Bootstrapping Clustered Data." *Journal of the Royal Statistical Society
  Series B: Statistical Methodology* 69 (3): 369–390. https://doi.org/10.1111/j.1467-9868.2007.00593.x
- Gode, Dhananjay K., and Shyam Sunder. 1993. "Allocative Efficiency of Markets with Zero-Intelligence Traders:
  Market as a Partial Substitute for Individual Rationality." *Journal of Political Economy* 101 (1): 119–137.
  https://doi.org/10.1086/261868
- Hoeffding, Wassily. 1963. "Probability Inequalities for Sums of Bounded Random Variables." *Journal of the American
  Statistical Association* 58 (301): 13–30. https://doi.org/10.1080/01621459.1963.10500830
- Liang, Kung-Yee, and Scott L. Zeger. 1986. "Longitudinal Data Analysis Using Generalized Linear Models."
  *Biometrika* 73 (1): 13–22. https://doi.org/10.1093/biomet/73.1.13
- LiCalzi, Marco, and Paolo Pellizzari. 2007. "Simple Market Protocols for Efficient Risk Sharing." *Journal of
  Economic Dynamics and Control* 31 (11): 3568–3590. https://doi.org/10.1016/j.jedc.2006.12.007
- Montiel Olea, José Luis, and Mikkel Plagborg-Møller. 2019. "Simultaneous Confidence Bands: Theory, Implementation,
  and an Application to SVARs." *Journal of Applied Econometrics* 34 (1): 1–17. https://doi.org/10.1002/jae.2656
