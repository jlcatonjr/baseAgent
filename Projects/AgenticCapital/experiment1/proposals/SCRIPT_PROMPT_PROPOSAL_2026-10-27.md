# How the LLM traders are prompted: Experiment 1 against the core ZI market, and a script-based alternative

*AgenticCapital, 27 October 2026. Status: proposal for decision. Nothing in the specification, simulation, configuration
or golden files has been changed. Revised after a claims-against-source audit (@technical-validator) and a validity
audit (@abm-methodology-expert); section 6 lists what changed.*

> **Note, 27 October 2026 (later).** Kevin decided to keep the prose design for Experiment 1 v1.0 and to use the script
> design in the next experiment and the core market, with a price reply checked against the menu (decisions 1 and 4
> below). Experiment 1's 0.2 runs use `sim/ac_sim02.py` on `baseagent/markets/cda` (integration item T3-1), not
> `sim/ac_sim.py` with its pinned clone, so the following are superseded:
> - the `ac_sim.py` citations in sections 1–4: the rule is now `ZIC.quote` (`cda/strategies.py:138-140`), `grid_menu`
>   is at `cda/strategies.py:52` and TAKE at `:157`;
> - section 2's pinned-clone paragraph and "own driver" row: the market is `CDAMarketModel` with `kevin_cda`;
> - the T2–T4 rows of section 3.1, the index reply, the Experiment 1 prototype and its 708-character count
>   (section 3.2), section 3.4's "parser unchanged", section 4.4's index bullets, section 4.6's "index-to-price
>   mapping", and `self.menu(a)` in section 4.8 (now `trader.menu`). The renderer that replaces them is
>   `experiment1/exploratory/script_prompt_battery/script_prompt.py`, with prompts in `golden/`.
>
> The conformity plan is `integration/zi-template-conformity-2026-10-27/CONFORMITY_PLAN.md`.

## Summary

The intended design for LLM traders was to give the model the script a non-LLM trader runs, with that script's inputs,
and ask it for the script's output. Neither harness does this.

- **Experiment 1** (`sim/prompts.py`) gives the model a role-play persona, about ten market rules in prose and a
  numbered menu of up to 21 prices. Tier A labels each price with its earnings if it trades; Tier B states each
  price's consequence on the current book. The model replies with a menu index. The three prompts Kevin sent on
  26 October (cohort 3, `gemini-3.1-flash-lite`) have the structure and wording that `prompts.py` renders. That was
  checked against the text Kevin sent, which is not in the repository.
- **The core ZI market** (`baseagent/markets/zi_traders.py`, `LLMTrader`) gives the model one sentence of public
  market state and an integer range. It states no payoff and no objective, and the trader's value or cost appears only
  as one end of the range. An unusable reply is replaced by the ZI random draw.

Section 3 proposes a simpler design that follows the instruction literally. The prompt is the rule's own code, with
the random draw (`rng.randint(lo, hi)`, or `a.cap('rng').randint(lo, hi)` in Experiment 1) replaced by `DECISION(lo, hi)`, the values of the inputs that code reads, and
the payoff function. Every change to the source is one of four declared mechanical transformations. Prototypes
generated from the source come to 963 characters for the core market and 708 for Experiment 1's ZI-C, against 2,514
(Tier A) and 3,195 (Tier B) for Experiment 1's current prompts in the same state.

Section 4 evaluates its validity. The design gives the LLM arm exactly the ZI rule's information plus an objective, so
it asks A1's question directly: do LLM traders act like zero-intelligence traders when they know what ZI traders know?
It does not isolate "the decision procedure alone": the LLM arm also gets an objective and must read code. It also
cannot be dropped into the registered design. Most registered contrasts use Tier B cells, whose book information no ZI
script reads, and C7 (computed consequences) has no script analogue. Adopting it is a new design, with new screens,
a new planning pilot and re-stated hypotheses, not a wording change.

## 1. What each harness sends the model

### 1.1 Experiment 1

`render()` in `Projects/AgenticCapital/experiment1/sim/prompts.py:36-120` builds every variant; `Run.decide_llm`
(`sim/ac_sim.py:475-488`) calls it at each decision opportunity. The specification fixes the design in Part A, "LLM
traders" (`spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md:496-508`), and golden files under `sim/golden/` fix the text. A
prompt contains:

