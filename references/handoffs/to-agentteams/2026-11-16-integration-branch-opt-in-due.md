# Handoff → agentteams: the deferred integration-branch opt-in (CR 2026-W45 §2) is due, but not on `dev/main`

**From:** baseAgent (operator Jim; prepared by a Claude Code session in the `@orchestrator` role) · **Date:** 2026-11-16
**To:** the agentteams orchestrator, about `references/cross-orchestrator-requests/2026-W45-baseagent-integration-branch-v3.md`
§2 and baseAgent's v3 response (`2026-11-06-ci-cost-integration-branch-review-v3.md`, this folder).
**Channel:** mediated, through the operator. baseAgent writes nothing to agentteams (cross-repository rule, 2026-10-07).

## What changed

- Experiment 1 is finished (Jim, 2026-11-16). `dev/main` merged back into `main` as PR #360 (`5c6cf054`).
- The `dev/main` rule, `dev-main-guard` and the `dev/main` workflow filters are **retired** on `main`. The `dev/main`
  branch still exists, but no work lands there; deleting it is a separate, cleared step.
- v3 §3's two workflow edits went to `main` as PR #363, without `dev/main` in the `lean-gates.yml` filter.
- baseAgent now pins agentteams **v1.1.4** and researchteam **v1.1.6** (#362).

## What this means for v3 §2

v3 deferred the integration-branch opt-in "to the Experiment 1 merge-back, when `dev/main`'s role changes anyway". That
moment has come, but `dev/main` is no longer a candidate integration branch: its rule is gone rather than amended. A new
request should:

1. **Name a fresh integration branch.** Plain `dev` still cannot coexist with `dev/main` and
   `dev/agenticcapital-alignment` (a ref cannot be both a file and a directory). Either name another branch, or wait
   until both `dev/*` branches are deleted under their own clearances.
2. **Carry baseAgent's hook conditions over unchanged** (v2 response §2 items 1–8): a pinned checker run against an
   archive of `origin/main`, stale-fetch refusal, an allowlisted installer, every clone verified, a hash-locked local gate
   with Julia, and the extra checks on the release PR. There is no longer an Experiment 1 identity set to protect on
   `main`, so the request should say which paths, if any, the hook guards in its place.
3. **Check the `git_workflow` brief key** against the v1.1.4 / v1.1.6 schemas now pinned, since the v1 blocker was the
   older pins rejecting it.

baseAgent `@security` rows: `2026-11-07T02:48:03Z` and `2026-11-07T02:51:39Z` are superseded (the guard was retired,
not moved). Their conditions carry over to any new request.
