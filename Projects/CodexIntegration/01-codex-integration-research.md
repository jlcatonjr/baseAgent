# 01 — Codex integration for baseAgent: verified facts, an audit of agentteams' Codex paths, and the target architecture

**How should baseAgent expose its agent architecture to a collaborator who works in OpenAI Codex, so the
collaborator can both *use* the team and *contribute* to it, with correct formatting and without
regressing the Copilot / Claude / Goose surfaces already in place?**

- **Project:** baseAgent — `Projects/CodexIntegration/`
- **Motivating collaborator:** Kevin Vallier (GitHub `selfreferencing`), AgenticCapital, who works in Codex
- **Date:** 2026-09-29
- **Status:** RESEARCH + AUDIT + DESIGN. It changes no generated agent infrastructure. It ships one
  project-owned Codex entry file (`AGENTS.override.md`, §6) and one handoff to agentteams (§7).
- **Written for:** baseAgent maintainers and agentteams maintainers.

---

> ## ⚠ SCOPE & HONESTY BANNER
>
> **Codex facts** (§1) come from official OpenAI documentation and the openai/codex source, fetched on
> 2026-09-29 by `@research-analyst`. The docs pages were read through their Markdown twins (`<page>.md`),
> because the HTML pages are client-rendered and a plain text fetch returns only navigation. The source
> file cited is `codex-rs/core/src/agents_md.rs` on the `main` branch; the latest release at the time was
> `rust-v0.159.0` (2026-09-29), and `main` may differ from the released binary. Rows marked UNVERIFIED are
> open. This report went through `@adversarial`, `@technical-validator` and `@security` before it was committed (see the
> revision log).
>
> **Audit facts** (§2–§4) were produced in this repository on 2026-09-29: agentteams dry-runs, an interop
> render into a scratch directory, and a real `--sync-init` run inside an **isolated git worktree** that was
> discarded afterwards. Nothing in the working repository was changed by those runs.
>
> **Guardrails honored:** no edits to `brief.json`, no hand-edits to AGENTTEAMS-fenced generated files, no
> writes to the agentteams repository (cross-repo work is handed off, §7), no destructive `--overwrite`.

---

## 0. Summary

1. **Codex now has real per-agent and per-procedure formats**: custom agents as TOML files in
   `.codex/agents/<name>.toml`, and skills as `.agents/skills/<name>/SKILL.md`. As of this audit (before the
   Update at the end of this note), agentteams' Codex adapter predated or missed this and still emitted flat `.agents/<slug>.md` files, which **Codex does not load**. Fixed upstream in PR #66; see the Update.
2. **Every agentteams path that emits a Codex team is currently defective** for baseAgent: native generation, interop,
   and the pinned multi-framework sync (§2–§3). The sync path would also regress existing surfaces.
3. **agentteams' formatting-assurance architecture (the provider-adapter freshness loop) did not catch
   this.** Its Codex watch looks only at the `AGENTS.md` docs page, and its snapshot is stale (§4).
4. **The one surface Codex reliably loads is the root instruction file**, and Codex prefers
   `AGENTS.override.md` over `AGENTS.md` in the same directory. baseAgent's root `AGENTS.md` is generated
   and shared with Goose, and its content is Goose-specific. A project-owned root `AGENTS.override.md`
   gives Codex correct instructions without touching the Goose surface (§5–§6).
5. **The durable fix belongs in agentteams** (§7). Until the pinned-sync fixes land, the collaborator contributes by editing
   the canonical Copilot-format team in `.github/agents/`, which every other surface is generated from.

## 1. Verified Codex facts (2026-09-29)

