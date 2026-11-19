# Specification: script cards (the agent script harness)

**Status:** experimental · 2026-11-16 · reference implementation `augment/script/` · seams
`baseagent/markets/script_seams.py`, `models/script_seams.py` · goldens `tests/golden/script_cards/` · tests
`tests/test_script_harness.py`, `tests/test_script_seams.py` · plan: the agent script harness plan of 16 November 2026
<!-- source: Projects/AgenticCapital/integration/agent-script-harness-2026-11-16/PLAN.md -->

## 1. Purpose

An LLM-augmented agent in a baseAgent model is handed **the script its plain counterpart runs, that script's inputs,
and the output expected of it**. The code blocks and the inputs come from the model's code and the agent's state at
decision time, so a change to the rule's source changes the card and its hashes, and the golden check fails. The
wording around them (header, notes, instruction, tool sentences) is declared once per seam. It is pinned by
`template_sha256` and checked by tests where it states a fact about the code: the call signature, the legal set
against the rule's own draw range, and the trade price. Other wording is reviewed, not verified.

Script mode is opt-in (`llm_prompt="script"`). The prose prompts stay the default, and with them the byte-identical
cross-language prompt contracts of the JS, Wasm and C hosts.

## 2. Terms

| Term | Meaning |
|---|---|
| Seam | One kind of LLM decision in a model (for example `cda.zi`), declared once as a `ScriptSpec` |
| Script | The rule function(s) the plain agent runs, extracted from source |
| Payoff block | Code that defines the agent's earnings, where the model has it (the ZI seams: `ZITrader._settle`) |
| Extra block | A named, declared context block that a model or experiment opts into (none are declared yet) |
| Inputs | The concrete values the script reads, taken through the agent's own capabilities |
| Legal set | The set the script selects from. A reply must be exactly one of its values |
| Card | The rendered text plus its contract, tool executor and manifest |

## 3. Card layout

```
<header>[ <tool sentence> ...]
<blank>
<script block>            each block followed by a blank line
<payoff block> ...
<extra block> ...         only those requested by name
Inputs for this call:
<inputs>                  "lines": one `name = repr(value)` per line; "inline": the same, joined with "; "
<note> ...
<blank>
<instruction>
```

Values are written with Python's `repr` (integers, tuples of integers, floats in shortest round-trip form, strings in
single quotes). Lists keep the order and duplicates of the source, as for Schelling's empty cells on a narrow torus.

## 4. Extraction and declared transformations

A block is `inspect.getsource` of the function, dedented, parsed with `ast` and re-emitted with `ast.unparse`, under:

- **T1** (always): docstrings removed at every nesting level; comments are dropped by `unparse`.
- **T3** (declared per source): each `(old, new)` rename must match **exactly once**, or the card is refused.
- **T4** (declared per seam): banned words, such as strategy names, must not appear in any block
  (case-insensitive), or the card is refused.

(T2, a hole in place of the draw, was withdrawn on 27 October 2026: the model runs the script.)

## 5. Hashes and manifest

- `template_sha256`: SHA-256 of the canonical JSON of everything that does not depend on the state: the extracted
  blocks, header (with tool sentences), notes, instruction, layout, renames, banned list, offered tool specs and the
  extras requested. A registered design pins this, as Experiment 1 pins `PROMPTS_SHA256`.
- `card_sha256`: SHA-256 of the full card text sent.
- The manifest records the seam, renderer version, Python version and implementation, per-source qualified name and
  SHA-256, the tools and extras offered, the draws mode, and both hashes.

`ast.unparse` output is a CPython property. The goldens render identically under 3.11, 3.12 and 3.13 (checked
16 November 2026). Cards are **bound to the host language**: a port that implements script mode renders its own
source and pins its own hashes. Python cards are not a cross-language contract.

## 6. Output contract

`OneOf(values)`: all integers, or all tuples of integers. Classification is total and never interprets the reply:

| Reply | Result |
|---|---|
| Exactly a legal value | `(value, None)` |
| Empty or whitespace | `(None, "empty")` |
| A well-formed value that is not legal (including an integer token too long for `int`) | `(None, "off_menu")` |
| Anything else, or a non-string | `(None, "unparseable")` |

Integers follow the strict whole-token rule of `augment.llm_choice.strict_int`: think blocks and code fences are
stripped, and the whole reply or its first whitespace token must be an integer. Tuples accept one line of the form
`(x, y)` or `x, y`, integers only, at most 256 characters. Nothing is evaluated.

## 7. Decision

`decide(model_cap, card)` makes one call through the agent's own `ModelAccess`, so revocation, budget and caveats apply
in that order. A card over a `max_prompt_len` caveat is refused, never truncated.

