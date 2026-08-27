# Known Issue: Copilot custom-agent 30,000-character body limit

- **Slug:** `copilot-agent-body-limit`
- **Recorded:** 2026-08-27 (week 2026-W35)
- **Severity:** Low (inert on baseAgent's current execution surfaces)
- **Decision:** **Option A — Accept & document.** Track Option B as a conditional fix.
- **Plan:** `tmp/by-week/2026-W35/copilot-agent-body-limit.plan.md`

## Summary

GitHub's **Copilot custom-agent** surface caps an agent *body* at **30,000 characters**
(YAML front matter does not count). Team generation warns that two baseAgent agent bodies
exceed this limit. On the Copilot custom-agent surface GitHub may **truncate or reject** an
over-limit body; the other surfaces baseAgent actually uses are unaffected.

## Affected agents (verified 2026-08-27, body-only, front matter excluded)

| Agent | Body chars | Over 30k? |
|---|---|---|
| `.github/agents/orchestrator.agent.md` | ~51,833 | yes |
| `.github/agents/security.agent.md` | ~47,880 | yes |

> These counts are larger than the figures in the original generation warning
> (`orchestrator` 47,787; `security` 45,101) because both files have grown since. Both remain
> well over 30k. The measurement excludes leading YAML front matter, which does not count
> toward the Copilot limit.

## Why the risk is currently inert

baseAgent's agent team is driven via **Claude Code** and **Goose** (`.goose/recipes/*.yaml`),
neither of which imposes a 30k body limit. The repository ships `.github/copilot-instructions.md`
(a Copilot *instructions* file), but it does **not** use GitHub Copilot **custom agents** as an
execution surface. The truncation/rejection risk therefore does not affect any pathway currently
in use. Cross-surface bridges live under `references/bridges/` (e.g.
`copilot-vscode-to-claude`, `copilot-vscode-to-goose`) — they route Copilot to Claude/Goose
rather than executing the agent bodies as Copilot custom agents.

## Decision rationale (Option A)

Option A (accept and monitor) is chosen now because:

1. **No affected surface is in use.** The limit only bites on the Copilot custom-agent surface,
   which baseAgent does not run agents on.
2. **Option B is not safely executable in-repo today.** The oversized content sits inside
   `AGENTTEAMS:BEGIN/END` generated fences:
   - `orchestrator.agent.md`: the large `available_workflows` region.
   - `security.agent.md`: `threat_intelligence` and `security_rules_invariant`.
   CLAUDE.md forbids hand-editing fenced sections; the security bulk is the **constitutional
   Security Rules** and must not be extracted. Extraction can only be done through the
   `agentteams` reference-extraction generator (`@agent-refactor`), which is an operator/toolchain
   task, not an in-session edit.
3. **Constitutional-content safety.** Trimming (Option C) is discouraged because it risks
   stripping constitutional/security content; extraction that touches constitutional blocks is
   out of scope.

## Option B — the real fix, if Copilot custom agents are ever adopted

If baseAgent adopts GitHub Copilot custom agents as an execution surface, bring both bodies under
30k by **reference-extraction** of the large *non-constitutional cross-surface configuration
reference blocks* into files under `.github/agents/references/`, via `@agent-refactor` and the
`agentteams` reference-extraction path. Guardrails:

- **Do not** move constitutional content out of the body (Constitutional Core, Authority
  Hierarchy, the Security Rules invariant block).
- Route the change through `@agent-refactor` → `@security` → `@conflict-auditor` (fenced
  content is generator-owned; no manual fence edits).
- Candidate non-constitutional blocks to extract: orchestrator `available_workflows` (operational
  procedure), security `threat_intelligence` (threat snapshot / OSV report / control-to-test
  matrix).

## Monitoring trigger

Revisit this issue (and execute Option B) if either becomes true:

- baseAgent adds GitHub Copilot **custom agents** as an execution surface, or
- a downstream consumer reports truncated/rejected agent bodies on the Copilot surface.

## Cross-reference

Setup and unresolved-placeholder tracking lives in the repo-root `SETUP-REQUIRED.md`. That file
is wholly inside an `AGENTTEAMS` generated fence and is **not** hand-edited; this note is the
canonical record for the Copilot 30k body-limit known issue and is referenced from here rather
than the reverse.
