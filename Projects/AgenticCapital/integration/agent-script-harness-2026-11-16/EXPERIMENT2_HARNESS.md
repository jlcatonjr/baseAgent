# Experiment 2's agent harness: what the framework now provides, and what registration must decide

*16 November 2026. For Jim, Kevin and John. This note decides nothing about Experiment 2's design. It records which
framework parts exist (branch `feat/agent-script-harness`, plan `PLAN.md` in this folder) and which items stay
open for registration. No model was called and no Experiment 1 record was read (D9).*

## 1. What exists now

| Piece | Where | What it does |
|---|---|---|
| The script card for ZI-C / ZI-U | seam `cda.zi`, `baseagent/markets/script_seams.py` | The rule's own code (`ZIC.quote`, extracted by `ast`, with `self` dropped and no strategy names), the trader's role, value or cost and menu, the payoff code (`ZITrader._settle`) with a note on the trade price (the standing order's; checked against `Market` by a test), an objective ("earnings are `trader.surplus`") and a price reply checked against the menu. Defined under `kevin_cda` (refused under `harness`) |
| The battery as a regression | `tests/test_script_seams.py` | The framework renders the October 2026 battery's six golden prompts exactly except one line: the battery's payoff note misstated the trade price and was corrected on 16 November 2026 (Jim). The battery's runs therefore used the old note; results from them do not transfer to the corrected card |
| The script trader | `ScriptCDATrader`, `baseagent/markets/cda/script_trader.py` | A `CDATrader` with a ZI-C or ZI-U strategy whose `decide()` (used by `step` and the call institution) asks its LLM from the card. An unusable reply is no quote |
| The general market's switch | `CDAMarketModel(llm_agents=..., llm_prompt="script", llm_script={...})` | Builds script traders over the strategy's own menu (no-loss for ZI-C; `[c_min, v_max]` for ZI-U) |
| The RNG tool | `rng_randint(a, b)` | Runs the trader's own `rng.randint`, accepted only with the rule's own bounds (`0, len(menu)-1`), once per decision |
| Draws mode | `llm_script={"draws": "live"}` (default) or `"aligned"` | Live: the October battery's semantics. Aligned: the harness draws the rule's value first at each decision, so each decision consumes the trader's stream as the rule would (tested per decision, not yet over whole runs, where activity differs between arms), and `ScriptChoice.matched_rule` records whether the reply matched |
| Records per decision | `trader.last_script` (`ScriptChoice`) | The value, reason, card hash, template hash, manifest (source hashes, Python version) and tool log (arguments, result or refusal) |
| Pins | `python -m augment.script list` | `template_sha256` per seam with tools off and on. `cda.zi`: `1faf5ca05572ac2f…` (off), `d999db8b3d80267c…` (on), at commit time |
| H4 counters | `CDAMarketModel.llm_decisions`, `.no_decisions` | Counts of usable decisions and of no-quotes |
| Checked offline | `tests/test_script_seams.py` | An obedient model running the card's code on the card's inputs through the tool (tools on, live draws) reproduces the plain ZI-C and ZI-U runs exactly under `kevin_cda`. This shows the code and inputs are sufficient and correct; it does not test the wording, which the model reads and the obedient model ignores. An unusable reply posts nothing |

## 2. What registration still has to decide

These come from the script proposal's section 4 and the conformity plan's phase 2.

1. **Arms.** ZI-C and ZI-U script arms against their rules. Also decide whether Tier B's computed consequences are a
   treatment of their own (Kevin's Q4/C7 feature). That would be a declared *extra block*, which the framework supports
   but which no seam declares yet. Each extra is extracted from code, never hand-written.
2. **Whether market rules are stated.** Kevin's feature is that wherever a design states rules, they are stated
   accurately. Under the script criterion the card states none. Adding them is an extra block, and it changes the
   information criterion.
3. **Tool on or off, and the draws mode** (live is the framework default; aligned gives common random numbers).
4. **Screens.** The prose screens do not transfer. The new screens hash the card template (`template_sha256`), not
   `prompts.py`.
5. **A comprehension gate** before paid runs (proposal §4.6). Code-reading ability is part of what the arm measures.
6. **A contamination probe** with neutral identifiers (§4.5): the card keeps `post_bid`, `valuation` and `surplus`.
7. **The position diagnostic** (§4.8): a reversed menu, done as a declared transformation.
8. **Which earnings the objective names.** `trader.surplus` resets every period; `kevin_cda` also keeps a wealth
   ledger across periods. The card names `surplus`.
9. **The wording.** The header, notes and instruction are declared text that the LLM acts on. Review them with the
   comprehension gate. Tests bind only their facts about the code.
10. **Pins at registration.** `template_sha256` covers `ZIC.quote` and `ZITrader._settle` as they stand on `main`, and
    depends on CPython's `ast.unparse`, so pin the Python version with it. Re-take both pins at registration.
11. **Index misreads.** The reverse ambiguity remains: a reply meant as an index that is also a menu price is accepted
   as that price. Report how often a reply equals a low index that is also on the menu.

## 3. What the production layer still needs (framework work, after registration)

- **A decider path for the two-request tool exchange.** `baseagent/production/decider.py` makes one `ask` per
  attempt; the tool arm needs S1 (offer) and S2 (finish) under one journal entry, with `ToolChat`'s sealed shapes
  (`augment/backends/tool_chat.py`).
- **Journal fields:** the card hash, the template hash, the tool call, its draw and S1/S2 usage.
- **Code identity:** add `augment/script/*`, `baseagent/markets/script_seams.py` and
  `baseagent/markets/cda/script_trader.py` to the composed identity of Experiment 2's driver
  (`production.identity`), and pin `template_sha256` in the approval artifact. This is deliberately not done here,
  because those lists are part of a pinned identity.
- **The uniformity manifest:** entries for the tool profile (`tools`, `tool_choice`, `tool_max_tokens`).

## 4. Not changed

- Experiment 1's registered design, its `v0.2.7` pin, its tag and every file its code identity covers.
- The prose prompts, and the JS, Wasm and C hosts.
