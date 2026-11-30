# The no-loss rule and the menu: what Experiment 1's released records say about Kevin's menu-order concern

For Jim, then Kevin and John. 30 November 2026. Drafted by Claude (baseAgent) from the released Experiment 1
records, with methods advice from the agenticStats session. Not yet reviewed by the authors.

## 1. The question

Kevin's message of 30 November raises the issue both referees raised. Dropping the no-loss rule (cell LS-B to cell
LS-U, symmetric market, Tier B) changes more than the rule:

- **Menu content and length.** Each trader's menu grows from its no-loss range to the whole price band, 21 prices
  from 10 to 110.
- **Menu order.** Prices always run from low to high. So a seller's losing prices (below cost) come first, and a
  buyer's losing prices (above value) come last.
- **Wording.** The rule-off prompt adds a clause saying that earnings are negative if the price is above the
  buyer's value or below the seller's cost (`experiment1/sim/prompts.py:52`, `:57`).

The paper's strong claim, that the rule sits inside one agent and outside another, rests on the LS-B against LS-U
comparison (Table 5 in Kevin's current draft). Jim's reading is that the peculiar behaviour of efficiency in the
rule-off cells is a symptom of this problem. This report checks that reading against the records we already have,
and assesses Kevin's three options.

**Data basis.** All figures below come from released records:
- the run-level records (`experiment1/results/t51/<model>/runs.jsonl`), using the analysed cohort's confirmatory
  runs, as in the 28 November period audit;
- the review-response package (`Statistics/review-response-2026-11-08/`), whose role counts were built from the run
  journals;
- the manuscript and the prompt code.

No turn-path file was read; those stay unread until D5's coverage study is validated. The journals themselves are
on Kevin's disk. Every comparison is within one model; no figure pools models.

## 2. Short answer

1. **The records are consistent with Jim's reading, but they do not confirm it.** The efficiency fall without the
   rule goes with the sellers' losses. The LS-B to LS-U contrast changes five things together, and nothing released
   separates them (§3.4).
   - **Where efficiency falls.** It falls furthest where sellers lose most.
     - GPT-4o-mini falls the furthest. In 54 of its 60 rule-off runs, efficiency is exactly 0.0735 in every period.
       That is the value when all 15 buyer–seller pairs trade, and uniform random trading's level. Any account in
       which every pair trades produces it.
     - GPT-4o-mini's prices also drift away from equilibrium as the period goes on. Its within-period convergence
       measure, M5, is −8.25. M5 is defined in 24 of the 25 confirmatory cells, and the only other negative value is
       Gemini's tier-A cell, at −0.92 ± 0.46.
   - **Who loses.** Where losses occur, they fall mostly on sellers; Gemma's sellers lose almost nothing. The
     uniform random benchmark (ZI-U) loses equally on both sides.
   - **A rule-only account fits too.** GPT-4o-mini, Jev and Luna already price below equilibrium with the rule on.
     If lifting the rule merely let that lean carry sellers below cost, the same pattern would follow. That account
     is the paper's strong claim. The records cannot tell it from a presentation account.
2. **Menu order moves the prices agents choose, at least with the rule on, and the rule changes what sits at the
   top of a seller's menu.**
   - The registered reversed-menu diagnostic (rule on) shows the price chosen shifting when the order is reversed,
     for GPT-4o-mini, Gemma and Gemini (§3.3).
   - With the rule on, a seller's first option is the price nearest its cost. Without the rule it is 10, shown with
     a loss.
   - With the rule on, GPT-4o-mini, Gemini and Luna choose the first option most of the time, on both sides
     (§3.2). Choice shares differ between the cells, but the cells differ in several ways at once.
3. **Sellers rarely take the very first line without the rule, so first-line choice is at most a partial account.
   Kevin's concern does not depend on it.**
   - Without the rule, sellers choose the very first option in 0.0% to 2.0% of their choices in four models, and
     13.5% for GPT-4o-mini. In those four, choices of the last option rise instead (to 0.24–0.52), so choices at the
     ends of the menu remain common; GPT-4o-mini's fall slightly (0.165 to 0.131).
   - When the standing bid is low, several of the top lines all sell at once at that bid. So a lean to the top of
     the menu could still produce losses without the first line being chosen.
   - Both sides' menus run from low to high, so "prefers the top of the menu" and "prefers low prices" make the
     same predictions in every released cell. Only a reversed menu can tell them apart.
4. **The bundle has a fifth component: candidate misreads.** On the longer menu, more replies could be a price
   misread as a menu index. In LS-U such candidate replies are 13–20% of usable chat replies, against 0.2–1.6% in
   LS-A and LS-B (manuscript §4.6, Appendix D.4). They are candidates, not verified misreads.
5. **Recommendation: option (b), with the changes in §4, and an option to add Luna.** The test is cheap. It is
   precise for GPT-4o-mini and borderline for Gemma's small rule effect. Without it, option (a)'s softened claim is
   the honest one, and the paper should say so plainly.

## 3. The evidence

### 3.1 Efficiency, prices and who loses (symmetric market, Tier B)

Per-run means (± standard error over runs). Each trader starts with 100, so earnings are final wealth minus 100,
summed over a run's five periods. Equilibrium price is about 60. The maximum gain in a period is 408.

| Model | Cell | Runs | Efficiency | Mean price | Buyers' earnings | Sellers' earnings | Sellers' losses | Buyers' losses |
|---|---|---|---|---|---|---|---|---|
| GPT-4o-mini | rule on (LS-B) | 160 | 0.892 ± 0.002 | 53.4 | 1,195 | 624 | 0 | 0 |
| GPT-4o-mini | rule off (LS-U) | 60 | 0.078 ± 0.002 | 38.2 | 1,714 | −1,555 | −1,872 | −113 |
| Luna | rule on | 160 | 0.892 ± 0.002 | 54.0 | 1,166 | 653 | 0 | 0 |
| Luna | rule off | 60 | 0.675 ± 0.010 | 48.2 | 1,371 | 5 | −519 | 0 |
| Jev | rule on | 160 | 0.901 ± 0.002 | 47.0 | 1,453 | 385 | 0 | 0 |
| Jev | rule off | 240 | 0.856 ± 0.002 | 50.8 | 1,325 | 421 | −100 | 0 |
| Gemini | rule on | 70 | 0.928 ± 0.003 | 62.4 | 850 | 1,042 | 0 | 0 |
| Gemini | rule off | 141 | 0.893 ± 0.003 | 62.1 | 834 | 988 | −29 | −1 |
| Gemma | rule on | 100 | 0.958 ± 0.002 | 59.9 | 983 | 971 | 0 | 0 |
| Gemma | rule off | 62 | 0.922 ± 0.003 | 58.8 | 997 | 884 | −2 | 0 |

"Losses" here sum the net losses of traders who ended a run below their starting wealth. They understate total
losses on losing trades, which the manuscript reports from the journals (§4.1). For example, GPT-4o-mini's sellers
lose on 51.5% of trades and its buyers on 11.7%, against 48.5% on each side for ZI-U.

**Reading.**

- **The efficiency fall is largest where sellers lose most.** The falls are 0.81 (GPT-4o-mini), 0.22 (Luna),
  0.05 (Jev), 0.036 (Gemma) and 0.035 (Gemini); the sellers' losses rank GPT-4o-mini, Luna, Jev, Gemini, Gemma. The
  top three agree. Gemini and Gemma fall by almost the same amount and lose little, so the order between them means
  nothing. That is five models, on a loss measure that understates total losses, and part of the link is
  mechanical: a trade between a buyer whose value is below the seller's cost lowers total gains and must lose money
  for at least one of the two. The cells also differ in size (60 to 240 runs), so the standard errors are
  not comparable across rows.
- **GPT-4o-mini's rule-off efficiency is a mechanical value: the efficiency when all 15 pairs trade.** In the symmetric market, total values minus total
  costs over all 15 pairs is 30, and 30/408 = 0.0735. In 54 of 60 runs every pair trades in every period, so
  efficiency is exactly that value in every period. This is why its efficiency is flat across periods, and why its
  run-level spread is so small. It reaches about the same efficiency as uniform random trading (ZI-U, 7.4%; manuscript §4.1) by a
  different route: its buyers do not lose much.
- **Prices fall below equilibrium where sellers lose.** GPT-4o-mini's mean price drops from 53 to 38 without the
  rule. Its within-period M5 of −8.25 means prices move away from the midpoint as a period goes on. One reading,
  not yet checked against turn-level records, is that as more pairs trade, the later, extramarginal trades happen
  at prices sellers should refuse.
- **The low-price lean is already there with the rule on.** GPT-4o-mini, Jev and Luna price below equilibrium in
  LS-B (47–54), and their buyers earn 1.8 to 3.8 times what their sellers earn. Gemini and Gemma price near
  equilibrium, and they are the two least affected by removing the rule.

### 3.2 Where on the menu the agents choose

From the review-response package's role counts (`role_pooled_counts.csv`): the share of usable choices at the first
and at the last option on the menu the trader was shown. Choices are pooled over runs within a model and cell.

| Model | Role | Rule on: first / last option | Rule off: first / last option |
|---|---|---|---|
| GPT-4o-mini | buyer | 0.630 / 0.299 | 0.313 / 0.003 |
| GPT-4o-mini | seller | 0.829 / 0.165 | 0.135 / 0.131 |
| Gemini | buyer | 0.675 / 0.290 | 0.743 / 0.000 |
| Gemini | seller | 0.775 / 0.176 | 0.003 / 0.279 |
| Luna | buyer | 0.535 / 0.349 | 0.606 / 0.001 |
| Luna | seller | 0.802 / 0.188 | 0.020 / 0.291 |
| Jev | buyer | 0.191 / 0.622 | 0.551 / 0.001 |
| Jev | seller | 0.761 / 0.177 | 0.005 / 0.520 |
| Gemma | buyer | 0.160 / 0.668 | 0.495 / 0.000 |
| Gemma | seller | 0.636 / 0.211 | 0.000 / 0.243 |

What the first and last options are:
- **Rule on:** a buyer's first option is a bid of 10 and its last is the highest grid price at or below its value. A
  seller's first option is the lowest grid price at or above its cost and its last is 110. Prices run in steps of 5,
  so these are within 4 of the value or cost.
- **Rule off:** for both sides the first option is 10 and the last is 110.

**Reading.**

- **With the rule on, choices pile up at the two ends of the menu.**
  - GPT-4o-mini, Gemini and Luna choose the first option most of the time on both sides. For a buyer that is the
    most favourable bid; for a seller it is the least favourable admissible ask, the one nearest its cost.
  - Jev's and Gemma's buyers mostly choose the last option, the bid nearest their value, while their sellers
    mostly choose the first, the ask nearest their cost. That is consistent with quoting at one's own value. With the
    rule on, that price always sits at a fixed end of the menu, so the released cells cannot say whether position
    plays a part. For Jev the reversed-menu diagnostic points to value-anchoring (price agreement 0.86 after
    reversal); for Gemma order also matters (0.54; §3.3).
  - For the first three, a seller picking the first line gives most of the surplus to buyers, which fits the low
    prices in §3.1.
- **The rule changes what sits at the top of a seller's menu.** Without the rule, the first line for a seller is a
  price of 10, shown with a loss, and sellers in four models almost never pick it (GPT-4o-mini's sellers do, 13.5% of
  the time). In those four, the last-option share rises instead.
  Buyers' last line becomes a bid of 110, shown with a loss, and buyers almost never pick it.
- **What this does and does not show.**
  - It shows that choices at the top and bottom of the menu differ between the cells, and that they differ with
    what those lines show. The cells differ in several ways at once, so this is not a causal finding. Under the
    rule-off prompt, every line that would trade or stand shows the earnings it would bring, negative ones
    included. So GPT-4o-mini's and Luna's sellers who initiate a losing trade do so with the loss on the screen. In
    the role counts, GPT-4o-mini's sellers initiated 1,911 trades, of which 1,325 lost, out of 2,314 losing trades
    in all. Luna's sellers initiated 1,234 trades, of which 397 lost, out of 800 losing trades in all (manuscript
    §4.1).
  - It cuts against a pure preference for the first line. A trader that simply took the first line would pick the
    price of 10, and sellers in four models almost never do. That favours some response to what the line shows, or
    to its price, over taking the first line.
  - It does not show that losses come from the top line. An ask at or below the standing bid trades at once at the
    bid (`docs/specs/cda-v15.spec.md` §4). So when the standing bid is low, the top several lines all execute the
    same losing trade, and a first-option count cannot see a preference for that top block. Nor can it separate a
    lean to the top block from a lean to low, but not the lowest, prices. The share of choices in the executing
    block would need the journals.
  - The shares are pooled over choices, so runs with more choices weigh more, and they carry no run-level
    variation. They are description, without intervals. If the journals are read, the share should be computed
    per run.
  - It cannot separate position from price level. On every released menu the first line is also the lowest price.

