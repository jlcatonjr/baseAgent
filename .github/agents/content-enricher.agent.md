---
name: content-enricher
description: "Fills in default template placeholders and underdeveloped sections in generated agent files for ResearchTeam using the project's source materials"
tools: ['read', 'edit', 'search']
bridge: copilot-vscode-to-claude
effort: medium
source: .github/agents/content-enricher.agent.md
source_sha256: 2ff237a293a35cdc7430393cbefcd0af2e3d7b5ffc87aef0206f1e7f697fe7c3
user-invocable: false
model: ["Claude Opus 4.8 (copilot)"]
reasoning-effort: medium
handoffs:
  - label: Validate Enriched Content
    agent: technical-validator
    prompt: "Content enrichment complete. Verify that filled-in values are technically accurate against project source files."
    send: false
  - label: Return to Orchestrator
    agent: orchestrator
    prompt: "Content enrichment complete. All auto-fillable placeholders have been resolved."
    send: false
---

<!-- AGENTTEAMS:BEGIN content v=1 -->
# Bridged agent (copilot-vscode → claude)

This is a Claude subagent stub. The canonical agent definition lives at:

    .github/agents/content-enricher.agent.md

**On invocation, first read the source file at the path above** (relative to this repository's root), then perform the work it describes. Honor every constraint and protocol stated in the canonical body; the stub adds no policy of its own.

- Source role: Fills in default template placeholders and underdeveloped sections in generated agent files for ResearchTeam using the project's source materials

Runtime context note: you are invoked via the copilot-vscode → claude bridge from a Claude runtime. Where the source body refers to chat-mode invocations or Copilot-specific UI affordances, translate to the equivalent Claude tool surface (Read/Edit/Bash/Agent) while preserving the intent.
<!-- AGENTTEAMS:END content -->

## Project-Specific Notes

> ⚙️ **USER-EDITABLE** — project-specific rules, overrides, and extensions for this agent. This section lies outside every `AGENTTEAMS` fence and is preserved verbatim across `agentteams --update --merge`.
