# Handoff → agentteams: the v1.0 line still renders the deprecated S-10 cooldown

**From:** baseAgent (operator Jim; prepared by session baseagent-f3) · **Date:** 2026-10-31 · **Toolchain:** agentteams
`v1.0.4` (`f43a8bc3`), researchteam `v1.0.2` (baseAgent PR #275, merge `57473a8f`)
**To:** agentteams maintainers, who own `agentteams/templates/universal/security.template.md` and the `release/1.0` line.
**Status:** a request with evidence. baseAgent doesn't patch generated files or push to agentteams (cross-repository
rule, 2026-10-07).

## 1. What baseAgent sees

- `release/1.0` carries the 2026-10-26 deprecation of the 14-day cooldown (`e365b154`, PR #300), and v1.0.4 was
  tagged from it.
- The 2026-10-29 operator ruling reverses that deprecation (`1ec3a632`, PR #332: 14-day cooldown, latest stable only,
  scan-detected remediation carve-out). As of 2026-10-31 it is only on agentteams `main`, in no tag: it is not on
  `release/1.1` or `release/1.0`, and v1.1.0-rc.12 still carries the deprecation (corrected by agentteams-09; an
  earlier draft said "the v1.1.0-rc tags"). Neither release branch has a backport, and the plan
  `s10-cooldown-latest-stable-carveout` lists none.
- The 2026-10-30 fleet update rendered v1.0.4 into baseAgent: `.claude/agents/security.md`,
  `.github/agents/security.agent.md` and `.goose/recipes/security.yaml` now say "The package-release cooldown is
  deprecated (operator ruling, 2026-10-26)". Jim confirmed on 2026-10-31 that the 2026-10-29 ruling is the one in force.
- `.codex/agents/security.toml` (Codex, frozen for 1.0) still has the pre-2026-10-26 text. It has the cooldown, but
  neither the latest-stable rule nor the carve-out.
- Every derived repository that took the 2026-10-30 fleet update, on the v1.0 line or v1.1.0-rc.12 (about 48 repos,
  per agentteams-09), presumably has the same outdated
  text. baseAgent has checked only itself.

## 2. Request

1. Backport `1ec3a632` (the S-10 / S-VM template text and whatever it depends on) to `release/1.0`, and tag a
   verified v1.0.5, so that the v1.0 fleet's re-render carries the 2026-10-29 rule.
2. Say whether the frozen Codex surface will be re-rendered or left as it is for 1.0.

## 3. What baseAgent does meanwhile

- An interim section in `.claude/CLAUDE.md` Project-Specific Rules says the 2026-10-29 ruling governs and the rendered
  deprecation text doesn't apply. It is removed once the rendered S-10 carries the 2026-10-29 text.
- baseAgent's own references (the CI workflow and requirements comments, `docs/operator/install-0.2.md`, D54) already
  match the 2026-10-29 rule and are unchanged.
- Conflict-log entries S10-2 and S10-3 stay open until the re-render lands.