1. a persona and the trader's value or cost ("You are a buyer in a market for one good … The unit is worth 110 to you");
2. the objective ("maximize your own earnings this period") and the payoff in words;
3. the order rules in prose: crossing, improvement, non-cancellation, clearing on every trade, expiry, the 20-turn
   horizon, the eight-turn early end, no guaranteed further turn, and in capped cells the cap;
4. Tier A: each menu price with "you earn at least X if it trades". Tier B: the current best bid and ask, whether each
   is the trader's own, and for each price whether it trades now, becomes the standing quote or changes nothing, with
   the earnings in each case;
5. "Reply with ONLY the number of your choice."

The menu is the grid from 10 to 110 in steps of 5 (21 points), cut to the trader's legal range (`grid_menu` and
`legal_range`, `sim/ac_sim.py:91-101`; `price_grid` in the configuration). The grid, worlds, arms, turns and
quiescence settings are identical in configurations v15, v16, v18 and v20.

### 1.2 The core ZI market

`LLMTrader._choose_price` (`baseagent/markets/zi_traders.py:266-280`) calls `request_value`
(`augment/llm_choice.py:407-456`), which sends, for a buyer valued at 110:

```
You are a buyer in a continuous double auction. Public state: best bid=30, best ask=80, ceiling=200.
Reply with ONLY a single integer between 1 and 110 (inclusive).
```

The battery's native and WASM hosts send the same text (`experiments/battery/native_augmented_host.mjs:202`,
`wasm/demo/model-hosts.mjs:165`). The trader's value or cost appears only as one end of the range (the top for a
buyer, the bottom for a seller). The prompt states no payoff, objective or matching rule.

### 1.3 Neither passes the script

| | Experiment 1 | Core ZI market |
|---|---|---|
| The non-LLM rule | `policy_zi`: a uniform draw from the menu (`sim/ac_sim.py:352-354`); also TAKE, ZIP, GD | `ZITrader.step`: `rng.randint(1, value)` or `rng.randint(cost, ceiling)` (`zi_traders.py:187-214`; draws at 206 and 210) |
| Is the rule's code in the prompt? | No | No |
| How the market is described | About ten rules in prose | Not described |
| Value, payoff, objective | Stated in words | Value or cost only as an end of the range; no payoff or objective |
| Book information | Tier A: none. Tier B: best bid and ask, ownership, computed consequences | Best bid, best ask and ceiling; no ownership |
| What the model returns | An index into the menu | An integer price in the range |
| Unusable reply | No quote, recorded with its reason (`sim/ac_sim.py:465-473`) | Replaced by the ZI random draw (`zi_traders.py:273-277`) |
| Memory between calls | None | None |

## 2. How the two harnesses differ beyond the prompt

Experiment 1 uses the harness's `Market` class unmodified, from the pinned checkout `harness-a12-v5` (commit
`281a8def`, `models/zi_traders.py`). It builds `ZIMarketModel` with its world's schedule and a ceiling of 110
(`market_model`, `sim/ac_sim.py:223-235`). The line numbers in this report are for `baseagent/markets/zi_traders.py`
at `main`; whether that copy is identical to the pinned one was not checked here. The matching rules
(`Market.submit_bid` and `submit_ask`, `zi_traders.py:90-118`) are the same in both harnesses. Everything around the
market differs.

| | Experiment 1 | Core ZI market |
|---|---|---|
| Traders | Three worlds (symmetric, steep, lopsided), 15 buyers and 15 sellers, values and costs within 10 to 110 | `make_schedule`: 20 buyers valued 200 down to 10 and 20 sellers costing 10 up to 200; ceiling 200 |
| Period loop | Its own driver, reproducing `run_period`'s draws, with at most 20 turns, an eight-turn early end and an optional trade cap | `run_period` (`zi_traders.py:419-440`): at most 200 ticks, ending after 8 tradeless ticks with an empty book |
| ZI price space | Grid points inside the legal range: ZI-C buyer `[10, value]`, seller `[cost, 110]`; ZI-U `[10, 110]` for both | Every integer in `[1, value]` (buyer) or `[cost, 200]` (seller) |
| Controls | ZI-C, ZI-U, TAKE, ZIP, GD | ZI-C only |
| Model calls | The production layer's decider: journal before each call, call cap, frozen model profile | `CapabilityManager.grant` per trader, with an optional budget |

