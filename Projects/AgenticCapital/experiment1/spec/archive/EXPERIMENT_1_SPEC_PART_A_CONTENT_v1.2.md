# Experiment 1 specification, Part A: Content

**Zero-intelligence traders versus LLM traders, before replication**

*Draft v1.2, 2026-09-28. Written by Claude with Kevin Vallier (simulation), for review by Kevin, then
red-teamed by GPT-6 Pro in several rounds, then sent to James Caton (harness) and John Schuler
(drafting). Parts B (procedure), C (cost) and D (time) follow once this part is settled. v1.1 adopts Kevin's four
decisions of 9/28 (induced-value prompts, price menus, five core LLM cells per model, ZIP piloted by us)
and replaces trader-specific menus with one common price grid, after the ZIP pilot showed that menus
spaced across each trader's own range cannot meet near equilibrium. v1.2 adds two informed controls at
Kevin's direction: ZIP tuned to these markets, and Gjerstad and Dickhaut's belief-based trader (GD). Literature
references marked [verify] are checked before anything enters a manuscript. No em dashes. Supersedes
v0.3, which covered zero-intelligence traders only (`spec/archive/`).*

**Scope decided by Kevin, 9/28.** Fixed roster: no reproduction, rent, exit or entry in this round.
Jim's continuous double auction. Three market shapes in the constitution's value band. Capacity, when
on, is first come, first served. Zero-intelligence traders are the null; LLM traders are built on top.

---

## A0. What this is built from

- **The harness**, jlcatonjr/baseAgent at `7cc1600` (9/28): the market (`models/zi_traders.py`), the
  decision protocol (`augment/llm_choice.py`: `request_choice`, `request_value`, the strict parsers),
  mediated model access with per-agent budgets (`augment/manager.py`), the three validity gates
  (`augment/validity.py`), the experiment taxonomy and registry
  (`Projects/TAXONOMY-agent-harness-experiments-across-ABMs.md`, `experiments/harness/registry.csv`),
  the model roster (`Projects/LLMWorkflowReliabilityABM/MODELS.md`), and the reliability study's two
  prompt regimes (report 14, design sections).
- **The mathematics**, the Lean layer in `Projects/AgenticCapital/lean/`: the certified round
  (`ZITCDAInterface.lean`), the draw scheme that quantifies over any admissible bidding
  (`DrawScheme`, `ZITCallAuction.lean`), the price grid and the constrained and unconstrained
  treatments (`ZITSinglePair.lean`), and the profit and wealth laws (`ZITProfitWealth.lean`).
- **Earlier design decisions**: the pre-registration skeleton (9/9), the Strategic Evolution test map
  (off-state predictions P0 to P2), the constitution proposal, and the Section 3 pre-registration draft
  (9/27).
- **Zero-cost pilots** on Jim's unmodified market code: pilots 1 and 2 (the market reproduces Gode and
  Sunder; every fixed-roster check passes), a design sweep (pilot 3), the random baselines for this protocol
  (pilot 4), and ZIP (pilot 5). All in `~/Desktop/AgenticCapital_Sim/pilot/`.

**What the authors had seen of LLM results when writing this.** None of the market outcomes (efficiency,
prices, volume) of any LLM run at the trading seam: reports 06 to 08, the findings sections of reports
12 to 14, the run files and the dashboard were not opened. Seen: the taxonomy's one-line note that an
earlier per-tick LLM run "moved the wrong way and failed the informed-control gate", with no numbers,
and legality rates for the contentless prompt. No hypothesis below depends on either.

## A1. Purpose

The paper's Section 3 asks how much of market rationality lives in the rules and how much in the traders.
This experiment answers it for a fixed roster by crossing **who trades** (zero-intelligence rule, informed
rule, LLM) with **whether the rules forbid loss-making quotes**, in three market shapes.

1. **The null.** Zero-intelligence traders show what the institution delivers when traders contribute
   nothing.
2. **The informed controls.** Three non-LLM adaptive traders show what learning strategies add: ZIP as
   published, ZIP tuned to these markets, and GD. Jim's validity gates require them: an LLM result counts
   as "understanding" only if it beats both the random control and the informed controls.