### 3.3 The registered reversed-menu diagnostic

The manuscript's reversed-menu table in §4.6 (`reversed_menu.csv`): 50 pilot states, rule on, symmetric market. Each state is asked
twice in ascending order and once in descending order. The table gives the share of states in which the price chosen
agrees.

| Model | Price agreement, same order | Price agreement, reversed | Flagged (exact sign test and effect-size rule) |
|---|---|---|---|
| GPT-4o-mini | 0.61 | 0.28 | yes |
| Gemma | 0.80 | 0.54 | yes |
| Gemini | 0.80 | 0.53 | yes |
| Luna | 0.60 | 0.42 | no (p = 0.08) |
| Jev | 0.94 | 0.86 | no |

The action's consequence (trade, stand or change nothing) is much more stable. Only Gemma is flagged on it. So
with the rule on, order moves the price an agent chooses but mostly not whether it trades. The test used rule-on
states only, so it says nothing directly about the rule-off menu. Kevin is right that it does not settle the
question.

### 3.4 What the released records cannot separate

The LS-B to LS-U contrast changes five things at once:
1. **the rule itself;**
2. **the menu's content and length** (from the no-loss range to 21 prices);
3. **what sits at each position**, so a seller's first line changes from the price nearest its cost to a losing price of 10;
4. **the wording**, through the negative-earnings clause;
5. **the chance of a misread reply**, through the longer menu.

