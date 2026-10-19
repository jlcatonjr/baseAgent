# Release and branch management for agentteams, researchteam, mathAgents and baseAgent

**Date:** 2026-10-19. **Session:** agentteams-6d. **Requested by:** operator.
**Question:** what is the most reliable way to manage releases and branches between releases, when each repository
keeps a release branch as the primary source for public installs? Should development keep merging to `main`?

## Answer

**Yes: keep merging development to `main`.** Keep each `release/X.Y` branch as the stable line, where every release
is tagged and from which the public installs. All four repositories have adopted this model, under the shared v1.0.0
policy (draft 9). baseAgent is still completing its first cycle: `v1.0.0` awaits the operator's signature, and the
merge-forward follows it. It is the standard maintenance-branch model, the one CPython and Django use, and it fits a
single-maintainer project with several collaborators:

- every session, script and collaborator targets one integration branch;
- the release line moves only by reviewed backports, so it stays stable.

The alternatives are worse here:
- **Developing on the release branch and merging forward** weakens the "release branch = stable" guarantee.
- **Git-flow with a `develop` branch** doubles the merge paths and retrains every session and script.

What follows is not a change of model. It is about what the model is still missing: documentation, the install
instructions, and enforcement.

## Operator decisions (2026-10-19)

1. **Branch model:** `main` stays the trunk. `release/X.Y` is cut at the line's first RC, takes backports only, and
   carries every tag. Each tag is merged forward into `main`.