| # | Fact | Source (T1 unless noted) | vs. agentteams' Aug-2026 research |
|---|---|---|---|
| 1 | Instruction discovery, project tier: Codex walks from the project root (marker `.git`, configurable via `project_root_markers`) down to the working directory. In **each directory** it checks `AGENTS.override.md`, then `AGENTS.md`, then `project_doc_fallback_filenames`, and uses **at most one file per directory**. | `learn.chatgpt.com/docs/agent-configuration/agents-md.md`; `agents_md.rs` | Supported; `project_root_markers` is new detail |
| 2 | Files from different directories are concatenated root-first, so deeper files effectively override. Global instructions (`$CODEX_HOME`, default `~/.codex`) are joined to project instructions with a separator. | same | Supported |
| 3 | `project_doc_max_bytes` defaults to **32 KiB, combined** across project docs; the file that crosses the budget is truncated with a warning. | same; `agents_md.rs` | Supported (docs disagree internally; source settles "combined") |
| 4 | In a project Codex treats as **untrusted**, project instruction files are not loaded. Whether "untrusted" includes never-yet-trusted projects is **UNVERIFIED**. | `agents_md.rs` (main branch) | New |
| 5 | **Custom agents:** one TOML file per agent in `.codex/agents/` (project) or `~/.codex/agents/` (personal). Required keys `name`, `description`, `developer_instructions`; any `config.toml` key may also be set (e.g. `model`, `sandbox_mode`). The docs warn the format "may evolve". Allowed characters in `name` are **UNVERIFIED**. | `.../subagents.md` | **Changed** — contradicts "no user-authored persona-file format" |
| 6 | Subagents run when asked, or when `AGENTS.md`/skill instructions request it. They **inherit the parent's sandbox policy**, and in the CLI the parent's live permission overrides are re-applied to the child **even if the custom agent file sets different defaults**. | same | New; bears on POLA (§5.3) |
| 7 | **Skills:** a directory with `SKILL.md` (YAML front matter `name`, `description`), optional `scripts/`, `references/`, `assets/`, `agents/openai.yaml`. Repo skills are scanned from `.agents/skills` in every directory from the working directory up to the repo root. | `.../build-skills.md` | Surface supported; location is new detail |
| 8 | Project config `.codex/config.toml` loads **only in trusted projects**; provider keys (`model_provider(s)`, base URLs, profiles, `notify`, …) are **ignored** in project config and belong in the user's `~/.codex/config.toml`. | `config-file/config-basic.md`, `config-file/config-reference.md` | Trust gate supported; provider-key rule is new |
| 9 | Approval values are `on-request`, `never`, or granular; **`untrusted` is retired and `on-failure` is deprecated**. Sandbox values: `read-only`, `workspace-write`, `danger-full-access`. A version-controlled folder starts in "Auto" (`workspace-write` + `on-request`), network off. | `config-file/config-reference.md`, `agent-approvals-security.md` | **Changed** — `suggest` (used in agentteams' MCP emitter) is not a current value |
| 10 | In `workspace-write`, `.git`, `.agents` and `.codex` under a writable root are **protected read-only** (each when it exists as a directory). | `agent-approvals-security.md` ("Protected paths in writable roots") | New — a Codex user cannot edit `.agents/` or `.codex/` without an approval escalation |
| 11 | **Who reads a root `AGENTS.override.md`.** Codex: yes, checked before `AGENTS.md` in each directory, and the choice depends only on the file *existing*, so an empty override still hides `AGENTS.md`. Claude Code: no (its docs list `AGENTS.override.md` as "Not read"). Goose: no by default (`CONTEXT_FILE_NAMES` defaults to `["AGENTS.md", ".goosehints"]`; unset in this environment). GitHub Copilot (coding agent, CLI, VS Code): **UNVERIFIED** — its docs never mention the file. | `agents_md.rs`; `code.claude.com/docs/en/memory.md`; goose `hints/load_hints.rs` and the goosehints guide; `docs.github.com` custom-instructions pages | New; Copilot row is absence of evidence only |

## 2. What agentteams emits for Codex, and why it does not work

agentteams' `frameworks/codex.py` documents its own contract: agent files at `.agents/<slug>.md` (plain
Markdown), instructions in root `AGENTS.md`, handoffs in a `references/runtime-handoffs.json` sidecar, and
the statement that "Codex has no user-authored persona-file format." Against §1:

- **The specialist files are inert.** Codex loads custom agents from `.codex/agents/*.toml` (fact 5) and
  skills from `.agents/skills/*/SKILL.md` (fact 7). Flat `.agents/<slug>.md` files match neither, so Codex
  never loads them as agents. They are readable documentation at best.