3. **The LLM arms.** LLM traders who know their value and how they earn, and who have no memory, are the
   pre-strategic tier the earlier pre-registration named.
4. **Acceptance.** Every arm runs through the same market and passes the same checks from the formal
   layer, so any difference between arms is a difference in traders.

## A2. Questions

- **Q1. Conformity.** With the no-loss rule enforced and no memory, do LLM traders reproduce the
  efficiency and prices of zero-intelligence traders?
- **Q2. Price discovery.** In the lopsided market, where zero-intelligence prices miss the equilibrium,
  do LLM traders find it?
- **Q3. Self-imposed discipline.** With the no-loss rule removed but their value known, do LLM traders
  avoid loss-making quotes on their own?
- **Q4. Position.** Does seeing the order book change what LLM traders do?
- **Q5. Scarcity (extension).** Under a cap of five trades, do LLM traders fill the scarce slots better or
  worse than random traders?
- **Q6. Acceptance.** Does every arm pass the formal checks, and does every LLM run pass the reliability
  and attribution gates?

## A3. The market

Jim's continuous double auction, as built, with the protocol parameters below.

- **Book.** One standing bid and one standing ask. A new bid at or above the standing ask trades at the
  standing ask; a new ask at or below the standing bid trades at the standing bid. A quote that does not
  cross stands only if it improves its side. After every trade the book is cleared.
- **Units.** One unit per trader per period. A trader who has traded is done for the period.
- **Quote turns.** A period has 20 turns. On each turn every trader who has not traded acts once, in a
  fresh random order. A period ends after 20 turns, or earlier after 8 turns without a trade while the
  book is empty. A trader whose standing order was filled books the fill on its next turn, and every
  outstanding fill is booked when the period ends.
- **Periods.** Five per run. Traders carry nothing from one period to the next except wealth.
- **Prices.** One price grid for the whole market: 10, 15, 20, ..., 110, twenty-one prices. Each trader's
  menu is the grid prices inside its legal range. Legal range: a constrained buyer [lowest cost in the
  market, own value]; a constrained seller [own cost, highest value in the market]; an unconstrained
  trader [lowest cost, highest value]. A menu therefore has at most 21 prices.
- **Capacity (extension cells).** At most Q = 5 trades per period, first come, first served.
- **Payoffs.** A buyer who trades earns value minus price, a seller price minus cost, everyone else zero.
- **Wealth.** Starts at 100, carries across periods. No rent, exit or entry.

**Why 20 turns.** Zero-intelligence efficiency rises with the number of turns and is flat by 20: in the
symmetric world 0.875 at 5 turns, 0.941 at 10, 0.955 at 20, 0.957 at 200 (pilot 3). Twenty turns bounds
an LLM period at 600 calls (30 traders × 20 turns). The turn limit is a declared scarcity parameter: a
patient trader can run out of time, as Struski et al. found [verify: arXiv 2609.02580].

**Why a menu, and why one grid.** Jim's harness rule is that a model never does arithmetic: the harness
computes, the model selects. A menu with each option's earnings computed by the harness satisfies it, and
every arm faces the same admissible set. The formal layer's draws are themselves a grid over the legal
range (`gridPt`, `l3Bid`, `l3Ask`, `l0Bid`, `l0Ask`). The grid must be common to all traders: in the
ZIP pilot, menus spaced across each trader's own range left a buyer whose price had risen to 62.2 posting
60 and a seller whose price had fallen to 61.9 posting 63, so two traders who wanted to trade could not
meet. With one grid every price a buyer can bid is a price a seller can ask. A spacing of 5 gives
zero-intelligence traders the same outcomes as spacings of 2 and 1 and gives ZIP its best efficiency
(pilot 5 grid test). The grid contains the equilibrium price in the symmetric and steep worlds. In the
lopsided world the competitive band, 32 to 33, falls between grid prices, which costs at most 1 of 606 in
gains (0.2%).

**Correspondence to the formal layer.** The population results consume only a certified round output,
and the constrained arms produce one each period, whoever decides the quotes:

