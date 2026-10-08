# Handoff ← agentteams: the MCP catalogue (PR #150) (2026-10-07)

**From:** agentteams (for operator Jim) · **To:** baseAgent maintainers · **Date:** 2026-10-07
**agentteams state:** `main` at `8a10134`.
**baseAgent state when written:** `main` at `e95b7ff`. `brief.json`: `privilege_profile: "confined"`, no
`write_policy`, no `mcp_servers`, no `mcp_catalog`.

This note is informational. It follows the 2026-10-06 handoff on write-policy capability keys and non-orchestrator MCP.

## What it means for baseAgent

- **Nothing changes by default.** The brief opts into no catalogue server.
- **If baseAgent renders with an MCP token** (`claude:mcp` or `goose:mcp` in `--target-host-features`),
  the next `--update` adds `agentteams-recall` and `agentteams-gitread`:
  - for Claude, to the inert `.claude/mcp-servers.agentteams.json`;
  - for Goose, as recipe extensions for the agents whose roles use them (orchestrator, navigator,
    work-summarizer, security, conflict-auditor, code-hygiene, git-operations).
  - They can be left out with `"mcp_catalog_exclude": ["agentteams-recall", "agentteams-gitread"]`.
  - The Copilot-to-Goose bridge (`bridge:copilot-vscode-to-goose:mcp`) does not add them by itself. Its recipe
    copies the servers listed in the Claude render's `.claude/mcp-servers.agentteams.json`, so they appear there
    when the Claude render used `claude:mcp`.
- **The gate hook change** (`gh pr merge` asks first) arrives with the next update of the hooks.

## What agentteams added (PR #150, merged 2026-10-07 at `285722f`; follow-up #153 at `8a10134`)

A **catalogue of foundational MCP servers** (`agentteams/templates/mcp/`). Every team can draw on it.

| Server | What it is | When it appears |
|---|---|---|
| `agentteams-recall` | First-party, read-only queries of the team's memory and code indexes. It never rebuilds an index and writes nothing. | On by default **only** when the render sets an MCP host-feature token (`claude:mcp`, `goose:mcp`, `codex:mcp`) |
| `agentteams-gitread` | First-party, read-only git history (log, show, diff, blame, status). It runs git isolated from repository config that could run programs or reach the network. | Same as above |
| `github-read` | GitHub's official server (v2.0.1), read-only | Only if the brief lists it in `mcp_catalog`; emitted **inert** |
| `github-write` | The same server limited by an exact tool list (no merge, no file or repository deletion, no fork), scoped to the orchestrator and git-operations | Same as above |
| `fetch` | The reference web-fetch server | Opt-in and inert. Upstream can reach local and internal addresses, so it is meant to sit behind a blocking egress proxy |

Related changes:
- **New brief fields:** `mcp_catalog` (opt-ins), `mcp_catalog_exclude`, `pr_management`.
- **Two new opt-in agents,** `pr-manager` and `pr-notifier`, are added when a GitHub server is opted into or `pr_management` is true. Neither merges. `pr-notifier` has no shell.
- **`agentteams --serve-mcp {recall,gitread}`** is the launcher the two first-party entries use. It runs `agentteams` from PATH in the directory the MCP client starts it in; gitread refuses to run anywhere but the work-tree root.
- **The constitutional gate hook** now routes `gh pr merge` (and the REST merge endpoint) to the operator for approval. A team receives it with its next `--update`; afterwards a `gh pr merge` run through a Claude Code Bash call prompts first.

## Before any catalogue server is activated

Activation is always an operator act, and nothing is activated by a render. agentteams' @security set this
checklist (agentteams `references/non-orchestrator-mcp.reference.md` §5b):
- compare the pinned binary's `tools/list` with the entry's tool list (for `github-write`, its exact `--tools` list);
- fill the entry's `pin.digest` (release sha256 or image digest). A GitHub server is not activated without it;
- `fetch` only with `--proxy-url` pointing at a proxy that refuses private, loopback and link-local addresses;
- making `github-write` live is constraint-relaxing (Rule 15) and needs the operator's signature in a governed workspace.

## References

agentteams `CHANGELOG.md` (feat: MCP catalogue); API pages `docs_src/api-reference/mcp-catalog.md` and
`mcp-servers.md`; `references/non-orchestrator-mcp.reference.md` §5b.