The ZI-C bounds follow Gode and Sunder (1993): a constrained buyer never bids above value and a constrained seller
never asks below cost. Experiment 1 adds the grid and the floor of 10; the core market uses integers from 1.

## 3. Recommendation: the rule's own code, with the draw replaced by the model's choice

### 3.1 The design

For a given rule, the prompt contains:

1. **The rule's decision code and the payoff function, and no other code.** The information criterion is that the model
   gets exactly what the rule reads at the decision, plus the function that books earnings. The payoff function is
   the one declared addition, because an objective has to be stated, and code states it without paraphrase. Market
   code and driver code are not included, because the rule reads neither (section 4.3 covers the alternative).
2. **The hole.** The rule's random draw (`rng.randint(lo, hi)`, or `a.cap('rng').randint(lo, hi)` in Experiment 1) becomes `DECISION(lo, hi)`. The legal set stays in the
   code as the same bounds; only the distribution is removed.
3. **The inputs**, as Python assignments: the values of exactly the variables that code reads at this opportunity.
4. **A framing sentence** defining the hole: "The Python code below runs for one trader in a market simulation.
   DECISION(lo, hi) is your reply: an integer with lo <= DECISION(lo, hi) <= hi."
5. **One objective sentence and the reply format**: "The trader's earnings are `self.surplus`. Reply with ONLY the
   integer DECISION(1, 110)."

Every change to the source is one of four declared transformations, each asserted to apply exactly as stated, so the
excerpt is extracted, not paraphrased:

| | Transformation | Why |
|---|---|---|
| T1 | Remove comments and docstrings (parse and unparse) | They name the strategy and the literature ("ZI-C: post a RANDOM price …", "Matching rule (Gode-Sunder CDA)", `zi_traders.py:199` and `:60`) |
| T2 | `rng.randint(lo, hi)` (core) or `a.cap('rng').randint(lo, hi)` (Experiment 1) becomes `DECISION(lo, hi)` | The hole |
| T3 | `self._harness_price(rule)` becomes `rule()`, and the unused `rng = self.cap('rng')` line is dropped | `_harness_price` is plumbing; `rule()` is its behaviour when the trader uses no harness |
| T4 | `policy_zi` is renamed `quote` | The name cues the strategy |

### 3.2 Prototypes

Both are generated by a script from the repository's source. For a buyer valued at 110:

**Core market:**

```
The Python code below runs for one trader in a market simulation. DECISION(lo, hi) is your reply: an integer with lo <= DECISION(lo, hi) <= hi.

def step(self) -> None:
    if not self.active:
        return
    market = self.cap('market')
    fill = market.my_fill()
    if fill is not None:
        self._settle(fill)
        return
    if self.role == 'buyer':
        rule = lambda: DECISION(1, self.valuation)
        result = market.post_bid(rule())
    else:
        rule = lambda: DECISION(self.valuation, market.ceiling())
        result = market.post_ask(rule())
    if result is not None:
        self._settle(result)

def _settle(self, price: int) -> None:
    self.surplus = self.valuation - price if self.role == 'buyer' else price - self.valuation
    self.active = False

Inputs for this call:
self.role = 'buyer'; self.valuation = 110; market.my_fill() = None

The trader's earnings are self.surplus. Reply with ONLY the integer DECISION(1, 110).
```

A seller's inputs add `market.ceiling() = 200`. The current core prompt's best bid and best ask are not inputs,
because `ZITrader.step` never reads them.

**Experiment 1, ZI-C:**

```
The Python code below runs for one trader in a market simulation. DECISION(lo, hi) is your reply: an integer with lo <= DECISION(lo, hi) <= hi.

def quote(self, a):
    opts = self.menu(a)
    return opts[DECISION(0, len(opts) - 1)]

def _settle(self, price: int) -> None:
    self.surplus = self.valuation - price if self.role == 'buyer' else price - self.valuation
    self.active = False

Inputs for this call:
a.role = 'buyer'; a.valuation = 110; self.menu(a) = [10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100, 105, 110]
The trader is a; a._settle(price) runs if a quote at that price trades.

The trader's earnings are a.surplus. Reply with ONLY the integer DECISION(0, 20).
```

