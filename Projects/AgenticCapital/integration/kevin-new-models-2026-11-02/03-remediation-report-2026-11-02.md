# Report: does the agent architecture carry its learning to every provider? (2026-11-02)

**For:** Kevin, and Jim. **Asked by:** Jim, on 2 November, before Kevin's new runs with Opus, Haiku and GPT Luna.
**Scope:** the agent architecture (entry files, agent files, memory index, update path) and the documents Kevin starts
from. Experiment 1's configuration, framework, manifest and results weren't touched.

## In short

- **Learning was retained, but only Claude Code saw all of it.** Every decision is in a committed file, and no agent
  keeps a private memory. But the operator's standing rules sat in Claude's entry file only. A Copilot, Codex or
  Goose session never saw them, and neither did a delegated `@security` on any provider.
- **That is fixed:**
  - Copilot and Goose get a verbatim copy of the rules.
  - Codex gets a binding reference and the list of rules: it reads `AGENTS.override.md` and only 32 KiB of project
    instructions.
  - `@security` and `@orchestrator` carry a pointer to the rules in their own files.
  - A CI test fails when any of these falls behind.
- **The matrix lists every gap.** Agents, project notes and skills that differ by provider are in one generated table,
  with the rule that another provider's file never widens a grant.
- **The memory index and Kevin's entry documents are current.** `main` is merged into the alignment branch.
- **Some gaps need agentteams or an operator decision.** They are listed at the end, and the agentteams ones are in a
  hand-off.

## What was found