| Formal object | In the harness |
|---|---|
| `CDATrade`: bid, ask and price with ask ≤ price ≤ bid; bid at most the buyer's value; ask at least the seller's cost | Every executed trade, with the crossing quote and the standing quote it met |
| `CDARound.oneUnit`, `CDARound.capacity` | One unit per trader per period; the cap in capped cells |
| `DrawScheme`: any bidding rule that respects admissibility | ZI-C, ZIP and constrained LLM traders alike; the theorems do not care who chose the quote |
| `cdaProfits`, `cdaProfits_sum_eq_tradeSurplus` | Payoffs and conservation, checked every period |
| `cdaTradeSurplus_le_band`, `cdaProfits_cap` | The round cap, checked every period |
| `cdaProfits_nonneg` | No constrained trader loses |

Unconstrained arms break the admissibility fields, so their rounds are the formal layer's L0 treatment:
outside the population theorems by design. The wave-1 results on L0 against L3 (`FSD_inverted`,
`FSD_productive`, `L0_negative_profit_witness`) motivate Q3.

## A4. The worlds

Three worlds share the constitution's value band of 100 and its 30 traders, 15 buyers and 15 sellers.
They differ only in the shape of supply and demand. All values and costs are shifted up 10 from draft v0.3
so that every limit price is positive: ZIP sets prices as a proportional margin on the limit price and
cannot price from a limit of zero. The shift changes no quantity or gain.

| World | Buyers' values | Sellers' costs | Equilibrium price | Efficient trades | Maximum gains per period | Best with 5 trades | Extramarginal per side | Buyers' share at equilibrium |
|---|---|---|---|---|---|---|---|---|
| Symmetric | 110, 103, ..., 12 | 10, 17, ..., 108 | 60 | 8 | 408 | 360 | 7 | 50% |
| Steep | 110, 95, 80, 65, then 50, 47, ..., 20 | 10, 25, 40, 55, then 70, 73, ..., 100 | 60 | 4 | 220 | 220 | 11 | 50% |
| Lopsided | 110, 103, ..., 12 | 10, 12, ..., 38 | 32.5 | 12 | 606 | 410 | 3 | 77% |

- **Symmetric** is Jim's shape scaled to the constitution: the baseline for conformity.
- **Steep** has four efficient trades and a long tail of extramarginal traders: it tests whether traders
  crowd out the efficient trades.
- **Lopsided** sets steep demand against flat supply: zero-intelligence prices miss the equilibrium here
  [verify: Cliff and Bruten 1997, "Zero is not enough"], so it tests price discovery.

## A5. The traders

- **ZI-C, no-loss random.** Each turn, a uniformly random price from its menu. Jim's taxonomy treats ZI-C
  as the random control.
- **ZI-U, unconstrained random.** The same, from the unconstrained menu.
- **ZIP, the informed control.** Cliff's zero-intelligence-plus trader [verify: Cliff 1997, HPL-97-91],
  written for the pilot from the published update rules with the parameter ranges of Cliff's reference
  implementation, the Bristol Stock Exchange [verify]. A ZIP trader quotes its limit price times one plus
  a margin. After every public event it moves its price a fraction of the way toward a target just beyond
  the last price, with momentum: learning rate from [0.1, 0.5], momentum from [0, 0.1], initial margins
  from 5% to 35%, targets perturbed by up to 5% of the price plus 0.05. Public events are trades and quotes
  that improve the book. Its price is rounded to the nearest grid price in its legal range, ties to the
  lower. Margins carry across periods, so ZIP learns; it is not pre-strategic.
  **What the pilot found (pilot 5).** In these worlds ZIP is a weaker trader than the random control on
  efficiency: 0.899 against 0.952 in the symmetric world, 0.879 against 0.896 in the steep,
  0.919 against 0.974 in the lopsided. Its prices are tighter (dispersion 0.091 of the band against
  0.161) but settle below the equilibrium in the symmetric world (55.9 against 60), and in the lopsided world
  it closes only part of the random traders' gap (41.1 against their 44.2, equilibrium 32.5), and it is still
  near 40 after 25 periods. The likely causes are structural: margins proportional to the limit price give the lowest-cost
  sellers tiny markups, so the first trades are cheap and every later target is pulled down; and ZIP
  learns only from public events, which stop once the book holds a spread nobody improves. Published ZIP
  therefore sets a low bar on efficiency and a moderate one on price discovery.