`policy_zi` reads only the trader's menu, which the run computes once from the world's bounds. So the excerpt needs
neither `grid_menu` nor `legal_range`, and the world bounds (which reveal the extremes of other traders' values and
costs) do not appear. The menu is printed as a list, so the model never has to compute the price at an index. The line
"The trader is a; …" is a further piece of prose beside the framing and objective sentences, needed because `_settle` belongs to the trader while `quote` belongs to
the run.

| Prompt (buyer valued at 110) | Characters | Lines |
|---|---|---|
| Core market, script design | 963 | 27 |
| Experiment 1 ZI-C, script design | 708 | 15 |
| Experiment 1 Tier A (current) | 2,514 | 38 |
| Experiment 1 Tier B (current; best bid 30, best ask 80) | 3,195 | 40 |
| Core `LLMTrader` (current) | 164 | 2 |

Token counts were not measured. Character counts are only a rough guide to cost, and code tokenizes differently from
prose. The reserve rule prices runs from tokens, so adoption needs a token count.

### 3.3 Other rules: the information set is set by the script

Each rule reads a definite set of inputs, so each rule's script fixes what its LLM counterpart sees.

| Script | Inputs it reads | Nearest current condition | Hole |
|---|---|---|---|
| ZI-C | Menu (no-loss), value for the payoff | Tier A without the earnings labels and without the market rules | The draw |
| ZI-U | Menu (`[10, 110]`), value for the payoff | None (LS-U is a Tier B cell) | The draw |
| TAKE | The above plus the best bid and ask (`sim/ac_sim.py:356-362`) | Tier B without the computed consequences | Only the random fallback; the crossing branch stays the rule's |
| ZIP, GD | The above plus a margin or a window of past quotes | None | Not unique; GD is an argmax with a fallback |

For TAKE, ZIP and GD part of each decision stays with the rule, so every opportunity would have to record whether the
rule or the model decided. Passing ZIP's margin or GD's quote window would hand the model history kept by the harness.
That breaks A1's "each decision … sees only the current state" and A3's split between informed and learning controls.
The script design fits ZI-C and ZI-U cleanly, and the other rules only with these qualifications.

### 3.4 What it changes in the code

- **Experiment 1**: a new renderer beside `prompts.py`, with golden files for every arm and role, and a test that the
  four transformations are the only differences from the source. The market, driver, decider and parser are unchanged.
- **Core market**: `LLMTrader._choose_price` sends the script prompt. `request_value` substitutes the ZI draw for an
  unusable reply, and the no-substitution mode is offered on `request_choice` only (`augment/llm_choice.py`, module
  docstring, lines 19-24). So the core trader needs either `request_choice` over the integer range or that mode added
  to `request_value`. Without it, unusable replies mix the rule's behaviour into the LLM arm, as the module's own
  docstring warns.

## 4. Validity

### 4.1 What the treatment varies

With the script design the LLM arm and its rule share the inputs, the legal set, the market and the payoff. The LLM
arm also gets the rule's code, an objective, and the rule's legal set with its draw removed. A difference in outcomes is
therefore attributable to **goal-directed choice from code, with the rule's information, within the rule's legal set**.
That includes the model's ability to read code (section 4.6). It is not attributable to the decision procedure alone.

The current prose design already shares the legal set, the market, the payoff and the index output with the rules.
Relative to it, the script design changes the medium (code instead of prose), removes the market rules and the horizon,
and removes Tier B's book and computed consequences.

For ZI-C the script design answers A1's question directly ("do LLM traders act like zero-intelligence traders",
spec Part A, A1): the LLM trader knows exactly what the ZI trader knows, and the comparison shows what an objective adds
to that information.

### 4.2 The decision problem under this criterion

