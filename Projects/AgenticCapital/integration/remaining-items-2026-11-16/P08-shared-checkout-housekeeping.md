# P08: Shared-checkout housekeeping

*Status: v3, approved by Jim on 2026-11-16 with all recommended defaults (METAPLAN §9) · 2026-11-16 · item #8 of REMAINING_ITEMS.md (EV 4) · owner group operator (Jim, @security)*

## 1. Problem and evidence
Read-only inventory of `~/githubrepositories/baseAgent`, 2026-11-16:
- Local `main` is `eb915ed7` (2 Nov): 368 commits behind `origin/main` (`3dc542cb`) and 0 ahead.
- **20 live processes have their cwd in this tree** (`lsof -a -d cwd`).
- 4 stashes. 60 worktrees, 5 of them `prunable`. 78 local branches: 51 merged into `origin/main`, 26 merged nowhere.

A plain `git merge --ff-only` refuses today. Each file, classified (nothing is proposed for discard):

| file | state vs `origin/main` | owner | proposal |
|---|---|---|---|
| `Projects/AgenticCapital/experiment1/results/t51/jev-1.13/SCREEN_RESULT.labels.json` | M +2; unchanged upstream | Exp 1 T5-1 | keep; **never opened (D9)**; Jim decides |
| `Projects/VisualizationAndTrace/00-topic-scoping-and-research-plan.md` | M; byte-identical upstream | VizTrace | restore after a hash check (nothing lost) |
| `Projects/VisualizationAndTrace/STATUS.md` | M; differs (5 lines) | VizTrace | back up and stash |
| `Projects/VisualizationAndTrace/references/bibliography.bib` | M +347; differs (201 lines) | VizTrace | back up and stash |
| `Projects/VisualizationAndTrace/06-analytics-applications-for-baseagent.md` | ??; upstream differs (80 lines) | VizTrace | back up and move aside |
| `Projects/AgenticCapital/integration/note-to-kevin-2026-11-06-…md` | ??; identical upstream | letters | already upstream |
| `references/handoffs/to-agentteams/2026-11-09-ba8b-rehearsal-rc17.md` | ??; identical upstream | rc17 rehearsal | already upstream |
| `workSummaries/daily/2026-11-09.md` | ??; upstream differs (15 lines) | work-summarizer | back up and move aside |
| `workSummaries/daily/2026-10-27.md` | ??; on no branch | work-summarizer | commit candidate (records PR) |
| 6 letters in `Projects/AgenticCapital/integration/`: `letter-to-kevin-and-john-2026-11-11…`, `…2026-11-12-release-is-live`, `message-to-kevin-2026-10-26…`, `note-to-kevin-2026-11-09…`, `note-to-kevin-and-john-2026-11-12…`, `review-2026-11-12-kevin-t51-refusals` | ??; on no branch | correspondence sessions | commit or keep (Jim); check each for LLM-arm outcomes first |

**Worktrees.**
- **Prunable** (gitdir missing), all in the `/private/tmp` scratchpad of session `2e5c7f0a` (last written 4 Nov):
  - `at110/wt` (merged);
  - `ba8b/wt` (`rehearsal/agentteams-rc17`, **unmerged and never pushed**: bundle it first);
  - `wt-align-trial` (detached at `64c0ab3a`, which is an ancestor of `origin/main`; on no alignment branch);
  - `wt-codex` (merged);
  - `wt-kevin3` (detached at `35a263c4`).

  `35a263c4` is a merge commit of 6 Nov. It is in neither `origin/main` nor `origin/dev/main`, and it is not an
  ancestor of the alignment bundle's tip `d3ed102f`. Bundle it, and Jim decides.

  No worktree is on `dev/agenticcapital-alignment` today (the branch was deleted on 16 Nov). The script still excludes
  one if it appears.
