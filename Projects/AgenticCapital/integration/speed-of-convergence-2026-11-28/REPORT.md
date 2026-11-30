# Speed of convergence of efficiency in Experiment 1: what to report, how to measure it, and where it goes in the paper

For James Caton, John Schuler and Kevin Vallier. 28 November 2026. Drafted by Claude from:

- the Experiment 1 code and records;
- the audit of the period structure (`period-structure-audit-2026-11-28/REPORT.md`);
- the methods plan merged into agenticStats as `Projects/within-period-speed/` (PR #59, `c0917f18`);
- the main-text draft of 27 November ("Stateless LLM Traders in a Continuous Double Auction").

It proposes text and tables. It edits nothing in the draft.

*Data basis (exposure rule D9):* the T51 records cited here reached `main` after the last paid run (83ef424d, cf752fc0), so they may be read; see `period-structure-audit-2026-11-28/REPORT.md`, "Data".

## 1. Summary

- **Efficiency does not converge across periods for the agents, and it cannot.** Each trader keeps the same induced
  value or cost in every period, and the agents keep no memory. So every period restarts the same market, and a run's
  five periods are five repetitions, not a learning sequence. The records agree: no agent's efficiency in period 1
  differs from its efficiency in periods 2–5 by more than about one point. The zero-intelligence (ZI) traders and the
  greedy order-taker are equally flat. Only the Gjerstad–Dickhaut and learning benchmarks change across periods,
  because only they carry state forward.
- **Efficiency does converge within each period.** It is not a reading that drifts during a period. It is the share
  of the period's possible gains realized by the period's end. During the period, the share realized so far rises
  turn by turn and then levels off. How fast it rises is a separate fact about a market, and end-of-period efficiency
  hides it. Two markets can end equally efficient at very different speeds.
- **The draft reports neither.** It says the agents have no memory (§3.2, §5), but not what follows across periods,
  and it reports no speed. A reader who knows Smith (1962) will expect convergence across periods, and the draft
  gives no reason to expect otherwise.
- **Recommendation.**
  - Add short explanations in §3.1, §3.2, §3.5 and §5.
  - Add one new results subsection, "Within and across periods", after §4.4. Its two tables are an efficiency-by-period
    table (Table P1, available now from records on disk) and a speed table (Table P2, which needs data and validated
    methods).
  - Put the speed definitions in an appendix that cites the agenticStats methods by commit.
  - Report everything as description, outside the eight registered comparisons.

## 2. Why this matters

1. **Misreading the design.** Without an explanation, flat efficiency across periods reads as a failure to converge,
   or as a sign the experiment was misspecified. The design rules out convergence across periods by construction.
   Saying so turns a puzzle into a statement of scope: the paper is about price formation within a period.
2. **The comparisons with benchmarks mix in a warm-up.** Table 6's Gjerstad–Dickhaut efficiency (98.0%) and
   comparison 8's informed benchmarks are five-period means. Four of the five informed benchmarks (all but the greedy
   order-taker) learn across periods, so their means include a first period before they have learned. The agents
   have no such period. The registered verdicts stand, because comparison 8 was registered as a five-period mean.
   Readers should still know that they compare traders who cannot learn with traders who do.
3. **Efficiency hides speed.** This extends the paper's own theme, that similar efficiency does not mean similar
   trading (§4.4). The greedy order-taker and the learners realize most of a period's gains in the first two turns;
   zero-intelligence traders take four or five (section 4.2 below). How the five agents compare is not yet known.
4. **The contrast with Smith.** Smith's human traders converged across repeated periods. These agents can match only
   convergence within a period. A test of convergence across periods needs memory, the paper's stated next project.

## 3. The components

### 3.1 What stays fixed and what changes

| | Fixed across periods | Changes within a period |
|---|---|---|
| Each trader's induced value or cost (willingness to pay or accept) | yes: set once per run, shown in every prompt | no |
| The agent's prompt: role, value or cost, rules, menu | yes | under the standard prompt, the current book (and the trade count in capped markets) |
| Memory of earlier turns, periods, trades, earnings | none is kept or shown | none |
| Units | one per trader per period, nothing carried over | a trader who trades leaves for the rest of the period |
| Wealth | accumulates as a ledger no trader sees, so it constrains no quote | — |
| The market | the empty book at the start of each period | the book, the set of traders still active, and the gains realized so far |

