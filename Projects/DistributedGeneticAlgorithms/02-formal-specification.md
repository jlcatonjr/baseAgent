# Formal Specification — The Market as a Distributed Genetic Algorithm

**Status:** DRAFT (2026-09-02). Cross-checked against the source paper and the baseAgent
implementation. **All three stages are now implemented** in `models/sugarscape.py` + the operator
library `models/sugarscape_genetics.py`: C1 (mutation + selection on the Optimizer breed), C2 (the
Basic heuristic breed and the crossover operator = herding), and C3 (breed-switching by mutation over a
unified genome). The `[C2 — to build]` markers below are retained to show which mechanism each element
realizes; all are built and tested (`tests/test_sugarscape_genetics.py`, `tests/test_sugarscape_c2.py`,
`tests/test_sugarscape_c3.py`).
**Sources of truth:** Johnson, Caton, Miljkovic & Rayamajhee, *The Market Algorithm as Distributed
Genetic Algorithm* (working paper; §"Model") and its reference implementation
(`github.com/zacharyejohnson/Academics/tree/main/Sugarscape`); the baseAgent port in
`models/sugarscape.py` + `models/sugarscape_genetics.py` (Stages C1, C2, and C3 built).

This document states the model precisely enough to implement and to check an implementation against.
Where the baseAgent port deviates from the paper, the deviation is flagged **[PORT]**.

---

## 1. Objects

- **Environment.** A toroidal grid of cells; each cell carries per-good resource capacities and a
  growback rule (Rule G). Two goods: **sugar** and **water** (the baseAgent port names the second
  good **spice** — **[PORT]**, cosmetic). Goods are spatially anti-correlated (opposed peaks) so gains
  from trade are geographic.
- **Agents (firms).** Each agent is a unit of capital / a firm holding a stock of each good, a
  metabolism (consumption rate) per good, a vision, and a **genome** (below). Agents act through a
  scoped view of their own neighbourhood only (**[PORT]** POLA capability `ResourceView`; the paper
  does not formalize capability scoping).
- **Two breeds.**
  - **Optimizer** — neoclassical: values goods by a Cobb-Douglas welfare function and its marginal
    rate of substitution (MRS). Built in baseAgent as `TwoGoodSugarAgent`.
  - **Basic** — heuristic: values goods by a scalar reservation ratio `γ`, adjusted over time by a
    preference-change rate `δ`. **[C2 — to build.]**

## 2. Genome (heritable, mutable traits)

| Trait | Symbol | Breed | Initial distribution | Heritable? |
|-------|--------|-------|----------------------|------------|
| Reproduction ratio | `θ` | both | `ln θ ~ U(ln 5/4, ln 5)` | yes (the *lone* Optimizer trait) |
| Reservation ratio | `γ` | both* | `ln γ ~ U(ln 0.5, ln 2)` | yes |
| Preference change | `δ` | both* | `ln δ ~ U(ln 0.5, ln 2)` | yes |
| Mutation rate | `r` | both | `r = 1/u, u ~ U(2, 50)` → `r ∈ [0.02, 0.5]` | **[PORT]** Optimizer C1: drawn per-agent, NOT inherited. Basic + paper: `r` is itself heritable/mutable |
| Herding on/off, herd-metric | boolean | both | — | yes (Boolean mutation flips) — **[C2]** |
| **Breed** (Optimizer/Basic) | boolean | both | set by `breeds` | yes — **[C3]** Boolean mutation at rate `r` flips breed (paper p.10) |

\* Following the paper's single-genome design (breed is a Boolean *selector*, not a separate genome),
`γ`/`δ` are carried by BOTH breeds — an Optimizer holds them LATENTLY (its valuation ignores them) so a
breed flip to Basic inherits accumulated `γ`/`δ` rather than re-drawing. In the baseAgent port these
latent values are drawn for Optimizers only when `breed_mutation=True` (so `breed_mutation=False` stays
byte-identical to C2, where Optimizers carry inert defaults).

**Mutation operator.** A continuous trait mutates only when `U(0,1) < r`; when it fires it takes a
symmetric-in-log multiplicative step. The paper's Eq. (4) is OCR-corrupted in the extracted text; the
baseAgent port uses `value ← value · (1+r)^φ`, `φ ∈ {−1,+1}` each with probability 0.5 (**[PORT]**,
flagged for reconciliation with the reference implementation). Boolean traits (herder flag, herd
metric, and — C3 — breed) flip with probability `r`. **[PORT]** the paper's text says Boolean mutation
switches "True to False" (one-directional); the port uses a *symmetric* flip (both directions), since a
one-way flip would drift the population to a single value — flagged for reconciliation.

## 3. Rule G — growback

Each cell regrows toward its fixed per-good capacity by a fixed rate each period (Gα; α = 1 in the
baseAgent port).

## 4. Movement

Each period an agent surveys the sites within its vision and moves to the one maximizing its
prospective valuation, harvesting the goods there.

- **Optimizer:** maximize prospective Cobb-Douglas welfare `U(w₁+x₁ˢ, w₂+x₂ˢ)` over sites `s`
  (paper Eq. 7). Welfare `U(w₁,w₂) = w₁^{m₁/mₜ} · w₂^{m₂/mₜ}`, `mₜ = m₁+m₂` (Eq. 5).
