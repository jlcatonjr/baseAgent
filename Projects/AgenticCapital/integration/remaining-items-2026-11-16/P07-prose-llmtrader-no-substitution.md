# P07: Opt-in no-quote setting for the prose `LLMTrader`

*Status: v3, approved by Jim on 2026-11-16 with all recommended defaults (METAPLAN §9) · 2026-11-16 · item #7 of script-harness-remaining-items-2026-11-16.md (EV 4) · owner group B (market template)*

## 1. Problem and evidence
CONFORMITY_PLAN step 1.1 has two halves. The first is done: `augment.llm_choice.request_value(..., on_unusable=NO_QUOTE)`
returns `Choice(None, None, "none", reason)` without calling `default` (`augment/llm_choice.py:478-516`; constants
`SUBSTITUTE = "default"`, `NO_QUOTE = "no_quote"`, `:131-132`; public in STABILITY.md's decision-protocol list). The
second is not:

- **Prose `LLMTrader` still substitutes.** `_choose_price` calls `request_value(..., default=lambda: rng.randint(lo, hi))`
  with no `on_unusable` (`baseagent/markets/zi_traders.py:303-317`), so an unusable reply posts the ZI-C random price
  drawn from the trader's own stream, and `step` always posts (`:296-301`). The rule leaks into the LLM arm, which
  `llm_choice`'s module docstring warns against (CONFORMITY_PLAN §3 item 3).
- **Script mode already does not substitute** (`zi_traders.py:286-295`: `price is None` → return).
- **`InformedLLMTrader`** (`baseagent/markets/cda/information.py:476-509`) overrides `_choose_price` with a duplicate
  of the context line plus `render_information`, and its own `request_value` call, also substituting (`:502-506`). A
  byte-identity test guards the duplicate (`tests/test_cda_information.py:295`).
- **`Exp1LLMTrader`** (`Projects/AgenticCapital/experiment1/sim/ac_sim02.py:317-343`) subclasses `LLMTrader`
  (`__slots__ = ()`) but **overrides `step`** and never calls `_choose_price`: it renders its own prompt, asks its
  `decide` seam, and returns on `None` (no substitution already). `Exp1LLMTraderU` (`:346-349`) likewise.
- **H4 tallies are ready.** Both models count `decided_by == "none"` into `no_decisions` via `tally_outcomes`
  (`augment/llm_choice.py:391-405`; `zi_traders.py:473-478`; `cda/model.py:443-449`). `fallback_rate` divides by
  `llm + fallback` only (`zi_traders.py:447-449`); `assert_llm_ran` raises on zero `llm` decisions (`:451-457`), which
  is right for a no-quote run in which every reply is unusable.

## 2. Goal and non-goals
Goal: an opt-in setting (a 1.2 minor-release addition under STABILITY, not a 1.1.x patch) under which prose `LLMTrader` and `InformedLLMTrader` post nothing on an unusable
reply, draw nothing from the trader's stream, and record `decided_by="none"` with the reason. Defaults unchanged.
Non-goals: the prose prompt's content (step 1.3); `Exp1LLMTrader` (unchanged, frozen); changing the default.

## 3. Design
- **Model keyword** `llm_on_unusable` on `ZIMarketModel.__init__` and `CDAMarketModel.__init__`, values the public
  constants `"default"` (`SUBSTITUTE`, default) or `"no_quote"` (`NO_QUOTE`); anything else raises `ValueError`.
  Validated without importing `augment` when it is the default (plain runs pay one comparison).
- **Trader slot** `on_unusable` on `LLMTrader` (`__slots__` gains it). The default `"default"` is set **in
  `LLMTrader.__init__`**, not only by the model, because tests build `LLMTrader` directly
  (`tests/test_cda_information.py:300`). Each model's `_make_trader` sets it only on the **prose `LLMTrader`** family it
  builds; `ScriptCDATrader` has no such slot and is never touched. Subclasses with `__slots__ = ()` inherit it.
- **`LLMTrader._choose_price`** passes `on_unusable=self.on_unusable`; returns `int | None`. **`step`**: `if price is
  None: return` before posting (mirrors the script branch). `decided_by`/`decide_reason` already set from the choice.
- **`InformedLLMTrader._choose_price`** passes `on_unusable=self.on_unusable` too. The context-line duplication stays (its
  guard test unchanged); a public context hook is still a follow-up.
- **Owner check on both entry points** (the `check_entry` pattern, `augment/script/decide.py:107-121`). Under
  `"no_quote"` the setting must reach the decision through `step` **and** `_choose_price`; a subclass overriding either
  (Exp1's `step`, or a hypothetical `_choose_price` that calls `request_value` without `on_unusable`) would substitute
  or ignore it silently. So:
  - `LLMTrader` declares `NO_QUOTE_ENTRY = ("step", "_choose_price")`;
  - `InformedLLMTrader` declares `NO_QUOTE_ENTRY = ("_choose_price",)` in its own body, explicitly owning its override;
  - the model, when `llm_on_unusable="no_quote"`, checks each LLM class: for every name in the union of declared
    entries, the class in the MRO that defines it must list that name in its **own** `NO_QUOTE_ENTRY`, and the name must
    not be in the instance `__dict__`. Otherwise `TypeError` naming the class and method.
  Result: `LLMTrader` and `InformedLLMTrader` pass; `Exp1LLMTrader` (`step` overridden, undeclared) and any subclass
  overriding `_choose_price` without declaring it are refused. A small shared helper may later serve both checks
  (hygiene follow-up), but `augment/script/decide.py` is not edited here.
- **Script mode**: unaffected (always no-quote). `"no_quote"` with `llm_prompt="script"` is accepted as redundant;
  `"default"` stays the documented prose-only meaning.
- Docs: both docstrings (the `CDAMarketModel` docstring lists every parameter; `zi_traders.py:36-40` "fails closed to
  the ZI random price" gains the opt-in sentence), `CHANGELOG.md` [Unreleased], `STABILITY.md` (since 1.2).

**Sequencing with P04.** Both plans edit `zi_traders.py` (`ZIMarketModel.__init__` signature and docstring) and
`cda/model.py` (`__init__`, `_make_trader`, docstring), plus `CHANGELOG.md` and `STABILITY.md`. Do them on **one
branch**: P07 first (smaller, K1, touches `LLMTrader`/`_make_trader`), then P04 (`run_period`, `_select_llm`,
`_period_harness`), as separate commits in one PR to `dev/main`. The branch starts **after P02a and P05 have merged as their own W0
PRs** (P05 does not ride along; without it both plans fail the lane guard locally). Landing P06 first is a soft
preference, not a gate. Both must land before P02 machinery merges (it takes Experiment 2's identity pins), because
`zi_traders.py` is in that closure; neither changes `quote_price` or `ZITrader._settle`, whose source the cards show.

**Behaviour notes.**
- *Valid replies*: both modes parse with the same strict parser (`_strict_int`, `augment/llm_choice.py:59`), so an
  in-range reply yields the same price. *Unusable replies*: the default mode draws one `randint` on the trader's own
  stream; `"no_quote"` draws nothing. After the first unusable reply the two modes' traders sit at different stream
  positions, so the modes are **not** common-random-number paired from that point; comparisons must not assume they are.
- *v15 recorder*: with a recorder (`kevin_cda` only), an LLM trader that declines is logged `opp … who="rule"`
  (`cda/model.py:405-407`), a pre-existing mislabel for every LLM decline. This plan's tests run without a recorder;
  the label is noted in CHANGELOG as known and left for a recorder fix (it touches the v15 stream format).
- *Quiet stop*: with an all-LLM population declining under `"no_quote"`, the book stays empty and the existing harness
  stop ends the period at tick `quiescence` (8). This is the case P04 cites for "the stop can fire"; tested here.

## 4. Steps
| step | agent | action | inputs | outputs | depends_on |
|---|---|---|---|---|---|
| 1 | orchestrator | failing tests: no-quote with `Garbage` backend (`tests/test_script_seams.py:87`) on `ZIMarketModel` and `CDAMarketModel` harness and kevin_cda (no recorder); `InformedLLMTrader`; owner check refusals; all-LLM quiet stop at tick 8 | §1 | tests | |
| 2 | orchestrator | slot, keyword, `_choose_price`/`step` in `zi_traders.py` | 1 | edit | 1 |
| 3 | orchestrator | keyword and owner check in both models; `InformedLLMTrader` (`NO_QUOTE_ENTRY`, `on_unusable`); P04 adds the key to `metadata()` | 2 | edits | 2 |
| 4 | orchestrator | docstrings, CHANGELOG, STABILITY | 3 | docs | 3 |
| 5 | @adversarial, @code-hygiene, @conflict-auditor | review | diff | findings | 4 |
| 6 | orchestrator | then P04 on the same branch; PR to `dev/main` | | PR | 5, P02a, P05 |
| C1 | @orchestrator | closing block (standard, every plan) (shared with P04: one block for the one P07+P04 PR): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | 6 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before the P07+P04 PR, log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |

## 5. Files touched
- edit `baseagent/markets/zi_traders.py` (`LLMTrader.__slots__`, `__init__`, `step`, `_choose_price`; `ZIMarketModel.__init__`, `_make_trader`; module docstring) — **also P04**
- edit `baseagent/markets/cda/model.py` (`__init__`, `_make_trader`, docstring) — **also P04**
- edit `baseagent/markets/cda/information.py` (`InformedLLMTrader`: `NO_QUOTE_ENTRY`, `_choose_price`)
- edit `CHANGELOG.md`, `STABILITY.md` — **also P04**
- create `tests/test_llm_no_quote.py`
- read `augment/llm_choice.py`, `augment/script/decide.py`, `Projects/AgenticCapital/experiment1/sim/ac_sim02.py` (must stay byte-unchanged),
  `tests/test_cda_information.py`, `tests/test_zi_traders_llm.py`, `tests/test_cda_llm.py`

## 6. Acceptance
- No-quote, unusable replies: the trader's `rng` state is identical before and after its decision (no draw); nothing is
  posted (`market.transactions` and book unchanged by that trader); `decided_by == "none"` with reason
  `"unparseable"`/`"empty"`/`"out_of_range"` (CONFORMITY 1.1); `no_decisions > 0`, `fallback_decisions == 0`, and
  `assert_llm_ran()` raises.
- No-quote, valid replies: same prices as the default mode (same `_strict_int` parse). A mixed-reply test shows the
  stream positions diverge after the first unusable reply (documents the CRN caveat).
- Owner check: refuses `Exp1LLMTrader`, and a test subclass overriding `_choose_price` without declaring it; accepts
  `LLMTrader`, `InformedLLMTrader`, and a subclass that overrides nothing.
- `LLMTrader(...)` built directly has `on_unusable == "default"`; `ScriptCDATrader` unaffected.
- All-LLM, `Garbage`, `"no_quote"`, harness: each period stops `quiet` at tick 8 (no trades).
- Defaults: `tests/test_zi_traders_llm.py`, `tests/test_cda_llm.py`, `tests/test_cda_information.py` (incl. `:295`),
  `tests/test_cda_model.py` golden, `tests/test_script_*.py` goldens pass unchanged.
- Experiment 1: `ac_sim02.py` byte-unchanged; `tests/test_ac_sim02.py` passes.
- `conformance.yml` fast subset green (the PR touches `baseagent/markets/**`).
- **Closing block (standard, every plan).** Shared with P04 (one P07+P04 PR).
  - `origin/dev/main` merged in last; the regenerated artifacts (`python -m augment.script check|docs`,
    `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer) are committed and clean;
  - the full suite passes with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17);
  - X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) passes for v20 and v22, run locally before
    the P07+P04 PR, with its log attached (it needs the pinned wheels; it is not a CI job);
  - once P09 has landed, `tests/test_public_site_exposure.py` is green, with role nouns, not personal names,
    in docstrings and CHANGELOG bullets;
  - merged with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the
    exact head;
  - every security-log merge is append-only: dev/main's exact bytes plus this branch's own rows, with 0 lines
    removed (checked);
  - @conflict-auditor has closed out, and @work-summarizer has updated the daily summary (Rule 10).

## 7. Governance
Rule 9 plan; PR to `dev/main`. A **1.2 minor** addition (new keyword, slot and class attribute, default unchanged;
STABILITY: a minor release only adds; not eligible for a 1.1.x patch). Experiment 1 freeze:
`ac_sim02.py` not edited; `zi_traders.py`, `cda/model.py`, `cda/information.py` are in its 0.2 identity list
(`tests/test_ac_sim02.py:333`), but Experiment 1 reproduces from its 0.2.x wheels (STABILITY), and its trader never calls
the changed method. D9: no record read. No paid calls (tests use `Garbage`/`ScriptedBackend`). No CI edit.

## 8. Decisions needed from Jim (and Kevin)
1. Keyword name and values. (a) `llm_on_unusable="default"|"no_quote"` (the public constants); (b) a boolean
   `llm_no_quote=False`; (c) a class attribute only, no model keyword. **Recommended: (a)**, one vocabulary with
   `request_value`.
2. Inert-setting guard. (a) owner check on `step` and `_choose_price` (`NO_QUOTE_ENTRY`); (b) warn; (c) document only.
   **Recommended: (a)**, fail-closed.
3. Default flip. CONFORMITY 1.1 proposed no-quote as the default "for new code" when the branch merged. Under
   STABILITY a default change is behaviour-breaking. (a) keep `"default"` through 1.x, flip at 2.0; (b) flip now.
   **Recommended: (a).**
4. Telemetry. Add `no_decision_rate()` beside `fallback_rate()`? **Recommended: yes, additive, one line each model.**

## 9. Risks
- The `InformedLLMTrader` duplication drifts if only one of the two `_choose_price`s is edited; the new test covers both.
- A downstream subclass overriding `_choose_price` keeps working at the default; under `"no_quote"` it is refused until
  it declares `NO_QUOTE_ENTRY`, a deliberate opt-in by its author.
- The v15 `who="rule"` label for LLM declines stays wrong until a recorder fix.
- Conflicts with P04 if done on separate branches.

## 10. Estimate
K1. Two to three hours with tests. **Metaplan v2 wave:** W1, on one branch with P04 (P07 first), after P02a and P05
have merged as separate PRs; soft after P06. In P10a#1.
- **Rule 9 passes:** 14 steps including the closing block C1–C8, so 13 passes of the remaining steps through @adversarial and 13 through @conflict-auditor (26 read-only reviews), one after each step but the last.
  (The closing block is shared with P04, so it is run once for the branch.)

## Changes after audit
| finding | fix |
|---|---|
| must 1: owner pattern on `step` and `_choose_price`; explicit `InformedLLMTrader` declaration; slot only on prose `LLMTrader` | §3 owner check (`NO_QUOTE_ENTRY`); `ScriptCDATrader` untouched; tests §6 |
| must 2: default in `__init__` (`tests/test_cda_information.py:300`) | §3 trader slot; test §6 |
| should 3: same prices for valid replies, CRN divergence after an unusable one | §3 behaviour notes; mixed-reply test |
| should 4: v15 recorder labels LLM decline `who="rule"` (`cda/model.py:407`) | tests run without recorder; noted in CHANGELOG and §9 |
| should 5: 1.2 minor, not 1.1.x | §2, §7 |
| P04 cross-ref: all-LLM decline fires the old stop at tick 8 | §3 behaviour notes; test §6 |

## Changes after metaplan audit
- Sequencing (§3, §4 step 6, §10): after P02a and P05, which merge as separate W0 PRs (no ride-along); soft after P06;
  metaplan v2 wave W1; must merge before P02 machinery; in P10a#1.
- §4, §6: the standard closing block (C1–C8), shared with P04; §10: Rule 9 pass count.
