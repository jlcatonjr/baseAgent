# Handoff → agentteams: project rules, agents and memory to every provider, not just the one they were written on

**From:** baseAgent (operator Jim; prepared by a Claude Code session in the `@orchestrator` role) · **Date:** 2026-11-02
· **Toolchain:** agentteams `v1.0.4` (`f43a8bc3`), researchteam `v1.0.2` (`toolchain.lock`)
**To:** the agentteams maintainers, who own the instruction-file templates, `user_regions.py`, the memory index
(`memory_index.py`, `cli/artifacts.py`) and the framework renderers.
**Status:** a request with evidence and a reference implementation. baseAgent doesn't patch generated files or push to
agentteams (cross-repository rule, 2026-10-07). baseAgent's own fix is on branch
`docs/cross-surface-projection-2026-11-02` (PR to baseAgent `main`).

## 1. Why this matters to every instance

An instance's team runs on several providers at once: Claude Code, Copilot, Codex and Goose. Each loads its own
instruction file and agent folder. The operator records a decision wherever their current session runs. When that is
one provider's file only, the decision binds that provider only, and nothing reports the gap. In baseAgent this
happened to every standing operator decision. It surfaced only because a collaborator was about to start runs from a
different provider.

## 2. What baseAgent found (2026-11-02)

