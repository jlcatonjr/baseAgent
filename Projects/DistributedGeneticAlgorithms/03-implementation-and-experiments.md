# Implementation and Experiments — The Market as a Distributed Genetic Algorithm

**Project:** DistributedGeneticAlgorithms (baseAgent / ResearchTeam) · **Date:** 2026-09-02
**Author:** Claude (Opus 4.8)
**Companion documents:** `01-literature-review.md` (the four research questions, RQ1–RQ4),
`02-formal-specification.md` (the operators, breeds, and rules), and the implementation in
`models/sugarscape.py` + `models/sugarscape_genetics.py` (Stages C1–C3).

> **Scope caveat (binding).** These experiments run at MODERATE scale (hundreds of agents, tens to a
> couple hundred ticks, several seeds). They deliberately do **not** reproduce the paper's 60,000–
> 100,000-period macro study, so the paper's *long-run* headline — heuristic (Basic) agents becoming
> only modestly less productive than Optimizers — is **not validated here**. Every short-run result is
> labelled as such. The experiments are designed to (a) exercise and sanity-check each mechanism, (b)
> surface the short-run behaviour, and (c) provide a reproducible harness the operator can later scale
> up (or reconcile against the authors' reference implementation) once network/compute allow.

---

## 1. The experiment harness

`experiments/dga_experiments.py` — a dependency-light, deterministic runner. It imports from
`models.sugarscape` and `models.sugarscape_genetics` (stdlib underneath), runs each experiment across a
set of seeds, collects the model's own telemetry, and writes results to
`experiments/results/<exp_id>.json` and `.csv` plus a human-readable `experiments/results/SUMMARY.md`.
Figures (when produced) go under the repository's canonical `figures/dga/`, and only if `matplotlib` is
importable (guarded); the CSV/JSON are the primary artifacts so the harness runs anywhere. Only
`SUMMARY.md` is committed — the bulky per-run `results/*.json|csv` and `figures/dga/*.png` are gitignored
(a local `experiments/results/.gitignore`, so it survives `researchteam update`).

Two profiles keep it tractable:

| Profile | Agents | Ticks | Seeds | Use |
|---------|--------|-------|-------|-----|
| `--quick` | 60 | 20 | 2 | smoke / CI (`tests/test_dga_experiments.py`) |
| `--full` | 300 | 120 | 6 | the reported runs (minutes, not hours) |

Telemetry consumed (emitted by `SugarscapeModel`): `population`, `total_sugar`, `total_spice`,
`average_price`, `births`, `capital`, `tfp`, `mean_theta`, `mean_r`, `mean_children`, `basic_share`,
`mean_gamma`, `herder_share`; plus module helpers `mean_welfare`, `gini`, and
`sugarscape_genetics.distribution_distance`. The harness is a pure consumer of this public surface; the
**one** supporting model change is a single added collector, `mean_r` (mean mutation rate, gated on
reproduction exactly like `mean_theta`), needed by E4 — everything else already existed.

Determinism: each experiment fixes its seed set; a re-run reproduces every number. The harness records
the model/commit context in the JSON so results are traceable.

---

## 2. Experiments

Each experiment names the research question it addresses, the model configuration, the metrics, and the
signature to look for. "Config" values are the `--full` profile.

### E1 — Carrying capacity and selection (baseline)
- **RQ:** none specific — a grounding/replication baseline that anchors the harness (the selection
  operator it exercises underlies RQ1's "selection = market exit").
- **Config:** `SugarscapeModel(n=300, seed=s)` — the base **single-good** Rule G/M model (Epstein &
  Axtell ch. 2; predates the two-good DGA tiers of `02`), 120 ticks, 6 seeds.
- **Metrics:** `population` trajectory; survivor mean `metabolism` vs initial; `gini` of surviving
  wealth.
- **Signature:** population dies off to a flat plateau; survivor metabolism < initial (selection);
  Gini well above 0 (skew). Replicates Epstein & Axtell ch. 2 and anchors the harness.

### E2 — Gains from trade and price convergence (exchange)
- **RQ:** RQ2 (the market institution computes efficient outcomes from simple willingness-to-pay/accept;
  Gode & Sunder; Axtell — mapped to RQ2 in `01` §4).
- **Config:** `exchange=True`, 120 ticks, 6 seeds.
- **Metrics:** `mean_welfare` at t0 vs tN; standard deviation of `average_price` early vs late.
- **Signature:** mean welfare rises; price dispersion narrows toward (but does not exactly reach) a
  competitive price — the paper's "approach with residual dispersion."

### E3 — Optimizer vs Basic vs mixed efficiency (breeds)
- **RQ:** RQ2 (the rationality gap).
- **Config:** `exchange=True, reproduction=True` with `breeds="optimizer"`, `"basic"`, and `0.5`;
  120 ticks, 6 seeds.
- **Metrics:** `mean_welfare`, `capital`, `tfp` trajectories per breed config; `basic_share` in the
  mixed run.
- **Signature (short-run):** Optimizers out-produce Basics; the mixed run's `basic_share` drifts
  toward the fitter breed. **Explicitly not** the paper's long-run parity — reported as the short-run
  direction, with the horizon stated. Because the first ~50 ticks are die-off-dominated, report `births`
  and an approximate generation count alongside `basic_share` so the drift is not misread as pure
  selection at this horizon (much of it is differential mortality).

### E4 — Distributed-GA search dynamics (reproduction/mutation/selection)
- **RQ:** RQ3 (search vs convergence) + RQ4 (macro fitness).
- **Config:** two arms — an Optimizer arm (`breeds="optimizer"`) for θ dynamics and a **Basic arm**
  (`breeds="basic"`) for the mutation-rate dynamics. `exchange=True, reproduction=True`, 120 ticks,
  6 seeds. (The Basic arm is REQUIRED for `mean_r`: Optimizer children re-draw `r` fresh each birth, so
  an Optimizer-only `mean_r` is pinned near the draw-distribution mean *by construction* and could never
  show self-regulation — reporting it would be a definitional null, not an empirical one. The two-arm
  design makes this contrast explicit.)
- **Metrics:** `mean_theta` (Optimizer arm) and `mean_r` (Basic arm) start-vs-end; final `capital`;
  `births` cumulative and an approximate generation count. (A `capital`/`tfp`-vs-**log(period)**
  trajectory is available in the collected series and is intended as a descriptive *figure*; the
  tabular harness records the endpoint, not the fitted series.)
- **Signature:** θ evolves downward (lower reproduction thresholds selected); report whether Basic-arm
  `mean_r` self-regulates (declines) or is noisy — an honest negative is a valid result at this horizon.
  For capital/TFP vs log(period): reported as a DESCRIPTIVE trajectory only. The Kauffman & Levin law is
  fitness vs log(**generations**), and 120 ticks span few reproduction waves, so this is NOT a test of
  the K-L signature (which needs the excluded long run); the number of generations reached is recorded
  so the reader can see how short the search actually was.

### E5 — Herding / crossover (spread of successful strategies)
- **RQ:** RQ3 (crossover as exploitation).
- **Config:** `exchange=True, reproduction=True, breeds=0.5` with `herding=True` vs `False`;
  120 ticks, 6 seeds.
- **Metrics:** dispersion (population stdev) of `theta`; `herder_share`; `mean_welfare`.
- **Signature:** herding reduces genome dispersion (a successful trait spreads) on average — noting
  this was noisy across seeds in short probes, so report the seed distribution, not a single number.

### E6 — Breed dynamics under breed mutation (C3)
- **RQ:** RQ2 (does the market select a breed?).
- **Config:** `exchange=True, reproduction=True, breed_mutation=True` starting from `breeds="basic"`,
  `"optimizer"`, and `0.5`; 120 ticks, 6 seeds.
- **Metrics:** `basic_share` trajectory; final breed composition; `births` + generation count.
- **Signature:** with breed itself mutable/selectable, composition drifts toward the breed that
  reproduces best under these conditions; report whether it converges to a single breed or a mix. As in
  E3, the early window is die-off-dominated, so drift is reported alongside births/generations and
  labelled as mortality-dominated at this horizon rather than pure selection.

### E7 — Operator ablation / mechanism-sensitivity
- **RQ:** RQ1 (which operators matter, and how much) — necessary-not-sufficient validity.
- **Config:** a full-model reference run vs runs with one operator removed (reproduction off; herding
  off; breed_mutation off), matched seeds.
- **Metrics:** `distribution_distance` of the final wealth distribution between each ablation and the
  reference, vs the same-config cross-seed distance (the noise floor). **Report `population` and
  cumulative `births` for every arm alongside the distance:** removing reproduction collapses the run to
  a small die-off survivor set, so the distance conflates a *shape* change with a *population-size*
  change — the distance measures overall OUTCOME change (size included), which is a legitimate but
  broader claim than "distribution shape moved." The per-arm N/births make that explicit.
- **Signature:** each operator's ablation moves the outcome by more than seed noise (a coarse ranking of
  operator importance). This is the model-sensitivity check the project can make without the 60k study;
  it establishes that the operators are *doing something*, NOT that the paper's quantitative claims hold,
  and NOT (given the N confound) a pure distribution-shape result.

---

## 3. Outputs

Per experiment: a JSON record (config, seeds, per-seed metric series, and cross-seed summary
statistics), a flat CSV (one row per seed × tick or per seed × summary, whichever fits the metric),
and a section in `SUMMARY.md` stating the observed signature and whether it matched the expectation.
Where `matplotlib` is available, a PNG per experiment under `figures/dga/`.

## 4. What these do and do not establish

- **Do:** exercise every implemented mechanism end-to-end; confirm the emergent baselines (E1, E2);
  quantify the short-run rationality gap (E3); trace short-run GA search dynamics (E4); test herding
  (E5) and breed selection (E6); and coarsely rank operator importance by ablation (E7).
- **Do not:** validate the paper's long-run (60k-period) breed-parity headline; establish the
  Kauffman & Levin fitness-vs-log-**generations** law (E4 spans too few generations at 120 ticks — its
  capital-vs-log-time plot is descriptive only); claim E7's distances are pure distribution-*shape*
  effects (they include the population-size change from removing reproduction); reproduce the paper's
  exact figures (the baseAgent landscape/parameters differ — see `02` `[PORT]` notes); or reconcile the
  mutation functional form and γ trade-direction against the authors' reference implementation
  (network-blocked here) — all remain named follow-ups.

## 5. Follow-ups (named, deferred)
Scale the `--full` profile to the paper's horizon on adequate compute; reconcile the `[PORT]` choices
(mutation Eq. 4; γ direction/price) against `github.com/zacharyejohnson/Academics`; add the paper's
asymmetric-consumption and vision-as-heritable-trait variants; compile the project deliverable after a
final 2-fold citation/claim audit.