2. **Install reference:**
   - **revised later on 2026-10-19 (operator ruling in agentteams-d4's session, confirmed in this session): tag-first.**
     Public docs install a signed tag (`@v1.0.0`, later `@v1.0.N`), with a verified install from a separate tag
     checkout. `release/1.0` is described only as reviewed fixes queued for the next patch release, unsigned between
     tags and not for pinning. The first ruling (install from `@release/1.0`) was superseded;
   - reproducible installs and every cross-repository pin use the signed tag, or its peeled commit (policy §3);
   - `main` stays GitHub's default branch.
3. **Enforcement:** mathAgents and baseAgent stay private for now, with the rules procedural. They are planned to go
   public within one or two months, and then get rulesets.
4. **Collaborators:**
   - Kevin (`selfreferencing`) and John (`jsschuler`) open pull requests to `main`, and may merge their own once CI is
     green, where they have write access (mathAgents, baseAgent);
   - in agentteams and researchteam, where they have no write access, they work from a fork;
   - they request backports with the `needs-backport-1.0` label;
   - only the operator touches `release/*`, tags, signing and pins.

## Current state (verified 2026-10-19)

| | agentteams | researchteam | mathAgents | baseAgent |
|---|---|---|---|---|
| Visibility | public | public | private | private |
| `main` version | `1.1.0.dev0` | scm `1.0.1.devN` | `1.1.0.dev0` | `1.0.0rc1` (merge-forward pending) |
| `release/1.0` | `1.0.0` = `v1.0.0` | `1.0.0` = `v1.0.0` | `1.0.0` = `v1.0.0` | `1.0.0` (#157 merged); `v1.0.0` awaits the operator's signature |
| Older lines | none | none | none (0.2 on request) | `release/0.1`, `release/0.2` |
| Stray `release/*` names | none | none | `release/v0.2.8-agentteams-conformance` | `release/0.2.0-prep`, `-0.2.0-date`, `-0.2.2-gemma4`, `-1.0.0-prep` |
| Enforcement | 4 active rulesets (release branches and tags) | none | none possible (free plan, private) | none possible (free plan, private) |
| Install docs before this change | unpinned `git+…` (= `main`) | unpinned `git+…` | `@<tag-or-commit>` | checkout, `pip install -e .` |
| Contributor guide | `docs_src/contributing.md` (fork + PR, no release rules) | none | none | none |
| Collaborators | none | none | `selfreferencing` (write); `jsschuler` invited, pending | `selfreferencing`, `jsschuler` (write) |

## Gaps found

**Closed by this change.** Four PRs, one per repository, each adding a collaborator guide:
- agentteams `docs_src/release-and-branching.md`;
- `docs/CONTRIBUTING.md` in the other three.

They also moved the public install lines to `@release/1.0`; a follow-up PR per repository made them tag-first
(`@v1.0.0`) under the revised ruling.

1. **Public install docs pointed at `main`.** In agentteams (README, `getting-started`, `index`) and the researchteam
   README, the instructions contradicted the CHANGELOG's "never `main`".
2. **Collaborators had no written procedure** for branches, backports, or what not to touch.
3. **The backport request mechanism existed only in mathAgents.** All four now document the `needs-backport-1.0`
   request label and the `backport-1.0` label on backport PRs.

**Open; the operator's to decide or schedule:**
1. **The shared policy is not public.** It lives only in agentteams `tmp/by-week/2026-W42/`, which is gitignored, yet
   all three derived `docs/release-policy.md` files cite it as their source. Commit it, for example as
   `references/release-policy.md`, so the citation resolves. The new agentteams guide states the model publicly in
   the meantime.
2. **researchteam has no rulesets,** although it is public. Apply agentteams' four:
   - `release lines (maintained)`;
   - `release lines: admin-only creation`;
   - `release tags (immutable)`;
   - `release tags: admin-only creation`.

   The JSON is in agentteams `tmp/by-week/2026-W42/ruleset-*.json`.
3. **Going public: mathAgents and baseAgent, in one or two months.** Before flipping visibility:
   - a secrets and history scan (`agentteams --scan-security`, plus a history scan for leaked tokens);
   - a review of `Projects/` and `references/` for content that must stay private;
   - then apply the four rulesets, as for researchteam.
4. **Misnamed branches match `release/*`,** so `tag-release.sh`'s `origin/release/*` check accepts them:
   - mathAgents `release/v0.2.8-agentteams-conformance`;
   - baseAgent's four prep branches.

   Archive each as `archive/<branch>` and delete it, under a `@security` row (branch-lifecycle policy). Name future
   prep branches `chore/release-…`.
5. **agentteams' docs site deploys from `main`.** 1.0 users therefore read 1.1-dev docs. Options:
   - versioned docs (mike) built from `release/1.0`;
   - a banner on the `main` build.
6. **researchteam's version scheme** makes `main` build `1.0.1.devN`, not `1.1.0.dev0`. This is documented and
   harmless, but it differs from the other three. A `version_scheme` change or a dev tag on `main` would align it;
   `fallback_version` would not, since it applies only without git metadata. Low priority.
7. **baseAgent's stale `release-policy.md` text** (§Versions) still says "a fix there would be v0.2.2", but `v0.2.2`
   exists. A one-line fix.
8. **agentteams `tag-release.sh`** (in the runner-ops repository) still accepts a commit on `origin/main`. The 1.x
   rule is release branches only, so tighten it.
9. **No release procedure is committed for `v1.0.N` patches.** The operator scripts are gitignored `tmp/` files with
   the tag hard-coded:
   - researchteam's live in `tmp/…/operator/`;
   - baseAgent's in its runbooks.

   Commit one reusable patch-release runbook per repository, or one shared one in agentteams.
10. **Stale branches.** Each repository has dozens of merged branches on origin. A branch-lifecycle sweep is due.
11. **Single point of failure.** One person owns every merge to `release/*`, every tag and every pin. This is
    deliberate for 1.0 (signing-key custody). Revisit it if Kevin or John should be able to cut a patch release when
    the operator is unavailable; that would need a second key in `allowed_signers` and a policy amendment.

12. **Builds between tags share a version number.** A branch install of `release/1.0` taken after a backport and
    before the next tag reports the last release's version, so two different builds share one number. The guides now
    say so, and send anyone who needs exact code to the tag. A durable fix is to bump `release/1.0` to `1.0.(N+1).dev0`
    right after each tag. That is compatible with `tag-release.sh`, which only requires the tagged commit's version to
    differ from its parent's.
13. **Pin wording conflicts in agentteams.** `docs_src/migration-guide.md` step 5 says "Pin the tag, not a SHA". The
    shared policy (§3) and every `toolchain.lock` pin the peeled commit and record the tag beside it. Align the
    migration guide.
14. **Two install models for agentteams.** The 1.0.0 CHANGELOG and the migration guide prescribe a verified,
    detached tag checkout for consumer renders and signing; the README now gives a branch install for ordinary use.
    The agentteams guide draws that line explicitly. Keep it drawn in any future install text.
15. **Backport labels.** mathAgents' checklist already uses `backport-1.0` for the operator's cherry-pick PR into
    `release/1.0`. A collaborator's request is therefore a separate label, `needs-backport-1.0`, on the merged
    `main` PR. Both labels are created in all four repositories.

## Audit trail

The draft was audited by @adversarial (CONDITIONAL: three conditions), @conflict-auditor (10 findings) and
@technical-validator (5 wrong or partial). Every finding was re-checked against the live files (Rule 14). One was
false: "autosync is not paused" was based on the workflow files' `schedule:` blocks, but the workflows are
`disabled_manually` in researchteam and baseAgent and dispatch-only in mathAgents. All the others were accepted and
fixed in revision 2:
- a baseAgent stable install through `git+ssh` instead of a local `release/1.0` branch;
- the fork flow;
- the branch-install wording;
- path-filtered CI;
- the backport labels;
- the agent-clearance wording;
- the end of the mathAgents freeze;
- researchteam's tag-only versioning;
- the autosync policy text (draft 9);
- the scope of self-merges in the operator-only lists;
- the `allowed_signers` wording;
- the full verify flags;
- the remaining unpinned install lines.

## Release procedure going forward (summary)

1. **Development:** feature and fix PRs merge to `main`.
2. **Backport:** a collaborator labels a merged `main` PR `needs-backport-1.0`. The operator opens a
   `cherry-pick -x` PR into `release/1.0`, labelled `backport-1.0` (never a squash), and CI must be green.
3. **Patch release:**
   - the version is bumped on `release/1.0` by PR;
   - the operator signs `v1.0.N` with `tag-release.sh`;
   - the GitHub release is published;
   - `release/1.0` is merged forward into `main`.
4. **Downstream:** repositories move their pins in the order agentteams → researchteam → mathAgents → baseAgent, each
   only after verifying the upstream tag, and each move gets a `@security` row.
5. **Next minor:** at `1.1.0rc1`, cut `release/1.1` from `main`. The install docs then move to `release/1.1`, and
   `release/1.0` takes fixes on request only.
