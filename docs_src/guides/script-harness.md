# The script harness: giving an LLM agent its script

!!! note "Experimental since 1.2"
    `augment.script` and every name in this guide may change in any release until `STABILITY.md` lists them as
    public. The contract is the [script-card contract](../reference/script-card-spec.md).

!!! info "This page imports its code, cards and seam facts from the repository"
    The card below is a golden file that the tests compare with the live code. The seam reference is generated from
    the seam declarations and the rule functions themselves (`python -m augment.script docs`). The usage example is a
    file the tests run. When the code changes, these change with it, or CI fails until they are regenerated.

A baseAgent model is a program. It owns the world, the schedule, the rules of the game and the agents. Each agent
runs a small decision rule when the schedule activates it. An LLM-augmented agent swaps one thing: **who evaluates
that decision rule**. The script harness makes the swap literal. Instead of describing the decision in hand-written
prose, it hands the LLM the decision rule's own source code, the values that code reads at this moment, and the
answers the code is allowed to return. Together these make a *script card*.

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

Before the harness, every model wrote its own prompt by hand, so a prompt and its rule could drift apart unnoticed.
The card is built from the code that runs. A change to the rule changes the card, its hashes and its golden file, so
drift fails a test, and an LLM arm differs from its rule arm only in who evaluates the rule.

## Anatomy of a card

This is the Experiment 2 core seam (`cda.zi`) for a buyer with value 33 on the menu 10 to 33, step 5. It is
the golden file `tests/golden/script_cards/cda.zi/zic_buyer_33.txt`, included here as it stands:

```text
--8<-- "tests/golden/script_cards/cda.zi/zic_buyer_33.txt"
```

Each part has a different origin:

| Part | Where it comes from |
|---|---|
| **Script block** (`def quote(trader): …`) | The method a plain ZI-C trader calls (`ZIC.quote`). It is extracted by `inspect` and `ast` when the card is rendered, never copied |
| **Payoff block** (`def _settle(…)`) | The code that books the trader's earnings (`ZITrader._settle`). Included where the model defines a payoff |
| **Inputs** (`trader.menu = […]`) | The agent's state now, read through its own capabilities. Values are written with Python's `repr` |
| **Legal set** ("one of trader.menu") | What the script selects from. The reply is checked against it |
| **Wording** (header, notes, instruction) | Declared once per seam. It is pinned by the template hash, and tests check the facts it states about the code |
| **Tool sentence** (with tools on) | Declared per seam. The tool runs the agent's own random generator |

Three transformations are applied to the extracted code, and each must apply exactly as declared, or the card is
refused:

- **T1:** docstrings and comments are removed.
- **T3:** declared renames are applied. Here `def quote(self, trader):` becomes `def quote(trader):`, and the rename
  must match exactly once.
- **T4:** banned words must not appear. Here no strategy names may appear anywhere on the card.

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
([Adding an LLM](adding-an-llm.md)). Classification is strict, and nothing is evaluated. The result, a
`ScriptChoice`, is kept on the agent as `agent.last_script`. It holds:
- the value and the reason;
- the card and template hashes;
- the manifest;
- the tool log.

Script mode never substitutes the rule's answer for an unusable reply, because that would mix the rule's behaviour into
the LLM arm. What "no decision" means for each model is listed in the seam reference below. Models count outcomes as
`llm_decisions`, `fallback_decisions` (prose mode only) and `no_decisions`.

## Randomness: the RNG tool and the two draws modes

Most of these rules draw a random number. The card can offer the agent its own generator as a tool: `rng_randint`
or `rng_choice` runs the same method the rule calls, on the agent's own substream. A call is accepted only with the
rule's own arguments, and only once per decision, so the model can neither narrow the range nor re-roll.

| `llm_script={"draws": …}` | What happens |
|---|---|
| `"live"` (default) | Nothing is drawn unless the model calls the tool. A model that answers directly leaves its stream behind its plain twin's (the October 2026 battery's semantics) |
| `"aligned"` | The harness runs the rule first on the agent's real stream and a tool call replays that draw, so each decision consumes the stream as the rule would. `ScriptChoice.matched_rule` says whether the reply equals the rule's own value |

With tools on, a model that does exactly what the card says reproduces the plain run exactly. The tests check this
for every seam. The [contract](../reference/script-card-spec.md) gives the full rules.

## The seams, generated from the code

The table and the code below are generated from the seam declarations (`baseagent/markets/script_seams.py`,
`models/script_seams.py`) and the rule functions they name.

--8<-- "docs_src/guides/_generated/script-seams.md"

## Using it in a model

Script mode is opt-in on each model; prose stays the default. This example is the file
`docs_src/snippets/guides/script_mode.py`, which the tests run. It uses an offline stand-in for the LLM, so it needs
no network or key:

```python
--8<-- "docs_src/snippets/guides/script_mode.py"
```

Output:

```text
# ok <card_sha256: 64 hex digits; it changes whenever the rule's code or the trader's state changes>
562 0
```

The same two parameters, `llm_prompt` and `llm_script`, work on `ZIMarketModel`, `SchellingModel`, `SugarscapeModel`
and `AxtellModel`. Script mode is refused in two places, because there the card would not show the code that runs:
- `CDAMarketModel(institution="harness")`, whose plain ZI-C trader runs `quote_price`;
- two-good Sugarscape (`exchange=True`).

A plain run, or a prose LLM run, never imports `augment.script`.

## Pins, goldens and drift

