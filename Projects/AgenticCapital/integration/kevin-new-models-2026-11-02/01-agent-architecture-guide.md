# The agent architecture, for Kevin: what each provider loads and where the learning lives (2026-11-02)

## In short

- **Every rule your agents follow now reaches each provider.** The rules are kept in one place, `.claude/CLAUDE.md`.
  They are copied word for word into Copilot's and Goose's entry files. Codex reads only 32 KiB of project
  instructions, so its entry file carries a binding pointer and the list of rules instead. A test in CI fails if a
  copy or the pointer falls behind.
- **Learning lives in the repository, not on anyone's machine.** Decisions, procedures and notes are committed files;
  `git pull` gives you all of it. No agent keeps learning in a private memory that you can't see.
- **Some agents exist on only some providers.** `references/agent-surface-matrix.md` lists them. Claude Code has the
  fullest set for experiment work.

## What each provider loads

| Provider | Instruction file it loads | Agent files |
|---|---|---|
| Claude Code | `CLAUDE.md` and `.claude/CLAUDE.md` | `.claude/agents/*.md` |
| GitHub Copilot (VS Code) | `.github/copilot-instructions.md` | `.github/agents/*.agent.md` |
| Codex | `AGENTS.override.md` (in place of `AGENTS.md`), at most 32 KiB | `.codex/agents/*.toml` (frozen for 1.0, decision D63) |
| Goose | `AGENTS.md` and `.goosehints` | `.goose/recipes/*.yaml` |

The **Project-Specific Rules** section is the same in `.claude/CLAUDE.md`, `.github/copilot-instructions.md` and
`.goosehints`. `AGENTS.override.md` tells Codex to read it before acting and lists its rules. The root `AGENTS.md`
is part of the frozen Codex surface (D63), so it doesn't carry the rules. It holds the operator decisions
that bind every session: the alignment-branch merge check (Jim and you), no pushes to other repositories, the
operator-script conventions, the S-10 cooldown as ruled on 29 October, the bespoke agents and how to route to them,
and the mathAgents proof pipeline. Before 2 November it reached only Claude Code.

## Which provider to use for experiment work

Use **Claude Code** for anything touching Experiment 1 or the runs. Five agents built for this work exist only there,
and all of them are read-only:

- `@data-exploration-expert`, for failure and call-accounting questions;
- `@abm-methodology-expert`, for design and claim scoping;
- `@agent-computation-expert`, for ports and schedulers;
- `@d3-expert` and `@ux-designer`, for the explorer pages.

On Copilot two more cautions apply:
- the orchestrator and `@security` agent files are longer than GitHub's 30,000-character limit for an agent body, and
  their project notes sit past it. Copilot may not see those notes unless you open the files;
- Copilot has no `@abm-methodology-expert` or `@data-exploration-expert`.

## Where the learning lives

| Kind of learning | Where | Who keeps it current |
|---|---|---|
| Standing rules and decisions | `.claude/CLAUDE.md`, Project-Specific Rules (projected) | Whoever records the decision, then `python3 scripts/sync_project_rules.py --write` |
| Experiment 1 design and decisions | `Projects/AgenticCapital/experiment1/spec/` and its README | The spec builds |
| Notes, letters and reports to you | `Projects/AgenticCapital/integration/` | Dated files, never edited after sending |
| Daily and weekly records | `workSummaries/` | `@work-summarizer` |
| Security clearances | `references/security-decisions.log.csv` | `@security` and Jim's signing tools |
| Hand-offs to other repositories | `references/handoffs/to-<repo>/` | The session that writes them |

**The memory index** lets an agent search the records before reading files. Each provider has its own copy. Since
2 November it also covers:
- `docs/operator/`;
- the K2, K6 and K10 notes of 30 September;
- the four documents in this folder;
- the Gemini replacement report;
- the Experiment 1 README, brief and explainer.

Each was checked to hold no LLM-arm outcome, so the exposure rule (D9) is unaffected. Notes that might later carry
results are deliberately left out. To query it from Claude Code:

```bash
agentteams --description brief.json --framework claude --output .claude/agents --query-index "your question" --query-k 5
```

A bare `agentteams --query-index` fails with "--description is required". A query on an index that is behind the
files rewrites the tracked index file. If `git status` then shows `memory-index.json` changed, restore it
(`git checkout -- <path>`) unless you mean to commit a refresh of all three providers' copies.

## Known limits (2 November 2026)

- **Delegated agents.** A subagent may not load its provider's instruction file; that's unverified for Goose
  sub-recipes and Codex subagents. To cover it, the `@security` and `@orchestrator` files on Claude, Copilot and
  Goose now carry a short block in their Project-Specific Notes that names the rules and says they govern. The Codex
  agent files are frozen (D63) and don't have it.
- **Goose's `AGENTS.md` is stale.** Goose also loads the root `AGENTS.md`, whose constitutional core is an older
  version (v=2, against v=3 elsewhere). It is frozen with Codex (D63), so it can't be refreshed until the freeze
  lifts. The rules in `.goosehints` are current.
- **Notes and skills differ by provider.** The orchestrator's Project-Specific Notes have 7 sections on Copilot, 2 on
  Claude and none on Goose. Three skills (`d3-explorer`, `failure-data-exploration`, `ux-audit`) exist only for Claude.
  `references/agent-surface-matrix.md` lists both kinds of difference; where your copy has less, read the fuller one.
- **After an agentteams bridge refresh,** `.goosehints` may lose its copy of the rules. CI then fails on the next pull
  request, and `python3 scripts/sync_project_rules.py --write` restores it.

## How things stay current

| What | How | Your part |
|---|---|---|
| Agent definitions (agentteams) and the research framework (researchteam) | A weekly autosync opens a pull request; Jim merges it after CI and `@security` | `git pull` on `main` |
| The pinned toolchain | `toolchain.lock`; `bash scripts/bootstrap_toolchain.sh` builds a matching `.venv` | Run it once per machine, again when the lock changes |
| The mathAgents proof agents | `mathagents sync` after a pin move | None |
| The rules on each provider | `scripts/sync_project_rules.py`; CI checks them | None, unless you edit the rules |
| The agent availability table | `scripts/sync_project_rules.py --write` after each agentteams update | None |
| The memory index | Refreshed explicitly, all three providers together | None |
| The alignment branch | `main` is merged into it at least weekly and after every framework update | `git pull` in its worktree before you start |

**Your T5-1 environments are separate.** Each model runs its own hash-pinned 0.2 wheel and configuration (v16 to v20,
baseAgent 0.2.3 to 0.2.7) from its own checkout, virtual environment and approval file. Each model's row in
`Projects/AgenticCapital/experiment1/results/t51/README.md` names its own; that file's header table still shows v16
only. Nothing above changes them; keep following
`docs/operator/t5-1-final-runs-checklist.md` there.
