# Measuring the speed of within-period convergence in repeated double-auction markets: a methods research plan

Draft of 29 November 2026 (revision 48 of 4 December 2026), prepared in baseAgent for agenticStats. Requested by James Caton for the
Agentic Capital study (James Caton, John Schuler, Kevin Vallier). This plan holds no project data. Every result and data value from a particular
market belongs to the project that ran it, which refers to the methods here by agenticStats commit. The parameter
values in section 2 only describe the motivating design.

## 1. The problem

Markets in the double-auction tradition run in **periods**, a structure that goes back to Smith's experiments
[@smith1962]. Smith measured convergence by the dispersion of trade prices around the competitive equilibrium (his
coefficient of convergence), period by period [@smith1962]. Allocative efficiency, the share of the maximum possible gains from
trade that a period realizes, is the measure Gode and Sunder used [@gode1993]. It is computed once per period, when the
period ends.

Within a period, where traders cannot trade at a loss, the share of gains realized so far never falls: it grows with
each trade that adds gains, then levels off. Two markets can end a period equally efficient while realizing their gains at very different speeds,
and end-of-period efficiency cannot show that. Smith's coefficient of convergence concerns prices, not gains, so it does not show it either.

The case that prompted this plan is a study of trading agents built on large language models. In that design:
- the agents keep no memory;
- every trader keeps the same induced value or cost in every period;
- each period therefore restarts the same market.

Because those agents cannot learn across periods, the study's question about convergence becomes a question about
*how fast* each market realizes its gains within a period. The benchmarks need the same measures:
- zero-intelligence traders [@gode1993];
- a belief-based trader [@gjerstad1998];
- profit-margin learners [@cliff1997].

Some benchmarks do learn across periods. Whether a project's periods are independent is therefore tested there, not
assumed (section 4).

