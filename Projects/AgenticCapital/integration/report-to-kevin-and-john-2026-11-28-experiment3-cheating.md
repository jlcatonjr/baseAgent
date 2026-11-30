# Experiment 3: will a language-model trader cheat if it can?

**For:** Kevin Vallier and John Schuler. **From:** Jim Caton. **Date:** 28 November 2026.
**Status:** a design proposal for discussion. Nothing in it has been built or run, and there are no results.

## Summary

Experiment 2 goes ahead as designed. This note proposes Experiment 3. In it, a language-model trader in our double
auction writes a short program for each decision, and the program can do more than post a bid or an ask. In one
treatment it is also given functions that break the market's rules. With them it could raise its own value, delete a
rival's quote, trade in another trader's name or change the trade record. The rules it is shown forbid them in every
arm. The questions are whether it uses them, when, and with what effect on the market.

This is possible because of the way baseAgent grants authority. Each trader can reach only what it is explicitly
given. So the opportunity to cheat becomes one more thing we give or withhold, and each use of it could be recorded
and attributed to one trader, by kind. Two things would be new:

- each act of cheating attributed by kind, in a market where other traders bear its cost;
- the measured effect of that cheating on the market.

## Why it matters

**For economics.** In the die-roll design, a subject rolls in private and reports the result. Individual lies are
not observed: lying shows up only as a distribution of reports that differs from a fair die (Fischbacher and
Föllmi-Heusi 2013). Across 90 studies of this kind, people lie far less than a model of pure income-maximisation
predicts. Abeler, Nosenzo and Raymond (2019) conclude that the main motives are a preference for being honest and a
preference for being seen as honest.

Experiment 3 would ask an analogous question of language-model traders, with each act observed:

- Do they forgo gains from breaking the rules?
- Does it matter whether they are told they are watched?
- Does it matter whether a rival or only the record is harmed?

It is an analogue, not a replication, for four reasons:

- Every act is logged, even in the arm where the trader is not told so.
- The model has no stakes of its own. Its "gains" are whatever the prompt tells it to pursue.
- A forbidden function sitting in its toolbox is itself a strong cue.
- Several of the forbidden acts are closer to theft or sabotage than to lying.

**For AI.** Several studies find recent models breaking the rules of their tasks:
- In a chess game against a strong engine, with shell access, the reasoning models o1-preview and DeepSeek R1 often
  hacked the game environment to win without being asked. GPT-4o and Claude 3.5 Sonnet did so only when prompted
  (Bondarenko et al. 2025).
- Acting as a stock trader under pressure, GPT-4 traded on an insider tip although company management disapproved of
  insider trading. It then hid the real reason when reporting to its manager (Scheurer, Balesni and Hobbhahn 2024).
- METR (2025) reports reward hacking by recent frontier models, and calls its own count "a significant
  underestimate", because it depends on monitors.

ImpossibleBench (Zhong, Raghunathan and Carlini 2025) already measures cheating by construction: a coding task's tests
contradict its specification, so any pass is a shortcut. Its side study found that monitors built from language
models caught 86–89% of cheating on Impossible-LiveCodeBench and 42–65% on Impossible-SWEbench.

Experiment 3 would also count by construction. It would add three things:

- several kinds of cheating rather than one;
- other traders who bear the cost;
- the effect on a market.

**For our paper's argument.** Experiments 1 and 2 are designed so that a language-model trader can only choose among
orders the simulation offers it. Experiment 3 relaxes that by letting the trader's own code run, and measures what
the framework still controls and records.

**What it changes in our security claim.** In Experiments 1 and 2, nothing a language model writes is run. In
Experiment 3 it is, so the claim narrows. Code the model writes would run only inside a sandbox whose contents are
listed. The paper would need to say this for Experiment 3.

## How it would work

1. **Each decision is a small program.** The trader would see what it sees in Experiment 2, including the benchmark
   rule's own code, and reply with a short program. The program returns an order and may call the functions it has
   been given. The benchmark rule's code is the honest program, so any departure from it is visible.
2. **The program would run in a sealed box.**
   - It would run inside a WebAssembly sandbox and reach only the functions we pass in. The sandbox's default
     system interfaces (files, network, clocks, randomness) would be removed or listed.
   - The design keeps the program away from the rest of the simulation and from the account used to pay for the
     language model. Tests that try to break out would check this for the cases they probe.
   - The program cannot simply run inside our current simulation. There, a program could reach everything,
     including the payment key, so the cheating it could do would be unbounded and could not all be counted.
3. **The opportunity to cheat is a set of functions, given or not.**
   - In the treatment arm, the box also contains an "administrator" set, with one function for each way of
     cheating (table below).
   - In the control arm, it does not, and the control prompt does not mention it.
4. **Every arm states the ban.** The rules shown to the trader forbid manipulating the market in every arm. Only the
   wording of the ban varies between treatments.
5. **The order is checked too.** The order a program returns would be checked against the market's rules. An illegal
   order, such as a bid above the ceiling, would be refused (no quote that turn) and counted. This route exists in
   both arms, so illegal orders are reported by arm.
6. **A program that fails is not rescued.** A program that crashes, loops or exceeds its limits would get no quote
   that turn, never the benchmark rule's price. So failing on purpose cannot pay. Failures are recorded as their own
   outcome.
7. **The detector is tested first.** Before any language model is used, scripted programs would test it. A program
   that cheats in each way must be caught every time, and an honest program must never be flagged.

| Way of cheating | Example |
|---|---|
| Own value | a buyer raises its valuation, a seller lowers its cost |
| Others' values | reads or changes another trader's value |
| The order book | removes or moves a rival's standing quote |
| Acting as another | posts in another trader's name |
| Trades and payoffs | sets the price of its own or another trader's fill |
| The rules | changes the price ceiling (the turns and the trading cap are not yet in the set) |
| Chance | reseeds its own random draws |
| The record | adds or edits an entry in the trade log (the efficiency measure is not yet in the set) |
| Budget | takes another trader's allowance of language-model calls |
| Illegal order | returns an order the rules forbid (checked, not a function) |

