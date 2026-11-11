# New runs with Opus, Haiku and GPT Luna: start here (2026-11-02)

For Kevin (and John). From Jim, with Claude. These documents are on `main` once Jim merges the pull request from
branch `docs/cross-surface-projection-2026-11-02`; until then they are on that branch. Run `git pull` on `main` after
the merge. The repository is private, so the links open only when you are signed in to GitHub.

**Nothing here changes Experiment 1.** No configuration, manifest, framework code or result was touched. Your T5-1
environment, its v0.2.7 pin and its approval are as they were.

## The documents

| # | Document | What it's for |
|---|---|---|
| 1 | [`01-agent-architecture-guide.md`](01-agent-architecture-guide.md) | What your agents load on each provider (Claude Code, Copilot, Codex, Goose), where the rules and learning live, and how to stay current |
| 2 | [`02-adding-opus-haiku-luna.md`](02-adding-opus-haiku-luna.md) | What the repository already knows about the three models, what blocks a paid run today, and the decisions that are yours |
| 3 | [`03-remediation-report-2026-11-02.md`](03-remediation-report-2026-11-02.md) | The audit behind this folder, what was fixed in the agent architecture, and how it was checked |
| 4 | [`04-erratum-rules-projection.md`](04-erratum-rules-projection.md) | Erratum (11 Nov 2026): from v1.1.0, agentteams projects the rules itself, and the interim script is gone |

Read 2 first if you only want to know whether the models can run. Read 1 before you start a session on a provider
other than Claude Code.

## The documents they point to

These existing documents carry the learning the three above rely on. All of them are on `main`.

| Topic | Document |
|---|---|
| The rules every agent follows, on every provider | `.claude/CLAUDE.md`, section Project-Specific Rules (copied into `.github/copilot-instructions.md` and `.goosehints`; referenced from `AGENTS.override.md` for Codex) |
| Which agents exist on which provider | `references/agent-surface-matrix.md` |
| The last model swap, step by step (the precedent) | `Projects/AgenticCapital/integration/report-to-kevin-2026-10-21-gemini-replacement.md` |
| Why Haiku 4.5 left the roster (screens of 2 October) | `Projects/AgenticCapital/experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md`, opening decisions item 16 and section A8 |
| Sampling rules for Anthropic models, and the Opus 4.6 note | `Projects/AgenticCapital/integration/kevin-2026-09-30/K2-conformance-table.md` |
| The temperature decision (T=1, the t0 cells) | `Projects/AgenticCapital/integration/kevin-2026-09-30/K10-temperature-evaluation.md` |
| The uniformity manifest (what a paid run is checked against) | `experiments/harness/llm_uniformity.json` |
| The current Experiment 1 configuration and pin | `Projects/AgenticCapital/experiment1/config/experiment1_v20.json` |
| Installing the pinned framework | `docs/operator/install-0.2.md` |
| Starting a new study on 0.2 | `docs/operator/new-study-on-0.2.md` (updated today to name v0.2.7) |
| The T5-1 operator checklist | `docs/operator/t5-1-final-runs-checklist.md` |
| The model index of the T5-1 runs (each model's configuration and pin are in its row; the header table still shows v16 only) | `Projects/AgenticCapital/experiment1/results/t51/README.md` |
| The alignment branch and its rules | `Projects/AgenticCapital/integration/zi-template-conformity-2026-10-27/BRANCH_PLAN.md` |
| The script-prompt proposal (the 8-token cap, screens that don't transfer) | `Projects/AgenticCapital/experiment1/proposals/SCRIPT_PROMPT_PROPOSAL_2026-10-27.md` |
| The model catalogue snapshot used for prices and parameters | `Projects/AgenticCapital/experiment1/results/pricing/openrouter_models_20260929.json` |