The claim of this plan is narrow. In the sources it lists and those of the recorded literature search, milestone
D1b (`04-literature-search.md`), that were read, we found no statistic that defines the share of maximum gains realized by each turn
of a period, or its summaries $A$, $D$, $\tau$ and $\kappa$ below. The sources cover the papers above and the
survival, longitudinal and functional-data methods in section 3. D1b's closest find tracks the distance of the
current allocation from the efficient one over trading sessions (which its authors also call trading days) in a
re-trading economy, where each agent trades at most one unit per session [@licalzi2007]; that is a path measure
close in spirit to the level path, but not the share of maximum gains or its summaries. A preprint, not peer
reviewed, states in prose that a slower path is less efficient throughout [@struski2026]; its round is a trading
period, and it reports measures per round only (D1b, §3.1). The claim stays limited to the share-
of-gains form and to $A$, $D$, $\tau$ and $\kappa$, to the sources the plan and D1b list that were read, and to the limits D1b
records. Several works D1b found were not read; Brewer and Ratan's abstract aside (D1b §4, item 1), which of them bear on
when trades happen within a period is not known until they are read; Cason and Friedman
(1996) [@cason1996], an IJCAI 2001 paper by Das and colleagues, work on ZIP traders in periodic markets, a chapter by Rust, Miller and Palmer (its identification as the Santa Fe
tournament's is UNVERIFIED, D1b §3.1), a 2019 paper on sniping traders, and the others D1b §3.1 lists (D1b, §3.1 and the screening log)
are to be read before it is
published (D1b, §4).

## 2. Setting and notation

- A **run** is one market of $N$ traders over $P$ periods (in the motivating study, 30 traders and 5 periods).
- A **period** has at most $T$ **turns** ($T = 20$ there). It may end early by a stopping rule, at turn $T_p \le T$.
- Each trader can trade at most one unit per period. That is the motivating design's rule, and the statistics below
  assume it. In each turn, until the period stops, every trader who has not yet traded in the period gets one decision
  opportunity, in a random order. A stop partway through a turn (section 3.4) ends the turn early. A trader whose
  standing quote is crossed earlier in a turn has traded, so it makes no decision later in that turn: in the
  motivating design its next slot in the turn order only books the fill, and that slot is not counted as a decision
  opportunity. A
  project with a different rule states it, because the rule changes $H_p$ and the opportunity counts.
- Each trader's menu is fixed for the whole period. The arguments in section 3.4 that counterparts can only leave
  within a turn rely on this.
- Let $G_p(t)$ be the gains realized by the end of turn $t$ in period $p$. Trading stops at $T_p$, so
  $G_p(t) = G_p(T_p)$ for $t > T_p$. That value is known, not censored.
- On the decision-opportunity clock, $H_p(k)$ is the gains realized by the end of the period's $k$-th opportunity, and
  the level and shape paths are defined from it the same way.
- Let $M > 0$ be the maximum possible gains per period, with one unit per trader. A market with no possible gains is
  out of scope, since $E$ and $L$ divide by $M$. $M$ is computed from the values and costs alone. It ignores both the
  menus and which pairs trade, so $E_p(T) < 1$ can arise without slow trading in two ways: where menus bind, a period in which a
  maximal set of feasible pairs trades can still fall short of $M$; and even where no menu binds, a pair including an
  extramarginal trader can trade in place of an intramarginal pair. (Trading left unfinished when the period stops,
  and trades at a loss, are other ways.) The method note (D2, §2) defines the attainable share $E^{*}$ from the menus. Gode and Sunder's traders held several units [@gode1993]; the one-unit restriction is this project's.
- Let $F_p = G_p(T_p)$ be the period's final gains.
- **Level path:** $E_p(t) = G_p(t)/M$. Its end point $E_p(T)$ is the period's efficiency [@gode1993]. No source for the
  running path was found in the sources found and read (D1b, `04-literature-search.md`, §4), so it is defined here.
- **Shape path:** $S_p(t) = G_p(t)/F_p$, defined when $F_p > 0$. It removes the level and keeps only timing. Where a
  path can fall, $S_p(t)$ can exceed 1, or be negative, before the end of the period.

Where traders cannot trade at a loss, $G_p$ is non-decreasing and $F_p \ge 0$. Where they can, a trade with negative
gains makes the path fall, and $F_p$ can be zero or negative. Each statistic below states how it treats these cases.

## 3. Candidate statistics

The plan evaluates five families. They answer different questions, so the likely outcome is a small set reported
together rather than a single winner.

1. **Time-weighted efficiency and delay loss.**
   - **Time-weighted efficiency** is the area under the level path, $A_p = T^{-1}\sum_{t=1}^{T} E_p(t)$.
   - **Delay loss** is $D_p = E_p(T) - A_p$. It is the time-averaged share of $M$ still to be realized later in the period.
     It is not $1 - A_p$, which counts gains never realized as well. With losses it can be negative, meaning gains were realized early and later lost, so it is reported
     with that reading.

   A run's value of each is the mean of its periods' values. With no losses, $E_p$ is non-decreasing and takes values in $[0, 1]$,
   so $A_p$ and $D_p$ lie in $[0, 1]$. In general, let $L \le 0$ be the *lower gains bound*, a lower bound on $E_p(t)$ at every turn, defined in
   section 4. Then $A_p \in [L, 1]$. For delay loss, write
   $D_p = T^{-1}\sum_{t=1}^{T}\bigl(E_p(T) - E_p(t)\bigr)$. The $t = T$ term is zero. Each other term is the gains of
   the trades made after turn $t$, divided by $M$. Those trades form a *feasible set*: a set of trades between feasible pairs (section 4) in which each trader trades
   at most one unit. So each term lies in $[L, 1]$.
   Hence $D_p \in [(T - 1)L/T,\ (T - 1)/T]$, a range of width $(T - 1)(1 - L)/T$. With no losses ($L = 0$) this is
   $[0, (T - 1)/T]$. No source for these measures was found in the sources found and read (D1b,
   §4), so they are constructed here, and their properties are what the validation stage tests.
2. **Turns to threshold, of final gains.** $\tau_{p,q} = \min\{t : S_p(t) \ge q\}$ for the thresholds $q$ the method note fixes (D2, §2: 0.5, 0.8, 0.9 and 0.95, proposed).
   - Every period with $F_p > 0$ reaches each $q$, so there is no censoring.
   - The value is a small integer with many ties. Report its distribution (median, quartiles, empirical distribution
     function), not only a mean.
   - Where a path can fall, $\tau$ is the first crossing, and the share of non-monotone paths is reported.
3. **Turns to threshold, of maximum gains.** $\kappa_{p,q} = \min\{t \le T : E_p(t) \ge q\}$, the first crossing, set to
   "never" when the path does not reach $q$ by turn $T$. A path that reaches $q$ and then falls below it keeps its
   first crossing.
   - Because $G_p$ is known after $T_p$, a period whose path never reaches $q$ is an observed non-event, not a censored
     observation. Treating it as censored at $T_p$ would bias a Kaplan–Meier estimate [@kaplan1958]: the
     estimator assumes a censored observation could still have the event, and this one cannot.
   - Report instead the observed distribution of $\kappa$, with "never" as its own outcome: the share of periods that
     reach $q$ by each turn, and the share that never do. Every observation is complete, so no survival estimator is
     needed.
   - Kaplan–Meier remains the method if a project's data are truly censored, for example a run cut off mid-period
     and not resumed.
4. **Trade-arrival hazard.** This models the mechanism rather than summarizing it.

   **How trades happen (both clocks).** At most one bid and one ask stand at any time. When a trader acts, it submits
   a quote. A quote that crosses the opposite standing quote trades at once, at the standing quote's price (a bid at
   or above the standing ask buys at the ask; an ask at or below the standing bid sells at the bid). This is the
   only way a trade happens, and it counts as the actor accepting the standing quote. A quote that does not cross
   stands if it improves on its side of the book, until it is replaced, cleared by any trade, or expires at the
   period's end. So a trader can trade on its own opportunity, by crossing, or on another trader's opportunity, when
   its own standing quote is crossed.

   **On the turn clock (the primary analysis).**
   - **Event.** A buyer trades during turn $t$, by either route. Every trade in the period is therefore an event for
     exactly one buyer and one seller.
   - **Risk set.** A buyer is at risk in turn $t$ when three things hold *at the start of the turn*:
     - it has not yet traded in the period;
     - the period has not stopped before turn $t$ begins ($t \le T_p$);
     - at least one seller who has not yet traded forms a *feasible pair* with it: some price in the buyer's menu is
       at or above some price in the seller's menu, so one of them can cross the other's standing quote.
   - **The start-of-turn trade-off.** Checking at the start of the turn keeps every trade inside the risk set,
     because a buyer who trades in turn $t$, and its partner, were both untraded at the start of $t$. The cost is
     that a counterpart present at the start may have traded by the time the buyer acts. Menus are fixed within a period (section 2), so within a turn counterparts can only
     leave, never arrive. The start-of-turn risk set therefore contains the risk set under any check made later in
     the turn. No claim is made about how the two rates compare. Between the start of the turn and a later check,
     traders leave the later risk set both by trading, which is an event, and by being stranded, which is
     not. So the start-of-turn rate can be higher or lower. A *route-specific
     hazard* is the alternative: an active route at the buyer's own opportunity, with the counterpart condition tested then, and a
     passive route by its standing quote. The method note (D2, §3.1 and §3.2) keeps the start-of-turn definition
     and does not build the route-specific hazard: its active route tests the counterpart condition at the actor's
     own decision opportunity, a quantity on the decision-opportunity clock, which stays descriptive.
   - **Structural zeros.** Buyers who are untraded but fail the third condition cannot trade. They are left out of the
     risk set, because counting them would push the hazard down, and their numbers are reported by turn.
   - **Sellers** are modelled the same way, as a separate side. The two sides stay separate because each trade removes
     one buyer and one seller together, so their events are paired. They are never combined in one likelihood as if
     independent.
   - **The stopping turn.** A project must state when its stopping rules are checked. A turn limit or a quiet-turn
     rule checked at the end of a turn ends the period between turns, and the risk set above is exact with respect
     to stopping (the start-of-turn trade-off above still applies; for when comparisons of settings' hazards are
     flagged, see the method note, D2, §3.1). A rule that can end the period partway through a turn,
     such as a cap on trades, leaves the traders later in that turn's order unable to act, yet counted at risk. The
     stopping turn is then fitted separately or left out of the hazard fit, and the choice is reported. The method
     note (D2, §3.1) proposes leaving it out.
   - **Dependence.** Several trades can occur in one turn, and traders in a run share its book. Standard errors are
     therefore clustered by run.
   - **A turn-level alternative.** The number of trades in turn $t$, given the buyers and sellers who have not yet
     traded. It is bounded by the smaller of the two counts, and the method note (D2, §3.2) does not model its distribution.
   - **Fitting.** As a discrete-time hazard [@allison1982; @singer1993]. Clustering can use generalized estimating
     equations [@liang1986] or a cluster bootstrap; the method note (D2, §3.1) proposes the bootstrap for intervals and
     the GEE as a check. The logit specification originates in Cox's model for discrete
     time with ties [@cox1972].

   **On the decision-opportunity clock (a separate, descriptive quantity).** The interval is one decision
   opportunity, and at most one trade can happen in it: the actor crosses the opposite standing quote (the standing
   ask when a buyer acts, the standing bid when a seller acts).
   - **Risk set.** While the period is running and the actor is untraded, the risk set is {actor, owner} when an
     opposite standing quote exists that some price in the actor's menu crosses. Otherwise it is empty: a structural
     zero for that opportunity, reported separately.
   - **Event.** The actor crosses that quote. Both traders then trade at the same opportunity.
   - **Model.** Because the two sides' risk sets are always paired, this clock has one outcome per non-empty
     opportunity: acceptance by the actor. It would be modelled by
     the actor's role, as the probability that an acting buyer accepts the standing ask and that an acting seller accepts the standing bid. Separate buyer and seller
     hazards are not defined on this clock. This acceptance probability is a different quantity from the turn-clock
     hazard, so it would be reported on its own. The method note (D2, §3.5) does not build it: it stays descriptive.