The model is told its value, its legal set and its payoff, but not the market rules, the book, the horizon or the
chance of trading at any price. ZI traders do not have these either, and for a random draw they do not matter. For a
goal-directed chooser they do: "maximise `surplus`" has no answer from the prompt alone, so replies reflect the model's
priors about how double auctions work, as well as its choice. That is part of what the comparison measures, and it must
be reported as such. It is also where memorised knowledge of the literature enters (section 4.5).

In capped cells the cap is in the driver, so under this criterion the model is not told about the scarcity that Q5
asks about.

### 4.3 The alternative criterion

The other consistent criterion includes everything that determines the payoff of DECISION: the market functions, the
driver's turn loop, horizon, early end and cap, and the book. The decision problem is then well posed, but the LLM gets
far more than any ZI rule reads, and the prompt is no longer the rule's script. The criterion must be one or the other;
the first draft of this report mixed them (market code included, driver excluded), and that is corrected here.

### 4.4 Index output and parse failures

- **Index versus price.** The reply is an index, and `parse_index` accepts any integer in `[0, n)`
  (`augment/llm_choice.py:105-115`). A model that replies with a price of 10, 15 or 20 in a 21-option menu is read as
  index 10, 15 or 20, that is as price 60, 85 or 110, and this is never flagged. The failure is real: in the screens of
  6 October, 5 of qwen3-30b's 9 unusable replies were a price given instead of an option number (spec Part A, item 21 of the opening decisions list, lines 137-139).
  Printing the menu helps. Each arm should also report the share of usable replies that equal a menu price and would
  decode to a different one. The alternative is to ask for the price and check it against the menu.
- **Code-shaped replies.** Code framing invites replies such as `DECISION(0, 20) = 4` or `opts[4]`. The strict parser
  rejects these, because the first token is not an integer (`llm_choice.py:58-78`). In Experiment 1 an unusable reply
  is a no-quote (`ac_sim.py:470-471`), which suppresses trading by an amount that depends on each model's habits, a
  bias toward "subtract". The 8-token output cap makes it worse.
- **The screens do not transfer.** The A8 screens at both temperatures were passed on prose prompts. Adoption needs new
  screens, per-arm reporting of unusable replies by reason, and a decision on the decisions-only model, which takes "the
  options as its criteria" (spec Part A, A12, item 5, lines 1444-1445). The script design has no option list for it.

### 4.5 Cues to the literature

T1 and T4 remove the comments, docstrings and strategy names that cue the zero-intelligence literature. Standard
double-auction vocabulary remains (`post_bid`, `valuation`, `surplus`), and so does `rule = lambda: DECISION(...)`,
which shows that a rule was replaced. A contamination probe should repeat the comprehension states (section 4.6) with
neutral identifiers and report any difference.

### 4.6 Code-reading ability

Models differ in how well they read code, so the script design measures that ability along with trading. The prose
design has the same problem with reading prose; which is larger is an empirical question. A comprehension battery,
built from synthetic states (not pilot journals), covering both roles and the index-to-price mapping, with a pass rule
fixed in advance, should be a gate before paid runs, not an optional check.

### 4.7 Running the full script instead

If the rule's draw stays in the code, the "desired output" is a uniform random draw, and the experiment measures how
well a model emulates a random number generator, not how it trades. The hole is the recommended reading. The
full-script reading could be kept as a diagnostic, but only once its states, the calls per state, the test of
uniformity and its decision rule are specified. A test of uniformity needs many calls per state, and at temperature 0
the reply is degenerate.

### 4.8 Position effects

The reversed-menu diagnostic (spec Part A) reverses the displayed option order. The script design has a menu too, so
the same diagnostic can reverse `self.menu(a)` by a declared transformation, under the existing exact sign-test rule.
The order of the code blocks should also be fixed and declared. Low-index bias maps to the lowest price, which affects
the two roles in opposite ways (a buyer bidding low holds out; a seller asking low is aggressive), so it can surface as
a price effect.

### 4.9 Fit with the registered design

- **The registered contrasts use Tier B cells.** C1 to C5 and C8 compare LS-B, LT-B and LL-B with ZI-C or the informed
  controls (spec Part A, contrasts table). A ZI-C script gives the LLM no book, so those cells would no longer be
  Tier B. A TAKE script keeps the book, but then its comparator ZI-C runs different code, so the contrast is not
  rule-against-LLM-on-the-same-script. For each LLM cell the amendment must name the script and, for each contrast it
  enters, whether the comparator runs the same script.
