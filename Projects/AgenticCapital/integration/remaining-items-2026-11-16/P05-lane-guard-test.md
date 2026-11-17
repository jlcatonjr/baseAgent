# P05: Retire the analytics lane guard test

*Status: v3, approved by Jim on 2026-11-16 with all recommended defaults (METAPLAN §9) · 2026-11-16 · item #5 of script-harness-remaining-items-2026-11-16.md (EV 6) · owner group C (tests)*

## 1. Problem and evidence
`tests/test_analytics_market.py:171-180`, `test_the_market_model_module_is_unchanged_by_this_lane`, runs
`git merge-base HEAD origin/main` and asserts `git diff --name-only <base> -- baseagent/markets/` is empty. It skips when
`origin/main` is missing (`:175-176`).

- **Fails locally now.** Run here on the worktree (dev/main): `1 failed`. `dev/main` differs from `origin/main` in
  `baseagent/markets/{cda/model.py, cda/script_trader.py, script_seams.py, zi_traders.py}` (PR #367). Any branch
  touching the market (P04, P07) fails it too.
- **Skips in CI.** The `pytest` job checks out with the default depth 1 and no `origin/main`
  (`.github/workflows/tests.yml:42-46`; only `dags` and `pinned-guard` use `fetch-depth: 0`, `:94,113`), so the guard
  never ran where it could block a merge. It only produces local red.
- **Origin.** `git log -S` finds one commit: `6b83f95d` (2026-10-30), "feat(analytics): lane L-E, market view (P6) and
  CDA measure dictionary (P8)", whose message says "baseagent/markets/** is not edited".
- **The rule it enforced.** `tmp/by-week/2026-W44/analytics-v2/METAPLAN.md:76-78`, "Rules for every lane": "No harness
  identity file, CDA model module, Experiment 1 file or alignment-branch file is edited." It was a rule for the six W1
  lane branches (`lane/analytics-v2-LA..LF`, worktrees `av2-L*`), each cut from the W0 commit, so that their merge (W2)
  could not collide with the market work.
- **The lane is closed.** `METAPLAN.steps.csv`: W1, W2 (merge of L-B, L-C, L-F, L-E, L-D, L-A), UX1, UX2, W3 `done`;
  W4 (report to Jim) `in_progress`. `6b83f95d` and `lane/analytics-v2-LE` are ancestors of `origin/main`. No lane branch
  will take new commits. Lane L-E's own branch would now pass trivially (it is merged).
- The intent worth keeping, "analytics reads the market through its public API", is not what the test checks (it checks
  file diffs), and is only partly true: `models/analytics_specs.py:188` imports `GRID_LOW`, `INITIAL_WEALTH`,
  `QUIESCENCE`, `TURNS` from `baseagent.markets.cda.v15`, and `:223` imports `CDATrace`; none is in STABILITY's public
  list for `v15` or `cda.model`.

A sibling pattern stays and is not in scope: `tests/test_failure_labels.py:339-383` (merge-base with `main`, guarding
Experiment 1's analysis identity), which is a standing identity rule, not a lane rule.

## 2. Goal and non-goals
Goal: the suite is green locally on `dev/main` and on market branches, without losing a live guarantee. Non-goals:
changing the analytics code, its imports or the STABILITY list; the `test_failure_labels` guards.

## 3. Design
Options considered:

| option | what | for | against |
|---|---|---|---|
| A. Retire | delete the test and the `import subprocess` it alone uses (line 14) | the rule was per-lane and the lane is merged; zero maintenance | loses a check that never ran in CI anyway |
| B. Rescope to lane branches | run only when `git rev-parse --abbrev-ref HEAD` matches `lane/analytics-*` | keeps it for a future lane | lanes are cut per metaplan; a future metaplan would write its own guard; branch-name tests are brittle in detached CI checkouts |
| C. Explicit marker | `@pytest.mark.lane_guard`, deselected in `pytest.ini` `addopts`, run on request | keeps the code | a test nobody runs; pytest.ini edits touch every run |
| D. Replace with a content check | assert `models/analytics_specs.py` imports from `baseagent.markets` only an allowlist of names | checks the real intent, works in shallow CI | today it would allowlist 4 non-public `v15` constants and `CDATrace`; that is a STABILITY question, not this item's |

**Recommended: A (confirmed by both audits)**, with a one-line note in the test module docstring's history (or the commit message) naming the
retired guard, `6b83f95d` and METAPLAN rule 2, so the decision is traceable. D is offered as a follow-up only if Jim
wants the public-API rule enforced, after deciding whether those five names become public. Its scope would also have
to say whether the test file itself counts: `tests/test_analytics_market.py:28` imports `baseagent.markets.cda.v15.WORLDS`.
The audit listed `WORLDS` as non-public; it is in fact on STABILITY's public list (`STABILITY.md:70`, "`run`,
`canonical_sha`, `recorded_sha`, `resolve_arm`, `WORLDS`, `ARMS`"), so it needs no allowlist entry, unlike the four
`v15` constants and `CDATrace`.

## 4. Steps
| step | agent | action | inputs | outputs | depends_on |
|---|---|---|---|---|---|
| 1 | orchestrator | confirm no other test imports or names the guard (`grep -rn unchanged_by_this_lane`) | tests/ | note | |
| 2 | orchestrator | delete lines 171-180 and `import subprocess` (line 14; used only by the guard) | step 1 | edited test file | 1 |
| 3 | orchestrator | mark the W44 metaplan lane rule as retired (one line in a W47 record, not editing W44's plan) | | `tmp/by-week/2026-W47/` note | 2 |
| 4 | @code-hygiene, @conflict-auditor | review | diff | findings | 3 |
| 5 | orchestrator | PR to `dev/main`: its **own W0 PR**, merged before the P07+P04 branch opens (no ride-along) | | PR | 4 |
| C1 | @orchestrator | closing block (standard, every plan): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | 5 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before the PR, log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |

## 5. Files touched
- edit `tests/test_analytics_market.py` (lines 14 and 171-180)
- read `tmp/by-week/2026-W44/analytics-v2/METAPLAN.md`, `METAPLAN.steps.csv`, `.github/workflows/tests.yml`,
  `models/analytics_specs.py`
- create (record only) a line in the W47 plan/steps for this item

No overlap with P04, P06 or P07 files.

## 6. Acceptance
- `pytest tests/test_analytics_*.py` passes locally on `dev/main` and on a branch with a `baseagent/markets` edit.
- CI `pytest` job (3.11, 3.12) green; its **skip count** drops by exactly one (the guard always skipped there, so the
  pass count is unchanged). Locally the failure count drops by one.
- `grep -rn unchanged_by_this_lane` returns nothing outside git history.
- It merged as its own PR in W0, before the P07+P04 PR was opened.
- **Closing block (standard, every plan).**
  - `origin/dev/main` merged in last; the regenerated artifacts (`python -m augment.script check|docs`,
    `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer) are committed and clean;
  - the full suite passes with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17);
  - X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) passes for v20 and v22, run locally before
    the PR, with its log attached (it needs the pinned wheels; it is not a CI job);
  - once P09 has landed, `tests/test_public_site_exposure.py` is green, with role nouns, not personal names,
    in docstrings and CHANGELOG bullets;
  - merged with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the
    exact head;
  - every security-log merge is append-only: dev/main's exact bytes plus this branch's own rows, with 0 lines
    removed (checked);
  - @conflict-auditor has closed out, and @work-summarizer has updated the daily summary (Rule 10).

## 7. Governance
Rule 9 plan. Deleting a test is a small destructive change: record it in the PR and have `@security` note it as a
non-security test removal (C-5 asks for clearance before destructive actions; this is a one-function deletion in a
reviewed PR). No CI or workflow edit; D9 untouched; nothing in Experiment 1's identity.

## 8. Decisions needed from Jim (and Kevin)
1. Retire, rescope, mark or replace? Options A–D above. **Recommended: A (retire).**
2. If D later: should `GRID_LOW`, `INITIAL_WEALTH`, `QUIESCENCE`, `TURNS` (`v15`) and `CDATrace` become public in
   STABILITY, or should `analytics_specs.py` stop importing them? **Recommended: defer; not needed for A.**

## 9. Risks
- A later analytics metaplan reuses lanes and forgets to write its own guard. Mitigation: the W47 record names the
  pattern and says each metaplan writes a lane-scoped guard if it wants one.
- Low otherwise: the test never ran in CI.

## 10. Estimate
K1. Under an hour. **Metaplan v2 wave:** W0, its own PR, landing before P07+P04 (which otherwise fail the guard
locally); it does not ride along with them. In P10a#1.
- **Rule 9 passes:** 13 steps including the closing block C1–C8, so 12 passes of the remaining steps through @adversarial and 12 through @conflict-auditor (24 read-only reviews), one after each step but the last.


## Changes after audit
| finding | fix |
|---|---|
| retire (option A) confirmed | §3 recommendation marked confirmed |
| acceptance measured the wrong count | §6: CI skip count drops by one; pass count unchanged; local failure count drops by one |
| option D must account for the test file's own `v15.WORLDS` import (line 28) | noted in §3; checked: `WORLDS` is public (`STABILITY.md:70`), so only the four constants and `CDATrace` need a decision |

## Changes after metaplan audit
- Sequencing: P05 lands as its own W0 PR before P07+P04; the ride-along option removed (§4 step 5, §6, §10).
- §4, §6: the standard closing block (C1–C8); §10: Rule 9 pass count.