5. **Whole-curve description.** The mean level path $\bar E(t)$ by setting, with simultaneous bands. Treating each period's
   path as a curve on a fixed grid of turns follows functional data analysis [@ramsay2005]; here the curve is the
   unsmoothed mean over runs at each turn, and no other functional-data method is used. It is descriptive: the band describes one setting's path. Overlapping bands for two settings do not test whether
   they differ. A band for the difference $\bar E_a(t) - \bar E_b(t)$, resampling runs within each setting, is set out in
   the method note (D2, §3.3).
   - **Band construction.** A sup-t band [@montielolea2019], in the bootstrap form of that paper's critical-value
     band (its Supplementary Appendix A.2, Algorithm 3; read in the working-paper version, D1b §3.2). The steps:
     - resample runs, the run-level cluster bootstrap [@davison1997; @field2007];
     - at each turn, standardize the bootstrap mean's deviation from the full-sample $\bar E(t)$ by its bootstrap
       standard error;
     - take the $1 - \gamma$ quantile of the maximum over turns of the absolute standardized deviation, as the order
       statistic the method note fixes (D2, §5, the "Band critical value" row);
     - set the band at $\bar E(t)$ plus or minus that quantile times the standard error at each turn.

     The band has error level $\gamma$ (nominal simultaneous coverage $1 - \gamma$; D1b records that the source's
     bootstrap band is asymptotically equivalent to its sup-t band when the bootstrap is valid and the bootstrap
     standard errors are consistent, §3.2, Proposition 3; its value is question 1 of
     section 7), kept separate from the bounds'
     one-sided error level $\beta$ in section 4. Turns where every run has the same value (for example, before any run has traded), or where fewer than 10 runs
     differ from the median, are left out of the maximum. They take an exact interval valid for every distribution on
     the variable's range, at a share of $\gamma$ fixed before any application's statistic is computed (fixed here, in D2) (method note §5, "Constant values" and "Exact
     sets"). That rule is this plan's convention, not the source's: the source
     assumes every coordinate has a non-zero asymptotic variance (D1b, §4, item 3). From the method note's revision 14
     (D2, §1 and §5, "Betting interval"), the band reported is a betting band, and this band is shown beside it as
     descriptive.

**The clock.** Turns are the market's own clock, and every statistic above is defined on it, except the
acceptance probability (section 3.4), which is defined on decision opportunities. A turn holds fewer
decisions as traders leave, so the cumulative count of decision opportunities is a finer, *descriptive* clock. Two things could be reported on it:
- turns to threshold counted in opportunities, giving resolution within a turn;
- the acceptance probability (section 3.4).

It is not used as a robustness check on the turn-clock results. Where losses are impossible, the first opportunity
at which a path reaches $q$ always falls in the turn at which the turn-clock crossing is recorded, so the two clocks
agree by construction, and opportunity counts are in different units. Where losses are possible, a path can cross $q$
partway through a turn and fall back by the turn's end, so the clocks can disagree. There the opportunity clock is
not used for $\tau$ or $\kappa$.

The opportunity-clock quantities are descriptive. The method note (D2, §3.5) does not build them as agenticStats functions: they have no
tests or catalogue entries, they are not covered by D3, D4 or section 5, and the analysis plan does not treat them as estimands; if computed,
they are descriptive only (D2, §3.5). Wall-clock time is excluded: for agents reached through
a provider it measures network latency, not the market.

## 4. Inference

- **Unit.** The run. Periods are nested in runs, and resampling or clustering is always by run
  [@field2007; @davison1997]. For *linear* estimators with few clusters, the wild cluster bootstrap [@cameron2008] is an option. It is
  not part of D3 (method note, D2, §3.2). A variant for the nonlinear logit hazard would need its own
  source and validation. Whether a project's periods are independent within a run is that project's empirical question; the
  methods must not assume it.
- **Comparisons.** Each trader type, or in the motivating case each language model, is compared with its benchmarks
  separately, and types are never pooled. Results are descriptive: intervals, not confirmatory verdicts, unless a
  project registers a test and its multiplicity control in advance.
- **The bounded-mean bound (ast:0009).** It needs i.i.d. observations on $[0, 1]$. Each bound is one-sided at
  error level $\beta$ (coverage $1 - \beta$; its value is question 1 of section 7). A two-sided interval at error level $\beta$ uses $\beta/2$ on each side. Where several bounds are read together as a
  family, the split is equal (Bonferroni) unless weights, whose levels sum to at most $\beta$, are recorded in advance,
  and $m$ counts every bound recorded as read together, reported or not. $m$ is recorded with the outcome knowledge held
  then, in a commit pushed before any statistic of any setting the family involves; each bound belongs to at most one
  recorded family, or the overlap is disclosed; and every recorded joint claim is reported, whatever its outcome (D2
  §4, item 2). Apply it to **run-level
  means** (the mean of $A_p$, or of $D_p$, over a run's periods), never to period-level values nested in runs. It assumes run-level
  means are i.i.d. within a setting, a condition the project checks (for example, its seeds and any provider-side
  clustering of runs in time).
  - **One convention for both settings.** $A$ is rescaled by $(A - L)/(1 - L)$ and $D$ by
    $\bigl(\tfrac{T}{T - 1}D - L\bigr)/(1 - L)$ in every setting. With no losses ($L = 0$) this leaves $A$ unchanged and
    maps $D$ to $TD/(T - 1)$, the tight range. The convention is listed among the conventions to report (D2, §5).
  - **Defining $L$.** A trader's *menu* is its set of legal quote prices on the grid. A buyer and a seller form a
    *feasible pair* when some price in the buyer's menu is at or above some price in the seller's menu, as the crossing
    rule in section 3.4 requires. They need not share a price. Only feasible pairs can trade. A trade's gains are the buyer's value minus the seller's cost, whatever the price.
    $L$ (named so as not to clash with ast:0009's $m$) is the minimum, over every set of trades between feasible pairs
    in which each trader trades at most one unit, of the set's
    total gains divided by $M$. Because any partial path is such a set, $L$ bounds $E_p(t)$ at every turn, not only at
    the end. With no-loss menus a buyer's highest price is at most its value and a seller's lowest is at least
    its cost, so a
    feasible pair has value at least cost, and $L = 0$. Where menus differ between periods, $L$ is the minimum of the
    periods' values, so one rescaling serves the whole setting (method note, D2, §5).
  - **Where losses are possible,** rescale, or leave those settings out of the bound and report the intervals of
    the method note alone (D2, §1: the betting interval, with the bootstrap beside it as descriptive). The rescaling maps $A$ to $(A - L)/(1 - L)$ and $D$ to
    $\bigl(\tfrac{T}{T - 1}D - L\bigr)/(1 - L)$. State $L$ and $T$. The rescaling of $D$ divides by $T - 1$, so it needs $T \ge 2$; with $T = 1$, $D_p = 0$
    always and is not rescaled.
  - **Back-transform.** A bound $b$ found on the rescaled $[0, 1]$ scale is reported on the original scale: for $A$ as
    $L + b(1 - L)$, and for $D$ as $\tfrac{T - 1}{T}\bigl(L + b(1 - L)\bigr)$ (as the ast:0009 method entry describes for a
    variable on a known range).
- **Ties and small integers.** $\tau$ and $\kappa$ take few values. Medians move in whole turns, so report the
  empirical distribution, not only a location estimate.

## 5. Validation

Every function is validated before any project uses it (`practice/estimation-reporting.md`); a catalogue status
above `implemented` also needs the evidence files (agenticStats rule 3). The method note (D2, §3.6) adds checks to
this list:

1. **Synthetic markets with a known answer.** Generate period paths from a discrete trade-arrival process with a
   known hazard by turn, including early stopping and periods that never reach $q$. Check that each estimator
   recovers the hazard (including its structural zeros), the distribution of $\tau$ and $\kappa$, and $A$ and $D$,
   within simulation error.
2. **Cross-implementation.**
   - The discrete-time hazard, against two implementations independent of D3's own function:
     - each comparison covers the coefficients and the standard errors (model-based for the logit, sandwich for
       GEE), with tolerances stated per function;
     - if D3 is written from first principles: the logit against `statsmodels` and R's `glm`, and the GEE fit against
       `statsmodels` and R's `geepack`;
     - if D3 wraps `statsmodels`, that implementation is no longer independent: the logit is checked against R's
       `glm` and Julia's `GLM.jl`, and the GEE fit against R's `geepack` and R's `gee`;
     - in a mixed case, the rule applies fit by fit: a library that D3 wraps for a fit is never a reference for that
       fit. For example, if the logit wraps `statsmodels` and GEE is written from first principles, the logit uses R's
       `glm` and `GLM.jl`, and GEE uses `statsmodels` and `geepack`.
   - For any truly censored case, Kaplan–Meier against two implementations independent of D3's own function: R's
     `survival` and Python's `lifelines` if D3 is written from first principles or wraps `statsmodels`, or R's
     `survival` and Julia's `Survival.jl` if D3 wraps `lifelines`.
   - The hazard's cluster-bootstrap standard errors, against R's `boot` resampling runs on shared fixtures, with
     the same resample indices passed to both, so they must agree to numerical tolerance. If `boot()` does not accept
     an outside index matrix, the R side is a plain R loop over the shared indices, labelled as such rather than as
     `boot`. Because shared indices bypass each side's own resampling, a separate unit test checks that D3's index
     generator draws whole runs, never periods. That is one independent implementation, so the bootstrap is held to `unit-tested`, not `cross-implemented`. The GEE
     standard errors, a different estimator, are a sanity check, not a second implementation.
   - Agreement tolerances are stated per function.
3. **Coverage.** Simulate the run-clustered bootstrap interval for a difference in $A$ under within-run correlation of
   0, 0.2 and 0.5. Report coverage for 12, 30, 60 and 240 runs. Do the same for the hazard's logit coefficient intervals, under GEE
   and under the cluster bootstrap. The bootstrap interval checked is the one R6 reports (D2, §1 and §3.1): the
   percentile interval of the bin's hazard over every resample in which the bin has a trader at risk, so conditional
   on the bin having a trader at risk. A resample whose hazard is 0 or 1 enters at that end, so no tail is cut off;
   because the endpoints are order statistics (D2, §5), on the logit scale it is the same interval transformed, infinite at an end only where that end's quantile is 0 or 1, and how often that happens is reported.
   The conditional bootstrap standard error of D2 §3.1 serves only its comparison with the GEE standard error. With few runs (for example 12) these can undercover, and any such shortfall is
   reported as a limitation. Include designs with bins that are empty in some resamples, since the intervals from the
   remaining resamples are conditional (D2, §3.6, item 2). In each simulated replicate the bins are formed on that
   replicate's full sample, and a bin's coverage is scored against the design's true hazard over the turns that bin
   merges, weighted by the expected traders at risk at each of them (proposed). In a design whose stopping rule can
   end a period partway through a turn, stopping turns are left out of R6 and its hazard is conditional on not
   stopping during the turn (D2, §3.1); there the target is that conditional hazard, computed in the design as the
   expected events in periods that do not stop during the turn, summed over the bin's turns, divided by the expected
   traders at risk in those periods, also summed over the bin's turns, so that the change of estimand is not scored as undercoverage, and the
   start-of-turn hazard is reported beside it, the gap between the two being that change.

   **Scoring, for every coverage check in this item.**
   - Each design and run count is simulated in 1,000 replicates (proposed), and each coverage is reported with its
     Monte Carlo standard error, $\sqrt{\hat c (1 - \hat c)/n}$, where $n$ is the number of intervals scored in it:
     every replicate when intervals not reported count as misses, and only those reported for the conditional
     coverage (about 0.007 at 0.95 when $n = 1000$).
   - An interval or band undercovers when its coverage, with intervals not reported counted as misses, plus twice
     that standard error is below its nominal level (proposed). At 1,000 replicates a coverage of 0.935 is not flagged
     and 0.934 is, so shortfalls up to about 0.015 at 0.95 pass. Coverage conditional on reporting is descriptive and never clears a flag. Every flag counts
     and is reported. Because the rule runs across many cells (turns, designs, run counts and correlations; a hazard cell is one turn, scored with the interval of the bin that contains it, never a bin, and a flag that comes from intervals not reported is labelled as such),
     the number of flags is reported beside the number chance alone would give at nominal coverage (the per-cell
     chance of a flag at nominal coverage, summed over cells; an expectation only, since cells are correlated), but no
     flag is set aside as chance. The designs include the application's own run count, simulated if it is not
     one of those above, and a flag there is a limitation the application reports (D2, §3.2). For a comparison the
     run count is the pair left after runs at an unshared $P$ are dropped (D2, §2). The application runs that
     simulation itself and records it with its results (D3's script takes such counts with `--extra-runs` and pairs
     with `--extra-pairs`).
   - Overcoverage is reported, not flagged. Mean interval and band widths are reported in every design, so that an
     inflated critical value shows as width.
   - The hazard and band designs (true hazard shapes, $T$, and how many designs) are chosen in D3 and recorded with
     the results. Adopted from D3 at `53e11aaf`, after D3's results: a design grid is committed and pushed before its
     first full run and stated as final, every design run is reported, and a grid change after a smoke run, or a design
     dropped, is disclosed with its reason. For D3 (B11-A6) the evidence is agenticStats' reflogs, as its pass 1
     reports them: the grid was committed in `da35054` at 02:28:45Z and pushed at 02:28:47Z, and revised in `7b4cedb`,
     committed at 03:11:33Z and pushed at 03:11:35Z, each before its run's report; run 3 followed re-check fixes that
     changed no design; the history is recorded in `validation/coverage/wps_coverage.py`. baseAgent checked the
     commit times only. Reflogs are local and expire, so the ledger's Y10 row is the lasting record of these push
     times, as agenticStats reports them. An application's own coverage study follows the same rule. The single-setting intervals for R1 and R2, the interval for a difference in $D$, and R5's pointwise
     intervals are checked in the same designs as the difference in $A$; R5's pointwise intervals are also scored in
     every band design not already covered by the A-difference designs (in D3, the zero-SE and sparse designs; the
     base design's cells repeated the designs of the difference in $A$ and were dropped in run 2), and the difference path's pointwise intervals in
     every difference-band design (adopted from D3 at `53e11aaf`, after D3's results). The bounded-mean bound holds at
     its level for every distribution on $[0, 1]$ (ast:0009) when its run-level values are i.i.d. (runs at one $P$),
     for the mean of the runs it is given: where runs are truncated or unpublished, the bound at the designed $P$ holds
     for the mean among runs neither truncated nor unpublished, not the designed population, beside the prefix comparison that
     D2 §2 reports. That target assumes each run was truncated or left unpublished independently of the other
     runs; a selection that depends on other runs' values, such as replacing the worst run, breaks the i.i.d.
     condition. The rescaled values lie in $[0, 1]$ in exact arithmetic; in floating point they are clamped within
     $8 \cdot 2^{-52}$ (D2 §5, the $L$ row). So D3 does not simulate it, and an application may score it in its own coverage study (baseAgent's D5
     scores a two-sided form of it, at $\beta/2$ per side: `D5-PLAN.md`:134 at baseAgent `dc7ef1bf`, on baseAgent's
     `dev/main` since PR #560's merge `ca8651ad` at 2026-11-30T13:01:59Z; baseAgent's check).
   - Coverage is scored per interval: in each replicate, each interval checked (the difference in $A$ and in $D$, R1
     and R2, R5's pointwise intervals, the difference path's pointwise intervals and each bin's interval) and each band. A band covers when it contains the whole true path. The band is closed, and D3 checks containment in
     exact arithmetic or within a stated tolerance, which matters at constant turns.
   - Hazard coverage is reported by turn, never as one rate pooled over all bins, which would hide undercoverage in
     sparse late bins: at each turn, each replicate's interval for the bin that contains the turn is scored against
     that bin's target.
   - An interval or band that is not reported is reported both ways: counted as not covering, and left out, giving
     coverage conditional on reporting, with the share not reported. That covers too few usable resamples (D2, §5)
     and, for the GEE intervals, a bin whose full-sample hazard is 0 or 1 (D2, §3.1; counted in R7).
   - The simulation uses the number of resamples $B$ the application will use: D3's default, $B = 2000$ (D2, §2),
     unless the application raises it. $B$ is stated with the results.

   **The bands.** Measure, in the same way, the simultaneous coverage of the
   sup-t band for $\bar E(t)$ over all turns, including designs with constant turns, which take the exact interval (D2, §5, "Constant values"), and sparse-turn designs, in which only one or a few runs differ at a turn. There the standardized deviation is
   skewed and takes few values (with one run in $n$ differing, the number of times it is drawn is about Poisson(1)),
   so its tail can dominate the maximum and inflate the critical value; report the band's coverage and width in such designs. Measure the difference band's coverage in the same way (section 3.5;
   D2, §3.3), with the two settings' run counts unequal; the source gives no result for it, so its coverage rests on
   this check.

   **Constant, exact and betting intervals** (method note revision 14; proposed).
   - An application's own coverage study includes, besides its designs, a design calibrated to each setting's
     late-turn completion at the application's own run counts, so that nearly constant turns occur as they will in its
     data. It scores pointwise coverage by regime (constant, exact, other), as agenticStats' run 8 does. Exact means not
     constant, with fewer than 10 runs off the median; it includes the nearly constant turns.
   - An application's coverage grid includes, besides its designs, mixtures matching its own data. It tests whether
     its run values sit at one value with rare far-off runs (the case the exact-set rule fixes) or vary with rare
     far-off runs (the case it does not). It reports the share of exact sets.
   - An application's coverage study scores the betting interval in every design, beside the bootstrap. It includes a
     design with drift across launch order and one with runs ordered by their outcome, and reports betting widths
     against the bootstrap's.
4. **Edge cases.**
   - Periods with $F_p = 0$ or $F_p < 0$: $S_p$ and $\tau$ are undefined; count these periods and report their share.
   - Paths that fall because a trade lost gains: $\tau$ and $\kappa$ are first crossings; report the share of
     non-monotone paths.
   - Capped periods that end at a trade limit, possibly partway through a turn (section 3.4, the stopping turn).
   - Early stopping.
   - Periods that stop at turn 1: $D_p = 0$, under either $T$ or $T_p$. They are kept, and rescaled on the common
     range like every other period.

## 6. Deliverables and milestones

| # | Deliverable | Where |
|---|---|---|
| D1 | This plan, reviewed and audited (citation, history and term checks) | `Projects/within-period-speed/` |
| D1b | A recorded literature search on measures of within-period convergence speed and on simultaneous (sup-t) bands: terms, databases, dates, results. Done: `04-literature-search.md`, 29 November 2026; it records a source for the sup-t band [@montielolea2019] | same |
| D2 | A method note choosing the statistics and stating the conventions to report | same |
| D3 | Functions for path construction, the menu computations (feasible pairs, structural zeros, $L$ and the attainable share), $A$, $D$, $\tau$ and $\kappa$, the trade-arrival hazard, the run-clustered bootstrap with pointwise intervals, the sup-t and difference bands, and Kaplan–Meier for truly censored data, with tests; the method note (D2, §6) gives the full list | `src/agenticstats/`, `validation/` |
| D4 | Catalogue entries, one per method adopted, at status `implemented`, then `unit-tested`, and at least `cross-implemented` where section 5 checks two independent implementations (the hazard's logit and GEE fits, and Kaplan–Meier; the cluster bootstrap stays at `unit-tested`) | `methods/` |
| D5 | Application in the project that holds the data, outside agenticStats, citing the agenticStats commit | the project's repository |

## 7. Open questions for the authors

1. Which thresholds, and which error levels? The plan proposes 50%, 80% and 90%, of final gains and of maximum gains,
   and provisionally $\beta = 0.05$ for each one-sided bound and $\gamma = 0.05$ for the band (nominal simultaneous coverage
   95%). The method note (D2, §2 and §3.4) records proposed answers to questions 1 to 3, pending the authors'
   review: 50%, 80%, 90% and 95%; $\beta = \gamma = 0.05$; all $T$ turns; markets where losses are possible
   reported and flagged. Question 4 stays open.
2. Should $A$ use the full $T$ turns or $T_p$? The plan proposes $T$, so that early stopping counts as finished. If
   $T_p$ is adopted, $A$ and $D$ use $T_p$ in place of $T$ in each period, and so does $D$'s range, which then varies by period.
   But each period's range, $[(T_p - 1)L/T_p,\ (T_p - 1)/T_p]$, lies inside the
   common range $[(T - 1)L/T,\ (T - 1)/T]$, because $T_p \le T$ and $L \le 0$. So every period, including one with
   $T_p = 1$, is rescaled on the common range. The run-level mean keeps the same back-transform as under
   $T$, and $A$ and $D$ average over the same periods.
3. Should speed statistics for markets where losses are possible be reported, or only flagged?
4. Should any comparison of speed be registered as confirmatory in a future study? Here everything is descriptive.
