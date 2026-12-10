# Harness alignment: what baseAgent must pin to match the formal layer

*Agentic Capital project, 2026-09-01. Companion to `lean/README.md` (the full summary) and
`docs/lean-companion.pdf` (the mathematics in ordinary notation). This file is the
implementation-facing contract: the machine-checked theorems predict the simulations only if the
harness implements the same institution the theorems are about. Any deviation should be declared
as an explicit interface fence, never a silent difference.*

## 1. The market convention (must match exactly)

The formalized institution (`ZIT.callAuction` in `lean/AgenticCapital/ZITCallAuction.lean`):

- **Books:** one bid per buyer, one ask per seller, per round (multisets of rationals).
- **Clearing:** sort bids descending and asks ascending; execute the **breakeven prefix** — the
  crossing pairs `ask_i ≤ bid_i`, which provably form an initial segment — truncated at
  **capacity `Q`** units per round.
- **Price:** one uniform price per round, `p* = k·bid_(m) + (1−k)·ask_(m)` on the **marginal**
  cleared pair (default `k = 1/2`). It provably lies inside every cleared spread.
- **Payoffs (induced value):** cleared buyer earns `value − p*`; cleared seller earns
  `p* − cost`; everyone else earns 0 that round.
- **Round order:** market → rent `c` (every live agent, every round) → exit (bankroll ≤ 0) →
  entry (an agent with `σ < bankroll` spawns exactly one child; parent pays `σ`, child starts at
  `σ`, child inherits the parent's lineage). Entry is wealth-conserving.
- **Types via lineage:** role, valuation, and cost attach to the lineage label; a spawned child
  is economically a copy of its parent's type. This is the replication semantics of the paper.

## 2. The one thing the harness must do BETTER than the Lean

**Attribution fence.** The formal institution's profit vector is *aggregate-faithful but not
individually-faithful*: as a bookkeeping simplification it pays the cleared-trade profits to the
first `2m` positions of the population list, not to the agents whose orders cleared. Every
accepted theorem is aggregate-grain, so nothing proved is affected — but the simulations care who
gets rich (that drives spawning and selection). **The harness must pay the actual clearing
agents,** matching orders back to their owners. Sorting must therefore carry agent identity
through the book (the Lean models this with an identity-carrying `RoundOrder`; the theorems for
an identity-faithful profit map are queued on our side as the fence's discharge).

## 3. Capacity `Q` is a design decision to ratify, not a knob

Without a finite per-round absorption capacity, gains from trade grow with the population and
**there is no Malthusian ceiling at all** — the carrying-capacity theorem's cap hypothesis fails
and the bound is simply not a theorem of that world. With capacity `Q` and price band
`[cMin, vMax]`, the ceiling is
`time-average population ≤ 2·Q·(vMax − cMin)/c`, for **arbitrary admissible bidding** — the
theorem quantifies over any bid ≤ value / ask ≥ cost behavior, which is exactly why it binds the
LLM cells. So: the Malthusian questions are well-posed only on a finite commons; pick `Q` (and
`c`, `σ`, the band) jointly with the theory so the interesting regime is inside the budget.

## 4. Admissibility as endowments

The theorems require only two per-agent inequalities: `bid ≤ value(lineage)` and
`ask ≥ cost(lineage)`. In baseAgent terms these are **capability constraints on the market
handle** — the natural implementation is that an agent's endowment simply cannot express an
inadmissible order (the L3 constraint as a property right, not a request the institution
rejects). The L0 (unconstrained) treatment arm is the same handle without the constraint. That
makes the 2×2's constraint dimension a one-line difference in the endowment grant, which is the
cleanest possible experimental control.

## 5. Free calibration checks the harness should pass before any real run

1. **Extinction drill:** set `c > Q·(vMax − cMin)`. Every run must reach population zero within
   `W₀/(c − Smax) + 1` rounds, permanently. If it doesn't, the harness and the theorems disagree
   — find the deviation.
2. **Conservation drill:** each round, the sum of paid profits must equal the sum of cleared
   `value − cost`; total wealth must change by exactly (realized surplus − n·c) between round
   boundaries, up to exit write-offs bounded by one rent tick per exiting agent.
3. **Ceiling drill (ZI cell):** with profit-triggered mechanical entry, long-run average
   population must sit at or below `2·Q·(vMax − cMin)/c`; expect it near the un-doubled
   `Q·(vMax − cMin)/c` in practice (the factor 2 is the worst-case spawn rate).
4. **Fidelity tables:** the wave-1 grids and trade counts (10/16, 0/16, 10/16, 3/16 on the two
   canonical environments at `n = 3`) are kernel-checked; a harness ZI implementation should
   reproduce them exactly with the same seeds.

## 6. What to read

- `lean/README.md` — full summary: the port of John's ZITAgda core, the two upstream
  corrections, the extensions, and the simulation-prediction section.
- `docs/lean-companion.pdf` — the theorems in ordinary notation with proof sketches.
- The Lean sources are the artifact of record; every claim above cites a named, machine-checked
  theorem, and any AI toolchain can regenerate the statements from the code directly.
- **Related projects & shared terms (reconciliation R1):**
  `Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md` and
  `Projects/GLOSSARY-market-and-llm-experiments.md`. Note in particular that this contract's §1 "must match
  exactly" demand concerns the *concrete call auction* (Axis 1); the population theorems are abstract over
  institution and require only the *evolutionary layer* (Axis 2), which can be added to the existing CDA
  (`models/zi_traders.py`) as a cheaper route to the carrying-capacity predictions.
