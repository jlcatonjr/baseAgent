# Experiment 1: is each period a complete run? An audit of the period structure, the features and the reports

**Draft for Jim, 28 November 2026. Written by Claude from the code, the configuration, the specification and the
released T5-1 run records. Not yet reviewed by Jim, Kevin or John.**

## 1. Answers

**Is the model misspecified?** No: it is correctly specified for its registered estimand. Whether that estimand
is the one you want is your judgment, not a finding of this audit. The estimand is the market
outcome of a *stateless* policy. Every call is independent, and the prompt carries no memory of earlier turns,
periods, quotes or trades (spec A3, A5; `exp1_prompt.py:20-21`). A stateless trader cannot learn from one period to
the next, so a run cannot converge over periods. What the records show is what that design predicts:

- prices converge **within** each period (M5 is positive in 22 of the 24 confirmatory cells where it is defined);
- every period starts again from the same state;
- nothing trends **across** the five periods (Section 4).

The random controls ZI-C and TAKE show the same pattern. The learning controls, ZIP and GD, do converge across
periods. So the pattern you saw is real, and it is the correct behaviour of the specified model. It is not a defect.

It does show a limit, which the specification and the paper already declare: Experiment 1 cannot say whether LLM
markets converge over time as Smith's (1962) human markets did, because its LLM traders are given nothing to learn
from (spec A11, "not in this round: ... a memory tier"; manuscript §3.12). If long-run convergence is the question
you want answered, it needs a new treatment with history in the prompt. Shortening the runs would not supply it.

**Can each period be treated as a complete run?** For the stateless arms (the LLM cells, ZI-C, ZI-U and TAKE), the
evidence is consistent with it, though it does not prove it. The code resets everything that affects a decision at
each period boundary. In the data:

- a run's first period does not differ from its later four in any cell beyond chance (2 of 39 LLM cells at |z| > 1.96,
  where about 2 are expected);
- the within-run correlation of periods' efficiency, pooled over the confirmatory cells, is ρ = 0.000 (95% CI −0.018
  to 0.019).

A single cell is much less precise. Most cells' upper 95% bounds lie between 0.02 and 0.19, which cannot rule out a
design effect of up to about 1.8 in some of them.

Three qualifications apply:

1. It holds for **efficiency (M1) and volume (M2)**, which are plain means over periods. Price error (M3) is the
   absolute value of a pooled mean price, and the loss shares (M7) are pooled ratios. For those, a period-level
   version is a different quantity, not the same quantity counted more finely (Section 5).
2. It does **not** hold for ZIP and GD. They carry margins and message histories across periods, and their periods
   are strongly correlated within a run (correlation up to 0.63, design effect up to 3.5).
3. The LLM evidence is indirect, because the per-period LLM records sit in journals that are not on this machine.
   A direct check from the journals is the first next step (Section 8).

**Should runs be one period long?** No. Five-period runs give the same information per call as one-period runs: with
independent periods, a run's mean is simply the average of five independent draws. Shortening them would do four
things, none of them useful:

- save no calls at equal precision;
- remove the only within-run check that periods are exchangeable;
- remove the learning controls' later periods, and with them the comparators C8 now uses;
- change the registered design after the data are in.

**How much faster?** Shortening runs saves essentially nothing: the call count at equal precision does not change,
and neither does throughput at a given parallelism. Any saving would come from two places where the run count itself,
not its variance, sets a cell's size: the 60-run floor (LL-B) and C6's distribution-free bound (LS-U). Exploiting
them saves **at most about 17% of confirmatory spend ($73 of $426), or 9% of calls**, on Experiment 1's costs. That
figure is an upper bound that rests on two untested conditions (Section 6):

- **LS-U, $55 of the $73.** Most of this is probably available without changing the unit, by using a variance-aware
  bound at the run level. Taking it at the period level needs a direct check, from the journals, that the loss and
  exposure shares are independent within a run.
- **LL-B, $18 of the $73.** This needs a simulation showing that C5 and its bootstrap still work at 12 runs. A
  period-level analysis clustered by run would have only 12 clusters, and that may fail.

The cells sized by power (LS-B, LT-B, LS-A) would not change. For Experiment 1 as run, nothing needs re-running. The
run-level analysis is valid, and the pooled ρ of 0.000 is consistent with its losing little or no precision to a
period-level one.

## 2. What was checked, and the limits

- **Code.**
  - `baseagent/markets/cda/model.py`: the period loop, roles, substreams and wealth.
  - `strategies.py`: per-trader state.
  - `exp1_prompt.py` and `sim/prompts.py`: the prompt's inputs.
  - `augment/backends/openrouter.py:181-189`: the per-call seed.
  - `sim/ac_sim02.py:649-735, 826-874`: the period and run measures.
- **Design.**
  - Spec Part A v3.7: A3, A5, A6, A7, A9 and A11.
  - `config/experiment1_v16.json`.
  - The approved plans `results/t51/*/plan_c*.json`.
- **Reports audited.**
  - `EXPLAINER-what-experiment-1-measures.md` (28 October).
  - `paper/manuscript.Rmd` (18 November): §3.8, §3.12, A.3, A.8 and D.2.
  - Spec Part A v3.7.
- **Data.**
  - The v16 control record, `results/controls_v16_runs.jsonl.gz` (44,000 runs with per-period records).
  - The five analysed models' `results/t51/<model>/runs.jsonl`, in the analysed cohort (gpt-4o-mini 1, jev-1.13 1,
    gemini-3.1-flash-lite 3, gemma-4-31b-it-deepinfra 1, gpt-6-luna 2): 2,983 confirmatory runs, 540 robustness runs
    and 150 finer-grid runs.
  - These records reached `main` after the last paid run (83ef424d, cf752fc0), so D9 allows an agent to read them.
- **Limit.** An LLM run record holds run-level measures and two splits: period 1 against periods 2 to 5 (`eff_first`,
  `eff_later`) and Smith's alpha in the first and last periods. The per-period LLM records are in the journals, held
  in `../agtData`, which is not on this machine. The within-run correlation for LLM cells is therefore estimated
  from corr(period 1, mean of periods 2–5). Under exchangeable periods that correlation equals 2ρ/√(1+3ρ), and the
  report inverts it to get ρ. The controls' ρ is measured directly.
- **Reproduce.** `python3 -I period_audit.py <path to experiment1> period_audit.json`, from this folder. The script
  only reads. Its output, `period_audit.json`, includes the ρ intervals (`rho_ci95`, `rho_pooled_confirmatory_excl_artefact`), the run caps and the Section 6 savings scenario (`savings_scenario`).