| # | Finding | Evidence | Generalises because |
|---|---|---|---|
| P1 | The `## Project-Specific Rules` region existed only in `.claude/CLAUDE.md` (about 440 lines of operator decisions). `.github/copilot-instructions.md` and `AGENTS.md` had no such region | The current `templates/copilot-instructions.template.md` declares the region (manifest row line 13, heading line 194), and `user_regions.HEADINGS` names it for all four instruction files. baseAgent's Copilot file was rendered before the region existed, and its section manifest has no `project_specific_rules` row | `--merge` keeps unfenced text but never adds an unfenced region the template gained later, so every instance rendered before the region existed lacks it |
| P2 | A correction recorded in one provider's region (the S-10 cooldown) left the rendered, outdated text in force on the others | `security.md`, `security.agent.md` and `security.yaml` all say the cooldown is deprecated; the override existed in `.claude/CLAUDE.md` only | Any interim override of a rendered rule has the same reach problem as P1 |
| P3 | 15 of 56 agents are missing on at least one provider, and no provider's instructions said where the missing ones were | baseAgent `references/agent-surface-matrix.md`: 6 Claude-only (bespoke or parametric), 4 archetypes not rendered on Claude, 4 adopted bespoke agents with no Goose recipe (cf. the 2026-10-07 handoff on Goose `sub_recipes`), 1 Goose-only bridge recipe | Adopted, bespoke and per-surface agents are common across instances |
| P4 | On Copilot, the orchestrator and `@security` bodies exceed the 30,000-character limit for a custom-agent body, and `## Project-Specific Notes`, which is rendered last, starts beyond it | Bodies of about 76,600 and 54,500 characters; the notes start at about 61,700 and 54,200. `frameworks/copilot_vscode.py:299` (`_check_body_length`) warns, but only as a `UserWarning` | Placing the user region last means the operator's text is what a truncation removes first |
| P5 | Each provider's memory index was built at a different time. Claude's was built 2026-10-19 (77 sources), Copilot's and Goose's 2026-10-29 (103), against 110 current sources | `built_at` and `source_count` in the three `memory-index.json` files | An index refreshed by one provider's update path doesn't refresh the others |
| P6 | `agentteams --query-index` without `--description` exits with "--description is required", though the recall skill's first command is the bare form. The agents' fenced text uses `--description .agentteams/brief.json`, a path that doesn't exist in this instance. A query with `--description` on a stale index **rewrites the tracked `memory-index.json`** ("Auto-refreshed"), with or without `--no-scan` | Reproduced twice on 2026-11-02; each rewrite was reverted by hand. Fenced form: e.g. `.claude/agents/conflict-auditor.md`, retrieval section | A read-only question shouldn't write a committed artifact in a shared checkout |
| P8 | The entry file each provider loads isn't the one agentteams assumes. Codex loads `AGENTS.override.md` *in place of* `AGENTS.md` when both exist (at most one file per directory) and reads at most 32 KiB of project instructions, combined. Goose loads `AGENTS.md` and `.goosehints` | baseAgent `Projects/CodexIntegration/01-codex-integration-research.md`, section 1, facts 1 and 3 (Codex docs and `agents_md.rs`, 2026-09-29); `bridge.py` (Goose `CONTEXT_FILE_NAMES`) | Content placed in `AGENTS.md` for Codex is invisible to any instance with an override file. A 40 KB rules region can't be loaded by Codex in full anywhere |
| P9 | With Codex frozen (`frozen_surfaces = codex`), researchteam also freezes the root `AGENTS.md` (`researchteam/_frozen.py`: `AGENTS_MD_OWNERS`), so Goose's main entry file can't take new project rules while Codex is frozen | baseAgent D63 and `CHANGELOG.md`; the projection was moved to `.goosehints` | Freezing one surface silently freezes a file another surface depends on |
| P10 | A delegated agent may not load its provider's entry file. On every provider, `@security`'s Project-Specific Notes were empty, and the orchestrator's notes differ: 2 sections on Claude, 7 on Copilot, 0 on Goose. Every Codex file adds Codex-only sections. Three skills exist for Claude only | baseAgent `references/agent-surface-matrix.md`, notes and skills sections. Whether Goose sub-recipes and Codex subagents load hints or `AGENTS.md` is unverified | Instance-level rules reach a subagent only through its own file, and per-file notes drift by provider |
| P11 | The root `AGENTS.md` (the Goose bridge entry) still carries constitutional core v=2, against v=3 elsewhere, because it is frozen with Codex | `AGENTS.md`, `constitutional_core v=2` fence | A frozen shared file goes stale for the unfrozen provider that reads it |
| P12 | `--bridge-refresh` writes `.goosehints` whole, which erases any project content outside the bridge fence (only a backup is kept) | `bridge.py`, the overwrite path for target entry files | Any instance that adds project text to `.goosehints` loses it silently on a refresh |
| P13 | `AGENTS.override.md` isn't a prompt root for agentteams' change detection, though Codex treats it as the entry file | `prompt_roots.py` | Edits to the file Codex actually loads go unreported |
| P7 | The default index sources (`workSummaries/`, top-level docs, `docs_src/*.md`, `references/**`) leave out deliverables under `Projects/` and operator docs under `docs/` | `cli/artifacts.py::_memory_index_sources`; baseAgent needed `memory_index_extra_dirs` | Many instances keep their deliverables under `Projects/*/` (the instruction files' own Project Layout section says so) |

## 3. What baseAgent did (reference implementation)

- **`scripts/sync_project_rules.py` (stdlib, project-owned).** It takes `.claude/CLAUDE.md`'s rules region as the one
  source, minus the region's own USER-EDITABLE note, and writes it into each provider's entry file under a provenance
  comment carrying the source's sha256:
  - a verbatim `## Project-Specific Rules` region in `.github/copilot-instructions.md` (Copilot) and `.goosehints`
    (Goose);
  - a binding reference plus the rules' table of contents at the end of `AGENTS.override.md` (Codex, P8).

  It mirrors `user_regions.find_region`: the region ends at the next fence line or at EOF. It refuses a duplicate
  heading or a heading inside a fence; a marker quoted in prose is not a fence. It appends the region when absent, and
  generates `references/agent-surface-matrix.md` from the tracked agent files. Each copy records the hash of the source
  and of itself, so `--write` refuses to overwrite a hand edit or text appended after the region rather than delete
  it. For every agent with a gap, the matrix lists the declared tools (from front matter) and which of them can write
  or run. It also states that another provider's file is a role description and never a grant: the session works
  within the narrower of the two tool sets, and the description adds nothing to any roster. The matrix also lists
  notes that differ by provider, and skills per provider.
- **Pointer blocks** (P10), maintained by the same script, in the Project-Specific Notes of `@security` and
  `@orchestrator` on Claude, Copilot and Goose, between `PROJECT-RULES-POINTER` markers that are not AGENTTEAMS
  fences. Each lists the rule titles and says the rules govern where they correct rendered text.
- **`tests/test_project_rules_projection.py`** enforces the projections in CI, with negative tests (a tampered copy,
  a duplicate heading, a fenced heading, a quoted marker). The matrix is reported, not enforced. Autosync PRs may not
  touch it (`scripts/validate_agentteams_update.sh`'s allowed paths), so enforcing it would turn `main` red at the next
  agentteams update that changes an agent.
- **Survival check.** `agentteams --update --merge --dry-run` (copilot-vscode) reported `copilot-instructions.md`
  UNCHANGED with the region in place. `user_regions.carry_regions` (v1.0.4) carried and restored all eight changed
  user regions exactly, under a simulated fresh render. The Claude and Goose `--update --merge --dry-run` exit 1, on baseAgent
  `main` too. agentteams-87 found the cause on 2026-11-02: a guard ("the --update target is a BRIDGE to a canonical
  framework that ALSO holds a native '<fw>' team … Re-run with --materialize-native"), shown after "Rendering
  templates" only because stderr is flushed ahead of buffered stdout. agentteams is fixing how the message is shown.
- **Index coverage.** `brief.json`'s `memory_index_extra_dirs` lists `docs/operator` and eleven named documents, each
  checked to hold no restricted experiment outcome. An open glob over the notes folder was tried first and dropped in
  review. A single file can be named only through a one-character glob such as `READM[E].md`, because a plain path is
  read as a folder; that is worth a `memory_index_extra_files` key. The Claude, Copilot
  and Goose indexes were refreshed together, from a clean worktree, so that no untracked file was swept in.
- **Interim notes in the projected region:** the working query command, the auto-refresh caution, and the Copilot
  body-limit caution.

## 4. Requests

1. **Add missing user regions on `--update --merge` (P1).** When the current template declares a user-editable region
   that the file lacks, insert it, empty, with the template's blockquote and at the template's position. Add the
   section-manifest row too. Never touch an existing region.
2. **Make cross-surface projection a feature (P1, P2).** For example, a brief key `project_rules_source` (default: the
   first instruction file that has a non-empty region), projected into every enabled framework's instruction file:
   `CLAUDE.md` or `.claude/CLAUDE.md`, `.github/copilot-instructions.md`, and each provider's real entry file (request
   4). Add a check in `--check` and `doctor` that fails on drift or a duplicate region. baseAgent's script can serve
   as a starting point.
3. **Generate the agent-surface matrix (P3)** at every build, and point each instruction file at it. Flag adopted or
   bespoke agents with no rendering on an enabled surface. Include each gap agent's declared tools and the rule that
   another provider's file never widens a grant.
4. **Project to the file each provider actually loads (P8, P9).**
   - Write Codex content to `AGENTS.override.md` when one exists, never only to `AGENTS.md`.
   - Respect Codex's 32 KiB combined budget: for a large region, emit a binding reference and a table of contents
     instead of a copy.
   - Use `.goosehints` for Goose when `AGENTS.md` is frozen with Codex.
   - Better still, decouple: freezing Codex shouldn't freeze Goose's entry file (P11).
   - Treat `AGENTS.override.md` as a prompt root (P13). Make `--bridge-refresh` keep project content outside its fence
     in `.goosehints`, as `--merge` does (P12).
5. **Keep the operator's notes inside Copilot's limit (P4).** Options, in order of preference:
   - render `## Project-Specific Notes` before the long fenced sections on copilot-vscode;
   - or move long invariant text to `references/` and link to it;
   - in either case, make a body over 30,000 characters a `--check` failure, not only a warning.
6. **Make index queries read-only, and keep the surfaces in step (P5, P6).**
   - `--query-index` should never write. Report staleness and let `--refresh-index` rebuild.
   - It should resolve the brief by itself (from the manifest or build log, or `brief.json` at the project root), so
     the bare command in the recall skill works.
   - `--refresh-index` should rebuild every enabled surface's index in one run.
   - `doctor` should report surfaces whose `built_at` or `source_fingerprint` disagree.
   - The recall skill and the agents' fenced retrieval text should give the working command; the fenced
     `.agentteams/brief.json` path should resolve or be dropped.
7. **Index the deliverables (P7).** Either default `memory_index_extra_dirs` to the Project Layout paths, Markdown only,
   with an exclusion for results and data folders, or report at build time that `Projects/` isn't indexed and name
   the key. Warn that an open glob over a notes folder indexes, and commits snippets of, every later note. baseAgent
   lists checked documents one by one, so that no restricted result reaches a committed index.
8. **Carry the rules into the agents' own files (P10).**
   - Give every rendered agent a generated pointer to the instance's rules in its Project-Specific Notes, at least
     for `@security` and `@orchestrator`. baseAgent's block lists the rule titles and is maintained by its script.
   - Report notes that differ by provider for the same agent.
   - Render skills on every provider that supports them, or list where they are.
9. **Region carry and learned blocks.** `carry_regions` refuses a region that contains the string
   `AGENTTEAMS-LEARNED` (`user_regions.py`). baseAgent's rules mention it in prose, so an `--overwrite` would refuse to
   carry the region in every file that has a copy. Match the marker as a line-anchored block, not as a substring.

## 5. What baseAgent does meanwhile

- It keeps `scripts/sync_project_rules.py` and its test until agentteams ships requests 2 to 4. Then baseAgent drops them for the
  built-in, keeping the generated region.
- The interim notes stay in the projected region until requests 4 to 6 ship.
- The pointer blocks in `@security` and `@orchestrator` (Claude, Copilot, Goose) stay until request 8 ships.
- The 2026-10-07 Goose `sub_recipes` handoff and the 2026-10-31 S-10 backport handoff stay open, and are unchanged.

## 6. Assignment and return path (Jim, 2026-11-02; path corrected the same day)

- **Assigned to agentteams-87** by Jim in the baseAgent session of 2026-11-02, after baseAgent's own fix merged
  (PR #277). agentteams develops, tests, verifies and releases the change under its own governance. A cross-session
  message from baseAgent carries no operator approval, so Jim approves in agentteams' session.
- **The path runs through researchteam (Jim, 2026-11-02):** agentteams → researchteam → baseAgent. baseAgent doesn't
  take the agentteams release directly.
  1. **agentteams** develops, tests and verifies the change and tags a verified release. It then hands the release to
     researchteam's session, under the same cross-repository rule, with the tag, the peeled commit, which requests
     of section 4 shipped, and how each was verified.
  2. **researchteam** takes it up in its own repository:
     - the agentteams pin its `[update]` extra carries;
     - any template, managed-file or `CLAUDE.md` managed-block change the requests need;
     - its tests.

     It then tags a verified researchteam release, and tells baseAgent's session the researchteam tag and its
     peeled commit, the agentteams commit it pins, and any baseAgent-side change needed (for example, a brief key that
     replaces `scripts/sync_project_rules.py`).
  3. **baseAgent** receives it through researchteam only. That means the SHA-gated "ResearchTeam + AgentTeams
     Autosync" PR (`.github/workflows/agentteams-sync.yml`), which runs `researchteam update` and agentteams'
     layer-1 pass at the released pins and rewrites `toolchain.lock`, or the same `researchteam update` run by hand.
     It goes under Rule S-10 and D54 (first-party signed tags are exempt from the cooldown, after full-fingerprint
     verification and the OSV/GHSA search). It needs `@security` review, CI on the PR head and Jim's merge.
- **Then baseAgent:**
  - replaces its interim pieces with the built-ins, keeping the generated regions: the script and its test (requests
    2 to 4), the matrix (request 3), the pointer blocks (request 8) and the interim notes (requests 5 and 6);
  - re-runs the projection test against the new render;
  - closes this hand-off.

## 7. Found after the hand-off was sent (2026-11-02)

- **P14 (withdrawn as a dry-run bug; the writer is unknown).** Eight tracked files in baseAgent's shared main checkout
  were found rewritten:
  - `.github/agents/security.agent.md` (the `threat_intelligence` fence, "Generated at 2026-11-02T16:08:20Z");
  - under `.github/agents/references/`: `security-vulnerability-watch.json` and `.reference.md`, `build-log.json`,
    `delivery-receipt.json`, `memory-index.json` and `.vcache`;
  - `references/bridges/copilot-vscode-to-claude/bridge-manifest.json`.

  They were written between 16:08:20Z and 16:09:16Z. baseAgent's dry runs in that checkout ran between 15:47Z and
  15:50Z, and the session issued no agentteams command against it later. The copilot-vscode and claude
  `--update --merge --dry-run`, re-run in a clean worktree of `0416f575` (online, with and without the original
  `| grep | head` pipe), left the tree byte-identical. So the dry run didn't write them; some other process did,
  possibly another session sharing the checkout. The files were restored before their diffs were kept. What is left
  for agentteams: which command refreshes the threat-intelligence fence, the watch files, the build log, the receipt
  and a bridge manifest together. A regression test that a dry run writes nothing is still worth having.
