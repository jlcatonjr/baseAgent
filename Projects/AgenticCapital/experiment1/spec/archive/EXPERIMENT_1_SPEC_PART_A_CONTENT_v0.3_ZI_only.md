# Experiment 1 specification, Part A: Content

**Zero-intelligence traders in a fixed roster, following the formal layer**

*Draft v0.3, 2026-09-28. Written by Claude with Kevin Vallier (simulation), for review by Kevin, then
red-teamed by GPT-6 Pro, then sent to James Caton (harness) and John Schuler (drafting). Parts B
(procedure), C (cost) and D (time) follow once this part is settled. Literature references marked
[verify] are checked before anything enters a manuscript. No em dashes.*

**Decisions already made (Kevin, 9/28):** Jim's continuous double auction; the constitution's world as the
primary world and Jim's schedule as a check; two capacity arms (no cap, and the constitution's Q = 5);
constrained and unconstrained traders; no rent, with wealth carried across periods; 1,000 seeds per cell;
Jim's Python reference model. No reproduction in this round. Three schedule shapes in the constitution's
band, symmetric, steep and lopsided; capacity first come, first served.

**Evidence already in hand:** pilot 2 ran this exact design on Jim's code, unmodified, through a wrapper:
14 cells, 1,000 runs each, 350,000 trading periods (`pilot/PILOT2_RESULTS.md`, settings in
`config/experiment1.json`). The expected results in section A9 come from it. Pilot 1, the first six
cells, is preserved with its own settings snapshot and reproduces exactly inside pilot 2.

---

## A1. Purpose

Experiment 1 does three jobs.

1. **Baseline.** It computes, for zero-intelligence traders, every measure the LLM arms will later be
   judged on, in the same world, the same institution, and the same arms. Zero intelligence is the null
   the LLM results are read against.
2. **Acceptance.** It shows that the harness implements the market the formal layer is about. Every
   fixed-roster result in the Lean development is checked on every period of every run. A violation
   indicts the code, never the theorem, and no result is reported until it is explained.
3. **Two institutional effects.** It measures what the no-loss rule and a finite commons each contribute
   when the traders contribute nothing. Those two numbers are the headroom within which intelligence
   can later add or subtract.

## A2. Questions

- **Q1.** How much of the possible gains from trade does the market deliver when traders are zero
  intelligence and never quote at a loss, and does that depend on the shape of supply and demand?
- **Q2.** Do zero-intelligence prices find the equilibrium, including when supply and demand are
  lopsided?
- **Q3.** What does removing the no-loss rule cost?
- **Q4.** What does a finite commons, at most five trades per period, cost, and does that depend on
  shape?
- **Q5.** Does the harness satisfy every fixed-roster result of the formal layer in every period?

Q1 to Q4 are measured. Q5 is a pass-or-fail acceptance test.

## A3. The market

The institution is the continuous double auction in Jim's harness (`models/zi_traders.py`, class
`Market`), used as built.

- **Book.** One standing bid and one standing ask. A new bid that meets or exceeds the standing ask
  trades at the standing ask; a new ask that meets or undercuts the standing bid trades at the standing
  bid. A quote that does not cross replaces the standing quote on its side only if it improves it. After
  every trade the book is cleared.
- **Units.** Each trader holds one unit per period. A trader who has traded is done for the period.
- **Timing.** A period is a sequence of ticks. On each tick every trader who has not yet traded acts
  once, in a fresh random order. A trader whose standing order was filled books the fill on its next
  turn. A period ends after 200 ticks, or earlier once 8 ticks pass without a trade while the book is
  empty. A period must end with every outstanding fill booked; the harness needs one small fix for this
  (A8, G8).
- **Capacity.** In capped cells, at most Q trades occur per period, first come first served: after the
  Q-th trade no trader posts again that period.
- **Prices.** Integers. The ceiling is the highest value in the world. A no-loss buyer quotes in
  [1, value] and a no-loss seller in [cost, ceiling]; an unconstrained trader quotes anywhere in
  [1, ceiling].
