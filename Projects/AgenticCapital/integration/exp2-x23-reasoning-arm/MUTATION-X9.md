# X9 mutation check (the Experiment 2 card screen)

`experiments/exp2/card_screen.py`, with the review fixes of 25 November 2026 (@security CONDITIONAL PASS, the ABM methodology review, code hygiene), on branch `feat/exp2-x9-reliability-screen-2026-11-25` over `91d4014c`. These definitions and this log are committed in the same commit as the code they test.

Definitions: `x9-mutants.py` (id, file, the edits as original and mutated text, tests). Each mutant was applied in place to the worktree (every original text occurs exactly once), `tests/test_exp2_card_screen.py` was run with Python 3.12.7, and the file was restored. `BASE-noop` changes only a comment and must survive. It shows that the tests are stable, so every failure below comes from its mutant.

@security condition 2 names the first four (S01–S04); each is killed.

| mutant | what it does | result | pytest |
|---|---|---|---|
| BASE-noop | a comment | SURVIVED | 29 passed |
| S01-require-frozen-removed | `require_frozen` refuses nothing | KILLED | 2 failed, 27 passed |
| S02-approval-after-key | `main` passes a no-op approval check; the real one runs in `run_live`, after the key is read | KILLED | 8 failed, 21 passed |
| S03-ceiling-not-in-plan | `SCREEN_CAP_CEILING_USD` dropped from the plan body | KILLED | 1 failed, 28 passed |
| S04-item-x10 | `ITEM = "X10"` | KILLED | 1 failed, 28 passed |
| K01-frozen-pins-not-checked | after the freeze, computed pins instead of `require_pin` | KILLED | 3 failed, 26 passed |
| K02-missing-pin-allowed | a cell without a pin passes | KILLED | 1 failed, 28 passed |
| K03-frozen-flag-ignored | `script.pins` never read | KILLED | 4 failed, 25 passed |
| K04-plan-never-frozen | the plan always records `pins_frozen: false` | KILLED | 8 failed, 21 passed |
| K05-freeze-not-in-check-approval | no freeze check before the approval | KILLED | 1 failed, 28 passed |
| K06-freeze-not-in-run-live | no freeze check in `run_live` | KILLED | 1 failed, 28 passed |
| K07-run-live-ignores-pin-drift | `run_live` accepts pins other than the plan's | KILLED | 1 failed, 28 passed |
| K08-run-live-ignores-unfrozen | `run_live` accepts an unfrozen configuration | KILLED | 1 failed, 28 passed |
| U01-breach-check-off | no reasoning-breach check | KILLED | 2 failed, 27 passed |
| U02-invalid-ignored | no invalid-response check | KILLED | 1 failed, 28 passed |
| U03-always-usable | every reply that reaches the card is usable | KILLED | 2 failed, 27 passed |
| U04-breach-before-invalid | the breach checked before the invalid response (not the decider's order) | KILLED | 1 failed, 28 passed |
| U05-breach-counted-unusable | a breached reply counted as reaching the card and unusable | KILLED | 2 failed, 27 passed |
| U06-contract-not-wired | `run_live` classifies every cell as `explicit-effort` | KILLED | 1 failed, 28 passed |
| U07-non-string-not-empty | a reply that is not a string is not made '' | KILLED | 1 failed, 28 passed |
| U08-rate-over-all-replies | `usable_rate` over all replies, not those that reach the card | KILLED | 2 failed, 27 passed |
| U09-breach-ignored-counts-invalid | `usable_if_breach_ignored` includes invalid-usage replies | KILLED | 1 failed, 28 passed |
| I01-cp-one-sided-as-two | the 95% interval built from one-sided 95% bounds | KILLED | 1 failed, 28 passed |
| I02-x26-upper-two-sided | the X26 upper bound at 97.5% | KILLED | 1 failed, 28 passed |
| I03-rows-untagged | rows without `source: "X9 screen"` | KILLED | 1 failed, 28 passed |
| G01-approval-ceiling | the approval's cap unbounded | KILLED | 1 failed, 28 passed |
| G02-never-live | `--live` ignored | KILLED | 3 failed, 26 passed |
| G03-dry-run-cap | the plan's worst case unbounded | KILLED | 1 failed, 28 passed |
| G04-budget-uncapped | the ledger budget unbounded | KILLED | 1 failed, 28 passed |
| G05-resume-off | a rerun repeats recorded calls | KILLED | 1 failed, 28 passed |
| G06-card-check-off | a card that differs from the plan is sent | KILLED | 1 failed, 28 passed |
| H01-module-not-hashed | this module left out of `gate_sources` | KILLED | 1 failed, 28 passed |
| H02-driver-not-hashed | `ac_sim_exp2.py` left out of `gate_sources` | KILLED | 1 failed, 28 passed |
| P01-disjoint-check-off | a panel card equal to a run card passes | KILLED | 1 failed, 28 passed |
| P02-vacuity-guard-off | an empty run-card set passes | KILLED | 1 failed, 28 passed |
| P03-residue-rule-off | buyers may sit on 5 mod 7 | SURVIVED (equivalent) | 29 passed |
| P04-no-edge-states | no edge buyers | KILLED | 1 failed, 28 passed |
| P05-run-cards-ignore-tools | run cards rendered with the opposite `llm.tools` | KILLED | 7 failed, 2 passed, 20 errors |
| P06-run-cards-wrong-facts | run cards rendered with another period length | KILLED | 1 failed, 28 passed |

37 of 38 killed. P03 is equivalent under this configuration: every number in the band 10..110 that is 5 mod 7 is one of the symmetric world's buyer values, which the panel already excludes, so the residue rule removes nothing more. It is kept for a world whose values are not all on one residue.

The earlier rounds (25 November, before the review): 20 of 20 killed on `c4beb66d`, then 26 of 26 on `91d4014c` (the six freeze mutants added); the definitions above replace them, because the code they targeted changed.