- A legal reply gives `decided_by="llm"`, `reason="ok"`.
- Anything else gives `decided_by="none"`, with reason `empty`, `off_menu`, `unparseable`, `tool_refused`,
  `tools_unsupported`, a mediated kind (`rate-limited`, `backend-unavailable`, `refused`) or `exception:<type>`.
- **Nothing is substituted** for an unusable reply: no substituted draw is made. In live mode a tool call accepted
  before an unusable reply has already drawn, and the tool log records it.

Each model's "no decision":

| Seam | No decision means |
|---|---|
| `zi.quote`, `cda.zi` | no quote this turn |
| `schelling.relocate` | the agent stays |
| `sugarscape.rule_m` | the agent stays at `view.here()`, and still harvests and pays metabolism |
| `axtell.firm` | **declared fallback** (the operator, 16 Nov 2026): the agent stays in its current firm at best-response effort; `decide_reason` is prefixed `stay:` |

<!-- source: the axtell.firm fallback is Jim's decision of 16 Nov 2026 -->

Models count `llm`, `default` and `none` outcomes (`no_decisions`; `augment.llm_choice.tally_outcomes`).

## 8. Tools

A tool is the agent's own `rng` method, exactly as the rule calls it: `rng_randint(a, b)` runs
`agent.cap('rng').randint(a, b)` and `rng_choice(seq)` runs `agent.cap('rng').choice(seq)`. Nothing is reimplemented.

- **Exact call.** A call is accepted only when its arguments equal the call the rule itself makes in this state. That
  call is found by running the rule against a probe generator that records calls and draws nothing. So the arguments
  carry no power, and the draw is the rule's draw.
- **One call per decision.** A second call is refused, so the model cannot re-roll.
- A refused call (wrong name, malformed or different arguments, no such call in this state, a second call) makes the
  decision unusable (`tool_refused`), even if the backend swallows the error. The call log records every call,
  refused ones included: its name, arguments (capped at 4096 characters) and result or refusal.

Draws mode:

| Mode | Behaviour |
|---|---|
| `live` (default; the operator, 16 Nov 2026) | Nothing is drawn unless the model calls the tool, which then draws on the agent's stream (the October 2026 battery's semantics). A model that answers directly leaves its stream behind its plain twin's (parity tier C3: "tool equals plain" holds for obedient agents in the same language) |
| `aligned` | The harness runs the rule first on the agent's real stream through a recording wrapper, so the stream advances exactly as the plain twin's whatever the model does. A tool call replays the recorded draw. `ScriptChoice.matched_rule` reports whether the reply equals the rule's own value |

<!-- source: the live default is Jim's decision of 16 Nov 2026 -->

## 9. "Math via tools"

`augment/harness.py` binds every harness: arithmetic a decision needs is done in code, and the model selects among
the results. Cards follow it. Inputs carry pre-computed values (Sugarscape's sugar and distance; Axtell's welfare).
Where a rule compares computed floats, as Axtell's 1e-12 tie test does, the comparison runs in code
(`tied_alternatives`) and the card hands the model its result.

