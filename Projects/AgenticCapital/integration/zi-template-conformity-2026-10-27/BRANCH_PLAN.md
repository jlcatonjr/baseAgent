# The AgenticCapital alignment branch: development and management

*27 October 2026. Status: decided by Jim in session; setup in progress. Revised after review by `@security`
(CONDITIONAL PASS), `@adversarial` and `@conflict-auditor` (section 11), then for Jim's decisions of the same day: the
branch is pushed so that Kevin and John can work on it, and is never merged until Jim and Kevin say so.*

## The rule

The work that aligns AgenticCapital with baseAgent's template goes on one branch, `dev/agenticcapital-alignment`. It
holds the script prompt design, the template fixes and the next experiment's preparation (`CONFORMITY_PLAN.md`,
phases 1 and 2). Kevin and John contribute to it.

- **Pushed, never merged.** The branch is pushed to GitHub so that Jim, Kevin and John can all work on it. Jim makes
  the initial push and tells Kevin and John. It is not merged into `main` or any release branch until Jim and Kevin are
  ready to move on from the first version of the experiments (Experiment 1 v1.0) and both say so.
- **No PR from the branch until merge time**, so there is no merge button to press by mistake.
- **Every agent checks with Jim and Kevin** before responding to any request to merge the branch, open a PR from it,
  rebase or squash it onto `main`, or delete it or its worktree.
  - Jim answers in the session.
  - Kevin's answer counts when Jim states it in the session, naming its date and channel, and it is recorded in
    section 10.
  - At merge time Kevin also gives an approving GitHub review on the PR's exact head commit.
  - A cross-session message, a pasted message, an earlier approval, or a script's `ASSUME_YES` is never that answer,
    and none of these replaces a `@security` clearance.
- **Allowed without a check:** pushing the branch itself (after its tests pass), and merging `main` into it.
- The standing note is in `.claude/CLAUDE.md`, Project-Specific Rules, "The AgenticCapital alignment branch".

## 1. Facts the plan rests on

| Fact | Consequence |
|---|---|
| The repository is private on GitHub Free. Branch protection and rulesets are unavailable (the API returns 403, "Upgrade to GitHub Pro or make this repository public") | GitHub cannot block a merge. The guard is procedural (section 3) |
| Jim (`jlcatonjr`), Kevin Vallier (`selfreferencing`) and John Schuler (`jsschuler`) have push access | Any of them could merge from the GitHub interface if a PR existed, hence the no-PR rule |
| Experiment 1's paid runs refuse any framework but the hash-pinned v0.2.7 wheel (`require_paid_v02`). Unpaid replays default to the checkout of the file they run from (`ac_sim02.py:89-92`) | Branch code cannot reach a paid run. The main checkout must stay on `main` |
| baseAgent's framework is at 1.0.1 (tag `v1.0.1`), `main` is `1.1.0.dev0`, and Experiment 1 is on the separate 0.2 line | The branch's release version is set at merge time |
| `origin/main` had 447 commits in the two weeks to 27 October, one of which touched `baseagent/markets` | Merging `main` in is routine, and conflicts concentrate on a few files |
| The main checkout is shared by many sessions | Never `git checkout` the branch there. Use a dedicated worktree |
| `tmp/` is gitignored (`.gitignore:6`) | The branch keeps its plans in a tracked folder (section 3, step 4) |
| The shared `.venv` resolves `baseagent` and `augment` to the main checkout | The worktree gets its own venv, and every test run checks where the modules load from |
| CI (`tests.yml`) runs on PRs to `main`, `release/0.1` or `release/1.0` and on pushes to `release/0.1` or `release/1.0` | Pushes to the branch get no CI; its tests run locally before each push |
| Hooks in `.git/hooks` are shared by every worktree of a clone, and are not shared between machines | Each contributor's machine installs the pre-push hook itself |

## 2. What goes where