| Command (no model call, no spend) | What it does |
|---|---|
| `python -m augment.script list` | Each seam with its template hash, tools off and on |
| `python -m augment.script render SEAM FIXTURE` | Prints a fixture's card |
| `python -m augment.script manifest SEAM FIXTURE` | Source hashes, Python version, draws mode, card hash |
| `python -m augment.script check` | Compares every fixture with `tests/golden/script_cards/`; fails on any difference or stale golden (`--write` rewrites the goldens) |
| `python -m augment.script docs` | Regenerates this page's seam reference (`--check` verifies it) |

Every command takes `--module MODULE`, repeatable, to load the seams that module registers instead of the default
seam modules. `check --golden DIR` compares with (or, with `--write`, writes) the goldens in `DIR` instead of
`tests/golden/script_cards/`. `docs --out PATH` writes the seam reference to `PATH` instead of
`docs_src/guides/_generated/script-seams.md`.

The two hashes:
- `template_sha256` covers everything that does not depend on the state. A registered experiment pins it.
- `card_sha256` is recorded for each decision.

### Card pins

A registered experiment fixes each arm's card template with a pin (`augment.script.pins`, experimental like the rest
of the harness). A pin record is one arm's script options and the template hash they give:

```json
{"seam": "cda.zi", "tools": false, "extras": [], "draws": "live", "template_sha256": "<64 hex>"}
```

- `pin_for(spec, options)` computes a seam's pin, a `TemplatePin`, under the given options (`tools`, `extras`,
  `draws`); `TemplatePin.record()` gives the JSON record above.
- `require_pin(spec, options, pin)` raises `PinMismatch` unless the options are the pinned ones and the template hash
  recomputed now equals the pinned one.
- `require_pins(pins, modules=...)` checks a whole configuration's `{arm: pin record}` against the seams the named
  modules register. An empty mapping, an unknown seam or any difference raises `PinMismatch`.
- `draws` is recorded in the pin but not hashed into the template: its value never changes the template, yet a run
  with another draws mode is another configuration.
- A requested extra block's text is pinned too. `augment.script.card.extra_text_hashes(extractor)` hashes the
  extractor's source and its declared `wording`, and both enter `template_sha256`. A template without extras hashes
  as before. An extractor that is not a named function defined in a file is refused, because its text could not be
  pinned.

A pin checked at the start of a run fixes every card template of that run, so there is no per-decision check.

If you change a rule function, its card changes, and `check` and `docs --check` fail. Regenerate both in the same
commit, and say why the card changed. Never edit a card, a golden or a generated page by hand.

## What a card does and does not guarantee

- **Enforced at every render, and tested:**
  - the card's code compiles to the running code;
  - it is the function the agent's own plain path calls;
  - the agent's class still decides through its card.

  The [contract](../reference/script-card-spec.md), section 11, lists every check and the residuals.
- **Guaranteed and tested:**
  - the code blocks are the code the plain agent runs;
  - the inputs are what that code reads;
  - every reply is checked against the legal set;
  - nothing is substituted;
  - the tool cannot re-roll or widen its range;
  - an obedient model reproduces the plain run.
- **Checked where it states a fact about the code:** the declared wording, namely the header's call signature, the
  legal set against the rule's draw range, and the trade price in the payoff note. Other wording is reviewed, not
  verified, and the LLM reads it.
- **Not measured by the harness:** how well a given LLM reads code. Code-reading ability is part of what a script arm
  measures.

## The harness and Experiment 2

`cda.zi` is the core of the next ZI-trader experiment. It is the October 2026 exploratory battery's card, made a
framework facility, with one correction: the battery's payoff note misstated the trade price. What the framework
provides is what this page describes: the `cda.zi` card and its script trader, the RNG tool, the two draws modes, the
per-decision record (`last_script`), the counters of decisions and no-decisions, and the card pins. What the
framework does not decide is left to Experiment 2's registration: its arms, whether market rules are stated (an extra
block), tools on or off and the draws mode, the wording, and the template hashes it pins (with the Python version,
since the hash depends on `ast.unparse`).
<!-- source: Projects/AgenticCapital/integration/agent-script-harness-2026-11-16/EXPERIMENT2_HARNESS.md -->

## Adding a seam, and the agent that audits seams

The procedure is in the repository's `script-harness` skill. The read-only
`@harness-architect` agent audits a seam against those rules. Both live with
the agent team, not on this site. In short:
<!-- source: .claude/skills/script-harness/SKILL.md; .claude/agents/harness-architect.md -->

1. Make the rule a named function. Declare it as a class attribute that the plain step calls through
   (`type(self).RULE`), and bind the card's `Source` to that attribute. Put the inputs in one method that the plain
   and LLM paths share. Check that the traces are unchanged.
2. Keep any arithmetic in code.
3. Declare a `ScriptSpec`:
   - its code, inputs, legal set and wording;
   - its documentation facts: `model`, `legal_doc` and `no_decision`, which feed the generated table above;
   - fixtures.
4. Wire the LLM agent through the script-harness API. Give its class a `script_options` attribute (None for prose)
   and a `last_script` attribute, and derive `prompt_style` from `script_options` ("prose" while it is None, else
   "script"). Let the model validate its `llm_prompt` and `llm_script` arguments with `augment.script.check_style`
   and put each LLM agent in script mode with `augment.script.configure_agent`. Decide with `augment.script.ask_card`.
   List its step, its input methods and `prompt_style` in `SCRIPT_ENTRY`, so a subclass can't skip the card.
   (The built-in seams share this plumbing through `baseagent.script_mode`, an internal helper that is not part of
   the script-harness API and may change without notice.)
5. Write goldens and an obedient-model parity test.
6. Run `python -m augment.script check --write` and `python -m augment.script docs`.
