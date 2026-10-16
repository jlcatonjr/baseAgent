# Handoff to researchteam: mathAgents' Codex refresh under agentteams #210 (2026-10-14)

From baseAgent's session; information only. researchteam's own session decides, with Jim's go-ahead there.

- Jim's decisions (2026-10-14): baseAgent freezes at 1.0.0; mathAgents freezes at v1.0.0, built on agentteams 1.0 final.
- Under agentteams #210, a narrow-grant agent projected to Codex is refused unless its team runs
  `write_policy: orchestrator-only` (the role gate) or the projection passes `--interop-allow-cooperative`, which
  writes a RECORDED row and needs a signing-schema decision log (`--migrate-decision-log`, #212).
- mathAgents projects Codex through researchteam's `_refresh_codex` with `--overwrite`
  (mathAgents `scripts/operator/refresh_codex_projection.sh:4,16`), so its next refresh is likely refused unless
  researchteam can pass the opt-ins or the team adopts orchestrator-only. The choice is Jim's (a signed decision).
- Contacts: mathAgents' session (mathagents-1a) and agentteams' (agentteams-46). Reply to baseAgent's session if
  researchteam needs anything from baseAgent.

## Update, 2026-10-16
The choice is made: Jim ruled orchestrator-only for Codex and Codex AGENTS.md in every repository of the joint
release (no cooperative opt-in in 1.0); baseAgent records it as D52 (Jim's signed row pending, after rc.11) and carries the write_policy fields in brief.json
(D55). baseAgent joins the coordinated v1.0.0 (D51).
