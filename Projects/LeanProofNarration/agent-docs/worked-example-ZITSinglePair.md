# Worked example — reading `ZITSinglePair.lean` as mathematics

**Produced by** applying `lean-informalization-agent.md` to
`Projects/AgenticCapital/lean/AgenticCapital/ZITSinglePair.lean` (wave 1 of the ZIT development).
**Target reader:** a working mathematician. Every statement cites its Lean name in `[Lean: …]`; the
prose asserts only what the signature **and body** prove (gate G7); hypotheses are preserved by
content (G3). **Cross-checked** against the hand-written companion
`Projects/AgenticCapital/docs/lean-companion.tex` — agreements and one attribution caution noted in
§F.

> **What this file is and is not.** It states *what* wave 1 proves and *on what foundations*, not
> *how* (proofs are out of scope, per the contract §6). It does not re-run the Lean build; it
> trusts the development's own `#print axioms` audit and `AgenticCapital/STATUS.md`.

---

## A. The objects (definitions — narrated before theorems)

- **`Env`** — an *environment* is a tuple `e = (vB, vS, pmax)` of rationals with a proof that
  `0 < pmax`. Read `vB` as the buyer's valuation, `vS` the seller's cost, `pmax` the price ceiling.
  [Lean: `Env`]
- **`gridPt lo hi n i`** — the `i`-th of `n+1` equally spaced draw slots on `[lo, hi]`, *excluding
  the top endpoint*: `gridPt lo hi n i = lo + i·(hi−lo)/(n+1)` for `i ∈ {0,…,n}`. (So `[0,1]` at
  `n=3` samples `0, 1/4, 1/2, 3/4`.) [Lean: `gridPt`]
- **`Seed n`** — one buyer draw index and one seller draw index, `Fin (n+1) × Fin (n+1)`.
  [Lean: `Seed`]
- **Admissibility.** A bid is *buyer-admissible* iff `bid ≤ vB` [Lean: `BuyerAdmissible`]; an ask is
  *seller-admissible* iff `vS ≤ ask` [Lean: `SellerAdmissible`].
- **`Match e`** — an **evidence-carrying** L3 settled trade: it bundles a `bid`, an `ask`, and
  *three proofs* — crossing `ask ≤ bid`, buyer-admissibility `bid ≤ vB`, seller-admissibility
  `vS ≤ ask`. Because the proofs are fields, *an uncertified settled trade cannot be constructed*.
  [Lean: `Match`]  **`L0Match e`** carries only the crossing proof, no admissibility. [Lean: `L0Match`]
- **`surplus m`** — the gains from trade, `vB − vS`. **G7 caution:** the definition takes a match
  argument `_m` but *ignores it* (`surplus {e} (_m : Match e) := e.vB − e.vS`). So despite the type
  reading "surplus of a match," surplus in wave 1 is a property of the *environment alone* and does
  not depend on the trade's price or draws — this is deliberate (wave 2 adds prices). Same for
  `l0Surplus`. [Lean: `surplus`, `l0Surplus`]
- **Bidding rules.** L0 draws *both* bid and ask from the full grid on `[0, pmax]`. **G7 caution:**
  `l0Bid` and `l0Ask` have *identical bodies* (`gridPt 0 e.pmax n i`); the only difference in use is
  which seed index feeds them (`s.1` for bid, `s.2` for ask). L3 instead *re-grids the constrained
  intervals*: bids on `[0, vB]` [Lean: `l3Bid`], asks on `[vS, pmax]` [Lean: `l3Ask`]. These are
  **not** filtered subsets of the L0 grid — they are fresh grids on narrower intervals.
  [Lean: `l0Bid`, `l0Ask`, `l3Bid`, `l3Ask`]
- **One-round simulation.** `tryL0`/`tryL3` attempt a trade from a seed, returning a match iff the
  internal crossing (and, for L3, admissibility) tests pass. `simL0`/`simL3` return the realized
  surplus of that one round (0 if no trade). A `Trace` is a list of matches; `realizedSurplus` sums
  their surpluses. [Lean: `tryL0`, `tryL3`, `simL0`, `simL3`, `Trace`, `realizedSurplus`]
