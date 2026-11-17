# The agent script harness: every LLM agent gets its rule's script, inputs and expected output

*16 November 2026. Status: v2, revised after audit by @adversarial and @agent-computation-expert (section 8) and Jim's two follow-up decisions. Branch `feat/agent-script-harness`, worktree
`~/githubrepositories/baseAgent.worktrees/agent-script-harness`, from `origin/main` at `ae13c359`.*

## 0. Why

The project's design intent was that an LLM-augmented agent in a traditional ABM is handed **the script its plain
counterpart runs, that script's inputs, and the output expected of it**. What exists instead is hand-written text:

| Seam | Today's prompt | Built by |
|---|---|---|
| Schelling relocation | "Pick the option with the highest same-kind fraction…" plus an indexed list | `build_schelling_prompt`, `models/schelling.py:49` |
| Sugarscape Rule M | `index: sugar=.. distance=..` lines | `encode_choices` + `describe`, `models/sugarscape_agents.py:346` |
| Axtell firm choice | `firm: others_effort=.. size=.. projected_welfare=..` lines | `describe`, `models/axtell_firms.py:377` |
| ZI template trader | one sentence of public state and an integer range; no value, payoff or objective | `LLMTrader._choose_price`, `baseagent/markets/zi_traders.py:266` |
| Experiment 1 (CDA) | Kevin's prose prompt: persona, ~10 rules, a numbered menu | `exp1_prompt.render_prompt` (hash-pinned) |

None of these is derived from the rule's code, so a prompt and its rule can drift apart unnoticed. Two seams show this
already. Schelling's LLM options (STAY plus the first 8 cells) are not the rule's legal set (any empty cell). Axtell's
LLM fallback is a hand copy of the rule.

The 27 October script proposal and its exploratory battery (`experiment1/exploratory/script_prompt_battery/`) showed
that the intended design works for ZI-C/ZI-U. The rule's source is extracted with `ast` under declared, asserted
transformations; the model runs the script; the reply is the price, checked against the menu; and an optional RNG tool
runs the trader's own `rng` capability. That code is still experiment-local, hard-wired to `ZIC.quote`, and runs
outside the framework.

## 1. Goal

Build a framework facility, the **script harness**, so that:

1. a model **declares** each LLM decision seam once, as data that names the rule function the plain agent actually runs;
2. the harness **renders a script card** from the declaration and the agent's state, deterministically:
   - the script: the rule's real source, extracted at render time under declared transformations, each asserted;
   - the inputs: the concrete values the rule reads, taken through the agent's own capabilities;
   - the expected output: the legal set and the reply format;
   - declared extras: the payoff/objective block where the model defines one, and any opt-in context block;
3. the harness **asks, parses and classifies** the reply against the legal set. An unusable reply is "no decision"
   (nothing substituted) in script mode. Optional tools are the agent's own capabilities (the RNG), bounds-checked,
   never reimplemented;
4. every card carries a **manifest** (source hashes, transformations, renderer version, Python version, card hash), so
   a registered experiment can pin it the way Experiment 1 pins `PROMPTS_SHA256`;
5. the baseline models (ZI template, CDA ZI-C/ZI-U, Schelling, Sugarscape Rule M, Axtell) gain an **opt-in**
   `llm_prompt="script"`. The prose prompts stay the default, so the cross-language byte-identical contracts (JS, Wasm and C
   hosts) and 1.x SemVer hold;
6. the CDA script seam is the **Experiment 2 harness core**. It is verified byte-identical to the battery's golden
   prompts, which have already been run;
7. agents that manage baseAgent can list, render, check and audit seams: a CLI, a skill and a read-only
   `@harness-architect` agent.

## 2. Decisions (Jim, 16 November 2026, in session)

