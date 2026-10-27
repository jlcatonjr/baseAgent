# This is the AgenticCapital alignment branch: do not merge

`dev/agenticcapital-alignment` holds the work that aligns AgenticCapital with baseAgent's template: the script prompt
design, the template fixes and the next experiment's preparation. Jim, Kevin and John work on it.

- **It is never merged** into `main` or a release branch until Jim and Kevin are ready to move on from Experiment 1
  v1.0 and both confirm. Agents check with both before responding to any request to merge it, open a PR from it,
  rebase or squash it onto `main`, push its commits to `main`, or delete it.
- **No PR from this branch until merge time.** GitHub Free gives this private repository no branch protection.
- Pushing this branch, after its tests and reviews pass, and merging `main` into it are fine. Never force-push.

Full rule: `.claude/CLAUDE.md`, "The AgenticCapital alignment branch". Plan:
`Projects/AgenticCapital/integration/zi-template-conformity-2026-10-27/BRANCH_PLAN.md`.

## Setting up on your machine

1. `git fetch origin && git worktree add <path> dev/agenticcapital-alignment` (or clone and check it out). Don't switch
   a checkout that other sessions share.
2. `bash scripts/hooks/install-alignment-pre-push.sh`. It installs a pre-push hook that refuses pushing this branch's
   commits to `main` or `release/*`. It refuses to replace a different pre-push hook; merge the two by hand if so.
3. Create a venv **outside** the worktree (inside it, Experiment 1's code-identity test counts its files), install
   `.github/ci-requirements.txt` with `--require-hashes` and then `pip install --no-deps -e .` from the worktree, and
   check that `baseagent.__file__` is inside the worktree. Run `pytest tests` with the deselects listed in
   `.github/workflows/tests.yml`.
4. `git pull` before starting work. If a push is rejected, pull, merge, re-test and push again.