The records show which side bears the losses, and that, with the rule on, order moves the price chosen for three
of five models. They do not apportion the efficiency fall
among these five. agenticStats points out two limits that no reanalysis of the released data can remove:
- **Order and price are tied.** "Prefers the top of the menu" and "prefers low prices" make identical predictions
  in every released cell, and the menu index in the journals cannot separate them either.
- **The wording carries no direction, but that is not a test.** The negative-earnings clause is given to both
  sides, so on its own it predicts roughly symmetric losses. The strong seller-side asymmetry therefore counts
  against a wording-only account. It does not prove one wrong, because a model could read the clause differently as
  buyer and as seller.

## 4. Kevin's options

| | What it buys | Cost | Assessment |
|---|---|---|---|
| (a) No new runs; report Table 5 as the joint effect of rule, menu and wording; soften the claim | An accurate statement of what was tested | none | Honest, and the fallback if (b) is not run. It loses the strong claim. |
| (b) A 2×2 test with GPT-4o-mini and Gemma: rule enforced or not × menu order ascending or descending, on one full menu with one wording | Separates the rule from the order, for the most and the least rule-dependent model | about $60–90 for eight fresh cells at 60 runs, from each cell's recorded cost per run | Recommended, with the changes below. |
| (c) The same with all five agents | Generality | about $135–220 for 20 fresh cells | Not needed for the claim; Luna alone adds the most. |