## 3. Feature register: definitions, identification and period behaviour

Each feature is defined from the code. Each row gives where the feature is identified, what it does at a period
boundary, and whether the reports describe it correctly. The period behaviour codes are:

- **R**: reset at each period;
- **C**: carried across periods;
- **X**: compares periods;
- **W**: within a period.

### 3.1 Market institution and schedule

| # | Feature | Definition (as coded) | Identified at | Period | Reports |
|---|---|---|---|---|---|
| F1 | Institution `kevin_cda` | Continuous double auction with one standing bid and one standing ask. A crossing quote trades at the standing quote's price. A non-crossing quote stands only if it improves its side. Every trade clears both sides. | spec A3; `zi_traders.py:92-117` | R (book) | Accurate in all three. |
| F2 | Roles | Traders 0–14 are buyers and 15–29 sellers, one value or cost each, fixed for the run. | `model.py:248-250` | Same in every period | Accurate. |
| F3 | Worlds | Symmetric, steep and lopsided schedules on the band 10–110. Midpoints 60, 60 and 32.5; maximum gains 408, 220 and 606. | spec A4; config :4-118 | Same in every period | Accurate. |
| F4 | Units | One unit per trader per period. A trader that has traded is inactive for the rest of the period. | spec A3 | R | Accurate. |
| F5 | Turns | At most 20 turns. Every active trader acts once per turn, in a fresh random order. | `model.py:388-415` | R (the order is redrawn each turn from the continuing model stream) | Accurate. |
| F6 | Stopping | The period ends at the 20th turn; or after 8 turns in a row without a trade with the book empty; or, in capped cells, at the 5th trade. | config :121-125 | R | Accurate. |
| F7 | Periods per run | Five. Quotes expire at period end, and outstanding fills are booked. | config :123; `model.py:416-424` | Boundary | Accurate. It is the subject of this audit (Section 4). |
| F8 | Grid and menus | Spacing 5 (finer-grid cell: 1). The no-loss menu is [lowest cost, value] for a buyer and [cost, highest value] for a seller; the unconstrained menu (LS-U) is the whole band. | `strategies.py:56-60`; `model.py:255-263` | Same in every period | Accurate. |
| F9 | Wealth | Starts at 100 and accumulates each period's earnings. Accounting only: no trader and no prompt reads it. | spec A3; `model.py:334-335` | **C**, without feedback | The Explainer omits it from "carries nothing" (R4 below). The manuscript (A.3) states it correctly. |
| F10 | Capacity cap | At most 5 trades per period, first come, first served (capped extensions and controls only). | spec A3 | R | Accurate. |

### 3.2 Traders

| # | Feature | Definition | Identified at | Period | Reports |
|---|---|---|---|---|---|
| F11 | LLM trader | One user message per decision, holding role, value or cost, objective, rules and menu, plus the book under Tier B. The prompt has no quote or trade history input. The reply is an option index. | `exp1_prompt.py:15-21`; `sim/prompts.py` | **R: stateless** | Accurate ("carries nothing", "no memory"). |
| F12 | Tier A / Tier B | A: value-conditional option lines. B: the standing quotes, own-quote flags, computed consequences, and trades so far in capped cells. | `prompts.py:41,81-117` | R (trades so far counts this period only) | Accurate. |
| F13 | Sampling | Temperature 1.0 (0 in the T0 cells), top-p 1, at most 8 tokens, no reasoning. Per-call seed = sha256([run seed, trader, **period**, call number]), truncated to 31 bits. | `openrouter.py:181-189`; `llm_uniformity.json` | R: the period is in the seed, so no period reuses another's seeds | Accurate. The Explainer correctly lists period among the seed inputs. |
| F14 | Unusable reply | Uses up the opportunity, with nothing substituted. | `ac_sim02.py:337-339` | R | Accurate. |
| F15 | Infrastructure failure | Retried twice. If retries fail, the run halts and later resumes from its journal. | `decider.py:120-174` | No effect on the market | Accurate. |
| F16 | jev-1.13 | A decisions API that returns the argmax and the option probabilities, under the 24 October departure (one reporting unit). | config :299, :323 | R: stateless | Accurate. |
| F17 | ZI-C / ZI-U | A uniform draw from the no-loss or the unconstrained menu. | `strategies.py:137-147` | **R: no state** | Accurate. |
| F18 | TAKE | Takes a strictly profitable standing quote; otherwise draws as ZI-C. | `strategies.py:154-168` | **R: no state** | Accurate. The Explainer's period sentence names only the "LLM traders and random traders"; TAKE should be named too (R4). |
| F19 | ZIP, ZIP-posted, ZIP-tuned | Profit-margin learners on the public feed. Margins persist across periods. | `strategies.py:171-261` | **C: learns** | Accurate ("learning benchmarks"). The data confirm the learning (Section 4.1). |
| F20 | GD | Expected-earnings maximiser on a belief built from the last 5 trades' messages. The history persists across periods. | `strategies.py:264-343` | **C: learns** | Accurate. |

### 3.3 Randomness and seeds

| # | Feature | Definition | Period | Reports |
|---|---|---|---|---|
| F21 | Run seed | One declared seed per run, used once (controls 300001+, pilot 400001+, confirmatory 500001 + 10000k, and so on). | Run level | Accurate. |
| F22 | Model stream | The turn order is drawn from the model's own random stream, which continues across periods: successive draws from one generator, not reused draws. | C (position only) | Not stated. Harmless for independence; worth one clause (R4). |
| F23 | Trader substreams | One substream per trader, continuing across periods. | C (position only) | Accurate ("its own random substream"). |

### 3.4 Measures (spec A7; per run, and the run is the unit, spec A6 :778)