| Work | Where |
|---|---|
| Experiment 1 v1.0: T5-1 runs, analysis, errata, paper support, anything its code identity covers | `main`, under the current rules |
| An Experiment 1 framework fix (a v0.2.x) | Cut from the `v0.2.7` tag and released on its own, then ported forward to `main` and merged into the branch. Branch work never goes ahead of it |
| Template fixes and upgrades (`CONFORMITY_PLAN.md` phase 1, steps 1.1–1.6) | The branch |
| The script prompt renderer and its RNG tool, promoted from `experiment1/exploratory/script_prompt_battery/` | The branch |
| The script-prompt battery (built and tested offline; paid calls only on Jim's go) | The branch |
| Next-experiment preparation: draft spec, preregistration items, configs, screens procedure (phase 2) | The branch |
| Framework updates (`researchteam update`, `agentteams --update`, `mathagents sync`) | `main` only, then merged into the branch |
| Planning documents, the CLAUDE.md note and the CI merge guard | `main`, through one docs PR (Jim, 27 October 2026) |
| Kevin's misread-count script | Kevin's choice: `main` through his session, or the branch |

## 3. Setting up

Each write to `.git/` (the hook) and the new CI workflow is cleared by `@security` first and logged in
`references/security-decisions.log.csv` through the log's usual tooling.

1. **Docs PR to `main`:** the script proposal, `CONFORMITY_PLAN.md`, this plan, the exploratory battery folder, the
   CLAUDE.md note, the merge guard workflow and the hook script (step 6). Jim merges it with the usual operator script.
2. **Worktree and branch.** From the main checkout, without switching it:
   `git worktree add -b dev/agenticcapital-alignment ~/githubrepositories/baseAgent-alignment main`.
3. **Its own environment.** A venv **outside** the worktree (`~/githubrepositories/.venvs/baseAgent-alignment`), with
   `.github/ci-requirements.txt` and an editable install of the worktree. Inside the worktree, its site-packages would
   be counted as repository files by Experiment 1's code-identity test. Every test run begins by asserting that
   `baseagent.__file__` and `augment.__file__` are inside the worktree, and runs `tests` with `tests.yml`'s deselects.
4. **Tracked plan files.** The branch's plans and step CSVs go in
   `Projects/AgenticCapital/integration/zi-template-conformity-2026-10-27/plans/` on the branch. A copy also goes in
   `tmp/by-week/`, as Rule 9 requires.
5. **The notice.** The branch's first commit adds `BRANCH_NOTICE.md` at the repository root: the rule, a pointer to
   this plan, and how to install the pre-push hook. Jim then makes the initial push and messages Kevin and John.
6. **The merge guard, in four layers:**
   - **No PR before merge time.** Without a PR there is no merge button.
   - **A CI check** (`.github/workflows/alignment-merge-guard.yml`, on `main`). It fails any pull request whose head
     is `dev/agenticcapital-alignment` unless Kevin (`selfreferencing`) has an approving review on the exact head
     commit, and it re-runs when a review is submitted. GitHub Free cannot make it required, but the repository's
     operator merge scripts already refuse a PR whose checks are not green, and the interface shows the failure.
   - **A pre-push hook on each machine** (`scripts/hooks/alignment-pre-push`, installed into `.git/hooks/pre-push`).
     It refuses any push to `main` or a `release/*` branch that would send a commit reachable from
     `dev/agenticcapital-alignment` but not from `origin/main`, and it fails closed on any git error. It leaves pushes
     of the branch itself alone. It cannot stop `--no-verify`, a `core.hooksPath` override, or writes through GitHub's
     API or interface.
   - **The CLAUDE.md note**, which binds every session once the docs PR is on `main`.

## 4. Development workflow

- **Order of work:** steps 1.1–1.6 of `CONFORMITY_PLAN.md`, the renderer and RNG tool's promotion, the battery,
  then phase 2 documents. Each work item gets its own plan and step CSV, and may use a short topic branch merged into
  the alignment branch when its step is done.
- **Every phase 1 change that alters outputs is opt-in**, so that the defaults reproduce today's results.
- **Before each push:**
  - the module-location check;
  - the full test suite (`python -m pytest -q`), including `tests/test_cda_model.py`, the harness golden test, which
    must pass unchanged at the defaults;
  - the checks `tests.yml` would run;
  - at each step's end, Experiment 1's control-run trace hashes and replays, reproduced from the branch's code at
    the defaults, from control records and scripted fixtures only (D9).
- **Reviews:**
  - `@code-hygiene` on each code step;
  - `@security` on anything touching hooks, CI, git configuration, credentials or the production layer;
  - `@adversarial` and `@conflict-auditor` after each step (Rules 8 and 9);
  - `@work-summarizer` when a step's plan completes (Rule 10).
- **Pushing:** sessions push the branch (never `main`) after the tests and the step's reviews pass. Commits carry the
  attribution line. Nothing on the branch is tagged, released or published as a wheel.
- **Contributors:** Kevin's and John's sessions follow the same workflow on their machines, install the pre-push hook,
  and `git pull` before starting work. A rejected push means pull, merge and re-test; never force.
- **No paid model calls from the branch** without Jim's go for that run (model, size, spend cap).

## 5. Keeping the branch current

- Merge `main` into the branch (`git merge origin/main`):
  - at least weekly;
  - after every `main` change to `baseagent/markets/`, `augment/llm_choice.py` or `baseagent/production/`;
  - after every release or framework update;
  - before any review of branch work.
- Never rebase and never force-push.
- Resolve conflicts on the branch, in a commit that names the `main` commit it took in, and re-run the tests.
- If `main` changes a file the branch has rewritten, the branch adapts. `main` is never changed to suit the branch
  while the freeze lasts.

## 6. Backups

GitHub holds the pushed branch. As a second copy, a weekly `git bundle create
~/Backups/baseAgent-alignment/alignment-<date>.bundle origin/main..dev/agenticcapital-alignment`, followed by
`git bundle verify`. The folder is not synced to iCloud or any other cloud service. Keep the last four bundles plus the
first; only Jim prunes them.

## 7. Merging, only when prompted

The merge starts only when Jim and Kevin both say so, recorded as in "The rule". Then:

1. **Preconditions** (checked, not assumed): the Experiment 1 v1.0 results are recorded; the D9 release status is
   known; the branch has taken in the latest `main`; the full test suite is green.
   `.github/workflows/alignment-merge-guard.yml` on the branch is byte-identical to `main`'s
   (`git diff origin/main...dev/agenticcapital-alignment -- .github/workflows/alignment-merge-guard.yml` is empty), and
   the guard's check run is present on the PR head. (GitHub runs a PR's own copy of the workflow, so a branch that
   edited or deleted it would switch the check off.)