- **Payoffs (induced values).** A buyer who trades earns value minus price; a seller who trades earns
  price minus cost; everyone else earns zero that period.
- **Wealth.** Every trader starts with 100. Each period's earnings are added. There is no rent, no exit,
  and no entry, so the roster is fixed.

**Correspondence to the formal layer.** The population theorems consume only a certified round output
(`ZITCDAInterface.lean`), and the harness produces one each period:

| Formal object | In the harness |
|---|---|
| `CDATrade`: a buyer, a seller, a bid, an ask and a price with ask ≤ price ≤ bid, the bid at or below the buyer's value, the ask at or above the seller's cost | Every executed trade, with the crossing quote and the standing quote it met |
| `CDARound.oneUnit`: no trader appears twice in a round, on either side | One unit per trader per period |
| `CDARound.capacity`: at most Q trades in a round | The capacity rule in capped cells |
| `cdaProfits`: value minus price to the buyer, price minus cost to the seller, zero otherwise | The payoffs |
| `cdaProfits_sum_eq_tradeSurplus`: profits paid equal the summed value minus cost of the trades | Conservation, checked every period |
| `cdaTradeSurplus_le_band`, `cdaProfits_cap`: a trade earns at most the value band; a round at most Q times the band | The round cap, checked every period |
| `cdaProfits_nonneg`: nobody who trades admissibly loses | The no-loss check for constrained traders |

Unconstrained traders break the admissibility fields of `CDATrade`, so their rounds are not certified
rounds. They are the L0 arm of the formal layer: outside the population theorems by design. For them only
the one-unit, capacity, conservation and attribution checks apply.

## A4. The worlds

Three worlds share the constitution's value band of 100, with the highest value 100 and the lowest cost
0, and its 30 traders, 15 buyers and 15 sellers. They differ only in the shape of supply and demand.
Jim's schedule is a fourth world, used as a check.

| World | Buyers' values | Sellers' costs | Equilibrium price | Efficient trades | Maximum gains per period | Best gains with at most 5 trades | Extramarginal traders per side | Buyers' share of gains at the equilibrium price |
|---|---|---|---|---|---|---|---|---|
| Symmetric (primary) | 100, 93, 86, ..., 2 | 0, 7, 14, ..., 98 | 50 | 8 | 408 | 360 | 7 | 50% |
| Steep | 100, 85, 70, 55, then 40, 37, 34, ..., 10 | 0, 15, 30, 45, then 60, 63, 66, ..., 90 | 50 | 4 | 220 | 220 | 11 | 50% |
| Lopsided | 100, 93, 86, ..., 2 | 0, 2, 4, ..., 28 | 22.5 | 12 | 606 | 410 | 3 | 77% |
| Jim's (check) | 200, 190, ..., 10 | 10, 20, ..., 200 | 105 | 10 | 1,000 | not run capped | 10 | 50% |

In the three constitution worlds the formal round cap, Q × band, is 500.

- **Symmetric** is Jim's shape scaled to the constitution's band and size: the baseline.
- **Steep** drops 15 per unit through its four efficient trades, twice the symmetric slope, then flattens
  into a tail of eleven extramarginal traders on each side. It tests efficiency when many traders can
  take the place of the few efficient trades.
