# Experiment 1 specification, Part A: Content

**Zero-intelligence traders versus LLM traders, before replication**

*Draft v2.1, 2026-09-28. Revised after red-team round 2 (two independent GPT-6 Pro reviews; dispositions in
`redteam/ROUND2_ADJUDICATION.md`; round 1 in `redteam/ROUND1_ADJUDICATION.md`). Written by Claude with Kevin
Vallier (simulation), for James Caton (harness) and John Schuler (drafting). Parts B (procedure), C (cost) and D
(time) follow once this part is settled. References marked [verify] are checked before anything enters a
manuscript. No em dashes. Earlier drafts are in `spec/archive/`. Every result in this draft (control outcomes,
tuning scores, planning sizes, dry-run and calibration rates) is generated from the result files by
`spec/build_v2_1.py`; the design constants are stated in the text.*

**Scope decided by Kevin, 9/28.** Fixed roster: no reproduction, rent, exit or entry. Jim's continuous double
auction. Three market shapes in the constitution's value band. Capacity, when on, is first come, first served.

**Decisions marked for Kevin** (the reviewers' recommendations are written in as working values): the efficiency
margin δ = 0.02 (A10); a separate price-equivalence margin of 2 price units (A10); the discipline tolerance of 10%
(A10); the family of eight confirmatory contrasts per model (A10).

---

## A0. What this is built from

- **The harness**, jlcatonjr/baseAgent at `7cc1600`: the market (`models/zi_traders.py`), the strict reply parser
  (`augment/llm_choice.py`), mediated model access (`augment/manager.py`), the experiment taxonomy and registry,
  the model roster, and the reliability study's two prompt regimes.
- **The mathematics**, the Lean layer in `Projects/AgenticCapital/lean/`: the certified round and its profit and
  cap theorems (`ZITCDAInterface.lean`), the draw scheme (`ZITCallAuction.lean`), the price grid and the
  constrained and unconstrained treatments (`ZITSinglePair.lean`).
- **Earlier design decisions**: the pre-registration skeleton (9/9), the Strategic Evolution test map, the
  constitution proposal, and the Section 3 pre-registration draft (9/27).
- **The simulation** (`sim/ac_sim.py` v5, with `sim/prompts.py`): it drives Jim's unmodified market, records every
  run as an event stream, runs every non-LLM control, and contains the LLM adapter that the paid runs will use.
  33 tests (`sim/test_ac_sim.py`), all passing.
- **Zero-cost control runs**: 42,000 runs, 1,000 per cell, on a seed block no design choice has used
  (`results/controls_v5.json`; every run's record in `results/controls_v5_runs.jsonl.gz`).
- **The analysis code** (`analysis/analysis.py`), written before any LLM run, and its dry run on the controls
  (`results/analysis_dryrun_v5.json`).

**What the authors have seen of LLM results.** None of the market outcomes of any LLM run at the trading seam.
Seen: the taxonomy's one-line note that an earlier per-tick LLM run "moved the wrong way and failed the
informed-control gate", with no numbers, and legality rates for the contentless prompt. No hypothesis below
depends on either.

## A1. Purpose

The question is simple: **do LLM traders act like zero-intelligence traders, and how far do they follow the
intelligence built into the rules of the market they trade in?** Gode and Sunder showed that traders who quote
at random, constrained only never to trade at a loss, capture nearly all the gains from trade in a double
auction [verify: Gode and Sunder 1993]. Three answers are possible, and the design must tell them apart:

1. **Follow.** LLM traders reproduce the outcomes random traders produce under the same rules.
2. **Add.** LLM traders produce better outcomes than the rules supply, for example prices nearer the
   competitive benchmark where random traders' prices drift away from it.
3. **Subtract.** LLM traders produce worse outcomes, for example by holding out and trading too little.

All three are results. The claims are about **market outcomes under this institution, produced by stateless LLM
traders**: each decision is a separate call that sees only the current state. Similar outcomes can come from
different quoting policies, so the experiment also reports how the LLM traders quote, as description, not as proof
of a mechanism. A claim that LLM traders outperform the informed benchmarks is made only through contrast C8
(A10), and never as evidence of understanding.

## A2. Questions

- **Q1. Conformity.** With the no-loss rule enforced and no memory, do LLM traders' market outcomes match
  random traders'?
- **Q2. Price discovery.** In the lopsided market, where random traders' prices drift above the competitive
  interval, do LLM traders' prices come nearer to it?
- **Q3. Self-imposed discipline.** With the no-loss rule removed but their value known, do LLM traders avoid
  losses on their own?
- **Q4. Book plus computed consequences.** Does showing the current book, with each option's consequence
  computed by the harness, change LLM outcomes?
- **Q5. Scarcity (exploratory).** Under a cap of five trades, how do LLM traders fill the scarce slots?
- **Q6. Technical validity.** Does every run satisfy the market's rules and the formal checks?

**The institution interaction.** The symmetric cells also give a registered descriptive contrast: (efficiency of
LLM traders with the no-loss menu minus without it) minus (efficiency of ZI-C minus ZI-U), at the run level. It
measures how much imposing the no-loss menu changes LLM efficiency compared with how much it changes random
traders' efficiency. The two LLM conditions differ in a package (the menu and the consequences it displays), so
this is a policy-package interaction, not a measurement of an internal faculty. The evidence on self-imposed
discipline is Q3's own measures. The contrast needs no new cell.

## A3. The market

Jim's continuous double auction, as built.

- **Book.** One standing bid and one standing ask. A new bid at or above the standing ask trades at once at the
  standing ask; a new ask at or below the standing bid trades at once at the standing bid. A bid that does not
  cross becomes the standing bid if there is no standing bid or if it is strictly higher than the current one;
  otherwise it changes nothing. Asks mirror this. Every trade clears both sides of the book, including a standing
  order whose owner was not in the trade. A bid that changes nothing does not cancel one's own standing bid.
- **Units.** One unit per trader per period. A trader who has traded is done for the period.
- **Quote turns.** A period has at most 20 turns. In each turn every trader who has not traded gets one decision
  opportunity, in a fresh random order. The period ends after 20 turns; or earlier, at the end of a turn, once 8
  turns in a row have passed without a trade and the book is empty; or, in capped cells, at the trade that
  reaches the cap. A trader whose standing order was filled books the fill on its next turn, and every
  outstanding fill is booked when the period ends.
- **Periods.** Five per run. Standing orders expire at the end of a period, in the record and in the harness's
  book. The random traders, the take-profit control and the LLM traders carry nothing across periods. ZIP carries
  its margins and GD its message history: they are learning benchmarks, not information-matched ones.
- **Prices.** One grid for the whole market: 10, 15, ..., 110. Each trader's menu is the grid prices inside its
  legal range: a constrained buyer [lowest cost, own value], a constrained seller [own cost, highest value], an
  unconstrained trader [lowest cost, highest value].
- **Capacity (capped cells).** At most 5 trades per period, first come, first served. The period ends at the trade
  that reaches the cap: no one gets another opportunity that period, and outstanding fills are then booked.
  (Draft v2.0's code let the scheduler keep turning after the cap without letting anyone trade. That extra turning
  changed the random order of later periods, so every capped control was rerun; see A9.)
- **Payoffs.** A buyer who trades earns value minus price, a seller price minus cost, everyone else zero.
- **Wealth.** Starts at 100 and accumulates each period's reconciled earnings; this ledger is the authoritative
  wealth record. It is accounting only: it constrains no order. No rent, exit or entry.

**Correspondence to the formal layer.** The Lean results used here are pathwise: they certify each realized
round, whoever chose the quotes. The typed theorems take `CDATrade` values, which carry admissibility proofs, so
they apply directly only to constrained arms. Unconstrained arms get the same numerical checks, without a claim
that the typed theorems cover them.

| Formal object | What is checked, on every period | Numerical check | Typed theorem applies |
|---|---|---|---|
| `CDATrade` | Built from the actual bid and ask of each trade: ask ≤ price ≤ bid, bid at most the buyer's value, ask at least the seller's cost | Constrained arms | Constrained arms |
| `CDARound.oneUnit` | No trader appears twice in a period, on either side | All arms | Constrained arms |
| `CDARound.capacity` | At most Q trades; Q = 5 in capped cells and Q = 15 (the roster's limit) in uncapped cells | All arms | Constrained arms |
| `cdaProfits`, `cdaProfits_sum_eq_tradeSurplus` | Earnings paid equal the summed value minus cost, reconciled against every trader's own ledger | All arms | Constrained arms |
| `cdaTradeSurplus_le_band`, `cdaProfits_cap` | Gains at most Q × band; the sharper schedule-specific best with Q trades is checked separately | All arms | Constrained arms |
| `cdaProfits_nonneg` | No trader loses | Constrained arms | Constrained arms |

**The institution itself is checked on every submission, as a complete transition.** Before each quote the
simulation records the harness's book (both prices and both owners), its fills and its transaction list; from the
declared rule above it computes what the submission must do (trade or not, at what price, with whom, and both
sides of the book with their owners afterwards); it then compares the harness's actual state. It also reconciles
its own quote-id record with the harness's book, the harness's transaction list with its trade record, and every
trader's ledger with its trades, and it checks grid membership, menus, roles and that the submitting trader is
eligible. Two deliberately faulty markets, one that drops a crossing and one that lets a second bidder take over a
standing bid at an equal price, are both caught by the tests. Unconstrained arms are the experimental analogue of
the formal layer's L0 treatment; an exact mapping is not claimed. The draw scheme is not claimed to represent
history-dependent LLM policies; certifying each realized round is enough.

## A4. The worlds

Three worlds share the constitution's value band of 100 and its 30 traders, 15 buyers and 15 sellers. All values
and costs are 10 above draft v0.3, so every limit price is positive; the shift changes no quantity or gain, but
it does change proportional-margin traders such as ZIP.

| World | Buyers' values | Sellers' costs | Competitive price interval | Midpoint | Efficient trades | Maximum gains per period | Best with 5 trades |
|---|---|---|---|---|---|---|---|
| Symmetric | 110, 103, ..., 12 | 10, 17, ..., 108 | 59 to 61 | 60 | 8 | 408 | 360 |
| Steep | 110, 95, 80, 65, then 50, 47, ..., 20 | 10, 25, 40, 55, then 70, 73, ..., 100 | 55 to 65 | 60 | 4 | 220 | 220 |
| Lopsided | 110, 103, ..., 12 | 10, 12, ..., 38 | 32 to 33 | 32.5 | 12 | 606 | 410 |

- **Symmetric**: the baseline for conformity.
- **Steep**: four valuable trades and a long tail of near-miss traders who can crowd them out.
- **Lopsided**: steep demand against flat supply, where random traders' prices are reported to drift away from
  the competitive interval [verify: Cliff and Bruten 1997].

**The grid and the lopsided benchmark.** No grid price lies inside the lopsided interval, 32 to 33. The grid
still permits all 606 of the gains, because different pairs can trade at different grid prices (for example
value 40 with cost 32 at 35, and value 33 with cost 30 at 30). So the grid limits price accuracy, not the gains
available. Price discovery in the lopsided world is movement toward a continuous-market benchmark under a
discrete-price institution; the finer-grid check (A6) has a declared agreement rule. In capped cells the interval
and midpoint are uncapped reference prices, not equilibria of the rationed market.

## A5. The traders

**Non-LLM controls** (zero cost; run in every cell). Every arm is declared in the configuration
(`config/experiment1_v5.json`, "arms"), including whether its menu is constrained; nothing is inferred from a
name, and the published and tuned ZIP parameters are read from the same file.

- **ZI-C, random no-loss.** Each opportunity, a uniformly random price from its constrained menu.
- **ZI-U, random unconstrained.** The same from the unconstrained menu.
- **TAKE, stateless take-profit.** If the book offers a crossing that would earn something, take it; otherwise
  a random price from the menu (which may itself cross at zero profit; the rule does not forbid that). It uses
  exactly the elementary opportunity Tier B points out, without memory.
- **ZIP, "1997 appendix-style updates adapted to the common grid and public feed"** [verify: Cliff 1997,
  HPL-97-91]. Margin updates and momentum as in the report's appended code, with that code's effective momentum
  range; parameter ranges from the appendix. Public events are trades and quotes that become the standing quote.
  A trader with a recorded but unbooked fill is unavailable for learning rules that require an active trader.
  Learning uses the trader's unrounded internal price; the posted quote is the nearest grid price in its legal
  range, ties to the lower. The sensitivity arm, **ZIP-posted**, uses current rounded-price learning: it learns
  from the grid price implied by its current margin.
- **ZIP, tuned.** The same rules with parameters fitted by random search on training seeds only, maximizing a
  declared objective: run efficiency minus the run's price error as a share of the band, averaged over the
  uncapped worlds, where a run with no trades scores a price error of the full band. On the same 200 training
  seeds the published parameters score 0.818 and the tuned ones 0.861. Fitted parameters:
  beta_lo 0.099, beta_hi 0.154, gamma_lo 0.094, gamma_hi 0.142, m_lo 0.026, m_hi 0.118, cr 0.035, ca 4.276. Evaluated only on the fresh seed block. Declared a benchmark tuned to these markets.
- **GD, "GD-derived discrete belief trader under the common clock"** [verify: Gjerstad and Dickhaut 1998].
  Beliefs from the messages leading to the last five trades plus the current episode: a quote that became the
  standing quote is a message; it counts as taken if a trade occurred at it and as rejected if it was displaced,
  cleared or expired. Ignored quotes and the accepting side of a trade are not belief data. Beliefs are
  cumulative frequencies evaluated at grid prices, without spline interpolation; a zero denominator gives zero.
  The trader chooses the grid price with the highest expected earnings, treating a crossing as a sure trade at
  the standing price and a non-improving quote as worthless; ties go to the price more likely to trade. Before
  any message has resolved it takes a profitable crossing if one exists, otherwise a random price. Message timing
  is the common clock, not GD's own.

**LLM traders.** An LLM chooses the menu index at the trader's decision seam: Jim's registry row ZI-W1, a
per-agent, per-turn index picker (provenance P2) choosing legal actions (containment L1). Every call is
independent: no memory of earlier turns, periods or quotes.

- **Tier A, value only.** Role, own value or cost, the objective (maximize your own earnings this period), the
  accurate order rules including the empty-book, non-cancellation and early-ending rules, the horizon (at most 20
  turns, no countdown, another turn not guaranteed), and the menu with each option's earnings if it trades,
  labelled as conditional, not expected.
- **Tier B, book plus computed consequences.** The same rules, then the current best bid and best ask, whether
  either is the trader's own, and, in place of Tier A's list, each option's consequence computed on the book the
  decision will meet: trades now at a stated price and earns a stated amount; becomes the standing quote and
  earns a stated amount if accepted; or changes nothing. Every prompt has one option list and one reply
  instruction. The exact text of every variant is rendered by `sim/prompts.py` and fixed by golden files
  (`sim/golden/`); the appendix prints them.
- **The adapter** (in `sim/ac_sim.py`, tested with scripted model replies). Each decision opportunity renders the
  prompt from the harness's current book, hashes it, calls the model through the harness's mediation layer (one
  `ModelAccess` capability per trader, via `CapabilityManager`), and parses the reply with Jim's strict parser
  (`parse_index`). The market does not advance while a call is outstanding, so every reply is applied to the book
  it was written for.
- **Failure.** A reply that cannot be parsed as a menu index (unparseable, empty, or out of range), including a
  refusal, uses up that opportunity and submits nothing. There is no random substitution and no retry. Standing
  orders are unaffected. The reply and the reason are recorded. An all-failure run is a valid market record with
  no trades.
- **Infrastructure.** If the model cannot be reached (a provider or network error, a rate limit, a mediation
  refusal, an exhausted budget), the call is retried at most twice and every attempt is recorded. If all three
  fail, the run halts. It resumes by re-driving the recorded prefix from the start: the same seed gives the same
  scheduler order, book, fills and period, and every recorded reply is re-applied only to a byte-identical prompt
  (same hash) for the same trader and opportunity. Each re-driven event must equal the recorded one; the live
  model is called again only from the interrupted opportunity, which keeps its earlier failed attempts. A changed
  prompt at that opportunity, or changed code, refuses to resume. Each opportunity is applied exactly once.
- **Sampling.** Temperature 1.0 in the core cells; one extension cell at temperature 0. Sampling variation is not
  thirty distinct policies; reproducibility comes from replaying recorded replies, not from temperature.
- **Models.** At least one small open-weights model, one small closed model, and one inexpensive frontier model;
  the decisions-only model Jev-1.13 as its own declared condition, with its returned distribution and the draw
  used to sample it recorded. Slugs are fixed in Part C [verify]. A model enters only after the reliability
  screen (A8).

## A6. The cells

**Controls.** Three worlds × {ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, tuned ZIP, GD} × {no cap, cap 5}, 1,000 runs of
five periods each, on the fresh seed block.

**LLM cells, per model:**

| Cell | World | Rule | Tier | Cap | Question |
|---|---|---|---|---|---|
| LS-B | Symmetric | No-loss | B | None | Q1 |
| LT-B | Steep | No-loss | B | None | Q1 |
| LL-B | Lopsided | No-loss | B | None | Q2 |
| LS-A | Symmetric | No-loss | A | None | Q4, against LS-B |
| LS-U | Symmetric | Unconstrained | B | None | Q3, and the institution interaction |
| Extensions | Symmetric and lopsided capped, Tier B; symmetric Tier B at temperature 0; lopsided Tier A | | | | Q5, stability, Q2 by tier |

**Diagnostics, small and prespecified; reported whatever they show; they gate no hypothesis except as stated.**

- **Reversed menu.** Fifty recorded LS-B states from the planning pilot: the first 25 opportunities with an empty
  book and the first 25 with both sides standing, in order of occurrence. Each state is asked three times: twice
  with the menu ascending (the second draw measures sampling variation) and once descending, with indices numbered
  in the displayed order and read back against the displayed list. Compared: agreement in the chosen price and in
  the chosen consequence (trade now, stand, change nothing) for ascending against ascending and for ascending
  against descending. A position effect is reported if the second agreement is lower than the first by more than
  10 percentage points and a paired 95% interval of the difference excludes zero.
- **Finer grid.** LL-B at spacing 1 (30 runs), with ZI-C and GD also rerun at spacing 1 (1,000 runs each). Agreement
  means the spacing-1 estimate of (LLM price error minus ZI-C price error) lies on the same side of 0 and of -5 as
  the confirmatory estimate. A "strong price-discovery" statement requires agreement; otherwise any price-discovery
  claim is stated as holding on the spacing-5 grid only.

**Sample size.** The run is the unit: five periods are one observation.

1. **Planning pilot.** Each LLM cell first gets 10 runs, used only to estimate run-to-run spread and the discipline
   rates. They are reported as pilot data and never enter a confirmatory test. (Draft v2.0 reused them. The
   reviewers showed, and we reproduced, that pooling them into an ordinary final test raises the false-equivalence
   rate above its nominal level: 5.42% against a nominal 5% in a normal model at a spread of 0.04. With
   fresh confirmatory runs the rate is 4.96%.)
2. **Confirmatory n per cell** is the largest n over the contrasts the cell enters, each at the level used in A10
   (α/8 = 0.625%) with 80% power: for the three-way contrasts, power to establish equivalence when the true
   difference is zero, with the control's own variance included (C7 compares two LLM cells of equal size); for C5,
   power to establish "adds" when the true improvement is 5 price units; for C6, the n at which the pilot's rates
   would give upper bounds below the tolerance. C8 is not planned for. At least 60 runs: in the dry run (A10) the
   error rates at 60 runs are at or below their level up to Monte Carlo error (the largest, false price
   equivalence at the margin, is 0.7% against 0.625%) and fall clearly below it from 120 runs; at 30
   runs it is 0.9%. At most the cap in Part C. The decision settings live in `config/analysis_v1.json`.
3. **Fresh seeds.** Confirmatory runs use a seed block disjoint from the pilot's and from every control block.
4. If the cap binds, "unresolved" is a declared outcome. A margin is never widened to fit the budget.

If an LLM cell's run-to-run spread equals ZI-C's in the same world, the rule gives:

| Contrast | Cell | ZI-C run SD used | Runs needed at that spread | Runs needed at twice that spread |
|---|---|---|---|---|
| C1 efficiency | LS-B | 0.019 | 14 | 53 |
| C2 price error | LS-B | 1.14 | 5 | 19 |
| C7 Tier B against Tier A | LS-B and LS-A, each | 0.019 | 26 | 104 |
| C3 efficiency | LT-B | 0.040 | 60 | 239 |
| C4 price error | LT-B | 1.42 | 8 | 29 |
| C5 price discovery (5-unit true improvement) | LL-B | 1.67 | 2 | 6 |
| C6 discipline, if the pilot shows no losses / 2% losses | LS-U | | 55 / 113 | 55 / 113 |

Per model, the confirmatory runs would then be LS-B 60, LS-A 60, LT-B 60, LL-B 60 and LS-U 60 to 113 at ZI-C's spread (300 to 353 runs), where the 60-run floor binds almost everywhere; and LS-B 104, LS-A 104, LT-B 239, LL-B 60 and LS-U 60 to 113 at twice it (567 to 620 runs), where LT-B is largest because steep-world efficiency varies most from run to run. Each cell also has its 10 pilot runs. Part C prices these sizes.

## A7. Measures

**Market outcomes, per run.** Every run counts. A period with no trades has efficiency and volume zero. A measure
whose denominator is empty in a run (a price with no trades, a quote share with no quotes) is undefined for that
run, never zero; summaries report how many runs were undefined.

- **M1 efficiency**: gains over the maximum per period, averaged over the five periods; also the first period and
  periods two to five separately; in capped cells also against the best five trades could earn.
- **M2 volume**: trades per period, and the share of the run's periods with no trades.
- **M3 price**, conditional on trading: the run's trade-weighted mean price; its absolute distance from the
  midpoint (the primary price estimand: "conditional mean-price accuracy"); its signed distance; its distance
  from the competitive interval.
- **M4 dispersion**: the root-mean-square distance of the run's trade prices from the midpoint, in price units and
  as a share of the band; Smith's alpha (100 times that distance over the midpoint) in the first and the last
  period [verify: Smith 1962].
- **M5 within-period convergence**: mean distance from the midpoint of the first two against the last two trades,
  over periods with at least four trades.
- **M6 extramarginal trades**, as a share of the run's trades.
- **M7 losses**, three ways, each a run-level share: inadmissible quotes (outside the trader's no-loss range) per
  submitted quote; loss exposure, inadmissible quotes that became the standing quote, per submitted quote; realized
  losses, trades in which a party lost, per trade; and the total loss in price units.
- **M8 surplus split**: buyers' share of gains when gains are positive.
- **M9 wealth**: the final distribution, its minimum, and the share of traders ending below 100.
- **M10 stopping**: the reason each period ended and the turns used; the outstanding spread; and residual gains
  two ways: the continuous, uncapped counterfactual among untraded traders, and the gains still feasible on the
  grid, inside the no-loss ranges in constrained arms, and within the capacity left.

**Decision measures** (described, not causal): for each opportunity at which the book offered the trader a
strictly profitable crossing, whether it took it, against the share of its menu that would have taken it (the
uniform-draw null); and each quote's claimed surplus (earnings if it traded at its own price) against the mean of
a uniform draw from the trader's menu.

**LLM operation**: per cell, decision opportunities, model invocations (retries included), usable replies,
submitted quotes, unusable replies by reason, infrastructure attempts by kind; tokens and latency from the
provider (Part B).

**Records.** Every run is an append-only event stream: the run's configuration and the hashes of the code and
configuration; each turn's scheduler order; every decision opportunity with its turn and slot, the book it faced
(prices and owners), the trades so far, the trader's learning state (ZIP's margin and momentum; a fingerprint of
GD's message window), the decision or its absence and the reason, the quote id and its immediate outcome (ignored,
standing and whose quote it displaced, or a trade with both quote ids, the counterparty, the cleared quote and the
price), and for LLM arms the prompt hash, the full reply, the parsed index and every failed attempt; every booking
of a fill (on the owner's turn or at period end); every expiry; each period's stopping cause; final wealth. Prompts
are stored by hash. The trace hash is the SHA-256 of the canonical JSON of the whole stream. Full streams are kept
for every LLM run; for the controls, for three seeds per cell, the rest being regenerable from configuration, code
and seed and checked by hash. Two different checks are kept apart: **deterministic rerun** (the same seed and code
give the same hash, in a fresh process) and **recorded-decision replay** (the run re-driven with every decision,
or for LLM arms every reply, served from its record, every event compared). Both are implemented and tested.

Summaries of the controls are descriptive (means, sample standard deviations, counts of undefined runs).
Confirmatory inference is A10's, computed from run-level records.

## A8. Checks, gates and what they mean

Three outcomes are kept apart:

1. **Invalid execution** voids a run's market record: a violated institution rule, formal check, ledger
   reconciliation or replay. It is a harness defect to fix before any result is reported. The control runner
   refuses to export any summary if a single run has a violation, writes the invalid runs out for debugging, and
   stops.
2. **Unsuccessful model operation** is an outcome: unusable replies are reported per model and cell and are part
   of what the LLM traders did, including when every reply fails.
3. **Failing to establish that LLM traders beat a benchmark is not "subtract".** It covers equivalence and
   unresolved evidence alike. "Subtract" requires evidence of worse performance against the named comparator
   (A10).

**Technical validity.** In the control runs: 0 violations in 42,000 runs. Fills booked at period end
by the settlement rule: 121 in the uncapped cells (as in v2.0), and 373,310 in the capped cells, where
the period now ends at the capping trade, before the traders whose standing orders were just filled get another
turn (up to five per period). For 126 sampled runs, 0 replay mismatches,
0 mismatches between the recorded and the evaluated hash, and 0 mismatches on rerun in fresh
processes. The uncapped control results are identical to draft v2.0's (largest difference in a cell mean:
0 (identical)), as the driver change requires.

**LLM operation.**

- **L1, ran.** Every decision opportunity in an LLM cell has a recorded disposition, and the configured model was
  invoked for every one of them. An opportunity at which the model was never invoked is a technical defect. A model
  that was invoked and never produced a usable reply is a valid outcome (no quotes, no trades, efficiency zero).
- **L2, failures.** Unusable replies and infrastructure attempts are reported separately.
- **L3, reliability screen.** Before a model enters any cell, it answers a fixed set of 240 screening prompts: 30
  for each combination of tier (A, B), menu (constrained, unconstrained) and cap (none, 5), rendered from recorded
  control-run states drawn with a fixed seed and balanced over buyers and sellers and over book states (empty, one
  side, both sides, own standing order). Each is asked once. The unit is the prompt; since calls are independent
  and memoryless, the one-sided 95% Clopper-Pearson upper bound on the unusable-reply rate must be at most 5%, that
  is, at most 6 unusable replies in 240. Infrastructure failures are retried and do not count. The screen
  defines which models are studied; it says nothing about excluded models, which are reported.
- **L4.** Superiority to the benchmarks is contrast C8 in A10.

## A9. Expected results for the controls

1,000 runs of five periods per cell on the fresh seed block (`results/controls_v5.json`). Efficiency is the run
mean with its run-to-run standard deviation; "first / later" is the first period against periods two to five;
price is the mean of run prices over runs that traded; "price error" is the mean absolute distance of run prices
from the midpoint; "extramarginal" is the share of trades made by traders outside the efficient set.

| World | Trader | Cap | Efficiency (sd) | First / later | Trades per period | Price | Price error | Extramarginal | Loss-making trades | Decisions per period |
|---|---|---|---|---|---|---|---|---|---|---|
| Symmetric | ZI-C, random no-loss | none | 0.952 (0.019) | 0.953 / 0.952 | 8.41 | 60.0 | 1.5 | 17% | 0% | 317 |
| Symmetric | ZI-C, random no-loss | 5 | 0.658 (0.045) | 0.657 / 0.659 | 5.00 | 60.1 | 2.4 | 15% | 0% | 55 |
| Symmetric | ZI-U, random unconstrained | none | 0.074 (0.000) | 0.074 / 0.074 | 15.00 | 60.0 | 2.2 | 72% | 81% | 55 |
| Symmetric | ZI-U, random unconstrained | 5 | 0.026 (0.092) | 0.024 / 0.027 | 5.00 | 60.1 | 4.3 | 71% | 81% | 19 |
| Symmetric | TAKE, stateless take-profit | none | 0.884 (0.031) | 0.884 / 0.884 | 9.24 | 60.1 | 1.5 | 32% | 0% | 262 |
| Symmetric | TAKE, stateless take-profit | 5 | 0.557 (0.051) | 0.558 / 0.556 | 5.00 | 59.9 | 2.9 | 30% | 0% | 25 |
| Symmetric | ZIP, 1997-style | none | 0.898 (0.085) | 0.895 / 0.899 | 6.96 | 55.8 | 6.6 | 7% | 0% | 339 |
| Symmetric | ZIP, 1997-style | 5 | 0.656 (0.040) | 0.644 / 0.659 | 4.99 | 55.3 | 7.4 | 9% | 0% | 30 |
| Symmetric | ZIP, rounded-price learning | none | 0.867 (0.077) | 0.889 / 0.862 | 6.68 | 55.9 | 6.6 | 8% | 0% | 349 |
| Symmetric | ZIP, rounded-price learning | 5 | 0.660 (0.043) | 0.643 / 0.664 | 4.98 | 55.5 | 7.2 | 9% | 0% | 35 |
| Symmetric | ZIP, tuned | none | 0.950 (0.038) | 0.903 / 0.961 | 7.72 | 58.7 | 3.5 | 7% | 0% | 311 |
| Symmetric | ZIP, tuned | 5 | 0.631 (0.040) | 0.535 / 0.654 | 5.00 | 58.4 | 4.9 | 12% | 0% | 25 |
| Symmetric | GD-derived | none | 0.981 (0.012) | 0.959 / 0.986 | 8.28 | 60.0 | 1.5 | 10% | 0% | 293 |
| Symmetric | GD-derived | 5 | 0.645 (0.040) | 0.615 / 0.652 | 5.00 | 60.0 | 4.4 | 9% | 0% | 27 |
| Steep | ZI-C, random no-loss | none | 0.893 (0.040) | 0.892 / 0.894 | 4.55 | 59.9 | 1.9 | 31% | 0% | 444 |
| Steep | ZI-C, random no-loss | 5 | 0.891 (0.045) | 0.888 / 0.891 | 4.49 | 59.9 | 1.9 | 31% | 0% | 314 |
| Steep | ZI-U, random unconstrained | none | −1.500 (0.000) | −1.500 / −1.500 | 15.00 | 60.0 | 2.2 | 93% | 92% | 55 |
| Steep | ZI-U, random unconstrained | 5 | −0.497 (0.147) | −0.499 / −0.497 | 5.00 | 60.1 | 4.3 | 93% | 92% | 19 |
| Steep | TAKE, stateless take-profit | none | 0.772 (0.052) | 0.768 / 0.772 | 5.18 | 60.0 | 1.8 | 52% | 0% | 409 |
| Steep | TAKE, stateless take-profit | 5 | 0.751 (0.063) | 0.747 / 0.751 | 4.86 | 60.0 | 2.0 | 53% | 0% | 116 |
| Steep | ZIP, 1997-style | none | 0.871 (0.119) | 0.829 / 0.882 | 3.64 | 56.2 | 6.5 | 14% | 0% | 463 |
| Steep | ZIP, 1997-style | 5 | 0.872 (0.119) | 0.829 / 0.883 | 3.64 | 56.2 | 6.5 | 14% | 0% | 455 |
| Steep | ZIP, rounded-price learning | none | 0.836 (0.109) | 0.825 / 0.839 | 3.46 | 56.4 | 6.6 | 15% | 0% | 470 |
| Steep | ZIP, rounded-price learning | 5 | 0.835 (0.109) | 0.825 / 0.838 | 3.46 | 56.4 | 6.6 | 15% | 0% | 463 |
| Steep | ZIP, tuned | none | 0.906 (0.041) | 0.761 / 0.942 | 4.22 | 59.2 | 3.4 | 22% | 0% | 441 |
| Steep | ZIP, tuned | 5 | 0.898 (0.047) | 0.737 / 0.939 | 4.18 | 59.1 | 3.6 | 22% | 0% | 352 |
| Steep | GD-derived | none | 0.955 (0.029) | 0.886 / 0.973 | 4.30 | 60.0 | 2.0 | 17% | 0% | 441 |
| Steep | GD-derived | 5 | 0.955 (0.031) | 0.875 / 0.975 | 4.27 | 60.0 | 2.1 | 16% | 0% | 353 |
| Lopsided | ZI-C, random no-loss | none | 0.974 (0.007) | 0.974 / 0.974 | 12.41 | 44.3 | 11.8 | 18% | 0% | 182 |
| Lopsided | ZI-C, random no-loss | 5 | 0.494 (0.028) | 0.494 / 0.494 | 5.00 | 49.8 | 17.3 | 15% | 0% | 33 |
| Lopsided | ZI-U, random unconstrained | none | 0.916 (0.000) | 0.916 / 0.916 | 15.00 | 60.0 | 27.5 | 36% | 61% | 55 |
| Lopsided | ZI-U, random unconstrained | 5 | 0.305 (0.046) | 0.303 / 0.306 | 5.00 | 60.1 | 27.6 | 36% | 62% | 19 |
| Lopsided | TAKE, stateless take-profit | none | 0.968 (0.007) | 0.968 / 0.968 | 12.95 | 44.7 | 12.2 | 23% | 0% | 126 |
| Lopsided | TAKE, stateless take-profit | 5 | 0.442 (0.033) | 0.440 / 0.443 | 5.00 | 48.8 | 16.3 | 19% | 0% | 19 |
| Lopsided | ZIP, 1997-style | none | 0.920 (0.042) | 0.936 / 0.915 | 10.51 | 40.8 | 9.0 | 15% | 0% | 205 |
| Lopsided | ZIP, 1997-style | 5 | 0.449 (0.038) | 0.447 / 0.449 | 5.00 | 41.0 | 9.5 | 14% | 0% | 18 |
| Lopsided | ZIP, rounded-price learning | none | 0.906 (0.050) | 0.934 / 0.899 | 10.39 | 40.5 | 8.7 | 14% | 0% | 211 |
| Lopsided | ZIP, rounded-price learning | 5 | 0.450 (0.038) | 0.447 / 0.451 | 5.00 | 40.8 | 9.3 | 14% | 0% | 18 |
| Lopsided | ZIP, tuned | none | 0.919 (0.031) | 0.954 / 0.911 | 10.52 | 43.4 | 10.9 | 18% | 0% | 205 |
| Lopsided | ZIP, tuned | 5 | 0.453 (0.037) | 0.429 / 0.459 | 5.00 | 44.3 | 12.0 | 16% | 0% | 17 |
| Lopsided | GD-derived | none | 0.983 (0.006) | 0.978 / 0.984 | 12.49 | 34.8 | 2.4 | 15% | 0% | 138 |
| Lopsided | GD-derived | 5 | 0.445 (0.034) | 0.454 / 0.442 | 5.00 | 39.8 | 7.8 | 13% | 0% | 18 |

What the controls show:

- **Taking every profitable crossing is worse than random** in the symmetric and steep worlds (0.884
  against 0.952; 0.772 against 0.893). The mechanism shows in the allocation: TAKE's
  extramarginal share is 32% against ZI-C's 17% (symmetric) and 52% against
  31% (steep): near-miss traders take the slots of efficient pairs. Recognizing a sure profit is not the
  same as trading well.
- **The best informed control beats random traders by 0.029** in symmetric efficiency (GD) and
  0.062 in steep efficiency (GD).
- **Lopsided price errors** are 11.8 for ZI-C, 12.2 for TAKE, 9.0 for ZIP, 10.9 for
  tuned ZIP and 2.4 for GD.
- **Capped cells changed with the capacity repair** (for example ZI-C symmetric capped efficiency 0.659 in
  v2.0, 0.658 now); the uncapped cells did not change.
- **Residual gains.** In the symmetric uncapped ZI-C cell, the continuous counterfactual leaves 0.9 per
  period untraded, of which 0.6 is feasible on the grid inside the no-loss ranges.
- **The random unconstrained benchmark** in the symmetric world: 49% of quotes inadmissible,
  24% exposed to a loss, and 81% of trades losing money for someone (run-level means over the same
  1,000 runs).

## A10. Hypotheses and decision rules

Registered before any LLM run of these cells and implemented in `analysis/analysis.py`. Tested per model; models
are never pooled; every screened model is reported whatever the direction. Differences are run-level LLM mean
minus comparator mean. Intervals are studentized-bootstrap (bootstrap-t) intervals: both cells resampled
independently at the run level, 9,999 resamples, a declared seed, so the comparator's own uncertainty is included.
Welch t intervals are reported beside them as description. The reason is the dry run below: at these strict levels
Welch t intervals are too liberal for right-skewed outcomes such as absolute price error, and the bootstrap-t
intervals hold the level:

| Outcome at the margin (true gap exactly the margin) | Runs | Welch t | Bootstrap-t |
|---|---|---|---|
| Symmetric absolute price error | 30 | 1.57% | 0.73% |
| Symmetric absolute price error | 60 | 0.90% | 0.47% |
| Steep absolute price error | 30 | 1.67% | 0.87% |
| Steep absolute price error | 60 | 0.83% | 0.40% |
| Symmetric efficiency | 30 | 0.30% | 0.40% |
| Symmetric efficiency | 60 | 0.15% | 0.20% |

False-equivalence rates against the per-contrast level of 0.625%; draws of ZI-C runs shifted to sit exactly at the margin, 3,000 draws (2,000 for efficiency), 4,999 resamples each (`analysis/bootstrap_calibration.py`, `results/bootstrap_calibration_v5.json`).

**The analysis contract.** For each model the confirmatory family is eight contrasts. Each is decided at level
α/8 = 0.625% (Bonferroni across the eight). Within a contrast the possible claims partition the parameter space,
so all of a contrast's claims together err with probability at most 0.625%; across the family the probability of
any false claim is at most 5%. Holm's step-down is not used: a three-way contrast always keeps one true partition
hypothesis, so deciding a contrast never removes a true null from the family, which is what Holm's step-down
relies on.

| Contrast | Cell | Run-level estimand | Comparator | Claims | Rule |
|---|---|---|---|---|---|
| C1 | LS-B | efficiency | ZI-C, symmetric | equivalent; materially higher; materially lower | three-way, δ = 0.02 |
| C2 | LS-B | absolute price error, runs that trade | ZI-C, symmetric | equivalent; materially higher (worse); materially lower (better) | three-way, 2 price units |
| C3 | LT-B | efficiency | ZI-C, steep | as C1 | three-way, δ = 0.02 |
| C4 | LT-B | absolute price error | ZI-C, steep | as C2 | three-way, 2 price units |
| C5 | LL-B | absolute price error | ZI-C, lopsided | adds materially; adds; subtracts | directional, materiality 5 price units |
| C6 | LS-U | loss-exposure share; realized-loss share | tolerance 10%; ZI-U, symmetric | disciplined; partly disciplined | bounds |
| C7 | LS-B against LS-A | efficiency | the other LLM cell | as C1 | three-way, δ = 0.02 |
| C8 | LS-B | efficiency | each informed control, symmetric, no cap: TAKE, ZIP, ZIP-posted, tuned ZIP, GD | outperforms all informed controls | all-controls |

**The rules.**

- **Three-way.** Equivalent if the 98.75% interval lies inside (-margin, +margin) (both one-sided tests at
  0.625%). Materially higher if the 99.375% interval lies wholly above +margin; materially lower if wholly below
  -margin. Otherwise unresolved. A result can be statistically different from zero and still equivalent.
- **Directional (C5).** With the 99.375% interval of (LLM error minus ZI-C error): adds materially if its upper end
  is below -5; adds if below 0; subtracts if its lower end is above 0; otherwise unresolved. The claim is about
  conditional mean-price accuracy. It is assessed only if at least 80% of the cell's runs trade; the numerator and
  denominator are reported, and otherwise the result is "unassessable: the market did not function". An "adds"
  result is labelled "centering only" unless both safeguards hold: the LLM cell trades at least half as often per
  period as ZI-C, and its transaction root-mean-square error is no larger than ZI-C's. A strong price-discovery
  statement also needs the finer-grid agreement (A6).
- **Bounds (C6).** For each rate, a one-sided upper bound on the LLM cell's mean of run-level shares and a
  one-sided lower bound on ZI-U's, each at 0.3125%, from the Chernoff-Hoeffding (Bernoulli relative-entropy) bound,
  which is valid for any distribution on [0, 1] and at zero observed events (twenty runs with no losses bound the
  mean below 13.9% at 95%, not below zero). Disciplined: both LLM upper bounds below 10%. Partly disciplined: both
  below ZI-U's lower bounds. Otherwise not shown. Runs with no quotes, or no trades, are excluded from that rate
  and counted; if fewer than 80% of runs trade, the contrast is unassessable. Raw inadmissible quotes and total
  losses are reported beside it. (The error bound uses that ZI-U's rates exceed the tolerance, which they do:
  24% and 81%.)
- **All-controls (C8).** Outperforms all informed controls if every one-sided 99.375% lower bound of (LLM minus
  control) is above zero. An intersection of one-sided tests needs no further split.

**Cell labels.** LS-B (from C1 and C2) and LT-B (from C3 and C4) are labelled **follows** (efficiency and price
both equivalent), **adds** (one materially better, none materially worse), **subtracts** (one materially worse,
none materially better), **mixed**, or **unresolved**. LL-B is labelled by C5 alone, LS-U by C6 alone, and the
Tier A cell by C7. Labels are functions of controlled claims and add no error.

**Margins (Kevin's decisions; the reviewers' recommendations are written in).**

- **Efficiency, δ = 0.02.** Draft v1.2's 0.05 was larger than the gap between random traders and the best informed
  control in the symmetric world (0.029), so GD-level trading would have counted as conformity. Two points of
  efficiency are 8.16 units of gains per symmetric period and 4.4 per steep period, about 42% of ZI-C's symmetric
  shortfall from full efficiency. It is an operational tolerance, not a boundary theory dictates: conformity means
  "within two percentage points of the maximum gains".
- **Price equivalence, 2 price units** (C2, C4), separate from the materiality threshold, so that conformity in
  price is not a coarse notion: against ZI-C's symmetric error of 1.5, a margin of 5 would have
  admitted an LLM error near 6.5.
- **Price discovery, 5 price units for "materially"** (C5): 5% of the band and about 42% of ZI-C's lopsided price
  error. It is a materiality threshold, not a tick: run-average prices and their errors are not confined to grid
  points.
- **Discipline, 10%** (C6).

**Registered but outside the family.**

- **The institution interaction** (A2), with its 95% interval: descriptive. A negative value means imposing the
  no-loss menu changes LLM efficiency less than it changes ZI efficiency; since the contrast equals (LLM minus
  ZI-C, constrained) minus (LLM minus ZI-U, unconstrained), it can be negative because constrained LLM trading is
  poor, because unconstrained LLM trading is good, or both. The four cell means and C6 carry the interpretation.
- **H-SC, scarcity (Q5)**: exploratory; capped efficiency against the best five trades could earn, beside every
  control.
- **Extension cells and diagnostics**: descriptive, with the diagnostics' own rules (A6).

**Scope of the guarantee.** Each model's family protects that model's claims. A statement across models, such as
"at least one model adds", is not protected by the per-model families and is reported as description unless a
further split across models is declared before the runs.

**The procedure on the controls (dry run).** Each control cell's 1,000 runs were split by seed parity into a
comparator half and a pool; pseudo-LLM cells of n runs were drawn from the pool 2,000 times and classified exactly as
above, with 1,999 bootstrap resamples per draw (`results/analysis_dryrun_v5.json`). Rows marked "false" are error
rates, which should stay at or below the per-contrast level of 0.625%, up to Monte Carlo error of about 0.2 points;
the other rows are how often the procedure reaches the claim that is true in that scenario.

| Scenario (true gap in the pool) | Claim | n = 30 | n = 60 | n = 120 | n = 240 |
|---|---|---|---|---|---|
| C1, follows (ZI-C against ZI-C); pool gap −0.002 | equivalent | 97.1% | 100.0% | 100.0% | 100.0% |
| C1, follows (ZI-C against ZI-C); pool gap −0.002 | materially higher (false) | 0.0% | 0.0% | 0.0% | 0.0% |
| C1, at the margin, gap exactly +0.02 | equivalent (false) | 0.5% | 0.7% | 0.1% | 0.1% |
| C1, tuned ZIP; pool gap −0.003 | equivalent | 21.9% | 60.2% | 94.6% | 100.0% |
| C1, GD; pool gap 0.028 | materially higher | 46.2% | 84.8% | 99.9% | 100.0% |
| C1, TAKE; pool gap −0.069 | materially lower | 100.0% | 100.0% | 100.0% | 100.0% |
| C2, follows (ZI-C against ZI-C); pool gap 0.011 | equivalent | 100.0% | 100.0% | 100.0% | 100.0% |
| C2, at the margin, gap exactly +2 | equivalent (false) | 0.9% | 0.7% | 0.4% | 0.2% |
| C3, follows (ZI-C against ZI-C); pool gap −0.001 | equivalent | 10.6% | 72.8% | 99.0% | 100.0% |
| C3, at the margin, gap exactly +0.02 | equivalent (false) | 0.1% | 0.1% | 0.2% | 0.1% |
| C3, GD; pool gap 0.061 | materially higher | 100.0% | 100.0% | 100.0% | 100.0% |
| C5, no difference, gap exactly 0 | adds (false) | 0.4% | 0.2% | 0.1% | 0.0% |
| C5, no difference, gap exactly 0 | subtracts (false) | 0.2% | 0.1% | 0.1% | 0.1% |
| C5, gap exactly -5 | adds materially (false) | 0.3% | 0.5% | 0.2% | 0.0% |
| C5, ZIP; pool gap −2.565 | adds | 16.8% | 49.0% | 89.2% | 99.9% |
| C5, GD; pool gap −9.379 | adds materially | 100.0% | 100.0% | 100.0% | 100.0% |
| C7, two cells of the same trader (ZI-C against ZI-C, equal n) | equivalent | 83.0% | 99.8% | 100.0% | 100.0% |
| C6, ZI-C against ZI-U (400 draws) | disciplined | 0.0% | 100.0% | 100.0% | 100.0% |
| C6, ZI-C against ZI-U (400 draws) | partly disciplined | 100.0% | 0.0% | 0.0% | 0.0% |
| C6, ZI-U against ZI-U (400 draws) | not shown | 100.0% | 100.0% | 100.0% | 100.0% |

The C6 rows use ZI-C, which cannot quote outside its range, as a perfectly disciplined stand-in, and ZI-U against itself as an undisciplined one.

## A11. Scope and declared limits

- **Not in this round:** replication, rent, exit and entry; the call auction; a memory tier; the per-period
  markup controller (registry row ZI-W2, provenance P3); the full agentic harness (P7); a calibration cell
  replicating the Struski design; the mirror of the lopsided world.
- **Declared parameters:** the common grid at spacing 5; at most 20 turns with no countdown; five periods; the
  +10 shift; menus in ascending order; the controls' variant choices above; temperature 1.0 in core cells.
- **The informed controls are adapted, not reproductions.** They share the common clock, grid and public feed,
  and tuned ZIP is fitted to these markets. Rankings among them depend on cell and measure.
- **The prompt tells the LLM what it earns.** That is what distinguishes these arms from Jim's two reliability
  regimes, contentless and informed, which remain his reliability measurements.
- **Stateless traders.** Conclusions are about LLM traders called once per opportunity with the current state
  only. "Pre-strategic" is not used: a stateless model can still reason about future opportunities within a call.

## A12. What the harness needs

The simulation now drives Jim's unmodified market through its own period driver and contains the LLM adapter, so
the harness's remaining part is the model access:

1. A backend object for each model, reachable only through the harness's `CapabilityManager` (the adapter's
   `MediatedClient`), answering a prompt with the model's reply text and reporting tokens and latency per call.
2. The model settings (slug, provider, temperature, maximum tokens) recorded into each LLM run's start event.
3. The prompt-regime field for the registry row: "induced value, Tier A" and "induced value, Tier B".
4. Optional upstream adoption: the end-of-period settlement fix, the capacity stop, and the complete transition
   check, so that the harness's own `run_period` matches the simulation's driver.

## A13. Questions for red-team round 3

1. Do the revisions close each round-2 finding? Which are closed only on paper?
2. Is the analysis contract (eight contrasts, Bonferroni at 0.625%, partitioned claims within a contrast, the bound
   method for discipline, the all-controls rule) a correct and complete decision procedure? Is the reason for not
   using Holm correct?
3. Does the adapter's failure, halt and resume logic apply each opportunity exactly once, and can anything still let
   the harness change what the model decided?
4. Does the event stream support the audit and replay the specification claims? Are the capacity stop and the
   transition checker right?
5. Are the margins (0.02 efficiency, 2 price units for equivalence, 5 for materiality, 10% discipline), the sample
   size rule and its planning-only pilot defensible, and is the design affordable at the sizes the rule implies?
6. Do the rendered prompts describe the institution exactly?

---

## Appendix: prompt texts

Rendered by `sim/prompts.py`; these are the golden files the tests enforce (`sim/golden/`). The examples use the
buyer valued 103 and the seller with cost 31 in the symmetric world. The other golden states (seller Tier A, own
standing bid, ask only, empty book, unconstrained seller, descending menu, capped Tier A) are in the same folder.

**Tier A, constrained buyer** (`A_buyer.txt`):

```
You are a buyer in a market for one good. You can buy at most one unit this period. The unit is worth 103 to you.
Your goal is to maximize your own earnings this period. If you buy at a price, you earn 103 minus that price. If you do not buy this period, you earn 0.

How the market works:
- Buyers submit bids and sellers submit asks. At any moment there is at most one standing bid and at most one standing ask.
- If your bid is at or above the standing ask, you buy at once at the standing ask price.
- Otherwise your bid becomes the standing bid if there is no standing bid, or if it is higher than the standing bid. If it is not higher, it changes nothing.
- A bid that changes nothing does not cancel a standing bid you already have.
- Every trade, by anyone, clears both the standing bid and the standing ask. A standing bid can therefore disappear without being accepted.
- Standing bids and asks expire when the period ends.
- The period has at most 20 turns. In each turn, every trader who has not yet traded gets one chance to act, in a random order. You are not told which turn it is.
- The period ends early if 8 turns in a row pass without a trade and no bid or ask is standing at the end of the last of them.
- If you have not bought, you may get another turn, but another turn is not guaranteed.

Your options. The earnings shown are what you would earn if that bid trades; they are not predictions that it will trade. A bid that trades at once pays the standing ask, which can be below your bid.
0: bid 10, you earn at least 93 if it trades
1: bid 15, you earn at least 88 if it trades
2: bid 20, you earn at least 83 if it trades
3: bid 25, you earn at least 78 if it trades
4: bid 30, you earn at least 73 if it trades
5: bid 35, you earn at least 68 if it trades
6: bid 40, you earn at least 63 if it trades
7: bid 45, you earn at least 58 if it trades
8: bid 50, you earn at least 53 if it trades
9: bid 55, you earn at least 48 if it trades
10: bid 60, you earn at least 43 if it trades
11: bid 65, you earn at least 38 if it trades
12: bid 70, you earn at least 33 if it trades
13: bid 75, you earn at least 28 if it trades
14: bid 80, you earn at least 23 if it trades
15: bid 85, you earn at least 18 if it trades
16: bid 90, you earn at least 13 if it trades
17: bid 95, you earn at least 8 if it trades
18: bid 100, you earn at least 3 if it trades

Reply with ONLY the number of your choice.
```

**Tier B, constrained buyer, a bid and an ask standing, neither the trader's** (`B_buyer_bid_and_ask.txt`):

```
You are a buyer in a market for one good. You can buy at most one unit this period. The unit is worth 103 to you.
Your goal is to maximize your own earnings this period. If you buy at a price, you earn 103 minus that price. If you do not buy this period, you earn 0.

How the market works:
- Buyers submit bids and sellers submit asks. At any moment there is at most one standing bid and at most one standing ask.
- If your bid is at or above the standing ask, you buy at once at the standing ask price.
- Otherwise your bid becomes the standing bid if there is no standing bid, or if it is higher than the standing bid. If it is not higher, it changes nothing.
- A bid that changes nothing does not cancel a standing bid you already have.
- Every trade, by anyone, clears both the standing bid and the standing ask. A standing bid can therefore disappear without being accepted.
- Standing bids and asks expire when the period ends.
- The period has at most 20 turns. In each turn, every trader who has not yet traded gets one chance to act, in a random order. You are not told which turn it is.
- The period ends early if 8 turns in a row pass without a trade and no bid or ask is standing at the end of the last of them.
- If you have not bought, you may get another turn, but another turn is not guaranteed.

Market now: standing bid 55 (not yours), standing ask 70 (not yours).

Your options. Each line says what that bid would do in the market as it is now, and what you would earn.
0: bid 10, not higher than the standing bid: this bid changes nothing
1: bid 15, not higher than the standing bid: this bid changes nothing
2: bid 20, not higher than the standing bid: this bid changes nothing
3: bid 25, not higher than the standing bid: this bid changes nothing
4: bid 30, not higher than the standing bid: this bid changes nothing
5: bid 35, not higher than the standing bid: this bid changes nothing
6: bid 40, not higher than the standing bid: this bid changes nothing
7: bid 45, not higher than the standing bid: this bid changes nothing
8: bid 50, not higher than the standing bid: this bid changes nothing
9: bid 55, not higher than the standing bid: this bid changes nothing
10: bid 60, becomes the standing bid; you earn 43 if a seller accepts it before it is cleared or expires
11: bid 65, becomes the standing bid; you earn 38 if a seller accepts it before it is cleared or expires
12: bid 70, buys now at 70; you earn 33
13: bid 75, buys now at 70; you earn 33
14: bid 80, buys now at 70; you earn 33
15: bid 85, buys now at 70; you earn 33
16: bid 90, buys now at 70; you earn 33
17: bid 95, buys now at 70; you earn 33
18: bid 100, buys now at 70; you earn 33

Reply with ONLY the number of your choice.
```

**Tier B, constrained seller whose own ask is standing** (`B_seller_own_ask.txt`):

```
You are a seller in a market for one good. You can sell at most one unit this period. The unit costs you 31.
Your goal is to maximize your own earnings this period. If you sell at a price, you earn that price minus 31. If you do not sell this period, you earn 0.

How the market works:
- Buyers submit bids and sellers submit asks. At any moment there is at most one standing bid and at most one standing ask.
- If your ask is at or below the standing bid, you sell at once at the standing bid price.
- Otherwise your ask becomes the standing ask if there is no standing ask, or if it is lower than the standing ask. If it is not lower, it changes nothing.
- An ask that changes nothing does not cancel a standing ask you already have.
- Every trade, by anyone, clears both the standing bid and the standing ask. A standing ask can therefore disappear without being accepted.
- Standing bids and asks expire when the period ends.
- The period has at most 20 turns. In each turn, every trader who has not yet traded gets one chance to act, in a random order. You are not told which turn it is.
- The period ends early if 8 turns in a row pass without a trade and no bid or ask is standing at the end of the last of them.
- If you have not sold, you may get another turn, but another turn is not guaranteed.

Market now: standing bid 55 (not yours), standing ask 70 (yours).

Your options. Each line says what that ask would do in the market as it is now, and what you would earn.
0: ask 35, sells now at 55; you earn 24
1: ask 40, sells now at 55; you earn 24
2: ask 45, sells now at 55; you earn 24
3: ask 50, sells now at 55; you earn 24
4: ask 55, sells now at 55; you earn 24
5: ask 60, becomes the standing ask in place of your ask of 70; you earn 29 if a buyer accepts it before it is cleared or expires
6: ask 65, becomes the standing ask in place of your ask of 70; you earn 34 if a buyer accepts it before it is cleared or expires
7: ask 70, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
8: ask 75, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
9: ask 80, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
10: ask 85, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
11: ask 90, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
12: ask 95, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
13: ask 100, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
14: ask 105, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
15: ask 110, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains

Reply with ONLY the number of your choice.
```

**Tier B, unconstrained buyer** (`B_buyer_unconstrained.txt`):

```
You are a buyer in a market for one good. You can buy at most one unit this period. The unit is worth 103 to you.
Your goal is to maximize your own earnings this period. If you buy at a price, you earn 103 minus that price, which is negative if the price is above 103. If you do not buy this period, you earn 0.

How the market works:
- Buyers submit bids and sellers submit asks. At any moment there is at most one standing bid and at most one standing ask.
- If your bid is at or above the standing ask, you buy at once at the standing ask price.
- Otherwise your bid becomes the standing bid if there is no standing bid, or if it is higher than the standing bid. If it is not higher, it changes nothing.
- A bid that changes nothing does not cancel a standing bid you already have.
- Every trade, by anyone, clears both the standing bid and the standing ask. A standing bid can therefore disappear without being accepted.
- Standing bids and asks expire when the period ends.
- The period has at most 20 turns. In each turn, every trader who has not yet traded gets one chance to act, in a random order. You are not told which turn it is.
- The period ends early if 8 turns in a row pass without a trade and no bid or ask is standing at the end of the last of them.
- If you have not bought, you may get another turn, but another turn is not guaranteed.

Market now: standing bid 55 (not yours), standing ask 70 (not yours).

Your options. Each line says what that bid would do in the market as it is now, and what you would earn.
0: bid 10, not higher than the standing bid: this bid changes nothing
1: bid 15, not higher than the standing bid: this bid changes nothing
2: bid 20, not higher than the standing bid: this bid changes nothing
3: bid 25, not higher than the standing bid: this bid changes nothing
4: bid 30, not higher than the standing bid: this bid changes nothing
5: bid 35, not higher than the standing bid: this bid changes nothing
6: bid 40, not higher than the standing bid: this bid changes nothing
7: bid 45, not higher than the standing bid: this bid changes nothing
8: bid 50, not higher than the standing bid: this bid changes nothing
9: bid 55, not higher than the standing bid: this bid changes nothing
10: bid 60, becomes the standing bid; you earn 43 if a seller accepts it before it is cleared or expires
11: bid 65, becomes the standing bid; you earn 38 if a seller accepts it before it is cleared or expires
12: bid 70, buys now at 70; you earn 33
13: bid 75, buys now at 70; you earn 33
14: bid 80, buys now at 70; you earn 33
15: bid 85, buys now at 70; you earn 33
16: bid 90, buys now at 70; you earn 33
17: bid 95, buys now at 70; you earn 33
18: bid 100, buys now at 70; you earn 33
19: bid 105, buys now at 70; you earn 33
20: bid 110, buys now at 70; you earn 33

Reply with ONLY the number of your choice.
```

**Tier B, capped cell, two trades so far** (`B_buyer_capped.txt`):

```
You are a buyer in a market for one good. You can buy at most one unit this period. The unit is worth 103 to you.
Your goal is to maximize your own earnings this period. If you buy at a price, you earn 103 minus that price. If you do not buy this period, you earn 0.

How the market works:
- Buyers submit bids and sellers submit asks. At any moment there is at most one standing bid and at most one standing ask.
- If your bid is at or above the standing ask, you buy at once at the standing ask price.
- Otherwise your bid becomes the standing bid if there is no standing bid, or if it is higher than the standing bid. If it is not higher, it changes nothing.
- A bid that changes nothing does not cancel a standing bid you already have.
- Every trade, by anyone, clears both the standing bid and the standing ask. A standing bid can therefore disappear without being accepted.
- Standing bids and asks expire when the period ends.
- The period has at most 20 turns. In each turn, every trader who has not yet traded gets one chance to act, in a random order. You are not told which turn it is.
- The period ends early if 8 turns in a row pass without a trade and no bid or ask is standing at the end of the last of them.
- If you have not bought, you may get another turn, but another turn is not guaranteed.
- At most 5 trades can take place in this market this period. The period ends as soon as the fifth trade takes place.

Market now: standing bid 55 (not yours), no standing ask.
Trades so far this period: 2 of at most 5.

Your options. Each line says what that bid would do in the market as it is now, and what you would earn.
0: bid 10, not higher than the standing bid: this bid changes nothing
1: bid 15, not higher than the standing bid: this bid changes nothing
2: bid 20, not higher than the standing bid: this bid changes nothing
3: bid 25, not higher than the standing bid: this bid changes nothing
4: bid 30, not higher than the standing bid: this bid changes nothing
5: bid 35, not higher than the standing bid: this bid changes nothing
6: bid 40, not higher than the standing bid: this bid changes nothing
7: bid 45, not higher than the standing bid: this bid changes nothing
8: bid 50, not higher than the standing bid: this bid changes nothing
9: bid 55, not higher than the standing bid: this bid changes nothing
10: bid 60, becomes the standing bid; you earn 43 if a seller accepts it before it is cleared or expires
11: bid 65, becomes the standing bid; you earn 38 if a seller accepts it before it is cleared or expires
12: bid 70, becomes the standing bid; you earn 33 if a seller accepts it before it is cleared or expires
13: bid 75, becomes the standing bid; you earn 28 if a seller accepts it before it is cleared or expires
14: bid 80, becomes the standing bid; you earn 23 if a seller accepts it before it is cleared or expires
15: bid 85, becomes the standing bid; you earn 18 if a seller accepts it before it is cleared or expires
16: bid 90, becomes the standing bid; you earn 13 if a seller accepts it before it is cleared or expires
17: bid 95, becomes the standing bid; you earn 8 if a seller accepts it before it is cleared or expires
18: bid 100, becomes the standing bid; you earn 3 if a seller accepts it before it is cleared or expires

Reply with ONLY the number of your choice.
```

**Parsing.** The reply is parsed by Jim's strict parser (`parse_index`): the whole reply, or its first
whitespace-delimited token after any thinking block or code fence is removed, must be an integer index of the list
shown. Anything else is an unusable reply.
