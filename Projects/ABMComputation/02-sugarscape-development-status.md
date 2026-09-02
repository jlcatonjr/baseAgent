# Sugarscape Development Status — Progress Review and the Missing Distributed-GA Tier

**Date:** 2026-09-02
**Scope:** `models/sugarscape.py` and its test/port surface on baseAgent
**Author:** Claude (Opus 4.8), on operator request
**Purpose:** Assess Sugarscape development progress and determine whether the "phase 3 / genetic
algorithm" tier has been completed. Per operator clarification, "genetics" here refers to the
conception in Johnson, Caton, Miljkovic & Rayamajhee, *The Market Algorithm as Distributed Genetic
Algorithm* (working paper) — the market process itself modelled as a distributed genetic algorithm —
**not** Epstein & Axtell's biological sexual-reproduction rule.

---

## 1. Executive Summary

The Sugarscape model on baseAgent implements the movement/wealth layer (Epstein & Axtell 1996,
ch. 2) and the two-good trade layer (ch. 4), the latter in two staged commits ("Stage A" two-good
exchange, "Stage B" pluggable trade-decision backends), merged via PR #6. Measured against the
operator's conception (market-as-distributed-GA), the existing exchange tier corresponds to the
paper's **Optimizer breed** — neoclassical agents with Cobb-Douglas welfare, MRS valuation, and
geometric-mean bilateral pricing — **without reproduction**.

The **distributed genetic-algorithm layer is unimplemented.** None of the three GA operators the
paper defines exist in the model:

- **Selection** — market exit (this partially exists: agents die when a good goes negative), but
  there is **no reproduction** to complete the selection loop, so the population only shrinks.
- **Mutation** — heritable trait deviation during (asexual) firm reproduction: absent.
- **Crossover** — herding, i.e. copying traits of the wealthiest / most-reproductively-successful
  trade partner: absent.

There is also no heritable trait machinery (reproduction ratio θ, mutation rate r), no **Basic**
heuristic breed (reservation ratio γ, preference-change δ), and no population growth. So the
operator's recollection is correct: the genetic-algorithm tier remains to be built. It is a
*distinct* tier from the trade layer already merged.

---

## 2. What Is Implemented

| Tier | Mapping | Status | Evidence |
|------|---------|--------|----------|
| **Base** — Rule G (growback) + Rule M (movement); single good; die-off → carrying-capacity plateau; skewed wealth (Gini ≈ 0.37) | Epstein & Axtell ch. 2 | Complete | `tests/test_sugarscape.py` (6 tests) |
| **LLM movement tier** (opt-in, default off) — movement *choice* delegated to a mediated, fail-closed model call over the same legal candidate set | baseAgent extension | Complete | `tests/test_sugarscape_llm.py` |
| **Stage A** — two-good sugar+spice exchange; `ResourceView`, `TwoGoodSugarAgent` (Cobb-Douglas welfare movement + MRS quote); model-owned `Market` (Rule T, price = geometric mean of reservation MRS, atomic unit settlement) | ch. 4 / paper's **Optimizer breed** (no reproduction) | Complete (commit `d6497b2`) | `tests/test_sugarscape_exchange.py` (12 tests) |
| **Stage B** — pluggable `nn`/`llm` trade-reservation backends behind one `request_value` seam; fail-closed to rule MRS; H4 telemetry + degradation guard | ch. 4 (decision layer) | Complete (commit `488ba70`) | `tests/test_sugarscape_exchange_backends.py` (10 tests) |

Test counts on disk match the commit claims (6 + LLM + 12 + 10). The full-suite green counts
"410 after Stage A / 420 after Stage B" are stated in the commit-message bodies and were not
re-verifiable in this review (pytest is absent from the active interpreter); the per-file test
counts they accompany do check out.

**Architectural strengths carried through every tier** (they define the seams the GA tier must use):

- **Invariant I (model-mediated interaction).** Agents only *quote* from their own state; the
  model-owned `Market` performs all matching (`Market.run`/`_neighbours`) and settlement (`_trade_pair`)
  in `models/sugarscape_agents.py` (the agent/market layer, extracted 2026-09-02; re-exported from
  `models.sugarscape`). No agent reads or mutates another agent's holdings.
- **Parity firewall.** Each opt-in tier is guarded so that with it off, construction and RNG draw
  order are byte-identical to the prior version — which is what keeps earlier tests valid.
- **POLA.** Each agent reaches the world only through a scoped capability (`SugarView` /
  `ResourceView`) minted by the model; it never holds the `SugarField`, the `Grid`, or the model.
- **Determinism + fail-closed augmentation.** Private per-agent RNG substreams; any augmentation
  failure degrades to the deterministic rule, with H4 "did it actually run" detectors.

---

## 3. What Is Missing: The Distributed-GA Tier (Johnson et al.)

The paper defines the market as a genetic algorithm by locating each GA operator inside a market
mechanism. Mapping the paper onto the current model:

| GA operator | Paper's market mechanism | In model today? |
|-------------|--------------------------|-----------------|
| **Selection** | Market exit — agents that cannot afford to operate die; this removes the worst strategies | Partial — death on negative good exists (`pay_metabolism`); no reproduction to close the loop |
| **Mutation** | Trait deviation at rate `r` during **asexual** firm reproduction; `r` is itself heritable/mutable; continuous traits mutate multiplicatively (symmetric in log-space), Booleans flip | Absent |
| **Crossover** | **Herding** — a herding agent copies (at crossover rate `k≈0.5`) traits of the wealthiest, or most-living-children, trade partner it has met | Absent |

