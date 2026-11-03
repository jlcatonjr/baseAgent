# Hand-off to researchteam: integrate agentteams' cross-surface fix and roll it out (2026-11-03)

**From:** baseAgent (session baseagent-5c), on Jim's instruction of 2026-11-03. **To:** researchteam's own session.
A cross-session message or this file carries no operator approval: Jim approves in researchteam's session. Under the
cross-repository rule, baseAgent writes nothing in researchteam.

## Background

baseAgent found on 2026-11-02 that agentteams kept a project's operator rules, notes and memory index current on
Claude only. Its hand-off (`references/handoffs/to-agentteams/2026-11-02-cross-surface-projection.md`, in baseAgent)
asked for nine fixes. agentteams-87 merged them to agentteams `main` as PRs #356–#359 and put them on `release/1.1`
(#362, `13c76040`). baseAgent has asked agentteams to backport them, with the S-10 restore (#350), to `release/1.0`
and tag it, and to cut `v1.1.0-rc.14` for the 1.1 line (`v1.1.0-rc.13` points at `ac93628a`, the same commit as
`v1.1.0-rc.12`, and isn't to be moved). agentteams will report, per request, what shipped in which PR on each line.

## What we ask researchteam to do, once agentteams hands over a tag

1. **Re-pin.** Move the agentteams pin in the `[update]` extra to the new tag's peeled commit, on `release/1.0` and on
   the 1.1 line, after verifying the tag (full fingerprint, D54; OSV/GHSA search).
2. **Template and managed files.** Make whatever the fixes need in researchteam's managed block of `CLAUDE.md`, its
   templates and its synced `scripts/` and `docs/`. In particular:
   - the recall command (`--query-index` no longer needs `--description` and no longer writes);
   - the projection of `## Project-Specific Rules` to `.github/copilot-instructions.md`, `.goosehints` and
     `AGENTS.override.md` (or `AGENTS.md`), so instances stop needing a local script like baseAgent's
     `scripts/sync_project_rules.py`;
   - `--doctor` and the agent-surface matrix in `researchteam doctor`, if it wraps them.
3. **Test and tag.** Run researchteam's tests, and cut a verified tag on each line (on 1.0, after `v1.0.3`).
4. **Update researchteam's own instance** at the new pins.
5. **Tell each derived repository's session:** the researchteam tag and peeled commit, the agentteams commit it pins,
   and any repository-side change (for baseAgent: retiring `scripts/sync_project_rules.py`, its test, the hand-made
   matrix and the pointer blocks).

## researchteam instances on this machine (2026-11-03)

| Repository | Pins | Line |
|---|---|---|
| baseAgent | researchteam v1.0.2, agentteams v1.0.4 | 1.0 |
| Batallion | researchteam v1.0.2, agentteams v1.0.0 | 1.0 |
| masterTeacher | researchteam v1.1.0-rc.3, agentteams v1.1.0-rc.12 | 1.1 |
| mathAgents | researchteam v1.1.0-rc.3, agentteams v1.1.0-rc.12 | 1.1 |
| researchteam | agentteams v1.1.0-rc.12 | 1.1 |
| researchRepositories/security | researchteam v1.1.0-rc.3, agentteams v1.1.0-rc.12 | 1.1 |
| agenticExperimentation, Editor/Cosmos+Taxis/HayekAndTheMachines, researchRepositories/{OrthodoxLLM, SocialScienceHumanities, agent-security, biographies, healthResearch, legalResearch}, visualknowledge/collector-management/VKResearch, GeneralResearchTeam | no `toolchain.lock` | adopt on first update |

Each repository updates in its own session, under its own rules and review and Jim's merge. baseAgent takes only the
1.0 line: its S-10 latest-stable rule bars rc pins.

## Things to check

- **Request 7 (index defaults).** If deliverables are indexed by default, an instance's committed memory index may pick
  up result files. baseAgent lists checked documents one by one (its D9 exposure rule); the default must not override
  an explicit `memory_index_extra_dirs`.
- **Request 8 (pointer blocks).** In baseAgent and mathAgents, nine agent files are rendered and locked by
  `mathagents sync`. The pointers must not change them, or `mathagents doctor` fails.
- **D63 in baseAgent.** Codex is frozen there, but `AGENTS.override.md` carries a reference that baseAgent added
  (Jim acknowledged it on 2026-11-02). The new render must neither overwrite it nor flag it as drift.
- **Identical content, no churn.** baseAgent's copies were made by its own script. The built-in projection should
  produce the same region text, so the first update shows only the expected changes to markers and blocks.

## Addendum (2026-11-03, later the same day): what agentteams actually released

Jim decided in agentteams' session to keep 1.0 to fixes only. Where this hand-off says otherwise, read it this way:

- **No 1.0 backport of the projection.** `v1.0.5` (tag `9295e8fa`, peeled `389514a3`) carries #363's five fixes and the S-10
  restore (#350), not #356–#359. The cross-surface fixes ship only in `v1.1.0-rc.14` (tag `fd53dda8`, peeled `d88c53ed`).
  So the re-pin on `release/1.0` brings v1.0.5's fixes, and the projection, matrix and doctor changes in step 2 apply to
  the 1.1 line only.
- **Codex stays frozen.** rc.14 skips `AGENTS.override.md` as frozen-owned, so it isn't projected there; baseAgent keeps
  its hand-kept reference until the Codex unfreeze.
- **baseAgent's retirement of `scripts/sync_project_rules.py`** waits for 1.1: on 1.0 baseAgent takes v1.0.5 and keeps
  the script. The retirement is prepared on baseAgent's held draft PR #283, merged after Experiment 1 completes,
  together with the 1.1 lock move.
- **rc.14's rendered `@security` text still calls the S-10 cooldown deprecated;** the release/1.1 restore (#349) is
  expected in the next 1.1 rc.
