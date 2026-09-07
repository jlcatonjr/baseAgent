# STATUS — Agent-Harness Experiments

**Project:** `Projects/AgentHarnessExperiments/`
**Created:** 2026-09-07 · **Author:** Claude (Opus 4.8, ResearchTeam roles), on operator request
**Plan of record:** `tmp/by-week/2026-W37/missing-domain-projects.plan.md` (+ `.steps.csv`)
**Prior build record:** `tmp/by-week/2026-W37/general-harness-build.{plan.md,steps.csv}`;
`docs/agent-harness-experiment-handoff.md`

## Purpose

Documentation of baseAgent's **registry-driven, within-model agent-harness experiment program** — the
modeling medium, containment rungs L0–L1, S4-gated. It describes, from evidence on disk, the experiment
registry and its taxonomy-cell model, the informed-control catalogue the falsification spine requires,
the stub-first run protocol, and the three standing empirical priors. Source of record on disk:
`experiments/harness/` (`provenance.py`, `spec.py`, `registry.csv`, `metrics.py`, `runner.py`,
`boundary.py`), `augment/{validity,llm_choice,manager}.py`, `models/{schelling,sugarscape,zi_traders,
axtell_firms}.py`, `experiments/live/`, and the handoff / TAXONOMY / GLOSSARY docs.

## ⚠️ NO LIVE RUNS EXECUTED (binding honesty statement)

**No live-LLM experiment has been run in this program — every path to date used a zero-spend stub**
(`docs/agent-harness-experiment-handoff.md:26–28`). This project documents the registry, the controls,
and the run *protocol*; it advances no cell from `built` to a verdict, and it invents no metric value,
seed, budget, or verdict. The three empirical priors (Schelling positive, Sugarscape null, ZI negative)
are reported as **priors from earlier tiny-scale runs**, never as new measured results. Every built
within-model cell currently reports `INCONCLUSIVE-necessary-gates-pending` by design, because no
per-cell informed control is registered (`experiments/harness/runner.py:92–95`).

## Phase status

| Phase | Deliverable | State | Gate |
|-------|-------------|-------|------|
| 0 Scope | `00-topic-scoping-and-research-plan.md` | **DRAFT — audit-ready** | `[INTERNAL]` path-grounded; awaiting `@adversarial` + `@conflict-auditor` |
| 1 Registry | `01-experiment-registry.md` | **DRAFT — audit-ready** | `[INTERNAL]` grounded to `registry.csv`/`spec.py`/`provenance.py` AVAILABLE |
| 2 Controls | `02-informed-control-catalogue.md` | **DRAFT — audit-ready** | `[INTERNAL]` grounded to `validity.py`/`metrics.py`; owed controls named per ABM |
| 3 Protocol | `03-run-protocol-and-empirical-priors.md` | **DRAFT — audit-ready** | `[INTERNAL]` grounded to `runner.py`/`run-live.sh`; priors framed as priors |
| 4 Conclusion | `04-conclusion-and-executive-summary.md` | **DRAFT — audit-ready** | synthesis + exec summary; DGA-W3 as sharpest open work |
| — Refs | `references/bibliography.bib` | **VERIFIED (reused-verbatim)** | 10 entries copied verbatim from sibling verified `.bib` files; no new external source |
| 5 Audit ledger | `05-*` | **NOT AUTHORED** | owned by `@orchestrator`; left audit-ready |

## Binding discipline

- **Well-formed is not resolved.** No external source was characterized from memory; every external
  entry is copied verbatim from an already-verified sibling bibliography (ABMComputation,
  LLMAgentStrategies, DistributedGeneticAlgorithms). Any source not so verified is excluded and would be
  marked UNVERIFIED.
- **Internal claims are path-grounded.** Every infrastructure claim cites a repo file:line
  (`[INTERNAL]`, source of record).
- **No fabricated results.** See the honesty statement above — this is the fail-closed core of the
  project.
- **S4 is necessary, not sufficient.** Passing RAN→MOVED→WHY drives residual doubt to human review; it
  does not prove a mechanism valid (`augment/validity.py:21–22`).

## Cross-project relationships

- **Consumes** `Projects/LLMAgentStrategies/` (S1–S10 integration strategies; the S4 validity protocol)
  and `Projects/DistributedGeneticAlgorithms/` (the DGA controllers and evolutionary-economics anchors)
  rather than redoing them.
- **References** `Projects/GLOSSARY-market-and-llm-experiments.md` (shared vocabulary: Invariant I,
  theory-null vs informed control, silent-cartel signature) and `Projects/AgenticCapital/`
  (carrying-capacity / Alchian population theory as a theory-null).
- **Fences off** the secure-production medium (L2–L5, `experiments/harness/boundary.py`) — cited only to
  keep a modeling result from being imported as a containment claim.

## Open items (see `04-conclusion-and-executive-summary.md` §"Open items")

1. Register the Schelling best-response informed control (highest leverage; unblocks SCH-W1's WHY gate).
2. Decide + document `higher_is_better` / hypothesis direction per cell before any run.
3. Run SCH-W1 for real on a cheap model (≥6 seeds); record spend, fallback rate, distribution, verdict.
4. Port to SUG-W1 and AX-W1 with their informed controls.
5. Build the ZI GD/ZIP informed control (ZI-W1 as calibrator).
6. **DGA-W3** — the scoped, budgeted, revocable born-child model-access grant (sharpest open work).
7. Commit policy: branch off `main`; commit infra, then results separately (build is uncommitted).
