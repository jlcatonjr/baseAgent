# Branch audit — 4 October 2026

- **For:** Jim, and any session that cleans up branches. **Machine:** the operator's Linux workstation. **Main at:** `0fa444f`.
- **Table:** [`branch-audit-2026-10-04.csv`](branch-audit-2026-10-04.csv). It has one row per ref and carries the
  full rationale for each row. It is rendered in §4.
- **Plan:** `tmp/by-week/2026-W40/branch-audit.{plan.md,steps.csv}` (gitignored).
- **Read-only.** Nothing was deleted, pushed or merged. Every deletion below is a recommendation. Under C-5, a bulk
  or remote deletion needs a recorded `@security` clearance before it runs.

## 1. Findings in brief

- **Main is level.** Local `main` matches `origin/main` (0 ahead, 0 behind). There is nothing to push.
- **No work is stranded on a branch.** 66 of the 67 refs have their tips inside main: every commit on them is
  already in main.
- **The one exception is `chore/agentteams-autosync`.** It holds one unmerged bot commit, which is open PR #9. It
  needs reconciling, not deleting (§3.1).
- **No branch needs to be pushed and merged.** No local branch is ahead of its upstream or of main.
- **The cleanup is mainly deletion.**
  - **Delete now:** 50 refs (8 local and 42 remote), all fully merged and owned by Jim.
  - **Delete after a step:** 2 refs. One needs a worktree prune, the other a release tag.
  - **Delete after Kevin agrees:** Kevin's 11 merged branches.
  - **Keep for now:** 2 refs. One is the autosync branch; the other, `ac-harness-a12-v3`, stays until its tag is cut.
  - **Keep:** `main` and `origin/main`.
- **Three non-branch items:**
  - a superseded stash;
  - a stale worktree record;
  - an untracked `references/research-cache/` (§5).