- **Keep:**
  - `7d01ffb2/…/fu3probe` (32 dirty files; owner unknown);
  - `mathagents-pin` (2 dirty files, unpushed);
  - the unmerged ones: `agentteams-rc14`, `exp1-v22-luna`, `kevin-letter`, `luna-analysis`, `luna-v22-analysis`,
    `sync-dev-main`, `.claude/worktrees/{cta-b,cta-c,cta-d,r3-links}`;
  - `agent-script-harness` (live).
- **Removal candidates:** the 39 clean worktrees whose HEAD is merged into `origin/main`. They are the remaining
  `baseAgent.worktrees/*`, `.claude/worktrees/{agent-a*,analytics-v1,av2-LA..LF}` and `tmp/wt-cv1`.

**Branches.** 12 of the 26 unmerged branches are local only. `feat/http-status-in-call-log` has open PR #70.

## 2. Goal and non-goals
**Goal:** local `main` equals `origin/main` with no lost work; cleared worktrees removed; a branch report for Jim.

**Non-goals:**
- deciding to discard anything;
- touching a live worktree;
- deleting branches. That is a separate `agentteams --branch-inventory` / `--branch-cleanup --apply` run, with its
  own @security PASS.

## 3. Design
1. **Decisions file.** Jim fills `tmp/operator/housekeeping-2026-W47.decisions.tsv`: one row per path, worktree or
   branch, giving its action (`keep | restore-upstream | stash | commit-pr | remove`) and the blob or HEAD hash the
   decision binds to. No agent writes `remove`.
