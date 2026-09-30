# K10: Kevin's reply (repro inputs) and the remaining development

- **Parent:** `00-metaplan.md` · **Date:** 2026-09-30 · **Status:** IN PROGRESS. Steps 1–6 done (merge
  `679203d`; regression tests `363bb38`; temperature evaluation; refactor `1992027`; t0 check `53549ad` +
  `2df4b73`; P0 §F). Step 7 in progress: the post-merge code-review fixes (B1 `curl -q`, B2 an independent sha256
  pin of the `allowed_exceptions` policy, N1–N6) are underway. Step 8 pending
- **Source:** Kevin's branch `agentic-capital-experiment1-repro-inputs` (`81e58b9`, based on `main` `402f426`):
  the round-6/7 reproduction inputs (memo K8a §7 item 3), plus removal of the `git checkout` from
  `test_ac_sim.py` (seam map, risk 3). The branch carries no written approve/edit of the provisional decisions
  or of K-a..K-e; Jim is asked whether a separate reply exists. Also Jim's request (2026-09-30): evaluate the
  core-cell temperature of 1.0.

## Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | orchestrator + `@security` | Intake `81e58b9`: path scope (only `experiment1/`), secrets scan, execution-risk review. `redteam/round6_repro/repro.py` `f8_cached_harness_check` edits a harness file and runs `git checkout`, so it is **never run** here. Merge `--no-ff` as sent; Kevin's 136 tests keyless and offline in a nested-clone worktree | merge commit, log row | Kevin's push |
| 2 | primary-producer | Regression tests built from Kevin's **verbatim** backend witnesses (round 6: `f6_jev_request`, `f7_shallow_profile`, `n2_key_echo`; round 7: `r73_nan_price`, `r78_key_in_dict_key`, `n73_invalid_raw_usage`), at the backend level. **New source fix:** `ChatBackend.check_profile` must validate `reasoning` values (effort enum, `max_tokens` positive int, `exclude`/`enabled` bool). It accepts `effort: "NOT_AN_EFFORT"` / `max_tokens: -1` today, which Kevin closed only at their boundary (`f7`, v10 output) | `tests/test_openrouter_kevin_repros.py`, `openrouter.py` | 1 |
| 3 | Research Analyst + orchestrator | Evaluate the core-cell temperature of 1.0 (Jim: "that seems strange"): its rationale in Kevin's spec, what it means for the comparison with ZI and Jev, the literature on sampling temperature in LLM economic agents, and the alternatives | `K10-temperature-evaluation.md` | — |
| 4 | primary-producer | Code-hygiene follow-ups: split the manifest checker into `augment/backends/uniformity_manifest.py`; move the project policy tables out of `augment/` into the manifest-side configuration; a shared live-spend helper for the two preflights; a lazy `readKey()` in `openrouter_backend.mjs` (P6 follow-up; it caused a `.env` read at import) | code + tests | — |
| 5 | orchestrator + `@security` | K2 step 10: a live check of haiku's t0 variant (temperature 0 alone on Bedrock). Done: wrapper `53549ad`, evidence `2df4b73`, PASS, 4 calls, $0.003037 | `experiments/harness/evidence/k10_haiku_t0_2026-09-30.strings.md` + `.json.gz`, log row | 2, 4 |
| 6 | primary-producer | K6 step 1: the P0 packet addendum (§F, eight rows: Kevin's five answers to open packet rows, plus three already-decided items, K6-D2, D1, D6; R1–R20 pointer) | `../P0-decisions-packet.md` | — |
| 7 | `@adversarial`, `@conflict-auditor` | Post-merge reviews of the merged K1–K9 work (they were deferred when Jim directed the merge) and of this plan's changes | findings | 2–6 |
| 8 | orchestrator | Commit, merge and push per Jim's standing direction; daily summary addendum | push | 7 |

**Blocked (unchanged):** K9 step 3 (the production move) waits on Kevin's approval of K-a..K-e, and K5 (the
`harness-a12-v2` tag) waits on K9.

## Do-not-run note: Kevin's red-team reproduction scripts (`@security`, 2026-09-30)

`Projects/AgenticCapital/experiment1/redteam/round6_repro/repro.py` and `round7_repro/repro.py` are merged as
sent. They run their witnesses at module top level, with no `__main__` guard, and write to whatever path is
given in `argv[1]`.
- **Running either one requires its own `@security` clearance.**
- The round-6 witness `f8_cached_harness_check` appends to `baseAgent/augment/backends/openrouter.py` and then
  runs `git checkout` on it. That discards any uncommitted edits to that file (S-4).
- Nothing imports or collects them: no import, runpy or importlib reference exists; they are not named
  `test_*`; and the root `pytest.ini` has `testpaths = tests`.
- Our regression tests use their inputs verbatim (step 2) without executing them.