| Recommended action | Local | Remote | Total |
|---|---:|---:|---:|
| Keep (`main`) | 1 | 1 | 2 |
| Keep; reconcile (`chore/agentteams-autosync`, PR #9) | 0 | 1 | 1 |
| Keep until tagged, then delete (`ac-harness-a12-v3`) | 0 | 1 | 1 |
| Delete after Kevin agrees | 0 | 11 | 11 |
| Prune worktree, then delete (`agentteams/rc8-update`) | 1 | 0 | 1 |
| Tag, then delete (`release/report18-2026-10-02`) | 0 | 1 | 1 |
| Delete | 8 | 42 | 50 |
| **All refs** | **10** | **57** | **67** |

## 2. Method

1. **Refresh.** Ran `git fetch --all --prune`. `origin/HEAD` is excluded.
2. **Compare each ref with `origin/main`:**
   - commits ahead and behind (`rev-list --left-right --count`);
   - whether the tip is an ancestor of main (`merge-base --is-ancestor`);
   - unique patches (`git cherry`), which also catches work that was cherry-picked or rebased onto main;
   - the tip SHA, the tip's author, and the date of the last commit.
3. **Find citations.** Searched tracked files on main for each branch name, excluding `workSummaries/`.
4. **Check the surroundings:** open PRs (`gh pr list`), the autosync workflow, the stash, and worktrees.

## 3. Findings by group

### 3.1 `chore/agentteams-autosync`: keep, and reconcile PR #9

This is the only ref with work that isn't on main.
- **The commit:** one commit, `200ef03` (28 September), on the open PR #9. It is 405 commits behind main.
- **What it changes:** it refreshes the threat-intelligence snapshot in `security.agent.md` and
  `security-vulnerability-watch.json`, regenerates `build-log.json` and `memory-index.vcache`, and moves
  `.github/agentteams-autosync-ref` from `f3a8b8c` (2 September, the last sync merged into main) to `3c06a93`.

**Why not delete it.** `.github/workflows/agentteams-sync.yml` maintains this branch as an evergreen PR branch
(`delete-branch: false`). It also reads it as the SHA-gate baseline while a PR is open.

**Why not merge it as it stands.**
- **It conflicts.** The commit is built on `63d038f` (27 September). Since then main has changed one of its five
  files, `memory-index.vcache` (in `528a927`), and `git merge-tree` reports a conflict in that file.
- **Its intel is old.** The threat-intelligence snapshot dates from 28 September, 06:37Z, a week ago. Merging it
  wouldn't make the intel current.
- The other four files haven't changed on main since `63d038f`. "405 commits behind" reflects other work landing
  on main, not stale framework files.

**Reconcile instead.** Re-run the workflow with `force=true`, or let the Monday 06:00 UTC run on 5 October do it.
Then review the refreshed PR #9 and merge it. A local `researchteam update` does the same job.

Recent runs of the workflow have failed often. Three of the last five failed: a manual dispatch on 2 Sep and the
scheduled runs on 7 Sep and 21 Sep. There were also three earlier failed dispatches between 31 Aug and 2 Sep.
Check the next run's log.

A stale intel snapshot is also what blocks `agentteams --adopt-orphans --overwrite` (see `CLAUDE.md`), so this
reconciliation unblocks that operator step too.

### 3.2 `ac-harness-a12-v3`: keep until the tag is cut

It is fully merged (0 ahead), but it is the live AgenticCapital working branch.
- Nine tracked files on main name it. They include the re-pin document, the approval request, the 3 October
  letter, reports #19 and #20, the security log, and three `experiments/battery/*.mjs` files.
- The `harness-a12-v3` tag is held until Kevin's objection window closes (end of Tuesday 6 October) and Jim
  approves. The tag goes on the commit that finalises the re-pin document.

Delete the branch once the tag is pushed, but fix the links first.
- The 3 October letter (line 33) and the approval request (line 16) link to
  `github.com/jlcatonjr/baseAgent/tree/ac-harness-a12-v3`, and the letter has already gone to Kevin.
- Deleting the branch breaks those links. Point them at the `harness-a12-v3` tag before or when the branch goes.

### 3.3 Kevin's 11 branches: delete only with Kevin's agreement

These are the `agentic-capital-*` branches; Kevin authored every tip.
- **Merged:** all are fully merged, with 0 unique patches. The oldest is `agentic-capital-wave5` (4 September). The
  newest are dated 2 October: `…-spec-v3-0`, `…-repin-v12` and `…-roster-proposal`.
- **Cited:** all 11 are named in tracked files on main: AgenticCapital plans, reports #18 and #19,
  `references/security-decisions.log.csv`, and one test docstring (`tests/test_openrouter_kevin_repros.py`).
  - Deleting a branch loses no commits, but it does leave those names unresolvable.
  - The tip SHAs in the CSV keep the references traceable.
- **Why ask first:** Kevin pushes these branches himself, and he may still be working from one. Ask him, or let
  him delete them. One line in the next email is enough.

### 3.4 Two deletions with a step first

- **`agentteams/rc8-update` (local).** Another session's scratchpad worktree under `/tmp/…/fleet-wt/baseAgent` still
  has it checked out. That directory is gone, so git marks the worktree "prunable". Run `git worktree prune`; until
  then `git branch -d` refuses.
- **`release/report18-2026-10-02` (remote).** Before deleting it, tag its tip (`6072cf1`), for example as
  `report18-release`. That keeps a named pointer to the release commit.
  - The name follows the repo's nine existing annotated tags (for example `harness-a12-v1`, `harness-a12-v2` and
    `ac-k12-test-pin`).
  - Pushing the tag is an outward-facing step, so it goes under the same `@security` clearance as the deletions.

### 3.5 The other 50: delete

- **Remote (42):** all owned by Jim, all fully merged, with 0 unique patches.
  - They date from 3 September (`research/agentic-harness-comparison`) to 4 October
    (`docs/kevin-combined-2026-10-04`).
  - They include the six superseded `docs/kevin-message-*` drafts and 25 branches dated 5–25 September (23 of them
    `feat/`, `fix/`, `feature/`, `refactor/` or `research/`). The rest are W40 agent, licence, WASM-status and
    AgenticCapital working branches.
- **Local (8):** all fully merged.
  - Six have no upstream: `ac-k12-converge`, `ac-p5-wasm`, `agent-wasm-wat-expert-2026-W40`,
    `agent-ztree-expert-2026-W40`, `codex-integration-2026-W40` and `worksummary-2026-09-29-codex`.
  - `ac-p1-merge` tracks `origin/main` and is 368 commits behind it.
  - `sandbox-launch-2026-W40` tracks its remote twin, which is also on the delete list.
