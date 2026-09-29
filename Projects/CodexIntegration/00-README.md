# CodexIntegration — exposing baseAgent's agent architecture to OpenAI Codex

**Purpose.** Let a collaborator who works in OpenAI Codex use and contribute to baseAgent's agent team,
with correct Codex formatting and without regressing the Copilot, Claude and Goose surfaces.
Motivated by Kevin Vallier (GitHub `selfreferencing`, AgenticCapital).

| File | What it is |
|---|---|
| `01-codex-integration-research.md` | Verified Codex facts (2026-09-29), an audit of the agentteams Codex paths (native, interop, pinned sync, generic bridge), the formatting-assurance gap, the target architecture, and POLA notes |
| `../../AGENTS.override.md` | **Shipped:** the Codex-only root entry file (Codex reads it instead of `AGENTS.md`) |
| `../../references/bridges/copilot-vscode-to-generic/` | **Generated** by agentteams: tool-neutral bridge (roster, entrypoint, quickstart, hash manifest) that the Codex entry file points to |
| `../../references/handoffs/to-agentteams/codex-adapter-refresh.md` | **Filed:** the upstream fix request for agentteams |
| `references/bibliography.bib` | Sources |

**Current state.** Codex users get correct project instructions from `AGENTS.override.md` and use the team
by reading the canonical `.github/agents/<name>.agent.md` files. Codex custom agents (`.codex/agents/*.toml`)
and a two-way sync loop are blocked on the agentteams fixes listed in the handoff.

**First step for a Codex collaborator.** Trust the repository in Codex (after checking that no `.codex/`
directory was added on your branch). Codex may skip project instruction files in an untrusted project, so
the entry file cannot tell you this itself until you do.

**Exit condition.** When agentteams emits a correct Codex team, generate the Codex surface with the
toolchain; then delete `AGENTS.override.md` or fold it into the emitted fenced file (per handoff item 2),
and initialize pinned sync with `codex` in the framework set.
