# Experiment 1 specification, Part A: Content

**Zero-intelligence traders versus LLM traders, before replication**

*Draft v2.0, 2026-09-28. Revised after red-team round 1 (two independent GPT-6 Pro reviews; dispositions in
`redteam/ROUND1_ADJUDICATION.md`). Written by Claude with Kevin Vallier (simulation), for James Caton (harness)
and John Schuler (drafting). Parts B (procedure), C (cost) and D (time) follow once this part is settled.
References marked [verify] are checked before anything enters a manuscript. No em dashes. Earlier drafts are in
`spec/archive/`.*

**Scope decided by Kevin, 9/28.** Fixed roster: no reproduction, rent, exit or entry. Jim's continuous double
auction. Three market shapes in the constitution's value band. Capacity, when on, is first come, first served.

---

## A0. What this is built from

- **The harness**, jlcatonjr/baseAgent at `7cc1600`: the market (`models/zi_traders.py`), the decision protocol
  (`augment/llm_choice.py`), mediated model access (`augment/manager.py`), the validity helpers
  (`augment/validity.py`), the experiment taxonomy and registry, the model roster, and the reliability study's
  two prompt regimes.
- **The mathematics**, the Lean layer in `Projects/AgenticCapital/lean/`: the certified round and its profit and
  cap theorems (`ZITCDAInterface.lean`), the draw scheme (`ZITCallAuction.lean`), the price grid and the
  constrained and unconstrained treatments (`ZITSinglePair.lean`).
- **Earlier design decisions**: the pre-registration skeleton (9/9), the Strategic Evolution test map, the
  constitution proposal, and the Section 3 pre-registration draft (9/27).
- **Zero-cost control runs** on one instrumented simulation (`sim/ac_sim.py`) that drives Jim's unmodified market
  and records every quote and trade: 1,000 runs per cell on a seed block no design choice has used
  (`results/controls_v4.json`).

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

All three are results. The claims are about **market outcomes under this institution**. Similar outcomes can
come from different quoting policies, so the experiment also reports how the LLM traders quote, as description,
not as proof of a mechanism. Beating the non-LLM benchmarks is reported as "outperforms the preregistered
benchmarks", never as evidence of understanding.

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

**The institution interaction.** The existing symmetric cells also answer the paper's framing question
directly: does the no-loss rule change LLM traders' outcomes as much as it changes random traders'? The
registered contrast is (efficiency of LLM with the rule minus without) minus (efficiency of ZI-C minus ZI-U),
at the run level. It needs no new cell.

## A3. The market

Jim's continuous double auction, as built.

- **Book.** One standing bid and one standing ask. A new bid at or above the standing ask trades at once at the
  standing ask; a new ask at or below the standing bid trades at once at the standing bid. A bid that does not
  cross becomes the standing bid only if it is strictly higher than the current one; otherwise it changes
  nothing. Asks mirror this. Every trade clears both sides of the book, including a standing order whose owner
  was not in the trade. A new lower bid does not cancel one's own higher standing bid.
- **Units.** One unit per trader per period. A trader who has traded is done for the period.
- **Quote turns.** A period has at most 20 turns. On each turn every trader who has not traded gets one
  decision opportunity, in a fresh random order. The period ends after 20 turns, or earlier after 8 turns
  without a trade while the book is empty, or when a capped market reaches its cap. A trader whose standing
  order was filled books the fill on its next turn, and every outstanding fill is booked when the period ends.
- **Periods.** Five per run. Standing orders expire at the end of a period. The random traders, the take-profit
  control and the LLM traders carry nothing across periods. ZIP carries its margins and GD its message history:
  they are learning benchmarks, not information-matched ones.
- **Prices.** One grid for the whole market: 10, 15, ..., 110. Each trader's menu is the grid prices inside its
  legal range: a constrained buyer [lowest cost, own value], a constrained seller [own cost, highest value], an
  unconstrained trader [lowest cost, highest value].
- **Capacity (capped cells).** At most 5 trades per period, first come, first served. After the fifth trade no
  trader submits again that period.
- **Payoffs.** A buyer who trades earns value minus price, a seller price minus cost, everyone else zero.
- **Wealth.** Starts at 100 and accumulates earnings. It is an accounting record only: it constrains no order.
  No rent, exit or entry.

