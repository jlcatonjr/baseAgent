# Measuring the speed of within-period convergence: the method note (D2)

Draft of 29 November 2026 (revision 13 of 30 November 2026), prepared in baseAgent for agenticStats. It is milestone D2 of the research
plan (`01-research-plan.md`, revision 34): it chooses the statistics, settles the questions the plan deferred to it,
and states the conventions every application reports. It holds no project data and no result. "Plan §" refers to
the research plan; a bare "§" refers to this note.

**Status of the choices.** Every choice here is *proposed*, and nothing here asserts approval by anyone who has not
given it.
- The answers to plan §7, questions 1 to 3 (given in §2 and §3.4), and the decision in §3.5 are James Caton's proposal of 29 November
  2026, recorded in baseAgent's plan `tmp/by-week/2026-W48/within-period-speed-d2.plan.md`. That file lies in baseAgent's
  `tmp/`, which git ignores, so it is not committed and will not be; the committed record of the proposal is baseAgent's
  daily summary `workSummaries/daily/2026-11-29.md` (on baseAgent's `dev/main`, merge commit `4c3fcb4f` of PR #558). The proposal, in summary: thresholds of 50%, 80%,
  90% and 95%; $\beta = \gamma = 0.05$; $A$ and $D$ over all $T$ turns; markets where losses are possible reported and
  flagged; the decision-opportunity clock not built. Caton is one of the plan's three authors.
- The other choices (the hazard's binning and treatment of stopping turns in §3.1, the alternatives not adopted in
  §3.2, the bootstrap defaults in §2) are this draft's, made on the grounds given, for the authors to accept or
  change. The rules labelled "adopted from D3" were agenticStats' practice in building D3; making them rules for
  every application was baseAgent's choice in writing them in here; the rule for truncated runs (§2) was baseAgent's
  proposal, first stated in its D5 plan (`896adbfe`, committed 2026-11-29T23:00:22 local, 2026-11-30T04:00:22Z), and
  made under James Caton's direction to proceed with D5, by baseAgent's record only (his in-session decisions of 29
  November, in baseAgent's `workSummaries/daily/2026-11-29.md`, committed in `4c3fcb4f`); Caton did not choose the
  rule itself. Both are proposed in the same sense.
- John Schuler and Kevin Vallier, the other two authors, have reviewed none of them, the truncation rule and the rules
  adopted from D3 included. Any change, including one made after their review or after an application has read data,
  is a dated deviation, which states the outcome knowledge held when it was made (§2, "Truncated runs").

## 1. What is reported

Every application reports the following set, for each setting on its own. A setting is one trader type, or in the
motivating study one language model or one benchmark, in one market design. Settings are never pooled (plan §4).

| # | Statistic | Unit of the reported value | Interval |
|---|---|---|---|
| R1 | Time-weighted efficiency $A$ | the mean over runs of each run's mean $A_p$ | run-clustered bootstrap; the bounded-mean bound (ast:0009) on the rescaled range |
| R2 | Delay loss $D$ | as R1 | as R1 |
| R3 | Turns to threshold of final gains, $\tau_q$ | its distribution over periods: median, quartiles, empirical distribution function | none: the empirical distribution is reported without intervals |
| R4 | Turns to threshold of maximum gains, $\kappa_q$ | its distribution over periods, with "never" as its own outcome, and the attainable share $E^{*}$ (§2) | none, as R3 |
| R5 | The mean level path $\bar E(t)$ | the mean over runs, at each turn | the sup-t band (plan §3.5) [@montielolea2019] (read in its working-paper version; D1b §3.2), with pointwise intervals reported beside it, labelled pointwise; the two are reported together or not at all (§5) |
| R6 | The trade-arrival hazard by turn bin, buyers and sellers separately | events divided by traders at risk in each bin (§3.1) | run-clustered bootstrap; GEE sandwich standard errors as a check |
| R7 | Counts that qualify the others | periods with $F_p \le 0$; non-monotone paths; structural zeros by turn; stopping turns left out of R6; resamples in which a bin had no trader at risk; resamples left out of the GEE check because a bin's hazard was 0 or 1; bins whose GEE check was skipped for too few such resamples, and bins whose GEE check was skipped because their full-sample hazard is 0 or 1 (§3.1); intervals and bands not reported because too few resamples were usable (§5); settings, and comparisons, whose band or difference band has zero width at every turn (§5); runs left out of a comparison because their $P$ is not shared, and comparisons with no shared $P$ (§2); runs analysed at a realised $P$ below the designed one; executed runs that were not published, or "not established" where the execution records cannot show it (§2); runs alone at their $P$, which give $n = 1$ and so a zero-width bootstrap interval (§2) | none |

R1 to R4 summarize the path; R5 shows it; R6 models how trades arrive. They answer different questions and are read
together, as the plan expected (plan §3). R7 is reported whenever any of R1 to R6 is.

**Weights.** R1, R2 and R5 weight a setting's runs equally. R3 and R4 pool a setting's periods, so they weight runs
by their number of periods. R6 pools trader-turns, so it weights runs by their traders at risk. Where every run in a
setting has the same number of periods $P$, as in the motivating design, R3 and R4 also weight runs equally.

**Comparisons.** A comparison of two settings (a model against one benchmark) is reported as the difference of
their run-level means for R1 and R2, and as the two distributions side by side for R3 and R4. The difference's
bootstrap interval resamples runs independently within each setting [@davison1997; @field2007]; by this project's
convention both settings use the same number of resamples $B$, and the $b$-th resample of one is paired with the
$b$-th of the other. The interval treats the two
settings' runs as independent. Where the settings' runs share seeds (the same values, costs or turn orders), the
application says so and states that the interval ignores that pairing; a paired design is left open (§7, item 7). For R5 the comparison is the
difference path $\bar E_a(t) - \bar E_b(t)$, with the difference band (§3.3).
No comparison is a test (§4).

## 2. Definitions proposed

- **Turn range.** $A_p$ and $D_p$ average over all $T$ turns, not $T_p$ (question 2). A period that stops early keeps
  its final gains for its remaining turns. Of two periods with
  the same final gains, the one whose path is everywhere at least as high has the larger (or equal) $A_p$ and the
  smaller (or equal) $D_p$, whatever its stopping turn. Reaching the final gains sooner does not by itself imply this:
  a path that rises early and finishes late can have the larger $A_p$. The ordering concerns the whole path, not its
  last trade. Every period shares the range of plan §3.1, and every run-level mean uses one back-transform.
- **Thresholds.** $q \in \{0.5, 0.8, 0.9, 0.95\}$ for both $\tau$ and $\kappa$ (question 1). 90% stays the headline
  threshold; 50% and 80% describe the early part of the path.
- **The attainable share.** $M$ ignores the menus (plan §2), so a share $q$ of $M$ may be out of reach. Let $M^{*}$ be
  the largest total gains of a feasible set (plan §4), a maximum-weight matching on the bipartite graph of feasible
  pairs, and $E^{*} = M^{*}/M \le 1$. Menus are fixed within a period (plan §2) but may change between periods, so $E^{*}$
  is computed for each period. Where a period's $E^{*} < q$, its $\kappa_q$ is "never" by construction: it is flagged
  *unattainable* and is not read as speed or completeness, and R4 reports how many periods are so flagged. (This
  flag is distinct from a structural zero of the risk set, plan §3.4.)
- **Reading "never" at 95%.** Where $E^{*} \ge 0.95$, "never" means only that the level path stayed below 95% of $M$ at every turn
  (with no losses, the same as ending below it). That
  can come from trading left unfinished within $T$, from a pair including an extramarginal trader trading in place of
  an intramarginal pair (plan §2), or from losses. A large share of "never" at 95% therefore says that final
  efficiency rarely reaches 95%, and is read as completeness as much as speed.
- **Error levels.** $\beta = 0.05$ for each one-sided bound and $\gamma = 0.05$ for the band (question 1). A two-sided
  interval at level $\beta$ uses $\beta/2$ on each side, so bootstrap intervals are 95% intervals.
- **Bootstrap intervals.** Two-sided percentile intervals [@davison1997] from resampling runs [@field2007], with the
  number of resamples $B$ and the seed reported. D3's default is $B = 2000$; it is a default, not a sourced threshold,
  and an application may raise it. Each setting's resamples use their own random stream.
- **Run-level means.** Each run's value of $A$ and $D$ is the mean of its periods' values; a setting's value is the
  mean over its runs. The bounded-mean bound (ast:0009) needs the run-level means to be i.i.d.; runs with different
  $P$ can have different variances, so the bound is applied only within a set of runs with the same $P$, and the
  application states $P$. A setting whose runs differ in $P$ reports R1 and R2, and the bound, for each value of $P$
  separately; a run alone at its $P$ gives $n = 1$, so its bootstrap interval has zero width, and it is counted (R7). R5's
  bootstrap needs runs of one $P$, so, provisionally, before R5 the application checks that each setting's analysed
  runs share one $P$, and otherwise does not report that setting's own R5 and refers it to the authors (proposed,
  for the authors). Comparisons at a shared $P$ go ahead, because their runs share one $P$. Every comparison is made at a value of $P$
  that both settings have, one comparison for each such value, whether or not either setting's runs differ in $P$:
  every difference (R1, R2, and R5's difference path and band) and the side-by-side R3 and R4. Where gains change
  from period to period, a run's mean $A$ and $D$ depend on $P$, so a difference between settings at different $P$
  would mix $P$ with the setting. Each of these comparisons is read on its own (§4, item 2 says the same of the bounds); if
  several are read together, the split and $m$ follow §4, item 2, and the resample minimum is then met at the split
  level (§5, "Bootstrap"). Runs at a value of $P$ the other setting lacks
  are left out of the comparison and counted, and a comparison with no shared $P$ is not reported and is counted
  (R7). A shared-$P$ comparison's paths and distributions are those of the runs at that $P$, not the settings' own R3 and R4
  over all their runs, and they are labelled with their $P$.
- **Truncated runs (recorded 29 November 2026, 23:00:22 local, UTC−5; 04:00:22Z on 30 November).** A run that ended with fewer periods than its design is analysed at
  its realised $P$ and counted (R7). Within a setting it enters R1, R2 and the bound at its own $P$ (R5 is subject to the one-$P$ check above), and R3
  and R4 with the periods it has; in a comparison it enters only where the other setting has runs at that $P$. No primary $P$ is
  named. Where the other setting has only the designed $P$, a truncated run is left out of every comparison, so the
  comparisons are complete-case at the designed $P$, as R1, R2 and the bound at the designed $P$ are within a setting.
  If truncation is linked to how a setting trades, that is a selection risk in both, and a count of truncated runs
  (R7, beside each comparison) shows how much truncation there is, not which way it biases. Two remedies were
  considered and are not the default: a comparison over the first $P'$ periods of every run, and worst-case bounds
  that set a truncated run's missing periods to the ends of the ranges of $A$ and $D$ (§5, the $L$ row). The bounds
  could be fixed now, but they are as wide as those ranges allow, so they are left as a choice. The prefix comparison
  depends on how the runs were truncated (a single run truncated at $P = 1$ would reduce it to one period), so its
  $P'$ is best chosen once truncation is seen. An application in which any run is truncated decides, before it computes
  any statistic of that run's setting or of any setting compared with it, whether it reports either remedy, records the decision
  in its plan, and fixes $P'$ by a rule (proposed); reporting either is a dated deviation (below). The bounded-mean
  bound at the designed $P$ then holds for the mean among runs neither truncated nor unpublished, not for the designed
  population. The application also establishes, from its execution records, named by commit or hash, whether any
  executed run was not published; it counts such runs, or reports "not established" (R7), and lists any run that was
  replaced, with the reason.
  By baseAgent's record (`D5-PLAN.md`:54 at baseAgent `896adbfe`, committed 2026-11-29T23:00:22 local, 2026-11-30T04:00:22Z: "A T51 run that
  ended with fewer periods is analyzed at its realised $P$ and counted (R7)"), the first application stated this rule
  before any of its turn-path files had been read. It was not chosen blind to outcomes: baseAgent's period-structure
  audit of 28 November 2026 had read Experiment 1's released run records, including each run's efficiency (overall,
  first period and later periods), which is outcome knowledge, and those records could already show each run's
  number of periods. A deliberate count, made on 30 November 2026 after the rule was recorded, found that every
  published confirmatory run of D5's five models has $P = 5$ and every cell its planned number of runs, so in D5 the
  rule removes no published run. Whether any executed run was not published is not yet established; D5 establishes
  it before it selects runs. Any later change, including one made after the authors' review or after an application
  has read data, or naming a primary $P$, is a dated deviation (status note) that also says what was known about
  truncation when it was made.

## 3. The questions the plan deferred to D2

### 3.1 The hazard's specification (plan §3.4)

- **Risk set.** The start-of-turn risk set of plan §3.4 is the definition. It keeps every trade inside the risk set,
  which the alternatives do not.
- **Baseline.** A separate intercept for each turn bin [@allison1982; @singer1993], so the hazard's shape over turns
  is not constrained. With intercepts only, the maximum-likelihood hazard of a bin is its events divided by its
  traders at risk, which is defined, on the probability scale, even where it is 0 or 1.
- **Bins.** A bin is a single turn unless that turn, on the full sample of the setting and side, has no event or has
  every trader at risk trade (hazard 0 or 1, where the logit intercept is infinite). Such a turn is merged with the
  next later turn whose hazard lies strictly between 0 and 1; turns after the last such turn are merged with it, and if
  no turn qualifies, all turns form one bin. The
  bins are fixed on the full sample and used unchanged in every bootstrap resample. A resample in which a bin has no
  trader at risk gives no value for that bin; the interval for the bin uses the resamples that do, and their number
  is reported (R7). If fewer than $2/\beta - 1$ resamples remain ($2m/\beta - 1$ at a level split $m$ ways, §5), the bin has no interval (§5, the "Bootstrap"
  row), and that is counted (R7). The bins are a convention to report (§5).
- **Fit.** The logit discrete-time hazard [@allison1982; @cox1972], fitted for each setting and side on its own. A
  single fit with a full setting-by-bin interaction would give the same hazards; separate fits are the simpler way to
  ensure that no setting shares a baseline with another, which a main-effects fit with setting indicators would do.
  The reported quantity is the fitted hazard of each bin.
- **Dependence.** Intervals come from the run-clustered bootstrap. The GEE fit, clustered by run, with an
  independence working correlation [@liang1986] has the same estimating equations as the logit fit, and so the same
  point estimates; only the standard errors differ. That the two fits share their estimating equations follows from
  the GEE's definition with an independence working correlation; the page in liang1986 that states it is UNVERIFIED.
  For each bin, the GEE sandwich standard error of the logit coefficient is reported beside the bootstrap standard
  error of the same coefficient, computed over the resamples in which that bin's hazard lies strictly between 0 and
  1, and only where at least $2/\beta - 1$ such resamples remain ($2m/\beta - 1$ at a split level) (proposed). That minimum is a convention, with no
  reason of its own beyond keeping one threshold across R6's reports (the intervals' minimum, §5); otherwise the
  comparison is skipped for that bin and counted (R7). That bootstrap standard error is conditional on those resamples; a resample in which the hazard is 0 or 1 has an
  infinite coefficient, is left out of this comparison only (the bin's interval on the probability scale keeps it),
  and is counted (R7). With few runs, cluster-robust standard errors can be too small [@cameron2015], and the
  conditional bootstrap standard error can lean the same way, so agreement between the two validates neither: the
  comparison only flags a disagreement for inspection. Plan §5, item 3, measures the coverage of the logit
  coefficients' intervals on the logit scale, built from the GEE standard errors and from the cluster bootstrap. The
  bootstrap interval there is the one R6 reports, the percentile interval over every resample in which the bin has a
  trader at risk, transformed to the logit scale. It includes the resamples at 0 or 1 that the comparison above
  leaves out, because leaving them out would cut off a tail; it is conditional only on the bin having a trader at
  risk. The
  comparison is skipped, and the skip reported, for any bin whose full-sample hazard is 0 or 1 (possible only when no
  turn qualifies and all turns form one bin).
- **The stopping turn.** Where a stopping rule can end a period partway through a turn, that period's stopping turn
  is left out of the fit, and the number of turns left out is reported (R7). Fitting it would use a risk set known to
  be wrong (plan §3.4). Leaving it out changes the estimand: at each turn where such a stop can fall, the fitted
  hazard is conditional on the period not stopping during that turn, and differs from the start-of-turn hazard that
  would count every period at risk. The direction depends on the rule, and holds in expectation, for periods with the same history up to that turn.
  Under a cap on trades, a turn with many trades is more likely to be the one left out, so the fitted hazard there is
  expected to be lower than the start-of-turn hazard; under a rule that ends a period partway through a turn for
  inactivity, low-trade turns are left out and it is expected to be higher. The
  application states the rule, names the first turn at which such a stop can fall, and reports the hazard at it and
  later turns with that caveat.
  Where every stopping rule is checked at the end of a turn, no turn is left out and the hazard at a turn is not
  conditioned on that turn's own trades: the discrete-time hazard already conditions on being at risk at the turn's
  start, and so on the period still running. A stopping rule driven by trading, such as a stop after a turn with no
  trade, still selects which periods are running at later turns, and settings that trade differently are selected
  differently even under the same rule. So a comparison of two settings' hazards at or after the first turn at which
  either can stop is flagged whenever either setting has a trading-driven stopping rule or the two rules differ.
  The stopping turn's trades stay in $A$, $D$, $\tau$ and $\kappa$.

### 3.2 Alternatives not adopted

- **The route-specific hazard** (plan §3.4) tests the counterpart condition at the actor's own decision opportunity on
  its active route. That condition is a quantity on the decision-opportunity clock, which stays descriptive (§3.5),
  so the route-specific hazard is not built. Its passive route, a trade by the trader's standing quote, is not tied to
  that clock; it is not built alone because, without the active route, it does not split the start-of-turn hazard
  into routes (§7, item 5, leaves that open).
- **The turn-level count** (plan §3.4), the number of trades in a turn given the untraded buyers and sellers, is not
  modelled. Its counts by turn follow from the data R6 uses and may be shown as a description. Modelling its
  distribution would need a count model bounded by the smaller of the two counts; the plan's sources give none, and
  R6 already describes the arrival of trades.
- **The wild cluster bootstrap** [@cameron2008] is not part of D3. If the coverage check of plan §5 shows that the
  run-clustered bootstrap undercovers at the number of runs an application has, the application reports the
  shortfall as a limitation (plan §5, item 3). Adding the wild cluster bootstrap would be a later milestone with its
  own validation.

### 3.3 The difference band (plan §3.5)

The band for $\bar E_a(t) - \bar E_b(t)$ uses the sup-t construction of plan §3.5, applied to the difference:

- resample runs independently within each setting, with the same number of resamples $B$ for both, pairing the
  $b$-th resample of one with the $b$-th of the other;
- at each turn, standardize the bootstrap difference's deviation from the full-sample difference by its bootstrap
  standard error;
- take the $1 - \gamma$ quantile of the maximum over turns of the absolute standardized deviation, as the order
  statistic §5 fixes (the "Band critical value" row);
- set the band at the full-sample difference plus or minus that quantile times the standard error at each turn.

The band is closed: a path is covered when it lies within the band at every turn, endpoints included (adopted from
D3 at `53e11aaf`, after D3's results; the same holds for the single-setting band).

Turns whose bootstrap standard error is zero are left out of the maximum, as for the single-setting band. Applying
the source's Algorithm 3 to the difference of two independent bootstraps is this project's extension, like the
zero-SE rule: the source treats one estimator and one bootstrap (D1b, §4, item 2). At a turn where only one or a few
runs differ, the standardized deviation is skewed and takes few values (with one run in $n$ differing, the number of
times it is drawn is about Poisson(1)), so its tail can dominate the maximum and inflate the critical value; plan §5,
item 3, checks such sparse-turn designs. A turn at
which the band excludes zero is described as such; it is not a test. The single-setting construction it extends has a source,
[@montielolea2019] (read in its working-paper version; D1b §3.2); the source covers that construction only. The
difference band is built in D3 with the single-setting band, as this project's extension, and its coverage rests on
the check in §3.6, item 6. Pointwise intervals are
reported beside it, labelled pointwise, and no reading across turns is made from them.

### 3.4 Markets where losses are possible (question 3)

Speed statistics for such settings are reported, and flagged:

- R1 and R2 on the rescaled range of plan §4, with $L$ and $T$ stated;
- the share of non-monotone paths, in every table that shows such a setting;
- $\tau$ and $\kappa$ as first crossings (plan §3), and $\tau$ only for periods with $F_p > 0$, with the share of
  periods with $F_p \le 0$;
- a flag on the setting in every table and figure, naming why its paths can fall.

### 3.5 The decision-opportunity clock (plan §3, "The clock")

Not built. Turns to threshold counted in opportunities and the acceptance probability stay descriptive. They have no
agenticStats function, no test and no catalogue entry, and §3.6 adds no check for them. An application that computes
them labels them descriptive, uses them only where losses are impossible for $\tau$ and $\kappa$, and does not present
them as a robustness check on the turn clock (plan §3).

### 3.6 Checks D2 adds to plan §5

1. **The 95% threshold.** The synthetic markets of plan §5, item 1, include designs where 95% of $M$ is reached in a
   small share of periods, so that a large share of "never" for $\kappa_{0.95}$ is recovered, and designs with
   $E^{*} < 0.95$, where every $\kappa_{0.95}$ must be "never" and flagged unattainable.
2. **Bins.** Synthetic designs with turns that have no event, and with turns where every trader at risk trades, check
   that the bins are formed as §3.1 says, that the bin hazards recover the merged turns' hazard (the design's true
   hazard over the turns a bin merges, weighted by the expected traders at risk at each, as plan §5, item 3 defines
   it; in a design whose stopping rule can end a period partway through a turn, the hazard conditional on not
   stopping during the turn, which plan §5, item 3 also defines), that the bins stay
   fixed across resamples, and that resamples with an empty bin, and resamples in which an interior bin's hazard is 0 or 1, are counted. D2 adds to plan §5, item 3's coverage
   designs ones with bins that are empty in some resamples, because intervals from the remaining resamples are
   conditional; plan §5, item 3 (revision 34) lists them.
3. **GEE against the logit.** A unit test checks that the independence GEE fit and the logit fit give the same
   coefficients to numerical tolerance.
4. **Separate settings.** A unit test checks that one setting's hazard, and its bootstrap interval for a fixed seed,
   do not change when another setting's data are added to the input.
5. **The menu computations.** Unit tests check feasible pairs, structural zeros, $L$ and $M^{*}$ against small
   designs worked by hand, including one with losses possible and one where menus bind.
6. **The difference band:** its simultaneous coverage under plan §5, item 3's designs, with the two
   settings' run counts unequal, including the sparse-turn designs. Both bands' coverage $1 - \gamma$ is nominal. For
   the single-setting band, D1b (§3.2) records that the source defines its sup-t band as the member of its class
   with the smallest critical value that guarantees simultaneous coverage (Definition 1), a guarantee that D1b reads
   as stated for the limiting normal distribution with its covariance given, not in finite samples, and that its bootstrap band is asymptotically equivalent to it when the bootstrap is valid and the
   bootstrap standard errors are consistent (Proposition 3); designs with zero-SE or sparse turns may not meet that
   condition, which is why the checks include them. For the difference band, the project's extension (§3.3), the
   source gives no result. The checks measure both at the designs' run counts.

## 4. Inference

1. **The unit is the run** (plan §4). Every interval resamples runs, and nothing resamples periods.
2. **Bounds as a family.** The bounded-mean bound (ast:0009) is reported for R1 and R2 in each setting. Each is read
   on its own. Intervals or bounds are *read together* when a claim rests on more than one of them at once: for
   example, a statement about all the comparisons of one table, or about a hazard's bins across turns. If an
   application reads several together, it divides $\beta$ equally by their number $m$ (Bonferroni), unless it records
   unequal weights with $m$. Before it sees their results it records in its plan, in a commit, which are read together,
   $m$, any weights, and the outcome knowledge it then holds, naming the files or commits it has read; $m$ counts every interval or bound recorded, whether or not it is reported. A
   joint claim not so recorded is labelled post hoc, and either takes $m$ = every interval, bound and band in its table, as the table was fixed in
   the plan before results, or carries no level. The same division serves for bootstrap intervals
   read together, and the resample minimum is then met at the divided level (§5, "Bootstrap"). Where several bands
   are read together, $\gamma$ is divided by their number in the same way (proposed); a band already holds jointly
   over its own turns, so its turns are not counted. The pointwise intervals beside those bands keep $\beta$ unless
   they too are read together. A claim resting on bands and intervals together counts all of them in one $m$, and
   divides both $\beta$ and $\gamma$ by it (proposed); its family level is then at most the larger of $\beta$ and
   $\gamma$, so at most $0.05$ at the defaults.
3. **Distributions are reported without intervals.** R3 and R4 are empirical distributions, which are estimates;
   the choice is to report them without intervals. They take few values and move in whole turns
   (plan §4); the empirical distribution function is reported, not a mean.
4. **Descriptive only.** Nothing in this note is a test or a confirmatory verdict. Question 4, whether a future study
   registers a comparison of speed as confirmatory, stays with the authors. A project that does so registers the test
   and its multiplicity control in advance (`practice/estimation-reporting.md`, requirement 4).

## 5. Conventions to report

Every application states each of these. Each D4 catalogue entry repeats the rows that apply to its method under
"Conventions to report".

| Convention | This note's proposal | Why it is stated |
|---|---|---|
| The clock | turns | an application could use decision opportunities |
| $T$, and how periods stop | the project's $T$ and its stopping rules, with when each is checked (end of turn or partway) | they fix $T_p$ and whether R6 leaves stopping turns out |
| Turn range of $A$ and $D$ | all $T$ turns | $T_p$ is the alternative (question 2) |
| Thresholds | 0.5, 0.8, 0.9, 0.95 | others are possible |
| $M$ | from values and costs alone, one unit per trader; ignores menus and which pairs trade | $E_p(T) < 1$ is possible without slow trading (plan §2) |
| $M^{*}$ and $E^{*}$ | maximum-weight matching over feasible pairs, per period | a share of $M$ may be out of reach (§2) |
| $L$, and the rescaling | $L$ from the menus, the minimum over the setting's periods where menus differ between periods; $A \mapsto (A - L)/(1 - L)$, $D \mapsto (\tfrac{T}{T - 1}D - L)/(1 - L)$; $D_p$ always lies in $[(T - 1)L/T,\ (T - 1)/T]$ (plan §3.1), because $D_p = T^{-1}\sum_t (E_p(T) - E_p(t))$, the term at $t = T$ is 0, and each other term is the gains of a feasible set of trades over $M$, in $[L, 1]$; so both maps take values into $[0, 1]$ ($A_p$ lies in $[L, 1]$), and a value outside these ranges is a data or menu error, or a breach of D2's scope (for example, several units per trader, or menus that change within a period); the application checks every $A_p$ and $D_p$ against them before any statistic and stops on a value outside; the check includes the ends, and is exact in rational arithmetic, or else uses a tolerance the application states; `rescale_D` and the bootstrap do not check, and `bounded_mean_bound` refuses values outside $[0, 1]$ | the bounded-mean bound needs $[0, 1]$ |
| Error levels | $\beta = 0.05$ one-sided; $\gamma = 0.05$; two-sided intervals at $\beta/2$ per side | conventions differ |
| Bootstrap | two-sided percentile intervals whose endpoints are order statistics of the $B'$ usable resample values (no interpolation): for error level $\beta$, the $k$-th smallest and the $k$-th largest, with $k = \lfloor (B' + 1)\beta/2 \rfloor$ (proposed), so that they map exactly under a monotone transform such as the logit; this needs $k \ge 1$, that is $B' \ge 2/\beta - 1$ (39 at $\beta = 0.05$), and with fewer usable resamples no interval is reported and the omission is counted (R7); where $\beta$ is split across $m$ intervals read together, $k$ and the minimum use $\beta/m$, so $B' \ge 2m/\beta - 1$ (799 for $m = 20$ at $\beta = 0.05$); runs resampled, $B$ and seed stated, one random stream per setting | resampling unit and interval type differ across software; with $B' < 2/\beta - 1$ the most extreme values would give an interval whose nominal level is below the one it is labelled with |
| Band critical value | the $1 - \gamma$ quantile of the $B$ resample maxima (§3.3; plan §3.5) taken as the $\lceil (B + 1)(1 - \gamma) \rceil$-th smallest, with no interpolation (proposed); the index needs $B \ge 1/\gamma - 1$ (19 at $\gamma = 0.05$), but the band is reported only beside its pointwise intervals (R5), and for the mean path every resample gives a value at every turn (a stopped period keeps its final gains), so there $B' = B$ and the band takes the larger minimum, $B \ge \max(1/\gamma - 1,\ 2/\beta - 1)$ (39 at the defaults; where several are read together, with $\beta/m$ and $\gamma/m$ in their places, $B \ge \max(m/\gamma - 1,\ 2m/\beta - 1)$, where one $m$ covers bands and intervals, and each family's own $m$ otherwise); R5's band and pointwise intervals are reported together or not at all, so with fewer resamples neither is reported and the omission is counted (R7); $\beta$ here is the level of §2 (two-sided, $\beta/2$ per side), or the divided level where several are read together (§4, item 2), and $\gamma$ likewise where several bands are read together; the same rule for the difference band, whose two settings use the same $B$, and the difference band and the difference path's pointwise intervals are likewise reported together or not at all (adopted from D3 at `53e11aaf`, after D3's results); where every turn has zero bootstrap standard error there is no maximum, and the band has zero width at every turn, which is counted (R7) | software defines an empirical quantile in several ways; fixing the index makes applications agree |
| Weights | R1, R2, R5: runs equally; R3, R4: periods; R6: trader-turns | pooling weights runs differently |
| Pairing in comparisons | independent resampling of each setting's runs, with the same $B$ for both and the $b$-th resamples paired (this project's convention); where settings share seeds, the application says so and that the interval ignores the pairing | settings can share seeds |
| $P$ for the bound and comparisons | the bound only within runs of equal $P$; comparisons only at values of $P$ both settings have, with the runs left out counted (§2); a truncated run analysed at its realised $P$ and counted (§2); a setting's own R5 only where its analysed runs share one $P$ (§2, provisional); $P$ stated | i.i.d. run-level means; a difference at different $P$ mixes $P$ with the setting |
| Hazard risk set | start of turn | later checks give a different rate (plan §3.4) |
| Hazard bins | one bin per turn; a turn with hazard 0 or 1 on the full sample merged with the next later turn, the tail with the last interior turn; bins fixed across resamples; bins named | other baselines constrain the shape |
| Hazard dependence | bootstrap intervals; the GEE sandwich SE (clustered by run, independence working correlation) of each bin's logit coefficient reported beside the conditional bootstrap SE of the same coefficient, as a flag only, and only where at least $2/\beta - 1$ ($2m/\beta - 1$ at a split level) resamples with the bin's hazard strictly between 0 and 1 remain, a convention (§3.1; otherwise skipped and counted in R7) | agreement validates neither SE |
| Stopping turns in R6 | left out where a stop can fall partway through a turn; count reported; the hazard at and after the first turn at which such a stop can fall is conditional on not stopping during the turn, expected (for periods with the same history) to be lower than the start-of-turn hazard under a cap and higher under a partway inactivity stop; the rule stated; comparisons flagged from the first turn at which either setting can stop, whenever either has a trading-driven rule or the rules differ | fitting them uses a wrong risk set; leaving them out changes the estimand |
| Periods with $F_p \le 0$ | $\tau$ undefined; counted | they are not dropped from $A$, $D$ or $\kappa$ |
| Losses possible | reported, flagged, share of non-monotone paths | question 3 |
| Mean path intervals | the sup-t band, closed (containment includes its endpoints), with zero-SE turns left out of the maximum (a convention, D1b §4); pointwise intervals reported beside it, labelled pointwise | pointwise intervals have no simultaneous coverage |
| Trading rule | one unit per trader per period; menus fixed within a period | the statistics assume both (plan §2) |
| Software | the agenticStats commit, each function's catalogue id and status | `practice/estimation-reporting.md`, requirement 7 |

