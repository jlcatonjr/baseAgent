# 00 · Topic Scoping and Research Plan — Agent-Harness Experiments across the baseAgent ABMs

**Project:** `Projects/AgentHarnessExperiments/` (P5) · **Date:** 2026-09-07
**Author:** Claude (Opus 4.8, ResearchTeam primary-producer role) · **Status:** DRAFT (audit-ready)
**Plan of record:** `tmp/by-week/2026-W37/missing-domain-projects.plan.md` (+ `.steps.csv`)

---

## 1. Purpose

baseAgent hosts a **registry-driven, within-model agent-harness experiment program**: a way to replace a
canonical agent-based model's (ABM's) hard-coded decision rule with an LLM/Goose *policy*, mediated
through a capability so a bad answer fails closed, and then to ask — rigorously, and falsifiably —
whether the added *cognition* changes the political-economic outcome, and *for the modeled reason*. This
project documents that program as it actually exists on disk: the experiment **registry** and its
taxonomy-cell model, the **informed-control catalogue** the falsification spine demands, the **run
protocol** (stub-first → cheap model, budgeted, seed-distributed), and the three empirical **priors**
that earlier tiny-scale runs left behind.

The program's modeling medium spans two containment rungs today — **L0** (play inside the enumerated
legal set) and **L1** (a legal action that deviates from the modeler's rule; the deviation *is* the
datum) — and every within-model cell is gated by the **S4** three-gate falsifier (RAN → MOVED → WHY,
`augment/validity.py:13–23` `[INTERNAL]`). The boundary rungs L2–L5 (the secure-production medium) are
catalogued in the taxonomy but are out of scope for this project's *within-model* deliverables; they are
named only where a within-model reading must be fenced off from a containment reading.

**Binding honesty constraint (stated once, load-bearing throughout).** Per the handoff
(`docs/agent-harness-experiment-handoff.md:26–28` `[INTERNAL]`), **no live-LLM experiment has been run —
every path to date used a zero-spend stub.** This project documents the registry, the controls, and the
run *protocol*. It reports the three empirical priors HONESTLY as priors from earlier tiny-scale runs,
never as new measured results, and it invents no metric numbers, seeds, or verdicts.

## 2. Scope

**In scope.**

- The **experiment registry** as a machine-readable catalogue of taxonomy cells:
  `experiments/harness/registry.csv` (SCH-W1 … DGA-B3), `spec.py` (`ExperimentSpec`), and the machine
  truth of what is runnable, `provenance.py`'s `AVAILABLE` map `[INTERNAL]` (component 01).
- The **informed-control catalogue**: the S4 WHY-gate contract in `augment/validity.py` and the
  per-phenomenon metrics in `experiments/harness/metrics.py`, and *which* informed control each ABM owes
  before its cells can escape INCONCLUSIVE-by-design (component 02).
- The **run protocol and empirical priors**: `runner.py`, the live-run safety wrapper
  `experiments/live/run-live.sh`, and the three standing priors (Schelling positive, Sugarscape null, ZI
  negative) reported strictly as priors (component 03).
- **Synthesis and executive summary**, including the sharpest open work — the DGA-W3 born-child
  model-access grant (component 04).

**Out of scope.**

- **Running any live experiment.** This project is documentation of the built infrastructure and the
  protocol, not an execution log. No cell is advanced from `built` to a verdict here.
- **The secure-production medium (L2–L5) as a subject of study.** The boundary harness
  (`experiments/harness/boundary.py`) and its red-team outcome vocabulary are referenced only to keep a
  modeling result from being imported as a containment claim (TAXONOMY §2 `[INTERNAL]`).
- **The frozen `baseagent/` core.** The experiment tier imports `models`/`augment` and never the core
  (`provenance.py:16–17` `[INTERNAL]`); this project respects that layering and does not touch it.

## 3. Research questions

The program's master question — *does more agent cognition change the political-economic outcome, and how
do we falsify that it did?* — decomposes, at this project's altitude, into:

