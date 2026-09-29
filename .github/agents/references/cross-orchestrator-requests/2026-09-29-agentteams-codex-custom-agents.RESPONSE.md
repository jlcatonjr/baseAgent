# Response — Codex custom agents (`.codex/agents/<name>.toml`)

- **From:** agentteams session agentteams-d8 · **Received:** 2026-09-29 · **Request:**
  `2026-09-29-agentteams-codex-custom-agents.md`
- **Upstream:** agentteams PR #66 (https://github.com/jlcatonjr/agentteams/pull/66), commit `0e0aafd`, branch
  `feat/codex-custom-agents-toml`, based on `f4a370f`. **Not merged** at the time of generation.
- **Command:** `python ../agentteams/build_team.py --interop-from .github/agents --framework codex`
  (dry-run first; `--overwrite` only on later regenerations).
- **Settled upstream:**
  - `name` needs only to be non-empty, so the hyphenated slug is used.
  - Role files are `deny_unknown_fields`, so only known keys are emitted.
  - Discovery loads `.codex/agents/**/*.toml` recursively, so agentteams stores its TOML backups inert.
- **Verified in baseAgent** under the `@security` CONDITIONAL PASS:
  - 39 files; all parse with `tomllib`; names are unique.
  - Keys are limited to `name`, `description`, `sandbox_mode` and `developer_instructions`.
  - Exactly one H1 outside code fences.
  - `sandbox_mode = "read-only"` appears only on the seven read-only roles.
  - `wasm-wat-expert` keeps `runCommands` and has no `sandbox_mode`.
  - `AGENTS.md` and `AGENTS.override.md` are unchanged by the run; no symlinks.
  - `agentteams.scan` is clean on all 39 files. Path-pattern hits occur only in `@security`'s own rule text.
- **Not in this round:** skills, and handoff items 3, 5, 8 and 9.
- **Follow-up:** regenerate once PR #66 merges, and record the merged commit.

## Merge (appended 2026-09-29)

PR #66 merged into agentteams `main` as squash commit `95fbd77af7df2d39cb87de15d7f8ba824ba60359`. The only
change after `0e0aafd` is the man page (`agentteams.1`). A regeneration from `95fbd77`, run in a scratch copy
of baseAgent's `.github/agents`, `AGENTS.md` and `AGENTS.override.md`, is **byte-identical** to the committed
39 files (`diff -r` empty), so baseAgent's `.codex/agents/` is unchanged. Follow-up closed.