## 6. What D3 and D4 build

**Built in D3, with tests:**
- path construction from per-turn trades;
- the menu computations: feasible pairs, structural zeros by turn, $L$ (a minimum over feasible sets) and $M^{*}$ (a
  maximum), which R1 and R2 need where losses are possible, and R4, R6 and R7 need everywhere;
- $A$ and $D$; $\tau$ and $\kappa$ (with "never");
- the run-clustered bootstrap for run-level means and their differences;
- pointwise intervals for $\bar E(t)$ and for a difference path;
- the sup-t band and the difference band (§3.3), from the run-clustered bootstrap;
- the logit discrete-time hazard with bin intercepts and the bin rule of §3.1, its independence GEE fit, and its
  run-clustered bootstrap, on the probability scale for the intervals and on the logit scale for the GEE check;
- Kaplan–Meier for truly censored data [@kaplan1958].

**Not built:** the decision-opportunity clock and the acceptance probability (§3.5); the route-specific hazard and
the turn-level count model (§3.2); the wild cluster bootstrap (§3.2).

**D4** adds one catalogue entry per method built, with the status rules of plan §6 unchanged.

## 7. Open for the authors

1. Review of every *proposed* choice by John Schuler and Kevin Vallier, and by James Caton of those this draft made
   (the status note above).
2. Question 4 (a confirmatory registration), which this note does not decide.
3. The bin rule (§3.1): merging forward, with the tail merged backward, is a choice; pooling all late turns into one
   bin is an alternative.
4. The stopping turn (§3.1): leaving it out is a choice; plan §3.4 also allows fitting it separately.
5. The passive route alone (§3.2): whether to report trades by a standing quote as their own hazard.
6. A period's stop ends every untraded trader's risk. Where every stop is checked at the end of a turn, the stop
   ends follow-up between turns, and R6's cause-specific hazard is the same whether the stop is read as the end of
   follow-up or as a competing event; what remains open is whether to add a cumulative-incidence summary of trading,
   with the stop as a competing event. Where a stop can fall partway through a turn, how the stopping turn is treated
   changes R6 (§3.1; item 4).
7. A paired design for comparisons whose settings share seeds (§1, Comparisons): a shared random stream, a paired
   version of the difference band (§3.3), equal run counts, and its own coverage check.