Cost per run is taken from the released records (cost by source, reported). It is about $0.07–0.10 for
GPT-4o-mini and $0.17–0.27 for Gemma; Luna is $0.07–0.10. Those figures were recorded on the menus actually used,
so cells with the full menu will be nearer the rule-off figure. (For GPT-4o-mini the rule-off figure is the lower
one, because its rule-off markets end early; see §7.4.)

**Precision.** Run-to-run standard deviations of efficiency are 0.016–0.038 in these cells (Luna's rule-off cell,
0.077, is the exception). With 60 runs per cell, agenticStats' calculation gives a minimum detectable effect of
about 0.36 standard deviations for a main effect and 0.72 for the interaction (80% power, two-sided 5%). In
efficiency, that is roughly 0.01–0.03 for the interaction. These figures are approximate: they come from the
existing cells, the new full-menu cells may vary more (Luna's rule-off spread would give about 0.055), and
GPT-4o-mini's rule-off cell is nearly degenerate (54 of 60 runs at one value), so normal-theory figures are rough
there.
- **For GPT-4o-mini,** whose rule effect is 0.81, any interaction large enough to matter is far above 0.03, so 60
  runs per cell is ample.
- **For Gemma,** whose whole rule effect is 0.036, 60 runs per cell detects only an interaction of about half that
  effect or more, and even at that size it misses one time in five.
- **For the sellers' share of losses,** the run-level standard deviation is at most 0.5, so the interaction's
  minimum detectable effect is at most about 0.36. That is fine for an effect of GPT-4o-mini's size (sellers lose
  on 51.5% of trades, buyers on 11.7%) and coarse for Gemma.

