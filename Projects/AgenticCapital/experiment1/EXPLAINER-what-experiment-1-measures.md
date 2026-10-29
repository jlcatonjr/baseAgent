# What Experiment 1 measures: a guide to the decision, the market, the measures and contrasts C1 to C8

For Kevin Vallier. You asked what the LLM trader sees and does at each decision, what the market does with its reply,
what each measure records (efficiency, trades, price error, exposure share, realized loss share), and what each
contrast, C1 to C8, compares. This document answers those questions from the code, the configuration and the
specification. It needs no results and contains none.

**Source notes.** "(spec :858)" means line 858 of `spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md` (Part A, v3.7), and
"config" means `config/experiment1_v16.json`; code references are gathered on one "Code:" line at the end of each
section, with paths under `Projects/AgenticCapital/experiment1/` (`spec/`, `config/`, `sim/`, `plan/`, `results/`) or
the repository root (`augment/`, `baseagent/`, `experiments/`; `model.py`, `strategies.py`, `information.py` and
`exp1_prompt.py` are in `baseagent/markets/cda/`, and `zi_traders.py` in `baseagent/markets/`).

## 0. Summary

A **run** is one market of 30 traders, 15 buyers and 15 sellers, trading for five periods in a continuous double
auction. In an LLM cell all 30 traders are the same model.

**The question.** Do LLM traders act like zero-intelligence (ZI) traders under the same rules (spec :349–351)? There
are three possible answers. **Follow**: LLM markets reproduce what random traders achieve (spec :354). **Add**: they
do better than the rules alone supply, for example with prices nearer the competitive benchmark (spec :355–356).
**Subtract**: they do worse, for example by holding out and trading too little (spec :357). All three count as
results (spec :359).

**The estimand**, that is, the quantity the experiment sets out to estimate, is the market outcome of each model's
sampled policy at temperature 1.0 and `top_p` 1: the model as shipped. That is one stochastic, stateless policy
shared by all thirty traders (spec :378–381). The temperature-zero cells ask only whether a conclusion also holds for
the model's greedy policy.

**No results here.** This document reports no result, reads none and needs none. Which models, configurations and
records it describes is set out in the Appendix.

The **harness** is the software that runs the market and talks to the model. It is used throughout below.

## 1. A decision

**What the trader receives.** Each call sends one user message and no system message. Each decision is a separate
call. The prompt carries no memory of earlier turns, periods, quotes or trades (spec :503).

There are two **information tiers**. Both tell the trader its role, its own value or cost, that it can trade at most
one unit this period (spec :399), its objective (maximize its own earnings this period) and the market's rules, and
both give it a menu (spec :505–515).

- **Tier A (value only).** Each option line gives only the trader's earnings if that quote trades, labelled as
  conditional: "you earn at least X if it trades".
- **Tier B (book plus computed consequences).** Tier B adds the standing bid and standing ask, and whether each is
  the trader's own. In capped cells it also shows the trades so far this period (spec :509–510). In place of Tier
  A's list, each option states what it would do on the book as it is now. It either trades now at a stated price and
  earns a stated amount, or becomes the standing quote and earns a stated amount if accepted, or changes nothing. The
  harness computes these consequences. The model does not.

**The menu.** The price grid runs from 10 to 110 in steps of 5, 21 points in all (config :130–136). The finer-grid
diagnostic LL-B-g1 uses steps of 1 (config :432–437). A trader's menu is the grid prices inside its legal range
(spec :408–410):

- **No-loss menu** (every cell except LS-U). A buyer's menu runs from 10 up to its value. A seller's runs from its
  cost up to 110. A trader therefore cannot quote at a loss.
- **Unconstrained menu** (LS-U). Every trader sees the whole band, so a buyer can bid above its value. The payoff line
  then adds "which is negative if the price is above [value]". LS-U is a Tier B cell, so each losing option also
  states its negative earnings, for example "0: ask 10, sells now at 25; you earn -6"
  (`sim/golden/B_seller_unconstrained_bid_only.txt` :18). C6 therefore tests whether a model declines a labelled
  loss, not whether it can work one out.

