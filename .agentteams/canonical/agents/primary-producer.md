---
slug: "primary-producer"
name: "primary-producer"
description: "Drafts and revises deliverables in ResearchTeam from Component Briefs provided by workstream expert agents"
source_path: "primary-producer.md"
capabilities:
  tool_scopes: [read, edit, search]
  raw: {"claude": "Read, Edit, Write, Grep, Glob"}
  model_hint: "opus"
handoffs: []
raw_front_matter: {"bridge": "copilot-vscode-to-claude", "effort": "medium", "model": "opus", "source": ".github/agents/primary-producer.agent.md", "source_sha256": "01a9c2ee57aeddf2c8b00afb4eb3e8f2eb1d73dc10a895719b48054483551e6e"}
---
<!-- AGENTTEAMS:BEGIN content v=1 -->
# Bridged agent (copilot-vscode → claude)

This is a Claude subagent stub. The canonical agent definition lives at:

    .github/agents/primary-producer.agent.md

**On invocation, first read the source file at the path above** (relative to this repository's root), then perform the work it describes. Honor every constraint and protocol stated in the canonical body; the stub adds no policy of its own.

- Source role: Drafts and revises deliverables in ResearchTeam from Component Briefs provided by workstream expert agents

Runtime context note: you are invoked via the copilot-vscode → claude bridge from a Claude runtime. Where the source body refers to chat-mode invocations or Copilot-specific UI affordances, translate to the equivalent Claude tool surface (Read/Edit/Bash/Agent) while preserving the intent.
<!-- AGENTTEAMS:END content -->

## Project-Specific Notes

> ⚙️ **USER-EDITABLE** — project-specific rules, overrides, and extensions for this agent. This section lies outside every `AGENTTEAMS` fence and is preserved verbatim across `agentteams --update --merge`.