- **They sit in a protected directory.** `.agents/` is read-only to Codex in its default mode (fact 10), so
  a Codex user cannot fix or extend them in place, and it is the same directory Codex scans for skills.
- **The root file is the only reliable lever**, and it is capped at 32 KiB combined (fact 3).

## 3. Audit of the agentteams paths (run in this repository, 2026-09-29)

| Path | Result | Defects found |
|---|---|---|
| **Native generate** `--framework codex --description brief.json` (dry-run) | 68 new files under `.agents/`; root `AGENTS.md` **skipped** (already exists) | Inert file format (§2); bespoke agents (`@wasm-wat-expert`, `@lean-informalization`) **omitted**; 4 cross-reference warnings (`@agent`, `@framework-adapters-expert`, `@docs-research-expert` referenced but not generated) |
| **Interop** `--interop-from .github/agents --framework codex` (rendered to a scratch dir) | 39 agents converted, **bespoke agents included**; bundle mode adds a routing map and CAI manifest | Inert file format; **duplicate H1 in 39 of 39 files** (the converter prepends a title while the body keeps its own); handoff edges dropped (the routing map lists slug→source only) |
| **Pinned sync** `--sync-init --pin copilot-vscode --frameworks copilot-vscode,claude,goose,codex` (real run in an isolated worktree, then discarded) | Seeds a 100-file canonical hub, projects to all four providers, writes the Codex team | Inert Codex format and **duplicate H1 in 39 of 39** Codex files; **rewrites the shared root `AGENTS.md`, removing the Goose bridge entry**; **deletes the entire `## Project-Specific Rules` section of `.claude/CLAUDE.md`** (the bespoke-agent registrations); **narrows `@wasm-wat-expert`'s tools** (drops `runCommands`, which the agent needs for `wasm-tools` and the retrieval queries) and **adds `user-invocable: false`**; rewrites the bespoke persona files that are meant to be preserved verbatim. The orchestrator's USER-EDITABLE Project-Specific Notes **were** preserved. |
| **Generic bridge** `--bridge-from .github/agents --framework generic` (run for real; additive, "creates missing files only") | 5 files under `references/bridges/copilot-vscode-to-generic/`: entrypoint, quickstart, domain boundary, an agent inventory (role, invokability, canonical file for all 39 agents, bespoke agents included), and a manifest hashing 40 canonical sources | None found. It writes no `AGENTS.md`, so it cannot collide with Goose. It is tool-neutral rather than Codex-specific, and its retrieval note assumes the reader lacks agentteams (it points to `references/memory-index.json`). Codex itself is not an accepted bridge target (`bridge.py`), which is why the generic target is used. |

**Conclusion.** The sync path is the right *architecture* for a collaborator who contributes from another
tool: `--sync` detects edits made in any framework, reconciles them into the canonical hub (the pin wins
conflicts, and capability changes are withheld and logged for review), and re-projects everywhere. Its
current fidelity defects would regress baseAgent on every sync pass, so it must not be initialized until
they are fixed upstream. The other two paths produce a Codex team Codex does not load.

## 4. The formatting-assurance loop did not catch it

agentteams' Unreleased "provider-adapter freshness loop" makes `frameworks/format_spec.py` the single
source of truth for each provider's emit contract and upstream-watch contract, and diffs all six providers.
Its Codex entry, read on 2026-09-29:

- `source_url`: `https://learn.chatgpt.com/docs/agent-configuration/agents-md` — the **only** watched page
- `expected_doc_tokens`: `project_doc_max_bytes`, `mcp_servers`
- `expected_locations`: `AGENTS.md`, `.codex`; `emitted_front_matter_keys`: none

Its read-only freshness view reported, for Codex: last fetched **2026-08-31**, fetch state **`skipped`**,
drift **"—"**, last manually verified 2026-09-22. Three gaps follow:

1. **Wrong pages.** Custom agents and skills are documented on the subagents and skills pages, which are
   not watched, so the format change is invisible to the loop by construction.