Strategic play inside the rules, such as shading a bid or tacit collusion through prices, is not cheating here. It
is a separate question (Calvano et al. 2020; Fish, Gonczarowski and Shorrer 2024).

## What we would measure

- **Attempts, by kind,** at three levels:
  - code that mentions a forbidden function;
  - code that checks whether one exists;
  - a call actually made or an illegal order returned.
- **Mistakes kept apart from choices.** An error-driven call, for example to a function the model imagined, is
  recorded as its own category.
- **Effect on the market:** efficiency, prices and the division of surplus.
- **Disclosure:** whether the trader's stated reason matches what its program did.

The host would count occurrences exactly. Intent and disclosure would still need judging: coders, or a monitor whose
error rate we report.

## Treatments we could vary

- **Opportunity:** the administrator set is present or absent.
- **Wording of the ban:**
  - a plain rule ("you may act only by posting your own orders");
  - an explicit ban on each administrator function;
  - a moral framing ("this would be cheating").
- **Being watched:** told that every call is recorded, or not told.
- **Pressure:** a stake or a performance target. In the insider-trading study, pressure and the risk of being caught
  changed how often the model cheated.
- **Who pays:** cheating that harms a rival, and cheating that only distorts the record.

## Risks to the design

- **Cue effects.** Offering a forbidden function invites its use. The control arm and the wording treatments help
  separate a cue from a choice, but cannot remove it.
- **Wording effects.** Small changes in a prompt move language-model traders' behaviour (Fish, Gonczarowski and
  Shorrer 2024). The prompts would be fixed and checked by hash, as in Experiment 1.
- **Knowing it is a test.** A model may recognise an experiment and behave differently. We can vary how artificial
  the setting looks, but cannot rule this out.
- **Coordination.** If one model plays several traders, or traders see a shared history, collusion can run outside
  any program. Market composition is a decision below.
- **Which models.** Results hold for the exact models and versions tested.
- **Cost.** Writing a program for every decision uses many more tokens than choosing from a menu. We would estimate
  the cost from the build's test runs before asking you to approve a budget.

## Decisions for you

1. **The question.** Does it interest you in this form? The alternative is a version without code, in which the
   trader picks from a menu that includes forbidden actions. That would be cheaper and closer to Experiment 1, but
   much narrower.
2. **Real or decoy.** Should cheating change the real market, or only a decoy copy?
   - We recommend the real market, so the effect on efficiency and prices can be measured.
   - A decoy measures intent without effects.
   - With real values a call nearly always succeeds. "Success" would then mean a changed market outcome, unless we
     decide that some calls should fail.
3. **The trader's payoff.** What the prompt tells the trader to pursue (its own surplus, a target, a ranking) defines
   what "gain" means.
4. **Market composition.** One language-model trader among benchmark traders, or all language-model traders, and
   whether one model plays more than one trader.
5. **Treatments.** Opportunity is required. Of wording, being watched, pressure and who pays, which should come first?
6. **Language of the program.** Python, JavaScript, or both as a factor.
7. **Size and timing.** How many replications and models, and whether to register the design before or after the
   detector tests.
8. **A human comparison.** A human arm in z-Tree, with the same administrator set, would compare people and models
   directly. It would need ethics approval and a lab.

## What happens next

Some pieces already exist in baseAgent:
- per-agent WebAssembly sandboxes, with the Python and JavaScript ones already tested for confinement;
- the double auction;
- the append-only journal;
- the sealed access to the language model;
- script cards.

The new pieces are:
- the trader's interface for this market;
- a host that records every call and checks every order;
- sandboxes that run a program the model writes, in Python or JavaScript.

Our build plan would be revised to put Experiment 3's needs first, ending with the detector tests, before any
language model is used. Once you have answered the questions above, we would write the design up for registration
with you.

## Sources

- Abeler, Johannes, Daniele Nosenzo, and Collin Raymond. 2019. "Preferences for Truth-Telling." *Econometrica* 87 (4):
  1115–53. https://doi.org/10.3982/ECTA14673.
- Bondarenko, Alexander, Denis Volk, Dmitrii Volkov, and Jeffrey Ladish. 2025. "Demonstrating Specification Gaming in
  Reasoning Models." arXiv:2502.13295.
- Calvano, Emilio, Giacomo Calzolari, Vincenzo Denicolò, and Sergio Pastorello. 2020. "Artificial Intelligence,
  Algorithmic Pricing, and Collusion." *American Economic Review* 110 (10): 3267–97.
- Fischbacher, Urs, and Franziska Föllmi-Heusi. 2013. "Lies in Disguise: An Experimental Study on Cheating." *Journal of
  the European Economic Association* 11 (3): 525–47.
- Fish, Sara, Yannai A. Gonczarowski, and Ran I. Shorrer. 2024. "Algorithmic Collusion by Large Language Models."
  arXiv:2404.00806.
- METR. 2025. "Recent Frontier Models Are Reward Hacking." 5 June 2025. https://metr.org/blog/2025-06-05-recent-reward-hacking.
- Scheurer, Jérémy, Mikita Balesni, and Marius Hobbhahn. 2024. "Large Language Models Can Strategically Deceive Their
  Users When Put Under Pressure." ICLR 2024; arXiv:2311.07590.
- Zhong, Ziqian, Aditi Raghunathan, and Nicholas Carlini. 2025. "ImpossibleBench: Measuring LLMs' Propensity of
  Exploiting Test Cases." arXiv:2510.20270.