2. **Script** `tmp/operator/housekeeping-shared-checkout-2026-W47.sh`.
   - **Invocation.** Location-agnostic: `ASSUME_YES=1 /bin/bash -p <abs path>`, or `CHECK_ONLY=1`. It uses an
     absolute `REPO` and `git -C`, never `$PWD`.
   - **Conventions** (from `phase-t-common.sh` and `delete-dev-refs-2026-11-16.sh`):
     - `-p` is required;
     - it refuses in an agent session;
     - it needs a terminal and `/dev/tty`;
     - pinned `PATH`, `GIT_TERMINAL_PROMPT=0`, SSH with `BatchMode=yes`;
     - every `ask` is logged to `assume-yes.log`;
     - `check_only_stop` before the first change.
   - **A. Checks** (fail-closed):
     - **Clearance binding.** The @security clearance row is present (§8 P08-Q4), and it names the sha256 of this
       script and of the decisions TSV. The script hashes both and stops on any mismatch.
     - Every hash in the decisions file matches the disk.
     - **For each worktree marked `remove`**, any of the following refuses it:
       - a process has its cwd or an open file inside it (`lsof`);
       - it is locked, or something in it was modified in the last 24 h;
       - it isn't clean;
       - HEAD isn't an ancestor of `origin/main` or `origin/dev/main`.
     - **No alignment-branch worktree.** A worktree on `dev/agenticcapital-alignment`, or with a HEAD found only in
       the alignment bundle, is excluded. Removing one needs Jim and Kevin.
     - **Ignored content.** The script runs `git -C <wt> status --ignored --porcelain` on every removal candidate,
       because `git worktree remove` deletes ignored files (`.env`, `tmp/operator/`, venvs). Any ignored entry
       either aborts that worktree or, if the decisions row says `backup-ignored`, is copied to the backup. Its
       names are then printed at the typed confirmation.
     - **Prune scope.** The script runs `git worktree prune --dry-run --verbose` and aborts unless the output is
       exactly the set of prunable entries the decisions file names.
   - **B. Back up.** Copy every keep/stash file **and every untracked file** to
     `tmp/operator/backups/housekeeping-<UTC>/`, record its sha256, and bundle the unpushed branches and
     `35a263c4`. Untracked files are copied, never deleted.
   - **C. Fast-forward.** This phase changes tracked files that live sessions use, so it needs a **typed
     confirmation at `/dev/tty`**, which `ASSUME_YES` never answers.
     - It refuses any path whose owner has not acknowledged it (an `ack` column in the decisions TSV, filled from
       each session's reply).
     - It re-checks each path's hash immediately before each write.
     - Then it runs, in order:
       1. `git stash push --include-untracked -m housekeeping-W47 -- <exact paths>`, after the backup in B;
       2. a restore of the `restore-upstream` paths;
       3. `git merge --ff-only origin/main`.
     - The stash is **never popped automatically**. Its owners pop it.
     - It drops no stash. Dropping or bundling stashes needs its own clearance.
   - **D. Worktrees.** **Destructive**: each removal needs its basename typed at `/dev/tty`, and `ASSUME_YES` never
     answers that. The confirmation lists any ignored files that were backed up.
     - It runs `git worktree remove` (never `--force`).
     - It then runs `git worktree prune` only after the dry-run check in A, and after a second typed confirmation.
   - **E. Branch report** only (merged / unmerged / open-PR). It deletes nothing.

## 4. Steps
| step | agent | action | inputs | outputs | depends_on |
|---|---|---|---|---|---|
| 1 | orchestrator | re-run the inventory as TSV with hashes | git | inventory | |
| 2 | orchestrator | message the live sessions to claim their files, worktrees and stashes | inventory | owner column | 1 |
| 3 | Jim | decide per row (§8) | table | decisions TSV | 2 |
| 4 | orchestrator | draft the script; rehearse it in a disposable mirror clone | decisions | `.sh`, log | 3 |
| 5 | @code-hygiene, @security | review; C-5 row (scope `housekeeping-shared-checkout-2026-W47`) binding the sha256 of the script and of the decisions TSV | `.sh`, TSV | row (PR to `dev/main`) | 4 |
| 6 | Jim | `CHECK_ONLY=1`, then the real run, at a quiet time | `.sh` | output | 5 |
| 7 | orchestrator | verification row; records PR for the commit candidates | output | PR | 6 |
| C1 | @orchestrator | closing block (standard, every plan) (applies to this plan's records PR; the operator run itself is out of band): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | 7 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before the records PR (clearance row, verification row, commit candidates), log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |

## 5. Files touched
- create (gitignored): `tmp/operator/housekeeping-shared-checkout-2026-W47.sh`,
  `tmp/operator/housekeeping-2026-W47.decisions.tsv`, `tmp/operator/backups/housekeeping-<UTC>/`
- edit (by PR to `dev/main`): `references/security-decisions.log.csv`; `workSummaries/daily/2026-10-27.md` and the six
  letters, only if Jim chooses
- In the shared checkout, `.git` state changes: the `main` ref, one stash entry, and the worktree admin entries.
  **Tracked working-tree files change too**: the stashed and restored paths, and every file the fast-forward
  updates.

## 6. Acceptance
- `git rev-parse main` equals `origin/main`.
- `git status` lists only the paths Jim kept in place.
- The backups' sha256 match the inventory.
- `prunable` count is 0.
- Every removed worktree was clean, merged and unused.
- `CHECK_ONLY=1` changes no ref (`git for-each-ref` is identical before and after).
- The mirror-clone rehearsal passes, including:
  - a planted ignored `.env` that aborts its worktree;
  - a prune set that doesn't match and aborts;
  - an edited script or TSV that fails the hash check.
- No untracked file is missing from the backup.
- **Closing block (standard, every plan).** Applies to this plan's records PR (the operator run is out of band).
  - `origin/dev/main` merged in last; the regenerated artifacts (`python -m augment.script check|docs`,
    `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer) are committed and clean;
  - the full suite passes with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17);
  - X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) passes for v20 and v22, run locally before
    the records PR, with its log attached (it needs the pinned wheels; it is not a CI job);
  - once P09 has landed, `tests/test_public_site_exposure.py` is green, with role nouns, not personal names,
    in docstrings and CHANGELOG bullets;
  - merged with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the
    exact head;
  - every security-log merge is append-only: dev/main's exact bytes plus this branch's own rows, with 0 lines
    removed (checked);
  - @conflict-auditor has closed out, and @work-summarizer has updated the daily summary (Rule 10).

## 7. Governance
- Rule 9 applies to this plan.
- **C-5** clearance before phases C and D.
- The operator-script rule: `ASSUME_YES` and `CHECK_ONLY`, and destructive prompts are never auto-answered.
- SSH only.
- **D9:** nobody opens `SCREEN_RESULT.labels.json`.
- Experiment 1 freeze: nothing under `experiment1/` is committed or discarded.
- Commits go by PR to `dev/main`.

## 8. Decisions needed from Jim
- **P08-Q1. The six letters:** (a) records PR, (b) keep local, (c) move to `infrastructureManagement`. *Recommended:
  (b) until each owning session confirms them, then (a).*
- **P08-Q2. `SCREEN_RESULT.labels.json`:** (a) stash it, (b) leave it in place (it is unchanged upstream, so it doesn't
  block a fast-forward), (c) the T5-1 session commits it. *Recommended: (b).*
- **P08-Q3. Worktree scope:** (a) the 5 prunable, (b) plus the 39 clean merged ones, (c) plus anything older than 14
  days. *Recommended: (b).*
- **P08-Q4. Where the clearance row must be:** on `origin/dev/main` or `origin/main`. *Recommended: `origin/dev/main`.*
- **P08-Q5. The 4 stashes:** keep them, or bundle and drop them. *Recommended: keep them.* Dropping or bundling them
  needs its own clearance; this plan does neither.
- **P08-Q6. `wt-kevin3` (`35a263c4`, unmerged):** bundle it and remove the worktree, or keep it. *Recommended: bundle and
  keep it until its owner is known.*

## 9. Risks
- **Moving `main` under 20 live processes.** Announce it first and run it at a quiet time.
- **Squash-merged branches** look unmerged, so the plan never deletes by `--no-merged`.
- **macOS may clear the `/private/tmp` scratchpads**, so bundle `rehearsal/agentteams-rc17` now.
- **A later stash pop** may conflict.

## 10. Estimate
- K 2. About 2 h plus Jim's run.
- It changes no file through a commit, but Phase C does change tracked working-tree files in the shared checkout.
- It is independent of the other plans (@security sequencing). Run it at a quiet time, after announcing it.
- **Metaplan v2 wave:** W0, out of band; it never blocks a PR.
- **Rule 9 passes:** 15 steps including the closing block C1–C8, so 14 passes of the remaining steps through @adversarial and 14 through @conflict-auditor (28 read-only reviews), one after each step but the last.


## 11. Changes after audit
| # | @security condition | how v2 meets it |
|---|---|---|
| 1 | `git status --ignored` on each removal candidate | §3 A "Ignored content": aborts, or backs up and lists names at the typed confirmation (D) |
| 2 | `git worktree prune --dry-run` must match the decided set | §3 A "Prune scope" check; prune only after it (D) |
| 3 | exclude alignment-branch worktrees; verify `wt-align-trial` and `wt-kevin3` | §1: `64c0ab3a` is on `origin/main`; `35a263c4` is unmerged and not alignment (P08-Q6); §3 A exclusion; Jim and Kevin needed |
| 4 | Phase C: typed confirmation, owner acknowledgement, hash re-check; correct §10 | §3 C; §5 and §10 corrected |
| 5 | clearance row binds the sha256 of the script and the TSV, verified | §3 A "Clearance binding"; step 5 |
| 6 | untracked files backed up, never deleted; stash drop needs its own clearance | §3 B, §3 C, P08-Q5 |

## Changes after metaplan audit
- Local decision ids renamed D1–D6 → P08-Q1–P08-Q6 (all references updated, incl. §3 A and the audit table), so they
  don't collide with project ids such as D9 or D63; D9 references are the project rule and are unchanged.
- §4: the old step 8 (close-out) replaced by the standard closing block (C1–C8), applied to this plan's records PR;
  §6 gains the closing-block acceptance.
- §10: metaplan v2 wave (W0, out of band) and the Rule 9 pass count.
