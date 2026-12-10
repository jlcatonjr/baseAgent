# Experiment Taxonomy — What the Updated Sugarscape Model Is Actually Running

**Project:** DistributedGeneticAlgorithms (baseAgent) · **Date:** 2026-09-02 · **Author:** Claude (Opus 4.8)
**Subject:** the seven experiments (E1–E7) in `experiments/dga_experiments.py`, classified along three
axes: (1) agentic — with vs without the LLM/confinement harness; (2) genetic-algorithm; (3) some other
kind. Results from the committed full-profile run (`experiments/results/SUMMARY.md`) are included.

---

## 1. Definitions used here (so the classification is precise)

**Axis 1 — "agentic."** In this codebase *agentic* has two distinct senses, and the axis the question
asks about is the second one (the harness):

- **Agent-based (ABM) sense — always true here.** Every experiment is an agent-based model: autonomous
  agents live on a toroidal grid, each reaching the world *only* through a scoped capability (POLA —
  `SugarView`/`ResourceView` + a private RNG), and each makes its own local decision (move, harvest,
  quote a trade) from its own state. This is true of all seven experiments.
- **Harness sense — the axis in the question.** The model has an *optional* augmented tier in which an
  agent's decision is delegated to an **LLM (or a frozen NN) through a mediated, budget-bounded,
  fail-closed backend running inside the confinement harness** (`augment/`, `confine-run.sh`,
  `augmented_goose_backend`). "Agentic **with** harness" = that tier is on (`llm_agents=…` or
  `decisions="llm"/"nn"` with an injected `backend`). "Agentic **without** harness" = native
  rule/heuristic agents, no LLM, no confinement — plain Python.

  **Finding: all seven experiments are agentic WITHOUT the harness.** None passes `llm_agents`,
  `backend`, or `decisions="nn"/"llm"`; every run uses `decisions="rule"` (the default). This is not
  incidental — the genetic-algorithm tiers (`reproduction`, `breeds`, `herding`, `breed_mutation`)
  **require `decisions="rule"`**, so the *per-agent* LLM decision tier (nn/llm movement/trade) and the
  GA remain **mutually exclusive** (per-agent nn/llm reproduction is a documented deferred seam).
  *Update (post-S10):* a *model-level* harness controller now DOES compose with the GA — the S10
  adaptive operator-rate controller (`operator_controller=`) runs a `ModelBackend` alongside
  reproduction under `decisions="rule"`. So the precise statement is: the GA excludes a *per-agent*
  LLM decision tier, but not a *model-level* LLM controller. None of the E1–E7 experiments here
  exercise either harness path.