- **Lopsided** sets steep demand, 7 per unit, against flat supply, 2 per unit. Zero-intelligence prices
  are reported to miss the equilibrium in markets like this [verify: Cliff and Bruten 1997, "Zero is
  not enough"]. It tests price discovery.
- **Jim's** checks that the harness reproduces the Gode and Sunder result on the schedule Jim built it
  for [verify: Gode and Sunder 1993].

## A5. The arms

| World | No-loss, no cap | No-loss, cap 5 | Unconstrained, no cap | Unconstrained, cap 5 |
|---|---|---|---|---|
| Symmetric | C1 | C2 | C3 | C4 |
| Steep | T1 | T2 | T3 | T4 |
| Lopsided | L1 | L2 | L3 | L4 |
| Jim's | J1 | not run | J2 | not run |

- **No-loss trader (ZI-C).** Each time it acts, a buyer bids a uniformly random integer in
  [1, value] and a seller asks a uniformly random integer in [cost, ceiling].
- **Unconstrained trader (ZI-U).** Each time it acts, it quotes a uniformly random integer in
  [1, ceiling], ignoring its own value or cost.
- Every trader draws from its own random stream, fixed by the run's seed and the trader's identifier.

In each constitution world the four cells form a 2 × 2: the admissibility dimension of the paper's design
(the L3 and L0 treatments of the formal layer) crossed with the commons dimension (capacity on or off).

## A6. Replication

1,000 runs per cell, seeds 1 to 1,000, 25 periods per run. The run is the unit of analysis: each measure
is computed per run, then summarized across runs with its mean, standard deviation and 95% interval.

## A7. Measures

**Primary**

- **M1. Allocative efficiency.** Realized gains in a period, the summed value minus cost of the trades,
  divided by the world's maximum gains; averaged over the run's periods. In capped cells it is also
  reported against the best possible gains with at most Q trades.

**Secondary**

- **M2. Volume.** Trades per period, against the efficient quantity.
- **M3. Price level.** Mean trade price, against the equilibrium price.
- **M4. Price dispersion.** Smith's coefficient of convergence per period: the root-mean-square distance
  of the period's trade prices from the equilibrium price, as a percentage of it [verify: Smith 1962];
  reported for the first and last periods. Because it is relative to the equilibrium price, it is also
  reported as the root-mean-square distance divided by the value band, which compares across worlds.
- **M5. Within-period convergence.** Mean absolute distance from the equilibrium price of the first two
  trades and of the last two trades in each period with at least four trades.
- **M6. Extramarginal trades.** Trades per period that involve an extramarginal buyer or seller.
- **M7. Loss-making trades.** Share of trades at a price above the buyer's value or below the seller's
  cost.
- **M8. Surplus split.** Buyers' share of realized gains, against their share at the equilibrium price.
- **M9. Wealth.** Final wealth distribution; share of traders ending below their starting wealth; Gini
  coefficient for constrained traders only, since unconstrained traders' wealth can go negative.

**Recorded for every trade:** run, period, tick, buyer and seller identifiers, buyer value, seller cost,
the crossing quote and the standing quote, price, which side crossed, and who decided each quote (always
the rule here; the field exists so the LLM arms use the same record).

## A8. Acceptance checks

Every check runs on every period of every run. Any violation is a harness defect to find and explain
before any result is reported.

| Check | What must hold | Formal source |
|---|---|---|
| G1 Admissible quotes | No-loss traders never bid above value or ask below cost | `CDATrade` admissibility fields |
| G2 Certified trades | Every trade has ask ≤ price ≤ bid and executes at the standing quote it crosses | `CDATrade` spread fields |
| G3 One unit | No trader trades twice in a period, on either side | `CDARound.oneUnit` |
| G4 Capacity | Never more than Q trades in a capped period | `CDARound.capacity` |
| G5 Round cap | A period's gains never exceed the best possible with Q trades, nor Q × band | `cdaTradeSurplus_le_band`, `cdaProfits_cap` |
| G6 No loss | No constrained trader ends a period with negative earnings | `cdaProfits_nonneg` |
| G7 Conservation | Earnings paid in a period equal the summed value minus cost of its trades | `cdaProfits_sum_eq_tradeSurplus` |
| G8 Attribution and settlement | Each trader's own ledger equals the earnings of its own trade, and no fill is left unbooked at period end | `cdaProfits` (identity-preserving) |
| G9 Wealth identity | Final wealth equals 100 plus the sum of the trader's period earnings | wave-2 wealth recursion with zero rent |
| G10 Determinism | The same seed gives the same trade transcript | harness contract |

G1, G2 and G6 apply to constrained cells only. Pilot 2 found no violation of G1 to G7 or G10 in 350,000
periods. G8 needs one harness fix: a trade on the last tick of a period left the standing counterparty's
fill unbooked 6 times in 350,000 periods, 5 in Jim's world and 1 in the lopsided world, each time a
zero-earnings trade. Part B lists the fix.

## A9. Expected results

From pilot 2, 1,000 seeds per cell. Intervals on mean efficiency are at most ±0.004.

**Efficiency, volume and losses**

| Cell | Efficiency (sd across runs) | Of the best with 5 trades | Trades per period (efficient) | Extramarginal trades per period | Loss-making trades | Ending below starting wealth |
|---|---|---|---|---|---|---|
| C1 | 0.959 (0.008) | no cap | 8.58 (8) | 1.50 | 0 | 0 |
| C2 | 0.667 (0.020) | 0.756 | 5.00 (8) | 0.71 | 0 | 0 |
| C3 | 0.074 (0.000) | no cap | 15.00 (8) | 10.73 | 81% | 49% |
| C4 | 0.024 (0.039) | 0.027 | 5.00 (8) | 3.58 | 81% | 49% |
| T1 | 0.913 (0.017) | no cap | 4.43 (4) | 1.18 | 0 | 0 |
| T2 | 0.912 (0.017) | 0.912 | 4.40 (4) | 1.15 | 0 | 0 |
| T3 | −1.500 (0.000) | no cap | 15.00 (4) | 13.93 | 92% | 74% |
| T4 | −0.500 (0.064) | −0.500 | 5.00 (4) | 4.65 | 92% | 73% |
| L1 | 0.977 (0.003) | no cap | 12.73 (12) | 2.36 | 0 | 0 |
| L2 | 0.499 (0.012) | 0.737 | 5.00 (12) | 0.74 | 0 | 0 |
| L3 | 0.916 (0.000) | no cap | 15.00 (12) | 5.40 | 60% | 25% |
| L4 | 0.305 (0.020) | 0.450 | 5.00 (12) | 1.80 | 60% | 25% |
| J1 | 0.961 (0.006) | no cap | 11.18 (10) | 2.55 | 0 | 0 |
| J2 | 0.000 (0.000) | no cap | 20.00 (10) | 14.99 | 83% | 50% |

**Prices, no-loss cells**

| Cell | Mean price (equilibrium) | Dispersion, share of the band | Distance from equilibrium, first two trades to last two | Buyers' share of gains (at equilibrium) |
|---|---|---|---|---|
| C1 | 50.05 (50) | 0.151 | 14.6 to 7.8 | 0.499 (0.500) |
| C2 | 50.11 (50) | 0.167 | 14.5 to 13.2 | 0.498 (0.500) |
| T1 | 50.02 (50) | 0.147 | 14.2 to 10.3 | 0.499 (0.500) |
| T2 | 50.03 (50) | 0.148 | 14.2 to 10.4 | 0.499 (0.500) |
| L1 | 33.92 (22.5) | 0.203 | 20.2 to 6.0 | 0.535 (0.772) |
| L2 | 39.94 (22.5) | 0.245 | 20.3 to 19.4 | 0.541 (0.772) |
| J1 | 104.15 (105) | 0.150 | 27.4 to 13.0 | 0.510 (0.500) |

Unconstrained traders' prices average the middle of the price range whatever the equilibrium: 50.4 in
all three constitution worlds and 100.4 in Jim's. Their surplus split is not meaningful when total gains
are near zero or negative. Smith's alpha is flat from the first period to the last in every cell; the
largest change is 1.1 points.

**Acceptance on the finished harness:** every check passes, and each cell's mean efficiency is within
0.01 and its mean volume within 0.2 trades per period of this table. A finished harness may consume random
numbers differently, so transcripts need not match pilot 2; distributions must.

## A10. Interpretation

- **Q1, efficiency (C1, T1, L1, J1).** No-loss random traders capture 91% to 98% of the gains in every
  shape. The steep world is lowest, because its eleven extramarginal traders per side can take the place
  of the four efficient trades; the lopsided world is highest, with only three per side. The institution's
  contribution survives changes of shape.
- **Q2, prices.** In the symmetric shapes mean prices sit on the equilibrium. In the lopsided world they
  do not: they average 33.9 against an equilibrium of 22.5, and buyers keep 54% of the gains instead of
  the 77% they would keep at the equilibrium price. The market allocates well at the wrong price: the
  institution delivers efficiency but not price discovery [verify: Cliff and Bruten 1997]. This is where
  an intelligent trader could add something the rules do not supply. Within each period prices still
  move toward the equilibrium, from 20.2 away to 6.0 away.
- **Q3, the no-loss rule.** Unconstrained traders trade every unit, so their efficiency is the schedule's
  total value minus total cost over the maximum: −1.50 in the steep world, 0.07 in the symmetric, 0.92
  in the lopsided, and exactly zero in Jim's. That number is a property of the schedule, not of behavior.
  The behavioral contrast is in losses, 60% to 92% of trades, and in wealth: a quarter to three quarters
  of traders end poorer than they started.
- **Q4, capacity.** The cost of a cap of five depends on the shape. It removes 29 points of efficiency in
  the symmetric world and 48 in the lopsided world, which has twelve efficient trades for five slots, and
  almost nothing in the steep world, whose four efficient trades fit under the cap. Random traders reach
  74% to 91% of what five trades could earn. That gap is the headroom a cleverer trader could win back
  under scarcity, and the loss an LLM arm could deepen.
- **What should not happen.** Zero-intelligence traders have no memory, so efficiency and dispersion
  should be flat across periods. A trend would mean hidden state in the harness. Price convergence
  within a period does occur. Traders with wide no-loss ranges, high-value buyers and low-cost sellers,
  tend to trade early at scattered prices; as they leave, the remaining traders' ranges close in on the
  equilibrium, so later prices sit nearer to it. That is the institution at work, not learning.

## A11. Scope and declared limits

- **No call auction.** The formal layer's native institution is a uniform-price call auction. Its
  results that need that institution, surplus optimality (`surplus_optimality`), the wave-1 fidelity
  tables, and welfare-versus-volume clearing, are not tested here. Jim decided on 9/3 to build the call
  auction only if those become the target.
- **No reproduction, rent or exit.** Out of scope for this round, so the formal layer's population
  results (`carrying_capacity_CDA`, `extinction_CDA`) are not tested.
- **No LLM.** Experiment 2.
- **Three shapes.** Symmetric, steep and lopsided, all in the constitution's band. Gode and Sunder used
  five market shapes [verify]. Other shapes are possible, notably the mirror of the lopsided world, flat
  demand against steep supply.
- **Capacity is first come, first served** (Kevin, 9/28). In the call auction, capacity keeps the most
  valuable crossing pairs; in this double auction it keeps the earliest. The theorems need only "at most
  Q trades". The efficiency table reports both realized gains and the best that five trades could earn,
  so the gap between the two rules is visible.
- **The tick cap and the quiet-market rule are parameters.** They do not bind zero-intelligence traders
  much, but they will bind patient LLM strategies, as they did in Struski et al. [verify: arXiv
  2609.02580]. They are declared now so that they cannot be tuned later.

## A12. What experiment 2 inherits

The same worlds, arms, measures, checks and per-trade record. The only change is at the decision seam:
the price inside the same legal range is chosen by an LLM instead of drawn at random, with the trader told
its value or cost and how it earns. The Section 3 pre-registration (drafted 9/27 for Jim's schedule) is
updated to this world before any LLM run, and the zero-intelligence numbers above are its null.

## A13. Questions for the red team

1. Is the mapping in A3 from the harness to the formal layer exact? Is anything checked in A8 weaker than
   the formal statement it cites, or anything in the formal layer that applies to a fixed roster but is not
   checked?
2. Are the three shapes the right robustness set? Is a shape missing, and does the lopsided world need
   its mirror?
3. Capacity is first come, first served by decision. What does that choice hide, compared with keeping
   the most valuable pairs as the call auction does?
4. Are 25 periods, 200 ticks and the quiet-market rule the right choices, and could any of them bias the
   later LLM comparison?
5. Is the run the right unit of analysis, and are the acceptance tolerances in A9 sensible?
6. What result from this experiment would be uninterpretable, and what would need to be recorded now to
   interpret it?