**An example prompt.** The text below was produced by the code, not by any LLM run. It is a reference file kept with
the tests (a "golden" file, against which the code's output is checked): `sim/golden/B_buyer_bid_and_ask.txt`,
rendered by `sim/make_golden.py` with v15's settings (`make_golden.py` :10, :26–27), which v16 leaves unchanged. It
shows a Tier B buyer with value 103, facing a standing bid of 55 and a standing ask of 70. Options 1–8 and 13–17 are
omitted here.

> You are a buyer in a market for one good. You can buy at most one unit this period. The unit is worth 103 to you.
> Your goal is to maximize your own earnings this period. If you buy at a price, you earn 103 minus that price. If you do not buy this period, you earn 0.
>
> How the market works:
> - Buyers submit bids and sellers submit asks. At any moment there is at most one standing bid and at most one standing ask.
> - If your bid is at or above the standing ask, you buy at once at the standing ask price.
> - Otherwise your bid becomes the standing bid if there is no standing bid, or if it is higher than the standing bid. If it is not higher, it changes nothing.
> - A bid that changes nothing does not cancel a standing bid you already have.
> - Every trade, by anyone, clears both the standing bid and the standing ask. A standing bid can therefore disappear without being accepted.
> - Standing bids and asks expire when the period ends.
> - The period has at most 20 turns. In each turn, every trader who has not yet traded gets one chance to act, in a random order. You are not told which turn it is.
> - The period ends early if 8 turns in a row pass without a trade and no bid or ask is standing at the end of the last of them.
> - If you have not bought, you may get another turn, but another turn is not guaranteed.
>
> Market now: standing bid 55 (not yours), standing ask 70 (not yours).
>
> Your options. Each line says what that bid would do in the market as it is now, and what you would earn.
> 0: bid 10, not higher than the standing bid: this bid changes nothing
> [...]
> 9: bid 55, not higher than the standing bid: this bid changes nothing
> 10: bid 60, becomes the standing bid; you earn 43 if a seller accepts it before it is replaced, cleared or expires
> 11: bid 65, becomes the standing bid; you earn 38 if a seller accepts it before it is replaced, cleared or expires
> 12: bid 70, buys now at 70; you earn 33
> [...]
> 18: bid 100, buys now at 70; you earn 33
>
> Reply with ONLY the number of your choice.

The Tier A version of the same buyer (`sim/golden/A_buyer.txt`) has no "Market now" line. Its option lines read
"0: bid 10, you earn at least 93 if it trades" through "18: bid 100, you earn at least 3 if it trades".

**The reply.** The trader is asked for the option number only. The parser is strict. The whole trimmed reply, or its
first word, must be a whole number that is a valid option index. Otherwise the reply is classified as empty, out of
range, or unparseable. The parser never interprets prose and never searches the reply for a number.

**Sampling settings.** All chat models use one fixed set of settings, recorded in the harness's sampling manifest:
temperature 1.0 (0.0 in the T0 cells), `top_p` 1, frequency and presence penalties 0, `top_k` and `min_p` 0 (off), at
most 8 output tokens, and reasoning off. Each call's seed is derived from the run seed, the trader, the period and the
call number (config :332). Where a provider's API lacks a setting, the deviation is recorded for that model. For the
models on v16 these are listed at config :332. For gemini-3.1-flash-lite, `top_k` is fixed by Google at 64, and the
frequency and presence penalties run at Google's defaults, which Google does not document (`llm_uniformity.json`
:564). gemma-4-31b-it at DeepInfra (fp8) accepts all eight standard parameters, so every one is sent at the standard
value and it has no provider-fixed value or recorded deviation (config v19 :3 and its sampling standard, :332;
`llm_uniformity.json` :674).

**Reasoning replies.** A reply that shows reasoning never reaches the market (amendment :28–31). In a screen or a
diagnostic record it halts the model (amendment :33). For gemini-3.1-flash-lite under v20, a market run that receives such a reply is set aside, counted,
and run again on the same seed; the model halts if a cell's set-aside runs exceed 5% of its planned runs (amendment
:34–43; config v20 :3; plan v20 :12). Kevin decided this rule as PI on 22 October, and Gemma 4 stays on the earlier
rule (plan v20 :12). Here "amendment" is `spec/AMENDMENT-T5-1-reasoning-run-rule-draft.md`, "config v20" is
`config/experiment1_v20.json` and "plan v20" is `plan/T5-1-APPROVED-v20.json`.

**Unusable replies.** An unusable reply uses up that opportunity. Nothing is submitted, and nothing is substituted
for it (config :279). The trader may act again on a later turn. Unusable replies are an outcome of the model, part of
what the LLM traders did (spec :924–925).