**Declared carve-out.** Comparing pre-computed *integers* shown on the card (Rule M's most sugar, then nearest) is
treated as selection, not arithmetic. This follows the empirical basis `augment/harness.py` cites: argmax and
comparison rules over pre-computed values were followed reliably, and fractional arithmetic was not. Any new
arithmetic, and any float comparison, stays in code.

## 10. Seams in this repository

| Seam | Script | Legal set | Payoff |
|---|---|---|---|
| `cda.zi` | `ZIC.quote` (T3: `self` dropped; T4: no strategy names). Not defined under `institution="harness"`, whose plain ZI-C trader runs `quote_price` | `trader.menu` | `ZITrader._settle` |
| `zi.quote` | `quote_price` | the no-loss integer range | `ZITrader._settle` |
| `schelling.relocate` | `relocation_target` | the census's empty cells (no STAY, no cap of 8, unlike prose mode) | none |
| `sugarscape.rule_m` | `rule_m_choice` (single-good only; refused with `exchange=True`) | every candidate cell | none |
| `axtell.firm` | `choose_among` (with `tied_alternatives` shown) | the labels `k` of the tied alternatives | none |
| `cda.zi.{code,choose,hole}` (Experiment 2 prototypes, 19 November 2026) | `ZIC.quote` as in `cda.zi`; `hole` adds a T3 rename of the draw line to `return CHOICE` and declares no tool | `trader.menu` (ascending; refused otherwise) | `ZITrader._settle`; optional extra `market_rules` (`Market.submit_bid` or `submit_ask`, `Market._execute`, and the period's length from `trader.period_facts`) |
| `cda.zi.neutral.{code,choose,hole}` | `ZIC.quote` with whole-line T3 renames to neutral identifiers (`act(agent)`, `agent.options`); role values shown as `'A'`/`'B'`; extended T4 list; no extras | `agent.options` | `ZITrader._settle` renamed `_finish` (`self.score`, `self.v`, `self.kind`); a test checks the renamed code computes the same results |
| `cda.zi.reversed.{code,choose,hole}` | as `cda.zi.<w>`, for traders built with `CDAMarketModel(menu_order="descending")` | `trader.menu` (descending; refused otherwise) | `ZITrader._settle` |

**Experiment 2's card family.** `CDAMarketModel(llm_prompt="script", llm_seam=...)` picks the card: `cda.zi` (the
default) or one of the nine above. The suffix is the open wording question X21 (act as the code; choose with the draw
shown; choose with the draw removed). It was ruled `choose`; the `code` seams are kept as a comparison with the original
random-draw reading, and the `hole` seams are removed once the PI has read them. A reversed
seam needs `menu_order="descending"`, and every other seam needs the default `"ascending"`, so the card always shows
the menu the trader holds.

**The payoff note.** The ZI seams state that `_settle(p)` runs if the trader trades, and that `p` is the price of the
order standing in the book when the two crossed. That equals the trader's quote only if its quote was the standing
one. The October 2026 battery's note ("runs if a quote at that price trades") misstated this. It was corrected on
16 November 2026 (the operator), which is the only line in which `cda.zi` differs from the battery's prompts.
<!-- source: the correction of 16 November 2026 is Jim's -->

## 11. Assurance: what is enforced, and the residuals

Enforced when every card is rendered, in production as in tests:
- **The code is the running code** (`StaleSourceError`). The file is read once, and the code object compiled from it
  must equal the running one, including constants, names and the exception table.
- **The function is self-contained** (`TransformError`). It has no defaults, no closures, no non-builtin globals and no
  shadowed builtins, so no code the decision uses is off the card.
- **The card differs from the source only by the declared transformations** (a round-trip check).
- **The card shows the function the agent's own plain path calls** (`BindingError`). Each plain class declares its
  rule as a class attribute (`QUOTE_RULE`, `RELOCATION_RULE`, `MOVE_RULE`, `TIE_RULE`, `TIE_SET`). Its step calls
  through that attribute, and `Source.bound` requires strict identity with it. The payoffs are bound the same way.
- **The agent decides from its card** (`TypeError`). `SCRIPT_ENTRY`, the union over the class hierarchy, lists the
  methods on the script path: the step, the input methods and `prompt_style`. A subclass overriding any of them is
  refused, at configuration and at every decision.
- **Inputs are exact.** Non-integers are refused, never rounded. The legal set of `zi.quote` is derived from the rule.
- **Treatments are never silently dropped.** In script mode, an information treatment the card does not show is
  refused.

Checked by tests (`tests/test_script_binding.py`), not at runtime:
- the plain model calls the card's code object (traced);
- each card's inputs equal the plain rule's arguments decision by decision, on three seeds;
- each backend request is exactly the card, in order;
- both arms settle through the payoff shown.

About 25 deliberate-break tests show each check fails when its guarantee is broken.

Residuals, outside this assurance:
- **Deliberate in-process tampering:** patching builtins, swapping a module's `__builtins__`, or a subclass
  overriding `__getattribute__` or `cap`. Python is discipline here, not a boundary.
- **The fixture sentinel.** `SCRIPT_FIXTURE = True` on a real class would skip binding.
- **Code that produces the inputs is shown only as values,** for example Axtell's `utility` and `optimal_effort`.
  Payoff code is shown only where the model defines one as a function (the ZI seams). Axtell relabels each firm object
  as `k`, a declared mapping.
- **"Prompt equals card" holds at the `ModelAccess`/backend boundary.** Provider chat templates are outside it.
- **Card text depends on the Python version** (`ast.unparse`). The goldens are pinned per interpreter.
- **Rules that draw more than once are refused** for tools and for `draw_range`. A future seam of that kind needs new
  machinery.

## 12. Conformance

A conforming implementation:

- renders the committed goldens byte for byte (`python -m augment.script check`);
- refuses a card whose transformation does not apply exactly as declared;
- substitutes nothing for an unusable reply;
- accepts a tool call only with the rule's own arguments, once;
- with an obedient model (one that runs the card's script through the offered tool), reproduces the plain model's
  run exactly in the same language (`tests/test_script_seams.py`).