- **Citations:** some names appear on main, but none as somewhere to fetch from.
  - Three branches appear in the generated `memory-index.json`.
  - `ac-k12-converge`, `ac-p1-merge` and `ac-p5-wasm` appear in AgenticCapital plans and the security log. These
    three were never pushed, and every file they cite is on main.
  - `ac-k14-v3-0-response` appears in the security log.
  - `agent-ztree-expert-2026-W40` appears in completed z-Tree plans; the Mac handoff is done.
  - The CSV's `cited_on_main_by` column lists every file.

## 4. Table of every branch

The columns:
- **Ahead / Behind:** commit counts relative to `origin/main`.
- **Merged:** whether the tip is an ancestor of main.
- **Unique:** the count of `git cherry` unique patches.

The CSV also has the branch-name citations on main (`git grep -w` over tracked files, excluding `workSummaries/`)
and the full rationale for each row.

<!-- TABLE:BEGIN generated from branch-audit-2026-10-04.csv -->
| # | Branch | Ref | Owner | Tip | Last commit | Ahead | Behind | Merged | Unique | Recommended action | Priority |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `main` | local | Jim | `0fa444f` | 2026-10-04 | 0 | 0 | yes | 0 | Keep | - |
| 2 | `main` | remote | Jim | `0fa444f` | 2026-10-04 | 0 | 0 | yes | 0 | Keep | - |
| 3 | `chore/agentteams-autosync` | remote | Jim | `200ef03` | 2026-09-28 | 1 | 405 | no | 1 | Keep; reconcile | High |
| 4 | `ac-harness-a12-v3` | remote | Jim | `66e217f` | 2026-10-04 | 0 | 3 | yes | 0 | Keep until tagged, then delete | Medium |
| 5 | `agentic-capital-experiment1-repin-v12` | remote | Kevin | `bbb598e` | 2026-10-02 | 0 | 125 | yes | 0 | Delete after Kevin agrees | Low |
| 6 | `agentic-capital-experiment1-repro-inputs` | remote | Kevin | `81e58b9` | 2026-09-30 | 0 | 276 | yes | 0 | Delete after Kevin agrees | Low |
| 7 | `agentic-capital-experiment1-roster-proposal` | remote | Kevin | `ab360a5` | 2026-10-02 | 0 | 124 | yes | 0 | Delete after Kevin agrees | Low |
| 8 | `agentic-capital-experiment1-spec` | remote | Kevin | `84042e9` | 2026-09-29 | 0 | 383 | yes | 0 | Delete after Kevin agrees | Low |
| 9 | `agentic-capital-experiment1-spec-v2-8` | remote | Kevin | `ec02c8d` | 2026-09-30 | 0 | 275 | yes | 0 | Delete after Kevin agrees | Low |
| 10 | `agentic-capital-experiment1-spec-v2-9` | remote | Kevin | `a4f33a9` | 2026-10-01 | 0 | 198 | yes | 0 | Delete after Kevin agrees | Low |
| 11 | `agentic-capital-experiment1-spec-v3-0` | remote | Kevin | `7ed5cf6` | 2026-10-02 | 0 | 159 | yes | 0 | Delete after Kevin agrees | Low |
| 12 | `agentic-capital-experiment1-v11` | remote | Kevin | `251b39c` | 2026-09-30 | 0 | 298 | yes | 0 | Delete after Kevin agrees | Low |
| 13 | `agentic-capital-prior-art-struski` | remote | Kevin | `27a2631` | 2026-09-17 | 0 | 443 | yes | 0 | Delete after Kevin agrees | Low |
| 14 | `agentic-capital-vernon-smith-replication` | remote | Kevin | `460532b` | 2026-09-22 | 0 | 412 | yes | 0 | Delete after Kevin agrees | Low |
| 15 | `agentic-capital-wave5` | remote | Kevin | `cfd2449` | 2026-09-04 | 0 | 488 | yes | 0 | Delete after Kevin agrees | Low |
| 16 | `agentteams/rc8-update` | local | Jim | `7a26fca` | 2026-09-30 | 0 | 240 | yes | 0 | Prune worktree, then delete | Low |
| 17 | `release/report18-2026-10-02` | remote | Jim | `6072cf1` | 2026-10-02 | 0 | 95 | yes | 0 | Tag, then delete | Low |
| 18 | `ac-k12-converge` | local | Jim | `29f7003` | 2026-10-01 | 0 | 207 | yes | 0 | Delete | Low |
| 19 | `ac-p1-merge` | local | Jim | `af75ba4` | 2026-09-29 | 0 | 368 | yes | 0 | Delete | Low |
| 20 | `ac-p5-wasm` | local | Jim | `cb2cc09` | 2026-09-29 | 0 | 357 | yes | 0 | Delete | Low |
| 21 | `agent-wasm-wat-expert-2026-W40` | local | Jim | `dbbc7e7` | 2026-09-29 | 0 | 383 | yes | 0 | Delete | Low |
| 22 | `agent-ztree-expert-2026-W40` | local | Jim | `528a927` | 2026-09-29 | 0 | 313 | yes | 0 | Delete | Low |
| 23 | `codex-integration-2026-W40` | local | Jim | `4d05bfb` | 2026-09-29 | 0 | 381 | yes | 0 | Delete | Low |
| 24 | `sandbox-launch-2026-W40` | local | Jim | `8f8b0a7` | 2026-09-29 | 0 | 384 | yes | 0 | Delete | Low |
| 25 | `worksummary-2026-09-29-codex` | local | Jim | `8a1b7af` | 2026-09-29 | 0 | 379 | yes | 0 | Delete | Low |
| 26 | `ac-k14-v3-0-response` | remote | Jim | `192dce9` | 2026-10-02 | 0 | 150 | yes | 0 | Delete | Low |
| 27 | `ac-roster-thinking-audit` | remote | Jim | `4abf176` | 2026-10-02 | 0 | 101 | yes | 0 | Delete | Low |
| 28 | `agent-ztree-expert-2026-W40` | remote | Jim | `528a927` | 2026-09-29 | 0 | 313 | yes | 0 | Delete | Low |
| 29 | `chore/agentteams-infra-sync` | remote | Jim | `57cada2` | 2026-09-07 | 0 | 462 | yes | 0 | Delete | Low |
| 30 | `chore/ahc-worksummary-capture` | remote | Jim | `4a90cfb` | 2026-09-03 | 0 | 489 | yes | 0 | Delete | Low |
| 31 | `chore/apache-2.0-license` | remote | Jim | `cf3d74f` | 2026-09-28 | 0 | 396 | yes | 0 | Delete | Low |
| 32 | `docs/git-operations-audit-trail` | remote | Jim | `f1e5d4f` | 2026-09-08 | 0 | 449 | yes | 0 | Delete | Low |
| 33 | `docs/integration-research-tier-plans` | remote | Jim | `0bc99d5` | 2026-09-28 | 0 | 394 | yes | 0 | Delete | Low |
| 34 | `docs/kevin-combined-2026-10-04` | remote | Jim | `ad6f9a7` | 2026-10-04 | 0 | 42 | yes | 0 | Delete | Low |
| 35 | `docs/kevin-message-ac-g1` | remote | Jim | `5a9a4be` | 2026-10-02 | 0 | 63 | yes | 0 | Delete | Low |
| 36 | `docs/kevin-message-ongoing` | remote | Jim | `d8e2851` | 2026-10-02 | 0 | 81 | yes | 0 | Delete | Low |
| 37 | `docs/kevin-message-overview` | remote | Jim | `1f7224d` | 2026-10-02 | 0 | 79 | yes | 0 | Delete | Low |
| 38 | `docs/kevin-message-rewrite` | remote | Jim | `d0f5a30` | 2026-10-02 | 0 | 93 | yes | 0 | Delete | Low |
| 39 | `docs/kevin-message-tag-line` | remote | Jim | `3009f8e` | 2026-10-02 | 0 | 85 | yes | 0 | Delete | Low |
| 40 | `docs/kevin-message-tag-scope` | remote | Jim | `06db8e5` | 2026-10-02 | 0 | 83 | yes | 0 | Delete | Low |
| 41 | `docs/wasm-remediation-progress` | remote | Jim | `30b1c9d` | 2026-10-02 | 0 | 98 | yes | 0 | Delete | Low |
| 42 | `docs/wasm-status-2026-10-02` | remote | Jim | `ae0e419` | 2026-10-02 | 0 | 130 | yes | 0 | Delete | Low |
| 43 | `feat/agentic-harness-baseline-battery` | remote | Jim | `60f706b` | 2026-09-08 | 0 | 451 | yes | 0 | Delete | Low |
| 44 | `feat/axtell-firm-model` | remote | Jim | `851ca58` | 2026-09-06 | 0 | 481 | yes | 0 | Delete | Low |
| 45 | `feat/axtell-wasm-live` | remote | Jim | `35a3767` | 2026-09-06 | 0 | 465 | yes | 0 | Delete | Low |
| 46 | `feat/cpp-axtell-viz-dropdowns` | remote | Jim | `0309ff7` | 2026-09-06 | 0 | 472 | yes | 0 | Delete | Low |
| 47 | `feat/cxx-wasm-split` | remote | Jim | `3b5a8f6` | 2026-09-06 | 0 | 463 | yes | 0 | Delete | Low |
| 48 | `feat/julia-models` | remote | Jim | `2ed5442` | 2026-09-06 | 0 | 473 | yes | 0 | Delete | Low |
| 49 | `feat/julia-wasm-component-route-w` | remote | Jim | `aa5b673` | 2026-09-08 | 0 | 453 | yes | 0 | Delete | Low |
| 50 | `feat/lean-agent-integration` | remote | Jim | `9dcabb9` | 2026-09-05 | 0 | 485 | yes | 0 | Delete | Low |
| 51 | `feat/sugarscape-separation-and-price-convergence` | remote | Jim | `bb572f6` | 2026-09-25 | 0 | 408 | yes | 0 | Delete | Low |
| 52 | `feat/viz-execution-modes-tab` | remote | Jim | `17e405f` | 2026-09-06 | 0 | 471 | yes | 0 | Delete | Low |
| 53 | `feat/wasm-endojs-julia-viz-and-modes-tab` | remote | Jim | `85f11f8` | 2026-09-08 | 0 | 446 | yes | 0 | Delete | Low |
| 54 | `feat/wasm-python-route-w` | remote | Jim | `e5cad41` | 2026-09-06 | 0 | 474 | yes | 0 | Delete | Low |
| 55 | `feature/dga-cross-language-and-julia-wasm` | remote | Jim | `2d87715` | 2026-09-08 | 0 | 455 | yes | 0 | Delete | Low |
| 56 | `feature/harness-and-missing-domain-projects` | remote | Jim | `6bff559` | 2026-09-07 | 0 | 460 | yes | 0 | Delete | Low |
| 57 | `feature/schelling-viz-round2` | remote | Jim | `5c7b512` | 2026-09-07 | 0 | 458 | yes | 0 | Delete | Low |
| 58 | `fix/axtell-viz-c-rust-replay` | remote | Jim | `4f02e22` | 2026-09-06 | 0 | 477 | yes | 0 | Delete | Low |
| 59 | `fix/model-output-accuracy-audit` | remote | Jim | `a9be705` | 2026-09-06 | 0 | 470 | yes | 0 | Delete | Low |
| 60 | `fix/sugarscape-marker-contrast` | remote | Jim | `9c67cc9` | 2026-09-06 | 0 | 467 | yes | 0 | Delete | Low |
| 61 | `fix/viz-sugarscape-switch-stale-agents` | remote | Jim | `0e409a4` | 2026-09-06 | 0 | 469 | yes | 0 | Delete | Low |
| 62 | `fix/wasm-sugarscape-agent-markers` | remote | Jim | `4cf10a7` | 2026-09-06 | 0 | 468 | yes | 0 | Delete | Low |
| 63 | `fix/wasm-sugarscape-rightward-bias` | remote | Jim | `daa12c5` | 2026-09-06 | 0 | 466 | yes | 0 | Delete | Low |
| 64 | `refactor/object-dispatch-hygiene` | remote | Jim | `718ca3e` | 2026-09-06 | 0 | 464 | yes | 0 | Delete | Low |
| 65 | `research/agentic-harness-comparison` | remote | Jim | `d4f5f91` | 2026-09-03 | 0 | 490 | yes | 0 | Delete | Low |
| 66 | `research/lean-proof-narration` | remote | Jim | `fe7cb93` | 2026-09-05 | 0 | 487 | yes | 0 | Delete | Low |
| 67 | `sandbox-launch-2026-W40` | remote | Jim | `8f8b0a7` | 2026-09-29 | 0 | 384 | yes | 0 | Delete | Low |
<!-- TABLE:END -->

