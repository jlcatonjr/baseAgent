# The Lean 4 development: port, corrections, and extensions of ZITAgda

*Prepared for John Schuler by the Agentic Capital project (Vallier / Caton / Schuler), 2026-09-01.
Machine-checked throughout; the Lean sources in this directory are the artifact of record.*

## What this is

A Lean 4 / Mathlib port of the ZITAgda single-pair core, verified against your Agda development
(commit `2ddceef`, which we compiled cleanly under Agda 2.8.0), followed by three strict extensions:
individual profit accounting, endogenous entry/exit with population theorems, and a concrete
multi-unit uniform-price call auction. Everything compiles on pinned **Mathlib v4.34.1** (since 2026-10-06; earlier records below name v4.32.1) with axiom
envelopes contained in `{propext, Classical.choice, Quot.sound}` (two lemmas need only
`{propext, Quot.sound}`; one is axiom-free). No `sorry`, no `axiom` declarations, no
`native_decide`, no `unsafe`.

```
lean/
  lean-toolchain, lakefile.toml     -- pinned build (elan will fetch the toolchain)
  AgenticCapital.lean               -- root import
  AgenticCapital/ZITSinglePair.lean    -- wave 1: your core, ported (31 audited declarations)
  AgenticCapital/ZITProfitWealth.lean  -- wave 2: prices, profits, wealth (33)
  AgenticCapital/ZITEntryCapacity.lean -- wave 3: entry/exit, carrying capacity (29)
  AgenticCapital/ZITCallAuction.lean   -- wave 4: order books, optimality, discharge (34 audited)
  AgenticCapital/ZITAudit.lean         -- #print axioms acceptance audit
  *_MANIFEST.md                        -- per-file theorem inventories
```

Build: `cd lean && lake exe cache get && lake build AgenticCapital` (the cache fetch downloads a
few GB of Mathlib artifacts once).

## How it corrects the Agda development

Two findings, both mechanical, both friendly — the second is genuinely interesting economics.

**1. `greedy-optimal` (GreedyMatchAuction.agda) is false as stated, and the postulate makes the
development inconsistent.** The statement quantifies over an alternative ask list `as'` with no
relation to `as`. Instantiate `bs = [1]`, `as = []`, `as' = [0]`: both sortedness hypotheses hold
trivially, `crossCount [1] [0] = 1`, `greedyCount [1] [] = 0`, so the postulate yields `1 ≤ 0` and
hence `⊥`. We include the five-line type-checked derivation as
`docs/upstream/PostulateInconsistency.agda` (kept outside `src/` so your build is untouched). The
repair is to demand `as' ↭ as` (a permutation) — or, as the Lean development does, to work over
`Multiset ℚ` with matchings as sub-multiset selections, where the missing-relation bug is
*inexpressible*. Your exchange-argument sketch is the right proof of the corrected statement. In
Lean we deliver the achievability half (`greedy_achievable`) plus the three exchange-feasibility
lemmas your sketch needs (`exchange_raise_bid`, `exchange_lower_ask`, `exchange_crosswise`); the
universal cardinality bound (`count_optimality`) is explicitly flagged **open** in the source —
no weaker claim is substituted.

**2. Greedy matching maximizes trade count, not welfare — the module's "market efficiency in the
sense of Pareto" comment conflates two objectives that provably diverge.** Kernel-checked witness
(`divergence_witness` / `divergence_value_surplus`): values `{6,4,1}`, costs `{1,5,7}`, bids
`{5,3,1}`, asks `{2,4,6}`. The breakeven prefix clears **1** trade with surplus **5** (which equals
the exact welfare optimum `maxFeasibleSurplus`); the greedy desc/desc scan clears **2** trades with
total surplus **4**. Greedy maximizes volume; the breakeven prefix maximizes welfare
(`surplus_optimality` + `surplus_achieved`). For the simulations this is a design fact: a
volume-rewarding and a welfare-rewarding institution select different traders.

## How it expands the model

