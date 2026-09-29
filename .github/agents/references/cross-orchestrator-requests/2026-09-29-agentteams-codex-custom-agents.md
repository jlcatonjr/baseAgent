# Cross-Orchestrator Request — emit Codex custom agents (`.codex/agents/<name>.toml`) from the canonical team

- **From:** baseAgent `@repo-liaison` (operator-directed, 2026-09-29 / 2026-W40)
- **To:** agentteams `@orchestrator`; owner `@framework-adapters-expert` (per
  `references/provider-adapter-refresh.procedure.md`); `@security` for the review
- **Status:** REQUEST. To be authored, tested and committed under agentteams governance. baseAgent does not
  edit `../agentteams`.
- **Operator decision (2026-09-29):** the Codex agent infrastructure is to be fixed **in agentteams** and then
  generated into baseAgent, not built as a baseAgent-local generator.
- **Evidence and full defect list:** baseAgent `references/handoffs/to-agentteams/codex-adapter-refresh.md`
  (items 1–9) and `Projects/CodexIntegration/01-codex-integration-research.md` (§1 verified Codex facts, §3
  audit). This request makes item 1 the primary deliverable and gives it acceptance criteria.

## Why

A collaborator (Kevin Vallier) uses Codex. Codex loads custom agents from `.codex/agents/<name>.toml` and
skills from `.agents/skills/<name>/SKILL.md`. On agentteams `main` (checked at `f4a370f`),
`frameworks/codex.py` still emits flat `.agents/<slug>.md` files, which Codex does not load. So baseAgent's
39-agent team is invisible to Codex as agents. The collaborator can only read the canonical files by hand,
through baseAgent's stopgap `AGENTS.override.md`.

## Primary deliverable (handoff item 1)

Codex adapter emits one TOML file per agent:

```toml
name = "conflict-auditor"
description = "Detects logical conflicts across deliverables, agent documentation, ..."
sandbox_mode = "read-only"          # only for agents whose declared tools are read-only
developer_instructions = """
...the canonical agent body, with Copilot-only mechanics translated...
"""
```

Requirements:

1. **Source** is the canonical team (`.github/agents/*.agent.md` for a copilot-vscode team). Emit by native
   generation and by interop (`--interop-from .github/agents --framework codex`). **Bespoke adopted agents
   are included and preserved** (`wasm-wat-expert`, `lean-informalization`): their body is carried
   verbatim, and their declared tools are not narrowed or widened.
2. **Required keys** are `name`, `description` and `developer_instructions`, with `developer_instructions`
   as a TOML multi-line string. The emitted file must parse with Python `tomllib`. Escape any `"""` or
   backslash sequences in agent bodies correctly. `name` is authoritative over the file name. Use the
   hyphenated slug; if the docs or source restrict `name` characters, settle that and record it in
   `format_spec.py`.
3. **Translation, not copying.**
   - `handoffs:` becomes a "hand off to" section naming the target custom agents.
   - `tools:` becomes a stated **self-imposed limit**, because Codex does not enforce Copilot tool grants
     (POLA: a non-enforcing host).
   - AGENTTEAMS fences and USER-EDITABLE Project-Specific Notes are both carried into the instructions.
   - The output has no duplicate H1 (handoff item 4).
4. **`sandbox_mode = "read-only"`** for agents whose canonical `tools:` contain no write or execute tools
   (the auditors, `@security`, `@adversarial`, `@conflict-auditor`, `@technical-validator` and
   `@code-hygiene`, for example). Emit **no** `model`, provider or approval keys. The emitter's comment and
   the reference doc must say this is a default, **not a ceiling**: subagents inherit the parent sandbox, and
   CLI permission overrides are re-applied to children.
5. **Stop emitting** the flat `.agents/<slug>.md` specialist files for Codex. Skills
   (`.agents/skills/<name>/SKILL.md`) are optional in this round; `recall` and `citation-audit` are the
   obvious first candidates.
6. **Shared-file safety** (handoff item 2):
   - Never overwrite root `AGENTS.md` (Goose bridge entry) or baseAgent's project-owned, unfenced
     `AGENTS.override.md`. If one exists, skip it with a notice.
   - Never touch `.claude/CLAUDE.md`'s Project-Specific Rules or any bespoke persona file.
7. **Watch** (handoff item 6): the Codex `FormatSpec` also watches the subagents and skills pages, through
   their `.md` twins, for tokens such as `developer_instructions`, `.codex/agents`, `SKILL.md` and
   `.agents/skills`.

## Acceptance criteria (agentteams tests, then a baseAgent dry-run)

- Unit tests in agentteams cover:
  - TOML round-trip through `tomllib` for bodies containing `"""`, backslashes, a non-ASCII character and
    fenced code;
  - the required keys;
  - unique names;
  - `sandbox_mode` present only for read-only roles;
  - no provider, model or approval keys;
  - no duplicate H1;
  - the no-overwrite guard for `AGENTS.md` and `AGENTS.override.md`.
- A dry-run against baseAgent produces:
  - **39** `.codex/agents/*.toml` files (the 39 canonical agents, bespoke included);
  - **zero** writes to `AGENTS.md`, `AGENTS.override.md`, `.claude/`, or `.github/agents/`.
- The CHANGELOG entry and `references/codex-agent-infrastructure-expert.md` are updated (handoff item 7).

## Secondary (same handoff; welcome in this round, not required)

- Item 3: pinned-sync fidelity.
- Item 5: current approval values in the MCP emitter.
- Item 8: the PyPI install line in the Goose bridge block (security; slopsquatting).
- Item 9: the generic bridge's memory-index path.

## What baseAgent does when this lands

1. Record a `@security` clearance for the bulk file generation.
2. Run the fixed adapter; commit `.codex/agents/*.toml`.
3. Validate that every file parses and that the count is 39.
4. Update `AGENTS.override.md` to point Codex at the custom agents rather than at hand-reading.
5. Update `Projects/CodexIntegration/01-codex-integration-research.md` §5.2.
6. Log the response here as `…codex-custom-agents.RESPONSE.md` and in `adjacent-repos-coordination-log.csv`.

Nothing in `.codex/` is hand-authored in baseAgent in the meantime.

## Status (appended 2026-09-29)

- **IMPLEMENTED** upstream in agentteams PR #66 (commit `0e0aafd`, not yet merged), by the agentteams-d8
  session. The earlier "invisible to Codex" statement describes the state before this.
- **baseAgent side:**
  - step 1 (security clearance) is done: CONDITIONAL PASS, conditions 1–7 verified;
  - steps 2–5 are done: 39 files generated, all parse, count checked, `AGENTS.override.md` re-pointed,
    research note §5.2 updated;
  - step 6 is done in the same commit: this status note, a `RESPONSE.md` and the log line.
- **Pending:** regenerate from merged agentteams `main` once PR #66 merges.

- **Merged** (appended): PR #66 is on agentteams `main` as `95fbd77`; a regeneration from it is
  byte-identical, and the pending item above is closed. See the RESPONSE.