## 5. Items that are not branches

| Item | Finding | Recommendation |
|---|---|---|
| `stash@{0}` (28 Sep, "pre-pull … locally-regenerated framework artifacts") | It touches 12 files. Its two hand-written files, `sandbox/confine-run.sh` and `.vscode/tasks.json`, are identical to `origin/main`. The other 10 are regenerated agentteams outputs (intel, memory index, pipeline graph, build log). | Drop it (`git stash drop stash@{0}`). Nothing in it is lost. |
| Worktree `/tmp/…/fleet-wt/baseAgent` | Prunable: the directory is gone. | `git worktree prune`. |
| `references/research-cache/` (untracked, 3 JSON files, 16 KB) | An agentteams research cache. It is neither tracked nor ignored. | Add it to `.gitignore`. Commit it only if it is meant to be shared. |

## 6. Limits of this audit

- **Other machines aren't covered.** This audit sees only this machine's local branches and the `origin` remote. The
  machine running the Lean wave and its sessions (baseagent-26, -93, -a0 and -6d) may hold unpushed local branches. Run the same inventory there
  before calling the cleanup complete.
- **"Merged" doesn't mean "finished".** It means the commits are in main. It doesn't mean a branch's plan is
  complete; plan status lives in `tmp/by-week/`.
- **GitHub settings, as read by the audit.** The audit's `gh api` query returned `delete_branch_on_merge: false`;
  the same query returns nothing from this session's shell. Merged PR branches therefore stay on origin until
  someone deletes them. Most branches here were merged locally, not through PRs, so the setting alone wouldn't have
  prevented the backlog. Consider turning it on anyway (§8).
