# Handoff → agentteams: the Codex adapter emits a format Codex no longer loads (and the freshness loop cannot see it)

**From:** baseAgent (Codex integration for a collaborator) · **To:** agentteams maintainers — owner per
`references/provider-adapter-refresh.procedure.md`: `@framework-adapters-expert` · **Date:** 2026-09-29
**Status:** defect report with evidence. **Action needed:** update the Codex adapter, the shared-`AGENTS.md`
handling, the pinned-sync fidelity, the interop converter, the Codex MCP emitter, and the Codex watch.
Full analysis: baseAgent `Projects/CodexIntegration/01-codex-integration-research.md`.

---

## TL;DR

Codex now loads **custom agents** from `.codex/agents/<name>.toml` (required keys `name`, `description`,
`developer_instructions`) and **skills** from `.agents/skills/<name>/SKILL.md`. `frameworks/codex.py` still
emits flat `.agents/<slug>.md` files and states that "Codex has no user-authored persona-file format".
Codex does not load those files, and `.agents/` is write-protected in Codex's default `workspace-write`
mode. The provider-adapter freshness loop reports Codex as drift-free because it watches only the
`AGENTS.md` docs page and its snapshot has been `skipped` since 2026-08-31.

baseAgent has shipped a project-owned root `AGENTS.override.md` as a stopgap (Codex reads it instead of
`AGENTS.md`; Claude Code and Goose do not read it, and Copilot is unverified). It will be deleted, or folded
into an emitted fenced file, once the items below land (see item 2).

## Evidence base

- OpenAI Codex docs, read through their Markdown twins on 2026-09-29 (the HTML pages are client-rendered;
  a text fetch yields navigation only): `learn.chatgpt.com/docs/agent-configuration/agents-md.md`,
  `.../subagents.md`, `learn.chatgpt.com/docs/build-skills.md`, `.../config-file/config-basic.md`,
  `.../config-file/config-reference.md`,
  `.../agent-approvals-security.md`, index `learn.chatgpt.com/docs/llms.txt`.
  `developers.openai.com/codex/...` returns 308 to `learn.chatgpt.com/docs/...`.
- openai/codex `codex-rs/core/src/agents_md.rs` (main branch); latest release `rust-v0.159.0`.
- Runs in baseAgent on 2026-09-29 (agentteams `1.0.0rc7`): native `--framework codex` dry-run; interop
  `copilot-vscode → codex` rendered to a scratch directory; a real `--sync-init --pin copilot-vscode
  --frameworks copilot-vscode,claude,goose,codex` inside an isolated git worktree (discarded afterwards).

## Requested changes

1. **Codex adapter (`frameworks/codex.py`).** Emit custom agents as `.codex/agents/<name>.toml` from the
   canonical team (`name`, `description`, `developer_instructions` as a TOML multi-line string; optionally
   `sandbox_mode = "read-only"` for read-only roles). Stop emitting flat `.agents/<slug>.md` specialist files.
   Optionally emit selected procedures as skills (`.agents/skills/<name>/SKILL.md`). Open questions to
   settle against the docs: allowed characters in `name` (hyphenated slugs such as `conflict-auditor`), and
   the file-name vs `name` rule (`name` is authoritative).
2. **Shared root `AGENTS.md`.** Goose (bridge entry) and Codex/agents-md all target the root `AGENTS.md`.
   The baseAgent sync-init preview **replaced the Goose bridge entry** with Codex content. Add a collision
   guard for the shared file (as `multi_sync._reject_directory_collisions` does for directories), or render
   provider-scoped fenced blocks into one file, or emit the Codex entry as `AGENTS.override.md`, which only
   Codex reads. **Note:** baseAgent already has a project-owned, unfenced root `AGENTS.override.md`. If you
   choose the override option, please either emit it with AGENTTEAMS fences plus a user-editable region, or
   skip an existing unfenced file with a notice; never overwrite it silently. (An empty override also hides
   `AGENTS.md` from Codex, because Codex selects the file by existence before checking content.)
3. **Pinned-sync fidelity** (observed in the baseAgent worktree preview):
   - `.claude/CLAUDE.md`: the whole `## Project-Specific Rules` section (USER-EDITABLE, outside fences) was
     deleted (253 → 224 lines).
   - Bespoke adopted agents were rewritten rather than preserved verbatim: `wasm-wat-expert` lost
     `runCommands` from `tools:` and gained `user-invocable: false`; `lean-informalization` was also
     rewritten. The orchestrator's USER-EDITABLE notes were preserved, so the loss is specific to these
     paths.
   - `security.agent.md`'s project-specific region changed (3 → 9 lines); please confirm this is intended.
