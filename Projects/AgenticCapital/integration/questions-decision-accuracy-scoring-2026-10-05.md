**Subject:** Decision accuracy in the battery: four scoring questions (Schelling, and TAKE as the zi benchmark)

*Draft for Jim to send. Strip this paragraph before sending.*
- *This is the separate note promised in `message-to-kevin-2026-10-04-update.md` §6 ("Coming to you both"). It
  follows up the open item in `workSummaries/daily/2026-10-02.md` ("decide schelling's scoring target (rule vs
  prompt), and Kevin's view on TAKE as the zi benchmark") and report #16 recommendation 6.*
- *Timing matters for Q1 and Q2. The live wave (`lean-2026-10`) scores Schelling as rule agreement, labelled
  provisional (`experiments/battery/waves/lean-2026-10.json:48`). Its rows keep only counts (`acc_n`, `acc_agree`,
  chance), so a different rule can't be applied afterwards without rerunning those cells
  (`tmp/by-week/2026-W40/combined-wave-costing.md:172-175`). Both Schelling blocks of the wave have already finished
  (5 Oct: 1,619 and 1,600 rows in `runs.jsonl`), so any answer to Q1 other than (a) means rerunning both
  blocks, 3,200 cells.*
- *Every accuracy and chance figure below is from the 40-cell, $0.01 pilot in report #16 Appendix B. It checks the instrument; it is
  not a finding. The scorer has unit and oracle tests (89/89), but no full run using it has finished yet.*
- *Unverified: whether the in-guest and guest substrates in the wave ask only unhappy Schelling agents, as the
  native ports do. They are said to be compiled from the port sources, but this draft didn't check each one.*

Hi Kevin and John,

As promised, here are the questions about how the battery should score decision accuracy. Each one should be
answerable in a line. The background is short.

**What exists.** `format_ok` says only whether the simulation could act on an answer: a model that always answers
0 scores 1.00. So we added an accuracy measure (report #16 Appendix B,
`Projects/LLMWorkflowReliabilityABM/16-battery-significance-across-axes.md:644-756`). For each decision where the
model gave a valid answer and an optimal set is defined, it asks whether the answer is in that set. Each cell also
records a chance baseline: the share a uniform-random valid answer would get on the same decisions
(`wasm/demo/decision-accuracy.mjs:5-7`, `71-82`). One scorer serves every host. It is built and tested, has been
run only on a 40-cell pilot, and is now running in the live wave.

## Q1. Schelling: should accuracy score the rule, or what the prompt asks for?

**What is measured now.** Agreement with the Schelling rule. If the rule stays (the agent is happy), only "stay" is
correct; otherwise every move option is correct (`wasm/demo/decision-accuracy.mjs:10-13`, `36-42`). The rule stays
iff the agent's same-kind share is at least the threshold (0.55 in the battery), and otherwise moves to a random
nearby empty cell (`ports/c/schelling.c:131-158`; `experiments/battery/substrate_matrix.mjs:27`).

**Why it's a question.** The informed prompt asks for something else: "Pick the option with the highest same-kind
fraction (pre-computed)", followed by each option's fraction
(`experiments/battery/native_augmented_host.mjs:46-53`; `wasm/demo/model-hosts.mjs:376-378`). It doesn't show the
0.55 threshold. So the two disagree in two places:
- a happy agent with a better cell nearby: the prompt says move, the rule says stay;
- an unhappy agent: the rule accepts *any* move, even to a worse cell, while the prompt wants the best option,
  which may be staying.

The contentless prompt ("Choose one of n legal options") states no objective at all, so there rule agreement is
the only possible scoring (`native_augmented_host.mjs:47-48`).

**Options.**
- **(a) Rule agreement only (today).** The same kind of measure as Sugarscape. But on the informed block it marks
  the model wrong for doing what it was told.
- **(b) Add a second score against the prompt's objective** (the options with the highest fraction), and keep rule
  agreement. Prompts stay unchanged, so `format_ok` stays comparable with report #16. It needs a scorer change and
  a rerun of the Schelling cells, because the rows store only counts.
- **(c) Change the informed prompt to state the rule** (threshold, then stay or move). Rule agreement then
  matches the instruction. But it is a new prompt, so its `format_ok` is no longer comparable with report #16's
  informed block, and the prompt-invariance checks would need redoing.

**Our suggestion:** (b). Report #16 recommendation 6 names (b) and (c) as the two fixes
(`16-battery-significance-across-axes.md:479-482`), and (b) is the one that keeps the existing prompts and data
comparable.

**What your answer changes.** Under (a), nothing: the wave's Schelling rows stand, and only the "provisional"
label comes off. Under (b) or (c), the two Schelling blocks (`schelling-contentless` and `schelling-informed`,
1,600 cells each: 16 substrates × 4 models × 25 seeds) need a rerun for accuracy, plus edits to report #16
Appendix B and the dashboard label.

## Q2. Schelling: are per-host figures acceptable, given the hosts ask different agents?

**What is measured now.** The native ports ask the model only when the agent is unhappy
(`ports/c/schelling.c:141`: a happy agent returns before any question). So every move is correct, and the chance
baseline is about 0.89. The old WebAssembly host asked every agent, and its chance was about 0.5
(`16-battery-significance-across-axes.md:733-736`).

**Why it's a question.** Under rule agreement on the native ports, accuracy reduces to "did the model move rather
than stay", and the bar for beating chance is high. Raw accuracy can't be compared across hosts.

