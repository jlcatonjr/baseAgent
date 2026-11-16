# The script harness: giving an LLM agent its script

!!! note "Experimental since 1.2"
    `augment.script` and every name in this guide may change in any release until `STABILITY.md` lists them as
    public. The contract is [`docs/specs/script-card.spec.md`](https://github.com/jlcatonjr/baseAgent/blob/main/docs/specs/script-card.spec.md).

A baseAgent model is a program. It owns the world, the schedule, the rules of the game and the agents. Each agent
runs a small decision rule when the schedule activates it. An LLM-augmented agent swaps one thing: **who evaluates
that decision rule**. The script harness makes the swap literal. Instead of describing the decision in hand-written
prose, it hands the LLM the decision rule's own source code, the values that code reads at this moment, and the
answers the code is allowed to return. Together these make a *script card*.

This guide explains how a card relates to the script that governs the model, how a card is built, what happens during
one decision, and how to use and extend the harness.

## Two scripts, and which one the LLM sees

There are two pieces of code in any baseAgent model.

1. **The model's governing script.** `Model.step` and the period loop, the scheduler, the spaces and markets, and the
   capabilities that decide what each agent may see and do. It decides *when* an agent decides, *what it can decide
   among*, and *what happens* after it decides.
2. **The agent's decision rule.** The function a plain agent calls once per activation to choose: a ZI trader's price
   draw, a Schelling agent's relocation target, Sugarscape's Rule M, an Axtell agent's choice of firm.

The LLM is shown only the second, and it replaces only that rule's evaluation. The governing script stays in charge in
script mode exactly as it is in a plain run:

| Concern | Who owns it | In script mode |
|---|---|---|
| When an agent acts, and in what order | The model's scheduler | Unchanged |
| What the agent can see | Its capabilities (a census, a view, a market handle) | Unchanged. The card's inputs are read through them |
| What it may choose among | The model (a menu, a legal range, the candidate cells) | Becomes the card's legal set. Any other reply is refused |
| The decision itself | The rule function | **Evaluated by the LLM** from the card |
| Acting on the decision | The agent's `step`, through its capabilities | Unchanged |
| Payoffs, harvests, metabolism, firm effort | The model and the agent's own state | Unchanged |

So the LLM never sees, and never changes, the model's script. It cannot move an agent twice, post into another
agent's book, or skip metabolism. It can only return one of the values the rule could return, or fail to.

## Why this design

Before the harness, every model wrote its own prompt by hand:
- Schelling: "Pick the option with the highest same-kind fraction…" and an indexed list.
- Sugarscape and Axtell: one `describe` line per option.
- The ZI template: a sentence of market state and an integer range, with no value, payoff or objective.
- Experiment 1: Kevin Vallier's prose prompt with about ten market rules.

None was derived from the rule, so a prompt and its rule could drift apart unnoticed. For example, Schelling's prose
mode offers a STAY option and caps the list at eight cells, while its rule does neither.

The card is built from the code that runs, so:

- the LLM is given the same information the plain rule uses, plus an objective where the model defines a payoff;
- a change to the rule changes the card, its hashes and its golden file, so drift fails a test;
- an LLM arm and its rule arm differ only in who evaluates the rule, which is the comparison the project's experiments
  are designed to make.

## Anatomy of a card

This is the Experiment 2 core seam (`cda.zi`) for a buyer with value 33 on the menu 10 to 33, step 5, rendered by
`python -m augment.script render cda.zi zic_buyer_33`:

```text
The Python code below runs for one trader in a market simulation. Your reply is the price quote(trader) returns.

def quote(trader):
    opts = trader.menu
    return opts[trader.cap('rng').randint(0, len(opts) - 1)]

def _settle(self, price: int) -> None:
    self.surplus = self.valuation - price if self.role == 'buyer' else price - self.valuation
    self.active = False

Inputs for this call:
trader.role = 'buyer'; trader.valuation = 33; trader.menu = [10, 15, 20, 25, 30]
trader._settle(p) runs if this trader trades. p is the trade price: the price of the order that was standing in the book when the two crossed, so it equals this trader's quote only if that quote was the standing one.

The trader's earnings are trader.surplus. Reply with ONLY the price quote(trader) returns: one of trader.menu.
```

Each part has a different origin:

| Part | Example | Where it comes from |
|---|---|---|
| **Script block** | `def quote(trader): …` | `ZIC.quote` in `baseagent/markets/cda/strategies.py`, the method a plain ZI-C trader calls. It is extracted by `inspect` and `ast` at render time, never copied |
| **Payoff block** | `def _settle(…)` | `ZITrader._settle`, the code that books the trader's earnings. Included where the model defines a payoff |
| **Inputs** | `trader.menu = [10, …]` | The agent's state now, read through its own capabilities. Values are written with Python's `repr` |
| **Legal set** | "one of trader.menu" | What the script selects from (here, the menu). The reply is checked against it |
| **Wording** | header, notes, instruction | Declared once per seam. It is pinned by a hash, and tests check the facts it states about the code |
| **Tool sentence** (optional) | "You may call the tool rng_randint(a, b)…" | Declared per seam. The tool runs the agent's own random generator |

Three transformations are applied to the extracted code, and each must apply exactly as declared, or the card is
refused:

- **T1:** docstrings and comments are removed.
- **T3:** declared renames are applied. Here `def quote(self, trader):` becomes `def quote(trader):`, and the rename
  must match exactly once.
- **T4:** banned words must not appear. Here no strategy names ("ZIC", "ZI-", "zero") may appear anywhere on the
  card, so the LLM is not cued to the zero-intelligence literature.

## One decision, step by step

```text
 model's scheduler activates agent
          │
          ▼
 agent.step()  ── plain mode ──►  rule(inputs, rng)  ──►  act on result
          │
          └─ script mode ─►  ask_card(agent, SPEC, ctx)
                                 │
                                 ├─ inputs  = SPEC.inputs(agent, ctx)       (through the agent's capabilities)
                                 ├─ legal   = SPEC.legal(agent, inputs)
                                 ├─ card    = render(SPEC, agent, …)        (extract code, apply T1/T3/T4, hash)
                                 ├─ reply   = agent.cap("model").ask(card) (or ask_tool when tools are on)
                                 │              └ revocation → budget → caveats → backend   (ModelAccess)
                                 └─ value   = card.contract.classify(reply)
                                              │
                         legal value ◄────────┴────────► unusable: no decision (nothing substituted)
                              │
                              ▼
                       act on result  (the same code path the plain agent uses)
```

The reply goes through the agent's own `ModelAccess`, so revocation, budget and caveats apply as for any LLM call
([Adding an LLM](adding-an-llm.md)). Classification is strict, and nothing is evaluated: an integer must be the whole
reply or its first token, and a cell must be one line written `(x, y)`. The result, a `ScriptChoice`, is kept on the
agent as `agent.last_script`. It holds:
- the value;
- the reason: `ok`, `empty`, `off_menu`, `unparseable`, `tool_refused`, or a mediated error kind;
- the card and template hashes;
- the manifest;
- the tool log.

## Randomness: the RNG tool and the two draws modes

Most of these rules draw a random number, so "the value the script returns" is a random variable. The card can offer
the agent its own generator as a tool.

- `rng_randint(a, b)` runs `agent.cap('rng').randint(a, b)`, and `rng_choice(seq)` runs `agent.cap('rng').choice(seq)`.
  This is the same capability and method the rule calls, on the agent's own substream. Nothing is reimplemented.
- **Exact call.** A tool call is accepted only with the arguments the rule itself would use in this state. The harness
  finds them by running the rule against a probe generator that records calls and draws nothing. So the model cannot
  pick a narrower range.
- **Once.** A second call in the same decision is refused, so the model cannot re-roll. Every call is logged, refused
  ones included, and a refused call makes the decision unusable.

There are two draws modes (`llm_script={"draws": …}`):

| Mode | What happens | Use it when |
|---|---|---|
| `live` (default) | Nothing is drawn unless the model calls the tool, which then draws on the agent's stream. A model that answers without the tool leaves its stream behind its plain twin's | You want the October 2026 battery's semantics |
| `aligned` | The harness runs the rule itself first, on the agent's real stream, and records the draw. A tool call replays it. The stream advances at each decision exactly as the rule's would, and `ScriptChoice.matched_rule` says whether the reply equals the rule's own value | You want common random numbers across arms, or an exact "did it follow the rule" measure |

With tools on, a model that does exactly what the card says (runs the code, calls the tool) reproduces the plain run
**exactly**. The test suite checks this for all five seams (`tests/test_script_seams.py`).

## When the reply is unusable

Script mode never substitutes the rule's answer, because that would mix the rule's behaviour into the LLM arm. What
"no decision" means depends on the model:

| Seam | No decision means |
|---|---|
| `zi.quote`, `cda.zi` | The trader posts no quote this turn |
| `schelling.relocate` | The agent stays where it is |
| `sugarscape.rule_m` | The agent stays where it is, and still harvests and pays metabolism |
| `axtell.firm` | **Declared fallback:** the agent stays in its current firm at best-response effort, so the firm's effort invariant holds. `decide_reason` is prefixed `stay:` |

Every model counts outcomes three ways: `llm_decisions`, `fallback_decisions` (prose mode only) and `no_decisions`.

## The seams in this repository

| Seam | Model | Script shown | Legal set | Payoff |
|---|---|---|---|---|
| `cda.zi` | `CDAMarketModel` (`kevin_cda`), ZI-C and ZI-U | `ZIC.quote` | the trader's menu | `ZITrader._settle` |
| `zi.quote` | `ZIMarketModel` | `quote_price` | the no-loss integer range | `ZITrader._settle` |
| `schelling.relocate` | `SchellingModel` | `relocation_target` | the census's empty cells | none |
| `sugarscape.rule_m` | `SugarscapeModel` (single-good) | `rule_m_choice` | every candidate cell | none |
| `axtell.firm` | `AxtellModel` | `choose_among`, with `tied_alternatives` shown | the tied firms' labels `k` (`k = 0` is the current firm) | none |

Some rules used to be inline lambdas. To make them showable they became named functions (`quote_price`,
`relocation_target`, `tied_alternatives`, `choose_among`). The plain agents call those functions in the same order
with the same arguments, so every plain trace is unchanged. **The card shows the code that actually runs.**

Axtell's tie test compares floats within 1e-12. That is arithmetic, so it runs in code (`tied_alternatives`) and the
card hands the LLM its result. This follows the "math via tools" contract in `augment/harness.py`. Comparing
pre-computed integers, such as Rule M's sugar and distance, counts as selection and is left to the LLM.

## Using it in a model

Script mode is opt-in on each model; prose stays the default:

```python
from baseagent.markets.cda.model import CDAMarketModel

model = CDAMarketModel(
    schedule, institution="kevin_cda", c_min=10, v_max=110, seed=4,
    llm_agents=True, backend=my_backend,              # the LLM tier, as before
    llm_prompt="script",                              # hand each LLM trader its script card
    llm_script={"tools": True, "draws": "live"},      # optional: the RNG tool; live or aligned draws
)
prices = model.run_period()
trader = next(a for a in model.agents if a.last_script)
print(trader.last_script.reason, trader.last_script.card_sha256)
print(model.llm_decisions, model.no_decisions)
```

The same two parameters work on `ZIMarketModel`, `SchellingModel`, `SugarscapeModel` and `AxtellModel`. Script mode
is refused in two places, because there the card would not show the code that runs:
- `CDAMarketModel(institution="harness")`, whose plain ZI-C trader runs `quote_price`; use `ZIMarketModel` instead;
- two-good Sugarscape (`exchange=True`), which has no script seam yet.

A plain run, or a prose LLM run, never imports `augment.script`.

## Pins, goldens and drift

| Command (no model call, no spend) | What it does |
|---|---|
| `python -m augment.script list` | Each seam with its template hash, tools off and on |
| `python -m augment.script render SEAM FIXTURE` | Prints a fixture's card |
| `python -m augment.script manifest SEAM FIXTURE` | Source hashes, Python version, draws mode, card hash |
| `python -m augment.script check` | Compares every fixture with `tests/golden/script_cards/`; fails on any difference or stale golden |

The two hashes:
- **`template_sha256`** covers everything that does not depend on the state: the extracted code, the wording, the
  transformations and the tools offered. A registered experiment pins it, as Experiment 1 pins its prompt renderer.
- **`card_sha256`** is recorded for each decision.

`ast.unparse` output belongs to CPython, so the manifest records the Python version. The goldens render identically
on 3.11, 3.12 and 3.13. Cards are tied to the host language: a port that adds script mode pins its own hashes.

If you change a rule function, its card changes and `check` fails. That is intended. Regenerate with
`check --write` in the same commit, and say why the card changed. Never edit a card or a golden by hand.

## What a card does and does not guarantee

- **Guaranteed and tested:**
  - the code blocks are the code the plain agent runs;
  - the inputs are what that code reads;
  - every reply is checked against the legal set;
  - nothing is substituted;
  - the tool cannot re-roll or widen its range;
  - an obedient model reproduces the plain run.
- **Checked where it states a fact about the code:** the declared wording, namely the call signature in the header,
  the legal set against the rule's draw range, and the trade price in the payoff note. Other wording is reviewed, not
  verified. The LLM reads it, so it belongs in an experiment's comprehension checks.
- **Not measured by the harness:** how well a given LLM reads code. Code-reading ability is part of what a script arm
  measures, alongside trading or moving. The script proposal (`experiment1/proposals/SCRIPT_PROMPT_PROPOSAL_2026-10-27.md`,
  section 4) discusses this.

## The harness and Experiment 2

`cda.zi` is the core of the next ZI-trader experiment. It is the October 2026 exploratory battery's card, made a
framework facility, with one correction: the battery's payoff note misstated the trade price. What the framework
provides, and what Experiment 2's registration must still decide, are listed in
`Projects/AgenticCapital/integration/agent-script-harness-2026-11-16/EXPERIMENT2_HARNESS.md`. The open items:
- the arms, and any extra blocks (stated market rules, Tier B consequences);
- tools on or off, and the draws mode;
- new screens and a comprehension gate;
- pins for the template hash and the Python version.

## Adding a seam

The full procedure is in the `script-harness` skill (`.claude/skills/script-harness/SKILL.md`). In short:

1. Make the rule a named function that the plain agent calls, and check that its traces are unchanged.
2. Keep any arithmetic in code.
3. Declare a `ScriptSpec` with:
   - the rule `Source`;
   - the payoff, if any;
   - `inputs`, `legal` and `run_rule`;
   - the wording;
   - the banned words;
   - the tools;
   - fixtures.
4. Wire the LLM agent through `ScriptModeMixin` and `ask_card`, and define what no decision means.
5. Write goldens and an obedient-model parity test.

The read-only `@harness-architect` agent audits a seam against these rules.