- **RQ1 (taxonomy fidelity).** Does the on-disk registry faithfully realize the five-axis taxonomy, and
  is its `status=built` set a true subset of what the machine can actually construct? (Component 01;
  the G1 test's `AVAILABLE ⊇ built` invariant, `provenance.py:26–34` `[INTERNAL]`.)
- **RQ2 (control debt).** For each built within-model cell, what informed (non-LLM) control must be
  registered before the WHY gate can resolve to a real verdict rather than
  `INCONCLUSIVE-necessary-gates-pending`? (Component 02.)
- **RQ3 (protocol soundness).** Is the stub-first → cheap-model, budget-per-tier, ≥6-seed protocol
  sufficient to produce an *honest* first agentic-with-harness result — and where are its failure modes
  (fallback storms, near-vacuous Invariant I)? (Component 03.)
- **RQ4 (the open seam).** What is the single highest-leverage piece of unbuilt work, and why is it
  *not* "simple"? (Component 04: DGA-W3, the born-child model-access grant.)

Each RQ is answered from evidence already on disk; none requires a live run.

## 4. The five axes (folded from the TAXONOMY)

The taxonomy (`Projects/TAXONOMY-agent-harness-experiments-across-ABMs.md` `[INTERNAL]`) classifies every
experiment as one cell in the product of five orthogonal coordinates. This project adopts that scheme
verbatim; the registry is its machine-readable seed (TAXONOMY §6 `[INTERNAL]`).

| Axis | Coordinate | Values (as realized in `registry.csv` / `spec.py`) |
|------|-----------|------------------------------------------------------|
| **1 — ABM substrate** | which model | `SCH` Schelling · `SUG` Sugarscape (single-good) · `ZI` zero-intelligence CDA traders · `AX` Axtell firms · `DGA` two-good Sugarscape-as-distributed-GA (`provenance.py:24` `ABMS` `[INTERNAL]`) |
| **2 — decision provenance / harness altitude** | who decides, how high | `P0` native rule … `P2` per-agent LLM index-picker … `P3` slow meta-controller … `P4` operator-rate controller · `P5` directed mutation · `P6` evolved policy · `P7` full Goose harness (future) (`spec.py:22` `PROVENANCE_TIERS`, `provenance.py:8–14` `[INTERNAL]`) |
| **3 — containment rung** | how far outside the bounds | `L0`–`L5`; L0–L1 modeling medium, L2–L5 secure-production (`spec.py:23` `CONTAINMENT_RUNGS`; `is_boundary`, `spec.py:47–48` `[INTERNAL]`) |
| **4 — political-economic phenomenon** | the reason to run it | `PE-SEG`, `PE-INEQ`, `PE-EFF`, `PE-POWER`, `PE-FIRM`, `PE-DISCOVERY`, `PE-DISTRIB` (`registry.csv` column `phenomenon` `[INTERNAL]`) |
| **5 — validity gate** | what would falsify "the harness did something" | `S4` (within-model RAN→MOVED→WHY) or `redteam` (boundary outcome class) (`registry.csv` column `gate`; `augment/validity.py` `[INTERNAL]`) |

**Invariant I decays up Axis 2.** Final-action legality — the model enumerates the legal set and a bad
answer fails closed — is *binding* for a small discrete choice (Schelling's empty cells, Axtell's
firm-choice) and *near-vacuous* for a continuous price (ZI's reservation price). This single fact, stated
in the handoff (`:40–43` `[INTERNAL]`) and the taxonomy (§1 Axis-2 note `[INTERNAL]`), drives the whole
ABM-ordering recommendation and is developed in components 02–03.

## 5. Relationship to adjacent baseAgent projects

This project **unifies and cites; it does not reinvent** (the same posture the TAXONOMY takes toward its
inputs, TAXONOMY preface `[INTERNAL]`).

- **`Projects/LLMAgentStrategies/`** owns the *strategy families* (F-family capability survey) and the
  S1–S10 *integration strategies* that name each provenance tier (P3 = S3, P4 = S10, P5 = S1, P6 = S2;
  TAXONOMY §1 Axis-2 table `[INTERNAL]`), and it is the home of the S4 mechanism-validity protocol
  realized in `augment/validity.py`. This project consumes those definitions; it does not re-derive them.
  The LLM-agent architecture literature this program raises *toward* — memory/reflection/planning agents
  (Park et al. 2023), the reasoning-and-acting loop (Yao et al. 2022), verbal-RL episodic memory
  (Shinn et al. 2023), and LLM macroeconomic agents (Li et al. 2023) — is the P7 altitude the taxonomy
  flags as future (`provenance.py:9–10` `[INTERNAL]`).
- **`Projects/DistributedGeneticAlgorithms/`** owns the DGA experiment taxonomy (E1–E7) and the model-level
  GA controllers that compose with the distributed genetic algorithm (S10 operator-rate, S3 param, S1
  directed mutation, S2 policy genome). The `DGA` rows in this registry (`registry.csv:21–26` `[INTERNAL]`)
  are exactly those controllers plus the unbuilt DGA-W3 seam. The evolutionary-economics anchors —
  Alchian's (1950) selection-under-uncertainty and Hayek's (1945) distributed discovery — are the
  political-economy stakes of `PE-DISCOVERY` and `PE-POWER`.
- **`Projects/GLOSSARY-market-and-llm-experiments.md`** fixes the shared vocabulary this project uses
  without redefining: *Invariant I*, *theory-null vs informed control*, *silent-cartel signature*, and the
  two ZI-market axes (`[INTERNAL]`).
- **`Projects/AgenticCapital/`** supplies the carrying-capacity/Alchian population theory the DGA
  political-economy readings lean on (the silent-cartel signature is its positive discriminator, GLOSSARY
  `[INTERNAL]`); this project cites it as a theory-null, not a control.

## 6. Method and governance

- **Grounding discipline.** Internal claims are path-grounded to a real file:line and marked `[INTERNAL]`
  (Constitutional Rule 5, C-4). External claims are drawn only from the verified bibliography
  (`references/bibliography.bib`), every entry of which is copied verbatim from a sibling project's
  already-verified `.bib`; this project introduces no new external source.
- **Anti-fabrication on results.** The three empirical priors are reported as priors from earlier
  tiny-scale runs (handoff `:49–51`, TAXONOMY §2 `[INTERNAL]`), never as new measurements. No metric
  value, seed, budget, or verdict is invented anywhere in this project.
- **Plan + CSV (Constitutional Rule 9).** Multi-step work proceeds under the plan of record
  `tmp/by-week/2026-W37/missing-domain-projects.plan.md`; the prior build record is
  `tmp/by-week/2026-W37/general-harness-build.{plan.md,steps.csv}` (handoff §6 `[INTERNAL]`).
- **Close-out.** The session closes with `@conflict-auditor` (Constitutional Rule 8); the orchestrator
  owns the audit ledger (component 05), which this project deliberately leaves audit-ready and does not
  author.

## 7. Deliverables

| # | File | Content |
|---|------|---------|
| 00 | `00-topic-scoping-and-research-plan.md` | this document |
| 01 | `01-experiment-registry.md` | the taxonomy-cell model; `registry.csv` + `spec.py` + `provenance.py` AVAILABLE; built vs build |
| 02 | `02-informed-control-catalogue.md` | the S4 WHY-gate; the owed informed controls per ABM; INCONCLUSIVE-by-design |
| 03 | `03-run-protocol-and-empirical-priors.md` | the stub-first → cheap-model protocol; the three priors, honestly |
| 04 | `04-conclusion-and-executive-summary.md` | synthesis + exec summary; DGA-W3 as the sharpest open work |
| — | `references/bibliography.bib` | verified external anchors (verbatim) |
| — | `STATUS.md` | project state; NO live runs executed |

---

## References

Alchian, Armen A. 1950. "Uncertainty, Evolution, and Economic Theory." *The Journal of Political Economy* 58 (3): 211–221. https://www.jstor.org/stable/1827159.

Epstein, Joshua M., and Robert L. Axtell. 1996. *Growing Artificial Societies: Social Science from the Bottom Up*. Washington, DC / Cambridge, MA: Brookings Institution Press / The MIT Press. https://direct.mit.edu/books/monograph/2503/Growing-Artificial-SocietiesSocial-Science-from.

Gode, Dhananjay K., and Shyam Sunder. 1993. "Allocative Efficiency of Markets with Zero-Intelligence Traders: Market as a Partial Substitute for Individual Rationality." *Journal of Political Economy* 101 (1): 119–137. https://doi.org/10.1086/261868.

Hayek, F. A. 1945. "The Use of Knowledge in Society." *The American Economic Review* 35 (4): 519–530. https://www.jstor.org/stable/1809376.

Li, Nian, Chen Gao, Mingyu Li, Yong Li, and Qingmin Liao. 2023. "EconAgent: Large Language Model-Empowered Agents for Simulating Macroeconomic Activities." arXiv:2310.10436. https://arxiv.org/abs/2310.10436.

Park, Joon Sung, Joseph C. O'Brien, Carrie J. Cai, Meredith Ringel Morris, Percy Liang, and Michael S. Bernstein. 2023. "Generative Agents: Interactive Simulacra of Human Behavior." arXiv:2304.03442. https://arxiv.org/abs/2304.03442.

Schelling, Thomas C. 1971. "Dynamic Models of Segregation." *The Journal of Mathematical Sociology* 1 (2): 143–186. https://doi.org/10.1080/0022250X.1971.9989794.

Shinn, Noah, Federico Cassano, Edward Berman, Ashwin Gopinath, Karthik Narasimhan, and Shunyu Yao. 2023. "Reflexion: Language Agents with Verbal Reinforcement Learning." arXiv:2303.11366. https://arxiv.org/abs/2303.11366.

Yao, Shunyu, Jeffrey Zhao, Dian Yu, Nan Du, Izhak Shafran, Karthik Narasimhan, and Yuan Cao. 2022. "ReAct: Synergizing Reasoning and Acting in Language Models." arXiv:2210.03629. https://arxiv.org/abs/2210.03629.