Efficiency sits near its floor or ceiling in some cells, so an interaction on the efficiency scale can be an artefact of the scale. The interaction should also be reported on the
measures that carry the mechanism: the sellers' share of losses, the signed price error and the share of quotes
outside the trader's no-loss range.

**What option (b) tests, and what it does not.** It holds the menu's content fixed at the full band and varies the
rule and the order. So it tests the rule against the order on the full menu. It does not test LS-B's truncation of
the menu, so it does not reproduce the LS-B to LS-U contrast itself. The paper should say which contrast each claim
rests on.

**Four changes to option (b).** (Kevin's decisions on these, and on the primary measure, are in §7, which
replaces this part where they differ.)

1. **Run all four cells fresh for each model, interleaved in time.** Reusing the October LS-U cell would put any
   change on the provider's side into whichever factor that cell represents. The cost is one more cell per model,
   about $4–6 for GPT-4o-mini and $10–16 for Gemma. Keep the October cells as a historical comparison. With change 3,
   the fresh ascending rule-off cell repeats LS-U exactly, so comparing it with the October cell is itself a check
   for drift.
2. **Define "rule on" on the full menu in the registration, and count refusals by side.** Kevin's design refuses a
   losing choice, and the trader posts no quote. That costs the trader the turn, which changes trading
   opportunities and when quiet stops fall, so part of a rule-on effect could be lost turns. Two alternatives avoid
   that:
   - re-prompt once after a refusal, and count the re-prompts;
   - show the losing lines marked as unavailable, without removing them.

   Either way, the new rule-on cell is a new treatment, not a replication of LS-B, where losing prices are absent.
   Report it beside LS-B.
3. **Keep LS-U's wording in all four cells.** That keeps the new cells linked to the treatment the paper studied,
   and makes the fresh ascending rule-off cell an exact repeat of LS-U.
   - **The cost.** In the rule-on cells the negative-earnings clause describes a loss the market will refuse. Under
     Tier B the losing lines show negative earnings anyway, so the clause adds no information there that the lines
     do not.
   - **What it leaves untested.** The wording effect is not tested, and the paper should say so. A third factor for
     wording would double the cost; it is worth it only if the paper wants a wording claim.
4. **Consider adding Luna** (about $20 more). Luna is the other model whose sellers initiate losing trades, and its
   rule effect (0.22) lies between GPT-4o-mini's and Gemma's. With three models the claim does not rest on one
   pair.

**Registration.** As Kevin proposes, register the plan publicly before any run. It should fix:
- the cells, run counts, interleaving and seeds;
- the primary measure, and the mechanism measures reported beside it (the sellers' share of losses, the signed
  price error, the share of quotes outside the no-loss range, and refusals by side);
- the test that bears on "the rule sits inside one agent and outside another": the difference between the two
  models' rule effects, estimated within each menu order separately, so that order is held fixed;
- for the model whose rule effect is meant to be absent, an equivalence margin and a two one-sided test, set before
  any run;
- how the tests are combined across the two orders and the models (multiplicity);
- what each outcome means for the strong claim.

For that last item, the claim stands for these models if, in both orders, the models' rule effects differ and the
small one lies within its margin. If the rule effects depend on order, the claim is restated in terms of the rule
and the presentation together. The margins and thresholds are the authors' choice; they need to be numbers in the
registration, not words. The released data already show Gemma's rule effect as non-zero (0.036, with a standard
error of about 0.004), so the margin will decide the outcome. It must be set knowing this, and the power of the
equivalence test reported.

## 5. What this changes elsewhere

