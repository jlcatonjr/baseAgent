# P1 — Merge Kevin's three branches

- **Parent:** `00-metaplan.md` · **Branch:** `ac-p1-merge` · **Status:** MERGED to `main` 2026-09-29 (plan REVISED v3 (second `@conflict-auditor` pass applied)) (after `@adversarial`,
  `@conflict-auditor` and `@security`, 2026-09-29)
- **Operator decision (2026-09-29):** merge as-is, results included.

## Scope

| Branch | Head | Adds |
|---|---|---|
| `origin/agentic-capital-prior-art-struski` | 27a2631 | Struski review + ZI-C recompute script (2 files) |
| `origin/agentic-capital-vernon-smith-replication` | 460532b | Vernon Smith program note (1 file) |
| `origin/agentic-capital-experiment1-spec` | 84042e9 | Experiment 1 (223 files, ~18 MB, 16.6 MB results) |

All three add files only under `Projects/AgenticCapital/`.

## Steps

1. **Security (done for tips and results):** `@security` CONDITIONAL PASS on the branch tips; condition met —
   133 compressed result files decompressed and scanned, 0 hits; recorded in the security log.
   **Done at close-out (2026-09-29):** full-history scan of every added line on each branch (each is a single
   commit by Kevin): 0 credentials, home paths or email addresses. The original step: scan `git log -p origin/main..<branch>` of each branch (a `--no-ff` merge keeps
   every commit, including anything added and later deleted). These branches are already on origin; a finding
   means rotation and a `@security`-cleared remedy, not only declining the merge.
2. **`@code-hygiene`** on the incoming code, advisory: findings are offered to Kevin in P6; nothing is edited.
3. **Repository settings, so the merge cannot break the suite:**
   - `pytest.ini`: add `testpaths = tests` (not managed by `researchteam update`). Otherwise a root `pytest` would
     collect Kevin's tests, which import `ac_sim` and fail its import-time pin check.
   - `Projects/AgenticCapital/.gitignore` (new): `experiment1/baseAgent/`, so a local nested harness clone is never
     committed. The root `.gitignore` is managed and overwritten on sync, so it is not used.
4. **Merge** each branch `--no-ff` into `ac-p1-merge`, oldest first (Struski, Vernon Smith, Experiment 1),
   preserving Kevin's commits and authorship.
5. **Checks:** only `Projects/AgenticCapital/**`, `pytest.ini` and the security log differ from `main`; root
   `pytest` has **no new failures** versus `main`. (`main` already has 18 failing tests — `test_serve` ×9,
   `test_gateway` ×3, `test_llm_choice` ×3, `test_composition_e2e`, `test_no_closed_residual`,
   `test_schelling_llm` — identical on a clean `origin/main`; reported, not fixed here.) **Result:** no new
   failures; Kevin's tests not collected; Kevin's own suite 103/103 at the pinned harness.
6. **Run Kevin's tests as their README prescribes:** `git archive` the merged `experiment1/` into a scratch
   directory outside any repository, add a git worktree of this repository at `7cc1600` as `./baseAgent` inside it
   (Kevin's check needs a git HEAD starting with `7cc1600` and clean pinned files), run their three test files
   (103 tests; scipy required), then `git worktree remove` and `prune`.
7. Merge to `main`; `@conflict-auditor` checkpoint.