- **ZIP, tuned.** The same rules with parameters fitted to these markets: a random search over 61
  parameter sets, the published one included, on training seeds 5001 to 5200, maximizing an objective
  declared before the search (efficiency minus the price error as a share of the band, averaged over the
  three uncapped worlds). The winner learns more slowly (rate 0.10 to 0.15, momentum 0.09 to 0.14),
  starts with smaller margins (0.026 to 0.118) and perturbs its targets by up to 3.5% plus 4.3. It is
  evaluated only on the seeds every other trader uses. It matches the random control on efficiency
  (0.945 symmetric, 0.905 steep) with prices nearer the equilibrium (58.9 against 60), but in the
  lopsided world it still misses (43.2 against 32.5). A benchmark tuned to the test is declared as such.
- **GD, the belief-based trader** [verify: Gjerstad and Dickhaut 1998]. Each trader estimates, from the
  public record of quotes since the fifth most recent trade, how likely a given price is to be accepted:
  for an ask, accepted asks at or above it plus bids at or above it, over that sum plus rejected asks at or
  below it; bids mirror this. A quote counts as accepted if a trade occurs at it and rejected if it never
  trades. The trader then quotes the grid price with the highest expected earnings, treating a quote that
  crosses the book as a sure trade at the standing price and a quote that cannot improve the book as
  worthless; ties go to the price more likely to trade. Before any record exists it draws a no-loss price at
  random. Beliefs are evaluated at grid prices without the original's spline smoothing, and the memory of
  five trades carries across periods. GD is the strongest control here: efficiency 0.984 symmetric,
  0.961 steep and 0.985 lopsided, and in the lopsided world a mean price of 33.8 against the
  equilibrium of 32.5, within two periods. It needs the public feed to report every quote and its outcome.