- **Population comparison.** For a finite seed population `Ω` and threshold `t`, `survivalCount f Ω
  t` counts seeds with `f s ≥ t`. `f` **first-order stochastically dominates** `g` on `Ω`
  (`FSDom f g Ω`) iff `survivalCount g Ω t ≤ survivalCount f Ω t` for *every* `t`. `sumOver f Ω` is
  the plain sum `∑_{s∈Ω} f s` (a finite-uniform expectation surrogate). [Lean: `survivalCount`,
  `FSDom`, `sumOver`]

## B. Grid geometry (D2)

- **Bounds.** If `lo ≤ hi`, every grid point lies in `[lo, hi]`: `lo ≤ gridPt lo hi n i`
  [Lean: `lo_le_gridPt`] and `gridPt lo hi n i ≤ hi` [Lean: `gridPt_le_hi`].
- **Monotonicity.** Raising the upper endpoint raises every same-index draw
  (`hi₁ ≤ hi₂ ⇒ gridPt lo hi₁ n i ≤ gridPt lo hi₂ n i`) [Lean: `gridPt_mono_hi`]; symmetrically for
  the lower endpoint [Lean: `gridPt_mono_lo`]. *(These are the engine behind the L0-vs-L3 draw
  comparisons in §E.)*

## C. The certified-surplus core (Z1–Z4)

**Theorem (valuation chain). [Lean: `valuationChain`]** Every settled L3 trade certifies
`vS ≤ vB`. *Reading:* the three evidence fields chain as `vS ≤ ask ≤ bid ≤ vB`.

**Theorem (surplus nonnegative). [Lean: `surplusNonNeg`]** Every settled L3 trade has
`0 ≤ surplus`. **Theorem (trace surplus nonnegative). [Lean: `realizedSurplusNonNeg`]** Any
certified L3 trace has `0 ≤ realizedSurplus`; hence one round is nonnegative
[Lean: `simL3NonNeg`]. **Theorem (efficiency nonnegative). [Lean: `efficiencyNonNeg`]** Dividing a
certified realized surplus by any strictly positive scale `mfs` (hypothesis `0 < mfs`) is
nonnegative.

*Reading of the core:* L3's evidence-carrying construction makes "a settled L3 trade" and
"nonnegative surplus" the same fact — the certificate is the proof.

## D. Inverted markets (Z5–Z8)

- **Witness. [Lean: `witnessEnv`]** `e = (vB, vS, pmax) = (1, 2, 3)` — an *inverted* market
  (`vB ≤ vS`).
- **Theorem (L0 can lose). [Lean: `l0NegWitness`]** In the witness, the designated seed
  `(s.1, s.2) = (1, 0)` gives `simL0 = −1 < 0`. *(Kernel-checked; a witness, i.e. an existence
  claim, not a universal.)*
- **Theorem (a losing L0 sits strictly below L3). [Lean: `pointwiseFlagship`]** At any seed with
  `simL0 e s₀ < 0`, we have `simL0 e s₀ < simL3 e s₀` (since L3 is `≥ 0`).
- **Theorem (L0 never profits when inverted). [Lean: `l0Nonpos_inverted`]** *Hypothesis:*
  `e.vB ≤ e.vS`. Then `simL0 e s ≤ 0` at every seed.
- **Engine (pointwise ⇒ FSD). [Lean: `FSD_from_pointwise`]** If `g s ≤ f s` at every seed, then
  `FSDom f g Ω` on every finite `Ω`. *(Filter monotonicity.)*
- **Theorem (L3 dominates L0, inverted). [Lean: `FSD_inverted`]** *Hypothesis:* `e.vB ≤ e.vS`.
  Then `FSDom (simL3 e) (simL0 e) Ω` — L3 first-order stochastically dominates L0 on any finite
  population.

## E. Productive markets (Z9)

**Theorem (L3 ≤ L0 pointwise, productive). [Lean: `l3LE_l0_productive`]** *Hypotheses (all three
required, G3):* `e.vS ≤ e.vB` (productive), `0 ≤ e.vS`, and `e.vB ≤ e.pmax` (bounded). Then
`simL3 e s ≤ simL0 e s` at every seed. *Reading:* whenever L3 crosses, the same-index L0 draw also
crosses (L0's wider grids bracket L3's), with equal surplus; and L0 crosses on additional seeds.