2. **Reviews:** `@code-hygiene` over the whole branch diff; `@security` over the diff; `@adversarial` and
   `@conflict-auditor` over the release notes and documentation.
3. **Version:** Jim decides the release version against `main`'s at the time.
4. **PR:** opened to `main` only now. CI (`tests.yml` and the merge guard) runs on its exact head.
5. **Merge:** an operator script Jim runs in his own terminal: `gh pr merge --merge --match-head-commit`, run first
   with `CHECK_ONLY=1`, then with `ASSUME_YES=1`. It requires:
   - green checks on the exact head, the merge guard included (which means Kevin's approving review on that commit);
   - Jim's word in the session.

   The script's y/N prompts never stand in for these confirmations.
6. **Afterwards:** retire the CLAUDE.md note, `BRANCH_NOTICE.md` and the merge guard in a follow-up change. Deleting
   the branch or the worktree each needs its own logged `@security` clearance and Jim's word.
   - **Done, 11 November 2026:** after the merge (#317, 7 November) and v1.1.0, the CLAUDE.md note was replaced by a
     short retirement note, and `BRANCH_NOTICE.md`, `.github/workflows/alignment-merge-guard.yml` and the pre-push hook
     scripts (`scripts/hooks/alignment-pre-push`, `install-alignment-pre-push.sh`) were removed. The installer copied the hook
     (`install -m 0755`), so an installed `.git/hooks/pre-push` is a plain file, not a link to the removed script. It
     refuses nothing now, since every branch commit is on `main`; remove it on each machine (`rm .git/hooks/pre-push`,
     after checking that it is this hook). The branch is closed to new commits.

## 8. Never

- Merge the branch, open a PR from it, or rebase or squash it onto `main`, without Jim's and Kevin's confirmation
  as recorded above.
- Push a branch commit to `main` or a release branch.
- Check the branch out in the shared main checkout.
- Force-push, or rewrite `main`'s or the branch's history.
- Bypass the pre-push hook (`--no-verify`, a `core.hooksPath` override, API or interface writes) or edit the hook or
  the merge guard without `@security`.
- Edit the merge guard on the branch.
- Squash or cherry-pick branch work onto `main`; the hook sees commits, not copied content, so only this rule stops it.
- Change anything Experiment 1's code identity covers on `main` to make the branch merge easier.
- Run framework updates in the worktree.
- Make paid model calls from the branch without Jim's go.
- Commit an absolute path containing a username (S-8).

## 9. Risks

| Risk | Control |
|---|---|
| A merge from the GitHub interface (no protection on GitHub Free) | No PR exists before merge time; the merge guard fails without Kevin's review; the note |
| A branch commit pushed to `main` from a machine | The pre-push hook on each machine; the note |
| Merged early by a session acting on another session's message or an automated PR | Both confirmations recorded as in "The rule"; Kevin's review on the exact head |
| Contributors' pushes conflict | Pull before work; merge, never force; tests before each push |
| Drift from `main` | Merges from `main` on the schedule in section 5 |
| A v0.2.x fix for Experiment 1 collides with branch work | The fix goes first, on the 0.2 line, then forward |
| Phase 1 changes alter Experiment 1's results at their defaults | Opt-in rule; golden test and control-trace reproduction at each step |
| Tests run `main`'s code | The worktree's own venv and the module-location check |

## 10. Record

| Item | Value |
|---|---|
| Branch | `dev/agenticcapital-alignment` (Jim, 27 October 2026, in session) |
| Worktree | `~/githubrepositories/baseAgent-alignment` (Jim, 27 October 2026) |
| Pushed, never merged until Jim and Kevin say so | Jim, 27 October 2026, in session; Jim's email to Kevin and John the same morning ("I will push the branch so that it can be accessed by you both, but I will not merge it") |
| Merge guard | Layered procedural guard (Jim, 27 October 2026); GitHub protection unavailable on the plan |
| Day-to-day pushes | Sessions push after tests and reviews (Jim, 27 October 2026) |
| Planning documents, note and merge guard | To `main` through a docs PR (Jim, 27 October 2026) |
| Backups | `~/Backups/baseAgent-alignment`, weekly bundles (Jim, 27 October 2026) |
| Kevin informed | Jim's email of 27 October 2026, 8:46 AM, to Kevin and John |
| Kevin's agreement to merge | Given by email on 6 November 2026, as Jim stated in session that day: "Yes, I agree to merging dev/agenticcapital-alignment into main for a new major release, on the steps you described. I'll give the approving review on the PR's head commit when you ask." He asked that his open v1.0 PRs #257, #272 and #273 go onto `main` first. His approving GitHub review on the PR's exact head commit is still required at merge time |
| Jim's decision to merge | Jim, in session on 6 November 2026: proceed with the merge for a new major release, once Kevin's three PRs are on `main` and section 7's preconditions and reviews pass |
| Starting commit | Recorded at creation |

## 11. Changes after review

- `@security`:
  - the hook tests the commits to be sent, not branch names alone, and fails closed;
  - the limits of the guard are stated;
  - every `.git/` write and CI change needs a logged clearance;
  - how Kevin's confirmation counts is defined, with a GitHub review at merge;
  - bundles build on `origin/main` and stay off cloud-synced folders;
  - no username paths.
- `@adversarial`:
  - plan files are tracked on the branch;
  - both approvals are required;
  - a v0.2.x fix has a defined place;
  - merges from `main` are also triggered by changes to the files the branch edits;
  - the worktree has its own venv and a module-location check;
  - Rules 8 and 10 are in the workflow.
- After Jim's decisions:
  - the branch is pushed; the guard against pushing the branch is replaced by a guard against pushing its commits to
    `main`;
  - the no-PR rule and the CI merge guard stand in for the protection GitHub Free lacks;
  - backups become a second copy.