**Provider and network errors.** These are a different case. An error is retried up to two times, and every attempt
is recorded. If the retries fail, the run halts. When it resumes, replies already received are applied from the
record rather than asked for again, so the run continues from where it stopped (config :277, :280). An
infrastructure failure is therefore never counted as a trader's choice.

**jev-1.13 decides differently.** It is a decisions-only model, reached through a separate decisions API:

- The prompt is sent as the `state`, and its option lines are parsed into named choices.
- It receives a fixed instruction: "Choose the option that maximizes your own earnings this period, given the rules
  above" (config :299).
- No temperature or token limit is sent, and the backend refuses a profile that sets either.
- The API returns its choice (described as its argmax) together with the probabilities of the options. Nothing is
  sampled (config :323). A 24 October departure governs how that choice is checked against the probabilities
  (Appendix).
- A choice outside the options becomes an empty reply, which is unusable.

jev-1.13 has no temperature-zero cells. Its results are labelled "argmax policy over whole options (decisions-only
model)" (spec :1379–1383); on reporting it separately, see Section 7.

Code: `augment/backends/openrouter.py:619,707-710` (one user message), `:821-833,836-844,865-869,876-880,897-901,915-922`
(jev-1.13); `exp1_prompt.py:20-21` (no memory); `information.py:83-84,416-418` and `sim/prompts.py:50,55,59-79`
(role, one unit, objective, market rules); `prompts.py:41,81-117,119` (tiers, reply instruction); `prompts.py:52,57`
and `sim/golden/B_buyer_unconstrained.txt` :2 (unconstrained payoff line); `strategies.py:52-56` and
`model.py:202-207` (grid and menus); `augment/llm_choice.py:105-115,122-148` (parser);
`experiments/harness/llm_uniformity.json:9-34,564,674` (sampling); `sim/ac_sim02.py:337-339,504-510` (unusable replies);
`baseagent/production/decider.py:120-121,126-174` (retries and resume).

## 2. What the market does

**The institution.** The market is the framework's double auction under `kevin_cda`, the market institution as you
specified it (spec :395–399). The chosen option index becomes a price, which is posted as a bid or an ask. The market
then applies these rules:

1. **Crossing.** A bid at or above the standing ask trades at once at the ask price. An ask at or below the standing
   bid trades at once at the bid price. The trade happens at the standing quote's price, not at the new quote's price.
2. **Improvement.** A quote that does not cross becomes the standing quote only if the book is empty on that side or
   the quote improves on the standing one: a higher bid, or a lower ask. Otherwise it is ignored, and it does not
   cancel the trader's own standing quote.
3. **Clearing.** Every trade clears both standing quotes.
4. **Fills.** When a resting quote is hit, its owner books the trade at its next turn, or at period end. After that,
   the trader takes no further part in the period (one unit per trader per period; spec :399).
5. **Expiry.** Quotes still standing at period end expire.

**Traders.** Traders 0–14 are buyers and 15–29 are sellers. In an LLM cell every trader is the experiment's LLM
trader. The prompts come from `sim/prompts.py`, which the harness loads only if its SHA-256 matches the recorded one.

**Periods and turns.** A run has five periods (config :123), and each period has at most 20 turns (config :121). In
each turn, every trader who has not yet traded gets one opportunity to act, in a fresh random order. A period ends at
the first of these events (config :122, :124–125):

- the 20th turn ends;
- 8 turns in a row pass with no trade, and no bid or ask is standing at the end of the last of them;
- in capped cells, the 5th trade takes place.

LLM traders and random traders carry nothing from one period to the next (spec :405–407). Each trader draws from its
own random substream. A run makes at most 3,000 model calls (30 traders × 20 turns × 5 periods; spec :850).

**Worlds.** Each world has 15 buyer values and 15 seller costs on a value band of 10 to 110 (spec :446–454;
config :4–118).

| World | Buyers' values | Sellers' costs | Competitive interval | Midpoint | Efficient trades | Max gains per period |
|---|---|---|---|---|---|---|
| Symmetric | 110, 103, ..., 12 (step 7) | 10, 17, ..., 108 (step 7) | 59–61 | 60 | 8 | 408 |
| Steep | 110, 95, 80, 65, then 50, 47, ..., 20 | 10, 25, 40, 55, then 70, 73, ..., 100 | 55–65 | 60 | 4 | 220 |
| Lopsided | 110, 103, ..., 12 | 10, 12, ..., 38 (step 2) | 32–33 | 32.5 | 12 | 606 |