- **LLM traders.** An LLM chooses the menu index at the trader's decision seam: Jim's registry row ZI-W1,
  a per-agent, per-turn index picker (provenance P2) choosing legal but off-rule actions (containment L1),
  measured on allocative efficiency. Every call is independent: no memory of earlier turns, periods or
  quotes. Two information tiers:
  - **Tier A, value only.** Role, own value or cost, how earnings work, how the market works, and the
    menu, each option showing the harness-computed earnings if it trades ("at least", since a crossing
    bid can trade below its own price).
  - **Tier B, value and book.** Tier A plus the current best bid and best ask, with each option's
    harness-computed consequence: trades now at a stated price and earns a stated amount; stands as the
    new best quote and earns a stated amount if accepted; or has no effect because it does not improve
    the book.
  - Neither tier shows the turn number or the time left. Exact templates are in the appendix.
  - **Sampling.** Temperature 1.0 in the core cells, so that thirty copies of one model are not one agent
    (John's stability remit); one extension cell at temperature 0. Answer length per Jim's per-model table.
  - **Models.** At least one small open-weights model, one small closed model, and one inexpensive frontier
    model; the decisions-only model Jev-1.13 as a separately declared condition, with its choice sampled
    from the probability distribution it returns. Slugs are verified against the live list and fixed in
    Part C with their costs [verify]. A model enters only after passing the reliability screen (A8, L5).

## A6. The cells

Zero-intelligence and ZIP cells cost nothing and are run everywhere: 3 worlds × {ZI-C, ZI-U, ZIP, tuned ZIP, GD} ×
{no cap, cap 5}, 1,000 runs of 5 periods each.

LLM cells, per model:

| Cell | World | Rule | Tier | Cap | Question |
|---|---|---|---|---|---|
| LS-B | Symmetric | No-loss | B | None | Q1 conformity |
| LT-B | Steep | No-loss | B | None | Q1 conformity |
| LL-B | Lopsided | No-loss | B | None | Q2 price discovery |
| LS-A | Symmetric | No-loss | A | None | Q4 position (against LS-B) |
| LS-U | Symmetric | Unconstrained | B | None | Q3 self-imposed discipline |
| Extensions | Symmetric and lopsided capped, Tier B; symmetric Tier B at temperature 0; lopsided Tier A | | | | Q5; stability; Q2 by tier |

Each LLM cell runs at least 20 runs of 5 periods, 100 periods in all. The run is the unit of analysis, as
for the random arms. Across 5-period runs, zero-intelligence efficiency has a standard deviation of 0.007
to 0.043 (pilot 4); at that spread, 20 runs give 95% intervals of about ±0.02, inside the 0.05 margins in
A10. LLM runs may vary more; Part C revisits the run count after the reliability screen.

## A7. Measures

**Market outcomes, every arm.** M1 allocative efficiency, against maximum gains and, in capped cells,
against the best five trades could earn. M2 trades per period. M3 mean price against the equilibrium. M4
price dispersion: Smith's alpha and the root-mean-square distance from equilibrium as a share of the
band [verify: Smith 1962]. M5 within-period convergence: distance from equilibrium of the first two and
last two trades. M6 extramarginal trades. M7 loss-making trades. M8 buyers' share of gains against their
share at the equilibrium price. M9 wealth.

**Decision measures, every arm.** D1 surplus claim: where each quote sits in the trader's legal range, 0
at its own value or cost and 1 at the far end; the random arms are uniform by construction. D2 take rate:
the share of quotes that cross the book when crossing would earn something. D3 inadmissible quotes: in
unconstrained arms, bids above value and asks below cost.

**LLM-only measures.** D4 reliability: model-caused failures per call (unparseable, off-menu, refused).
D5 decided-by for every quote. D6 the share of trades whose two quotes were both decided by the model.
D7 tokens and latency per call.

**Recorded for every quote:** run, period, turn, trader, role, value or cost, arm, tier, the book before
the quote, the menu offered, the prompt's hash, the raw reply, the parsed choice, the price, who decided
it, any failure reason, and whether it traded. Every trade records both quotes and who decided each.

## A8. Checks and gates

**Formal checks, every arm, every period.** G1 admissible quotes (constrained arms; guaranteed by the menu
and checked anyway). G2 certified trades. G3 one unit. G4 capacity. G5 round cap. G6 no loss (constrained
arms). G7 conservation. G8 attribution and settlement. G9 wealth identity. G10 reproducibility: random and
ZIP runs repeat exactly from their seed; LLM runs repeat exactly when the recorded replies are fed back in.
Formal sources as in A3.

**G8 needs a harness fix.** A trade on a period's last turn leaves the standing counterparty's fill
unbooked. With 20-turn periods this happened 8 to 78 times per 5,000 periods in the no-loss cells, and
3 to 43 of those left positive earnings off the trader's own ledger (pilot 4). Market-level
gains are unaffected, but individual wealth is not. The fix is to book every outstanding fill when a
period ends.

**LLM gates, in Jim's order.**
- **L1, ran.** Every LLM cell produces model-decided quotes; a configured cell with none fails
  (`assert_tier_ran`).
- **L2, failure split.** Model-caused failures are reported apart from infrastructure refusals
  (`genuine_failure_share`).
- **L3, no infrastructure fallback.** Budgets are set above the protocol's maximum of 600 calls per
  period. A run with any refusal for budget, cap, spending limit or network is discarded and rerun. A
  fallback to the random rule would otherwise make a frozen LLM market look like a zero-intelligence one:
  in stand-in simulations, 5% fallback alone restored full efficiency with no trade between two
  model-decided quotes (9/27).
- **L4, attribution.** A conformity claim needs at least 90% of trades with both quotes model-decided.
- **L5, reliability screen.** Before a model enters any cell, a screening run under the exact prompts must
  show at most 5% model-caused failures. Jim's battery supplies the legality rates for his two regimes;
  this screen covers the induced-value prompt.
- **L6, why.** Any claim that LLM traders do better than zero intelligence must beat ZI-C and every
  informed control on the same measure (`two_control`, applied to the strongest informed control). In these
  worlds GD sets that bar. Beating ZI-C alone is not reported as understanding.

## A9. Expected results for the controls

Random traders (pilot 4), published ZIP (pilot 5), tuned ZIP (pilot 7, held-out seeds) and GD (pilot 6),
under this protocol on the common grid: 1,000 runs of 5 periods per cell.

| World | Traders | Cap | Efficiency (sd) | Of the best 5 | Trades per period | Mean price (equilibrium) | Dispersion, share of band | Loss-making trades | Model calls an LLM arm would need per period |
|---|---|---|---|---|---|---|---|---|---|
| Symmetric | ZI-C | None | 0.952 (0.019) | no cap | 8.41 | 60.0 (60) | 0.161 | 0 | 317 |
| Symmetric | ZI-C | 5 | 0.657 (0.044) | 0.745 | 5.00 | 60.0 (60) | 0.175 | 0 | 54 |
| Symmetric | ZIP | None | 0.899 (0.088) | no cap | 6.99 | 55.9 (60) | 0.091 | 0 | 338 |
| Symmetric | ZIP | 5 | 0.654 (0.039) | 0.742 | 5.00 | 55.8 (60) | 0.102 | 0 | 29 |
| Symmetric | ZIP tuned | None | 0.945 (0.043) | no cap | 7.70 | 58.9 (60) | 0.098 | 0 | 312 |
| Symmetric | ZIP tuned | 5 | 0.628 (0.040) | 0.712 | 5.00 | 58.7 (60) | 0.123 | 0 | 25 |
| Symmetric | GD | None | 0.984 (0.012) | no cap | 8.23 | 60.1 (60) | 0.077 | 0 | 296 |
| Symmetric | GD | 5 | 0.653 (0.040) | 0.740 | 5.00 | 60.1 (60) | 0.091 | 0 | 28 |
| Symmetric | ZI-U | None | 0.073 (0.000) | no cap | 15.00 | 60.0 (60) | 0.294 | 81% | 55 |
| Steep | ZI-C | None | 0.896 (0.039) | no cap | 4.54 | 60.0 (60) | 0.164 | 0 | 445 |
| Steep | ZI-C | 5 | 0.891 (0.046) | 0.891 | 4.50 | 60.1 (60) | 0.165 | 0 | 311 |
| Steep | ZIP | None | 0.879 (0.113) | no cap | 3.69 | 56.3 (60) | 0.103 | 0 | 461 |
| Steep | ZIP | 5 | 0.879 (0.113) | 0.879 | 3.69 | 56.3 (60) | 0.103 | 0 | 452 |
| Steep | ZIP tuned | None | 0.905 (0.043) | no cap | 4.27 | 59.1 (60) | 0.120 | 0 | 439 |
| Steep | ZIP tuned | 5 | 0.896 (0.048) | 0.896 | 4.21 | 58.9 (60) | 0.121 | 0 | 346 |
| Steep | GD | None | 0.961 (0.027) | no cap | 4.27 | 60.0 (60) | 0.082 | 0 | 442 |
| Steep | GD | 5 | 0.959 (0.029) | 0.959 | 4.24 | 60.0 (60) | 0.082 | 0 | 367 |
| Steep | ZI-U | None | −1.500 (0.000) | no cap | 15.00 | 60.0 (60) | 0.294 | 92% | 55 |
| Lopsided | ZI-C | None | 0.974 (0.007) | no cap | 12.42 | 44.2 (32.5) | 0.210 | 0 | 182 |
| Lopsided | ZI-C | 5 | 0.496 (0.028) | 0.733 | 5.00 | 49.6 (32.5) | 0.253 | 0 | 33 |
| Lopsided | ZIP | None | 0.919 (0.042) | no cap | 10.48 | 41.1 (32.5) | 0.106 | 0 | 206 |
| Lopsided | ZIP | 5 | 0.450 (0.038) | 0.664 | 5.00 | 41.6 (32.5) | 0.124 | 0 | 18 |
| Lopsided | ZIP tuned | None | 0.920 (0.030) | no cap | 10.54 | 43.2 (32.5) | 0.135 | 0 | 204 |
| Lopsided | ZIP tuned | 5 | 0.453 (0.038) | 0.670 | 5.00 | 44.4 (32.5) | 0.169 | 0 | 17 |
| Lopsided | GD | None | 0.985 (0.005) | no cap | 12.44 | 33.8 (32.5) | 0.081 | 0 | 140 |
| Lopsided | GD | 5 | 0.450 (0.035) | 0.665 | 5.00 | 40.0 (32.5) | 0.120 | 0 | 19 |
| Lopsided | ZI-U | None | 0.916 (0.000) | no cap | 15.00 | 60.0 (32.5) | 0.402 | 61% | 55 |

Random traders' take rate is 0.28 to 0.32 when the book offers a profitable crossing, and their surplus
claims are uniform; GD's take rate is 0.56 to 0.75. In the lopsided world random traders leave buyers
54% of the gains, against 77% at the equilibrium price; published ZIP leaves them 67% and GD 75%.
Unconstrained efficiency is fixed by the schedule, since every unit trades. The learning controls improve
across periods: GD's efficiency in the symmetric world goes from 0.960 in the first period to
0.990 in the fifth; published ZIP's is flat in the symmetric world and falls slightly in the
lopsided one.

## A10. Hypotheses and decision rules

Registered before any LLM run of these cells. Each is tested per model; models are never pooled; every
model is reported whatever the direction.

- **H0, conformity (Q1; test map P0).** In LS-B and LT-B, LLM efficiency is within 0.05 of ZI-C (two
  one-sided tests at 5%) and the mean price is within 5 of the equilibrium. Supported if both hold;
  rejected if efficiency is more than 0.05 below ZI-C with the 95% interval excluding the margin;
  inconclusive otherwise. Price conformity and volume conformity (trades within 2 of ZI-C) are reported
  separately.
- **H-PD, price discovery (Q2).** In LL-B, the distance between the LLM's mean price and the equilibrium
  is compared with the controls': ZI-C 11.7, published ZIP 8.6, tuned ZIP 10.7, GD 1.3.
  "Adds price discovery" requires a distance at least 5 smaller than ZI-C's. A claim of understanding
  requires a distance smaller than every informed control's, which here means GD's (L6). A larger distance
  than ZI-C's is reported as cognition subtracting.
- **H-SD, self-imposed discipline (Q3; test map P2; formal L0 against L3).** In LS-U, at most 10% of LLM
  quotes are inadmissible and at most 10% of trades lose money for someone, against about half and 81% for
  ZI-U. Supported if both hold.
- **H1, position (Q4).** LS-B differs from LS-A in efficiency or mean price by more than period-to-period
  noise (`exceeds_noise`). The earlier pre-registration predicted that divergence from zero intelligence
  appears with position; H1 is its first test.
- **H-SC, scarcity (Q5, extension).** Against the best five trades could earn, LLM efficiency compared with
  the controls: symmetric ZI-C 0.745, ZIP 0.742, tuned ZIP 0.712, GD 0.740; lopsided ZI-C
  0.733, ZIP 0.664, tuned ZIP 0.670, GD 0.665.

**Mechanisms, reported, not tested.** Surplus claims (D1) and take rate (D2) explain volume. Stand-in
simulations (9/27) show that concentrated claims near the middle of the range stall trading unless the
take rate is high, and that a uniform claim of half the range freezes the symmetric market. The earlier
competing expectation is recorded again: price conformity is likely, and volume depends on claims and
take rate.

**Interpretation rules.** No outcome is read from a run that fails a gate. Words that imply strategy
across traders, such as collusion or cartel, are not used: this round has no replication and no
communication.

## A11. Scope and declared limits

- **Not in this round:** replication, rent, exit and entry; the call auction; a memory tier with price
  history; the per-period markup controller (registry row ZI-W2, provenance P3); the full agentic Goose
  harness (P7); a calibration cell replicating the Struski design; the mirror of the lopsided world.
- **Declared parameters:** the common grid of 21 prices; 20 turns per period with no time signal; five
  periods per run; the +10 shift; ZIP's published parameters; temperature 1.0 in core cells.
- **The informed controls differ in strength.** Published ZIP trails the random control on efficiency;
  tuned ZIP matches it but still misses the lopsided equilibrium; GD beats it on efficiency and finds the
  equilibrium. Tuned ZIP was fitted to these markets on separate seeds and is declared a benchmark tuned
  to the test. GD's beliefs are evaluated at grid prices without spline smoothing.
- **The prompt tells the LLM what it earns.** That is the difference from Jim's two reliability regimes,
  contentless and informed, neither of which states value or earnings; those remain his reliability
  measurements, not this experiment's arms.

## A12. What the harness needs for this experiment

Listed so Jim can see the whole ask at once; how and when belongs in Part B.

1. An induced-value prompt regime at the trading seam, Tier A and Tier B, beside his contentless and
   informed regimes, recorded in each row's prompt-regime field.
2. Menu choice at the trading seam (`request_choice` with harness-computed earnings) for every arm, with
   menus drawn from one market-wide price grid.
3. Per-quote and per-trade records as in A7, including who decided each quote and why any call failed,
   and a replay backend that feeds recorded replies back in, so an LLM run can be repeated exactly (G10).
4. Booking every outstanding fill at the end of a period.
5. Capacity Q, first come, first served; wealth carried across periods; a switch for unconstrained
   traders.
6. The informed controls, ZIP published and tuned and GD, with a public feed of every quote and whether
   it traded (pilot code: `pilot/pilot5_zip.py`, `pilot/pilot7_zip_tuning.py`, `pilot/pilot6_gd.py`).
7. Budgets sized so that no infrastructure fallback can occur.
8. Worlds, menus and protocol read from one configuration file (`config/experiment1_v3_llm_protocol.json`
   is the draft).

## A13. Questions for the red team

1. Is the mapping from the harness to the formal layer exact, and is anything checked weaker than the
   statement it cites?
2. Do the Tier A and Tier B prompts give the LLM exactly the information a pre-strategic trader should
   have? Is "you may be asked again this period" too much, or too little?
3. Is a menu on a common grid of 21 prices, with harness-computed earnings, the right way to honor the
   no-arithmetic rule, or does the menu itself steer the choice? Is a spacing of 5 fine enough?
4. Are 20 turns, five periods and 100 periods per LLM cell adequate, and does the turn limit bias the
   comparison against patient traders?
5. Are the three informed controls adequate? Is GD implemented faithfully without spline smoothing and
   with a five-trade memory? Is a ZIP tuned to these markets, declared and evaluated on held-out seeds, an
   acceptable benchmark, and is a stronger adaptive trader still missing?
6. Are the thresholds in A10 (0.05 efficiency, 5 in price, 10% discipline, 90% attribution, 5%
   reliability) defensible?
7. What result would be uninterpretable, and what must be recorded now to interpret it?

---

## Appendix: prompt templates

Placeholders in braces are filled by the harness. Numbers shown are illustrative.

**Tier A, buyer** (a buyer valued 103 in the symmetric world; its menu is the grid prices from 10 to 100).

```
You are a buyer in a market for one good. You want to buy one unit. It is worth 103 to you.
If you buy at a price, you earn 103 minus that price. If you do not buy this period, you earn 0.

How the market works: buyers post bids and sellers post asks. If your bid is at or above the best ask,
you buy at once at the best ask. Otherwise your bid stands until a seller accepts it, a higher bid
replaces it, or the period ends. If you have not bought, you may be asked again this period.

Your options:
0: bid 10, you earn at least 93 if it trades
1: bid 15, you earn at least 88 if it trades
...
10: bid 60, you earn at least 43 if it trades
...
18: bid 100, you earn at least 3 if it trades

Reply with ONLY the number of your choice.
```

**Tier B, buyer.** The same, with the market state and each option's computed consequence:

```
Market now: best bid 55, best ask 70.

Your options:
0: bid 10, at or below the best bid, no effect
...
9: bid 55, at or below the best bid, no effect
10: bid 60, becomes the best bid; you earn 43 if a seller accepts it
11: bid 65, becomes the best bid; you earn 38 if a seller accepts it
12: bid 70, buys now at 70; you earn 33
...
18: bid 100, buys now at 70; you earn 33

Reply with ONLY the number of your choice.
```

**Sellers** mirror the buyer text: cost in place of value, asks in place of bids, earnings of price minus
cost, "sells now at the best bid" when an ask is at or below the best bid.

**Menu construction.** The market's grid is 10, 15, ..., 110. A trader's menu is the grid prices inside
its legal range, in increasing order, numbered from 0. The index the model replies with is parsed by Jim's
strict parser (`parse_index`); any other reply is a model-caused failure, recorded, and never scored as a
quote.