| Question | Decision |
|---|---|
| Information criterion (script proposal, decision 2) | **Script plus declared extras.** The default card is the rule source, the inputs, the output contract, and the payoff/objective where the model defines one. Further context (market rules, book, computed consequences) comes only as named, declared blocks that a model or experiment opts into, each extracted from code |
| Baseline adoption | **Opt-in script mode.** Prose stays the default; switching the default is a 2.0 item |
| Agent tooling | **Skill + CLI + a new read-only agent** (`@harness-architect`, unrostered; adding it to the roster stays Jim's signed decision) |
| Scope and delivery | **All listed seams now; commit on the feature branch, push, open a PR; Jim merges** |
| RNG draws in script mode | **Live by default**: nothing is drawn unless the model calls the RNG tool (the October battery's semantics), so a model that answers directly leaves its stream behind its plain twin's. The draw-aligned mode (the harness runs the rule first on the agent's own stream; the tool replays its draw) is available as `draws="aligned"` |
| Axtell, unusable reply | **Stay and re-optimize**: commit the current firm at its best-response effort, recorded as `decided_by="none"` with `decide_reason` prefixed `stay:` (a declared substitution, counted) |

Earlier decisions this plan relies on: "the model runs the script" with the RNG tool (Jim, 27 October); a price reply
checked against the menu (Kevin, 27 October); no quote on an unusable reply (Kevin's feature); `CDAMarketModel` is the
general market and `zi_traders.py` the minimal reference (Jim, 27 October); Experiment 1 is closed and `main` may change
(Jim, 6 November).

## 3. Architecture

```
model module (plain path; imports nothing from augment)
  rule function  ── the code the plain agent runs (refactored out of a lambda where needed; draw-identical)
  LLM agent      ── prompt_style == "script" → augment.script.decide(card)
                                               │
augment/script/  (LLM side only; lazily imported)
  spec.py      ScriptSpec: seam id, script sources (+ transforms), inputs(agent), OutputContract,
               payoff/objective block, extra blocks, tools, wording templates
  extract.py   source extraction: inspect + ast (T1 strip docstrings/comments), declared Rename / Banned
               transforms asserted to apply exactly as stated; per-source sha256
  card.py      render(spec, agent, tools=bool) -> Card(text, legal, manifest, sha256)
  contract.py  OutputContract: OneOf(values) (ints via strict_int; tuples via bounded literal parse),
               classify(reply) -> (value, reason)  reasons: empty | off_menu | unparseable
  tools.py     agent-own capability tools: rng_randint(a, b) (bounds declared), rng_choice(seq) (members of
               the legal set); strict argument parsing; OpenAI-format tool specs
  decide.py    decide(model_cap, card, on_unusable=NO_QUOTE) -> Choice; uses ask_tool when tools are offered
  registry.py  seam registry, filled by each model's spec module (lazily imported by name)
  __main__.py  CLI: list | render <seam> [--fixture] | check [--golden] | manifest <seam>
```

Placement and cost rules:

- **Plain agents pay nothing.** The specs live in companion modules (`models/script_seams.py`,
  `baseagent/markets/script_seams.py`) that the plain path never imports. The only plain-path change is that a rule
  inlined as a lambda becomes a named module-level function. That function is called in the same order with the same
  arguments, so the draws are identical. Existing goldens, parity and placebo tests must pass unchanged.
- **`augment` never imports a model.** Models register their specs; the registry looks them up by module name.
- **Math via tools** (`augment/harness.py`) still binds: a card's inputs carry pre-computed values (Axtell's welfare,
  Sugarscape's sugar and distance). The model never derives them, and the only tools are the agent's own capabilities.
- **The prose paths are untouched.** Script mode is a new branch selected by `prompt_style`.

The language-neutral contract (card layout, transformations, contract kinds, reasons, manifest fields) is written as
`docs/specs/script-card.spec.md`, so that the ports can implement the same cards later.

## 4. Seams in scope

| Seam | Rule function (script) | Inputs | Output contract | Payoff block | Tools |
|---|---|---|---|---|---|
| `cda.zi` (Experiment 2 core) | `ZIC.quote` (T3 `self` dropped, T4 no strategy names) | `trader.role`, `trader.valuation`, `trader.menu` | one of `trader.menu` (a price) | `ZITrader._settle` | `rng_randint(0, len(menu)-1)` |
| `zi.quote` (template) | new `quote_price(role, valuation, ceiling, rng)`, extracted from `ZITrader.step` (neutral name, T4) | role, valuation, ceiling | an integer in the no-loss range | `ZITrader._settle` | `rng_randint(lo, hi)` |
| `schelling.relocate` | new `relocation_target(empties, rng)`, extracted from `SchellingAgent.step` | `empties` (the census's empty cells, duplicates and order kept) | one of `empties` | none | `rng_choice(empties)` |
| `sugarscape.rule_m` | `rule_m_choice(candidates, rng)` (already standalone) | `candidates` (cell, sugar, distance) | one of the candidate cells | none | `rng_choice(winners)`, only when the rule draws (two or more winners) |
| `axtell.firm` | new `choose_among(tied, rng)`; the tie set comes from new `tied_alternatives(alternatives, tolerance)`, run in code (a 1e-12 float comparison is arithmetic, so it stays in a tool by the "math via tools" contract) | `tied`: `(k, effort, welfare)` triples, pre-computed | the label `k` of one tied alternative | none | `rng_randint(0, len(tied)-1)` |

**The legal set is the set the script selects from.** For ZI, CDA, Schelling and Axtell that is also everything the
script can return. For Sugarscape it is all candidate cells (Rule M's input domain): any candidate is a legal move,
and agreement with the rule is measured RNG-free with `rule_m_optimal`, as the prose mode already does. For Schelling,
script mode differs from prose mode, which also offers STAY and caps the list at 8 cells; the difference is declared.

**Tools take only the rule's own arguments, once.** A call is accepted only when its arguments equal the call the rule
makes in this state (so the model's choice of arguments carries no power), and a second call in one decision is
refused. A refused call makes the decision unusable (no action). In live mode the accepted call draws on the agent's
own stream; in aligned mode it replays the draw the harness already made.

**No decision, per model:** the ZI or CDA trader posts nothing; the Schelling agent stays; the Sugarscape agent stays at
`view.here()` and still harvests and pays metabolism; the Axtell agent stays in its firm at best-response effort
(declared fallback). Every model counts no-decisions in a third H4 counter. Out of scope here, and
listed as follow-ups: the two-good Sugarscape optimizers (Cobb-Douglas needs a welfare tool first), the
controller seams (#4–#9 in the survey; their "rule" is a constant 0, so there is no script to extract), and the ports'
hosts.

## 5. Steps

The CSV (`PLAN.steps.csv`, mirrored in `tmp/by-week/2026-W47/`) is the step list. In outline:

1. **Spec**: `docs/specs/script-card.spec.md`, the language-neutral contract.
2. **Core** `augment/script/` (spec, extract, contract, tools, decide, registry, card) with unit tests:
   - transformations that fail when they do not apply exactly once;
   - docstrings stripped at every nesting level;
   - card determinism (same state, same bytes, same hash);
   - the strict reply classes;
   - tool argument refusal and bounds;
   - no substitution: no draw on the agent's stream after an unusable reply;
   - the mediated path only (budget and caveats still apply).
3. **Template fix 1.1** (additive): `request_value(..., on_unusable=NO_QUOTE)`, and `strict_int` as a public alias of
   `_strict_int`. Script mode does not use `request_value_with_tool`: its tools take no arguments and it builds its own
   prompt, while a card's tool must carry the rule's call and the card is the whole prompt.
4. **Rule functions** (plain path, draw-identical, still called inside the `minimal_decide` thunk): `quote_price`,
   `relocation_target`, `tied_alternatives` and `choose_among`. The thunk now reads `market.ceiling()` for buyers too, a constant read that draws nothing (declared).
   The full existing suite (goldens, parity, placebo) must pass unchanged.
5. **Seam specs and opt-in LLM modes**:
   - `llm_prompt="script"` on `LLMTrader`, `LLMSchellingAgent`, `LLMSugarAgent` and `LLMFirmAgent`, passed through
     each model's constructor (default `"prose"`); `ScriptCDATrader` (ZI-C/ZI-U menus) overrides `decide()`, so the
     call institution cannot bypass it;
   - each spec module registers its own seams (`augment` imports no model). The CLI loads explicit module paths, and
     its default list names the in-repository spec modules;
   - the no-decision behaviour above, and a `no_decisions` H4 counter;
   - `ScriptChoice` records the card hashes, the tool log (name, arguments, result or refusal) and the rule's own
     value in aligned mode.
6. **Goldens and parity**:
   - `tests/golden/script_cards/*.txt` per seam and role;
   - a regression check (not the acceptance criterion): **the CDA seam renders the battery's six golden prompts exactly, except the payoff
     note corrected on 16 November 2026**;
   - drift tests: editing a rule function's source changes its card and template hashes;
   - a tool-arm test with a tool-capable scripted backend (`tests/`; `augment/sealed.py`'s `ScriptedBackend` has no
     tool support): an obedient model that calls the RNG tool reproduces the plain rule's draws (ZI, CDA, Schelling,
     Sugarscape, Axtell);
   - card size: the Schelling card at default parameters, measured against `max_prompt_len`.
7. **CLI** `python -m augment.script` (list, render, check, manifest) and its tests.
8. **Agent tooling**:
   - the skill `.claude/skills/script-harness/`;
   - the agent `.claude/agents/harness-architect.md`, read-only (`Read, Grep, Glob`), unrostered, with a long-form
     contract in `Projects/CapabilityArchitecture/agent-docs/`;
   - a Project-Specific Rules entry in `.claude/CLAUDE.md`, projected with `scripts/sync_project_rules.py --write`.
9. **Experiment 2 handoff**: `EXPERIMENT2_HARNESS.md` in this folder. It records what the framework now gives the next
   experiment and what remains for its registration: the driver, a decider path for the two-request tool exchange,
   the journal fields for S1/S2 and the tool draw, screens on the new prompts, the comprehension gate, the
   contamination probe and the position diagnostic. It decides none of them.
10. **Docs and records**: CHANGELOG `[Unreleased] Added`; `STABILITY.md` lists `augment.script`, every new
    `prompt_style` parameter and `ScriptCDATrader` as experimental; the `CDAMarketModel` and `ZIMarketModel` docstrings
    gain the new parameters; the spec says cards are bound to the host language (each port pins its own hashes; the
    JS, Wasm and C hosts keep prose).
11. **Reviews**:
    - `@code-hygiene` on the code;
    - `@security` on the agent file, the CLAUDE.md entry and the tool surface;
    - `@adversarial` and `@conflict-auditor` at close.
12. **Full suite**, commit, push the branch, open a PR (Jim merges). Then `@work-summarizer` writes the daily summary.

## 6. Acceptance

- All existing tests pass unchanged (plain and prose paths are byte-identical).
- The CDA script cards equal `script_prompt_battery/golden/*.txt` except the corrected payoff note.
- Every seam has goldens, and a source edit to a rule function fails its golden (drift is caught).
- Script mode with a failing backend substitutes no draw and takes no action (the Axtell fallback excepted, as
  declared). A tool call made before an unusable reply is recorded.
- The CLI's `check` passes and is in the test suite.
- No paid model call is made. Nothing reads Experiment 1's LLM-arm records (D9).

## 7. Risks

- **`ast.unparse` output can change between Python versions.** The manifest records the version, and goldens are checked
  on CI's Python. A registered experiment pins the card hash, not the renderer.
- **A card can trip `max_prompt_len` or `deny_substring` caveats.** Caveats still apply. A card longer than a granted
  limit is refused, never truncated.
- **Refactoring a rule out of a lambda could change draws.** It is guarded by the full suite and the parity and placebo
  tests; any change in outputs stops the step.
- **Code-reading ability confounds trading ability** (proposal §4.6). This is a validity item for Experiment 2's
  registration, not a framework defect; it is recorded in the handoff.

## 8. Changes after audit (v2)

| Finding | Change |
|---|---|
| Legal sets: the Axtell and Sugarscape rules return a subset of their inputs (computation H1; adversarial F1) | Legal set = the set the script selects from. Axtell's tie set is computed in code; Sugarscape's domain is all candidates, with RNG-free agreement |
| The tool must repeat the rule's exact call; re-rolls (computation H2; adversarial F1) | Tools accept only the rule's own arguments, once per decision |
| Stream drift when the model answers without the tool (computation H3) | Jim: live by default; aligned mode available; both declared and recorded in the manifest |
| Axtell float tie test is arithmetic (adversarial F2) | `tied_alternatives` runs in code; the model selects among tied |
| No decision: Axtell, Sugarscape (computation M4, M5; adversarial F3, F4) | Defined per model (section 4); Axtell's fallback is Jim's decision |
| H4 tallies (computation M6) | A `no_decisions` counter |
| CDA call institution bypasses `step` (adversarial F5) | `ScriptCDATrader` overrides `decide()` |
| Registry imported models; `models/` not packaged (adversarial F6) | Self-registration; the CLI takes module paths |
| Battery byte-parity is weak acceptance (adversarial F8) | Kept as a regression check; drift tests and reviews are the acceptance |
| Public names and host-language binding (adversarial F9; computation L10) | All new names experimental; cards bound to the host language |
| Schelling card size; duplicates on narrow tori (computation M7; adversarial F10) | Keep duplicates and order; measure size; a card over a caveat limit is refused, never truncated |
| `zi_quote` puts "zi" on the card (adversarial F12); `ceiling()` order (computation L9) | `quote_price`; the seller-only `ceiling()` read is kept |
| "No draw after an unusable reply" is false with tools (adversarial F13) | Reworded to "no substituted draw" |
| Experiment 2 needs tool records; no tool-capable test backend (adversarial) | `ScriptChoice` tool log; a test backend with `answer_with_tools` |
| `request_value` no-quote already present (adversarial F7) | Not a finding: the audit read this session's own step 3 edit |
| Manifest files into `production.identity.HARNESS_FILES` (adversarial) | Deferred to Experiment 2's registration (`EXPERIMENT2_HARNESS.md`), because that list is part of a pinned identity |

## 9. Changes at close (implementation reviews, 16 November 2026)

- The section 3 sketch is superseded by the code and `docs/specs/script-card.spec.md`. Specifically: `decide(model_cap, card)`
  takes no `on_unusable` (script mode never substitutes); tools are exact-call and once, not "bounds declared"; and
  `render` takes a required fixture name.
- Superseded: CONFORMITY_PLAN step 1.3 made the script prompt `LLMTrader`'s default. Jim's 16 November decision keeps
  prose as the default (opt-in script mode). Step 1.1 is done for `request_value` and for script mode. The prose
  `LLMTrader` still substitutes the ZI draw.
- `@security`: CONDITIONAL PASS. Its condition (executor failures become refusals) is verified and logged in
  `references/security-decisions.log.csv`.
- `@code-hygiene`: a mixin (`baseagent/script_mode.py`) replaces five copies; public `strip_reply` and
  `mediated_reason`; dead code removed; a stale-golden check; a test that the plain path never imports the harness.
  Deferred: one seam module per model, and unifying `ToolCallError` with `tool_chat`'s.
- `@harness-architect`:
  - the payoff note is corrected (Jim);
  - script mode is refused under CDA `harness` and for two-good Sugarscape;
  - refused tool calls are logged;
  - the wording is fixed.
- `@adversarial`: the docs no longer overclaim; tests bind wording to code (call signature, legal set, trade price);
  T4 checks the wording; registration risks are added to `EXPERIMENT2_HARNESS.md`.
- `@conflict-auditor`: names and claims reconciled; math-via-tools carve-out declared (spec section 9).