| # | Finding | Effect |
|---|---|---|
| F1 | The Project-Specific Rules were only in `.claude/CLAUDE.md`. `.github/copilot-instructions.md` had no such region. The current template has one, but `agentteams --update --merge` never adds a missing unfenced region | On Copilot, Codex and Goose, none of the operator's decisions applied: the alignment-branch merge check, cross-repository writes, operator scripts, the S-10 ruling, bespoke-agent routing, the mathAgents duties |
| F2 | The rendered `@security` text on every provider still calls the S-10 cooldown deprecated. The correction was in Claude's rules only, and `@security`'s own Project-Specific Notes were empty on every provider | Outside a Claude main session, `@security` could apply the outdated rule |
| F3 | Codex loads `AGENTS.override.md` in place of `AGENTS.md`, and reads at most 32 KiB of project instructions. The rules region is about 40 KB | A copy in `AGENTS.md` would never reach Codex, and a full copy anywhere would be cut off |
| F4 | The root `AGENTS.md` is frozen with Codex (D63; researchteam's frozen set includes it), though Goose loads it too. Its constitutional core is an older version (v=2, against v=3 elsewhere) | Goose's main entry file can't take the rules, and carries an outdated core until the freeze lifts |
| F5 | 15 of 56 agents are missing on at least one provider. Orchestrator notes, other agents' notes, and three skills differ by provider. No provider said where the missing ones were | A session on another provider couldn't find, for example, `@data-exploration-expert` or the `ux-audit` skill |
| F6 | On Copilot, `orchestrator.agent.md` (about 76,600 characters) and `security.agent.md` (about 54,500) exceed GitHub's 30,000-character limit for an agent body, by agentteams' own warning; both files' Project-Specific Notes start past it | Copilot may not see those notes |
| F7 | The memory index differed by provider: Claude was built 19 Oct (77 sources), Copilot and Goose 29 Oct (103). It indexed no `Projects/` or `docs/operator/` document | A recall query missed the Experiment 1 and model notes |
| F8 | The recall skill's bare command fails ("--description is required"). The agents' fenced text points at a `.agentteams/brief.json` that doesn't exist here. A query on a stale index rewrites the tracked index file, `--no-scan` or not | A shared checkout could pick up an unreviewed index rewrite |
| F9 | `experiment1/README.md` described v15 (8 Oct). `docs/operator/new-study-on-0.2.md` named 0.2.1 as the latest release (it is 0.2.7). There was no procedure for adding a model | Kevin's starting points were out of date |
| F10 | `dev/agenticcapital-alignment` was 34 commits behind `origin/main`, including the agentteams v1.0.4 update | The branch's agents ran on older definitions |
| F11 | A rule mentioned the literal learned-block marker. agentteams' region carry refuses any region containing it | An agentteams `--overwrite` would have refused to carry the whole rules region |
| F12 | The audit's first answer said Haiku 4.5 was "fully covered". It is in the manifest, but was excluded at the screens of 2 October | Corrected in `02-adding-opus-haiku-luna.md` |

What already worked:
- the weekly autosync ran green on 2 November;
- `toolchain.lock` matches the installed toolchain;
- Jim has no local Claude memory for this repository, so nothing is learned only on his machine.

## What was changed

| Finding | Change | Where |
|---|---|---|
| F1–F3 | `.claude/CLAUDE.md`'s rules region stays the one source. `scripts/sync_project_rules.py` (project-owned, stdlib): <ul><li>copies the region verbatim into a `## Project-Specific Rules` region in `.github/copilot-instructions.md` and `.goosehints`;</li><li>writes a binding reference and the rules' table of contents at the end of `AGENTS.override.md`.</li></ul> Each copy records its source's hash and its own. The script refuses to overwrite a region that was edited by hand or gained text after it, a duplicate region, or one inside a fence | the script, the four entry files |
| F2 | A pointer block in the Project-Specific Notes of `@security` and `@orchestrator` on Claude, Copilot and Goose. It names every rule (generated, so the list can't drift) and says the rules govern where they correct rendered text. The Codex agent files are frozen and unchanged | six agent files |
| F4 | `AGENTS.md` is left as it is. The Goose copy goes to `.goosehints` instead | — |
| F5 | `references/agent-surface-matrix.md`, generated from the tracked files: <ul><li>agents per provider, and for each gap its declared tools and whether it can write or run;</li><li>notes that differ by provider;</li><li>skills per provider;</li><li>the rule: another provider's file describes the role, never grants it.</li></ul> The session works within the narrower tool set, and adoption stays Jim's signed decision | the matrix |
| F6 | A rule in the projected region: on Copilot, open the orchestrator and `@security` files and read their notes before acting as either | `.claude/CLAUDE.md` (projected) |
| F7 | `brief.json` gains `memory_index_extra_dirs`: `docs/operator` and eleven named documents (the K2, K6 and K10 notes of 30 September, this folder's four documents, the Gemini replacement report, and Experiment 1's README, brief and explainer). Each was checked for LLM-arm outcomes (D9), and no folder of notes is indexed whole. The Claude, Copilot and Goose indexes were rebuilt together, from this branch's clean worktree | `brief.json`, three `memory-index.json` files |
| F8 | The working per-provider commands, and the rewrite caution, in the projected rules | `.claude/CLAUDE.md` (projected) |
| F9 | A current-state note in the Experiment 1 README; the new-study page names v0.2.7 with the hashes recorded in configuration v20; this folder | as named |
| F10 | `main` (`3a6c4554`) merged into the alignment branch as `5a8b9822` and pushed. The one conflict was in the append-only security log: both sides only added rows, and both sets were kept. 3,238 tests passed (73 skipped), and the DAG checks passed | `dev/agenticcapital-alignment` |
| F11 | The rule now spells the marker apart; its meaning is unchanged | `.claude/CLAUDE.md` |

Not changed:
- generated agent text outside the user-owned regions (a hand edit there is lost at the next sync);
- the uniformity manifest, any configuration, the framework, and any result;
- the Codex agent files and `AGENTS.md`, both frozen (D63).

## How it was checked

- `python3 scripts/sync_project_rules.py --check` passes, and a second `--write` writes nothing. Python 3.11 (CI's
  version) runs the check.
- 10 tests in `tests/test_project_rules_projection.py` pass. They cover:
  - currency of every copy and pointer;
  - the reference listing every rule;
  - refusal of a tampered copy, a hand edit, appended text, a duplicate heading and a fenced heading;
  - a marker quoted in prose that isn't treated as a fence;
  - the append and replace paths.
- **agentteams' own region code** (`user_regions.carry_regions`, the pinned v1.0.4) carries and restores every changed
  region exactly, in all eight files with a user region, under a simulated fresh render.
- **The `--update --merge` dry runs:**
  - Copilot reports `copilot-instructions.md` unchanged.
  - The Claude and Goose dry runs exit 1, on `main` too, so this change didn't cause it. agentteams-87 found the cause
    later the same day: a guard, not a crash. The target is a bridge to a canonical framework that also holds a
    native team, so the run needs `--materialize-native`. The message appears after "Rendering templates" only
    because of output buffering.
  - The prompt-root warnings about `AGENTS.md` also appear identically on `main`.
- **The Goose recipes still parse** as YAML.
- **Reviews:**
  - `@security`: CONDITIONAL PASS on four conditions, all verified on the final state. A second pass raised four
    small findings: the Goose `bridge-orchestrator`'s write/run extension, the Constitutional Core limit in the
    pointers, file-level index entries, and a section count. All four were fixed. Both verdicts and their
    verification are rows of 2 November in `references/security-decisions.log.csv`.
  - `@code-hygiene`: no blockers; its should-fix items were applied.
  - `@conflict-auditor`: 9 conflicts on the first draft, and 7 at close-out. All 16 were resolved, except those listed
    under "Still open"; the pull request lists each.
  - `@adversarial`: conditional on six findings, which were applied.

## Still open

| Item | Owner |
|---|---|
| Making projection, the matrix, the read-only index query, entry-file awareness and the Copilot body limit standard in agentteams | agentteams: `references/handoffs/to-agentteams/2026-11-02-cross-surface-projection.md` |
| Whether Goose sub-recipes and Codex subagents load their provider's entry file (unverified) | agentteams (same hand-off) |
| Goose's stale `AGENTS.md` core and the Codex agent files' missing pointer, until the D63 freeze lifts | Jim (signed `unfreeze-codex`), then a sync |
| Orchestrator notes that differ by provider (Claude 2 sections, Copilot 7, Goose 0) | Jim: decide whether to bring them in line |
| The T5-1 index's header table still says every folder ran under v16; the per-model rows are correct | whoever next updates the index |
| `BRANCH_PLAN.md` says paid runs refuse any framework but the v0.2.7 wheel; each environment in fact keeps its own pin | the alignment branch's next plan revision |
| The edit to `AGENTS.override.md` (Codex's entry file) is outside D63's targets (`.codex`, `AGENTS.md`) and only adds rules, but it is the file's first edit since the freeze | Jim: acknowledge, per `@security` |
| `AGENTS.override.md` still gives an old authority hierarchy (its Constitutional Rules summary) | `@technical-validator`, then a fix to that file |

## Where to go next

- **Kevin:** `02-adding-opus-haiku-luna.md`, then the decisions at its end.
- **agentteams:** the hand-off above. It asks agentteams to make the projection, the matrix, the index discipline and
  the body-limit check standard, so that every instance gets them.