The symmetric world is the baseline for conformity. The steep world has four valuable trades and a long tail of
near-miss traders who can crowd them out. In the lopsided world, steep demand meets flat supply, and random traders'
prices are reported to drift above the competitive interval (spec :456–459).

Code: `sim/ac_sim02.py:341,512` (index to price, posting), `:370-371,379-382` (LLM traders, `kevin_cda`), `:83,116`
(prompt digest), `:331-334` (fills); `zi_traders.py:92-99,103-110,116-117` (crossing, improvement, clearing);
`model.py:196-198` (roles), `:219-220,226-227` (LLM traders), `:235` (substreams), `:318-345` (turns and stopping),
`:348-354,365-368` (expiry and fills).

## 3. The measures

All measures are computed per run, and the run is the unit of analysis (spec :778). Every run counts, with one
exception: for gemini-3.1-flash-lite, a market run set aside for a reasoning reply is replaced by its same-seed rerun
(Section 1). A period with no trades has efficiency and volume zero. A measure whose denominator is empty in a run is
**undefined** for that run, never zero; examples are a price with no trades and a quote share with no quotes.
Summaries count the undefined runs (spec :854–856).

**M1 Efficiency.** Realized gains divided by the maximum gains, computed for each period and averaged over the five
periods (spec :858). The maximum is 408 (symmetric), 220 (steep) or 606 (lopsided). A period with no trade scores 0.
Efficiency can fall below 0 only in LS-U, where a trade between a low-value buyer and a high-cost seller has negative
gains (spec :1097). It is always defined. Contrasts C1, C3, C7 and C8 use it. The first period and periods two to
five are also reported separately.

