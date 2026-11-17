# P04: ZI template correctness defects (quiet stop, lost late fill, LLM membership stream, stale comment)

*Status: v3, approved by Jim on 2026-11-16 with all recommended defaults (METAPLAN §9) · 2026-11-16 · item #4 of
script-harness-remaining-items-2026-11-16.md (EV 7) · owner group B (market template)*

## 1. Problem and evidence
Code on `dev/main` (worktree `agent-script-harness`). CONFORMITY_PLAN §3 items 1, 2, 5, 6; phase 1 steps 1.4, 1.6.
ABM audit: KF-06 (the ZI market's period rules; `Projects/ABMBestPracticesAudit/scripts/key_findings_source.py:139`),
catalogue entries E-SCH-05 and E-SCH-07 (`Projects/ABMBestPracticesAudit/data/error-catalogue.json`).

- **(a) The quiet stop never fires at the defaults.** `ZIMarketModel.run_period` stops only when `stale >= quiescence
  and best_bid is None and best_ask is None` (`baseagent/markets/zi_traders.py:480-483`). Active ZI traders post every
  tick and only a trade empties the book (`Market._execute`, `:116-121`), so with any ZI-C trader still active the book
  is never empty after a tradeless tick. Re-run here offline: seeds 0–2, periods 0–2 all ran 200 ticks with 16–20 traders
  active. The stop **can** fire: when every trader has settled, or when every active trader declines to quote (under
  P07's `"no_quote"` with an all-LLM population answering garbage, the old rule ends the period at tick 8). It is a
  rule that depends on who is active, not a dead line. `CDAMarketModel._period_harness` ports it step for step
  (`cda/model.py:313-336`).
- **(b) A late fill is wiped at reset.** A resting order's fill is booked only on its owner's next `step`
  (`zi_traders.py:210-214`). `run_period` resets `Market._fills` and each trader at its start (`:466-468`), so a fill
  made after its owner's last step is lost. **Deterministic reproduction (run here):** `m = ZIMarketModel(seed=0);
  m.run_period(max_ticks=3)` has 14 fills implying surplus 700, but `sum(a.surplus) == 684`; buyer aid 6 (value 140),
  filled at 124, is never booked (16 lost). At the defaults it is rare: across seeds 0–399 × 25 periods, 2 fills went
  unbooked (seed 101 period 16, seed 201 period 3), both sellers filled at cost, 0 surplus lost. It needs the
  `max_ticks` cap: a quiet stop needs `quiescence` tradeless ticks, during which every active trader steps and books.
- **(c) Fractional LLM membership draws on the main stream.** `_select_llm` calls `self.rng.random()`
  (`zi_traders.py:411-417`; `cda/model.py:235-242`) during construction, so for `0 < llm_agents < 1` the main stream,
  hence every later activation shuffle (`:472`), depends on the share. Shares 0/False and 1/True draw nothing.
  `ZIMarketModel._select_llm(None)` raises `TypeError` (`None == 0` is False, `float(None)` fails) while CDA's accepts
  `None` (`cda/model.py:238`); recorded, not changed. The harness membership already uses an off-sequence substream
  (`rng_substream(("harness", aid))`, `:426`).
- **(d) Stale comment.** `zi_traders.py:403-405` says `rng_substream` keys on `hash((seed, aid))`; it seeds
  `random.Random(f"{seed}\x00{key!r}")` (`baseagent/model.py:65-72`).
- **(e) Card note (document only).** The `zi.quote` card says `self._settle(p) runs for this trader … if it trades`
  (`baseagent/markets/script_seams.py:96`). Under the default rules that is false for a fill at the `max_ticks`
  boundary (defect b). Editing the note moves the card goldens and P02's pins, so this plan records it in the docstring
  and CHANGELOG and leaves the note to a card-version change.

**Other implementations of the harness stop.** `ports/{c,cpp,rust,julia,endojs}` mirror it (e.g.
`ports/c/zi_traders.c:211`, `ports/cpp/src/zi_traders.cpp:262`, `ports/endojs/models/zi_traders.mjs:183`), as does the
Wasm demo host `wasm/demo/model-hosts.mjs` (`zi`, `:538`; `cdaWorld`, `:784`). `experiments/harness/wasm_cda_draw_parity.py`
compares per-period prices, efficiency, stop reason and ticks with `CDAMarketModel` (`:15`, `:92-93`), and its
`rng_substream` does `int(key)` (`:71-72`), so it would crash on an `("llm", aid)` key. None is held to Python draw for
draw in the ZI model (`ports/README.md`, trace-schema rule 5). The v15 ports (`ports/*/cda_v15`) run `kevin_cda`,
untouched here.

## 2. Goal and non-goals
Goal: opt-in fixes, default outputs byte-identical, the rules declared in each trace. Non-goals: `kevin_cda` (v15; it
already books late fills, `cda/model.py:373-379`); the ports, the Wasm host and the parity script (unchanged at defaults);
Experiment 1; the card text.

## 3. Design
- **`period_rules`** (new keyword, `ZIMarketModel.__init__` and `CDAMarketModel.__init__`; default `None` = today's
  rules). `"booked"` turns on both:
  - *quiet stop by trades*: stop after `quiescence` tradeless ticks, whatever the book; the book expires with the period;
  - *end-of-period booking*: after the tick loop, book every active trader with `market.fill_for(a)`, and count
    `late_bookings`. In `CDAMarketModel` this goes through `strategies.settle(a, f)` (`cda/strategies.py:61-65`, the one
    place that reaches `_settle`), as `kevin_cda` does (`cda/model.py:379`), because under `institution="harness"` a
    non-ZI-C strategy builds a `CDATrader` (`:255-261`). `ZIMarketModel` (only `ZITrader`/`LLMTrader`, same module)
    calls its own `_settle`.
  `run_period(max_ticks, quiescence)` keeps its signature. `CDAMarketModel` refuses `period_rules` unless
  `institution="harness"`. Offline sketch (5 seeds × 25 periods, both rules): efficiency 0.9555 at `quiescence=8`
  (17 ticks a period) against 0.9582 at 200 ticks.
- **`llm_membership`** (new keyword, both models; default `"main"`). `"substream"` draws each trader's Bernoulli from
  `self.rng_substream(("llm", aid))`. No draw for shares 0/1. Membership is then nested across shares for one seed (the
  0.3 set is a subset of the 0.7 set), since each trader compares the same uniform with the share.
- **`metadata()`** (`cda/model.py:467-475`) adds `period_rules` and `llm_membership` (and P07's `llm_on_unusable`), so a
  trace declares the rules it ran under. `ZIMarketModel` gains the same three as attributes (it has no `metadata`).
- **Comment** at `zi_traders.py:403-405` rewritten to describe `baseagent/model.py:72`.
- Do not touch `quote_price`, `ZITrader._settle`, `ZITrader.step` or the card notes (`script_seams.py:63,88-99`).
- Docs: both docstrings (module docstring `cda/model.py:5-8`), `CHANGELOG.md` [Unreleased], `STABILITY.md` (additive
  keywords, since 1.2), and in `ports/README.md` the **parity tier**: `period_rules` and `llm_membership` are Python-only;
  the ports, the Wasm demo host and `wasm_cda_draw_parity.py` implement the default rules only.

## 4. Steps
| step | agent | action | inputs | outputs | depends_on |
|---|---|---|---|---|---|
| 1 | orchestrator | failing tests first (§6) | §1 | tests | |
| 2 | orchestrator | `period_rules` in `ZIMarketModel` | 1 | zi_traders.py | 1 |
| 3 | orchestrator | mirror in `_period_harness` via `strategies.settle`; refuse other institutions; `metadata()` | 2 | cda/model.py | 2 |
| 4 | orchestrator | `llm_membership` in both `_select_llm`s; fix comment | | both files | 1 |
| 5 | orchestrator | docstrings, CHANGELOG (incl. card-note caveat), STABILITY, ports/README parity tier | 2-4 | docs | 4 |
| 6 | @abm-methodology-expert, @agent-computation-expert | review stop rule, quiescence, parity tier (KF-06, E-SCH-05, E-SCH-07) | diff | findings | 5 |
| 7 | @code-hygiene, @adversarial, @conflict-auditor | review | diff | findings | 6 |
| 8 | orchestrator | PR to `dev/main` (one branch with P07, P07 first; opened only after P02a and P05 have merged as their own PRs) | | PR | 7, P02a, P05 |
| C1 | @orchestrator | closing block (standard, every plan) (shared with P07: one block for the one P07+P04 PR): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | 8 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before the PR, log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |

## 5. Files touched
- edit `baseagent/markets/zi_traders.py` (`__init__`, `_select_llm`, `run_period`, comment, docstring) — **also P07**
- edit `baseagent/markets/cda/model.py` (`__init__`, `_select_llm`, `_period_harness`, `metadata`, docstring) — **also P07**
- create `tests/test_zi_period_rules.py`
- edit `CHANGELOG.md`, `STABILITY.md`, `ports/README.md` — **CHANGELOG/STABILITY also P07**
- read `baseagent/model.py`, `baseagent/markets/cda/strategies.py`, `baseagent/markets/script_seams.py`,
  `tests/test_cda_model.py`, `ports/*/zi_traders.*`, `wasm/demo/model-hosts.mjs`, `experiments/harness/wasm_cda_draw_parity.py`

## 6. Acceptance
- `tests/test_cda_model.py::test_golden_harness_matches_zimarketmodel_byte_for_byte` passes unchanged.
- New golden, `ZIMarketModel(period_rules="booked")` vs `CDAMarketModel(..., institution="harness",
  period_rules="booked")`, seeds 0, 1, 7, 42, 2026, 25 periods: identical prices, **per-period surplus sums**, stop
  reasons, ticks and `late_bookings`. (The new stop changes how many shuffles a period draws, so periods after the first
  diverge from the default run; that is expected and not compared.)
- Repro: default `sum(surplus) == 684`; `"booked"` gives 700. A harness CDA run with a non-ZI-C strategy (e.g. ZIP)
  books late fills through `settle`.
- With `"booked"`, some period in seeds 0–2 stops on `quiet` before `max_ticks`.
- Membership zero-effect: `llm_membership="substream"` with `llm_agents=1e-12` (stub backend, so no trader is chosen) is
  byte-identical to the plain run (prices, surplus, ticks); with `"main"` it is not (the draws shift the stream). The
  0.3-vs-0.7 order comparison is weak (`RandomActivation` shuffles all agents whatever their class) and is kept only as
  a smoke check, with the nesting property (0.3 set ⊂ 0.7 set) tested directly.
- `metadata()` carries the three new keys; defaults recorded as `None`/`"main"`/`"default"`.
- Default fractional runs unchanged (`tests/test_cda_llm.py`, `tests/test_endowment_custody.py:330`);
  `tests/test_cda_v15_conformance.py`, `tests/test_script_seams.py` goldens, `tests/test_ac_sim02.py`,
  `tests/test_zi_traders*.py` pass; `conformance.yml` fast subset green.
- **Closing block (standard, every plan).** Shared with P07 (one P07+P04 PR).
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
Rule 9 plan; PR to `dev/main`. Additive 1.2 keywords (STABILITY). `zi_traders.py`, `cda/model.py` are in Experiment 1's
0.2 identity list (`tests/test_ac_sim02.py:333`); Experiment 1 runs from its 0.2.x wheels and `Exp1LLMTrader` uses
`kevin_cda` with `llm_agents=True`, so it sees no change. No CI edit; no paid calls; D9 (no records read).

## 8. Decisions needed from Jim (and Kevin)
1. Option shape. (a) `period_rules="booked"` for both rules; (b) a set `{"quiet_stop", "book_at_end"}`; (c) two
   booleans. **Recommended: (a).**
2. Quiet-stop rule. (a) `quiescence` tradeless ticks; (b) also no improving quote; (c) booking only. **Recommended: (a)**,
   `quiescence` 8, efficiency cost in the docstring.
3. Ports and Wasm host. (a) Python-only, parity tier documented; (b) mirror now. **Recommended: (a).**
4. `"booked"`/`"substream"` as 2.0 defaults? **Recommended: 2.0 candidate only.**
5. Make `ZIMarketModel._select_llm(None)` behave like CDA's? **Recommended: a separate fix in 1.2.0 (main is 1.2.0.dev0; the latest release is 1.1.0),
   not here.**

## 9. Risks
- The new stop lowers efficiency slightly; reports must say which rule ran (now in `metadata`).
- P02 pins `zi_traders.py` in Experiment 2's closure: land P04 first, or re-pin.
- Merge conflicts with P07 (same files): one branch.

## 10. Estimate
K2 (half a day to a day with the stronger golden). **Metaplan v2 wave:** W1, on one branch with P07 (P07 first). The
branch starts after **P02a and P05 have merged as their own PRs** (P05 does not ride along); it is soft-sequenced after
P06 (parallel is allowed, but landing P06 first lets this PR exercise the new CI cell). P02 machinery merges after this
branch; P09 follows in W2; P07+P04 is in P10a#1.
- **Rule 9 passes:** 16 steps including the closing block C1–C8, so 15 passes of the remaining steps through @adversarial and 15 through @conflict-auditor (30 read-only reviews), one after each step but the last.
  (The closing block is shared with P07, so it is run once for the branch.)

## Changes after audit
| finding | fix |
|---|---|
| A1 late fills of a `CDATrader` under harness | booking via `strategies.settle` (§3; test §6) |
| A2 rules not declared in traces | `metadata()` keys (§3, §6) |
| A3 "cannot fire" too strong | defect (a) reworded; all-LLM decline case; P07 test; KF-06, E-SCH-05, E-SCH-07 cited |
| A4 membership test weak | `1e-12` zero-effect test; 0.3/0.7 kept as smoke; nesting tested |
| A5 shares 0/1, `None`, nesting | §1(c), §3, decision 5 |
| A6 Wasm host and parity script | named in §1 and the parity tier |
| A7 golden too thin | surplus sums, stop, `late_bookings`; divergence noted |
| A8 card note false at the cap | defect (e), documented only |
| parity tier | stated in `ports/README.md` (§3) |

## Changes after metaplan audit
- Decision 5: "1.2.x fix" replaced by "a separate fix in 1.2.0 (main is 1.2.0.dev0; the latest release is 1.1.0)".
- Sequencing (§4 step 8, §10): after P02a and P05, which merge as separate PRs (no ride-along); parallel with P06 kept
  as a soft preference only; metaplan v2 wave W1; in P10a#1.
- §4, §6: the standard closing block (C1–C8), shared with P07; §10: Rule 9 pass count.