- **This is a snapshot.** Sessions on other machines may push new branches after `0fa444f`, so re-run the inventory
  before deleting.

## 7. Audit record

An independent read-only audit (step 5 of the plan) re-derived all 67 rows with a script. It confirmed:
- the ref inventory, with no rows missing or duplicated;
- every SHA, ahead, behind, merged, unique-patch and owner value;
- the §1 counts, and the §4 table against the CSV, row for row;
- the stash, worktree and workflow claims;
- that nothing on the delete list is a fetch target, an open-PR head, an active worktree or a protected branch.

Revisions made from its findings:

| # | Severity | Finding | Revision |
|---|---|---|---|
| 1 | Blocking | §3.1 said main had regenerated the PR's files since `63d038f`. In fact `63d038f` is the PR's merge base, and only `memory-index.vcache` changed afterwards. | Reason rewritten: the PR conflicts in `memory-index.vcache`, and its intel is a week old. The verdict is unchanged. |
| 2 | Advisory | The citation column missed files (for example `ac-k12-converge`, `ac-p1-merge` and `ac-p5-wasm` had none listed). | The column is now generated by `git grep -w` over every tracked file on main; §3.2, §3.3 and §3.5 updated. |
| 3 | Advisory | Deleting `ac-harness-a12-v3` breaks GitHub links already sent to Kevin. | §3.2 and the CSV row now say to point the links at the tag first. |
| 4 | Advisory | The GitHub settings could be read. | §6 records `delete_branch_on_merge: false`, as returned by the audit's query. |
| 5 | Advisory | The workflow failure history was loosely worded. | §3.1 now distinguishes manual dispatches from scheduled runs. |
| 6 | Advisory | Existing tags weren't mentioned; one date was ambiguous; the newest Kevin branches were incomplete. | Tag naming and clearance added to §3.4; counts and dates corrected in §3.3 and §3.5. The audit's count of 22 branches was re-checked and corrected to 25. |

