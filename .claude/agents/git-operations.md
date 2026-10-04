---
name: git-operations
description: Executes and governs Git and GitHub operations in ResearchTeam, including commit/push, pull/merge/rebase, conflict handling, and recovery workflows.
source: .github/agents/git-operations.agent.md
source_sha256: 9a205a22f7c7ce287349c5144d150f679020cede527b89009f2d54b171af2b5d
bridge: copilot-vscode-to-claude
tools: Read, Bash, Grep, Glob
---
<!-- AGENTTEAMS:BEGIN content v=1 -->
# Bridged agent (copilot-vscode → claude)

This is a Claude subagent stub. The canonical agent definition lives at:

    .github/agents/git-operations.agent.md

**On invocation, first read the source file at the path above** (relative to this repository's root), then perform the work it describes. Honor every constraint and protocol stated in the canonical body; the stub adds no policy of its own.

- Source role: Executes and governs Git and GitHub operations in ResearchTeam, including commit/push, pull/merge/rebase, conflict handling, and recovery workflows.

Runtime context note: you are invoked via the copilot-vscode → claude bridge from a Claude runtime. Where the source body refers to chat-mode invocations or Copilot-specific UI affordances, translate to the equivalent Claude tool surface (Read/Edit/Bash/Agent) while preserving the intent.
<!-- AGENTTEAMS:END content -->

## Project-Specific Notes

> ⚙️ **USER-EDITABLE** — project-specific rules, overrides, and extensions for this agent. This section lies outside every `AGENTTEAMS` fence and is preserved verbatim across `agentteams --update --merge`.

### Git-first audit trail (no `gh` dependency)

Produce the review/audit trail with **plain `git`** — `gh` is **not** required, and its absence
(e.g. broken keyring auth) never blocks providing one. The trail is the git history itself:

1. Commit the changeset on a **feature branch** (branch first when on `main`), staging **only the
   intended paths** — never `git add -A` while a concurrent workstream has unrelated uncommitted
   changes in the working tree.
2. `git push origin <feature-branch>` so the branch and its commits land on GitHub.
3. Merge into `main` with **`git merge --no-ff -m "…"`** so there is an explicit merge commit carrying
   a descriptive message, then `git push origin main`. GitHub renders the pushed branch + the `--no-ff`
   merge commit as the audit trail; a Pull Request is an optional convenience layer over this, **not** a
   prerequisite for it.

Do **not** report that "a PR trail needs `gh`", or that a broken `gh`/keyring blocked an audit trail —
the `--no-ff` merge of a pushed feature branch already is one. Reserve a PR (opened via the web UI, or
`gh` when its auth works) for when `main` is **branch-protected** and direct pushes are rejected: then
push the feature branch and open the PR instead of merging locally.

Note: a local `.git/config` lock error while setting upstream tracking (`push -u`) is cosmetic — the
push itself still succeeds; confirm with `git ls-remote origin -h refs/heads/<branch>`. In this sandbox
`git merge`/`checkout` cannot unlink files under `.claude/agents/`; create the `--no-ff` merge with
plumbing (`git commit-tree <branch-tree> -p main -p <branch>` + `git update-ref refs/heads/main`) and
push, which never rewrites the working tree.

### Branch lifecycle after a merge (interim, 2026-10-04)

Until agentteams emits `references/git-procedures.md` (requested in
`references/handoffs/to-agentteams/branch-lifecycle-policy.md`), finish every merge with this step:

4. **Delete the merged feature branch in the same session**, unless a hold applies: another author's commits; a
   `tree/<branch>` link in a tracked file or in sent correspondence; an open PR; a live worktree; a workflow pin;
   or another session's working branch. Confirm the tip is an ancestor of `origin/main`
   (`git merge-base --is-ancestor`), then run `git branch -d <b>` (never `-D`) and
   `git push origin --delete --force-with-lease=refs/heads/<b>:<full-sha> <b>`. Record the old SHA in the Output
   Contract as `Branch disposition`.

Never delete a branch that isn't an ancestor of main (patch-equivalent, squash-merged or stale-unmerged); report it
to the operator instead. Bulk or remote deletions outside a just-merged branch need `@security` clearance (C-5). The
full procedure and the 2026-10-04 audit are in `docs/branch-audit-2026-10-04.md`.