**Theorem (L0 dominates L3, productive). [Lean: `FSD_productive`]** *Same three hypotheses.* Then
`FSDom (simL0 e) (simL3 e) Ω`.

*The crossover:* §D and §E together — L3 dominates in inverted markets, L0 dominates in productive
bounded markets. The direction of dominance flips with the sign of `vB − vS`.

## F. Sum-level surrogates (Z10)

**Theorem. [Lean: `expected_inverted`]** *Hypothesis:* `e.vB ≤ e.vS`. Then
`sumOver (simL0 e) Ω ≤ sumOver (simL3 e) Ω`. **Theorem. [Lean: `expected_productive`]** *Same three
productive-bounded hypotheses as §E.* Then `sumOver (simL3 e) Ω ≤ sumOver (simL0 e) Ω`. *(Finite-sum
"expectation" corollaries of the pointwise bounds.)*

## G. Kernel-checked fidelity tables

- **Grid fidelity. [Lean: `witnessGridFidelity`]** At `n = 3` in the witness: L3 bids `= [0, 1/4,
  1/2, 3/4]`, L3 asks `= [2, 9/4, 5/2, 11/4]`, L0 bids `= [0, 3/4, 3/2, 9/4]`.
- **Trade counts** over all 16 seeds (`Ω3 = Finset.univ` on `Seed 3`):
  witness L0 trades on **10/16** [Lean: `witnessL0TradeCount`], witness L3 on **0/16**
  [Lean: `witnessL3TradeCount`]; market `(3,1,4)` L0 on **10/16** [Lean: `marketL0TradeCount`], L3
  on **3/16** [Lean: `marketL3TradeCount`].
- **Trade surpluses:** every settling L0 seed in the witness realizes `−1`
  [Lean: `witnessL0TradeSurplus`]; in the productive market every settling L0 seed realizes `2`
  [Lean: `marketL0TradeSurplus`] and every settling L3 seed realizes `2` [Lean: `marketL3TradeSurplus`].

## H. Foundational status (G4)

- **Axiom envelope.** The accepted results sit within `{propext, Classical.choice, Quot.sound}`
  (per `AgenticCapital/STATUS.md` and the `ZITAudit` acceptance audit; wave 1's own `#print axioms`
  block runs on all 31 declarations at the foot of the file). **No `sorry`, no `axiom` declarations,
  no `native_decide`, no `unsafe`.**
- **Open items in wave 1:** none. (The one flagged-open result in the development,
  `count_optimality`, lives in wave 4 `ZITCallAuction`, not here.)
- **Build re-check** is an operator/CI step (`lake exe cache get && lake build`), network-gated and
  not run here; this narration trusts the artifact's audit.
- **Pin stamp (R6), re-checked 2026-10-06:** `leanprover/lean4:v4.34.1`, Mathlib `d13f23b`.
  - In the G-KERNEL report on that pin (`toolchain_pin` and `lean_version` both 4.34.1), all 118 declarations of
    module `AgenticCapital.ZITSinglePair` are proved, and the axioms stay within the envelope above.
  - Four fingerprints in §G changed with the move, for the `Ω3` Fintype instance path (same set). The trade-count
    statements and their numbers are unchanged.

## I. Cross-check against `lean-companion.tex`

Agreement is exact on the statements the companion covers: the valuation chain and
`surplusNonNeg`/`realizedSurplusNonNeg`; the FSD crossover (`FSD_inverted`, `FSD_productive`); and
the fidelity numbers — witness `(1,2,3)`: L0 10/16 at `−1`, L3 0/16; market `(3,1,4)`: L0 10/16 at
`+2`, L3 3/16 at `+2`. **Caution (per the contract):** the companion is hand-written and itself
unverified, so this agreement *corroborates* rather than proves — the ground truth is the
signature+body of each cited declaration, and a shared error would pass both. Two faithfulness
points this narration surfaces that a fluent reading would miss — that `surplus` ignores its match
argument, and that `l0Bid`/`l0Ask` share a body — are properties of the **bodies**, recovered by
G7, not visible from names or signatures alone.