## 8. Recommended next steps

In order. Steps 2–5 change the remote, so record `@security` clearance first (C-5), and re-run the §2 inventory
just before them.

1. **Now, local only, no clearance needed:**
   - `git worktree prune`;
   - `git stash drop stash@{0}`;
   - add `references/research-cache/` to `.gitignore`;
   - delete the 9 merged local branches with `git branch -d`, which refuses anything unmerged.
2. **Reconcile PR #9.**
   - Let the Monday 5 October 06:00 UTC autosync run, or dispatch it with `force=true`.
   - Review the refreshed PR and merge it.
   - If the run fails again, run `researchteam update` locally instead.
   - This also refreshes the intel snapshot that blocks `--adopt-orphans --overwrite`.
3. **Delete the 42 merged remote branches owned by Jim,** in one clearance-logged batch
   (`git push origin --delete …`). Optionally turn on GitHub's "Automatically delete head branches".
4. **Tag `release/report18-2026-10-02`'s tip (`6072cf1`) as `report18-release`,** push the tag, then delete the
   branch.
5. **Ask Kevin about his 11 branches.**
   - One line in the next email is enough, for example: "Your merged `agentic-capital-*` branches are all on main.
     May we delete them, or would you rather do it?"
   - Delete them on his yes.
6. **After `harness-a12-v3` is tagged** (Kevin's window closes at the end of 6 October, then Jim approves):
   - point the two `tree/ac-harness-a12-v3` links at the tag;
   - then delete the branch.
7. **On the wave machine,** run the same inventory before calling the cleanup complete. Do it after the Lean wave
   closes, so nothing touches the frozen paths.

## 9. Execution record (2026-10-04, same day)

At Jim's request ("clean up the merged branches"), under `@security` CONDITIONAL PASS. The log has the clearance row
`2026-10-04T21:40:36Z` and the verification row `…T21:45:06Z`.

**Pre-check.** The inventory was re-run after `git fetch --prune`. There was no drift: all 52 refs in the delete set
were at their audited tips, ancestors of `0fa444f`, with 0 unique patches.

**Steps:**
1. `git worktree prune` removed the dead record (`worktrees/baseAgent`).
2. **Local:** `git branch -d` deleted 9 branches, with 0 refusals: `agentteams/rc8-update` (7a26fca), `ac-k12-converge` (29f7003), `ac-p1-merge` (af75ba4), `ac-p5-wasm` (cb2cc09), `agent-wasm-wat-expert-2026-W40` (dbbc7e7), `agent-ztree-expert-2026-W40` (528a927), `codex-integration-2026-W40` (4d05bfb), `sandbox-launch-2026-W40` (8f8b0a7), `worksummary-2026-09-29-codex` (8a1b7af).
3. **Tag:** `report18-release` didn't exist beforehand. It was created as an annotated tag (object `6e9ab68`) on
   `6072cf1`, pushed, and confirmed with `git ls-remote --tags`.
4. **Remote:** 43 branches were deleted one by one, each with
   `--force-with-lease=refs/heads/<b>:<audited SHA>` and an ancestry re-check. Result: 43 deleted, 0 failed,
   0 skipped. Old tips: `release/report18-2026-10-02` (6072cf1), `ac-k14-v3-0-response` (192dce9), `ac-roster-thinking-audit` (4abf176), `agent-ztree-expert-2026-W40` (528a927), `chore/agentteams-infra-sync` (57cada2), `chore/ahc-worksummary-capture` (4a90cfb), `chore/apache-2.0-license` (cf3d74f), `docs/git-operations-audit-trail` (f1e5d4f), `docs/integration-research-tier-plans` (0bc99d5), `docs/kevin-combined-2026-10-04` (ad6f9a7), `docs/kevin-message-ac-g1` (5a9a4be), `docs/kevin-message-ongoing` (d8e2851), `docs/kevin-message-overview` (1f7224d), `docs/kevin-message-rewrite` (d0f5a30), `docs/kevin-message-tag-line` (3009f8e), `docs/kevin-message-tag-scope` (06db8e5), `docs/wasm-remediation-progress` (30b1c9d), `docs/wasm-status-2026-10-02` (ae0e419), `feat/agentic-harness-baseline-battery` (60f706b), `feat/axtell-firm-model` (851ca58), `feat/axtell-wasm-live` (35a3767), `feat/cpp-axtell-viz-dropdowns` (0309ff7), `feat/cxx-wasm-split` (3b5a8f6), `feat/julia-models` (2ed5442), `feat/julia-wasm-component-route-w` (aa5b673), `feat/lean-agent-integration` (9dcabb9), `feat/sugarscape-separation-and-price-convergence` (bb572f6), `feat/viz-execution-modes-tab` (17e405f), `feat/wasm-endojs-julia-viz-and-modes-tab` (85f11f8), `feat/wasm-python-route-w` (e5cad41), `feature/dga-cross-language-and-julia-wasm` (2d87715), `feature/harness-and-missing-domain-projects` (6bff559), `feature/schelling-viz-round2` (5c7b512), `fix/axtell-viz-c-rust-replay` (4f02e22), `fix/model-output-accuracy-audit` (a9be705), `fix/sugarscape-marker-contrast` (9c67cc9), `fix/viz-sugarscape-switch-stale-agents` (0e409a4), `fix/wasm-sugarscape-agent-markers` (4cf10a7), `fix/wasm-sugarscape-rightward-bias` (daa12c5), `refactor/object-dispatch-hygiene` (718ca3e), `research/agentic-harness-comparison` (d4f5f91), `research/lean-proof-narration` (fe7cb93), `sandbox-launch-2026-W40` (8f8b0a7).

Any branch can be restored with `git push origin <sha>:refs/heads/<branch>`. Every SHA above is reachable from
`main`.

**Remaining on origin (13):**
- `main`;
- `chore/agentteams-autosync` (PR #9);
- `ac-harness-a12-v3` (held until its tag);
- Kevin's 11 `agentic-capital-*` branches (held for his consent).

The only local branch left is `main`.

**Not done (out of scope for "branches"):** dropping `stash@{0}`, and the `.gitignore` entry for
`references/research-cache/`.

## 10. Review of the remaining unmerged branch: `chore/agentteams-autosync` (PR #9)

**The commit.** One commit, `200ef03`, from 28 September, built on `63d038f`. It contains no substantive content:

| File | Change |
|---|---|
| `security-vulnerability-watch.json`, and the fenced snapshot in `security.agent.md` | `generated_at` only (03:08Z → 06:37Z, 28 Sep). No new advisories. |
| `.github/agentteams-autosync-ref` | `f3a8b8c` → `3c06a93`, the agentteams SHA the run integrated |
| `memory-index.vcache` | A new validated key. **It conflicts** with main, which changed this file in `528a927`. |
| `build-log.json` | A new timestamp and manifest fingerprint. It also **drops** the `file_hashes` entries for `../../sandbox/confine-run.sh` and `../../.vscode/tasks.json`, which main's log records. |

**Verdict: don't merge it as it stands.**
- **It has nothing worth keeping.** The intel is a week old and changes only timestamps.
- **It conflicts** with main in `memory-index.vcache`.
- **It weakens drift checks.** Merging it would silently stop drift-checking the sandbox launcher.

**Next:** refresh it with a `force=true` dispatch, or close it so the next real agentteams SHA change reopens it.
Before merging any refresh, check that the two hash entries survive.

This is reported upstream in `references/handoffs/to-agentteams/branch-lifecycle-policy.md` §4.

## 11. Handoff

`references/handoffs/to-agentteams/branch-lifecycle-policy.md` asks agentteams to emit a branch-lifecycle procedure
(states, holds, safe-deletion guards, inventory) for the generated `@git-operations` and `@cleanup` agents, and asks
researchteam to fix the stale evergreen PR. It was revised after an `@adversarial` review. That review also changed
one rule relative to this audit: **"merged" now means ancestor-only**, and a branch that is merely
patch-equivalent is archived and referred to the operator, not deleted. Every branch deleted in §9 was an ancestor
of main, so the change doesn't affect them.

## 12. Close-out (2026-10-04)

All under `@security` CONDITIONAL PASS (log rows `branch-closeout-2026-10-04`):
- **Stash:** `stash@{0}` dropped (was `a8d0027`).
- **Cache:** `references/research-cache/` added to `.gitignore`.
- **Interim post-merge step:** "Branch lifecycle after a merge" added to the user-editable Project-Specific Notes of
  `git-operations` in all three runtime copies, outside every AGENTTEAMS fence.
- **Handoffs delivered,** each with a feature branch, a `--no-ff` merge and a leased branch delete:
  - agentteams `126f3b6`;
  - researchteam `a707bb1`.
- **Kevin's branches:** a one-line question was added to §4 of the unsent combined email
  (`Projects/AgenticCapital/integration/message-to-kevin-2026-10-04-combined.md`).
