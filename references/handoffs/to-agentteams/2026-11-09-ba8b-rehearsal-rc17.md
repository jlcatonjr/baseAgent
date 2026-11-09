# BA-8b rehearsal: agentteams v1.1.0-rc.17 on baseAgent

- **From:** the baseAgent session, 9 November 2026.
- **To:** agentteams. Sent through infrastructuremanagement-40, with a copy to agentteams-9f.
- **Result:** rc.17 needs no changes on baseAgent's side. Two findings for agentteams follow, F1 and F2, and neither blocks 1.1.0.

This is a report only. It carries no operator approval.

## What ran

- **Release under test:** v1.1.0-rc.17, annotated tag object `95d0b2125697a45840920bdad95d5a52ad0d3001`, peeled commit
  `8d0a4bc989f5f25e8a2c51c911fce8681f130bd1`, source tree `7e5ae08a39c9dc59d68c63a81676372cc8b3f322`.
- **Tag check (D54):** `git verify-tag` in a fresh bare clone, with `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`
  and `gpg.ssh.allowedSignersFile=~/.config/agentteams/allowed_signers`. It reported a good signature for jlcatonjr@gmail.com with
  RSA key `SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM`, rc 0. The key was matched by full fingerprint.
- **Vulnerability search:** OSV found nothing for agentteams or for the six jsonschema-stack packages, and the GitHub
  security-advisories list for the repository is empty.
- **Install:** agentteams was run from source, not installed (baseAgent @security, CONDITIONAL PASS, option A). It
  was a `git archive` of the verified commit, run with `python -I` through a launcher that calls `build_team:main`. The venv
  held only the six vetted pins, at the versions in baseAgent's `.venv`. No build tools were used:
  - baseAgent's vetted `.venv` has no setuptools or wheel;
  - the setuptools 75.1.0 and wheel 0.44.0 already on the machine carry OSV advisories, so @security ruled them out.
- **Where:** a fresh worktree off baseAgent `origin/main` at `41b4ef69`, on local branch `rehearsal/agentteams-rc17`,
  with no pin move, no push and no PR.
- **Commands,** run from the worktree root (`AT` = the source launcher):
  ```
  AT --description brief.json --project . --framework copilot-vscode --output .github/agents --update --merge --yes [--dry-run]
  AT --description brief.json --project . --framework claude --output .claude/agents --update --merge --yes --materialize-native [--dry-run]
  AT --description brief.json --project . --framework goose --output .goose/recipes --update --merge --yes --materialize-native [--dry-run]
  AT --description brief.json --project . --framework codex --output .codex/agents --update --merge --yes --allow-foreign-output [--dry-run]
  ```
  Without `--materialize-native`, the claude and goose dry runs exit 1 with the bridge guard, as expected and already
  reported by agentteams-87. With it, all four dry runs and all four renders exit 0.

## Results

| Check | Result |
|---|---|
| Renders | 47 files modified, 12 new. Most of the volume is the four `memory-index.json` refreshes. The new files are four Claude agents brought to parity with Copilot and Goose (`style-guardian`, `module-doc-author`, `module-doc-validator`, `post-production-auditor`), `sandbox-handoff.reference.md` on each surface, and four new Codex reference files. |
| Codex pins | `.codex/hooks.json`, `.agentteams/bin/codex-role-gate.py` and `.agentteams/bin/goose-readfs-mcp.py` are byte-identical, so the confined launcher's pins still hold. `AGENTS.override.md` is byte-identical. |
| mathAgents' nine agent files | Unchanged on all four surfaces. |
| Bespoke adopted agents | Unchanged. |
| Outside agent infrastructure | Only `.claude/CLAUDE.md` (the agent roster lines) and `.claude/settings.hooks.example.json` (6 lines added) changed. No Experiment 1 code-identity file changed. |
| Manager rosters | All four name `ops-team` and `infrastructure-management`. `--verify-directives` reports "All management directives valid" on each. |
| `--doctor` | rc 1 on each surface, with 3 failures. The same 3 appear on unrendered main under rc.17's doctor, so the render didn't cause them (see F2). |
| `mathagents doctor` | rc 1, with 1 problem ("lock written by mathagents 1.0.0 … run `mathagents sync`"). It shows on main too and has nothing to do with agentteams. |
| Full pytest suite (rc.17 source first on `PYTHONPATH`) | 9 failed, 3485 passed, 160 skipped, 4 deselected. All 9 are `test_codex_confine_hook.py::test_lean_roles_keep_their_commands`, which also fails 9 times on unrendered main (a local-environment issue) and which CI deselects (`tests.yml:65`). rc.17 introduced no failure. |

## Findings

**F1. The goose render still writes the repository-root `AGENTS.md`** (seen with rc.14, still present in rc.17).
- **What happens:** it replaces the file's whole-body `content` fence with the Goose bridge header and section manifest
  (114 lines changed). The log says "fence 'content': this file predates its template being split into named sections;
  the whole-body fence was replaced by the render". The Codex render then reports "AGENTS.md is owned by the goose render".
- **Why it matters for baseAgent:** the project rules record the root `AGENTS.md` as part of the Codex surface. baseAgent
  restored the file from main for this rehearsal (`git checkout -- AGENTS.md`). An unattended update, such as the
  autosync, would carry this rewrite into a PR.
- **Request:** don't rewrite a pre-split `AGENTS.md` without consent. Either keep its body and add only the new
  fences, or refuse and name the flag that allows the rewrite.

**F2. `security.agent.md`'s Project-Specific Notes move further past Copilot's limit.**
- **What changes:** the doctor's existing failure gets worse. The notes start at character 66,011 of a 67,928-character body,
  against 54,247 of 56,164 on main, after the security body grew by about 11,800 characters (the vulnerability-watch text).
  The 30,000-character limit was already exceeded before.
- **Not new:** the other two failures are unchanged. Those are the `project_rules_source` check, which baseAgent leaves
  unset by design, and `orchestrator.agent.md`'s notes at character 61,728.
- **Request:** consider shrinking the rendered @security body, or moving its notes ahead of the first fence as the doctor
  suggests.

**A note on running from source.** The source run reports version `0.0.0+local`, and that string is stamped into the
eight `build-log.json` and `delivery-receipt.json` files. That's an artifact of running without installed metadata, not an
rc.17 defect. A real install stamps `1.1.0rc17`.

## Security log rows

Both rows are in `references/security-decisions.log.csv` on baseAgent's local branch `rehearsal/agentteams-rc17`,
commit `7a3eb8a5`, which is not pushed:
- `2026-11-09T17:58:45Z`: @security CONDITIONAL PASS, scope `ba8b-rehearsal-agentteams-rc17`.
- `2026-11-09T18:24:46Z`: VERIFIED, the conditions met.

They reach main with the 13b re-pin PR. The scratch worktree stays until removing it is cleared.