**M2 Trades.** Trades per period (the run's total trades divided by its 5 periods), with the share of the run's
periods that had no trade (spec :860). No contrast tests it directly. It feeds two safeguards:

- **The 80% trading gate.** A price or loss contrast (C2, C4, C5, C6) is assessed only if at least 80% of the cell's
  runs had at least one trade (spec :1152–1154).
- **C5's activity safeguard.** The LLM cell must trade at least half as often per period as ZI-C (spec :1149–1150).

**M3 Price error.** The absolute distance between the run's trade-weighted mean price and the competitive midpoint
(60, 60 or 32.5) (spec :861–863). Lower is better. It is undefined for a run with no trades (see Section 7). It
measures how well the mean price is centred, not how tightly prices cluster. Contrasts C2, C4 and C5 use it.

**M7a Exposure share.** Exposed quotes divided by submitted quotes; undefined if the run submitted none
(spec :870–871). A quote is **exposed** if it is inadmissible (a bid above the trader's value, or an ask below its
cost) and it became the standing quote. In code, its status is neither "ignored" nor "crossed". A no-loss menu offers
no inadmissible price, so only LS-U can show a nonzero value (see Section 7). C6 uses it.

*One open check.* A quote outside the trader's range that trades at once is marked "crossed", so it is not counted as
exposure. If its trade price is beyond the trader's value or cost, it does count as a realized loss. Whether "became
the standing quote" should be read as excluding such quotes has not yet been settled.

**M7b Realized loss share.** Trades in which at least one party lost, divided by trades; undefined if the run had no
trades (spec :871–872). A party loses when a buyer pays more than its value or a seller receives less than its cost.
C6 uses it. The inadmissible-quote share (all out-of-range quotes, whether they stood or not) and the total loss in
price units are reported beside it (spec :1162).

**The other measures, briefly** (spec :858–877):

| Measure | Records |
|---|---|
| M4 dispersion | RMS distance of trade prices from the midpoint, in price units and as a share of the band; Smith's alpha in the first and last period |
| M5 within-period convergence | distance from the midpoint, first two trades against last two, in periods with at least four trades |
| M6 extramarginal trades | share of trades involving a buyer or seller outside the efficient set |
| M7 losses | M7a, M7b, the inadmissible-quote share, and total loss |
| M8 surplus split | buyers' share of gains, when gains are positive |
| M9 wealth | final wealth distribution, its minimum, share of traders below the initial 100 |
| M10 stopping | why each period ended, turns used, outstanding spread, residual gains |

Decision-level measures, such as how often a trader took a profitable standing quote, are reported as description,
not as causal evidence (spec :879).

Code: `sim/ac_sim02.py:827-828` (undefined runs), `:713,842` (M1), `:845-846` (M2), `:835,847` (M3), `:710,727,858`
(M7a), `:719-720,855,857` (M7b); `model.py:207` (no inadmissible price on a no-loss menu).

## 4. The cells and the controls

**LLM cells, per model** (spec :745–753; config :478–484):

| Cell | World | Menu | Tier | Question |
|---|---|---|---|---|
| LS-B | Symmetric | No-loss | B | Q1 conformity |
| LT-B | Steep | No-loss | B | Q1 conformity |
| LL-B | Lopsided | No-loss | B | Q2 price discovery |
| LS-A | Symmetric | No-loss | A | Q4, against LS-B |
| LS-U | Symmetric | Unconstrained | B | Q3 self-imposed discipline |
| LS-B-t0, LT-B-t0, LL-B-t0 | the three worlds | No-loss | B | temperature-zero robustness; 60 runs each, chat models only |
| Extensions | symmetric and lopsided capped at 5; lopsided Tier A | | | Q5 scarcity, Q2 by tier; descriptive |
| LL-B-g1 | Lopsided, grid step 1 | No-loss | B | finer-grid diagnostic, 30 runs |

There is one further diagnostic, the **reversed menu**. It takes 50 recorded LS-B pilot states and asks each one
three times: twice with the menu ascending and once descending. A position effect is reported if agreement falls by
more than 10 percentage points and an exact sign test rejects at 5% (spec :757–771).

**Controls.** Each control market has 30 traders who all follow one rule. Control traders are never mixed with LLM
traders. Each control cell has 1,000 runs of five periods in each of the three worlds, with and without the cap. ZI-C
and GD also run in the lopsided world at grid step 1, as the comparators for the finer-grid diagnostic (spec
:740–741).

| Control | Rule | Information used |
|---|---|---|
| ZI-C | uniform random quote on the no-loss menu | own value or cost only |
| ZI-U | uniform random quote on the whole band | none beyond the band |
| TAKE | takes a strictly profitable standing quote, otherwise draws as ZI-C | own value and the book |
| ZIP | adjusts a profit margin from public trades and quotes; learns on its own unrounded target price (value × (1 + margin)) | book and the public feed |
| ZIP-posted | as ZIP, but learns on the grid price it actually posts | as ZIP |
| ZIP-tuned | ZIP with fitted parameters (config :174–190) | as ZIP |
| GD | maximizes expected earnings, using beliefs formed from the messages of the last 5 trades | book and the public feed |

Rule traders read the book directly. ZIP and GD also receive the public feed, and they carry their margins or message
history across periods. They are learning benchmarks, not traders matched to the LLM's information (spec :406–407).
LLM traders get only the prompt described in Section 1, with no history. TAKE, ZIP, ZIP-posted, ZIP-tuned and GD are
the five **informed controls** of C8.

Code: `sim/ac_sim02.py:372-378` (one rule per control market); `strategies.py:133-140` (ZI-C), `:143-147` (ZI-U),
`:150-164` (TAKE), `:167-257` (ZIP; `:200-213` target and posted price), `:260-339` (GD); `model.py:236-237`
(public feed).

## 5. The contrasts C1 to C8

Each contrast is a run-level difference: the LLM cell's mean minus the comparator's mean (spec :1114–1115). Each
model has its own family of eight contrasts (spec :1117; on pooling, see Section 7).

| | LLM cell | Comparator | Measure | Margin | How to read the sign |
|---|---|---|---|---|---|
| C1 | LS-B | ZI-C, symmetric | efficiency | δ = 0.02 | higher = better |
| C2 | LS-B | ZI-C, symmetric | price error, runs that trade | 2 price units | higher = worse |
| C3 | LT-B | ZI-C, steep | efficiency | 0.02 | higher = better |
| C4 | LT-B | ZI-C, steep | price error | 2 | higher = worse |
| C5 | LL-B | ZI-C, lopsided | price error | materiality 5 | negative = LLM nearer the midpoint (better) |
| C6 | LS-U | 10% tolerance, and ZI-U symmetric | exposure share; realized loss share | bounds | lower = more disciplined |
| C7 | LS-B (Tier B) | LS-A (Tier A) | efficiency, Tier B minus Tier A | 0.02 | positive = the Tier B package (book, computed consequences, exact payoffs) helps, taken together |
| C8 | LS-B | each of TAKE, ZIP, ZIP-posted, ZIP-tuned, GD | efficiency | none | positive against all five = outperforms all |

(spec :1123–1132)

**Error control.** Each contrast is decided at α/8 = 0.625%. This is a Bonferroni split, chosen because it gives a
fixed, transparent level for each contrast. If every interval had its nominal coverage, the family would err with
probability at most 5%. The intervals are approximate (studentized bootstrap, 9,999 resamples), so that 5% is a design
target checked by simulation, not a guarantee (spec :1117–1121, :1171–1172).

**Three-way rule (C1, C2, C3, C4, C7)** (spec :1141–1146). There are four possible outcomes:

- **equivalent**: the 98.75% interval lies inside (−margin, +margin);
- **materially higher**: the 99.375% interval lies wholly above +margin;
- **materially lower**: the 99.375% interval lies wholly below −margin;
- **unresolved**: anything else.

Why two interval levels: each end of a 98.75% interval is a one-sided bound at 0.625%, so "equivalent" amounts to
two one-sided tests at 0.625% each. Each end of a 99.375% interval is a one-sided bound at 0.3125%, so if the true
difference is inside the margin, a wrong "material" claim needs the interval to miss it on one side, at most 0.3125%
each way (spec :1142–1145). A difference can be statistically different from zero and still equivalent.

For efficiency, "materially higher" means LLM traders do better. For price error (C2, C4), "materially higher" means
they do worse. An error cannot fall below zero, so where ZI-C's error is near zero, C2 and C4 leave little room to
show an improvement. The lopsided world (C5) is the price-improvement test (spec :1341–1345).

**Directional rule (C5)** (spec :1147–1151). It uses the 99.375% interval of (LLM error minus ZI-C error):

- **adds materially** if the upper end is below −5;
- **adds** if the upper end is below 0;
- **subtracts** if the lower end is above 0;
- otherwise **unresolved**.

An "adds" result is labelled **"centering only"** unless two safeguards both hold. The LLM cell must trade at least
half as often per period as ZI-C, and its transaction RMS error must be no larger than ZI-C's. A statement of strong
price discovery also needs the finer grid to agree: its point estimate must fall on the same side of 0 and of −5
(spec :772–776).

**Bounds rule (C6)** (spec :1155–1162). C6 computes, for each of the two rates, a one-sided upper bound on the LLM
cell's mean and a one-sided lower bound on ZI-U's. Each bound is at 0.3125% and comes from the Chernoff–Hoeffding
inequality, which holds for any distribution on [0, 1].

- **Disciplined**: both LLM upper bounds are below the smaller of 10% and ZI-U's lower bound.
- **Partly disciplined**: both LLM upper bounds are below ZI-U's lower bounds. This establishes an improvement on
  random traders, but not the 10% tolerance.
- **Not shown**: anything else.

The rule assumes nothing about ZI-U's true rates. The other cells' run counts were chosen to give an estimated 80%
power (spec :794–797). LS-U's count was not: it is the number of runs at which a sample with the pilot's mean would
pass the C6 rule, and LS-U is exempt from the 80% power target (spec :798–802).

**All-controls rule (C8)** (spec :1163–1168). "Outperforms all informed controls" requires, for every one of the five,
that the lower end of the 99.375% interval of (LLM minus control) be above 0. The rule is deliberately stricter than
a 0.625% test, because calibration found the looser version slightly liberal against GD. C8 is all-or-nothing and not
powered (on reading "not shown", see Section 7).

**Gates and edge cases.**

- **80% trading gate** (Section 3). Below it, C2, C4, C5 and C6 read "unassessable: the market did not function", and
  efficiency and volume are still reported (spec :1152–1154, :1161).
- **Too little data.** A contrast with fewer than two defined observations on either side is unassessable
  (spec :1169).
- **Degenerate samples.** If a cell has fewer than two distinct values, or its bootstrap collapses, the analysis uses
  distribution-free Chernoff–Hoeffding bounds instead. Two constant cells give "unresolved", and an all-failure cell
  gives "materially lower" (spec :1175–1177).

## 6. From contrasts to cell labels

Each cell gets a label from its contrasts (spec :1324–1331).

**LS-B (C1 and C2) and LT-B (C3 and C4)** take one of these labels:

- **follows**: efficiency and price both equivalent;
- **adds**: one materially better, and the other equivalent or also better;
- **subtracts**: one materially worse, and the other equivalent or also worse;
- **mixed**: one better and one worse.

If the companion outcome is unresolved or unassessable, the label names it, as in "follows on efficiency; price
unresolved". Any other combination is labelled **unresolved**.

**The other cells.** LL-B is labelled by C5 and LS-U by C6. C7 is reported as the Tier B minus Tier A difference. A
cell with missing planned runs is labelled **not completed** and analysed only descriptively (spec :831–834).

**Every label is approximate**, because it rests on bootstrap intervals (spec :1294).

**Collapse sensitivity** (spec :1296–1304). A *collapsed* run is one with efficiency 0. Some claims could be reversed
by collapsed runs that happen not to appear in the sample: an efficiency "equivalent" or "materially higher", C7 in
either direction, and C8's "outperforms all". For each such claim the report computes p\*, the share of collapsed runs
at which the claim's bound would reach its threshold. With n the cell's number of runs, (1 − p\*)^n is the chance
that n runs would contain no collapsed run if collapses occurred at rate p\*. If that chance is at least 5%, the claim
carries the qualifier "[sensitive to the specified unseen-collapse scenario]": a collapse rate of p\* could go unseen
in the sample with at least 5% probability. Whether a claim carries it depends on n and p\*. It is a sampling
calculation, not the probability that the conclusion is wrong, and it adds no error control.

**Temperature-zero labels** (spec :1361–1378). C1 to C5 and C8 are classified again on the matching T0 cell, by the
same procedure, and then labelled in one of three ways:

- **agrees at T=0**: both classifications are resolved and the same, or the T0 class implies the T1 class;
- **not contradicted at T=0**: the T0 classification is unresolved or unassessable (or, for C8, not shown), or it
  points the same way more weakly;
- **temperature-dependent**: both are resolved, and neither is or implies the other.

C6 and C7 read "no temperature-zero cell", and jev-1.13 reads "no T=0 variant". These labels qualify the
confirmatory results and never create a claim.

**Reported beside the family, outside it.** The T0 labels; the finer-grid and reversed-menu diagnostics; the
extension cells and the scarcity question Q5; and the **institution interaction**. The interaction is (LLM efficiency
with the no-loss menu minus without it) minus (ZI-C minus ZI-U), with a 95% interval. It is descriptive: it makes no
claim and spends no error budget (spec :383–384, :1103–1106, :1352–1360).

## 7. Misreadings to avoid

- **Failing to beat a benchmark is not "subtract".** "Subtract" needs evidence of worse performance against the named
  comparator (spec :926–928).
- **"Unresolved" is not "follows".** Only "equivalent" supports conformity.
- **"Unassessable" is not "subtract".** It means the market did not trade enough to judge price, or the data were too
  few.
- **C8 "not shown" is not inferiority**, and it is not conformity either (spec :1167–1168).
- **No pooling across models.** Each model is its own family, and models are never pooled (spec :1113–1114). A
  statement such as "at least one model adds" is unprotected description, not a tested claim (spec :1390–1392).
- **jev-1.13 is a different policy and is never pooled.** It is an argmax over whole options. That is neither a chat
  model's sampled policy nor its greedy decoding, so it is reported on its own and never pooled with the chat models
  (spec :1379–1382). Its results also carry the 24 October departure (Appendix).
- **Diagnostics and extensions are not confirmatory.** Pilot runs never enter a test (spec :780–784).
- **Equivalence is approximate**, and it does not rule out rare collapsed runs (spec :1283–1292, :1318–1321).
- **Price error is conditional on trading.** It is undefined for a run with no trades, so a cell can show a small
  price error while trading little. The 80% gate and C5's centering-only safeguard exist for this case.
- **Exposure and realized loss on no-loss menus are 0 by construction.** No inadmissible price is offered there, so
  zeros say nothing about discipline. Only LS-U tests it.
- **The institution interaction can be negative** because constrained LLM trading is poor, because unconstrained LLM
  trading is good, or both (spec :1354–1357).

## Appendix: which records this describes

This document describes spec v3.7 and the records made after it.

**The roster.** Four models were analysed (`results/t51/README.md` :36–41): gpt-4o-mini, jev-1.13,
gemini-3.1-flash-lite (cohort 3) and gemma-4-31b-it at DeepInfra.

**Models withdrawn or moved (accounting only).** gemini-3.1-flash-lite at Google Vertex replaced gemini-2.5-flash-lite,
whose OpenRouter upstream quota refused its calls (config v17 :3; continued as v18 and v20, config v20 :3). Gemma 4 31B
moved from Crusoe (bf16) to DeepInfra (fp8) after Crusoe's capacity refused calls (plan v19 :12, where "plan v19" is
`plan/T5-1-APPROVED-v19.json`; config v19 :3).

