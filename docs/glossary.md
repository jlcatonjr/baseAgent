# Glossary

Terms that mean more than one thing in this repository. Started 2026-10-12 (integration plan item T1-5).

## "Harness"

The integration review of 2026-10-12 counted six senses of "harness" (gap G-08). A search of the repository on the
same day finds seven. When you write about baseAgent, name the sense, or use the term in the right-hand column.

| # | Sense | Where | Say instead |
|---|---|---|---|
| 1 | **Experiment 1's name for baseAgent at a pinned commit.** "The harness" is the baseAgent checkout the experiment imports from `./baseAgent`, pinned by `harness.commit` in its configuration and by the tags `harness-a12-v1` to `harness-a12-v5`. `HARNESS_FILES` lists the files of it whose hashes enter the experiment's code identity. | Experiment 1's `config/experiment1_v15.json` (`harness`); `baseagent/production/identity.py` (`HARNESS_FILES`; the old path `experiments/agenticcapital_production/` is an alias) | "baseAgent at commit `281a8de` (v0.1.0)" |
| 2 | **The minimal agent harness.** A placebo decision scaffold: an agent that "uses a harness" makes the model's own decision as an agent, so its behaviour is byte-identical to a plain agent's. It is the control for the LLM tier. | `augment/harness.py` | "the minimal (placebo) harness" |
| 3 | **An agentic LLM harness.** An agent framework such as Goose, given to an agent as an optional, POLA-governed capability. | project purpose (`CLAUDE.md`); `augment.augmented_goose_backend` | "the Goose capability" or "an agentic harness capability" |
| 4 | **The experiment-harness package.** Infrastructure for running agent-harness experiments across baseAgent's models: provenance tiers, preflights, parity checks, and (from plan item T0-3) the replay oracle. | `experiments/harness/` | "the `experiments/harness` tooling" |
| 5 | **The implementation that the formal results constrain.** In the harness-alignment contract, "the harness" is the simulation code that must implement the institution the Lean theorems are about. | Agentic Capital's `HARNESS_ALIGNMENT.md` | "the simulated institution" |
| 6 | **The proof harness.** The mathAgents package that runs the Lean gates (G-KERNEL, G-NAME, G-BLUEPRINT) and the dossier pipeline. | `pyproject.toml` (`proofs` extra); the agent team's instructions | "the mathAgents gates" |
| 7 | **A test harness.** A script that drives a page or a program under test, such as the Playwright end-to-end harnesses or the Codex confinement self-test. | `*/tests/*_e2e.mjs`; `scripts/codex_confine_selftest.sh` | "the end-to-end test" |

<!-- source: sense 1: Projects/AgenticCapital/experiment1/config/experiment1_v15.json; sense 5: Projects/AgenticCapital/HARNESS_ALIGNMENT.md; sense 6: .claude/CLAUDE.md -->

Senses 1 and 5 overlap: both are the simulation code Experiment 1 runs. Sense 1 names it as a pinned dependency,
and sense 5 as an object of verification.

## Version names

| Name | Meaning |
|---|---|
| `v0.1.0` | The annotated tag on commit `281a8de`, the code behind Experiment 1's existing record (`CHANGELOG.md`, `[0.1.0]`). |
| `harness-a12-v1` … `harness-a12-v5` | The commits Experiment 1 pinned, in order (see `CHANGELOG.md`). `harness-a12-v5` is the same commit as `v0.1.0`. |
| `0.2.0.dev0` | `main` while 0.2 was in development (until the 0.2.0 release). |
| `v0.2.0` | The annotated tag of the 0.2.0 release (integration plan item T3-3). Experiment 1's final runs (T5-1) do not pin it: each pins the 0.2.x wheel its configuration names: v16 on v0.2.3; v17 to v20 on v0.2.4 to v0.2.7 (the four analysed models ran under v16, v19 and v20). |
| v15 | Experiment 1's configuration and simulation version, `config/experiment1_v15.json`. The v15 market specification (plan item T1-6) is named after it. |
