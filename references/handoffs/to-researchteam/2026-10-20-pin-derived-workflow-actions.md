# Handoff to researchteam: SHA-pin the actions in the derived autosync workflow (2026-10-20)

From baseAgent (baseagent-bd), for researchteam's own session to review, apply and release; baseAgent does not push to
researchteam (cross-repository rule).

**Finding (baseAgent @security, 2026-10-20, re-enabling autosync):** `researchteam/scaffold/agentteams-sync-derived.yml`
references its actions by movable tags while holding `contents: write` and `pull-requests: write`:
`actions/checkout@v4`, `actions/setup-python@v5`, and the third-party `peter-evans/create-pull-request@v6`, which
receives a token that can write to the repository. Derived repositories copy this file once (it is scaffolded, not
Layer-2 synced), so the fix belongs in the template.

**baseAgent's local fix** (`.github/workflows/agentteams-sync.yml`, PR "ci: SHA-pin the autosync workflow's actions"):
- `actions/checkout@11d5960a326750d5838078e36cf38b85af677262` (v4; the pin baseAgent's tests.yml already uses)
- `actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065` (v5; same)
- `peter-evans/create-pull-request@c5a7806660adbe173f04e3e038b0ccdcd758773c` (v6.1.0, committed 2024-06-18; the `v6`
  tag resolves to it on 2026-10-20)

**Requested:** pin the same (or researchteam-vetted) SHAs in the scaffold and note in the derived-repo docs that
copies should be re-pinned on adoption. Check the S-10 age rule for any SHA you choose.

## Addendum (2026-10-20): autosync PRs get no CI (AUTOSYNC-PR-NO-CI)

A pull request opened by the scaffold's `peter-evans/create-pull-request` step with the workflow's `GITHUB_TOKEN`
triggers no other workflow, so derived repositories see autosync PRs with no checks (baseAgent #173). agentteams-d4
logged AUTOSYNC-PR-NO-CI. Requested for the scaffold and the derived-repo docs:

- the rule: an autosync PR is never merged without (a) the test workflow run on its exact head SHA with success, or
  (b) branch protection's required checks passing; a `security-review-required` PR also needs @security;
- a fix so CI runs by itself: open the PR with a GitHub App or fine-grained token (its events do trigger workflows), or
  have the workflow dispatch the derived repo's test workflow on the PR head and wait for it; meanwhile document
  close-and-reopen as the operator's way to trigger the checks.
