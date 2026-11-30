**Subject:** Experiment 1: the paper needs to explain convergence within and across periods

Kevin, John,

Reading the results, I worried that our markets converge within each period but not over the run, and that we had
misspecified the model. We haven't. The draft of 27 November says the agents have no memory (§3.2, Table 2's
note), but it never says what follows from that across periods, and I think it has to. This note sets out the
concern, what the records show, and what I propose we add. No registered result changes, and none needs a rerun;
one proposed descriptive table (P2) would need a control rerun, which makes no model calls.

*Data basis (exposure rule D9):* the T51 records this note draws on reached `main` after the last paid run (83ef424d, cf752fc0); see `period-structure-audit-2026-11-28/REPORT.md`, "Data".

## The concern

Readers who know Smith (1962) will see "five periods per run" and expect a learning sequence: prices and efficiency
improving period by period as traders gain experience. Our §2 encourages that reading, since it describes Smith's
convergence "through repeated interaction" and "over time". In our design the agents cannot follow that path, and
the reason is the lack of memory.

- **The agents have no memory.** Each prompt holds the agent's role, its value or cost, the rules and the menu.
  Under the standard prompt it also holds the current state of this period's book (the standing bid and ask, and
  whether each is its own) and, in capped markets, the number of trades so far. It holds nothing about the agent's
  own earlier decisions, earlier periods or its earnings. An agent therefore has nothing to learn from.
- **Values and costs are induced and fixed.** Each trader keeps the same value or cost in every period of a run,
  trades at most one unit per period, and carries nothing into the next period. Earnings accumulate in a ledger
  that no trader is shown. Fixed values are not what prevents convergence: Smith's traders also had fixed induced
  values, and they converged. What fixed values do, combined with the lack of memory, is make every period start
  from the same state: the same values, the same empty book, the same prompt.

So a run's five periods are five repetitions of one market, not a sequence an agent could learn from. The same is
true of the zero-intelligence traders (Gode and Sunder 1993) and of the greedy order-taker, a benchmark of our own
design. Only the Gjerstad–Dickhaut trader (Gjerstad and Dickhaut 1998) and the three learning traders, adapted from
Cliff and Bruten (1997), carry anything forward (beliefs, profit margins), so only they can change across periods.
What the design rules out is learning by the agents. It cannot by itself rule out a change on the provider's side
during a run; the evidence below shows none.

Within a period things do change, but in the market, not in the trader. Traders who trade drop out, and the book
moves with every quote and trade. The share of the period's gains realized so far rises turn by turn and then levels
off; efficiency, as we define it, is where that path ends. For zero-intelligence traders, prices also bunch toward
equilibrium as the period goes on, because the traders with the most to gain tend to trade first (Gode and Sunder
1993); Cliff and Bruten (1997) show this depends on the shape of supply and demand. For the agents we have not shown
why prices move within a period, only that they do: our registered within-period convergence measure (M5) is
positive for the agents in 22 of the 24 settings where it is defined.

## What the records show

Efficiency in period 1 against periods 2–5, standard prompt with the no-loss rule. The agents' figures come from
their confirmatory runs (Table 3's counts, `results/t51/<model>/runs.jsonl`). The benchmarks' come from the final
comparator block that the registered comparisons and Table 6 use (`results/final/controls_final_v22.json`, 1,000
runs per setting, the same in every version since v12).

| Trader | Symmetric: period 1 → 2–5 (%) | Steep: period 1 → 2–5 (%) | Lopsided: period 1 → 2–5 (%) |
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

GPT-4o-mini's and Luna's symmetric rows are genuinely this close (89.28 → 89.12 and 89.29 → 89.11).

- **No agent shows a detectable change across periods.** The largest gap between period 1 and periods 2–5 in this
  table is 1.0 point (Gemini, symmetric). Over all 39 of the agents' cells (25 confirmatory, 9 temperature-zero,
  5 finer-grid), 2 differ at |z| > 1.96, about the 2 that chance gives at 5%. Smith's alpha is also flat: for
  example, Gemma's symmetric alpha is 23.6 in the first period and 23.6 in the last, and GPT-4o-mini's 35.2 and
  35.8. The absence of a significant difference is not proof of none, but the gaps are small.
- **The learners change.** Smith's alpha falls from the first period to the last for all four learning benchmarks
  in every market, by between a third and five-sixths. Gjerstad–Dickhaut's symmetric alpha goes from 20.4 to 10.3,
  the tuned learning trader's from 30.9 to 5.3, and the smallest falls are the lopsided learning traders' (44.4 to
  27.4). That is the Smith pattern of prices converging over periods. Their efficiency
  moves too, but not always upward: up for Gjerstad–Dickhaut and the tuned trader in the symmetric and steep
  markets, down for all three learning variants in the lopsided market and for the posted-price variant in the
  symmetric one.