**Prices and accounting (ZITProfitWealth).** The k-double-auction price
`p = k·bid + (1−k)·ask` (midpoint at `k = ½`); induced-value profits; and the conservation
identity `buyerProfit + sellerProfit = surplus` at match and round grain. Under the L3 budget
constraint both sides' profits are provably nonnegative (`L3_individual_rationality`); an L0
seller in the inverted witness market books `−13/8`. Wealth is a polymorphic process
(profit − rent per round) with an exact pair-wealth telescope, a one-rent-tick drawdown bound for
L3, and exact starvation times.

**Endogenous entry and the population theorems (ZITEntryCapacity).** Round phases
market → rent → exit (bankruptcy) → entry (an agent with `σ < bankroll` spawns one child; the
parent pays `σ`, the child starts at `σ`, lineage propagates, wealth is conserved). The
institution is *abstract*: any profit vector with a realized-surplus cap `Smax` and individual
rationality. The main results:

- **Carrying capacity** (`survivor_rent_bound`, `carrying_capacity`): over any horizon `T`,
  `c · Σ n(t) ≤ 2·(W₀ + T·Smax)` — time-average population is bounded by `2·Smax/c`,
  **independently of the entry rule and of agent cognition**.
- **Extinction** (`extinction`): if `Smax < c`, the population reaches zero within
  `W₀/(c − Smax) + 1` rounds, permanently.
- **Alchian selection** (`L3_survival_floor` vs `L0_early_death_witness`): budget-constrained
  traders have a deterministic survival floor (`T·c < w₀` rounds against *every* seed stream);
  an unconstrained L0 seller with the same endowment dies by round two on an explicit stream.
  Selection can do the work of rationality — Alchian (1950) as a theorem sandwich.

**The concrete institution (ZITCallAuction).** Multiset order books, breakeven-prefix clearing
(with the prefix property proved), a uniform k-price shown to lie in *every* cleared spread, and
capacity truncation at `Q` units per round. The auction is proved to satisfy the abstract
interface for **arbitrary admissible bidding behavior** — any bid ≤ value, ask ≥ cost, however
generated — so the carrying-capacity and extinction theorems hold verbatim for the real market
(`carrying_capacity_call_auction`, `extinction_call_auction`), and realized surplus each round is
bounded by the exact welfare benchmark (`round_cap`).

## Using it to predict the simulations

The point of the formal layer is that the 2×2 experiment now has kernel-checked predictions
*before any run*:

1. **A hard population ceiling that binds the LLM cells.** Because the discharge quantifies over
   arbitrary admissible bidding, time-average population ≤ `2·Q·(vMax − cMin)/c` for *any* agents,
   however clever. ZI cells should track the ceiling mechanically; if LLM populations sit
   *systematically below* it while per-capita profits stay high, that is the silent-cartel
   signature (copy-correlated entry restraint preserving rents) — a phenomenon the ZI baseline
   cannot produce.
2. **No capacity, no ceiling.** With unbounded per-round absorption, gains from trade grow with
   the population and no Malthusian bound exists. This is an experimental-design requirement, not
   a nuisance: the harness must implement capacity `Q` (or an equivalent finite commons) for the
   Malthusian questions to be well-posed.
3. **An extinction threshold to calibrate against:** set `c` above `Q·(vMax − cMin)` and every
   run must die within `W₀/(c − Smax) + 1` rounds — a free sanity check on any harness.
4. **Selection ordering:** in mixed L0/L3 populations, L3 lineages outlast L0 in inverted
   regimes (deterministic floor vs explicit early death). Expect the population composition to
   drift toward budget discipline without anyone optimizing.
5. **The wave-1 crossover as a treatment prediction:** L3 FSD-dominates L0 in inverted markets
   and L0 FSD-dominates L3 in productive ones. For LLM traders the open question the experiment
   answers: do they *self-impose* L3-like discipline where it pays, and shed it where it binds?
6. **Institution choice matters independently of cognition:** welfare-max vs volume-max clearing
   (finding 2) select different traders; running both is a cheap extra treatment arm.

## Known open items (stated, not hidden)