| # | Measure | Definition (code) | How periods enter | Reports |
|---|---|---|---|---|
| M1 | Efficiency `eff` | Mean over the 5 periods of the period's gains over the world's maximum gains. | Linear mean of periods | Accurate. |
| M1a | `eff_first`, `eff_later` | Period 1; mean of periods 2–5. | **X** | The reports state the definition but not the reading. For a stateless arm it is a stationarity check, equal in expectation. For ZIP and GD it is a learning measure (R1). |
| M2 | Trades per period; zero-trade share | Total trades over 5; the share of periods with no trade. | Linear | Accurate. |
| M2a | `traded` | 1 if the run traded at all. Feeds the 80% gate. | Run-level OR | Accurate. At period level the gate would be a different, stricter rule (Section 5). |
| M3 | Price; price error | The trade-weighted mean price over all of the run's trades; its absolute distance from the midpoint. Signed error and distance to the interval go with it. | **Pooled, then absolute value: not additive over periods** | Accurate. Missing: a period-level price error is a different estimand (R5). |
| M4 | RMS error; `rmsd_band`; Smith's alpha first and last | Trade-weighted RMS of trade prices about the midpoint; the same over the band; 100 × the period RMS deviation over the midpoint, in period 1 and period 5. | Pooled; **X** for alpha | The definition is accurate (manuscript A.8 clarification). The reading is missing: in Smith (1962) a falling alpha across periods is the learning signature. Here it is expected to be flat for stateless arms (R2). |
| M5 | `convergence` | Mean over periods with at least 4 trades of (the mean distance of the first two trades from the midpoint minus that of the last two). Positive means later trades are nearer the midpoint. | **W**: averaged within periods | The Explainer omits the sign and the averaging. The manuscript says "within-period convergence" without saying what produces it (R3). |
| M6 | Extramarginal share | Trades involving a buyer or seller outside the efficient set, over trades. | Pooled ratio | Accurate. |
| M7a | Exposure share | Inadmissible quotes that became standing, over submitted quotes. | Pooled ratio | Accurate. The open check on "crossed" quotes remains open (Explainer §3). |
| M7b | Realized loss share; inadmissible share; loss magnitude | Loss-making trades over trades; out-of-range quotes over quotes; total loss in price units. | Pooled ratio; sum | Accurate. |
| M8 | Buyer share | The buyers' gains over total gains, when gains are positive. | Pooled ratio | Accurate. |
| M9 | Wealth | Final wealth: minimum, maximum, and the share of traders below 100. | **C** (cumulative) | Accurate. The only run-cumulative outcome; it never feeds back. |
| M10 | Stopping | The shares of periods ending at capacity, by quiescence or at the turn limit; mean turns; residual gains; spread. | Linear | Accurate. |
| D1 | Decision measures | `take_rate`, `take_null`, `claim_gap`, `no_quote_share`, opportunities and quotes per period. | Pooled over the run | Accurate; descriptive (spec :879). |

### 3.5 Analysis

| # | Feature | Definition | Period dependence | Reports |
|---|---|---|---|---|
| A1 | Unit | The run: five periods are one observation (spec A6 :778). | Treats periods as clustered | Valid. With ρ ≈ 0 it is also efficient for M1 (Section 5). |
| A2 | C1–C5, C7 | Run-level differences of cell means, studentized bootstrap, at α/8. | Through the run-level variance | Accurate. |
| A3 | C6 | One-sided Bernoulli-KL (Chernoff–Hoeffding) bounds on run-level shares in [0, 1]. These do not use variance. | **Here the unit matters** (Section 6) | Accurate. |
| A4 | C8 | LS-B against each informed control's five-period mean efficiency. | **The controls' learning enters**: their mean includes period 1, before they have learned | Accurate. The consequence is not stated (R6). |
| A5 | Floor and planning | At least 60 runs per cell; otherwise the first size on the grid with 80% simulated power; C6 by attainment. | Floor counted in runs | Accurate. The floor, not power, sets LL-B in every model (Section 6). |
| A6 | Gates, collapse sensitivity, T0 labels, institution interaction | The 80% trading gate; p\* for unseen collapsed runs (a run with efficiency 0, meaning all five periods empty); T0 relabelling; the descriptive interaction. | Run-level | Accurate. A collapsed *run* is rarer than a collapsed *period*; a period-level design would redefine p\*. |

### 3.6 What "stateless" means, and what changes around a stateless trader

**The definition.** A stateless trader keeps no memory. Each decision is a fresh draw from a policy whose only
argument is what the trader observes at that moment. Nothing it saw, did or earned earlier is retained or shown back
to it (`baseagent/markets/cda/exp1_prompt.py:9-21, 64-77`). The observation is:

| Input | Tier A | Tier B | Changes within a period? | Changes across periods? |
|---|---|---|---|---|
| Role, own value or cost | yes | yes | no | no |
| Menu (legal grid prices), rules text (turn limit, quiet rule, cap) | yes | yes | no | no |
| Standing bid and ask, and whether each is its own | no | yes | **yes**: every quote and trade | reset to empty |
| Trades so far this period | no | capped cells only | **yes** | reset to 0 |
| Turn number, other traders' quotes, past trades, own earnings or wealth | no | no | not shown | not shown |

The per-call seed varies with the call number, so even identical prompts get independent samples. A Tier A trader's
prompt is the same at every decision of the run. Its choices are therefore independent draws from one fixed,
model-specific distribution over its menu: structurally a ZI trader with a non-uniform distribution. A Tier B trader
is a reactive policy. Its choice depends on the current book and on nothing that came before.

**What changes outside the definition, within a period.** The market's state changes, and it does so without any
trader learning:

1. **The active set shrinks.** A trader who trades leaves for the rest of the period. In this institution the traders
   with the most surplus tend to trade first: high-value buyers and low-cost sellers have the most profitable menu
   options. The remaining traders are therefore nearer the margin, so remaining gains shrink and later prices bunch
   nearer the midpoint. That is the within-period convergence measured by M5, and ZI-C shows it too (Gode and Sunder
   1993; Cliff and Bruten 1997).
2. **The book changes.** Each improving quote narrows the spread, and each trade clears it. Tier B traders see this,
   and their reply to it can make their behaviour look adaptive within the period. The adaptation is in the input,
   not in the trader.
3. **Gains accumulate.** The running share of the period's gains rises with each trade and levels off once no
   profitable pairs remain willing to trade. M1 is that share's value at period end (Section 4.3).
4. **Hidden clocks.** The turn count and the quiet-turn rule end the period. The traders are not shown them.

**Across periods, nothing changes in what a stateless trader sees.** Values, menus and the empty starting book are
the same in every period. Only two things carry: the wealth ledger, which no trader sees, and the random streams'
positions. So no improvement in efficiency across periods is expected, and none is observed: period 1 equals periods
2–5 in every LLM cell (Section 4.2). Cross-period improvement appears only for ZIP and GD, whose internal state does
carry (F19, F20).

## 4. The evidence

### 4.1 Controls: stateless arms are flat across periods; learners converge across them

From the v16 control record (1,000 runs per row, grid 5, no cap). The ICC is the one-way ANOVA estimate of the
correlation between two periods of the same run. The design effect is var(run mean) ÷ (var(period) / 5); it is 1 when
periods are independent. For the learners, period effects make the ICC and design effect only approximate, and the
negative values for GD and ZIP-tuned reflect their period-1 warm-up, not anticorrelation.