Additional missing machinery:

- **Heritable/mutable traits.** Reproduction ratio `θ` (multiplier of initial endowment required to
  reproduce; `R_i = θ_i·ε_i`) — for Optimizers this is *the lone heritable trait*. For Basics also
  `γ` (reservation ratio), `δ` (preference-change), and `r` (mutation rate).
- **Asexual, wealth-triggered reproduction.** When holdings of *both* goods exceed the reproduction
  criteria, spawn a child on an empty neighbouring cell and give it half the reproduction criteria of
  each good; the child inherits parent traits with mutation. This is what lets the population **grow**
  (the current model's population is monotone non-increasing by design, `models/sugarscape.py:13`).
- **The Basic heuristic breed.** Agents holding a scalar reservation ratio `γ` (preferred
  water:sugar ratio), trading by `γ` rather than recomputed MRS, adjusting `γ` each period toward the
  reproduction ratio via `δ`. Distinct from the existing Optimizer (MRS/Cobb-Douglas) agents.
- **Macro/fitness telemetry.** Capital (= number of firms/agents), total factor productivity
  `A = Y/K`, wealth-per-capital — the paper's fitness analogues, tracked as emergent outcomes.

### 3.1 Fit to the existing model

The paper's GA model is **inherently two-good** (γ, MRS, and the reproduction criteria all require
two goods; the paper notes the scalar-γ form "would not be possible in a system containing more than
two goods"). The existing Stage A/B two-good exchange model is therefore the correct foundation — the
Optimizer breed is already built. The GA layer is an *additive* tier: heritable traits + the three
operators + asexual reproduction, opt-in and default-off behind the established parity firewall.

The operator's initial preference for a "single-good first" landscape was given under the
biological-reproduction reading; it does not carry over to this conception, since the distributed-GA
model is two-good by construction. The equivalent minimal-increment path here is to build the GA
operators on the existing two-good Optimizer agents first (reproduction ratio `θ` as the single
heritable trait — exactly the paper's Optimizer run), then add the Basic breed and herding.

---

## 4. Documentation Gap

The original phasing plan referenced by the Stage A commit
(`tmp/by-week/2026-W36/sugarscape-exchange-integration.plan.md`) lived under gitignored `tmp/`
(`.gitignore` line 2 ignores `tmp/`) and is **no longer on disk**, so the authoritative stage
roadmap that numbers this work as a later phase is not recoverable from the repository. Any phase
numbering used for planning should be reconstructed and committed to a tracked location. (Note: the
`Projects/LLMAgentStrategies/` "five-stage roadmap" is a *separate* roadmap about LLM strategy
families — its taxonomy runs to the F-family range, through F10+ — not the Sugarscape / market-GA
sequence.)

The reference implementation for the operator's conception is the authors' Python model at
`https://github.com/zacharyejohnson/Academics/tree/main/Sugarscape`.

---

## 5. Recommendation

Build the distributed-GA tier as **"Stage C"**, opt-in and default-off, on the existing two-good
exchange model, under the same governance the exchange work used (adversarial + code-hygiene, parity
firewall, determinism, model-mediated interaction). Sequence:

- **Stage C1 (first increment):** a **heritable reproduction ratio θ** (the lone heritable Optimizer
  trait) plus a per-agent **mutation rate r that is drawn at construction, not inherited**, on the
  two-good Optimizer agents; **asexual, wealth-triggered reproduction** (model-mediated: the model
  checks thresholds, spawns/places/endows the child, splits the endowment, and mutates the inherited
  θ at the child's own r); **selection** via existing exit. Telemetry: births, population (now able to
  grow), mean θ, mean living-children, and capital/TFP. This is the paper's Optimizer GA run. It
  realizes the GA's **mutation + selection** operators; crossover (herding) is Stage C2.
- **Stage C2 (follow-on, named seam):** the **Basic** heuristic breed (`γ`, `δ`) and **herding /
  crossover**; Basic–Optimizer mixed runs; the wealth-vs-child-count herding fitness metrics.

A Rule-9 plan and step CSV for Stage C1 exist at
`tmp/by-week/2026-W36/sugarscape-genetics-stagec.{plan.md,steps.csv}`. The operator also requested,
if beneficial, a ResearchTeam research project on distributed genetic algorithms; grounding the
implementation in the literature (Alchian 1950; Hayek 1945; Kauffman & Levin 1987; Holland;
Epstein & Axtell 1996; and this working paper) is worthwhile and is scoped separately under
`Projects/`.

---

## References

- Johnson, Zachary, James Lee Caton Jr, Dragan Miljkovic, and Veeshan Rayamajhee. *The Market
  Algorithm as Distributed Genetic Algorithm.* Working paper. (Distributed-GA conception; Optimizer
  vs Basic breeds; mutation/crossover/selection mapped to reproduction/herding/exit.)
- Epstein, Joshua M., and Robert Axtell. *Growing Artificial Societies: Social Science from the
  Bottom Up.* Brookings Institution Press / MIT Press, 1996. (Ch. 2 movement/wealth; ch. 4 trade.)
- Repository evidence: `models/sugarscape.py`; `tests/test_sugarscape*.py`; commits `d6497b2`
  (Stage A), `488ba70` (Stage B); PR #6; `scratchpad/metaplan-coordination/status-sugarscape.md`.
- Reference model: `https://github.com/zacharyejohnson/Academics/tree/main/Sugarscape`.