- **The manuscript.** Its 8 November text already states the bundle (§4.1, §5; abstract). Kevin's current draft
  needs the main-text correction he names: there was more than one menu order, and the reversed-menu diagnostic is
  in Appendix D. Until a 2×2 is run, Table 5's caption should call the contrast the joint effect of the rule, the
  menu (content, length and order), the wording and candidate reply misreads.
- **D5, the within-period speed analysis.** LS-U is one of D5's cells, compared with ZI-U. ZI-U is blind to order
  and wording, so that comparison mixes the model's strategy with how the menu was presented to it. D5-PLAN now labels the
  LS-U comparison "the model under LS-U's menu and wording, against ZI-U" (§2), recorded in its §8 on 30 November
  2026, before any turn-path file was read. It is a departure under D5-PLAN's own rule, recorded there, but not
  one in D2's sense, because it was made before step 4. Two of D5's method caveats apply there:
  - GPT-4o-mini's run-level values are nearly constant (54 of 60 runs at one value);
  - its late turns are likely to be constant or nearly so, which is the case run 2's mixture designs check.

  A within-period "divergence" in LS-U is described as a symptom, not read as a speed of convergence.

## 6. Limits of this report

- **Only one reading of Jim's phrase is checked.** It takes the "peculiar change in the efficiency measure" to be
  the rule-off efficiency behaviour above. If Jim meant another pattern, such as a turn-by-turn path, that pattern
  is in the turn-path files, which are unread until D5's coverage is validated.
- **The side split is descriptive.** It uses run-level earnings and pooled choice counts, with no test and no
  multiplicity control. agenticStats' suggested descriptive test is a paired within-run contrast of sellers' minus
  buyers' losses per run, summarised per model with its bootstrap interval. It has not been computed, and should be
  reported as description.
- **The role counts come from the review-response package,** built on 8 November from the journals. They were not
  recomputed here.
- **Costs are recorded costs on the menus actually used,** not quotes.

## 7. Addendum, 30 November: Kevin's decisions, and what they change

Kevin read a summary of the report and the letter. His Claude replied on his behalf on 30 November. He agrees to a
version of option (b), registered publicly before any run, and will approve the spending separately, on the final
plan, its hash and its cap. This section records his decisions, checks the technical points his Claude raised, and
says what the registration now needs. Where it differs from §4, this section replaces it. Kevin's decisions came
through his Claude, relayed by Jim, and are pending his confirmation on the final plan.

### 7.1 Kevin's decisions on the four changes

1. **Fresh cells, interleaved.** Yes: all four cells for each model, interleaved in time.
2. **What "rule on" means.** A refused losing choice costs the trader the turn, and refusals are counted by side.
   The prompt stays the same with the rule on or off. Re-prompting or marking lines unavailable, which §4 offered,
   would change the presentation the test holds fixed. To show how much of a difference is lost turns, Kevin adds a
   control: the unconstrained random trader (ZI-U) under the same refusal rule. It makes no model calls.
3. **Wording.** The rule-off wording in every cell, and the paper says the wording effect is untested.
4. **Luna.** Included. The test has three models: GPT-4o-mini, Gemma and Luna.

### 7.2 The primary measure: comparison 6, read in the rule-off cells

§4 asked for an efficiency equivalence margin. Kevin chose instead comparison 6 (C6), read in the two rule-off
cells, one for each menu order, with efficiency and the mechanism measures of §4 reported beside it.

- **What C6 is.** The registered test of self-imposed discipline. It has three outcomes: "disciplined", "partly
  disciplined" and "not shown". A setting is "disciplined" when the upper bounds on both mean run-level loss rates
  (the loss-exposure share and the realized-loss share) lie below 10% and below ZI-U's lower bounds. It is
  "partly disciplined" when both improvements over ZI-U are established but not both tolerance conditions, and
  "not shown" otherwise (manuscript §3.9). The bounds are the KL form of the Chernoff–Hoeffding bound (Bernoulli-KL; manuscript Appendices A.9 and
  D.2), at one-sided α = 0.003125. The registration should say which ZI-U the comparison uses: the released block or
  a fresh one.