| World | Control | Efficiency, periods 1 to 5 | Period 1 minus 2–5 (z) | ICC | Design effect | Smith α, first → last period | M5 |
|---|---|---|---|---|---|---|---|
| symmetric | ZI-C | 0.953 / 0.952 / 0.952 / 0.951 / 0.951 | +0.0012 (+0.8) | -0.01 | 0.98 | 26.0 → 26.3 | 6.04 |
| symmetric | ZI-U | 0.074 / 0.074 / 0.074 / 0.074 / 0.074 | +0.0000 (—) | — | — | 48.6 → 48.4 | 2.17 |
| symmetric | TAKE | 0.884 / 0.884 / 0.884 / 0.884 / 0.883 | +0.0003 (+0.1) | 0.01 | 1.04 | 34.2 → 33.9 | 7.28 |
| symmetric | ZIP | 0.895 / 0.900 / 0.897 / 0.898 / 0.900 | -0.0032 (-1.2) | 0.63 | 3.51 | 23.9 → 10.3 | 2.38 |
| symmetric | ZIP-posted | 0.889 / 0.874 / 0.863 / 0.858 / 0.852 | +0.0275 (+8.5) | 0.33 | 2.33 | 24.1 → 12.6 | 2.79 |
| symmetric | ZIP-tuned | 0.903 / 0.964 / 0.962 / 0.959 / 0.960 | -0.0586 (-25.3) | 0.24 | 1.96 | 30.4 → 4.9 | 4.14 |
| symmetric | GD | 0.959 / 0.985 / 0.987 / 0.986 / 0.986 | -0.0267 (-18.6) | -0.02 | 0.94 | 19.6 → 10.2 | 3.86 |
| steep | ZI-C | 0.892 / 0.897 / 0.893 / 0.892 / 0.892 | -0.0012 (-0.4) | 0.00 | 1.01 | 26.2 → 25.9 | 3.65 |
| steep | TAKE | 0.768 / 0.771 / 0.774 / 0.768 / 0.776 | -0.0040 (-1.0) | 0.00 | 1.01 | 35.8 → 35.3 | 6.43 |
| steep | ZIP | 0.829 / 0.872 / 0.873 / 0.887 / 0.896 | -0.0532 (-11.7) | 0.44 | 2.75 | 27.7 → 10.4 | 3.01 |
| steep | ZIP-tuned | 0.761 / 0.882 / 0.942 / 0.969 / 0.975 | -0.1813 (-47.7) | -0.09 | 0.63 | 33.4 → 5.5 | 3.61 |
| steep | GD | 0.886 / 0.967 / 0.971 / 0.976 / 0.976 | -0.0870 (-29.3) | -0.01 | 0.96 | 22.4 → 9.4 | 3.13 |
| lopsided | ZI-C | 0.974 / 0.974 / 0.973 / 0.973 / 0.973 | +0.0006 (+1.0) | -0.00 | 0.99 | 63.8 → 62.9 | 13.36 |
| lopsided | TAKE | 0.968 / 0.968 / 0.969 / 0.968 / 0.968 | -0.0003 (-0.5) | 0.02 | 1.08 | 72.6 → 72.9 | 10.80 |
| lopsided | ZIP | 0.936 / 0.917 / 0.915 / 0.914 / 0.915 | +0.0210 (+17.3) | 0.61 | 3.45 | 43.7 → 27.1 | 1.90 |
| lopsided | GD | 0.978 / 0.985 / 0.984 / 0.984 / 0.985 | -0.0058 (-11.1) | -0.03 | 0.88 | 40.0 → 18.6 | 3.88 |

The full 44-row table, with the capped cells, the finer grid and the steep and lopsided ZIP variants, is in
`period_audit.json`. The capped rows show the same split.

**Reading.**

- **The stateless controls (ZI-C, ZI-U, TAKE) are flat.** Efficiency is the same in every period, the ICC is about 0,
  the design effect about 1, and Smith's alpha is the same in the first and last periods. Their prices still converge
  *within* each period (M5 > 0). The institution produces that convergence: the one-unit rule removes the traders
  who trade first, and the improvement rule narrows the book. It is the effect Gode and Sunder (1993) reported for
  ZI-C, and Cliff and Bruten (1997) showed depends on the shape of supply and demand.
- **The learners converge across periods.** Smith's alpha roughly halves or better from period 1 to period 5 (GD
  19.6 → 10.2 symmetric; ZIP-tuned 33.4 → 5.5 steep). Efficiency moves after period 1, and ZIP's periods are strongly
  correlated within a run, because each run's initial margin draws persist.

### 4.2 LLM cells: the stateless pattern in every confirmatory cell

These are the analysed cohort's confirmatory runs. The implied ρ is the within-run correlation of periods, inverted
from corr(P1, P2–5). The fourteen robustness and finer-grid cells (in `period_audit.json`) show the same pattern.

