# CodexIntegration — exposing baseAgent's agent architecture to OpenAI Codex

**Purpose.** Let a collaborator who works in OpenAI Codex use and contribute to baseAgent's agent team,
with correct Codex formatting and without regressing the Copilot, Claude and Goose surfaces.
Motivated by Kevin Vallier (GitHub `selfreferencing`, AgenticCapital).

| File | What it is |
|---|---|
| `01-codex-integration-research.md` | Verified Codex facts (2026-09-29), an audit of the agentteams Codex paths (native, interop, pinned sync, generic bridge), the formatting-assurance gap, the target architecture, and POLA notes |
| `../../AGENTS.override.md` | **Shipped:** the Codex-only root entry file (Codex reads it instead of `AGENTS.md`); stays as the entry point |
| `../../.codex/agents/*.toml` | **Generated** 2026-09-29 by agentteams (PR #66 @ `0e0aafd`): the 39 agents as Codex custom agents; never hand-edited |
| `../../references/bridges/copilot-vscode-to-generic/` | **Generated** by agentteams: tool-neutral bridge (roster, entrypoint, quickstart, hash manifest) that the Codex entry file points to |
| `../../references/handoffs/to-agentteams/codex-adapter-refresh.md` | **Filed:** the upstream fix request for agentteams |
| `references/bibliography.bib` | Sources |

**Current state.** Codex users get project instructions from `AGENTS.override.md` and can spawn the team's
39 agents as Codex custom agents from `.codex/agents/*.toml`, generated from the canonical
`.github/agents/<name>.agent.md` files. Still pending upstream: skills (`.agents/skills/`), the pinned-sync
fixes needed for a two-way sync loop, and handoff items 3, 5, 8 and 9.

**First step for a Codex collaborator.** Trust the repository in Codex, after checking that `.codex/` on your
branch matches `main`: only the generated `agents/*.toml`, with no `config.toml` and no other files. Codex may skip project instruction files in an untrusted project, so
the entry file cannot tell you this itself until you do.

**Next steps.** PR #66 merged as `95fbd77`; a regeneration from it is byte-identical to the committed
`.codex/agents/`. Regenerate (`--overwrite`) whenever `.github/agents/` or the Codex adapter changes.
`AGENTS.override.md` stays, since agentteams chose to skip project-owned entry files rather than overwrite
them (handoff item 2), and it is re-pointed rather than removed. Initialize pinned sync with `codex` in the
framework set once the sync-fidelity fixes (handoff item 3) land.