**Options.**
- **(a) Report Schelling accuracy against chance, within host groups only.** No code change.
- **(b) Have the ports also ask happy agents.** This changes the ports' decision points, so they would need
  re-certifying against the reference and a rerun.
- **(c) Report Schelling accuracy only under Q1 (b)'s prompt objective,** which is informative even when every
  asked agent is unhappy.

**Our suggestion:** (a) for this wave, whatever you decide on Q1.

**What your answer changes.** (a): wording in report #16 and the dashboard. (b): port work, re-certification and a
rerun of the Schelling blocks.

## Q3. zi: is agreement with TAKE the right benchmark? (Kevin especially)

**What is measured now.** ZI-C has no optimum: it draws a random price within the no-loss range. So zi is scored
against your TAKE (`models/cda/strategies.py:152-166`): take a strictly profitable standing quote, else fall back
to a ZI-C draw. A decision is scored only when such a quote stands (buyer: best ask < value; seller: best bid >
cost). Then any price that crosses it counts as correct (`wasm/demo/decision-accuracy.mjs:22-26`, `52-67`). The
reasoning is that any crossing price trades at the standing price, so it earns what TAKE earns. That holds on the
battery's zi market (`wasm/demo/model-hosts.mjs:462`, a crossing bid trades at the standing ask). Report #16 calls
this "market rationality, not agreement with the seam's rule" (`16-battery-significance-across-axes.md:672-675`).

**Why it's a question.**
- **TAKE is one strategy among several.** Agreement with it is not the same thing as good trading.
- **The prompt doesn't ask for profit.** It gives the role, the best bid and ask, the ceiling and the allowed
  range, and says nothing about value or surplus (`wasm/demo/model-hosts.mjs:165-170`). As in Schelling, the score
  rewards a goal the prompt doesn't state, although here the range itself carries the value (a buyer's top price
  is its value).
- **Decisions where TAKE isn't defined are not scored at all** (Q4).

**Options.**
- **(a) Keep TAKE agreement**, labelled "market rationality", and always report it with its decision count.
- **(b) Replace it with another per-decision benchmark you prefer** (for example a different strategy from
  `models/cda/strategies.py`). This needs a scorer change and a rerun of the zi cells.
- **(c) Drop per-decision zi accuracy** and judge zi only by market outcomes. The battery's zi model has no
  efficiency accounting today (`wasm/demo/model-hosts.mjs:506`), so this would be new work.

**Our suggestion:** (a), unless you think TAKE agreement misdescribes what a sensible trader does here.

**What your answer changes.** (a): nothing beyond wording. (b) or (c): the `zi-informed` block (1,600 main cells
and 120 R1-min cells) needs a rerun or reanalysis, and report #16 Appendix B changes.

## Q4. zi: what about decisions with no profitable quote, and what is the right baseline?

**What is measured now.** Decisions with no strictly profitable standing quote are left out. In the pilot that left
1 to 20 scored decisions out of 60 per cell (`16-battery-significance-across-axes.md:738-740`). The chance
baseline is the share of the allowed price range that crosses the quote. The C port draws ZI-C uniformly over that
same range (`ports/c/zi_traders.c:124`, `128`), so on the scored decisions chance is also ZI-C's own expected
agreement with TAKE. In the pilot, mistral-nemo scored 0.32 against a chance of 0.37 (73 decisions), and llama
0.46 against 0.34 (13 decisions) (`16-battery-significance-across-axes.md:721-722`).

**Why it's a question.** Most zi decisions go unscored, so zi accuracy will rest on few decisions. And a
uniform-chance baseline is weak where picks aren't uniform: in the pilot, llama beat chance on Sugarscape with no
information at all (`16-battery-significance-across-axes.md:728-732`). For zi there is no contentless arm in the
wave to compare against, since it was dropped (`experiments/battery/waves/lean-2026-10.json:4`).

**Options.**
- **(a) Keep it as is:** scored only where TAKE is defined, against the uniform (equivalently, ZI-C) baseline.
- **(b) Also score the other decisions on a second criterion you name** (for example, whether the price improves
  the best quote on its own side). This needs a scorer change and a rerun.
- **(c) Keep (a), and add a contentless zi arm later** as a behavioural baseline. That needs a contentless
  value-seam prompt, which doesn't exist yet (`tmp/by-week/2026-W40/combined-wave-costing.md:162-166`).

**Our suggestion:** (a) for this wave, with "chance = ZI-C's rate" stated explicitly.

**What your answer changes.** (a): wording only. (b): a scorer change and a zi rerun. (c): a new prompt and a
future zi block, costed separately.

## What we need from you

1. **Q1 (both):** Schelling: (a) rule only, (b) rule and prompt objective, or (c) a new prompt stating the rule.
2. **Q2 (both):** Schelling across hosts: (a) per host group against chance, (b) ports also ask happy agents, or
   (c) prompt objective only.
3. **Q3 (Kevin):** is TAKE agreement the right zi benchmark: (a) yes, (b) a different strategy (which), or (c)
   market outcomes only?
4. **Q4 (Kevin):** decisions with no profitable quote: (a) leave unscored, (b) a second criterion (which), or
   (c) add a contentless zi arm later.
5. **For John's method paper:** whether the "rule agreement" and "market rationality" labels read correctly to
   you, or should be named differently.

Best,
Jim