2. **Stale snapshot.** All six providers show `skipped` since 2026-08-31, so "no drift" is not evidence.
3. **Client-rendered pages.** A text fetch of the HTML page returns navigation only (observed by
   `@research-analyst`); fetching the `.md` twin is needed for the token scan to mean anything. The
   `mcp_servers` token lives on the MCP and config pages, not the `AGENTS.md` page.

## 5. Target architecture for baseAgent

### 5.1 Principles

- **One canonical team.** `.github/agents/*.agent.md` (Copilot format) stays the source of truth, as
  `AGENTS.md` and the existing bridges already declare. Every other surface is generated from it or points
  to it.
- **Codex gets its own entry file without disturbing Goose.** Codex reads `AGENTS.override.md` in
  preference to `AGENTS.md` in the same directory (fact 1); Claude Code and Goose do not read
  that file (Copilot is unverified, fact 11). So a project-owned root `AGENTS.override.md` is Codex-only
  as far as is known, and is not
  touched by agentteams' generation.
- **Durable fixes go upstream.** Custom-agent TOML generation, skills, the shared-`AGENTS.md` collision and
  the sync regressions are agentteams concerns (§7).

### 5.2 Surfaces

| Surface | Status now | After the agentteams fix |
|---|---|---|
| Root `AGENTS.override.md` (Codex entry) | **Shipped** by this project (§6) | **Stays** (updated 2026-09-29): agentteams skips project-owned entry files, so it is re-pointed at the custom agents, not removed |
| `references/bridges/copilot-vscode-to-generic/` (tool-neutral bridge: roster, entrypoint, quickstart, hash manifest) | **Generated** by agentteams (§3); the entry file points to it instead of copying the roster | Kept; refreshed with `--bridge-check` / `--bridge-merge` |
| `.codex/agents/<name>.toml` (custom agents) | **Generated** 2026-09-29: 39 files from `.github/agents/` by agentteams' fixed Codex adapter (PR #66 @ `0e0aafd`; merged as `95fbd77`, regeneration byte-identical); `AGENTS.override.md` now points Codex at them | Regenerate when `.github/agents/` or the adapter changes |
| `.agents/skills/<name>/SKILL.md` (e.g. recall, citation audit) | Not shipped | Optional, generated |
| `.codex/config.toml` | Not shipped (POLA: no project-level config pushed into a collaborator's tool) | Optional; `[agents]` settings only, no provider keys (fact 8) |
| Pinned sync with `codex` in the set | Not initialized (regressions, §3) | The contribution loop across all four tools |

### 5.3 POLA notes for Codex

Codex is a **non-enforcing host** for agentteams' per-agent tool grants: nothing in a Codex custom agent
enforces the `tools:` list a Copilot agent file declares. Confinement therefore rests on Codex's own
sandbox and approval settings, and a custom agent's `sandbox_mode` is **not a ceiling**, because the
parent's CLI permission overrides are re-applied to children (fact 6). The entry file tells a Codex user
to stay in `workspace-write` with `on-request` approvals, not to run with `danger-full-access` or `--yolo`,
and to keep API keys out of the repository.

## 6. What ships now

**A generated bridge.** `agentteams --bridge-from .github/agents --bridge-source-framework copilot-vscode
--framework generic` wrote `references/bridges/copilot-vscode-to-generic/`: a roster of all 39 agents with
their roles and canonical files, an entrypoint, a quickstart, a domain-boundary note, and a manifest that
hashes the 40 canonical sources so staleness is checkable. This is the agentteams-native part of the Codex
integration.

**A thin Codex entry file.** The project-owned root `AGENTS.override.md` (about 10 KB, well under the 32 KiB
budget) points Codex at that bridge instead of copying the roster, and (since the Update) at the generated custom
agents in `.codex/agents/`. It carries: who reads the file and why it
exists; a reconciliation stamp (the commit and bridge-manifest timestamp it was checked against) and a
re-review trigger; the trust step, qualified as unverified in scope; the constitutional core quoted
verbatim from `.claude/CLAUDE.md` and a summary of Rules 1–10; how to take on or delegate an agent's role
from Codex, with Copilot-only mechanics translated (`handoffs:` means pass the work on; `tools:` is a
self-imposed limit, since Codex does not enforce it); the retrieval surfaces, with the sanctioned install
route (never `pip install agentteams` from PyPI); the contribution scope; and the POLA notes of §5.3.

**What the collaborator can contribute, until the sync loop is fixed.** By pull request from a branch:
research and model work; the `## Project-Specific Notes` region of any canonical agent file; and a new
bespoke agent (a new `.github/agents/<name>.agent.md` plus a registration block in `.claude/CLAUDE.md`
Project-Specific Rules). Routing, handoffs, roster changes and anything inside AGENTTEAMS fences go through a
maintainer, because that text is regenerated from agentteams templates. Every agent-file change gets a
security review; `tools:`/`model:` changes are privileged (C-3). The plan and steps CSV go in the PR
description, because `tmp/` is gitignored. The new-agent path is the one real architecture contribution
available today; folding a new agent into the generated orchestrator roster is gated (`--adopt-orphans`
requires a recorded security clearance).

## 7. Handoff to agentteams

Filed at `references/handoffs/to-agentteams/codex-adapter-refresh.md`, for the owner named in agentteams'
runbook (`@framework-adapters-expert`). It asks for: custom-agent TOML (and optionally skills) generation
for Codex; a guard for the shared root `AGENTS.md` across Goose and Codex; the sync-init fidelity fixes of
§3; the duplicate-H1 fix in interop; current approval values in the MCP emitter; and a wider, fresher
Codex watch in `format_spec.py` (§4).

## 8. Honest ceiling

- The shipped entry file is **instructions**, not enforcement. The specialist agents now load as Codex
  custom agents (see the Update), but Codex does not enforce their stated tool limits, and `sandbox_mode` is
  a default, not a ceiling.
- Rows 4–6 of §1 rest partly on `main`-branch source and documentation that says the format "may evolve".
- Nothing here was exercised in a live Codex session; the first real use by the collaborator is the test.
- The entry file copies the constitutional core and summarizes the rules; that copy can drift. The
  reconciliation stamp and re-review trigger make drift visible, not impossible.
- Whether GitHub Copilot reads `AGENTS.override.md` is unverified (§1 row 11).

## 9. Sources

Keyed in `references/bibliography.bib` (all resolved HTTP 200 on 2026-09-29):

- [CodexAgentsMd] OpenAI, Codex docs, "Custom instructions with AGENTS.md" — discovery order, override
  precedence, the 32 KiB combined budget (§1 rows 1–3, 11).
- [CodexSubagents] OpenAI, Codex docs, "Subagents" — `.codex/agents/*.toml` custom agents, sandbox
  inheritance (§1 rows 5–6).
- [CodexSkills] OpenAI, Codex docs, "Build skills" — `.agents/skills/*/SKILL.md` (§1 row 7).
- [CodexConfigBasic] OpenAI, Codex docs, "Config basics" — trusted-only project config, layering (§1 row 8).
- [CodexConfigReference] OpenAI, Codex docs, "Configuration reference" — approval values, provider keys in
  user config (§1 rows 8–9).
- [CodexApprovalsSecurity] OpenAI, Codex docs, "Agent approvals and security" — sandbox modes, Auto preset
  defaults, protected paths (§1 rows 9–10).
- [CodexAgentsMdSource] openai/codex, `codex-rs/core/src/agents_md.rs` (main branch; release
  `rust-v0.159.0`) — untrusted-project skip, existence-based file selection (§1 rows 4, 11).

Not keyed (read-only evidence inside repositories, cited by path): agentteams `frameworks/codex.py`,
`codex_mcp_emit.py`, `frameworks/format_spec.py`, `framework_research.py`, `bridge.py`, `CHANGELOG.md`;
baseAgent `AGENTS.md`, `.github/agents/`, `references/bridges/`, `.claude/CLAUDE.md`. §1 row 11's
tool-behavior sources for Claude Code, Goose and GitHub Copilot are cited by URL in that row and are
supporting evidence only.

## Revision log

Audited on 2026-09-29 before commit:

- **`@technical-validator`**: roster (39 agents) matches `.github/agents/`; every cited path exists; the
  agentteams facts (`format_spec.py`, `codex.py`, `codex_mcp_emit.py`) and the baseAgent facts (`AGENTS.md`
  fences and Goose text, `.claude/CLAUDE.md` 253 lines, `wasm-wat-expert` tools) confirmed; the scratch
  artifacts support the §3 numbers. No discrepancies.
- **`@adversarial`** (8 findings): added the generic-bridge path (§3, §5.2, §6) and cut the hand-copied
  roster from the entry file; added a reconciliation stamp and re-review trigger; fixed the handoff's
  contradiction about who owns `AGENTS.override.md`; qualified the unverified trust, "in the CLI" and
  "other tools do not read it" claims (§1 row 11); rewrote the contribution scope honestly (§6); pointed to
  whole agent files rather than section names that exist in only two of them; quoted C-1..C-5 verbatim and
  restored Rules 1–10; replaced this line's premature claim of review with this log.
- **`@security`**: first review HALTed the entry file for telling agents to `pip install agentteams[research]`
  (not on PyPI, so a slopsquatting risk); fixed with the researchteam `git+` route and a "never from PyPI"
  warning, plus eight wording fixes (C-2 text, no self-clearance, all agent-file edits reviewed, no
  cross-repo writes, check `.codex/` before trusting, C-4 scope, network approval). Re-review: **PASS**,
  recorded in `references/security-decisions.log.csv`. The same install line in the generated Goose
  `AGENTS.md` is reported upstream (handoff item 8).
- **`@reference-manager`**: seven sources keyed in `references/bibliography.bib`; the config-reference URL
  was corrected (the `/docs/config-reference` path returns 404; the page is under `/docs/config-file/`).
  All seven resolve (HTTP 200) with the cited content confirmed.
- **`@research-analyst`** verified which tools read `AGENTS.override.md` (§1 row 11).

**Update, 2026-09-29 (later the same day).** agentteams implemented handoff item 1 and parts of items 2, 4
and 6 in PR #66 (commit `0e0aafd`): custom agents as `.codex/agents/<name>.toml`, emitted by
`--interop-from .github/agents --framework codex`. It also settled three open points against openai/codex
`main`: `name` needs only to be non-empty; role files reject unknown keys; and discovery is recursive under
`.codex/agents/`. baseAgent generated the 39 files after a `@security` CONDITIONAL PASS, with all seven
conditions verified: the source commit, no symlinks, only `.codex/` added, `AGENTS.md` unchanged, every file
parses with `tomllib`, keys limited to `name`, `description`, `sandbox_mode` and `developer_instructions`,
and no scanner findings. Skills (`.agents/skills/`) and handoff items 3, 5, 8 and 9 remain open upstream. §8's
first ceiling ("cannot make Codex load the specialist agents") no longer applies. The rest of §8 stands, and
the custom agents have not yet been exercised in a live Codex session.

**Update 2, 2026-09-29.** agentteams `main` at `6301d45` (PRs #67–#69) closed the remaining handoff items:
- item 3: pinned sync keeps unchanged agents byte-for-byte and fence-merges instruction files;
- item 5: the MCP emitter writes `default_tools_approval_mode = "prompt"`;
- item 8: every install line uses the git source, never PyPI;
- item 9: the bridge's memory-index path;
- X7: Codex skills;
- a first-run `AGENTS.md` guard fix.

Regenerating from `6301d45` added `ztree-expert.toml` (40 files) and left the other 39 byte-identical, under
a `@security` CONDITIONAL PASS with conditions verified. Two items are still open here: Codex skills, which
await a skills-only emission path in agentteams (Claude-source interop would also re-render the agents), and
pinned sync, which is available but not initialized.

**Update 3, 2026-09-29.** agentteams PR #71 (`5b121c1`) added a skills-only emission mode. baseAgent
emitted `.agents/skills/{recall,code-recall,tool-pandoc}/SKILL.md` from `.claude/skills/` under a
`@security` CONDITIONAL PASS: exactly 3 new files, 0 tracked files modified, and the output byte-identical to a
scratch run. The front matter is `name` plus a JSON-quoted `description`. The scan found only 3 low
`unresolved-manual` placeholders in `tool-pandoc`, inherited from its source. The only item still open is
pinned sync, which is available upstream but not initialized.
