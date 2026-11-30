# Measuring the speed of within-period convergence: the method note (D2)

Draft of 29 November 2026 (revision 4), prepared in baseAgent for agenticStats. It is milestone D2 of the research
plan (`01-research-plan.md`, revision 25): it chooses the statistics, settles the questions the plan deferred to it,
and states the conventions every application reports. It holds no project data and no result. "Plan §" refers to
the research plan; a bare "§" refers to this note.

**Status of the choices.** Every choice here is *proposed*, and nothing here asserts approval by anyone who has not
given it.
- The answers to plan §7, questions 1 to 3 (given in §2 and §3.4), and the decision in §3.5 are James Caton's proposal of 29 November
  2026, recorded in baseAgent's plan `tmp/by-week/2026-W48/within-period-speed-d2.plan.md`. That file was not yet committed
  when this revision was prepared; its commit is named when it lands. The proposal, in summary: thresholds of 50%, 80%,
  90% and 95%; $\beta = \gamma = 0.05$; $A$ and $D$ over all $T$ turns; markets where losses are possible reported and
  flagged; the decision-opportunity clock not built. Caton is one of the plan's three authors.
- The other choices (the hazard's binning and treatment of stopping turns in §3.1, the alternatives not adopted in
  §3.2, the bootstrap defaults in §2) are this draft's, made on the grounds given, for the authors to accept or
  change.
- John Schuler and Kevin Vallier, the other two authors, have reviewed none of them.

## 1. What is reported

Every application reports the following set, for each setting on its own. A setting is one trader type, or in the
motivating study one language model or one benchmark, in one market design. Settings are never pooled (plan §4).

| # | Statistic | Unit of the reported value | Interval |
|---|---|---|---|
| R1 | Time-weighted efficiency $A$ | the mean over runs of each run's mean $A_p$ | run-clustered bootstrap; the bounded-mean bound (ast:0009) on the rescaled range |
| R2 | Delay loss $D$ | as R1 | as R1 |
| R3 | Turns to threshold of final gains, $\tau_q$ | its distribution over periods: median, quartiles, empirical distribution function | none: the empirical distribution is reported without intervals |
| R4 | Turns to threshold of maximum gains, $\kappa_q$ | its distribution over periods, with "never" as its own outcome, and the attainable share $E^{*}$ (§2) | none, as R3 |
| R5 | The mean level path $\bar E(t)$ | the mean over runs, at each turn | pointwise run-clustered bootstrap intervals, labelled pointwise; the sup-t band replaces them once D1b records a source |
| R6 | The trade-arrival hazard by turn bin, buyers and sellers separately | events divided by traders at risk in each bin (§3.1) | run-clustered bootstrap; GEE sandwich standard errors as a check |
| R7 | Counts that qualify the others | periods with $F_p \le 0$; non-monotone paths; structural zeros by turn; stopping turns left out of R6; resamples in which a bin had no trader at risk; resamples left out of the GEE check because a bin's hazard was 0 or 1 | none |

R1 to R4 summarize the path; R5 shows it; R6 models how trades arrive. They answer different questions and are read
together, as the plan expected (plan §3). R7 is reported whenever any of R1 to R6 is.

**Weights.** R1, R2 and R5 weight a setting's runs equally. R3 and R4 pool a setting's periods, so they weight runs
by their number of periods. R6 pools trader-turns, so it weights runs by their traders at risk. Where every run in a
setting has the same number of periods $P$, as in the motivating design, R3 and R4 also weight runs equally.

**Comparisons.** A comparison of two settings (a model against one benchmark) is reported as the difference of
their run-level means for R1 and R2, with a bootstrap interval that resamples runs independently within each setting
[@davison1997; @field2007], and as the two distributions side by side for R3 and R4. The interval treats the two
settings' runs as independent. Where the settings' runs share seeds (the same values, costs or turn orders), the
application says so and states that the interval ignores that pairing; a paired design is left open (§7, item 7). For R5 the comparison is the
difference path $\bar E_a(t) - \bar E_b(t)$, with pointwise intervals until the difference band is built (§3.3).
No comparison is a test (§4).