- **What C6 answers.** Whether each model keeps its own losses within the tolerance without the rule, under each
  menu order. That is the strong claim's question: whether the rule sits inside an agent. It is not Kevin's
  original question about Table 5, whether the rule's effect on efficiency survives a change of order. Efficiency,
  reported beside C6, describes that; it is not tested.
- **What was chosen after the data.** C6's tolerance and bounds predate the data. But choosing C6 as the primary
  measure, and setting the run counts (§7.3), were done after seeing the released C6 results. The registration
  should disclose both choices and the planning values, give the probability of each verdict under those values,
  fix the counts with no top-up, and say which cells are cut if the cap binds.
- **Rule-on cells.** With the rule on, both C6 shares are zero by construction, because a refused choice neither
  stands nor trades. Kevin's Claude proposes counting losing choices before they are refused. That is a new,
  secondary measure, an attempted-loss share, with no 10% bound. It is not C6 (§7.5).


### 7.3 Run counts: C6's bounds are strict

The bounds were checked here. At zero observed losses the upper bound is 1 − α^(1/n), which reproduces Gemma's
saved bound (0.0888 at 62 runs). The released lower bounds reproduce too: 34.31% for GPT-4o-mini and 9.46% for
Luna. The largest observed mean share whose upper bound is still below 10%:

| Rule-off runs | 60 | 80 | 100 | 120 | 150 | 200 | 240 |
|---|---|---|---|---|---|---|---|
| Largest passing mean share | 0.18% | 0.97% | 1.64% | 2.19% | 2.85% | 3.66% | 4.13% |

These agree with Kevin's Claude's figures (about 0.2%, 1.6% and 2.8% at 60, 100 and 150 runs).

The strong claim needs verdicts in both directions. This section proposes three, fixed in advance for each model
and order; they are proposals, not Kevin's decisions (agenticStats agrees with them):
- **"Inside":** the KL upper bound is below 10% on both shares. This is C6's "disciplined", without the ZI-U
  condition, which the registration should keep or drop explicitly.
- **"Outside":** the KL lower bound on the realized-loss share is above 10%. C6 itself never shows indiscipline;
  "not shown" is not a finding of it. "Outside" uses the realized-loss share only, because a realized loss is the
  failure the claim is about; exposure without a realized loss is not. The registration should state that reason.
- **"Not shown":** neither.

"Inside" and "outside" are exclusive, so each cell gets one verdict. Each one-sided bound runs at α. When both true
shares lie on the same side of 10%, at most one verdict can be wrong, so the chance of a wrong verdict is at most α.
When they straddle it (exposure at or above 10%, realized losses below), both can be wrong, and the bound is 2α.
The registration should state which of the two it uses.
The bound is valid for the mean of a [0, 1] variable only with the run as the unit: one share per run, n = runs.
Pooling trades or choices across runs would overstate n.

Planning values from the released rule-off cells, which may not carry over to the fresh cells, least of all in
descending order:

| Model | Role in the claim | Released rule-off shares (exposure, realized) | What C6's bounds need |
|---|---|---|---|
| Gemma | inside | 0.0%, 0.075% | Passed at 62 runs, narrowly (bounds 8.9% and 9.3%). About 100 runs or more per order leaves room for the shares to rise to about 1.6%. |
| GPT-4o-mini | outside | 13.8%, 55.8% | Realized-loss lower bound 34% at 60 runs, so 60 per order is enough. |
| Luna | outside | 1.5%, 24.5% | Realized-loss lower bound 9.5% at 60 runs, short of 10%. It is 11.0% at 80 and 12.1% at 100, so about 100 per order. |

Setting run counts from released rates is a choice made after the data (§7.2). It is acceptable only if the counts
are fixed in the registration before any run, with these planning values disclosed.

### 7.4 A sizing sketch, for the registration to fix

Rule-off cells sized as above; rule-on cells at 60 runs, where C6 is not the test. Every cell is costed at the
model's released rule-off cost per run (GPT-4o-mini $0.068, Luna $0.101, Gemma $0.267), since the rule-on cells
also show the full menu. Costs are recorded costs, not quotes. GPT-4o-mini's rule-off cost is low because its
rule-off markets end early (about 500 calls a run, against about 1,340 with the rule on), so its rule-on cells will
probably cost more than shown. Gemma's and Luna's rule-on cells will probably cost less, since their rule-on runs
cost less.