**Axis 2 — "uses a genetic algorithm."** A genetic algorithm here means the three GA operators the
project maps onto market mechanisms, driven by heritable, mutating traits:
- **selection** = market exit (an agent that cannot afford both goods dies);
- **mutation** = trait deviation at rate `r` during asexual reproduction;
- **crossover** = herding (copying a fitter partner's traits).
Selection *alone* is not a GA (no heritable variation reproduced). An experiment "uses a GA" when
`reproduction=True` — i.e., there is a heritable genome (θ, and for Basics γ/δ/r) reproduced with
mutation and pruned by selection. "Full" GA additionally has crossover on (`herding=True`).

**Axis 3 — "some other kind."** An experiment that is agentic-ABM but is *not* a GA (no reproduction of
a heritable genome), or is a meta-study (ablation/statistics) layered on model runs.

---

## 2. Classification at a glance

| Exp | Config (beyond `n`, `steps`, seeds) | Agentic w/ harness? | Agentic w/o harness? | Uses GA? (operators active) | Other kind? |
|-----|-------------------------------------|:---:|:---:|-----|-----|
| **E1** | single-good base (Rule G+M) | No | **Yes** | **No** — selection (death) only; no reproduction/mutation/crossover | carrying-capacity / selection ABM |
| **E2** | `exchange=True` | No | **Yes** | **No** — bilateral trade, no reproduction | market-equilibration ABM |
| **E3** | `exchange, reproduction`, breeds ∈ {opt, basic, mixed} | No | **Yes** | **Yes — weak GA** (mutation + selection; no crossover) | — |
| **E4** | `exchange, reproduction`; opt arm + basic arm | No | **Yes** | **Yes — weak GA** (mutation + selection); measures GA *search dynamics* | — |
| **E5** | `exchange, reproduction, breeds=0.5, herding` on/off | No | **Yes** | **Yes — full GA when herding on** (mutation + **crossover** + selection) | control arm (herding off) is weak-GA |
| **E6** | `exchange, reproduction, breed_mutation` | No | **Yes** | **Yes — GA with an extra evolving locus** (breed is itself a mutable gene) | — |
| **E7** | ablations of a full-GA reference | No | **Yes** | **Yes — meta** (reference is full GA; arms remove GA operators) | **Yes** — comparative / mechanism-sensitivity study |

**Summary:** 0 of 7 are agentic-with-harness; 7 of 7 are agentic-without-harness; 5 of 7 use a genetic
algorithm (E3–E7); 2 of 7 (E1, E2) are non-GA agent-based experiments; E7 is additionally a meta
(ablation) study.

---

## 3. Per-experiment detail (with results, full profile: n=300, 120 ticks, 6 seeds)

### E1 — Carrying capacity & selection (baseline) — *ABM, not a GA*
Native single-good Rule G (growback) + Rule M (movement) agents; no reproduction, so the only
evolutionary force is **selection by death**. It exists to anchor the harness and reproduce Epstein &
Axtell ch. 2.
- **Results:** population dies off (peak 300 → ~193, seed 1); survivor mean metabolism **1.90** vs
  initial **~2.48** (selection favours lower consumption); surviving-wealth **Gini ≈ 0.37** (mean over
  6 seeds). Not a GA — there is no reproduced, mutating genome.

### E2 — Gains from trade & price convergence — *ABM, not a GA*
Native two-good Optimizer agents; the model-owned `Market` runs bilateral exchange. No reproduction.
- **Results:** mean welfare rose in **6/6** seeds; price dispersion narrowed (early→late) in **6/6**.
  A market-equilibration experiment, not a GA.

### E3 — Optimizer vs Basic vs mixed efficiency — *weak GA (mutation + selection)*
Adds `reproduction=True`: agents carry a heritable reproduction ratio θ, mutated at rate `r`, pruned by
death — a genetic algorithm *without* crossover (herding off). Compares the neoclassical (Optimizer) and
heuristic (Basic) breeds.
- **Results (short-run):** Optimizer mean welfare **19.05** vs Basic **1.17**; the mixed run's Basic
  share drifted 0.46 → 0.59 (seed 1) over **~87 generations / 26,012 births**. Short-run Optimizer
  dominance — explicitly **not** the paper's long-run parity (which needs the excluded 60k study).

### E4 — Distributed-GA search dynamics — *weak GA (mutation + selection), the core GA experiment*
Two arms so the mutation-rate signal is observable: an Optimizer arm (θ dynamics) and a **Basic arm**
(mean `r`, which is heritable only for Basics — Optimizer children redraw `r` fresh, so an Optimizer-only
`mean_r` is pinned by construction).
- **Results:** θ fell in **6/6** seeds (2.78 → 1.23, seed 1 — selection pulls the reproduction threshold
  down); Basic `mean_r` declined in **5/6** seeds (0.069 → 0.031, seed 1 — *directional* self-regulation,
  not asserted at this horizon). Capital-vs-log(period) is descriptive only — 120 ticks span too few
  *generations* to test the Kauffman–Levin log-generations law.

### E5 — Herding / crossover — *full GA when herding on (mutation + crossover + selection)*
The only experiment that turns on the **crossover** operator (herding: model-mediated copying of a
fitter partner's traits). The herding-off arm is the weak-GA control.
- **Results:** herding reduced θ dispersion in **3/6** seeds (noisy at this horizon — reported as a
  distribution, not a signature).

### E6 — Breed dynamics under breed mutation — *GA with breed as an evolving gene*
`breed_mutation=True`: breed itself is a mutable Boolean over one unified genome, so the *breed* can be
selected, not just the traits within a breed.
- **Results:** starting mixed (seed 1) composition drifts; reported with births/generations and
  labelled mortality-dominated at 120 ticks (not pure selection).

### E7 — Operator ablation / mechanism-sensitivity — *GA meta-experiment + "other kind"*
Runs a full-GA reference (reproduction + herding + breed_mutation) and three ablations, each removing one
operator, and measures how far the outcome wealth distribution moves (`distribution_distance`) versus the
same-config cross-seed **noise floor**. This is a *comparative/statistical* study layered on GA runs — a
different kind of experiment.
- **Results:** noise floor **1.236**; herding_off **2.13** > reproduction_off **1.70** >
  breed_mutation_off **1.32** — every operator's removal moves the outcome by more than seed noise
  (each is "doing something"). **Caveat:** removing reproduction collapses the population (ref pop 1827,
  births 11,239 → ablation pop 84, births 0), so the distance conflates a *shape* change with a
  *population-size* change; the per-arm N/births are reported so this is explicit. A coarse
  (necessary-not-sufficient) sensitivity ranking, **not** a distribution-shape result and **not** a
  validation of the paper's quantitative claims.

---

## 4. What the model can do that NO experiment here exercises

The updated model *supports* an **agentic-with-harness** tier that the experiment suite deliberately
does not use:
- **LLM movement** (single-good): `SugarscapeModel(llm_agents=…, backend=augmented_goose_backend(…))` —
  each agent's move is an LLM choice over the same legal candidate set, mediated and fail-closed, run in
  the confinement harness.
- **LLM/NN trade reservation** (exchange): `decisions="llm"` or `"nn"` with an injected backend — the
  agent's reservation markup is decided by an LLM or a frozen sklearn NN.

Because the GA tiers require `decisions="rule"`, **you cannot currently run a genetic-algorithm
experiment with individual agents whose per-tick decisions come through the LLM harness** — combining
them (LLM-driven agents that also reproduce/mutate/herd) is the named deferred seam (Track A.2 S3/S1).
*(A model-LEVEL LLM controller does compose with the GA — see S10 above — so this exclusion is about
per-agent decisions, not all harness use.)* So on the harness axis the current
suite is uniformly "without harness"; a genuinely *agentic-with-harness* experiment is future work.

## 5. One-line answer to the question

All seven experiments are **agentic without the harness** (native, POLA-scoped ABM agents; no LLM);
**none** are agentic with the harness. **E3–E7 are genetic-algorithm experiments** (E3/E4 weak = mutation
+ selection; E5 full = adds crossover/herding; E6 evolves breed itself; E7 is a GA ablation study).
**E1 and E2 are non-GA agent-based experiments** (carrying-capacity/selection and market equilibration).