- **The periods of a run are close to independent.** We infer the correlation between periods of the same run from
  the correlation between period 1 and the mean of periods 2–5, computed within each setting. Pooled over 24 of the
  25 confirmatory settings, it is 0.000 (95% interval −0.02 to 0.02). The 25th setting is excluded because its
  correlation comes from a single run. Measuring it directly needs the per-period records in the run journals.

The full audit, with the code it rests on, is
`Projects/AgenticCapital/integration/period-structure-audit-2026-11-28/REPORT.md`. Its own control tables (§4.1,
§4.3) use the development control record, which differs from the final block in the first decimal; the final
block's figures above are the ones to use in the paper.

## Why it matters

1. **Misreading the design.** Without an explanation, a referee can read flat efficiency as a failure to converge,
   or as a sign the model is misspecified. The accurate statement is that the agents have no memory, and fixed
   values make each period a repeat, so convergence across periods is not something these agents could show. Our
   results concern price formation *within* a period.
2. **The benchmark comparisons average over the learners' first period.** Table 6's Gjerstad–Dickhaut efficiency
   (98.0%) is a five-period mean, and so are comparison 8's five informed benchmarks. Four of the five (all but the
   greedy order-taker) learn across periods, and their mean includes a first period before they have learned. The
   agents have no such period. The registered verdicts stand, because comparison 8 was registered as a five-period
   mean. The direction differs by benchmark: including period 1 lowers Gjerstad–Dickhaut's mean and the tuned
   trader's in the symmetric market, and raises the posted-price trader's. A reader should know we are comparing
   traders that cannot learn with traders that do.
3. **Efficiency hides speed.** Two markets can end a period equally efficient while realizing their gains at very
   different speeds. This fits the paper's own theme that similar efficiency does not mean similar trading (Table 6).
   As an illustration only, take the three development control runs saved with full event records per setting
   (15 periods each). The greedy order-taker, Gjerstad–Dickhaut and the tuned learning trader reach 90% of a
   period's final gains by turn 2 (median); zero-intelligence traders by turn 4 or 5. We don't yet know how the five
   agents compare.
4. **Scope.** §5 says "the agents had no memory, so there was no opportunity to learn". This is the concrete
   consequence, and it marks the boundary of what we claim: the institutional result is about within-period price
   formation. A test of Smith-style convergence across periods needs memory, which is our stated next project.

## What I propose

**Text (short additions, no change to any finding):**

- **§3.1:** one sentence saying values and costs are the same in every period, with one unit per period, nothing
  carried over and earnings not shown.
- **§3.2:** after "every turn starts afresh", say what the agent sees and that each period therefore restarts the
  same market. Name the lack of memory as the reason the agents cannot converge across periods.
- **§3.5:** efficiency is the period's end point. Within-period convergence for zero-intelligence traders comes from
  the market rules (Gode and Sunder 1993; Cliff and Bruten 1997). Speed of realizing gains is reported separately,
  as a descriptive measure.
- **A short results subsection, "Within and across periods",** with the two tables below.
- **§2 and §5:** tie the Smith contrast to the design.

**Tables:**

- **Table P1: efficiency by period.** The table above, with Smith's alpha in the first and last period added. Both
  splits (efficiency in period 1 against periods 2–5, and alpha in the first and last period) are measures the
  specification already registers (M1, M4), so P1 reports registered descriptive data, not new analysis. It can be
  built now from records on disk.
- **Table P2: speed of gains within a period, reported separately for each model in each market, never pooled.** The
  share of the period's final gains realized after turns 1, 2, 3, 5 and 10, and the turn at which 90% is reached,
  with the benchmarks as reference rows. This is a new descriptive measure, reported beside the registered
  comparisons and never in place of them. It needs two things:
  - for the benchmarks, a control rerun of the final block with event logging on, which makes no model calls;
  - for the agents, the run journals, which are held on Kevin's disk (`results/t51/README.md`).

## What I need from you

1. **Agreement** that the paper should include this, and where: the five places above, or fewer.
2. **Kevin, as PI:** that Table P2 goes in as an exploratory, descriptive table; and the journals, or a run of the
   read-only extraction on your machine, so the agents' rows can be computed.
3. **John:** whether the Bayesian supplement should carry Table P1 as well, or only the main text.