**Correspondence to the formal layer.** The Lean results used here are pathwise: they certify each realized
round, whoever chose the quotes.

| Formal object | What is checked, on every period | Applies to |
|---|---|---|
| `CDATrade` | Built from the actual bid and ask of each trade: ask ≤ price ≤ bid, bid at most the buyer's value, ask at least the seller's cost | Constrained arms only |
| `CDARound.oneUnit` | No trader appears twice in a period, on either side | All arms |
| `CDARound.capacity` | At most Q trades; Q = 5 in capped cells and Q = 15 (the roster's limit) in uncapped cells | All arms |
| `cdaProfits`, `cdaProfits_sum_eq_tradeSurplus` | Earnings paid equal the summed value minus cost, reconciled against every trader's own ledger and wealth | All arms |
| `cdaTradeSurplus_le_band`, `cdaProfits_cap` | Gains at most Q × band; the sharper schedule-specific best with Q trades is checked separately | All arms |
| `cdaProfits_nonneg` | No trader loses | Constrained arms only |

The certificate does not itself encode the institution, so these are checked separately on every quote and
trade: execution at the standing price; a crossing condition; strict improvement for a quote to stand; the book
cleared after every trade; grid membership; buyers bid and sellers ask. Unconstrained arms are the formal layer's
L0 treatment: outside the certified-round results by design, with admissibility measured rather than enforced.
The draw scheme is not claimed to represent history-dependent LLM policies; certifying each realized round is
enough.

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
discrete-price institution, and a finer-grid check (A6) precedes any strong price-discovery claim. In capped
cells the interval and midpoint are uncapped reference prices, not equilibria of the rationed market.

## A5. The traders

**Non-LLM controls** (zero cost; run in every cell):

- **ZI-C, random no-loss.** Each opportunity, a uniformly random price from its constrained menu.
- **ZI-U, random unconstrained.** The same from the unconstrained menu.
- **TAKE, stateless take-profit.** If the book offers a crossing that would earn something, take it; otherwise
  a random price from the menu. It uses exactly the elementary opportunity Tier B points out, without memory.
- **ZIP, "1997 appendix-style updates adapted to the common grid and public feed"** [verify: Cliff 1997,
  HPL-97-91]. Margin updates and momentum as in the report's appended code, with that code's effective momentum
  range; parameter ranges from the appendix. Public events are trades and quotes that become the standing quote.
  A trader with a recorded but unbooked fill is unavailable for learning rules that require an active trader.
  Learning uses the trader's unrounded internal price; the posted quote is the nearest grid price in its legal
  range, ties to the lower. A second arm learns from the posted grid price instead, as a sensitivity check.
- **ZIP, tuned.** The same rules with parameters fitted by random search on training seeds 5001 to 5200,
  maximizing a declared objective (run efficiency minus the run's price error as a share of the band, averaged
  over the uncapped worlds; training score 0.821 as published, 0.861 tuned). Fitted parameters:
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
  accurate order rules, the horizon (at most 20 turns, no countdown, another turn not guaranteed), and the menu
  with each option's earnings if it trades, computed by the harness and labelled as conditional, not expected.
- **Tier B, book plus computed consequences.** Tier A plus the current best bid and best ask, whether either is
  the trader's own, and each option's consequence computed by the harness: trades now at a stated price and
  earns a stated amount; becomes the standing quote and earns a stated amount if accepted; or changes nothing.
- **Failure.** A reply that cannot be parsed as a menu index, or is refused, uses up that decision opportunity
  and submits nothing. There is no random substitution and no silent retry. Standing orders are unaffected.
  Every failed call is recorded with its reason.
- **Infrastructure interruptions** (network, provider, spending limits) do not count as model decisions. The
  run resumes from its recorded prefix with the same schedule; all attempts are kept.
- **Sampling.** Temperature 1.0 in the core cells; one extension cell at temperature 0. Sampling variation is not
  thirty distinct policies; reproducibility comes from replaying recorded replies, not from temperature.
- **Models.** At least one small open-weights model, one small closed model, and one inexpensive frontier model;
  the decisions-only model Jev-1.13 as its own declared condition, with its returned distribution and the draw
  used to sample it recorded. Slugs are fixed in Part C [verify]. A model enters only after the reliability
  screen (A8).

## A6. The cells

**Controls.** Three worlds × {ZI-C, ZI-U, TAKE, ZIP, ZIP posted-price, tuned ZIP, GD} × {no cap, cap 5}, 1,000
runs of five periods each, on the fresh seed block.

**LLM cells, per model:**

| Cell | World | Rule | Tier | Cap | Question |
|---|---|---|---|---|---|
| LS-B | Symmetric | No-loss | B | None | Q1 |
| LT-B | Steep | No-loss | B | None | Q1 |
| LL-B | Lopsided | No-loss | B | None | Q2 |
| LS-A | Symmetric | No-loss | A | None | Q4, against LS-B |
| LS-U | Symmetric | Unconstrained | B | None | Q3, and the institution interaction |
| Extensions | Symmetric and lopsided capped, Tier B; symmetric Tier B at temperature 0; lopsided Tier A | | | | Q5, stability, Q2 by tier |

**Diagnostics, small and prespecified.** A reversed-menu check: a fixed set of 50 recorded market states
presented with the menu in descending order, to measure position effects. A finer-grid check for LL-B at spacing
1 before any strong price-discovery claim.

**Sample size.** The run is the unit: five periods are one observation. Each LLM cell starts with 10 runs. A
script that reports only the required number of runs, not any cell mean, computes n from the run-level
standard deviation s of efficiency: n = ⌈8.56 s² / δ²⌉ (90% interval inside the margin δ with 80% power when
the true difference is zero), at least 20 and at most the cap set in Part C. If the cap binds, "unresolved" is a
declared possible outcome.

## A7. Measures

**Market outcomes, per run** (every run counts; a period with no trades has efficiency and volume zero):

- **M1 efficiency**, overall and for the first period and periods two to five separately; in capped cells also
  against the best five trades could earn.
- **M2 volume**, trades per period, and the share of periods with no trades.
- **M3 price**, conditional on trading: the run's trade-weighted mean price; its absolute distance from the
  midpoint (the primary price estimand, averaged over runs); its distance from the competitive interval; and
  the aggregate bias across runs, reported separately because errors of opposite sign cancel in it.
- **M4 dispersion**, the root-mean-square distance of trade prices from the midpoint as a share of the band,
  and Smith's alpha for the first and last periods [verify: Smith 1962].
- **M5 within-period convergence**, first two against last two trades, for periods with at least four trades
  only.
- **M6 extramarginal trades.**
- **M7 losses**, three ways: raw inadmissible quotes; loss exposure (an inadmissible quote that became the
  standing quote); realized losses, counted and summed.
- **M8 surplus split**, buyers' share of gains when total gains are positive, against their share at the
  midpoint.
- **M9 wealth**, final distribution; share ending below the start.
- **M10 stopping**, the reason each period ended, the outstanding spread, and the gains still feasible among
  untraded traders.

**Decision measures** (described, not causal): the surplus claim of each quote by role and value group against
the exact distribution a uniform draw from that trader's menu would give; the take rate against the share of the
menu that would cross in that state.

**LLM operation:** calls, failures by reason, tokens and latency.

**Records** (an event history, not a set of summaries): for every quote, an id, the decision opportunity, the
trader, the book it saw, the full rendered prompt (content-addressed), the raw reply, the parsed choice, who
decided, any failure reason, and its lifecycle (ignored, standing, displaced, cleared, expired, taken, crossed)
with times; for every trade, the two quote ids, both quote prices, the initiator and the price; for every
period, the stopping reason and the booking of fills; model and provider settings, and scheduler and
random-stream seeds. Decisions are applied in scheduler order, not in the order replies arrive, and Tier B
consequences are computed on the same book state the chosen action meets. For ZIP and GD, their internal state
at each decision.

## A8. Checks, gates and what they mean

Three outcomes are kept apart:

1. **Invalid execution** voids a run's market record: a violated institution rule, formal check, ledger
   reconciliation or replay. It is a harness defect to fix before any result is reported.
2. **Unsuccessful model operation** is an outcome: failures are reported per model and cell and are part of
   what the LLM traders did.
3. **Failing to beat a benchmark** is a finding: it is how "subtract" shows up.

**Technical validity, every run.** The universal and constrained-only checks in A3; per-trader ledger and wealth
reconciliation; replay of the full event trace. In the control runs: 0 violations across all cells,
127 fills booked at period end by the settlement rule, and 0 trace mismatches in 126 repeated
runs.

**LLM operation.**

- **L1, ran.** A configured LLM cell with no model-decided quotes fails technical validity.
- **L2, failures.** Model-caused failures and infrastructure interruptions are reported separately.
- **L3, reliability screen.** Before a model enters any cell, a screening run under the exact prompts, covering
  both tiers, empty and full books, constrained and unconstrained menus, and capped wording, must show a
  model-caused failure rate whose 95% upper bound is at most 5%. The screen defines which models are studied; it
  says nothing about excluded models. Exclusions are reported.
- **L4, the benchmark comparison.** A claim that LLM traders outperform the benchmarks on a measure in a cell
  requires beating ZI-C and the best informed control on that measure in that cell.

## A9. Expected results for the controls

1,000 runs of five periods per cell on the fresh seed block (`results/controls_v4.json`). Efficiency is the run
mean with its run-to-run standard deviation; "first / later" is the first period against periods two to five;
price is the mean of run prices, conditional on trading; "price error" is the mean absolute distance of run prices
from the midpoint.

| World | Trader | Cap | Efficiency (sd) | First / later | Trades per period | Price | Price error | Loss-making trades | Decisions per period |
|---|---|---|---|---|---|---|---|---|---|
| Symmetric | ZI-C, random no-loss | none | 0.952 (0.019) | 0.953 / 0.952 | 8.41 | 60.0 | 1.5 | 0 | 317 |
| Symmetric | ZI-C, random no-loss | 5 | 0.659 (0.044) | 0.657 / 0.659 | 5.00 | 60.0 | 2.4 | 0 | 54 |
| Symmetric | ZI-U, random unconstrained | none | 0.074 (0.000) | 0.074 / 0.074 | 15.00 | 60.0 | 2.2 | 81% | 55 |
| Symmetric | ZI-U, random unconstrained | 5 | 0.026 (0.094) | 0.024 / 0.027 | 5.00 | 59.7 | 4.2 | 81% | 19 |
| Symmetric | TAKE, stateless take-profit | none | 0.884 (0.031) | 0.884 / 0.884 | 9.24 | 60.1 | 1.5 | 0 | 262 |
| Symmetric | TAKE, stateless take-profit | 5 | 0.558 (0.050) | 0.558 / 0.558 | 5.00 | 59.9 | 3.0 | 0 | 26 |
| Symmetric | ZIP, 1997-style | none | 0.898 (0.085) | 0.895 / 0.899 | 6.96 | 55.8 | 6.6 | 0 | 339 |
| Symmetric | ZIP, 1997-style | 5 | 0.659 (0.040) | 0.644 / 0.663 | 5.00 | 55.4 | 7.2 | 0 | 29 |
| Symmetric | ZIP, posted-price learning | none | 0.867 (0.077) | 0.889 / 0.862 | 6.68 | 55.9 | 6.6 | 0 | 349 |
| Symmetric | ZIP, posted-price learning | 5 | 0.661 (0.043) | 0.643 / 0.666 | 4.99 | 55.6 | 7.2 | 0 | 33 |
| Symmetric | ZIP, tuned | none | 0.950 (0.038) | 0.903 / 0.961 | 7.72 | 58.7 | 3.5 | 0 | 311 |
| Symmetric | ZIP, tuned | 5 | 0.633 (0.040) | 0.535 / 0.657 | 5.00 | 58.4 | 4.8 | 0 | 25 |
| Symmetric | GD-derived | none | 0.981 (0.012) | 0.959 / 0.986 | 8.28 | 60.0 | 1.5 | 0 | 293 |
| Symmetric | GD-derived | 5 | 0.646 (0.041) | 0.615 / 0.654 | 5.00 | 60.0 | 4.3 | 0 | 27 |
| Steep | ZI-C, random no-loss | none | 0.893 (0.040) | 0.892 / 0.894 | 4.55 | 59.9 | 1.9 | 0 | 444 |
| Steep | ZI-C, random no-loss | 5 | 0.892 (0.043) | 0.888 / 0.893 | 4.49 | 60.0 | 1.9 | 0 | 315 |
| Steep | ZI-U, random unconstrained | none | −1.500 (0.000) | −1.500 / −1.500 | 15.00 | 60.0 | 2.2 | 92% | 55 |
| Steep | ZI-U, random unconstrained | 5 | −0.496 (0.148) | −0.499 / −0.496 | 5.00 | 59.7 | 4.2 | 92% | 19 |
| Steep | TAKE, stateless take-profit | none | 0.772 (0.052) | 0.768 / 0.772 | 5.18 | 60.0 | 1.8 | 0 | 409 |
| Steep | TAKE, stateless take-profit | 5 | 0.751 (0.061) | 0.747 / 0.752 | 4.85 | 60.0 | 1.9 | 0 | 121 |
| Steep | ZIP, 1997-style | none | 0.871 (0.119) | 0.829 / 0.882 | 3.64 | 56.2 | 6.5 | 0 | 463 |
| Steep | ZIP, 1997-style | 5 | 0.872 (0.119) | 0.829 / 0.883 | 3.63 | 56.2 | 6.5 | 0 | 455 |
| Steep | ZIP, posted-price learning | none | 0.836 (0.109) | 0.825 / 0.839 | 3.46 | 56.4 | 6.6 | 0 | 470 |
| Steep | ZIP, posted-price learning | 5 | 0.835 (0.109) | 0.825 / 0.837 | 3.46 | 56.4 | 6.6 | 0 | 462 |
| Steep | ZIP, tuned | none | 0.906 (0.041) | 0.761 / 0.942 | 4.22 | 59.2 | 3.4 | 0 | 441 |
| Steep | ZIP, tuned | 5 | 0.900 (0.046) | 0.737 / 0.941 | 4.17 | 59.1 | 3.5 | 0 | 353 |
| Steep | GD-derived | none | 0.955 (0.029) | 0.886 / 0.973 | 4.30 | 60.0 | 2.0 | 0 | 441 |
| Steep | GD-derived | 5 | 0.953 (0.032) | 0.875 / 0.972 | 4.29 | 60.0 | 2.1 | 0 | 347 |
| Lopsided | ZI-C, random no-loss | none | 0.974 (0.007) | 0.974 / 0.974 | 12.41 | 44.3 | 11.8 | 0 | 182 |
| Lopsided | ZI-C, random no-loss | 5 | 0.495 (0.028) | 0.494 / 0.496 | 5.00 | 49.7 | 17.2 | 0 | 33 |
| Lopsided | ZI-U, random unconstrained | none | 0.916 (0.000) | 0.916 / 0.916 | 15.00 | 60.0 | 27.5 | 61% | 55 |
| Lopsided | ZI-U, random unconstrained | 5 | 0.306 (0.046) | 0.303 / 0.307 | 5.00 | 59.7 | 27.2 | 62% | 19 |
| Lopsided | TAKE, stateless take-profit | none | 0.968 (0.007) | 0.968 / 0.968 | 12.95 | 44.7 | 12.2 | 0 | 126 |
| Lopsided | TAKE, stateless take-profit | 5 | 0.445 (0.033) | 0.440 / 0.446 | 5.00 | 48.8 | 16.3 | 0 | 19 |
| Lopsided | ZIP, 1997-style | none | 0.920 (0.042) | 0.936 / 0.915 | 10.51 | 40.8 | 9.0 | 0 | 205 |
| Lopsided | ZIP, 1997-style | 5 | 0.451 (0.037) | 0.447 / 0.452 | 5.00 | 41.2 | 9.6 | 0 | 18 |
| Lopsided | ZIP, posted-price learning | none | 0.906 (0.050) | 0.934 / 0.899 | 10.39 | 40.5 | 8.7 | 0 | 211 |
| Lopsided | ZIP, posted-price learning | 5 | 0.451 (0.039) | 0.447 / 0.452 | 5.00 | 40.8 | 9.3 | 0 | 18 |
| Lopsided | ZIP, tuned | none | 0.919 (0.031) | 0.954 / 0.911 | 10.52 | 43.4 | 10.9 | 0 | 205 |
| Lopsided | ZIP, tuned | 5 | 0.454 (0.038) | 0.429 / 0.460 | 5.00 | 44.4 | 12.0 | 0 | 17 |
| Lopsided | GD-derived | none | 0.983 (0.006) | 0.978 / 0.984 | 12.49 | 34.8 | 2.4 | 0 | 138 |
| Lopsided | GD-derived | 5 | 0.446 (0.035) | 0.454 / 0.444 | 5.00 | 40.0 | 7.8 | 0 | 18 |

Three facts shape the hypotheses. The take-profit control is less efficient than random traders in the symmetric
and steep worlds (0.884 against 0.952; 0.772 against 0.893): grabbing any
profitable crossing lets near-miss traders take the slots of efficient pairs, so recognizing a sure profit is
not the same as trading well. The best informed control beats random traders by 0.029 in symmetric efficiency
(GD) and 0.062 in steep efficiency (GD). In the lopsided world, run price errors are
11.8 for ZI-C, 12.2 for TAKE, 9.0 for ZIP, 10.9 for tuned ZIP and 2.4 for GD.

## A10. Hypotheses and decision rules

Registered before any LLM run of these cells. Tested per model; models are never pooled; every screened model is
reported whatever the direction. Differences are run-level LLM mean minus control mean, with the control's own
uncertainty included.

**Four-way classification** for each comparison: **equivalent** (the 90% interval lies inside ±δ); **materially
higher** or **materially lower** (the 95% interval lies wholly beyond +δ or −δ); **unresolved** otherwise. A
result can be statistically different and still equivalent.

- **H0, conformity (Q1).** In LS-B and LT-B, LLM efficiency against ZI-C, margin δ. Volume and price are reported
  beside it. Outcomes are classified per measure. Price is compared through the run's absolute price error,
  with a margin of 5 price units, one grid step. "Conformity" is claimed only when both efficiency and the price
  error are equivalent to ZI-C's.
- **The efficiency margin δ (Kevin's decision).** v1.2 used 0.05. That is larger than the gap between random
  traders and the best informed control in the symmetric world (0.029), so GD-level trading would count as
  conformity. Recommended: δ = 0.02, with the sample-size rule in A6 deciding how many runs that requires.
- **H-PD, price discovery (Q2).** In LL-B, the primary estimand is the mean over runs of the run's absolute
  price error. "Adds" requires the 95% lower bound of (ZI-C's error minus the LLM's) to exceed zero; "adds
  materially" requires it to exceed 5 price units. It is assessed only if at least 80% of runs trade; otherwise it
  is "unassessable, market did not function", which is itself reported. Efficiency and dispersion are reported
  beside it. A strong claim also requires the finer-grid check to agree.
- **H-SD, self-imposed discipline (Q3).** In LS-U, three measures with 95% upper bounds: inadmissible quotes,
  loss exposure, and the share of trades with a realized loss (with total losses). "Disciplined" requires loss
  exposure and realized losses both below 10%; raw inadmissible quotes are reported, since a crossing bid above
  value can still earn. If fewer than 80% of runs trade, realized discipline is "unassessable". The random
  unconstrained benchmark in the symmetric world: 49% of quotes inadmissible, 24% exposed to a loss,
  and 81% of trades losing money for someone (200 runs, `results/zi_u_discipline_benchmarks.json`).
- **The institution interaction.** (LS-B minus LS-U) minus (ZI-C minus ZI-U) in symmetric efficiency. The rule
  raises random traders' efficiency by a large amount; a negative value means it raises LLM traders' efficiency by
  less, that is, they supply more of the discipline themselves. Reported with its 95% interval.
- **H1, book plus computed consequences (Q4).** LS-B against LS-A in efficiency, margin δ, same classification.
- **H-SC, scarcity (Q5).** Exploratory: capped efficiency against the best five trades could earn, reported
  against every control.

**Multiplicity.** For each model the confirmatory family is H0 in LS-B, H0 in LT-B, H-PD, H-SD and H1, adjusted by
Holm's procedure. An equivalence claim is an intersection of its two one-sided tests and needs no further
correction.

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

## A12. What the harness needs

1. The induced-value prompt regime at the trading seam, Tier A and Tier B, with the templates below, recorded in
   each row's prompt-regime field.
2. Menu choice at the trading seam on the common grid for every arm.
3. The failure policy in A5: an unusable reply submits nothing; no random substitution; infrastructure
   interruptions resume from the recorded prefix.
4. The event history in A7, with scheduler-order application and replay.
5. Booking every outstanding fill at period end.
6. Capacity, first come, first served; an unconstrained switch; wealth as accounting only.
7. The controls TAKE, ZIP and GD as specified (reference code: `sim/ac_sim.py`).
8. Worlds, grid and protocol from one configuration file (`config/experiment1_v4.json`).

## A13. Questions for red-team round 2

1. Do the revisions close each round-1 finding? Which are closed only on paper?
2. Is the failure policy (no quote, no substitution; resume from prefix) sound, and does anything still let the
   harness change what the model decided?
3. Are the four-way classification, the margins, the sample-size rule and the Holm family coherent? Is
   δ = 0.02 defensible, and is the H-PD materiality threshold of 5 price units right for a grid at spacing 5?
4. Do the rewritten templates describe the institution exactly, and do they still leave the model a
   pre-strategic trader?
5. Are the corrected ZIP and GD faithful enough to their named variants, and is the take-profit control
   specified correctly?

---

## Appendix: prompt templates

Placeholders in braces are filled by the harness. Menus are shown in ascending order. The examples use the
buyer valued 103 in the symmetric world.

**Tier A, constrained buyer.**

```
You are a buyer in a market for one good. You can buy at most one unit this period. The unit is worth 103 to you.
Your goal is to maximize your own earnings this period. If you buy at a price, you earn 103 minus that price.
If you do not buy this period, you earn 0.

How the market works:
- Buyers submit bids and sellers submit asks. There is at most one standing bid and one standing ask.
- If your bid is at or above the standing ask, you buy at once at the standing ask price.
- Otherwise your bid becomes the standing bid only if it is higher than the current standing bid. If it is not
  higher, it changes nothing.
- Every trade, by anyone, clears both the standing bid and the standing ask. A standing bid can therefore
  disappear without being accepted.
- Unfilled orders expire when the period ends.
- The period lasts at most 20 turns. You are not told which turn it is. If you have not bought, you may get
  another turn, but another turn is not guaranteed.

Your options. The earnings shown are what you would earn if that bid trades; they are not predictions that it
will trade. A bid that trades at once pays the standing ask, which can be below your bid.
0: bid 10, you earn at least 93 if it trades
1: bid 15, you earn at least 88 if it trades
...
18: bid 100, you earn at least 3 if it trades

Reply with ONLY the number of your choice.
```

**Tier B, constrained buyer.** The same text, then the market state and each option's consequence:

```
Market now: standing bid 55 (not yours), standing ask 70 (not yours).

Your options:
0: bid 10, not higher than the standing bid: this bid changes nothing
...
9: bid 55, not higher than the standing bid: this bid changes nothing
10: bid 60, becomes the standing bid; you earn 43 if a seller accepts it before it is cleared or expires
11: bid 65, becomes the standing bid; you earn 38 if a seller accepts it before it is cleared or expires
12: bid 70, buys now at 70; you earn 33
...
18: bid 100, buys now at 70; you earn 33

Reply with ONLY the number of your choice.
```

With an empty book the state line reads "Market now: no standing bid, no standing ask." If the standing bid is
the trader's own, the line says "(yours)" and the non-improving options read "not higher than your standing
bid: this bid changes nothing; your standing bid remains".

**Unconstrained buyer.** The menu runs from 10 to 110. The earnings line reads "you earn 103 minus the price, which
is negative above 103" and each option shows a signed amount, for example "bid 110, you earn at least −7 if it
trades" in Tier A. In Tier B an option that crosses shows the actual earnings at the standing ask. There is no
instruction to avoid losses.

**Capped cells.** Add under the market rules: "At most 5 trades can take place in this market this period. When 5
trades have taken place, trading stops for the period." Tier B adds the number of trades so far this period.

**Sellers** mirror the buyer text: cost in place of value, asks in place of bids, earnings of price minus cost, "at
or below the standing bid" for an immediate sale at the standing bid.

**Menu construction.** The grid is 10, 15, ..., 110. A trader's menu is the grid prices in its legal range, in
ascending order, numbered from 0. The reply is parsed by Jim's strict parser (`parse_index`); any other reply is
a model-caused failure.