| Model | Cell | Runs | Efficiency | Period 1 | Periods 2–5 | Difference (z) | corr(P1, P2–5) | Implied ρ | Smith α first − last (z) | M5 (± s.e.) |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-4o-mini | LL-B | 60 | 0.974 | 0.977 | 0.973 | +0.0039 (+2.1) | 0.05 | 0.03 | -0.74 (-0.4) | +4.03 (± 0.35) |
| gpt-4o-mini | LS-A | 160 | 0.891 | 0.890 | 0.891 | -0.0013 (-0.2) | 0.03 | 0.02 | -0.56 (-0.8) | +9.38 (± 0.26) |
| gpt-4o-mini | LS-B | 160 | 0.892 | 0.893 | 0.891 | +0.0017 (+0.3) | -0.00 | -0.00 | -0.64 (-1.1) | +9.89 (± 0.42) |
| gpt-4o-mini | LS-U | 60 | 0.078 | 0.077 | 0.078 | -0.0003 (-0.1) | 0.56 | 0.42 | +1.25 (+1.5) | -8.25 (± 0.99) |
| gpt-4o-mini | LT-B | 70 | 0.812 | 0.814 | 0.811 | +0.0035 (+0.3) | 0.34 | 0.22 | -0.84 (-0.8) | +10.56 (± 0.56) |
| jev-1.13 | LL-B | 60 | 0.979 | 0.981 | 0.978 | +0.0026 (+1.4) | 0.04 | 0.02 | +0.49 (+0.2) | +5.85 (± 0.37) |
| jev-1.13 | LS-A | 160 | 0.069 | 0.070 | 0.069 | +0.0017 (+0.2) | -0.12 | -0.05 | +0.00 (—) | undefined |
| jev-1.13 | LS-B | 160 | 0.901 | 0.900 | 0.902 | -0.0020 (-0.3) | -0.06 | -0.03 | +0.73 (+1.5) | +20.60 (± 0.33) |
| jev-1.13 | LS-U | 240 | 0.856 | 0.858 | 0.855 | +0.0033 (+0.5) | -0.06 | -0.03 | +0.15 (+0.3) | +22.60 (± 0.26) |
| jev-1.13 | LT-B | 240 | 0.816 | 0.818 | 0.816 | +0.0022 (+0.3) | 0.07 | 0.04 | -1.54 (-2.2) | +16.00 (± 0.29) |
| gemini-3.1-flash-lite | LL-B | 60 | 0.972 | 0.974 | 0.972 | +0.0015 (+0.6) | -0.10 | -0.05 | -1.95 (-0.9) | +11.93 (± 0.55) |
| gemini-3.1-flash-lite | LS-A | 70 | 0.660 | 0.654 | 0.662 | -0.0084 (-0.7) | -0.01 | -0.01 | -0.05 (-0.0) | -0.92 (± 0.46) |
| gemini-3.1-flash-lite | LS-B | 70 | 0.928 | 0.935 | 0.926 | +0.0099 (+1.4) | 0.08 | 0.04 | +1.17 (+1.1) | +5.81 (± 0.56) |
| gemini-3.1-flash-lite | LS-U | 141 | 0.893 | 0.903 | 0.891 | +0.0123 (+1.7) | -0.09 | -0.04 | -1.06 (-1.4) | +6.26 (± 0.41) |
| gemini-3.1-flash-lite | LT-B | 200 | 0.860 | 0.854 | 0.861 | -0.0072 (-0.9) | 0.02 | 0.01 | -0.31 (-0.4) | +6.08 (± 0.31) |
| gemma-4-31b-it-deepinfra | LL-B | 60 | 0.978 | 0.979 | 0.978 | +0.0010 (+0.5) | 0.02 | 0.01 | -1.15 (-0.6) | +7.46 (± 0.50) |
| gemma-4-31b-it-deepinfra | LS-A | 100 | 0.774 | 0.790 | 0.770 | +0.0197 (+2.1) | -0.09 | -0.04 | -0.67 (-1.4) | +6.80 (± 0.43) |
| gemma-4-31b-it-deepinfra | LS-B | 100 | 0.958 | 0.955 | 0.959 | -0.0030 (-0.7) | -0.06 | -0.03 | +0.08 (+0.1) | +4.61 (± 0.39) |
| gemma-4-31b-it-deepinfra | LS-U | 62 | 0.922 | 0.926 | 0.921 | +0.0045 (+0.5) | -0.09 | -0.04 | -1.37 (-1.1) | +1.56 (± 0.66) |
| gemma-4-31b-it-deepinfra | LT-B | 90 | 0.912 | 0.906 | 0.914 | -0.0084 (-0.9) | -0.10 | -0.05 | -0.92 (-0.8) | +2.95 (± 0.43) |
| gpt-6-luna | LL-B | 60 | 0.977 | 0.976 | 0.977 | -0.0015 (-0.7) | -0.04 | -0.02 | -1.52 (-0.5) | +6.80 (± 0.65) |
| gpt-6-luna | LS-A | 140 | 0.847 | 0.846 | 0.848 | -0.0022 (-0.3) | 0.11 | 0.06 | +0.17 (+0.2) | +12.35 (± 0.47) |
| gpt-6-luna | LS-B | 160 | 0.892 | 0.893 | 0.891 | +0.0018 (+0.3) | 0.03 | 0.01 | +0.00 (+0.0) | +12.48 (± 0.39) |
| gpt-6-luna | LS-U | 60 | 0.675 | 0.664 | 0.677 | -0.0136 (-0.6) | 0.05 | 0.03 | +0.03 (+0.0) | +6.42 (± 0.96) |
| gpt-6-luna | LT-B | 240 | 0.792 | 0.798 | 0.791 | +0.0071 (+1.0) | 0.03 | 0.02 | +0.39 (+0.6) | +10.32 (± 0.30) |

**Reading.**

- **No cross-period trend.** Across all 39 LLM cells (confirmatory, robustness and finer grid), period 1 differs from
  periods 2–5 at |z| > 1.96 in 2 cells, and Smith's alpha first against last in 2 of 38. That is the rate chance gives
  at 5% with no correction; none exceeds |z| = 2.2.
- **The data are consistent with independent periods within a run.** The implied ρ lies between −0.05 and +0.06 in
  23 of 25 confirmatory cells (median 0.01). Pooled over the 24 cells other than the artefact below, ρ = 0.000 (95% CI
  −0.018 to 0.019). In a single cell the upper 95% bound reaches 0.19 at 60 runs (`rho_ci95` in `period_audit.json`).
  That is a design effect of up to about 1.8, so a near-zero estimate in one cell is not proof of independence. It is
  also measured on efficiency only, and in LL-B and LS-U efficiency sits close to its bound. The two exceptions are
  both gpt-4o-mini:
  - *LS-U* (ρ ≈ 0.42) is an artefact. In 54 of its 60 runs efficiency sits exactly at 0.0735 (every pair trades,
    as with ZI-U), and the correlation comes from a single run (seed 540060) that is high in period 1 and in later
    periods. Without it, every run's period 1 is exactly 0.0735, so the correlation is undefined.
  - *LT-B* (ρ ≈ 0.22) falls to about 0.18 once the five most extreme runs are dropped. The three lowest runs are not
    clustered in time, and run efficiency is uncorrelated with completion time (r = −0.01), so provider drift does not
    explain it. It is a modest, unexplained dependence in one cell. The run-level bootstrap already accounts for it;
    a period-level analysis would not unless it clustered by run.
- **Prices converge within periods.** M5 is positive and well clear of zero in 22 of the 24 cells where it is
  defined. The exceptions are gpt-4o-mini LS-U (−8.25: within-period *divergence*, as later trades in an
  unconstrained, everyone-trades market drift from the midpoint) and gemini-3.1-flash-lite LS-A (−0.92, within
  noise). Against ZI-C in the same world (6.04 symmetric, 3.65 steep, 13.36 lopsided), most LLM cells converge as
  much or more in the symmetric and steep worlds. jev-1.13 is highest there (16 to 23). All five models converge
  less than ZI-C in the lopsided world (4.0 to 11.9).

So "converging within each period but not over the long run" is an accurate description of the data and of the
design. It is the signature of a stateless policy in this institution, which ZI-C and TAKE share.

### 4.3 Within a period: the running share of gains (controls)