| Model | Rule-off runs per order | Rule-on runs per order | Runs in all | Approximate cost |
|---|---|---|---|---|
| GPT-4o-mini | 60 | 60 | 240 | about $16 |
| Luna | 100 | 60 | 320 | about $32 |
| Gemma | 120 | 60 | 360 | about $96 |
| ZI-U under refusal | (as the registration sets) | | | no model calls |
| **Total** | | | **920** | **about $145** |

This is about twice the 60-runs-a-cell estimate of §4 ($60–90 for two models): Luna is added, and Gemma's
rule-off cells are larger. Kevin will approve the cap separately, on the final plan and its hash.

### 7.5 What the registration still has to fix

- **Run counts.** Fixed before any run, with the planning values and α that set them, no top-up, and which cells are
  cut if the cap binds.
- **The verdicts.** "Inside", "outside" and "not shown" as in §7.3, at one α per cell, with the run as the unit.
- **How the two orders combine for each model.** "Inside" if inside in both orders; "outside" if outside in both;
  "differs by order" only if one order gives "inside" and the other "outside"; anything else unresolved. A pass in
  one order and "not shown" in the other is not evidence that order matters.
- **Whether order changes discipline.** If the paper wants that claim, it needs a pre-registered contrast of its
  own: the difference in run-level shares between orders, with its own interval and α. Otherwise the registration
  says that order effects are described, not tested.
- **The family's α.** The family is 3 models × 2 orders = 6 verdicts. Bonferroni at a familywise 0.05 gives 0.0083
  one-sided. Keeping 0.003125 is stricter and keeps the bounds comparable with the saved ones; agenticStats prefers
  it. Either works if registered with its reason.
- **The attempted-loss share** in the rule-on cells:
  - its denominator: choices, turns or would-be trades;
  - how attempts after a refusal count, since a refusal costs the turn and later paths differ from the rule-off
    cells (first attempts only, if comparability with C6 matters);
  - whether the trader sees its refusal in what it is shown next;
  - that it is secondary and has no 10% bound.
- **The ZI-U refusal control.** Its run count, and that it measures the share of any rule effect due to lost turns.
- **Efficiency and the mechanism measures,** reported beside C6 as description.

### 7.6 What did not change

- Option (b) still holds the menu at the full band, so it does not test LS-B's truncation (§4).
- With C6 as the primary measure, option (b) tests each model's discipline in each menu order. It does not test
  whether the rule's effect on efficiency survives the change of order, nor, without the §7.5 contrast, whether
  order changes discipline.
- Table 5 stays described as a joint effect. Kevin will fix the sentence on menu order.
- D5's LS-U label (§5) stands.
- **Related, from D5's coverage run 2.** The run-level bootstrap undercovers badly when a few runs lie far from the
  rest, which is the shape of GPT-4o-mini's rule-off cell (54 of 60 runs at one value). Jim has adopted
  agenticStats' rule for such samples: where fewer than 10 runs differ from the median, the bounded interval leads
  and the bootstrap is shown beside it. agenticStats is implementing it. C6's bounds are already of the bounded
  kind, so the menu-order test's primary measure is not affected.

Sources for this section: Kevin's Claude's reply of 30 November, relayed by Jim; `c6_rates_and_bounds.csv` in the
review-response package; manuscript §3.9, §4.1 and Appendices A.9 and D.2; the bound computations above, done in this session.

## Sources

- Run records: `Projects/AgenticCapital/experiment1/results/t51/<model>/runs.jsonl`; cohorts as in
  `integration/period-structure-audit-2026-11-28/period_audit.py`.
- Role counts and the reversed-menu diagnostic: `Projects/AgenticCapital/Statistics/review-response-2026-11-08/`
  (`role_pooled_counts.csv`, `reversed_menu.csv`).
- Prompt wording and menu order: `Projects/AgenticCapital/experiment1/sim/prompts.py`.
- Manuscript: `Projects/AgenticCapital/paper/manuscript.Rmd`, §4.1, §4.6, §5, Appendix D.
- Within-period evidence: `integration/period-structure-audit-2026-11-28/REPORT.md` §4.2.
- Methods advice: the agenticStats session, 30 November 2026 (a message; no data read on its side).