- **A2b `count_optimality`** — the universal greedy cardinality bound — is open, flagged in the
  source at its intended location. A2a and the three exchange lemmas are in place; your sketch
  finishes it (in Agda or Lean).
- **Attribution fence:** the concrete institution's profit vector is *aggregate-faithful but not
  individually-faithful* — cleared-trade profits are currently paid to the first `2m` population
  positions rather than to the clearing agents. Every delivered theorem is aggregate-grain and
  unaffected; an identity-preserving profit map is required before selection-grain results are
  built on `callAuction`, and before the harness mirrors it.
- The A3 witness environment is a *book-grain* example only: cost `7` admits no admissible ask in
  `{2,4,6}` (kernel-proved as `a3_cost7_has_no_admissible_ask`).

## Companion note

`docs/lean-companion.pdf` states the mathematics in ordinary notation with proof sketches — enough
to work through on paper. The Lean names are cited beside every theorem; the code, not the PDF, is
the source of truth, and your own tools can regenerate any statement from it directly.

## Related projects (reconciliation R1)

This formal layer sits alongside two sibling baseAgent projects — see
`Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md` (full overlap analysis) and
`Projects/GLOSSARY-market-and-llm-experiments.md` (shared terms):

- **`Projects/LLMAgentStrategies/`** — how an LLM plugs into the canonical models and the S4
  mechanism-validity protocol. This layer's carrying-capacity ceiling is a **theory-null / calibration**
  input to S4 (and the *silent-cartel signature* a WHY-gate discriminator) — **not** S4's *informed
  control*. Note the institution split: LLMAgentStrategies' ZI work runs on the **CDA**
  `models/zi_traders.py`; the population theorems here are **abstract over institution** and need only the
  *evolutionary layer* (entry/exit/rent/capacity), which the CDA currently lacks — so they can be tested by
  adding that layer to the CDA without first building the concrete call auction.
- **`Projects/DistributedGeneticAlgorithms/`** — the same evolutionary-market idea by *simulation* on
  Sugarscape; the simulated counterpart to the results proved here.

---

## Wave 5 (2026-09-04): the two owed items, delivered and referee-accepted

**The attribution fence is discharged** (`ZITOwnedProfits.lean`). Profits are now paid to the
actual clearing agents in population order, with lineage identity preserved
(`ownedAllocation_lineage_identity`), aggregate agreement with the accepted wave-4 profits
(`ownedProfits_sum_eq_callProfits`), a bidirectional multiplicity-sensitive characterization of who
cleared (`owned_cleared_bid_iff_wave4` / `owned_cleared_ask_iff_wave4`), and the re-discharged
institution `callAuctionOwned` with both population corollaries. Tie semantics are deterministic
and choice-free; since `RoundOrder` carries lineage, identical orders can only belong to
identical-lineage agents, so attribution ambiguity exists only where it is economically null.
Selection-grain and stake-weighting work is now unblocked.

**The CDA discharge is delivered** (`ZITCDAInterface.lean`). A certified CDA round — evidence-bearing
trades, cross-side one-unit `Nodup`, capacity `Q` — is discharged against the wave-3 interface
(`cdaInstitution`), so `carrying_capacity_CDA` and `extinction_CDA` hold for ANY protocol producing
such rounds, `zi_traders.py` included, by theorem rather than analogy. The honesty rider
(`uncapped_CDA_surplus_family` + its comment block) shows the capacity hypothesis is load-bearing:
drop it and no fixed ceiling exists. This is the formal license for the finite-commons design
requirement in `HARNESS_ALIGNMENT.md`.

Referee record: pinned Mathlib v4.32.1 rebuild of all six modules, exit 0; all 25 new axiom audits
exactly `{propext, Classical.choice, Quot.sound}`; independent recompute of the tie case passed.
One spec erratum (the referee's own "nonzero iff cleared" phrasing, false at zero-rent boundaries)
was caught by the prover and the correct characterization delivered instead —
`ownedAllocation_nonzero_iff_cleared_and_strict` records the exact boundary. **A2b (greedy
count-optimality) remains the development's one open theorem, untouched by design.**
