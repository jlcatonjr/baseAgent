# Erratum to the agent-architecture guide: how the rules reach each provider

For Kevin (and John), 11 November 2026. This applies from baseAgent v1.1.0.

[`01-agent-architecture-guide.md`](01-agent-architecture-guide.md) says that `scripts/sync_project_rules.py` copies the
Project-Specific Rules to Copilot, Goose and Codex, and keeps the agent-availability table current. agentteams v1.1.0
does both itself, and the script is gone. Read the guide's mentions of the script this way:

| Where in the guide | Now |
|---|---|
| "Where the learning lives", standing rules: run `python3 scripts/sync_project_rules.py --write` | Run `agentteams --description brief.json --sync-project-rules`, and commit what it writes |
| "How things stay current", the rules on each provider | agentteams, on every update and on `--sync-project-rules`; `tests/test_project_rules_projection.py` checks them in CI |
| "How things stay current", the agent availability table | agentteams writes `references/agent-surface-matrix.md` with the projection |

Codex's entry file, `AGENTS.override.md`, now carries agentteams' reference block too: a pointer to the rules in
`.claude/CLAUDE.md` and a list of their titles, because a full copy would exceed Codex's 32 KiB budget. Nothing else in
the guide changes.