From the saved control event streams (`results/events_v16/`: 3 runs × 5 periods per cell, no cap), each trade's gains
were reconstructed and the running share of the period's maximum gains was averaged at the end of each turn:

| World | Control | After turn 1 | 2 | 3 | 5 | 10 | 20 (final = M1) |
|---|---|---|---|---|---|---|---|
| symmetric | ZI-C | 0.42 | 0.68 | 0.80 | 0.91 | 0.95 | 0.96 |
| symmetric | TAKE | 0.70 | 0.89 | 0.93 | 0.93 | 0.94 | 0.94 |
| symmetric | GD | 0.72 | 0.96 | 0.98 | 0.99 | 0.99 | 0.99 |
| steep | ZI-C | 0.32 | 0.60 | 0.73 | 0.80 | 0.88 | 0.89 |
| steep | TAKE | 0.58 | 0.70 | 0.75 | 0.76 | 0.77 | 0.77 |
| lopsided | ZI-C | 0.47 | 0.71 | 0.83 | 0.92 | 0.96 | 0.98 |

The running share only rises, and it levels off at the period's final efficiency. That final efficiency is not
necessarily near 1 (0.77 for TAKE, steep). M1 measures where this path ends, so one efficiency per period is the
right measure. How fast the path gets there is a separate quantity that the registered analysis does not record
(Section 8, step 6). The samples here are small (15 periods per row); they illustrate the shape and are not
estimates for the record.

## 5. Can each period be treated as a complete run?

For the stateless arms, treating each period as a run holds up on four grounds:

1. **The code.** No decision input carries across a period boundary. The prompt has no history; the book expires; the
   unit count resets; the per-call seed includes the period. What carries across periods:
   - the wealth ledger, which no trader reads;
   - the random streams' positions, which give fresh draws rather than repeated ones;
   - two run-level counters, neither of which bound in any run. The per-trader budget is 100 successful calls, which
     is exactly a trader's maximum number of decisions (20 turns × 5 periods). The attempt cap is 3,600, and no run
     made more than 3,000 attempts (`max_call_attempts_any_run`).

   One possible source the run records cannot test is provider drift. A run's periods are contiguous in time, so a
   change at the provider in the middle of a run would correlate them. The journals' timestamps could test this.
2. **Stationarity.** No cell shows a difference between period 1 and periods 2–5 beyond chance (Section 4.2). That
   is an absence of evidence of a trend, not a demonstration that there is none.
3. **Independence.** The pooled ρ is about 0, apart from one artefact and one modest case. In a single cell the
   bounds are wide.
4. **An unchanged efficiency estimand.** M1 is a plain mean over periods, so a cell's mean efficiency is the same
   whether runs or periods are counted.

The limits on that equivalence:

- **Price error (M3), RMS error (M4) and the shares (M6–M8) are not additive over periods.** Price error is
  |pooled mean price − midpoint|. By Jensen's inequality the mean of the period-level |mean price − midpoint| is
  larger, and it rises further in periods with few trades. A period-level C2, C4 or C5 would test a different and
  noisier quantity. The C6 shares would change their weighting: from quote-weighted over the run to an equal weight
  per period.
- **The gates and qualifiers are defined on runs.**
  - The 80% trading gate counts runs with any trade; a period-level gate is stricter.
  - Collapse sensitivity (p\*) defines a collapsed run as five empty periods; a collapsed period is a different, more
    frequent event.
- **The learners are not stateless.** ZIP's and GD's periods are dependent and non-stationary, so for them the run
  must stay the unit.
- **The registered analysis is run-level.** Any period-level analysis of Experiment 1's data is a departure or an
  exploratory analysis, never a relabelling of a registered result.

## 6. Should runs be one period long, and what would it save?

**One-period runs save nothing at equal precision.** With independent periods, a run's mean efficiency has variance
σ²/5. Five one-period runs give the same information for the same calls. Calls within a run are sequential, so a
stage at a fixed number of runs in parallel makes about the same calls per minute whatever the run length.

Shorter runs would change only three things, none of them measured here:

- **The tail at the end of a stage.** Where fewer runs remain than slots, the stage waits on one run's length, and a
  five-period run is about five times a one-period run.
- **Per-run overhead:** setup, journal and resumption.
- **The parallelism ceiling.** It is unrecorded whether a provider's rate limit or a chosen setting set the
  parallelism.

The journals would size the first two. None of them changes the call count. Against that, one-period runs would
lose:

- **the within-run stationarity check.** The `eff_first`/`eff_later` and alpha splits are what Section 4 rests on;
  one-period runs could not test exchangeability at all.
- **C8's comparator.** C8 compares LS-B with the controls' five-period mean, which includes their learned later
  periods. With one period, ZIP-tuned's symmetric comparator would fall from 0.950 to its period-1 value of 0.903, and
  GD's from 0.981 to 0.959. That would make "outperforms all" easier to reach for a reason unrelated to the LLM. The
  controls cost nothing, so they should keep their five periods in any case.
- **The registered design.** Experiment 1's plans, approvals and freeze are all run-level.

**What counting periods as units would save.** Counting does save calls in two places, because two of the design's
sizes do not depend on variance:

- **The 60-run floor.** LL-B is set by the floor in every model: C5 has simulated power 1.0 at 60 runs. A floor of
  60 *periods* is 12 runs.
- **C6.** The Bernoulli-KL bound depends only on the number of units, n. Counting 5n periods instead of n runs
  narrows it substantially, as the table shows. LS-U's attainment size in units would be reached with a fifth as many
  runs, subject to four conditions:
  - the bound is valid only if periods are independent. Under dependence it is invalid, not merely wider;
  - periods without quotes or trades have no share, so the usable n is below 5n;
  - weighting each period equally changes the mean share;
  - much of the gain may be available without changing the unit. The run-level bound ignores the variance that
    averaging five periods removes, and a variance-aware bound at the run level (empirical Bernstein) would use it.
    The fair comparison is "change the bound" against "change the unit". This audit has not computed the former.

| Mean share | Units | Upper bound (n runs) | Upper bound (5n periods) |
|---|---|---|---|
| 0 | 60 | 9.17% | 1.90% |
| 0.01 | 60 | 12.42% | 4.33% |
| 0.02 | 113 | 9.98% | 4.69% |
| 0.05 | 240 | 11.24% | 7.43% |

These are one-sided bounds at α = 0.003125, the C6 level, computed with the analysis's own inversion of
n·KL(mean ‖ q) = log(1/α).

Applying both changes to each model's approved plan (LL-B at 12 runs; LS-U at its C6 attainment ÷ 5, or 12 where
the tolerance was unattainable and LS-U took the floor), with each cell's recorded cost per run:

| Model | Confirmatory spend (USD) | Calls | LL-B runs now → needed | LS-U runs now → needed | Spend saved (USD) | Calls saved | Share saved |
|---|---|---|---|---|---|---|---|
| gpt-4o-mini | 55.76 | 721,920 | 60 → 12 | 60 → 12 | 6.18 | 55,716 | 11% |
| jev-1.13 | 88.18 | 1,659,965 | 60 → 12 | 240 → 240 | 1.95 | 35,174 | 2% |
| gemini-3.1-flash-lite | 139.10 | 923,769 | 60 → 12 | 141 → 29 | 39.75 | 188,265 | 29% |
| gemma-4-31b-it-deepinfra | 85.44 | 720,911 | 60 → 12 | 62 → 13 | 18.13 | 109,393 | 21% |
| gpt-6-luna | 57.18 | 1,057,750 | 60 → 12 | 60 → 12 | 7.16 | 90,873 | 13% |
| All five | 425.66 | 5,084,315 | | | 73.18 | 479,421 | 17% (calls 9%) |

This is an upper bound, and the two sources have different standing:

- **LS-U: $55.11.** This rests on the C6 conditions above.
- **LL-B: $18.07.** This assumes C5 and its bootstrap behave at 12 runs. Clustered by run, a period-level bootstrap
  in LL-B would have only 12 clusters, which may be too few. C5's power has been simulated only at 60 runs, and the
  80% gate and p\* also count runs.

The scenario is reproduced in `period_audit.json` (`savings_scenario`). At a fixed parallelism the time saved is
roughly in proportion to the calls saved, at most 9% overall. Spend falls further
than calls because LS-U calls are dearer than average: its prompts are longer. jev-1.13's LS-U stays at 240 runs
because its attainment (1,407 runs, or 282 at the period level) exceeds the budget cap either way. LS-B, LT-B and
LS-A are sized by power, so they need the same number of calls under either unit. Two assumptions sit behind this
table:

- the period-level exposure and loss shares are independent within a run, which has been checked only for
  efficiency so far;
- a 60-period floor protects the bootstrap as well as a 60-run floor does.

**Pre-registration would also cut the planning cost.** A pilot of 10 runs gives 50 periods, so the pilot's spread
would be estimated from 50 units instead of 10. The planning rule inflates the pilot's spread to its 80% upper limit,
and that inflation would shrink. On its own, that shrinkage would lower the planned sizes of the power-bound cells.
The size of the effect depends on each cell's pilot and has not been simulated here.

## 7. The reports: what to keep, and what to revise

All three reports describe the design correctly: stateless LLM traders, learning controls, and the run as the unit.
None of them claims cross-period convergence for an LLM. The gaps are in how they explain three period measures and
two consequences. Proposed text follows; nothing has been edited.

- **R1. Explainer §3, M1** ("The first period and periods two to five are also reported separately"). Add: *"For
  the LLM, random and TAKE traders, which carry nothing across periods, the two are expected to be equal, and the
  split is a check that periods are interchangeable. For ZIP and GD, which learn across periods, it measures their
  learning."* Spec A9's "First / later" column needs the same note.
- **R2. Explainer §3, M4** (Smith's alpha "in the first and last period", Explainer :245), **and manuscript A.8** (which names Smith's alpha without the first/last split, :1388). Add: *"Smith (1962)
  used the fall in alpha across periods as evidence that human traders' prices converge as they learn. Stateless
  traders cannot learn across periods, so their alpha is expected to be the same in the first and last periods. A
  fall appears only for the learning controls."*
- **R3. Explainer §3, M5, and manuscript §3.8/A.8** ("within-period convergence"). Give the definition in full:
  *"the mean, over periods with at least four trades, of the first two trades' mean distance from the midpoint minus
  the last two's; positive means prices move toward the midpoint within the period."* Add that it arises from the
  institution (the one-unit rule and the improvement rule) as well as from the traders, so ZI-C shows it too, and
  that it says nothing about convergence across periods. In §3.8, "convergence" alone should read *"within-period
  price convergence (M5)"*.
- **R4. Explainer §2** ("LLM traders and random traders carry nothing from one period to the next"). Revise to:
  *"LLM traders, the random traders and TAKE carry nothing from one period to the next. The wealth ledger
  accumulates but is shown to no trader, and the random streams continue, giving fresh draws each period. For these
  traders the five periods of a run are five independent repetitions of the same one-period market."*
- **R5. Explainer §7, misreadings to avoid.** Add: *"A run shows no convergence across periods, and none is expected:
  the LLM traders cannot learn from earlier periods. Price error and the loss shares are pooled over the run's
  periods; they are not averages of period values."*
- **R6. Explainer §5 (C8) and manuscript D.3.** Add: *"Each informed control's comparator is its mean over five
  periods, including period 1, before it has learned. The LLM's efficiency is the same in every period."*
- **R7. Manuscript §3.12** ("They do not test learning, memory or negotiation"). Accurate. Optionally add: *"Because
  every period starts from the same state, the study observes within-period price formation only; convergence over
  repeated periods is outside its design."*
- **R8. Your premise.** "The model is converging only across each period" should read *"within each period"*: the
  data show convergence inside periods and none across them.
- **R9. Explainer code citations have drifted.** Its line references to `baseagent/markets/cda/model.py` and
  `strategies.py` no longer match the code. Roles are at `model.py:248-250`, not :196-198, and ZI-C, TAKE, ZIP and GD
  are about four lines lower than cited. Re-cite them against the pinned commit.

## 8. Recommended next steps