4. **Interop converter.** `copilot-vscode → codex` output has a **duplicate H1 in 39 of 39 files** (a title
   is prepended while the body keeps its own H1), and handoff edges are dropped (the routing map lists
   slug→source only). The same duplicate appears in the sync's Codex projection.
5. **Codex MCP emitter (`codex_mcp_emit.py`).** The calibration text relies on `suggest` and "every action
   requires approval". Current approval values are `on-request`, `never` or granular; `untrusted` is
   retired and `on-failure` deprecated; a version-controlled folder starts in "Auto" (`workspace-write` +
   `on-request`). Per-tool approval keys (`default_tools_approval_mode`, `tools.<tool>.approval_mode`) now
   exist. Provider keys are ignored in project `.codex/config.toml`.
6. **Codex watch (`frameworks/format_spec.py`).** The Codex `FormatSpec` watches only
   `.../agents-md` for `project_doc_max_bytes` and `mcp_servers`. Add the subagents and skills pages
   (tokens such as `developer_instructions`, `.codex/agents`, `SKILL.md`, `.agents/skills`); fetch the `.md`
   twins; move `mcp_servers` to the config/MCP page. The read-only freshness view on 2026-09-29 showed all
   six providers last fetched 2026-08-31 with state `skipped`, so the "no drift" result for Codex was not
   evidence.
7. **`references/codex-agent-infrastructure-expert.md`.** Add a delta row for custom agents / subagents; note
   that untrusted projects skip project instruction files (`agents_md.rs`, main branch) and that
   `project_root_markers` sets the walk root. Also note POLA: subagents inherit the parent sandbox, and CLI
   permission overrides are re-applied to children, so a custom agent's `sandbox_mode` is not a ceiling.

8. **Install pathway in the generated Goose bridge entry (security, slopsquatting).** The Goose bridge
   block rendered into baseAgent's root `AGENTS.md` tells an agent to run `pip install agentteams[research]`
   if the module is absent. agentteams is not published to PyPI, so an agent following that line installs
   whatever currently holds the name on PyPI. baseAgent's `@security` review flagged the same line as a
   HALT (Rule S-9, criterion 1) when it appeared in the new Codex entry file. Please change the emitted
   text to the sanctioned route (`pip install "researchteam[research] @ git+https://github.com/jlcatonjr/researchteam.git"`)
   and add a "never install agentteams from PyPI" note, in every template that emits this guidance.

9. **Generic bridge points to a memory-index path that does not exist in a copilot-vscode team.** The
   `--framework generic` bridge's `entrypoint.md` and `quickstart-snippet.md` send readers to
   `references/memory-index.json`; in baseAgent (and any `.github/agents`-output team) the index is at
   `.github/agents/references/memory-index.json`. The quickstart also suggests generating
   `.agentteams/canonical/`, which is absent here. Please derive both paths from the team's output
   directory.

## What baseAgent will do when this lands

Generate the Codex team with the fixed adapter; then, depending on the option chosen for item 2, either
delete the stopgap `AGENTS.override.md` or fold it into the emitted fenced file. Then initialize pinned sync
with `codex` in the framework set so a Codex collaborator's edits reconcile into the canonical team. Until
then, baseAgent uses the tool-neutral bridge (`--framework generic`, which writes no `AGENTS.md`) for its
roster, and the stopgap points to it.

## Status update (2026-09-29, later)

- **Implemented** in agentteams PR #66 (commit `0e0aafd`, by the agentteams-d8 session):
  - item 1 (custom-agent TOML);
  - item 2 (option chosen: skip existing project-owned or shared `AGENTS.md`/`AGENTS.override.md` with a
    notice; symlinked files are refused);
  - item 4 (the duplicate H1);
  - item 6 (the Codex watch);
  - item 7 (reference rows X5–X7).
- **baseAgent** generated the 39 `.codex/agents/*.toml` files. `AGENTS.override.md` **stays** as the Codex
  entry point and now points at them; the "delete or fold" plan above is superseded.
- **Still open:** item 3 (pinned-sync fidelity), item 5 (MCP approval values), item 8 (PyPI install line) and
  item 9 (bridge memory-index path), plus skills.
