---
name: script-harness
description: "Declare, render, check and audit script-card seams in baseAgent (augment.script): how an LLM-augmented agent is handed its rule's real source, its inputs and its expected output instead of a hand-written prompt. Use when adding an LLM decision seam to a model, putting a model's LLM agents in script mode, preparing the Experiment 2 ZI harness, pinning card hashes for a registered design, or checking that a model's cards still match its code."
---
# /script-harness

The contract is `docs/specs/script-card.spec.md`. The code is `augment/script/`. The seams are
`baseagent/markets/script_seams.py` (`cda.zi`, `zi.quote`) and `models/script_seams.py` (`schelling.relocate`,
`sugarscape.rule_m`, `axtell.firm`).

## Commands (from the repository root; no model call, no spend)
- `python -m augment.script list`: every seam, its template hash with tools off and on, and a description.
- `python -m augment.script render <seam> <fixture>`: print a fixture's card.
- `python -m augment.script manifest <seam> <fixture>`: print the manifest (source hashes, Python, draws mode).
- `python -m augment.script check`: compare every fixture with `tests/golden/script_cards/`; exit 1 on drift.
- `python -m augment.script check --write`: regenerate the goldens, **only** after a deliberate rule change.
  Commit the regenerated goldens together with that change, and say in the commit why the card changed.
- `python -m augment.script docs` (`--check` to verify): regenerate the docs site's seam reference
  (`docs_src/guides/_generated/script-seams.md`) from the seam declarations. Fill each spec's `model`, `legal_doc` and
  `no_decision`: the page is built from them, never written by hand.
- `--module <dotted.path>` (repeatable) loads other spec modules.

## Adding a seam (follow in order)
0. **Bind, don't copy.** Make the rule a class attribute on the plain class (for example
   `RELOCATION_RULE = staticmethod(relocation_target)`), and call it through `type(self).<ATTR>`. Give its `Source` a
   `bound=lambda a: getattr(type(a), "<ATTR>", None)`. Put the input computation in one method that both the plain
   and LLM paths call. List the LLM class's step, its input methods and `prompt_style` in `SCRIPT_ENTRY`. Then add
   the seam to `tests/test_script_binding.py`'s CASES, with a projector from the rule's arguments to the card's
   inputs.
1. **Make the rule a named function the plain agent calls.** If the rule is a lambda or inline code, move it to a
   module-level function and call it from `step` in the same order with the same arguments. Keep the
   `minimal_decide` thunk around the call. Then run the model's trace, parity and placebo tests: they must pass
   unchanged.
2. **Keep arithmetic in code** ("math via tools", `augment/harness.py`). If the rule compares or computes floats, run
   that part in code and hand the card its result (Axtell's `tied_alternatives`).
3. **Declare the spec** in the model's `script_seams` module with `register(ScriptSpec(...), fixtures=...)`:
   - `script`: the rule `Source` (with T3 renames that must match exactly once);
   - `payoff`: the payoff code, where the model defines one;
   - `inputs(agent, ctx)`: the values the rule reads;
   - `legal(agent, inputs)`: the set the script selects from;
   - `run_rule(agent, inputs, rng)`: runs the real rule;
   - wording: `header`, `notes`, `instruction`;
   - `banned`: T4 words;
   - `tools`: `rng_randint` / `rng_choice`, whose exact call is derived by probing `run_rule`.
4. **Wire the LLM agent:**
   - add `script_options` and `last_script` slots;
   - make `prompt_style` a property (`"prose"` while `script_options is None`);
   - in script mode, call `augment.script.ask_card(self, SPEC, ctx=...)`;
   - define what no decision means for the model, and never substitute the rule.

   In the model:
   - accept `llm_prompt` and `llm_script`, validated with `check_style`;
   - call `configure_agent` where the LLM grant is made;
   - count `none` outcomes (`tally_outcomes`, `no_decisions`).
5. **Test:** goldens (`check --write`, then review the text) and the seam reference (`docs`); an obedient model reproduces the plain run
   (`tests/test_script_seams.py::Obedient`); the no-decision behaviour; prose stays the default.
6. **Review:**
   - `@harness-architect` audits the seam (read-only);
   - `@code-hygiene` the code;
   - `@security` any new tool;
   - `@abm-methodology-expert` the legal set and the no-decision behaviour.

## Rules
- Never edit a card's text by hand, and never edit a golden by hand.
- Never change a prose prompt to match a script card: prose keeps the cross-language contracts.
- A registered experiment pins `template_sha256` (per tools/extras setting) and records each call's `card_sha256`
  and tool log. Reading Experiment 1's LLM-arm records stays under D9.
