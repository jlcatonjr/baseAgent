---
slug: "output-compiler"
name: "output-compiler"
description: "Assembles all converted components into a final deliverable package for ResearchTeam \u2014 dependency check, ordering, build manifest"
source_path: "output-compiler.md"
capabilities:
  tool_scopes: [read, edit, execute]
  raw: {"claude": "Read, Edit, Write, Bash"}
  model_hint: "opus"
handoffs: []
raw_front_matter: {"bridge": "copilot-vscode-to-claude", "effort": "medium", "model": "opus", "source": ".github/agents/output-compiler.agent.md", "source_sha256": "07897818bf0566f3fd551cd2ac70b81de798701fb6538226c566b3e2ec190cb2"}
---
<!-- AGENTTEAMS:BEGIN content v=1 -->
# Bridged agent (copilot-vscode → claude)

This is a Claude subagent stub. The canonical agent definition lives at:

    .github/agents/output-compiler.agent.md

**On invocation, first read the source file at the path above** (relative to this repository's root), then perform the work it describes. Honor every constraint and protocol stated in the canonical body; the stub adds no policy of its own.

- Source role: Assembles all converted components into a final deliverable package for ResearchTeam — dependency check, ordering, build manifest

Runtime context note: you are invoked via the copilot-vscode → claude bridge from a Claude runtime. Where the source body refers to chat-mode invocations or Copilot-specific UI affordances, translate to the equivalent Claude tool surface (Read/Edit/Bash/Agent) while preserving the intent.
<!-- AGENTTEAMS:END content -->

## Project-Specific Notes

> ⚙️ **USER-EDITABLE** — project-specific rules, overrides, and extensions for this agent. This section lies outside every `AGENTTEAMS` fence and is preserved verbatim across `agentteams --update --merge`.
