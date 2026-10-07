# Handoff ← agentteams: write-policy capability keys (PR #123) and MCP use by non-orchestrator agents (2026-10-06)

**From:** agentteams (for operator Jim) · **To:** baseAgent maintainers · **Date:** 2026-10-06
**agentteams state:** `main` at `f113f5d`, which includes PR #123 (`2f73596`) and the P5a PR #124
(`f113f5d`).
**baseAgent state when written:** branch `chore/wave-lean-zi-diagnosis`.
- `brief.json` sets `"privilege_profile": "confined"` and no `write_policy`.
- mathagents is pinned at `ba3abd1` (v0.2.3) in `pyproject.toml`.
- Pipeline agents are exported by `mathagents sync` (configured in `Projects/AgenticCapital/mathagents.toml`).

**Full reference:** agentteams `references/non-orchestrator-mcp.reference.md`.
**Update (later 2026-10-06):** baseAgent `main` has moved. See *Status update* at the end; it supersedes the pin
and pipeline-agent facts above.

## Summary

agentteams is turning "only the orchestrator writes" from instructions into mechanism. The mechanism is
opt-in, behind `write_policy: "orchestrator-only"` in the brief. mathAgents pilots it first (P5), and
baseAgent second. **baseAgent's brief doesn't set the switch, so PR #123 changes nothing here
today.** This handoff records what changed, what it will mean when
baseAgent turns the switch on, and where MCP servers fit.

## What changed in PR #123

**Worth knowing either way:**
- **`memory:` is now a capability key** (`CAPABILITY_FRONT_MATTER_KEYS`). Claude Code turns on Read, Write
  and Edit for a subagent with `memory`, whatever its `tools:` says. Under the switch the audit errors on
  it. Without the switch, `--update --merge` reports it only if a template declares it; **a `memory:` key
  added to an agent file by hand is not reported**, so review agent front matter for it. baseAgent has
  none today.

**Only under the switch**, for each non-orchestrator agent:

| Surface | Now an error |
|---|---|
| `.claude/agents` | Any `mcp__…` tool; any of `mcpServers`, `hooks`, `skills`, `memory`, `allowed-tools`, `capabilities`; a `permissionMode` other than `default`/`plan`; a front-matter key in a form the check can't read (`? key`, `<<:`, an anchored, tagged or escaped key) |
| `.goose/recipes` | Any extension other than `developer`/`analyze` (judged by the tools they grant) and `agentteams_readfs`. That includes `summon` and any operator MCP server |
| `.github/agents`, `.codex/agents` | The switch is refused at generation for Copilot and Codex (P4a key custody: no session sandbox to protect the ledger key) |

Generation under the switch also removes a legacy `allowed-tools:` line. Before #123, the generated Claude
`team-builder.md` kept `allowed-tools: Read, Edit, Write, Grep, Glob, Bash` beside its narrowed tools.

A survey of baseAgent's four surfaces on 2026-10-06 found **no** agent carrying any of the newly checked
keys, and no MCP configuration: no `.mcp.json`, no `mcpServers`, no Codex `mcp_servers`. Goose recipes use
builtins only.

## What turning the switch on will mean for baseAgent (pilot step two)

1. **Frameworks.** agentteams allows the switch only on Claude and Goose. baseAgent renders four surfaces
   (`.github/agents`, `.claude/agents`, `.goose/recipes`, `.codex/agents`). Since P5a (PR #124), set
   `write_policy_frameworks: ["claude", "goose"]`. The Copilot and Codex surfaces then render without the
   switch, outside the pilot's guarantee.
2. **Pipeline agents.** The synced mathagents agents at v0.2.3 predate D39 (released in mathagents
   v0.2.5): `.claude/agents/lean-prover.md` and `statement-formalizer.md` still declare
   `Read, Edit, Write, Grep, Glob, Bash`. Under the switch, adopted agents are audited, so these would be
   errors. Bump the mathagents pin to v0.2.5 or later (D39: no `edit`) through a reviewed upgrade PR before
   turning the switch on. Even then, D39 keeps `Bash` on four agents. An adopted agent's shell is only a
   **warning** under the switch, not an error. For the pilot's "no agent-held shell" rule, those agents
   should drop it; their commands go to the out-of-session runner as `command-request`s, run in the OS
   sandbox. D39 also leaves `lean-informalization` with `edit`, which is an error under the switch.
   baseAgent's `mathagents.toml` excludes it from the sync, but baseAgent keeps its own canonical
   `lean-informalization`. That copy declares `Read, Grep, Glob, Write, Edit` (`.claude/agents`) and
   `edit` (`.github/agents`), so it needs the same change before the switch is turned on.
3. **Runner and key.** Under the switch, an operator starts `agentteams --serve-requests` outside every
   agent session. It reads the ledger key from a 0600 file under the user's config directory. The
   orchestrator queues each proposal and command to it.
4. **`privilege_profile`.** Since P5a, the switch needs an explicit `confined` or `exclusive` profile.
   baseAgent's explicit `confined` qualifies.

## MCP servers for non-orchestrator agents: allowed, planned, held

| Server | Status |
|---|---|
| `agentteams_readfs` (Goose, read-only files) | **Allowed.** The only MCP server a non-orchestrator agent may carry under the switch |
| `agentteams_coordination` (Goose, cross-repo records) | **Refused** on non-orchestrator recipes, because it writes request and log files. When the brief sets `coordination_write_roots`, it goes to the orchestrator and, outside the switch, to repo-liaison |
| `agentteams_proposals` (P4c submit channel) | **Designed, not built.** Agents would submit proposals straight to the runner, and the orchestrator would approve by id from a receipt. It waits for the P5 cost measurement and @security |
| Domain servers (e.g. a Lean LSP server) | **Held.** The server process runs outside the sandbox, and some tools execute code |
| Third-party write-capable servers | **Refused.** Give agents application-specific capability through `proposal_gates`, `agent_policies.<agent>.commands`, `confined_programs` and `protected_paths` instead |

An MCP server on the **orchestrator** isn't checked by `AR_WRITE_POLICY`. A write-capable one there writes
past the proposal ledger, so prefer a confined command entry.

## Action items for baseAgent

1. **None required for #123 now.**
2. **Before the pilot:** bump mathagents to v0.2.5 or later (D39). Then decide how the multi-surface brief
   should take the switch, once the P5a branch merges.
3. **Don't add MCP servers to non-orchestrator agents** while the switch is planned. Route such needs
   through gates and command entries, or raise a request with agentteams.
4. `references/handoffs/to-mathagents/2026-10-05-orchestrator-mediation.md` describes the v0.2.1 state.
   This handoff is the agentteams side of the same norm, now enforced mechanically.

## Status update (later 2026-10-06)

Reported by the baseAgent session and checked against `origin/main`:
- baseAgent `main` is at `fb09d1d`, with mathagents pinned at **v0.2.6** (`6d784e9`).
- D39 is in. `lean-prover` and `statement-formalizer` declare `Read, Grep, Glob, Bash` on Claude, with no
  Edit or Write, and no pipeline agent holds `edit` or `agent` on any surface. **Prerequisite 2 (the
  mathagents bump) is done.**
- No `memory:` key in `.github/agents` or `.claude/agents`.

Still open, for the operator to decide before a pilot:
1. `write_policy_frameworks: ["claude", "goose"]`.
2. The four D39 `execute` agents dropping `Bash` in favour of `command-request`s to the out-of-session
   runner. This is an upstream mathAgents change to D39's scope, and is also before the operator on the
   mathAgents side.
3. baseAgent's own `lean-informalization` still declares `Write, Edit` (Claude) and `edit` (Copilot).