## 2. Definitions proposed

- **Turn range.** $A_p$ and $D_p$ average over all $T$ turns, not $T_p$ (question 2). A period that stops early keeps
  its final gains for its remaining turns, so its stopping turn does not by itself change $A_p$. Of two periods with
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
  separately.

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
  is reported (R7). The bins are a convention to report (§5).
- **Fit.** The logit discrete-time hazard [@allison1982; @cox1972], fitted for each setting and side on its own. A
  single fit with a full setting-by-bin interaction would give the same hazards; separate fits are the simpler way to
  ensure that no setting shares a baseline with another, which a main-effects fit with setting indicators would do.
  The reported quantity is the fitted hazard of each bin.
- **Dependence.** Intervals come from the run-clustered bootstrap. The GEE fit with an independence working
  correlation [@liang1986] has the same estimating equations as the logit fit, and so the same point estimates; only
  the standard errors differ. Its sandwich standard error for each bin's logit coefficient is compared with the bootstrap
  standard error of the same coefficient, as a check, not as a second interval. The bootstrap standard error uses the
  resamples in which that bin's hazard lies strictly between 0 and 1; a resample in which it is 0 or 1 has an infinite
  coefficient, is left out of this comparison only (the bin's interval on the probability scale keeps it), and is
  counted (R7). Leaving those resamples out makes this bootstrap standard error conditional, and probably smaller
  than the unconditional one; the comparison is read with that bias, and plan §5, item 3, which measures the
  coverage of the GEE intervals themselves, does not measure it. Plan §5,
  item 3, still measures the coverage of intervals built from the GEE standard errors, so that the check's own
  reliability is known. The check is skipped, and the skip reported, for any bin whose hazard is 0 or 1
  (possible only when no turn qualifies and all turns form one bin), where the logit coefficient is infinite. That
  the two fits share their estimating equations follows from the GEE's definition with an independence working
  correlation; the page in liang1986 that states it is UNVERIFIED. With few runs, cluster-robust standard errors can be too small
  [@cameron2015]; the coverage check of plan §5 measures how far.
- **The stopping turn.** Where a stopping rule can end a period partway through a turn, that period's stopping turn
  is left out of the fit, and the number of turns left out is reported (R7). Fitting it would use a risk set known to
  be wrong (plan §3.4). Leaving it out has a cost: where stopping depends on trading, as with a cap on trades, the
  periods that stop are not a random subset. The same holds for a stopping rule driven by trading that is checked at
  the end of a turn, such as a stop after a turn with no trade. Under either kind of rule, the periods still running
  at every turn after the first turn in which a stop can occur are a selected subset. The application names that
  first turn, and reads the hazard at every later turn as conditional on the period still running.
  The stopping turn's trades stay in $A$, $D$, $\tau$ and $\kappa$. Where every stopping rule is checked at the end of
  a turn, nothing is left out.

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

- resample runs independently within each setting;
- at each turn, standardize the bootstrap difference's deviation from the full-sample difference by its bootstrap
  standard error;
- take the $1 - \gamma$ quantile of the maximum over turns of the absolute standardized deviation;
- set the band at the full-sample difference plus or minus that quantile times the standard error at each turn.

Turns whose bootstrap standard error is zero are left out of the maximum, as for the single-setting band. A turn at
which the band excludes zero is described as such; it is not a test. The band is built only with the single-setting
band, once D1b records a source for the construction. Until then the difference path has pointwise intervals,
labelled pointwise, and no reading across turns is made from them.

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
   that the bins are formed as §3.1 says, that the bin hazards recover the merged turns' hazard, that the bins stay
   fixed across resamples, and that resamples with an empty bin, and resamples in which an interior bin's hazard is 0 or 1, are counted. Plan §5, item 3's coverage designs
   include bins that are empty in some resamples, because intervals from the remaining resamples are conditional.
3. **GEE against the logit.** A unit test checks that the independence GEE fit and the logit fit give the same
   coefficients to numerical tolerance.
4. **Separate settings.** A unit test checks that one setting's hazard, and its bootstrap interval for a fixed seed,
   do not change when another setting's data are added to the input.
5. **The menu computations.** Unit tests check feasible pairs, structural zeros, $L$ and $M^{*}$ against small
   designs worked by hand, including one with losses possible and one where menus bind.
6. **The difference band,** once built: its simultaneous coverage under plan §5, item 3's designs, with the two
   settings' run counts unequal.

## 4. Inference

1. **The unit is the run** (plan §4). Every interval resamples runs, and nothing resamples periods.
2. **Bounds as a family.** The bounded-mean bound (ast:0009) is reported for R1 and R2 in each setting. Each is read
   on its own. If an application reads several together, it divides $\beta$ by their number (Bonferroni) and says so.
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
| $L$, and the rescaling | $L$ from the menus, the minimum over the setting's periods where menus differ between periods; $A \mapsto (A - L)/(1 - L)$, $D \mapsto (\tfrac{T}{T - 1}D - L)/(1 - L)$ | the bounded-mean bound needs $[0, 1]$ |
| Error levels | $\beta = 0.05$ one-sided; $\gamma = 0.05$; two-sided intervals at $\beta/2$ per side | conventions differ |
| Bootstrap | two-sided percentile intervals, runs resampled, $B$ and seed stated, one random stream per setting | resampling unit and interval type differ across software |
| Weights | R1, R2, R5: runs equally; R3, R4: periods; R6: trader-turns | pooling weights runs differently |
| Pairing in comparisons | independent resampling of each setting's runs; where settings share seeds, the application says so and that the interval ignores the pairing | settings can share seeds |
| $P$ for the bound | the bound only within runs of equal $P$; $P$ stated | i.i.d. run-level means |
| Hazard risk set | start of turn | later checks give a different rate (plan §3.4) |
| Hazard bins | one bin per turn; a turn with hazard 0 or 1 on the full sample merged with the next later turn, the tail with the last interior turn; bins fixed across resamples; bins named | other baselines constrain the shape |
| Hazard dependence | bootstrap intervals; independence GEE sandwich SE of each bin's logit coefficient compared with the bootstrap SE of the same coefficient | the working correlation changes the estimates if not independence |
| Stopping turns in R6 | left out where a stop can fall partway through a turn; count and affected turns reported; under any trading-driven stopping rule, the hazard at every turn after the first turn in which a stop can occur read as conditional on the period running | fitting them uses a wrong risk set; trading-driven stops select periods |
| Periods with $F_p \le 0$ | $\tau$ undefined; counted | they are not dropped from $A$, $D$ or $\kappa$ |
| Losses possible | reported, flagged, share of non-monotone paths | question 3 |
| Mean path intervals | pointwise until the sup-t band is built | pointwise intervals have no simultaneous coverage |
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
- the logit discrete-time hazard with bin intercepts and the bin rule of §3.1, its independence GEE fit, and its
  run-clustered bootstrap, on the probability scale for the intervals and on the logit scale for the GEE check;
- Kaplan–Meier for truly censored data [@kaplan1958].

**Built once D1b records a source for the sup-t construction:** the single-setting band and the difference band
(§3.3).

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
6. A period's stop ends every untraded trader's risk. R6's hazard is cause-specific and is unchanged by how the stop
   is treated; what remains open is whether to add a cumulative-incidence summary of trading, with the stop as a
   competing event, and how to read the stop as informative censoring (§3.1, the stopping turn).
7. A paired design for comparisons whose settings share seeds (§1, Comparisons): a shared random stream, a paired
   version of the difference band (§3.3), equal run counts, and its own coverage check.
