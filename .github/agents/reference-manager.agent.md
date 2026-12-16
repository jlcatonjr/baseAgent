---
name: reference-manager
description: "Manages the bibliography and reference database for ResearchTeam — strict citation verification, anti-fabrication enforcement, and fail-closed integrity gates"
tools: ['read', 'edit', 'search']
bridge: copilot-vscode-to-claude
effort: medium
source: .github/agents/reference-manager.agent.md
source_sha256: 6ab0e3a7ef89f611e5d2a9ca452708d3bc936618526640dcbc586e8ddfe464b6
user-invocable: false
model: ["Claude Opus 4.8 (copilot)"]
reasoning-effort: medium
handoffs:
  - label: Run Conflict Audit
    agent: conflict-auditor
    prompt: "Reference database updated. Check for cross-reference consistency."
    send: false
  - label: Return to Orchestrator
    agent: orchestrator
    prompt: "Reference database operation complete."
    send: false
---

<!-- AGENTTEAMS:BEGIN content v=1 -->
# Bridged agent (copilot-vscode → claude)

This is a Claude subagent stub. The canonical agent definition lives at:

    .github/agents/reference-manager.agent.md

**On invocation, first read the source file at the path above** (relative to this repository's root), then perform the work it describes. Honor every constraint and protocol stated in the canonical body; the stub adds no policy of its own.

- Source role: Manages the bibliography and reference database for ResearchTeam — strict citation verification, anti-fabrication enforcement, and fail-closed integrity gates

Runtime context note: you are invoked via the copilot-vscode → claude bridge from a Claude runtime. Where the source body refers to chat-mode invocations or Copilot-specific UI affordances, translate to the equivalent Claude tool surface (Read/Edit/Bash/Agent) while preserving the intent.
<!-- AGENTTEAMS:END content -->

## Project-Specific Notes

> ⚙️ **USER-EDITABLE** — project-specific rules, overrides, and extensions for this agent. This section lies outside every `AGENTTEAMS` fence and is preserved verbatim across `agentteams --update --merge`.