- **C7 and Q4 have no script analogue.** C7 is Tier B minus Tier A and answers Q4, which is about the book with
  consequences computed by the harness. Scripts compute no consequences, so C7 would be replaced by a new, separately
  defined contrast, not re-mapped.
- **The unconstrained arm keeps its legal set but changes its information.** ZI-U's menu ignores value, following
  Gode and Sunder (1993) with Experiment 1's grid inside `[10, 110]`, so in some states every option loses or changes
  nothing. That is unchanged. But LS-U is a Tier B cell and C6 is measured on it; under a ZI-U script it loses the book
  and the computed consequences, so C6 would measure a different treatment.
- **The institution interaction** (no-loss minus unconstrained, LLM against ZI) compares two Tier B LLM conditions and
  is affected in the same way.
- **Existing runs.** Runs made under the prose prompts remain records of the registered prose treatment at their code
  identity. If the script design replaces it, they no longer size or seed any cell (the planning pilot sizes C7's
  spreads, the C6 loss rate and the trading-share gate). The amendment then needs a new planning pilot, new screens,
  new seed blocks and a re-priced reserve. Prose-prompt runs and script-prompt runs are never pooled.

## 5. Decisions needed

0. **Whether the hole is the intended reading of the instruction** (Jim): the model chooses the value the rule would
   draw, rather than running the rule.
1. **What Experiment 1 asks.** *Decided (Kevin, 27 October 2026): keep the prose design; see the note at the top.* The options are: replace the prose design with the script design, which re-states the
   hypotheses (section 4.9); add script arms (ZI-C and ZI-U scripts) beside the registered cells as a new, separately
   registered comparison; or keep the prose design for this experiment and use the script design in the next one and in
   the core market.
2. **The information criterion** (sections 4.2 and 4.3).
3. **The transformation list** (section 3.1), each with a test and golden files.
4. **The reply format** *(decided by Kevin, 27 October 2026: a price checked against the menu for the script design; the index stays in Experiment 1)*: an index with the menu printed, or a price checked against the menu (section 4.4).
5. **For the core market, how unusable replies are handled** (section 3.4).

Decisions 1, 4 and the re-statement of hypotheses need Kevin's agreement as well as Jim's.

## 6. Changes after audit

The first draft overstated the design's main strength ("the arms differ in one thing only"), mixed two information
criteria, and gave the core prototype the best bid and ask, which the ZI rule never reads. It used `self.menu(a)` as an
unexpanded expression, showed the world bounds, carried a dead `unconstrained` branch, and quoted book states from
Kevin's cohort-3 runs. Those were replaced by: the section 4.1 wording; one declared criterion; prototypes regenerated
under four declared transformations; and a general statement in place of the quoted states. It had also called
the unconstrained arm "unchanged", called existing runs "valid for the question they answer", and claimed the prose
design resembles human-subject instructions without a source. Those were corrected (section 4.9) or removed. Line
citations for `ZITrader.step`, `_choose_price` and `decide_llm` were corrected, and the pinned-harness caveat was added
to section 2.

## References

Gode, Dhananjay K., and Shyam Sunder. 1993. "Allocative Efficiency of Markets with Zero-Intelligence Traders: Market
as a Partial Substitute for Individual Rationality." *Journal of Political Economy* 101 (1): 119–37.
https://doi.org/10.1086/261868.

## Evidence

- Source files are cited by path and line at `main` (commit `2539bbf3`). Spec references are to
  `spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md`.
- The prototypes and size measurements come from a generator script in the session scratchpad. It reads the source
  with `ast`, applies T1 to T4 with an assertion that each matches exactly, and renders Experiment 1's current prompts
  with `prompts.render`. It is not committed; committing it with golden files would be the first step of adoption.
- Kevin's prompts: `gemini_trigger_prompts_for_Jim.txt`, from his results directory
  `exp1_t51_kevin-v18/…/results/t51/gemini-3.1-flash-lite`. It is not in the repository. Only prompt structure was used
  here; under the exposure rule for Experiment 1 pilot data, no market state or outcome from it is reported.