Statelessness fixes how an agent turns its value into a quote. In each period it faces the same opening situation,
so nothing that could drive convergence across periods (learning, anchoring, wealth or income effects) is present.
What changes within a period is the market, not the trader. Traders who trade drop out, and the book moves. For
zero-intelligence traders, the remaining traders are nearer the margin, so prices bunch toward equilibrium (Gode and
Sunder 1993). Cliff and Bruten (1997) show this depends on the shape of supply and demand.

### 3.2 Convergence across periods: the evidence (Table P1)

Efficiency in period 1 against periods 2–5, standard prompt with the no-loss rule:

- the agents' figures come from their confirmatory runs (Table 3's counts);
- the benchmarks' come from the final comparator block that the registered comparisons and Table 6 use
  (`experiment1/results/final/controls_final_v22.json`, 1,000 runs per setting).

| Trader | Symmetric (%) | Steep (%) | Lopsided (%) |
|---|---|---|---|
| GPT-4o-mini | 89.3 → 89.1 | 81.4 → 81.1 | 97.7 → 97.3 |
| Gemma | 95.5 → 95.9 | 90.6 → 91.4 | 97.9 → 97.8 |
| Gemini | 93.5 → 92.6 | 85.4 → 86.1 | 97.4 → 97.2 |
| Jev | 90.0 → 90.2 | 81.8 → 81.6 | 98.1 → 97.8 |
| Luna | 89.3 → 89.1 | 79.8 → 79.1 | 97.6 → 97.7 |
| Zero-intelligence | 95.2 → 95.3 | 89.6 → 89.4 | 97.4 → 97.4 |
| Greedy order-taker | 88.2 → 88.3 | 76.5 → 76.8 | 96.9 → 96.8 |
| Gjerstad–Dickhaut | **95.9 → 98.5** | **87.7 → 96.9** | 97.8 → 98.4 |
| Learning trader | 89.6 → 90.0 | **82.9 → 88.6** | 93.6 → 91.4 |
| Learning trader, posted price | **88.9 → 86.0** | 82.0 → 83.8 | **93.2 → 90.0** |
| Learning trader, tuned | **89.8 → 95.8** | **75.5 → 94.2** | **95.4 → 91.1** |

- **No agent changes across periods.** The largest change in the table is 1.0 point (Gemini, symmetric). Over all
  39 of the agents' cells (25 confirmatory, 9 temperature-zero, 5 finer-grid), 2 differ at |z| > 1.96, about what
  chance gives at 5%. Smith's coefficient of convergence is also flat. For example, Gemma's symmetric value is 23.6
  in the first period and 23.6 in the last, and GPT-4o-mini's goes from 35.2 to 35.8.
- **The learners change.** Their coefficient falls from the first period to the last in every market, by between a
  third and five-sixths. Gjerstad–Dickhaut's symmetric coefficient goes from 20.4 to 10.3; the tuned learning
  trader's from 30.9 to 5.3. That is the pattern Smith reported. Their efficiency moves too, but not always upward:
  - up for Gjerstad–Dickhaut and the tuned learner in the symmetric and steep markets;
  - down for all three learning variants in the lopsided market, and for the posted-price variant in the symmetric
    one.
- **Periods of a run are close to independent.** The correlation between periods of the same run is inferred from
  period 1 against the mean of periods 2–5. Pooled over 24 of the 25 confirmatory settings, it is 0.000 (95%
  interval −0.02 to 0.02). The 25th setting is excluded because one run drives its correlation.