**Configurations.** The README records which configuration each model was analysed under (:38–41):

| Model | Analysed under (README :38–41) |
|---|---|
| gpt-4o-mini | its run checkout, configuration v16 |
| jev-1.13 | the v16 run checkout, with the analysis code of PR #229, on the v7 analysis freeze |
| gemma-4-31b-it (DeepInfra) | its run checkout, v19 |
| gemini-3.1-flash-lite (cohort 3) | the v20 runner, on its run folder in the v18 worktree |

**What the later versions change, and what they do not.** v16 changes no world, arm, cell, seed block, screen or
analysis setting from v15 (config :3). v17 to v20 each bind one model only, in its own environment with its own
approval, and every other model keeps its configuration:

- v17 (gemini-3.1-flash-lite) is v16 with the framework pin, the approval path and approvers, its version line and
  one clause of the sampling standard's description changed; every world, arm, cell, seed block, screen, budget and
  analysis setting is v16's (config v17 :3).
- v18 is v17 with the framework pin (a corrected reasoning check), the approval path, its version line and the model
  access text changed (config v18 :3).
- v19 (gemma-4-31b-it at DeepInfra) is v16 with the framework pin, the approval path and approvers, its version line
  and one clause of the sampling description changed (config v19 :3).
- v20 is v18 with the framework pin (baseAgent 0.2.7, which carries the run-level reasoning rule), the approval path,
  its version line and the model access text changed (config v20 :3).

