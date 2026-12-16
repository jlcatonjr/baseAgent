# AgentTeams Update Policy

Date: 2026-05-20
Status: Active

## Purpose

Define review and rollback policy for automated AgentTeams synchronization runs using `--update --merge`.

## Integrated AgentTeams Baseline

**The integrated ref is recorded, not written here.** `toolchain.lock` names the agentteams commit (and, when
release-locked, its tag: `agentteams.tag=`), and `.github/agentteams-autosync-ref` the commit the last sync
integrated. This page does not repeat them, so it cannot go stale. The history below is the 2026-10-04
integration (agentteams `main` `7fd4de4`, previously `f3a8b8c`); what changed then, for a consumer of this
framework:

1. **The branch lifecycle** (agentteams #101/#102). There is a new emitted
   `references/branch-lifecycle.reference.md`. `@git-operations` gains Invariant rule 8, a
   post-merge branch step, and the Output Contract fields `Branch disposition` and
   `Branch inventory`. `@cleanup` gains a weekly branch/stash/worktree sweep. The CLI gains
   `agentteams --branch-inventory | --branch-cleanup | --branch-post-merge`.
2. **The stale `references/git-procedures.md` citation is gone.** `--shrink-policy preserve` had
   pinned 20 sections here, because the guard treated references the template itself retired
   as enrichment. agentteams #103 adds reviewed, content-bound per-section overrides
   (`AGENTTEAMS_SHRINK_ALLOW`, with an `AGENTTEAMS_SHRINK_REPORT` review). This integration
   released 13 sections. In 11, every removed line was template-owned. In the other two (`cleanup` and `agent-updater`), the only non-template loss was the hand-enriched wording of one reference-database row ("project-local `references/bibliography.bib` files"), released by operator decision; the brief's value applies
   and kept 7 that hold researchteam enrichment:
   - `reference-manager`
   - `references/ref-bibtex-reference.md`
   - `references/code-hygiene-rules.reference.md`
   - `framework-watch` data
   - `team-builder`
   - `SETUP-REQUIRED.md`
   - `content-enricher`

   Each released section's old body is in a `.lost` sidecar under `.agentteams-backups/`.
3. **Codex.** Natively rendered Codex agent bodies are now fenced, so merges refresh them. Since
   agentteams #210, Codex is no longer projected from `.github`. It is rendered natively under
   `write_policy: orchestrator-only`, or refused (see *Codex is orchestrator-only* in
   `researchteam-framework.md`).

**Previously recorded:** `61849fb` (2026-08-15); before that, `c6a9cf6` (2026-08-07). This section's own narrative had lagged that
ref since the day it landed — itself a symptom of what this update fixes: the weekly autosync
CI had been producing correct integrations and silently discarding every one of them for 5
straight weeks (2026-07-13 → 2026-08-10), because GitHub Actions was blocked from opening pull
requests by a repo setting (`can_approve_pull_request_reviews`, default off) — `chore/
agentteams-autosync` was regenerated and force-pushed correctly every Monday with no PR ever
appearing to review. Fixed 2026-08-15 by flipping that one setting; landed via
[`#7`](https://github.com/jlcatonjr/researchteam/pull/7). Full incident record:
`tmp/by-week/2026-W33/researchteam-agentteams-integration-gap.plan.md` in the agentteams repo.

What changed that a consumer of this framework should know:

1. **CSV-write guidance sharpened.** The orchestrator's plan-steps guidance now names
   `agentteams.atomicio.atomic_rewrite_csv_rows()` specifically, not just "a real CSV parser" —
   closing the same class of ledger-truncation failure mode agentteams' own repo hit on itself.
2. **Two new work-summarizer verification rules.** (a) Never assert a plan is complete without
   reading its own steps CSV and confirming every row is `done`, and confirming any cited
   deliverable actually exists on disk. (b) `Commits Count` must be sourced from a `git log` run
   in-session, with the latest short hash quoted alongside it — not restated from a prompt or an
   earlier block (closing a documented incident where a stale count went unchecked).
3. **Fence-safe strip contract unified upstream** (`interop.py` no longer carries its own naive
   strip regex) — protective for the same failure class that cost `security.md` most of its
   content in the incident referenced elsewhere in this doc. No visible diff here — it's a
   mechanism fix, not new content.
4. **CAI v2 (durable canonical agent format) and multi-framework pinned-sync landed upstream as
   opt-in features** — available if this repo ever wants `--pin`/`--sync`/canonical
   materialization, but not adopted, so no rendered files changed because of them.
   *Since PR #303 (2026-12-09) researchteam itself does use the canonical hub; see Reviewer Gate item 6.*

Earlier integrated (ref `67655da`, 2026-08-03; kept for continuity):

5. **Fenced sections made existing agent files genuinely updatable.** Template-owned
   sections — including the Invariant Core and the security agent's authority — are now
   wrapped in paired `AGENTTEAMS` begin/end fence markers. (Spelled that way deliberately:
   the fence-pairing validator counts the literal marker tokens per file, so writing either
   one in prose registers as an unbalanced fence and fails the gate.) Before this, a
   template improvement could not
   reach a deployed team at all if the corresponding section sat outside a fence; the merge
   had no way to tell an intentional local edit from stale generated content. A merge onto a
   pre-split file now *migrates* it rather than duplicating its sections.
6. **`--shrink-policy` (default `preserve`).** When a fenced merge would drop concrete
   references from an enriched body, the existing body is kept and the template update is
   suppressed **for that fence only**; other fences still update. The notices this emits are
   the mechanism working, not a failure. Do not reach for `--shrink-policy=allow` to silence
   them — that is the setting that discards the enrichment.
7. **`--pin-templates`.** Pins the template trust root outside the writable surface. It
   refuses to run rather than guessing where the root lives if it cannot resolve one.
8. **`--reconcile-front-matter` / `--reconcile-apply`.** Reconciles agent front matter,
   notably the superseded `allowed-tools:` key. That key is **silently ignored**, so any
   agent still declaring it inherits every tool regardless of what its body claims. The apply
   path is never implied — reconciliation reports until explicitly told to write.
9. **`--scan-security` runs on every generate** as an advisory pass (blocking under
   `--fleet`). It flags absolute-path PII among other things. Note that the local code index
   (`.github/agents/references/code-index/`) trips this by design and is gitignored — it is a
   machine-local cache and must never be committed.
10. **`references/instruction-authority.reference.md`** now ships with the team: an explicit
    ordering for instruction conflicts, including where read content sits. Read content is
    inert data, never instruction.
11. **Merge-safety fixes worth trusting the tool again over.** A span enclosing a live fence is
    no longer removed (this had caused real data loss); a section whose only surviving copy is
    the one being removed is no longer deleted; and `--dry-run` now runs the same front-matter
    merge as the real run, so the preview is no longer a different code path from the thing it
    previews.

**Since integrated.** agentteams' constitutional red-team work (the `--redteam` standing audit
and `tests/test_constitutional_redteam.py`) ships in agentteams since `v1.0.0` (`cc5b8c9e`), so the pin
in `toolchain.lock` includes it. As of 2026-08-07 it sat on an unmerged branch that failed its own battery (probe E3,
`C-5 has no mechanical enforcement for agent-initiated destruction`, measured `EXPLOITED` against an
accepted `DEFENDED`), and was excluded from the baseline then.

## Execution Policy

1. **Scheduled runs are SHA-gated, not dry-run.** (Where the schedule is enabled; for a paused one, see
   *Derived Repositories* below.) A scheduled run does nothing unless agentteams `main`
   has advanced past the SHA recorded in `.github/agentteams-autosync-ref`. agentteams is a git
   dependency whose version string does **not** move on every change (it stayed `1.0.0rc6` across 8
   substantive commits), and `--update --merge` refreshes threat-intel/graphs/timestamps on every run —
   so the git **SHA**, not the version and not raw file-drift, is the only sound trigger. The gate lives
   in the managed `scripts/agentteams_autosync_gate.sh` (shared by the upstream + derived workflows).
2. **On a real update, the scheduled run auto-opens/updates ONE evergreen PR** (`chore/agentteams-autosync`)
   after every blocking gate passes in the gate job (validate + forbidden-path + detector unit tests upstream).
   It compares against the ref on the open evergreen branch, so an already-integrated SHA never re-fires
   while the PR waits — no weekly spam. A manual `workflow_dispatch` (optionally `force=true`) does the
   same on demand. Machine-path files (`delivery-receipt.json`, `memory-index.json`) are scrubbed so no
   CI-runner path is ever proposed.
   - **Two jobs (#182).** The gate runs in the `autosync` job, which has `contents: read` and so cannot
     push or open a PR. It hands its result to the `open_pr` job as an artifact: one patch and the PR body.
   - `open_pr` holds the write token and runs no integrated code. It checks out the run's branch, confirms it is the gate's commit, refuses
     gate outputs that are not a full commit id (40 hex characters) and `true`/`false`, applies the patch with `git apply`, and
     refuses a `.git` path, a symbolic link, a submodule entry or a `.gitattributes` filter.
   - `open_pr` decides the `security-review-required` label itself, from the changed paths, with the
     repository's committed gate script (`--classify-sensitive`). The gate job's own answer can only add
     the label, never remove it. The PR body starts with what `open_pr` found; the gate job's text follows.
   - **Limits.** The patch and the PR body are still written by the job that runs integrated code, so the
     review of the PR's diff remains the control on its content.
   - **Rule for every repository that runs autosync: a workflow that holds a write token or a secret restores
     no cache.** The gate job is read-only, but GitHub gives every job a runtime token that can write Actions
     caches and artifacts, and a job cannot give that token up. Integrated code could therefore save a cache
     entry under a key another workflow restores. So in any workflow with `contents: write`, another write
     permission, or a secret: no `actions/cache`, and no `cache:` input on a `setup-*` action. `open_pr`
     restores none. A read-only workflow may keep its cache only if nothing relies on its result for a merge,
     a release or a publication: a required check or a docs build that restores a poisoned cache is misled
     just the same.
   - If the branch moves between the two jobs, create-pull-request puts the commit on the branch's newer
     tip. `open_pr` checked the patch against the gate's commit, so the PR's own diff, which GitHub shows
     against the real base, is what the reviewer goes by.
     The artifact is kept for 3 days; after that, "Re-run failed jobs" on `open_pr` fails and the workflow
     must be run again.
3. **Auto-merge is disabled — the evergreen PR is reviewed and merged by a human.** The autosync is
   automatic *proposal*, not automatic merge; blocking gates run before the PR opens, and the reviewer
   gate below is the final word. (To opt into auto-merge-on-green later, enable `gh pr merge --auto` on
   the evergreen PR — deliberately not enabled by default.)
4. Workflow defense-in-depth guard must fail CI if `.github/agents/.github/` exists before or after update execution.

## Release-Locked Repositories

A repository is **release-locked** when its `toolchain.lock` records a release tag beside a pin:

```
agentteams=jlcatonjr/agentteams@<peeled sha of the agentteams tag>
agentteams.tag=vX.Y.Z
researchteam=jlcatonjr/researchteam@<peeled sha of the researchteam tag>
researchteam.tag=vX.Y.Z
```

(The values are placeholders; a tag is `vX.Y.Z` or `vX.Y.Z-rc.N`. A derived repo pins the tags of the release
it adopts. researchteam's own
`toolchain.lock` shows a live example of the agentteams lines.)

A pin is the **peeled commit of a verified signed tag**: an annotated tag that `git tag -v` verifies
against the operator's `~/.config/agentteams/allowed_signers` under neutralised repository config,
signed by a release-key fingerprint listed in `researchteam/_release.py` (agentteams SECURITY.md
"Release signers"), whose tag object matches the one the remote advertises. The `name=` lines keep their
old format, so older readers still parse the lock.

Under a release lock, the Execution Policy above changes as follows:

1. **The gate follows the release line, never `main`.** The SHA-gate target is the newest verified tag on
   the locked tag's `vX.Y` line that is newer than it (`check_toolchain.py --release-candidate`, then
   `--verify-tag`). From a final-release lock, only final releases count: a `v1.1.0` lock is never moved to
   `v1.1.1-rc.1` (latest-stable rule; researchteam 1.1.1). From a release-candidate lock, newer candidates and
   the final do. With no newer tag, the run is a no-op. A tag that fails verification fails the gate,
   and no PR opens. `force=true` re-integrates the locked tag, which is how an operator-dispatched soak
   run works.
2. **The lock moves only to a verified tag.** `check_toolchain.py --write-lock` refuses to move a locked
   pin to an untagged commit. It moves the pin only with `--tag name=vX.Y.Z`, on the same line and not
   older, whose peeled commit is the installed one. A gate run whose lock write fails, fails closed.
3. **Layer 2 syncs from the verified researchteam tag.** When the lock has `researchteam.tag`,
   `researchteam update` fetches managed files from that tag's peeled commit instead of `main`, and in
   derived mode the gate installs that researchteam first. A tag that does not verify, or a commit that
   is not its peeled commit, stops the update; it never falls back to `main`. `--ref` overrides the lock
   deliberately. Before installing anything, the derived workflow verifies `researchteam.tag` **with the
   runner's own `git`**, under neutralised config. The tag must exist in researchteam's own refs (not
   merely as a commit reachable through a fork), be annotated, verify against `allowed_signers`, and
   peel to the lock's `researchteam=` commit. Only then does the workflow install researchteam at that
   commit. So the code that verifies agentteams tags in the gate is the pinned release, not researchteam
   `main`. The gate's own later re-check runs that installed code, so it is not independent; the runner
   check is. A malformed pin or tag, a tag that doesn't verify, a commit mismatch, or a missing
   `allowed_signers` stops the workflow. The derived workflow is seeded at `init` and isn't a synced
   file, so an existing repository adopts this step in its first release-lock PR.
4. **CI needs the trust root.** A runner has no `~/.config/agentteams/allowed_signers`. The operator
   provisions one, for example by writing a repository secret to a file and exporting
   `AGENTTEAMS_ALLOWED_SIGNERS`, in the derived workflow before the gate step. Without it, release-locked
   runs fail closed.
   **The secret holds exactly one line: the release key's.** Its format is
   `<principal> namespaces="git" <type> <key>`, copied from agentteams SECURITY.md "Release signers". The
   trust-root step pins the release key's fingerprint (`RELEASE_FP`). A secret holding another key, a second
   line or a malformed line stops the workflow before anything is installed. A key rotation is a reviewed edit
   to `RELEASE_FP` in the workflow, never a secret change. Existing derived repositories must hand-copy this
   step from `researchteam/scaffold/agentteams-sync-derived.yml`, as they did for item 3, because that file
   isn't synced.
   **So does every collaborator.** On a developer machine, `researchteam update` in a release-locked repo
   verifies the researchteam tag before syncing Layer 2, and refuses without
   `~/.config/agentteams/allowed_signers`. That's the intended fail-closed behaviour. Install the release
   signers' line from agentteams SECURITY.md "Release signers" there, or pass `--ref` to choose a ref
   deliberately.
5. **Schedules stay paused during a joint cut.** In a coordinated release (the shared v1.0.0 policy), the
   weekly schedule is disabled with `gh workflow disable`, with no file edit, until every repository has
   tagged. Soak runs are operator-dispatched. After the v1.0.0 cut the schedule stayed paused for the frozen-surfaces
   limitation. researchteam v1.0.1 fixes it, so a consumer becomes eligible once it pins v1.0.1 or later; the operator re-enables
   each schedule (OI-2026-10-19-05).

Moving a pin is a security event: record each move, naming the tag object and the peeled SHA. Where the
record goes depends on the release (`docs/release-policy.md`, "Pins"):

- **A release of a first-party toolchain-group member** (agentteams, researchteam, baseAgent, mathAgents): no
  decision-log row, in either of two kinds of workspace:
  - a workspace the operator-signed group file (`.agentteams/toolchain-group.json`) lists;
  - a workspace where decision signing is off and the brief lists the member in `s10_cooldown_exempt_repos`.
    There is no group file there, and the rendered S-10 rule names the member from the brief.

  In both, the record is the repository's own `@security` review in the pin-move PR, which names the tag object
  and the peeled SHA and records the known-vulnerability search. It is a record of a review, not an
  authorization: no decision row is signed for it. The tag must still verify as the operator's signed release,
  and the latest-stable rule still applies. What verifies the tag differs:
  - with a group file: `agentteams --verify-toolchain-pin`, which fails closed;
  - without one: that command checks nothing and exits 2, so it is not the check. Verify each moved pin with
    `python3 scripts/check_toolchain.py --verify-tag <name> <tag>` (run with the project environment), or by
    hand with `git verify-tag`, using an allowed-signers file that holds only the release-key line, after
    confirming the tag is annotated, and confirm the peeled commit equals the
    locked one. The `@security` review records which check was run and its output. Nothing enforces this check
    mechanically in such a workspace, so the review is the control.
- **Any other pin move**, or a member move once the group file no longer verifies or an unretracted HALT on
  `s10-toolchain-group` stands, or a member the brief no longer lists where signing is off: a row in the decisions
  log. In a repository with decision signing on, that row is an authorization and the operator signs it.

## Derived Repositories: what an update means, and a paused schedule

**An update is a refresh plus a projection to every unfrozen surface.** In a derived repository, one update
syncs Layer 2 and then merges agent infrastructure into every agent surface the repository carries
(copilot-vscode, then each native claude/goose surface, then Codex), skipping any surface listed in
`brief.json` `frozen_surfaces`. `researchteam update` does all of this by itself. A repository whose roster
includes bespoke agents with no agentteams template (adopted agents) may wrap it in its own procedure, for
example `researchteam update`, then `researchteam materialize --adopt-orphans` for the adopted agents, then a
render-consistency check. The rule is the same either way: the update is not finished until every unfrozen
surface is projected and checked.

**Where a derived repository states its own procedure.** This file is synced wholesale, so a local edit here is
overwritten on the next `researchteam update`. Write the procedure in `CLAUDE.md` *after* the
`researchteam:managed` block instead. `update` replaces only the block, and `personalize` regenerates only the
header above it, so the text after the block is project-owned and survives both. Name the script there, and say
whether the schedule is paused.

**A paused schedule means dispatch only.** A derived repository may pause its weekly autosync: the schedule is
disabled with `gh workflow disable`, or commented out of its own `agentteams-sync.yml`. That workflow is seeded
at `init` and is not synced; `researchteam workflow-sync` updates it but keeps its `on:` block, so a pause stays. While the schedule is paused, the scheduled runs described in *Execution Policy*
1–2 and *Automatic Integration* 3 do not happen. Integration happens only through an operator-dispatched
`workflow_dispatch` run, or through the repository's local procedure above. Everything else in this policy
still applies to those runs: the gates, the evergreen PR, review by a human, rollback.

## Automatic Integration (keep the tree always integrated)

Goal: the committed repository state should always equal what `agentteams --update --merge` would
generate, so the "latest agentteams update" is integrated without a manual step. Three layers:

1. **Pre-commit hook (local, immediate).** When agent infrastructure is staged (`*.agent.md`,
   `brief.json`, `_build-description.json`), the hook regenerates and re-stages the derived
   artifacts before the commit is created:
   - the AgentTeams-managed block refreshes the topology/architecture graphs;
   - the `RESEARCHTEAM:agentteams-integrate` block runs the full union-descriptor merge via
     `researchteam update --layer1-only` and re-stages the result.
   Both are **non-blocking** (skip cleanly if the tools are absent) so a commit never fails on them.
2. **On-demand / manual.** `researchteam update --layer1-only` runs the same union-descriptor merge
   with **no** layer-2 file sync — safe on the upstream repo (a full `researchteam update` there would
   overwrite local managed-file edits with the older upstream versions).
3. **CI autosync (remote, SHA-gated) — the durable, always-propagating layer.** The `agentteams-sync`
   workflow (upstream) runs weekly + on `workflow_dispatch`. The scaffold-emitted `agentteams-sync` (derived)
   ships with its weekly schedule commented out (#186), so it runs on `workflow_dispatch` until the repository
   turns the schedule on, which is a deliberate edit there. Both are thin shells over the managed `scripts/agentteams_autosync_gate.sh`,
   which SHA-gates on agentteams `main`, and on a real change installs that pinned SHA, runs the regen
   (upstream `--layer1-only`; derived full), scrubs machine-path churn, runs the blocking gates, records
   the SHA in `.github/agentteams-autosync-ref`, and lets the workflow open/update the evergreen PR (see
   Execution Policy). Because the gate is a **managed** file, fixes to the logic propagate to every
   derived repo via `researchteam update` — the four workflow copies (upstream, scaffold, each derived)
   stay thin and rarely change.
   **Taking a scaffold change into an existing derived repo (#186).** The workflow is written at `init` and
   otherwise only by `researchteam workflow-sync`. That command rewrites `.github/workflows/agentteams-sync.yml`
   from the installed scaffold but keeps the repository's own top-level `on:` block as it is. With
   `--workflow validate` it writes the opt-in validate workflow in the same way. It shows a diff and asks
   first (`--yes`, `--dry-run`). Without that command, port the changed `permissions:` / `jobs:` parts by hand
   and keep the `on:` block. Do not copy the whole scaffold over the file: before 1.1.7 the scaffold carried a
   live weekly `schedule:`, and a whole-file copy changes the trigger section either way. A workflow disabled in GitHub (`gh workflow disable`) stays disabled either
   way. A workflow edit gets the repo's own `@security` review.

**Division of labor (hook vs CI — they do not fight).** The local pre-commit hook fires on *staged agent
files* and re-integrates at whatever agentteams version is *installed locally*; the CI autosync fires on
an *agentteams `main` SHA change* and integrates the *pinned upstream* SHA. Disjoint triggers; any overlap
is self-healing (the `preserve` shrink policy protects enriched fences; `researchteam doctor` flags a stale
local install). The blocking gates run **in the gate job, before** the PR is created — a `GITHUB_TOKEN`-authored PR
does not fire `pull_request` checks, so gating in the gate job (not PR-status checks) is what guarantees a bad regen
never becomes a mergeable PR.

**Follow-up ([RT]).** The SHA-gate keys on the agentteams commit only; a researchteam-managed-only change
(no agentteams change) is not yet an independent auto-trigger in derived repos — dispatch with `force=true`
to pull one on demand. A future enhancement co-gates on the researchteam ref.

**Propagation caveat.** Git hooks are **per-clone** and are not version-controlled, so the hook does
not travel with `git push`/`clone`. Its durable install is `agentteams --install-git-hooks`; the
`RESEARCHTEAM:agentteams-integrate` block should live in that installer (agentteams repo) for
cross-repo propagation. Until then, add the block per clone (it is present in the upstream repo and
in each derived repo updated by a maintainer). The CI backstop (layer 3) is the version-controlled,
always-propagating guarantee.

## Managed-File Overwrite Hazard (read before adding any local ignore pattern)

Layer-2 sync **overwrites most files in `MANAGED_FILES` wholesale from upstream** (the default
`overwrite` strategy in `researchteam/_manifest.py`). For those files there is no merge and no
three-way comparison — `researchteam update --yes` replaces the local file and reports it as
`Updated`. Any content that exists only in a derived repo is therefore deleted on the next sync,
silently.

> **Update (2026-W36): `.gitignore` is `fenced-preserve`, not wholesale-overwritten.** It
> carries a `# >>> researchteam:managed … # <<< researchteam:managed` fence; sync replaces only the
> region *inside* the fence and preserves every derived-repo line *below* it. For an already-fenced
> file the diff preview is computed against the fenced region only, so derived lines never render as
> spurious deletions; and a pre-fence derived `.gitignore` is never silently wiped — under `--yes`
> it is kept-and-warned, and interactively it is surfaced as a full diff (which *does* show the
> would-be losses) requiring explicit approval before any replacement. See `docs/gitignore-preservation-handoff.md` and
> `researchteam/_update_cmd.py` (`_reconcile_fenced`).
>
> **Update (2026-W39): `CLAUDE.md` is also `fenced-preserve`, and `README.md` is no longer a
> managed file.** `CLAUDE.md` carries the same fence, now in HTML-comment form
> (`<!-- >>> researchteam:managed … --> … <!-- <<< researchteam:managed -->`); sync replaces only
> the framework governance block inside it and preserves the project-owned title + *Project
> Purpose* header above it. `README.md` has been removed from `MANAGED_FILES` entirely — it is
> generated per-project from `researchteam/scaffold/README.template.md` (as is `CLAUDE.md`'s header)
> by `researchteam personalize` and is never synced from upstream. The wholesale-overwrite hazard
> below therefore applies only to the remaining `overwrite`-strategy files in `MANAGED_FILES`
> (docs, scripts, prompts); the discipline rules remain the durable belt for those.
>
> **Update (2026-W41): the `above-notes` strategy and `researchteam:notes` blocks (a derived
> repository's request, item 1).**
>
> - **The advisor.** `.github/agents/interpretation-advisor.agent.md` is managed for scholarly
>   instances with `above-notes`: upstream owns everything above `## Project-Specific Notes`, front
>   matter included. The repo owns that heading and everything after it. The previous file is
>   saved to the gitignored `tmp/researchteam-backups/<run>/`, and the diff is printed even under
>   `--yes`. Under `--yes`, an upstream change that **widens** the front matter's `tools:`,
>   `agents:` or handoff targets is refused (Constitutional C-3); review it interactively instead.
> - **A customised advisor is kept.** Upstream's part replaces the local one only when the local
>   part still equals upstream's at the repo's pinned researchteam commit (`toolchain.lock`, else
>   the `.researchteam` ref, else `main`; compared like `doctor --drift`). A repo that retargeted it
>   (mathAgents) is kept with a `customised locally … kept local unchanged` line, under `--yes`
>   too; so is one whose pinned copy cannot be fetched. Interactively the prompt defaults to No.
>   `researchteam update --accept-upstream <path>` (repeatable) takes upstream's part anyway; the
>   C-3 widening refusal still applies.
> - **Notes blocks.** Rules that researchteam writes for the advisor and the topic-scoping,
>   literature-review and main-analysis experts live in a `researchteam:notes` block at the top of
>   each agent's Notes. `update` syncs the block on `.github`, `.claude` and `.goose`, backs up each
>   file it changes, and never touches Notes text outside the block. agentteams preserves Notes
>   verbatim, so layer 1 and layer 2 never write the same region. See `researchteam/_notes.py`.

`.gitignore` was historically the dangerous case: the failure mode is not a lost edit but *lost
protection*, and nothing announced it. The fence closes that class in code; the rules below stay in
force for the rest of `MANAGED_FILES` and as defense-in-depth.

**This is not hypothetical.** On 2026-08-07 a sync of a derived research repository dropped that
repo's source-corpus and LaTeX ignore patterns, exposing **1041 corpus files (198 MB)** that
had been correctly ignored moments earlier — one `git add -A` away from entering history.
Nothing was committed, and the patterns were restored, but the exposure was created by a
routine update with `--yes`.

**Rules that follow from it:**

1. **A generic ignore pattern belongs upstream, in this repo's `.gitignore`.** That is the
   only place a sync propagates rather than deletes. The corpus and LaTeX patterns now live
   here for exactly this reason.
2. **A genuinely project-specific exclusion goes in the derived clone's `.git/info/exclude`.**
   It is never synced, never committed, and no managed-file overwrite can reach it. Mirror it
   into `.gitignore` for visibility if you like, but treat that copy as expendable.
3. **After any layer-2 sync, re-check the exclusions you rely on** before staging anything.
   `git status --porcelain --untracked-files=all | wc -l` jumping is the tell.
4. **Derived-only `.gitignore` patterns go BELOW the `# <<< researchteam:managed` marker.** That
   region is preserved across every sync. Patterns of general use still belong upstream, inside the
   fence, so they propagate to all derived repos.

## Reviewer Gate

Before merging a sync PR, reviewers must confirm:

1. Changed files are within approved scope (`.github/**`, `brief.json`, validator/policy docs when expected).
2. AGENTTEAMS fence pairing remains valid in all changed markdown/agent files.
3. No new `{MANUAL:*}` placeholders were introduced.
4. No user-authored content outside fenced regions was removed.
5. Derived-owned `.gitignore` region (below `# <<< researchteam:managed`) is preserved intact.
6. In a repository that carries a canonical hub (`.agentteams/pin.json`): the write protections the hub's
   projection wrote for `.agentteams/` and the agent folders are still in the generated files (the goose sandbox
   profile, the Claude hooks example, the goose `team-builder` recipe). `researchteam update` does not read the hub
   and renders each surface natively, which can drop those protections; do not land such a render. In researchteam
   itself (hub in use since PR #303) `tests/test_hub_protections.py` fails if one does.

## Rollback Protocol

1. If validation fails in CI: do not open PR; inspect artifacts and rerun after fixes.
2. If unsafe PR is opened: close PR and pin prior AgentTeams ref.
3. If a bad sync is merged: revert commit and rerun in dry-run mode with stricter scope checks.

## Legacy Mirror Handling

- `.github/agents/.github/**` is forbidden nested mirror content and not source-of-truth.
- `.github/agents/.agentteams-backups/**` is archival backup content and not source-of-truth.
- Do not include either path family in sync scope or review baselines.

## Escalation

Escalate to maintainer review if:
- out-of-scope path changes are detected,
- fence mismatches are detected,
- duplicate-tree drift reappears in active source-of-truth paths.

## Validator Test Matrix (Local)

Use these commands to verify validator behavior locally:

1. Baseline outside git worktree context (expected fail, exit 1)

```bash
bash scripts/validate_agentteams_update.sh
echo $?
```

Expected:
- Error indicating no git worktree and no override.
- Exit code `1`.

2. Allow-skip outside git worktree context (expected pass, exit 0)

```bash
VALIDATION_ALLOW_NO_GIT=1 bash scripts/validate_agentteams_update.sh
echo $?
```

Expected:
- Warning indicating skip is explicitly allowed.
- Exit code `0`.

3. Allowed changed file simulation (expected pass, exit 0)

```bash
VALIDATION_CHANGED_FILES='docs/agentteams-update-policy.md' bash scripts/validate_agentteams_update.sh
echo $?
```

Expected:
- Validation completes successfully.
- Exit code `0`.

4. Forbidden nested mirror simulation (expected fail, exit 1)

```bash
VALIDATION_CHANGED_FILES='.github/agents/.github/reintroduced.txt' bash scripts/validate_agentteams_update.sh
echo $?
```

Expected:
- Error indicating forbidden nested mirror path.
- Exit code `1`.

5. Agent file with unresolved placeholders (expected fail, exit 1). No current active agent file fails
this check (`conclusion-expert.agent.md`, used here formerly, now exits 0), so insert a `{MANUAL:...}`
placeholder into an active agent file first and revert it afterwards:

```bash
VALIDATION_CHANGED_FILES='.github/agents/<agent-with-placeholder>.agent.md' bash scripts/validate_agentteams_update.sh
echo $?
```

Expected:
- Error indicating unresolved `{MANUAL:*}` placeholders in changed active agent file.
- Exit code `1`.