These splits (period 1 against later periods, and Smith's coefficient in the first and last period) are measures the
specification already registers (M1, M4). So Table P1 reports registered descriptive data, not new analysis.

### 3.3 Convergence within periods: what to measure

The methods are set out in agenticStats' `within-period-speed` plan (commit `c0917f18`), which passed agenticStats'
two-pass audit with no blocking finding. All of them are descriptive. Write $E_p(t)$ for the share of the period's
maximum gains realized by the end of turn $t$. Write $T$ for the number of turns (20).

| Measure | Definition | What it answers |
|---|---|---|
| Time-weighted efficiency, $A$ | the mean of $E_p(t)$ over all $T$ turns, including those after an early stop | how much of the period's possible gains was in hand, on average, as the period went on |
| Delay loss, $D$ | end efficiency minus $A$: the time-averaged share of maximum gains still to be realized later in the period | how much was realized late |
| Turns to threshold, of final gains, $\tau$ | the first turn at which 50%, 80%, 90% or 95% of the period's final gains is reached | speed with the level removed |
| Turns to threshold, of maximum gains, $\kappa$ | the first turn at which 50%, 80%, 90% or 95% of maximum gains is reached; "never" if not reached by turn $T$ | speed and level together |
| Trade-arrival hazard | the probability that a trader who can still trade does so in a given turn, buyers and sellers modelled separately | the mechanism behind the speed |
| Mean path $\bar E(t)$ | the average running path by turn, with pointwise intervals, labelled pointwise, until agenticStats' literature search (D1b) records a source for a simultaneous band | where in the period settings differ |

Conventions that apply to every measure:

- **Clock.** Turns are the clock. Wall-clock time is excluded, because it measures provider latency.
- **Unit.** The run is the resampling unit.
- **Comparisons.** Each model is compared with each benchmark separately, and models are never pooled.
- **Thresholds and error levels.** The method note (agenticStats D2, drafted 29 November 2026) proposes 50%, 80%, 90%
  and 95%, and an error level of 0.05 for each bound and for the band. Jim proposed these values; they stay
  provisional until John and Kevin review them.
- **Losses.** In the market without the no-loss rule, paths can fall, and the plan says how each measure treats that.

### 3.4 Within periods: what the saved runs already show (illustration only)

The development control record saved full event streams for three runs per setting (15 periods each), with no
cap. These give the shape of the result for the benchmarks, but they are not estimates for the record.

| Market | Benchmark | Share of the period's final gains after turn 1, 2, 3, 5 | Median turn to reach 90% |
|---|---|---|---|
| Symmetric | Zero-intelligence | 0.44, 0.71, 0.83, 0.95 | 4 |
| Symmetric | Greedy order-taker | 0.75, 0.95, 0.99, 0.99 | 2 |
| Symmetric | Gjerstad–Dickhaut | 0.73, 0.97, 0.99, 1.00 | 2 |
| Symmetric | Learning, tuned | 0.81, 0.99, 1.00, 1.00 | 2 |
| Steep | Zero-intelligence | 0.35, 0.67, 0.81, 0.89 | 4 |
| Steep | Greedy order-taker | 0.74, 0.91, 0.97, 0.99 | 2 |
| Lopsided | Zero-intelligence | 0.49, 0.73, 0.85, 0.95 | 5 |
| Lopsided | Greedy order-taker | 0.77, 0.96, 0.99, 1.00 | 2 |

Zero-intelligence traders realize their gains gradually. The greedy order-taker and the learners realize nearly all
of them in the first two turns. The agents' rows need their journals.

## 4. What is needed before Table P2 can be reported

1. **Validated methods.** The paper's own rule is that a method is used only once its agenticStats entry is at least
   `unit-tested`. The functions for these measures are agenticStats milestones D3 and D4, not yet built. Two ways
   forward:
   - (a) wait for D3 and D4;
   - (b) report only the simplest statistics in this paper (the share of gains by turn and the median turn to 90%,
     which are direct counts), computed in baseAgent, labelled exploratory, and cross-checked by hand on a sample.
     The hazard and the bands wait for D3.

   Option (b) is the faster route and the honest one, provided the label is clear.
2. **Agents' data.** The per-turn trades of every confirmatory run are in the run journals, held on Kevin's disk
   (`results/t51/README.md`). The 7 November decision-level analysis already rebuilt trades turn by turn from them.
3. **Benchmarks' data.** A re-run of the final comparator block's seeds with an event recorder, making no model
   calls, checked run by run against the record's stored trace hashes.
4. **Decisions.**
   - Which thresholds.
   - Whether $A$ uses all 20 turns or only the turns played.
   - Whether to report speed for the market without the no-loss rule.

## 5. Recommended placement in the manuscript

| Where | What | Size |
|---|---|---|
| §1 Introduction, ¶17 ("This paper focuses on stateless traders…") | Add: because values are fixed and the agents keep no memory, every period restarts the same market. The paper studies how prices and gains form within a period, not learning across periods. | 2 sentences |
| §2 Literature review, ¶20 (Smith's convergence "through repeated interaction") | Add the contrast: Smith's traders converged across periods; stateless agents can match only convergence within a period, which is what this paper tests. | 2 sentences |
| §3.1 The market | Add: each trader's value or cost is the same in every period; one unit per period, nothing carried over; earnings accumulate but are never shown. | 1–2 sentences |
| §3.2 The traders, after "every turn starts afresh" | Add what the agent sees, and that each period therefore restarts the same market. So the five periods are repetitions, and no change across periods is expected. Note that the Gjerstad–Dickhaut and learning benchmarks are the exception. | 3 sentences |
| §3.5 Measures, after the efficiency paragraph | Add: efficiency is the period's end point. Within a period the share of gains realized rises and levels off, and the speed at which it does is reported separately, as description. Within-period price convergence for ZI traders comes from the market rules (Gode and Sunder 1993; Cliff and Bruten 1997). | 3–4 sentences |
| §3.6 Analysis | Add: the period-by-period and speed results are descriptive, outside the eight comparisons, with intervals from resampling runs. | 1 sentence |
| **New §4.5 "Within and across periods"**, after §4.4 "How the agents trade" (the current §4.5 becomes §4.6) | Report Table P1 and its reading (agents flat; learners improve, and their five-period means include a warm-up). Then Table P2 (speed by model and by benchmark), or, until it is ready, the benchmark pattern and a statement that the agents' speed is pending. | 3–4 paragraphs and 2 tables |
| Table 6's note | Add: the Gjerstad–Dickhaut figure is a five-period mean that includes its first, pre-learning period (95.9%, against 98.5% in periods 2–5). | 1 sentence |
| §5 What the results do and do not show, after "no opportunity to learn" | Add the consequence: convergence across periods is outside the design; a Smith-style test needs memory. | 1–2 sentences |
| §6 Conclusion, the "next project" paragraph | Link memory to the Smith test: agents with memory make convergence across periods testable. | 1 sentence |
| Appendix A (measures) | The definitions of $A$, $D$, $\tau$, $\kappa$, the hazard and the band; the conventions to report; the agenticStats commit. | ~1 page |

**Why a new §4.5 after §4.4.** §4.4 already argues that similar efficiency does not mean similar trading. Speed is
the next step in that argument, so it reads naturally there, and it keeps the lopsided-market price result (now
§4.6) as the section's close. If renumbering is costly, place it as §4.6 after the lopsided section instead. The
content is the same either way.

**What not to do.**

- Don't add the speed results to the eight registered comparisons, or describe them as tests.
- Don't pool models in Table P2.
- Don't call flat efficiency "no convergence" without saying that the design rules convergence out.

## 6. Decisions for the authors

1. Approve the placements in section 5, or choose fewer.
2. Choose option (a) or (b) in section 4 for Table P2. Kevin, as PI: approve P2 as an exploratory, descriptive
   table.
3. Kevin: the journals, or a read-only extraction run on your machine.
4. Settle the open questions in the agenticStats plan, §7: thresholds, error levels, the horizon for $A$, and markets
   with losses.
5. Record your review of the agenticStats plan (D1), which agenticStats asks for before it is marked reviewed.

## Sources

- Records:
  - `experiment1/results/t51/<model>/runs.jsonl` (confirmatory phase; analysed cohorts);
  - `experiment1/results/final/controls_final_v22.json`, identical in v12–v22;
  - `experiment1/results/events_v16/`, three saved runs per setting.
- Code:
  - `baseagent/markets/cda/{model,strategies,exp1_prompt}.py`;
  - `experiment1/sim/ac_sim02.py`.
- Reports:
  - `integration/period-structure-audit-2026-11-28/REPORT.md` and its `period_audit.json`;
  - `integration/note-to-kevin-and-john-2026-11-28-convergence-within-and-across-periods.md`, audited under the
    2-fold citation and claim protocol;
  - agenticStats `Projects/within-period-speed/` at `c0917f18`.
- Literature (keys in `Projects/AgenticCapital/references/bibliography.bib`): Smith 1962, Gode and Sunder 1993,
  Cliff and Bruten 1997, Gjerstad and Dickhaut 1998. Methods sources are in agenticStats' plan.