- **Basic [C2]:** maximize the γ-weighted valuation `((1/γ)·x₁ˢ, γ·x₂ˢ)` (paper Eq. 8) — `γ>1`
  weights water; `γ<1` weights sugar.

## 5. Valuation and trade (Rule T — model-mediated, Invariant I)

Trade is bilateral between von-Neumann neighbours; the **model** performs matching and settlement
(**[PORT]** `Market`), agents only quote from their own state.

- **Optimizer MRS** (Eq. 6): `MRS = (w₂/m₂)/(w₁/m₁) = τ₂/τ₁`. `MRS>1` ⇒ relatively rich in water,
  buys sugar; `<1` ⇒ buys water.
- **Basic** uses `γ` in place of MRS, **inverse in direction** (form of γ), and stops trading when one
  more unit would push the agent's actual goods ratio `w/s` across its own `γ` (paper Table 2), rather
  than when valuations cross.
- **Price** = geometric mean of the two agents' valuations: optimizers `p = √(MRS_A·MRS_B)`; basics
  `p = √(γ_A·γ_B)`; basic–optimizer `p = √(γ_A·MRS_B)` (paper Tables 1–3).
- **Settlement:** one unit of sugar for `p` (or `1/p`) units of water, repeated while gains remain,
  each agent affording it and neither ratio/MRS crossing (paper trade algorithm, GAS p.105).

The baseAgent C1 `Market` already implements the Optimizer case (gmean of reservation MRS, atomic
unit settlement, conservation, reservation floors). **[C2]** adds the `γ` direction/stop rule and the
mixed price.

## 6. Basic preference adjustment [C2]

At the END of each period a Basic agent runs a reservation check, nudging `γ` toward the ratio of
goods it needs for reproduction `R_r = R_w/R_s` (paper Eqs. 9–10):
`Δγ = δ · ln( (w/s) / R_r )`, added to `γ`. `δ` sets the fraction of the full adjustment taken each
period. Optimizers keep a homogeneous preference-adjustment (their MRS recomputes intrinsically).

## 7. Reproduction (selection + growth) — model-mediated

Reproduction is **asexual** (firms, not organisms) and wealth-triggered (**[PORT]** vs Epstein &
Axtell's sexual rule):

- Criteria per good: `R_i = θ · ε_i`, where `ε_i` is the agent's *initial* endowment of good `i`.
- **Rule:** if `w_sugar > R_sugar` **and** `w_water > R_water` (strict), reproduce: create a child on
  an empty neighbouring cell, give it **half** of each criterion (`R_i/2`), debited from the parent
  (goods conserved), and pass on the genome with mutation. The child's initial endowment `ε_child,i`
  equals the amount received (`R_i/2`).
- **Selection** is market exit: an agent whose stock of a required good goes negative dies and is
  removed, deleting its strategy from the population.

The baseAgent `SugarscapeModel._reproduce` implements this breed-agnostically via each parent's
`make_child` seam — Optimizers pass on θ only, Basics also pass on γ/δ/r (θ inherited + mutated;
`r` drawn fresh; POLA-scoped child; snapshot iteration; parent-substream randomness).

## 8. Crossover = herding [C2]

The paper locates GA **crossover** in **herding**, not reproduction. A herding agent tracks the
fittest trade partner it has met and, at an exogenous **crossover rate `k` (≈0.5)**, copies each of
that partner's heritable traits (each trait independently, with probability `k`). Fitness metric is
one of: maximum **wealth**, or maximum **living-children** count (the paper finds child-counting the
more stable, generally superior metric). Herding is switched on/off and its metric selected by
mutation/herding.

**[PORT] Invariant I obligation:** herding touches another agent, so in the baseAgent port the copy
must be model-mediated — an agent reports its own fitness and traits; the **model** performs the copy
into the herder. No agent reads or writes another agent's genome directly.

## 9. Macro / fitness interpretation

There is no external fitness function; fitness is emergent (survival + reproduction). The system's
performance is read macro-economically (paper §Results):

- **Capital** `K` = number of firms (population). **[PORT]** telemetry `capital`.
- With capital the only factor, `Y = A·K`, so **total factor productivity** `A = Y/K` — wealth per
  capital. **[PORT]** telemetry `tfp`.
- Sustained capital growth signals productivity/knowledge improvement; the emergent, coevolving
  landscape is NK-like with `K` (ruggedness) not prestated. Fitness is expected to improve roughly
  linearly in log-time (Kauffman & Levin), and this is an empirical check on the port.

## 10. Invariants an implementation must preserve

1. **Model-mediated interaction (Invariant I).** Matching, settlement, reproduction, and herding
   copies are performed by the model; agents only report/quote from their own state.
2. **Parity firewall.** Every added breed/operator is opt-in; with it off the prior model is
   byte-identical (same RNG draw order).
3. **Determinism.** Same seed ⇒ identical trajectory and genome; new randomness comes from named draws
   on private substreams.
4. **POLA + honest ceiling.** Agents hold only scoped capabilities; in Python this is discipline, not
   a runtime boundary (documented, not overstated).

---

*Citations are to the source paper's numbered equations/tables and to GAS (Epstein & Axtell 1996) as
the paper cites them; the project bibliography (`references/bibliography.bib`) carries the verified
records. This spec will be re-checked against the authors' reference implementation before any
quantitative claim.*