1. **Confirm independence directly from the journals** (`../agtData`, on the operator's disk). Per-period efficiency,
   An extension of `period_audit.py` can compute, read-only, for every LLM run:
   - per-period efficiency, price, exposure and loss;
   - each cell's direct ICC and design effect, for the shares as well as efficiency;
   - within-run provider drift, from the call timestamps;
   - the per-run overhead and the stage-end tail.

   It is cheap, and the period-level claims in Sections 5 and 6 depend on it.
2. **Make the report revisions R1–R9.** These are wording only, with no change to any result. The manuscript is
   author-owned, so propose R2, R3, R6 and R7 to its authors. The Explainer and the spec note (R1) are ours.
3. **Leave Experiment 1's registered analysis unchanged.** It is valid, and the pooled ρ of 0.000 is consistent with its
   losing little or no precision for C1–C5 and C7. Any period-level reanalysis, for example of C6, should be labelled exploratory: decide the method
   first and report it beside, never in place of, the registered labels. That is Kevin's decision as PI.
4. **For Experiment 2 and later studies, keep multi-period runs.** Decide the unit by simulation before registering:
   - Compare a run-level variance-aware bound (empirical Bernstein) with a period-level bound for C6-type contrasts.
   - Find the smallest number of runs at which C5-type contrasts keep their power and bootstrap coverage when
     clustered by run.
   - Adopt period units only where those simulations and the journal ICCs support them, and report the run-level
     estimate alongside.
   - On Experiment 1's costs, the most this could save is about 9% of calls and 17% of spend.
   - Keep the controls at five periods.
5. **If the question is long-run convergence, add a history treatment.** Show each LLM trader earlier periods'
   trades, or its own past outcomes: the "memory tier" that spec A11 lists as not in this round. Compare its
   cross-period alpha and efficiency path with ZIP's and GD's. Only then can Experiment 1's five-period structure
   answer the Smith question. Of the steps here, this is the only one that adds a new treatment.
6. **Track: speed of gains (exploratory; tracked, not started).** Add a within-period measure of *how fast* a
   market realizes its gains, which M1 does not record:
   - the first turn at which the running share reaches 50%, 80% and 90% of the period's final gains, and of the
     maximum;
   - the running share after turns 1, 2, 3, 5 and 10;
   - turns used, which the record already has as M10.
   - **reported separately for each model and market** (Jim, 2026-11-28), never pooled across models, as with
     every other result; each benchmark gets its own row.

   The controls can be computed now from `results/events_v16/`, but only for the 3 saved runs per cell. All 1,000
   runs per cell need a control rerun with event streams on, at zero model cost. The LLM cells need the journals in
   `../agtData`. Add the descriptive distribution table at the same time: per cell, the median, interquartile range,
   5th percentile, skew, kurtosis and share of collapsed runs, from `runs.jsonl` and the control record. Both are
   exploratory: report them beside the registered labels, never in place of them.

## 9. The main-text draft of 27 November: what it says about periods, and what to add

Read from `tmp/by-week/2026-W48/AgenticMarketsandAgentic InstitutionsComplete.docx`, as extracted text; the draft was
not edited.

**What it says now.**

- §3.1: "Runs are five periods of up to 20 turns".
- §3.2: the agents "have no memory, so every turn starts afresh". That "prevents the accumulation of information,
  which allows us to ... measure the same behavior repeatedly".
- §3.5: efficiency "is computed per period, and we average it over the run's five periods".
- §5: "the agents had no memory, so there was no opportunity to learn".
- §2 recalls Smith's (1962) convergence "through repeated interaction" and "over time".

**What it leaves out.**

- **Values and costs are induced and fixed.** Each trader keeps the same value or cost in every period, no unit
  carries over, and wealth is never shown, so willingness to pay and to accept cannot change from period to period.
- **The periods are therefore repetitions of one market.** For the agents, ZI and the greedy order-taker, efficiency
  in period 1 equals efficiency in periods 2–5. For the Gjerstad–Dickhaut and learning traders it does not: they
  improve after period 1, so their five-period means in Table 6 and comparison 8 include a warm-up period.
- **Efficiency is an end-of-period quantity.** Within a period the running share of gains rises and levels off.
  Price converges within the period, and it does so as the set of active traders shrinks. The draft says neither.
- **The contrast with Smith.** §2's convergence "over time" invites readers to expect convergence across periods,
  which a memoryless design cannot produce.

**Recommended inclusion.**

1. §3.1, one sentence on induced values: same value or cost every period; one unit per period; no carry-over; wealth
   not shown.
2. §3.2, after "every turn starts afresh": what the agent sees, and that each period therefore starts from the same
   state, so a run's five periods are repetitions rather than a learning sequence.
3. §3.5: efficiency is the period's end-point; within-period price convergence comes from the institution (Gode and
   Sunder 1993); the speed at which gains are realized is reported separately and is descriptive.
4. A new short results subsection, "Within and across periods", with Tables P1 and P2 below.
5. §2 and §5: tie the Smith contrast to the design. The agents can match only within-period convergence. A
   Smith-style test across periods needs memory, which is the planned next project.

**Table P1 (available now), efficiency by period.** Standard prompt, no-loss rule. One block per market; agents from
`results/t51/*/runs.jsonl`, benchmarks from the control record. The columns are:

- period 1 (%);
- periods 2–5 (%);
- the difference, with its z;
- Smith's alpha in the first and last period.

In the symmetric market the agents' differences run from −0.3 to +1.0 points (|z| ≤ 1.4). For the paper, take the
benchmark rows from the final comparator block that Table 6 uses (`results/final/controls_final_v22.json`), not from
the development record behind §4.1. There, ZI goes from 95.2 to 95.3 and the greedy order-taker from 88.2 to 88.3.
Gjerstad–Dickhaut moves from 95.9 to 98.5 and the tuned learning trader from 89.8 to 95.8. The note to Kevin and John
of 28 November carries the full table.

**Table P2 (needs data), speed of gains within a period.** The share of the period's final gains realized after
turns 1, 2, 3, 5 and 10, and the turn at which 90% is reached, with one row per model and per benchmark in each market, never pooled across models (Jim, 2026-11-28). The benchmarks need a
zero-cost control rerun with event streams on; the agents need the journals (Section 8, step 6). The three saved
control runs per cell (Section 4.3) show the shape: the greedy order-taker and the learners realize most gains in
turns 1–2, and ZI by turns 3–5.

## Sources

- Specification Part A v3.7 (`experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md`): A3 :395–417, A5 :498–503, A6
  (sample size) :778–812, A7 :852–877, A9 :1005–1040, A11 :1394–1400.
- `experiment1/EXPLAINER-what-experiment-1-measures.md` §§1–7; `paper/manuscript.Rmd` §3.8 :308–324, §3.12
  :398–402, A.3 :1240–1254, A.8 :1384–1399, D.2 :1760–1767, D.3 :1770–1779.
- Code: `baseagent/markets/cda/{model,strategies,exp1_prompt}.py`; `experiment1/sim/{ac_sim02,prompts}.py`;
  `augment/backends/openrouter.py`.
- Data: `experiment1/results/controls_v16_runs.jsonl.gz`; `experiment1/results/t51/<model>/runs.jsonl` and
  `plan_c*.json`.
- Literature (keys in `Projects/AgenticCapital/references/bibliography.bib`): Smith 1962 (`Smith1962Competitive`),
  Gode and Sunder 1993 (`GodeSunder1993`), Cliff and Bruten 1997 (`CliffBruten1997HPL9791`). They are cited only for
  claims the manuscript already makes of them.
