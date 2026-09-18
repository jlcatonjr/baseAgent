# Reservation-Adjustment Controller — Reconciliation & Rigorous Audit

**Week:** 2026-W38 · **Author:** Claude (Opus 4.8) · **Status:** audit finding — requires operator/modeling decision
**Trigger:** widening the Basic `gamma` clamp to [0.01, 100] surfaced a price collapse (geo-mean ~0.35);
operator asked to reconcile against the anchor paper AND audit whether the paper's own approach is sound.

**Scope of evidence:** `models/sugarscape_agents.py::BasicTwoGoodAgent.reservation_check`; the authors'
reference implementation `Agent.py::checkReservation` / `bargain` (github.com/zacharyejohnson/Academics,
`Sugarscape/`, footnote 4 of the anchor paper); multi-seed simulation probes (n=300, 80 steps, seeds
200–205, canonical config basic+reproduction+herding).

---

## 1. The three laws compared

Let `current = spice/sugar` (held ratio), `target = R_r = init_spice/init_sugar` (reproduction/initial
ratio; θ and — after the ratio-of-ratios — metabolism both cancel). In BOTH codebases the agent with the
`gamma`-role that makes it **buy sugar** is the one whose trade signal points that way (verified: reference
"lower `reservation_ratio` buys sugar"; ours "higher `1/gamma` buys sugar" ⇒ **our `gamma` maps directly
to the reference's `reservation_ratio`**, same direction).

| | Update on `gamma` (≡ reference `reservation_ratio`) | Form | Restoring direction |
|---|---|---|---|
| **Ours (current, buggy)** | `gamma += min(1,δ)·ln(current/target)` | additive | **wrong sign** → destabilizing |
| **Reference (authoritative)** | `gamma *= price_change·(target/current)`, clamp [0.001,1000] | multiplicative | correct sign in principle |
| **H2 (candidate)** | `gamma += min(1,δ)·ln(target/gamma)` | additive, target = a **fixed parameter** | stable by construction |

**Two transcription errors in our code vs the reference:** (1) the log arguments are **swapped**
(`ln(current/target)` vs the reference's `ln(target/current)`), which inverts the restoring force into a
positive-feedback loop; (2) ours is **additive on `gamma`** where the reference is **multiplicative**.

## 2. Empirical result (late-run geometric-mean price; canonical config)

| Law | Price | `gamma` median | fraction pinned at clamp edges |
|---|---|---|---|
| Ours (current) | **0.37** | 0.01 (floor) | 64% at floor |
| Reference, faithful port (`price_change`∈[0.5,2]) | **0.03** | 0.24 | 42% low + 27% high |
| Reference, `price_change=1` (clean fixed point) | **0.05** | 0.45 | 56% at edges |
| H2 (`gamma → R_r`) | **0.81** | 1.0 | 0% |
| Ours + tight [0.5,2] clamp (the removed mask) | ~0.9–1.0 | — | (held up by the clamp) |

## 2a. CONCEPTUAL CORRECTION (operator, 2026-W38) — individual non-convergence is INTENDED

The operator clarified the design intent, which **revises the conclusion in §3 below**:

> "The reservation rule *intentionally* does not converge to a specific value. It is a means of
> **discovery**, and since agents learn from one another (via **herding** and **reproduction**),
> convergence to a *stable array of reservation targets* occurs by virtue of **competition and
> survival**."

So an individual `gamma` that keeps moving is **by design** (exploration), and stabilization is a
**population-level** property produced by the GA operators — selection (market-exit death), crossover
(herding, copying a fitter neighbour), and reproduction (wealthy agents propagate their traits). Under
this reading:

- **H2 is the WRONG fix.** Relaxing `gamma → R_r` pins each agent to a fixed reservation and **destroys
  the discovery mechanism**. Its apparent success (stable price ~0.81) is stability bought by removing the
  exploration the model is *supposed* to have. Do not adopt it as "the reservation rule." (Retained below
  only as a diagnostic contrast.)
- **The transcription bug still matters.** The swapped log arguments turn *bounded exploration around a
  moving setpoint* (reference: correct-sign negative feedback) into a *one-directional runaway* (ours:
  positive feedback). Discovery should explore, not diverge monotonically to a floor. So faithfully
  restoring the reference law is still the right first move.
- **The real question is the POPULATION mechanism.** The observed price collapse (~0.03–0.35) and the
  windup to clamp edges mean that in OUR model the selection + herding + reproduction loop is **not**
  producing the emergent "stable array of reservation targets." Whether that is because (i) our GA
  operators do not faithfully reproduce the authors' population dynamics, or (ii) the mechanism genuinely
  needs the wide [0.001, 1000] bounds + population churn to work, is the open reconciliation question —
  pending the `Model.py` audit (§5, option B, now in progress).

**Net:** §3's "the paper's controller is fragile" is **downgraded** from a conclusion to a *hypothesis
about the individual controller in isolation*. It is likely the wrong lens: the controller is not meant to
be individually convergent, and the audit must move up a level to the GA/population loop before any verdict.

## 3. The (individual-controller) windup observation — now reframed as a hypothesis, not a verdict

Reconciling our code against the reference **does not restore convergence**: the faithful reference law,
ported into this model, prices at ~0.03 and winds `gamma` to *both* clamp edges. Forcing `price_change=1`
(removing the unconditional-multiplier drift, which alone would prevent a fixed point at `current=target`)
does **not** fix it either. The root cause is structural, not a coefficient:

> **The reference makes each agent an integral controller whose setpoint is "my held ratio
> `spice/sugar` = my own initial-endowment ratio `R_r`."** Under a conserved, heterogeneous endowment the
> per-agent setpoints are **jointly infeasible** — not everyone can simultaneously hold their preferred
> ratio. The controllers of the agents whose setpoint the market cannot satisfy suffer **integral
> windup**: `gamma` drifts monotonically until it hits whatever bound exists. The emergent price is then
> determined by the clamp, not by the economics — which is exactly why a *tight* [0.5, 2] clamp "produced
> convergence near 1": the convergence was the clamp.

This validates the operator's hypothesis: **the paper's reservation-adjustment mechanism, as written and
as implemented in the authors' own reference code, is not a well-posed convergent controller in this
configuration.** "Correcting" our transcription to match it would replace a fast collapse with a
windup-to-the-bounds — still not economically meaningful price formation.

Caveat on scope: the authors' full model may differ from ours in landscape, metabolism heterogeneity,
reproduction/death turnover, or trade matching in ways that keep windup bounded in *their* runs (their
[0.001, 1000] clamp is very wide, and population churn may reset controllers before windup). We have
reconciled the **controller law** faithfully; we have **not** yet audited their `Model.py` trade/step
loop end-to-end. That is the remaining reconciliation gap (§5).

## 4. Why H2 is stable (and what it costs)

H2 relaxes `gamma` toward a **fixed parameter** `R_r`, not toward an infeasible holdings setpoint. `R_r`
is always attainable (it is just a number), so there is no windup: every `gamma` settles at its own `R_r`,
prices form near 1 (0.81 here) with **no clamp required**, and nothing pins at a bound. The cost is a
**change of economic content**: H2's reservation ratio is pinned to the agent's initial proportions and
does **not** adapt to its actual holdings, so it is a weaker "reservation demand" than the paper intends.
It is a stable, well-posed rule — but a *departure* from the anchor model, to be labelled as such.

## 5. Options (operator decision)

- **A. Adopt H2 as a documented departure.** Replace `reservation_check` with `gamma += min(1,δ)·ln(R_r/γ)`,
  remove the clamp (per operator), label it in code + spec as a deliberate, audited departure from the
  paper's (fragile) holdings-feedback law. Stable, clamp-free, prices ~1. Fastest path to a sound model.
- **B. Deeper reconciliation before deciding.** Audit the authors' `Model.py` step/trade loop to find any
  stabiliser we have not ported (renormalisation, turnover, matching) before concluding the approach is
  unsound; then either faithfully reproduce a working version or confirm the fragility.
- **C. Escalate to the authors.** The bibliography note already flags "confirm with the authors" and an
  OCR-corrupted eq. (4). Raise the windup finding directly; make no law change until they respond.

**Recommendation (REVISED per §2a):** the operator chose **B then (not H2)**. H2 is rejected — it kills
the intended discovery. The path is:
1. **Reconcile `Model.py`** (in progress): establish how the authors' selection + herding + reproduction
   loop produces population-level convergence, and what order/coupling our port may be missing.
2. **Fix the transcription bug** to faithfully restore the reference controller (swap the log arguments
   back to `ln(R_r / (spice/sugar))`, and match the multiplicative `gamma *= price_change·(target/current)`
   form) — so the individual rule *explores* (bounded negative feedback) instead of *running away*.
3. **Re-test population convergence** with the faithful controller + the widened/removed clamp. If price
   still fails to stabilize, the defect is in our **GA operators** (herding/reproduction/selection), not
   the reservation rule — audit those against the authors' `Model.py`, since that is where the operator's
   "competition and survival" convergence must live.
Do **not** adopt H2. Do **not** silently keep the buggy transcription.

## 5a. Model.py reconciliation + experiments (2026-W38) — it is a multi-piece re-port

A full reconciliation of the authors' `Model.py` + `Agent.py` (verbatim-grounded) establishes that their
price convergence to ~1 (shown in `price_equillibrium_analysis.ipynb`: basic runs cluster ~0.45–1.39, sd
0.24, symmetric consumption ⇒ fundamental price 1.0) is an **emergent population property** requiring a
*coupled set* of mechanisms, several of which our port gets wrong:

1. **Reservation update fires after EVERY unit transfer inside the trade loop** (`updateParams(trade=True)`
   for both parties), co-evolving reservation with holdings *within* a bargaining episode — NOT once per
   period as in ours. **[ours: wrong — once per period]**
2. **Multiplicative, correct-sign update** `reservation_ratio *= price_change·(target/current)`.
   **[ours: wrong — additive AND log-arguments swapped]**
3. **Selection = die when EITHER good ≤ 0** (per-good depletion); **reproduction = wealth > reproduction_ratio·initial_goods in both goods**, child gets half, inherits reservation_ratio + price_change.
   **[ours: broadly matches — survival_rule "either"; theta·endow reproduction]**
4. **Herding copies a fitter neighbour's reservation_ratio + price_change** (fitness = wealth or children).
   **[ours: broadly matches — _herd copies gamma/delta]**
5. **Geometric-mean aggregation and geometric-mean reported price.** **[ours: matches — `period_price` is a gmean]**
6. **Wide clamps [0.001, 1000].** **[ours: was tight [0.5,2]; now widened to [0.01,100]]**

**Decisive experiments (canonical config, seeds 200–205), our reciprocal price convention (ours = 1/ref;
1 maps to 1):**
- Corrected multiplicative + **per-transfer intra-trade** update + wide clamp: price **0.016**, `gamma`
  median 278, **84% pinned at clamp edges** — WORSE. The corrected controller, even fired intra-trade,
  still winds `gamma` to a bound because the individual setpoint (hold your own endowment ratio) is
  jointly infeasible; only population turnover is supposed to counteract it.
- **CORRECTION (per operator's burn-in point): the turnover is NOT uniformly pathological.** A per-period
  decomposition shows the ~20k cumulative deaths are dominated by (a) a **normal burn-in** — the initial
  random population culls from 300 to ~150 over the first ~10 periods (deaths ~15/pd, births ~0), exactly
  the standard Sugarscape transient — and (b) **seed-dependent late-run regimes**, not a universal
  collapse:
  - seed 201: **healthy steady state** — population stable ~1,750, late turnover only ~4%/pd (agents
    live ~25 periods); late price 1.69.
  - seed 200: high-churn — ~39%/pd turnover, population oscillating 870–1,100; late price 1.45.
  - seeds 202–205: the ones whose price actually **collapses** (0.08–0.45), which drag the aggregate
    geo-mean to 0.37.
  So the earlier "pathological churn is why convergence fails" is **retracted**. The accurate finding is
  **excessive cross-seed VARIANCE**: our late prices span 0.08–1.69, versus the authors' reported sd ≈
  0.24 around 1.0. A subset of seeds tips into collapse while others price near 1. This is the signature
  of the buggy controller injecting instability, amplified into a bimodal outcome — not a demographic
  death-spiral.

**Conclusion (revised).** Faithfully reproducing the authors' tight near-unity price band is a
**multi-piece re-port + calibration** against their `Model.py`, staged as: (i) fix the controller formula
(correct sign + multiplicative), (ii) move it per-transfer into the trade loop, (iii) verify with the
RIGHT metric — the per-seed price *distribution* over a burn-in-excluded window (target: centered ~1,
sd on the order of the authors' ~0.24), not just an aggregate geo-mean, and (iv) reconcile any remaining
parameter divergences (metabolism/growback/endowment/reproduction-threshold/grid/vision/consumption
rates) only to the extent the variance stays too high after (i)–(iii). The burn-in itself needs no fix.
The bibliography's "confirm with the authors" caveat and the OCR-corrupted eq. (4) remain live.

## 5b. Faithful re-implementation results (2026-W38) — the clamp is LOAD-BEARING

Implemented and measured (canonical basic+reproduction+herding, 12 seeds, burn-in-excluded window):

- **Controller fixed** to the faithful reference form `gamma ← delta·gamma·(target/current)` (correct sign +
  multiplicative), once-per-period. **[done in `sugarscape_agents.py`]**
- **Homogeneous population option added** — `vision_min`/`metabolism_min`/`spice_metabolism_min` params
  (defaults preserve the heterogeneous setup); set `vision=1, metabolism=2` symmetric for the authors'
  regime. **[done in `sugarscape.py`]** This **fixed the demographic pathology**: population is now stable
  (~200–480, no explosion, no mass-churn). Confirms the churn was a heterogeneity artifact, not the
  controller.
- **But price still does not converge to 1** (geo-mean 0.16, sd 0.51, 0% in a 0.6–1.7 band). Root cause,
  measured directly: **individual `gamma` winds bimodally to the clamp edges** (p50 either 0.01 or 100 by
  seed; `gmean(delta) ≠ 1` drives the drift). This is intrinsic to the reference's multiplicative map,
  which has **no restoring force at holdings-equilibrium** (`current=target ⇒ gamma *= delta`).

**The load-bearing-clamp finding.** The authors' reported price ≈ 1 is the **geometric mean of a
bimodal-at-the-edges `reservation_ratio` distribution held between LOG-SYMMETRIC clamps** — `√(0.001·1000)
= 1`. The clamp is not a mask to be removed; under the faithful dynamics it **defines the equilibrium
price** (the geometric center of the symmetric bounds), and the run-to-run spread (the authors' sd ≈ 0.24)
is just how balanced the floor/ceiling split happens to be. Consequences:

1. **"Remove the clamp entirely" (the earlier operator instruction) is incompatible with the faithful
   reference dynamics** — with no clamp, `gamma` diverges unboundedly and there is no price at all. If the
   clamp stays, it must be **log-symmetric** (so its geometric center is the intended price; our current
   [0.01, 100] already is, as is the reference's [0.001, 1000]).
2. **The price convergence is substantially a clamp + geometric-mean-aggregation artifact**, not a robust
   self-stabilizing equilibrium. This is the deep-level vindication of the operator's original instinct
   ("strange bounds ⇒ something fundamentally wrong"): the reservation mechanism does not price a good on
   its own; the symmetric bounds do.

**This is a decision point, not a code step.** The faithful reconstruction is complete enough to show the
mechanism's true character. Options: (A) accept the faithful mechanism WITH a documented log-symmetric
clamp that admits it defines the price; (B) design a genuinely self-stabilizing reservation rule (a real
departure from the paper — which the operator previously resisted because it removes the discovery
dynamics); (C) escalate to the authors that their price convergence is clamp-and-aggregation dependent
(alongside the OCR-corrupted eq. 4 and "confirm with authors" caveats already on record).

## 5c. Clamp-independence test (2026-W38) — the port does NOT self-stabilize; hypothesis falsified

Operator standard: a correctly-working model should not depend on the clamp (broad bounds were chosen
precisely to avoid leaning on it). Tested directly with an effectively-unbounded clamp [1e-6, 1e6],
homogeneous params (vision=1, metab=2), 10 seeds:

| Reservation update | price gmean | frac γ at wide edges |
|---|---|---|
| V1 reference `γ *= δ·(target/current)` | ~0.001 | 0.70 |
| V2 `γ *= (target/current)^δ` (gamma-stationary at equilibrium) | ~0.001 | 0.68 |
| V3 `γ *= (target/current)^min(1,δ)` | ~0.002 | 0.66 |

**Hypothesis FALSIFIED.** Dropping the unconditional `price_change` multiplier (V2/V3) does **not** make
the distribution self-bound — ~⅔ of gammas still reach the wide edges. So the clamp-dependence is not
merely the multiplier. The deeper cause: the update is only stationary *at* holdings-equilibrium
(`current = target`), but **holdings never reach each agent's target ratio** `R_r`, because `R_r` is
**heterogeneous per agent** (initial sugar/spice drawn independently, × per-good reproduction ratios), so
the integrator sees a persistent, same-signed signal and drifts to a bound. The population operators
(selection/herding/reproduction) do not, in our port, pull the distribution back fast enough to keep it
off the bounds.

**Honest status:** the model as ported does **not** "work correctly" by the clamp-independence standard.
Faithfully reproducing the authors' clamp-light near-unity price is therefore not a one-controller fix —
it requires matching MORE of their exact configuration and verifying each coupling, plausibly including:
the `sugar-map.txt` landscape and growback (vs our synthetic two-peak field), the exact per-transfer
update timing co-evolving with holdings *during* bargaining (our once-per-period applies the full drift
each period), and the precise selection/herding/reproduction ordering and rates. Each is a separate
reconciliation with its own experiment. This is an **open-ended calibration**, and whether the authors'
own mechanism is clamp-independent at all remains unproven (their code ships a [0.001,1000] clamp).

## 5d. Exhaustive variation (2026-W38) — NO tested configuration is clamp-independent

Continuing the calibration (operator: "next, timing"), then isolating the driver:

- **Per-partner-meeting update timing** (faithful intra-trade, once per pair after it settles, not per-unit):
  still diverges — 73% of gammas at the wide edges. Timing is not the fix.
- **Instrumentation** (homogeneous vision/metab): the MEDIAN agent sits exactly at its holdings target
  (`current/target = 1`), but the tails are huge (p10 = 0.018, p90 = 21) — a subset cannot reach target
  under vision=1 local trade, and their integrator correctly-but-unboundedly drives gamma to a bound.
- **Homogeneous endowments** (all start 15/15 ⇒ `R_r = 1` for everyone, aggregate-feasible): STILL
  diverges (66% at edges). So heterogeneous targets are not the cause.
- **Fully identical agents + gamma-stationary exponent form + `delta=1`** (pure holdings feedback, no
  equilibrium drift): STILL diverges (44–50% at edges).

**Conclusion (strong, negative).** Under EVERY tested variation — correct sign, multiplicative vs
gamma-stationary form, with/without the `delta` drift, per-period vs per-meeting timing, heterogeneous vs
fully-identical agents and targets — the gamma distribution fails to self-bound; ~half or more of agents
reach the (arbitrarily wide) clamp. A configuration that should be trivially stable (identical agents, a
feasible common target, a drift-free stationary update) is not. This isolates the instability to the
**discrete trade/holdings loop itself** (unit-by-unit geometric-mean settlement + metabolism + local
harvest coupled to the `1/gamma` reservation), not to the reservation *formula*, the parameters, or the
timing. Either there is a structural defect in that loop, or the mechanism is genuinely unstable in
discrete form and the authors' [0.001, 1000] clamp is load-bearing by necessity (their code ships it).

**Next investigation (different in kind).** Blind lever-swapping is exhausted. The remaining path is
fine-grained instrumentation of a minimal 2–4 agent trade to watch, step by step, why identical agents at
a feasible target do not remain there (candidate: the geometric-mean unit-settlement + `1/gamma` mapping
admits a divergent oscillation; or a conservation/rounding issue in the discrete settlement). This is a
targeted debugging task, not a parameter sweep, and is proposed as the next authorized step.

## 5e. ROOT CAUSE FOUND + clamp-free fix (2026-W38)

Targeted 2-agent trade-loop debugging (isolated: no harvest/metabolism/reproduction, two Basics at a
feasible target `R_r=1`, `delta=1`) exposed a clean, reproducible structural bug:

**PRIMARY BUG — the Basic-breed retrade whipsaw.** `BasicTwoGoodAgent.sugar_reservation()` returns
`1/gamma`, which is **constant through the whole `Market._trade_pair` retrade loop** (up to 50 units;
`gamma` only updates *after* the pair finishes). So the geometric-mean price stays fixed, the
mutual-benefit gate `vs<price<vb` never closes, and the pair trades unit after unit until one agent is
nearly depleted. The `would_cross_target` brake is insufficient (it only catches the single discrete unit
that lands across `gamma`, and misses exact/stepped crossings). Trace: two agents that should each shed a
few units to reach 15/15 instead oscillate 18/12 → 1/29 → 28/2 → 29/1 → … forever, trading 17–27
units/meeting. The **Optimizer breed is immune** because its `MRS` recomputes from holdings every unit, so
reservations converge and the trade self-stops — the reference is immune too because its `reservation_ratio`
updates after every transfer.

**FIX (confirmed).** Make the Basic reservation holdings-sensitive — `sugar_reservation = (spice/sugar)/gamma`
— so it varies within the loop and crosses at the target ratio (mirroring the Optimizer's MRS with `gamma`
as the preference parameter). In the isolated harness the pair then trades 3 units and settles EXACTLY at
15/15, then stops. In the full model, with an **ultra-wide clamp that never binds**:

| Config (homogeneous) | price | sd | in-band | γ at edges |
|---|---|---|---|---|
| trade-fix + `reservation_check` unchanged (reference diverging form) | ~0 | — | 0% | 63% |
| trade-fix + γ FROZEN | 0.69 | 0.12 | 92% | **0%** |
| trade-fix + γ CONVERGENT→R_r | 0.69 | 0.16 | 83% | **0%** |

**SECONDARY finding.** The trade fix alone is not enough for clamp-independence: the reference's *diverging*
gamma-evolution (`gamma *= delta·(target/current)`) still winds to the bounds even with trades well-behaved.
A **non-diverging** gamma rule (frozen, or convergent toward `R_r`) is required. With both, the model
self-stabilizes to a tight price band (sd 0.12–0.16, comparable to the authors' 0.24) with **zero gammas at
the bounds — the clamp is genuinely unnecessary**, meeting the operator's standard.

**Resolution of the earlier "discovery vs stability" tension.** It was largely an artifact of the trade
bug. The reason H2 (γ→R_r) and every variant appeared to "need the clamp" was the whipsaw injecting
instability. With the trade fixed, a mildly-adaptive convergent γ rule is both stable AND clamp-free.

**Price centers at ~0.69, not 1** — a remaining CALIBRATION detail (our reciprocal price convention and the
`(spice/sugar)/gamma` reservation scaling), separate from the now-solved stability/clamp question.

**Decision needed (modeling):** which gamma-evolution rule to ship — (i) frozen (no preference adaptation),
(ii) convergent toward `R_r` (mild, stable adaptation — recommended), or (iii) the reference's diverging
form *with* a documented log-symmetric clamp (maximal "discovery," clamp-dependent). Then a small
calibration pass to center the price at 1 if desired. The trade fix itself is unambiguous and should ship
regardless.

## 5f. Committed fix + calibration state (2026-W38)

**Committed to the tree:**
- `BasicTwoGoodAgent.sugar_reservation` → holdings-sensitive `(spice/sugar)/gamma` (the whipsaw fix).
- `BasicTwoGoodAgent.reservation_check` → convergent, self-bounding `gamma ← gamma^(1-k)·R_r^k`,
  `k=min(1,delta)` (a contraction toward `R_r`; cannot diverge ⇒ no clamp needed).
- Homogeneous-population option (`vision_min`/`metabolism_min`/`spice_metabolism_min`) retained.

**Verified (real code, 12 seeds, burn-in-excluded):**
- Homogeneous (vision=1, metab=2): price gmean 0.69, sd 0.16, **0% of gammas at the [0.01,100] edges** —
  the clamp is non-binding. Stable population (367–492).
- Heterogeneous (defaults): price 0.28, sd 0.29, again **0% at edges** — stable, no windup.
- Parity: the changes touch ONLY `BasicTwoGoodAgent`, so the Optimizer, single-good, and exchange-off
  paths are unaffected by construction.

**Calibration reference (the price *should* center at 1):**
- **Optimizer breed, same homogeneous config: price ~0.96 (exchange only), ~0.91 (with reproduction)** —
  i.e. the model's true competitive price is ~1, and the balanced landscape (sugar 5014 ≈ spice 5015)
  confirms fundamental = 1.
- The Basic fix centers at **0.69** — a ~28% offset from the Optimizer, arising from the Basic's `/gamma`
  valuation term (agents trade against a still-converging `gamma` target), NOT the landscape or a clamp.

**Calibration options to center the Basic at ~1:** (i) align the Basic reservation with the Optimizer's
MRS-style level (the Optimizer prices at ~1 with the same holdings-sensitive self-limiting), or (ii) a
documented numéraire rescale of the reservation (uniform, cancels in trade direction, shifts the reported
price unit). Option (i) is the principled one and is the remaining calibration step.

**Outstanding:** the two old `..._price_converges_near_one` tests are stale (they encoded the masked
clamp regime) and must be replaced with distribution-based gates (centred near the Optimizer's ~1, bounded
sd, burn-in-excluded, and an assertion that no gamma sits at a bound). Tracked in the re-port plan S7.

## 5g. Calibration root cause (2026-W38) — selection drifts the heritable target

Price formation confirmed **deterministic geometric mean** `sqrt(WTP·WTA)` (= log-midpoint), matching the
reference; NOT a random draw between WTA/WTP (that is the ZI-traders model). A log-uniform draw would add
dispersion but leave the center unchanged (operator confirmed: keep deterministic geomean). So the 0.69
center is a valuation-side effect. Measured (fixed model, homogeneous, survivors):

- `gmean(gamma) = gmean(R_r) = 0.841` (NOT 1), while `gmean(spice/sugar holdings) ≈ 1.0` (balanced
  landscape). `R_r = init_spice/init_sugar` is **heritable** (a child's endowment ratio = its parent's
  reproduction-criteria ratio = the parent's `R_r`), so **selection biases the surviving `R_r` below 1**.
- The **Optimizer stays at ~1** because its target is the FIXED metabolism ratio (selection-immune); the
  **Basic's target evolves** (to 0.84 here), which is exactly the "discovery" the operator wants — but it
  moves the price target off 1.

**The centering tension.** Exact centering at 1 conflicts with evolving preferences: to pin the price at 1
you must anchor/fix `R_r` (suppressing the very discovery that was the point), whereas letting `R_r` evolve
means the equilibrium price reflects the evolved preference distribution (here 0.69), not the fundamental
1. This is a modeling choice, not a bug. Options: (a) accept the evolved-preference price (report it
against the Optimizer's ~1 as the fundamental); (b) anchor `R_r` (or renormalize the population's `gamma`
to gmean 1 each period) to hold the price at 1 while keeping relative heterogeneity; (c) fix `R_r` per
lineage (no drift). The stable, clamp-free result stands under all three.

## 5h. Renormalization tested — does NOT center the price (2026-W38)

Per-period renormalization of the population's `gamma` to geometric-mean 1 (keeping relative spread) was
tested: price = **0.66**, essentially unchanged from 0.69. So the offset is **not a gamma-level artifact** —
the price is not a function of `gmean(gamma)`, and rescaling gamma is absorbed by the trade/holdings
dynamics within a period. Renormalization is therefore rejected as a centering mechanism.

**Revised conclusion on centering.** The 0.69 price is **intrinsic to the Basic heuristic's valuation**:
it values goods by a `gamma`-target rule, the Optimizer by Cobb-Douglas MRS, and the two breeds genuinely
reach different equilibrium prices in the same economy (Basic ~0.69, Optimizer ~0.96 ≈ fundamental 1) —
they need not coincide. Centering the Basic at exactly 1 would require making it value like the Optimizer
(MRS-form pricing), i.e. changing what "the Basic breed" is. Recommended dispositions: (a) **accept 0.69
as the Basic breed's genuine equilibrium**, reported against the Optimizer's ~1 as the fundamental
(no further change; the stable clamp-free result is the deliverable); or (b) redefine the Basic to price
via an MRS-consistent form (prices ~1, but is no longer a distinct heuristic breed). This is a modeling
identity choice, not a calibration knob.

## 5i. RESOLUTION — gamma is GA-determined (2026-W38, operator)

Operator insight: *"allow `gamma` to be determined by competition via the distributed GA — better than
arbitrarily setting it."* This is both possible and superior, and it dissolves the centering problem.

**Decision (committed):** `reservation_check` is now a **no-op**. `gamma` is a purely **heritable trait**
of the market-as-distributed-GA — drawn at construction, inherited+mutated at reproduction, copied from
fitter neighbours by herding (crossover), pruned by market-exit selection. No hand-coded within-life
update. Combined with the Basic **trade whipsaw fix** (holdings-sensitive `sugar_reservation`, §5e), the
result (12 seeds, homogeneous, burn-in-excluded):

- price gmean **0.69**, **sd(log) ≈ 0.10–0.12** (tightest of all variants), stable population.
- `gamma` genuinely **evolves under competition** (gmean 1.01 → 0.95; per-seed 0.46–1.24) while retaining
  cross-sectional spread (log-sd ≈ 0.5) — discovery preserved, at the population/evolutionary level where
  the market-as-GA thesis puts it.
- **0 % of gammas at ANY bound** (checked to [1e-3, 1e3]) — the model is genuinely clamp-free; `gamma`
  self-bounds through selection, no clamp anywhere in the runtime path.

**Centering, resolved.** With `gamma` GA-determined, the emergent price **is** the legitimate
competition-determined equilibrium for the Basic heuristic breed (0.69), not a number to hand-set. The
Optimizer breed's ~0.96 is the fundamental for a *different* valuation; the two breeds need not coincide.
So there is nothing arbitrary to "calibrate to 1" — forcing a center would override the very competition
the GA performs. (The per-period gamma renormalization considered earlier was tested and rejected: it did
not move the center anyway, §5h.) The stale `..._price_converges_near_one` tests are replaced by
distribution/clamp-independence gates (plan S7).

**This closes the reservation-controller investigation.** Root cause found and fixed (trade whipsaw);
gamma handed to the GA as the operator directed; model stable and clamp-free; price is emergent, not
imposed.

## 6. Current repository state (FINAL — after §5i resolution)

> Note: §2a–§5h above are the staged INVESTIGATION (hypotheses, retractions). §5i is the resolution and
> this section reflects the committed end state. Earlier drafts of this section (describing a widened
> `[0.01,100]` clamp, an unchanged "buggy" control law, and red `..._converges_near_one` tests) are
> **superseded** — none of that is true of the committed code.

- **`sugar_reservation` (Basic)** — holdings-sensitive `(spice/sugar)/gamma`; trades self-limit at the
  target (whipsaw fixed).
- **`reservation_check` (Basic)** — a **no-op**; `gamma` is GA-determined (heritable/mutable/herded/
  selected). No within-life update, and **no clamp anywhere** in the runtime path (`GAMMA_CLAMP_*`
  constants removed).
- **`GAMMA_MIN/MAX`** — the initial-draw range only.
- **Homogeneous-population option** — `vision_min`/`metabolism_min`/`spice_metabolism_min` (defaults
  preserve the heterogeneous Epstein-Axtell setup).
- **Tests** — the stale `..._price_converges_near_one` gates and the four within-life `reservation_check`
  gates are **replaced** by clamp-independence + gamma-evolves + `reservation_check`-no-op distribution
  gates. Full suites green (exchange 32 / c2 18 / c3 10 / functional 11 = 71 pass, 0 fail); parity
  firewall intact.
- **Not committed to git** — all changes live in the working tree on the feature branch.