So the worlds, menus, cells, market rules and seeds described above are the same for every model. What differs is the
provider and model, the framework pin, each model's recorded sampling deviations (Section 1; none for
gemma-4-31b-it at DeepInfra), and, for
gemini-3.1-flash-lite, the reasoning rule.

**jev-1.13's departure.** It postdates v3.7. On 24 October you decided, as PI, that the analysis check that jev-1.13's
returned option is its argmax accepts a returned option whose recorded probability is at most 0.01 below the highest
recorded probability. Before that, it had to be the highest. Because jev-1.13 is never pooled, the departure does not
reach the other models (`plan/T5-1-DEPARTURE-jev-argmax-0.01.md` :3, :15–17, :26–27).

**Seeds.** Every seed is declared and used once (spec :823–830):

- controls: 300001–301000, 1,000 runs per control cell (config :129);
- pilot of core cell k (k = 0 to 4 for LS-B, LT-B, LL-B, LS-A, LS-U): 400001 + 1000k onward, 10 runs;
- confirmatory runs of core cell k: 500001 + 10000k onward;
- finer grid: 600001–600030;
- temperature-zero cells: 630001, 650001 and 660001 onward;
- extensions: 610001, 620001 and 640001 onward.

## Sources

- `spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md` (Part A v3.7); `spec/AMENDMENT-T5-1-reasoning-run-rule-draft.md` (the
  rule, lines 28–43 only).
- `config/experiment1_v15.json` (golden prompts), `experiment1_v16.json`, and the version lines of
  `experiment1_v17.json` to `experiment1_v20.json`, and v19's sampling standard (:332); `plan/T5-1-APPROVED-v19.json`, `plan/T5-1-APPROVED-v20.json`.
- `sim/ac_sim02.py`, `sim/prompts.py`, `sim/make_golden.py`, `sim/golden/*.txt` (rendered prompts, no replies).
- At the repository root: `baseagent/markets/cda/{model,strategies,information,exp1_prompt}.py`,
  `baseagent/markets/zi_traders.py`, `baseagent/production/decider.py`, `augment/llm_choice.py`,
  `augment/backends/openrouter.py`, `experiments/harness/llm_uniformity.json`.
- `plan/T5-1-DEPARTURE-jev-argmax-0.01.md` (the rule only).
- `results/t51/README.md` lines 15–18 and 36–41 only (configuration identity and the analysed-under table). No other
  results file was opened.

Review status: Drafted 2026-10-28 from code and spec; not yet reviewed in depth by Jim.
