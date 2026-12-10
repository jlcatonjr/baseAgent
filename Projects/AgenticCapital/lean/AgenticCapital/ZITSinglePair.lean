import Mathlib

/-!
# ZIT single-pair core (wave 1)

Lean 4 / Mathlib port of the single-pair layer of John Schuler's ZITAgda
formalization (source commit `2ddceef`).  Settled L3 trades carry their own
crossing and admissibility evidence, so an uncertified settled trade cannot be
constructed.

The supplied finite fidelity table uses `n + 1` equally spaced *draw slots*
and omits the upper endpoint: at `n = 3`, `[0, 1]` is sampled at
`0, 1/4, 1/2, 3/4`.  Accordingly the denominator below is `n + 1`.  Using
denominator `n` would instead include the upper endpoint and would contradict
both supplied fidelity tables (in particular the productive L3 trade count
would be 6 rather than 3).
-/

namespace ZIT

/-! ## D1: environment -/

structure Env where
  vB : ℚ
  vS : ℚ
  pmax : ℚ
  hpos : 0 < pmax

/-! ## D2: price grids -/

/-- The `i`th of `n + 1` lower-endpoint draw slots over `[lo, hi]`. -/
def gridPt (lo hi : ℚ) (n : ℕ) (i : Fin (n + 1)) : ℚ :=
  lo + (i : ℚ) * (hi - lo) / ((n + 1 : ℕ) : ℚ)

/-- The normalized weight of a grid index. -/
private def gridWeight (n : ℕ) (i : Fin (n + 1)) : ℚ :=
  (i : ℚ) / ((n + 1 : ℕ) : ℚ)

private theorem gridWeight_nonneg (n : ℕ) (i : Fin (n + 1)) :
    0 ≤ gridWeight n i := by
  unfold gridWeight
  positivity

private theorem gridWeight_le_one (n : ℕ) (i : Fin (n + 1)) :
    gridWeight n i ≤ 1 := by
  unfold gridWeight
  apply (div_le_one (by positivity : (0 : ℚ) < ((n + 1 : ℕ) : ℚ))).2
  exact_mod_cast Nat.le_of_lt i.isLt

private theorem gridPt_eq_weight (lo hi : ℚ) (n : ℕ) (i : Fin (n + 1)) :
    gridPt lo hi n i = lo + gridWeight n i * (hi - lo) := by
  unfold gridPt gridWeight
  ring

/-- Every grid point lies above its lower endpoint when the interval is ordered. -/
theorem lo_le_gridPt {lo hi : ℚ} (n : ℕ) (i : Fin (n + 1)) (hlohi : lo ≤ hi) :
    lo ≤ gridPt lo hi n i := by
  rw [gridPt_eq_weight]
  exact le_add_of_nonneg_right
    (mul_nonneg (gridWeight_nonneg n i) (sub_nonneg.mpr hlohi))

/-- Every grid point lies below its upper endpoint when the interval is ordered. -/
theorem gridPt_le_hi {lo hi : ℚ} (n : ℕ) (i : Fin (n + 1)) (hlohi : lo ≤ hi) :
    gridPt lo hi n i ≤ hi := by
  rw [gridPt_eq_weight]
  have hw : 0 ≤ 1 - gridWeight n i := sub_nonneg.mpr (gridWeight_le_one n i)
  have hd : 0 ≤ hi - lo := sub_nonneg.mpr hlohi
  nlinarith [mul_nonneg hw hd]

/-- Raising the upper endpoint raises every draw at the same index. -/
theorem gridPt_mono_hi {lo hi₁ hi₂ : ℚ} (n : ℕ) (i : Fin (n + 1))
    (hhi : hi₁ ≤ hi₂) :
    gridPt lo hi₁ n i ≤ gridPt lo hi₂ n i := by
  rw [gridPt_eq_weight, gridPt_eq_weight]
  nlinarith [mul_nonneg (gridWeight_nonneg n i) (sub_nonneg.mpr hhi)]

/-- Raising the lower endpoint raises every draw at the same index. -/
theorem gridPt_mono_lo {lo₁ lo₂ hi : ℚ} (n : ℕ) (i : Fin (n + 1))
    (hlo : lo₁ ≤ lo₂) :
    gridPt lo₁ hi n i ≤ gridPt lo₂ hi n i := by
  rw [gridPt_eq_weight, gridPt_eq_weight]
  have hw : 0 ≤ 1 - gridWeight n i := sub_nonneg.mpr (gridWeight_le_one n i)
  nlinarith [mul_nonneg hw (sub_nonneg.mpr hlo)]

/-! ## D3: seeds -/

/-- One buyer draw index and one seller draw index. -/
abbrev Seed (n : ℕ) := Fin (n + 1) × Fin (n + 1)

/-! ## D4: admissibility -/

def BuyerAdmissible (e : Env) (bid : ℚ) : Prop := bid ≤ e.vB

def SellerAdmissible (e : Env) (ask : ℚ) : Prop := e.vS ≤ ask

/-! ## D5: evidence-carrying matches -/

/--
An L3 settled trade.  Wave 2 will add a `price : ℚ` field here (together with
the k-pricing certificate); the wave-1 surplus intentionally does not depend
on a transaction price.
-/
structure Match (e : Env) where
  bid : ℚ
  ask : ℚ
  cross : ask ≤ bid
  hb : BuyerAdmissible e bid
  hs : SellerAdmissible e ask

/-- An L0 settled trade carries crossing evidence but no admissibility claims. -/
structure L0Match (_e : Env) where
  bid : ℚ
  ask : ℚ
  cross : ask ≤ bid

/-- Total gains from trade; price-independent in wave 1. -/
def surplus {e : Env} (_m : Match e) : ℚ := e.vB - e.vS

/-- L0 uses the same price-independent gains-from-trade quantity. -/
def l0Surplus {e : Env} (_m : L0Match e) : ℚ := e.vB - e.vS

/-! ## D6: one-round simulation and traces -/

def l0Bid (e : Env) (n : ℕ) (i : Fin (n + 1)) : ℚ := gridPt 0 e.pmax n i
def l0Ask (e : Env) (n : ℕ) (i : Fin (n + 1)) : ℚ := gridPt 0 e.pmax n i

/-
L3 re-grids the constrained intervals.  These are not filtered subsets of the
L0 grid: buyer draws use `[0, vB]`, while seller draws use `[vS, pmax]`.
-/
def l3Bid (e : Env) (n : ℕ) (i : Fin (n + 1)) : ℚ := gridPt 0 e.vB n i
def l3Ask (e : Env) (n : ℕ) (i : Fin (n + 1)) : ℚ := gridPt e.vS e.pmax n i

/-- One L0 draw and its internal decidable crossing test. -/
def tryL0 (e : Env) {n : ℕ} (s : Seed n) : Option (L0Match e) :=
  let bid := l0Bid e n s.1
  let ask := l0Ask e n s.2
  if hcross : ask ≤ bid then
    some { bid := bid, ask := ask, cross := hcross }
  else
    none

/--
One L3 draw.  The economic environments used below make the two range proofs
automatic from `gridPt_le_hi` and `lo_le_gridPt`.  Since bare `Env` deliberately
records only `0 < pmax`, this total function also checks those proofs before it
constructs a match; this preserves the evidence-carrying invariant even for an
ill-ordered interval.  On every economically well-formed environment it returns
a match exactly when the internal crossing test succeeds.
-/
def tryL3 (e : Env) {n : ℕ} (s : Seed n) : Option (Match e) :=
  let bid := l3Bid e n s.1
  let ask := l3Ask e n s.2
  if hcross : ask ≤ bid then
    if hb : bid ≤ e.vB then
      if hs : e.vS ≤ ask then
        some { bid := bid, ask := ask, cross := hcross, hb := hb, hs := hs }
      else
        none
    else
      none
  else
    none

/-- A wave-1 L3 trace.  Later waves extend traces beyond length one. -/
abbrev Trace (e : Env) := List (Match e)

/-- The realized total gains from trade in a certified trace. -/
def realizedSurplus {e : Env} (t : Trace e) : ℚ :=
  (t.map (fun m => surplus m)).sum

/-- The length-at-most-one trace generated by a single L3 draw. -/
def traceL3 (e : Env) {n : ℕ} (s : Seed n) : Trace e :=
  (tryL3 e s).toList

/-- One-round L3 realized surplus. -/
def simL3 (e : Env) {n : ℕ} (s : Seed n) : ℚ :=
  realizedSurplus (traceL3 e s)

/-- One-round L0 realized surplus. -/
def simL0 (e : Env) {n : ℕ} (s : Seed n) : ℚ :=
  match tryL0 e s with
  | some m => l0Surplus m
  | none => 0

/-- On a settling L0 seed, simulation returns the environment's surplus. -/
theorem simL0_eq_surplus_of_trade {n : ℕ} (e : Env) (s : Seed n)
    (htrade : (tryL0 e s).isSome) :
    simL0 e s = e.vB - e.vS := by
  cases hmatch : tryL0 e s with
  | none => simp [hmatch] at htrade
  | some m => simp [simL0, hmatch, l0Surplus]

/-- On a settling L3 seed, simulation returns the environment's surplus. -/
theorem simL3_eq_surplus_of_trade {n : ℕ} (e : Env) (s : Seed n)
    (htrade : (tryL3 e s).isSome) :
    simL3 e s = e.vB - e.vS := by
  cases hmatch : tryL3 e s with
  | none => simp [hmatch] at htrade
  | some m => simp [simL3, traceL3, hmatch, realizedSurplus, surplus]

/-- L0 settles exactly when its internal crossing test succeeds. -/
theorem tryL0_isSome_iff {n : ℕ} (e : Env) (s : Seed n) :
    (tryL0 e s).isSome ↔ l0Ask e n s.2 ≤ l0Bid e n s.1 := by
  by_cases hcross : l0Ask e n s.2 ≤ l0Bid e n s.1 <;>
    simp [tryL0, hcross]

/-- On ordered constrained intervals, L3 settles exactly when its crossing test succeeds. -/
theorem tryL3_isSome_iff {n : ℕ} (e : Env) (s : Seed n)
    (hvB : 0 ≤ e.vB) (hvSmax : e.vS ≤ e.pmax) :
    (tryL3 e s).isSome ↔ l3Ask e n s.2 ≤ l3Bid e n s.1 := by
  have hb : l3Bid e n s.1 ≤ e.vB := gridPt_le_hi n s.1 hvB
  have hs : e.vS ≤ l3Ask e n s.2 := lo_le_gridPt n s.2 hvSmax
  by_cases hcross : l3Ask e n s.2 ≤ l3Bid e n s.1 <;>
    simp [tryL3, hcross, hb, hs]

/-- Full-grid crossing is exactly comparison of the two draw indices. -/
theorem l0Cross_iff_index {n : ℕ} (e : Env) (s : Seed n) :
    l0Ask e n s.2 ≤ l0Bid e n s.1 ↔ s.2 ≤ s.1 := by
  unfold l0Ask l0Bid gridPt
  norm_num only [zero_add, sub_zero]
  rw [div_le_div_iff_of_pos_right (by positivity : (0 : ℚ) < ((n + 1 : ℕ) : ℚ))]
  rw [mul_le_mul_iff_of_pos_right e.hpos]
  exact_mod_cast Iff.rfl

/-! ## D7: survival counts and first-order stochastic dominance -/

def survivalCount {n : ℕ} (f : Seed n → ℚ) (Ω : Finset (Seed n)) (t : ℚ) : ℕ :=
  (Ω.filter (fun s => t ≤ f s)).card

/-- `f` first-order stochastically dominates `g` on the finite population `Ω`. -/
def FSDom {n : ℕ} (f g : Seed n → ℚ) (Ω : Finset (Seed n)) : Prop :=
  ∀ t, survivalCount g Ω t ≤ survivalCount f Ω t

/-! ## D8: finite uniform expectation surrogate -/

def sumOver {n : ℕ} (f : Seed n → ℚ) (Ω : Finset (Seed n)) : ℚ :=
  ∑ s ∈ Ω, f s

/-! ## Z1--Z4: certified-surplus core -/

/-- Z1: a settled L3 trade certifies the valuation chain `vS ≤ vB`. -/
theorem valuationChain {e : Env} (m : Match e) : e.vS ≤ e.vB := by
  exact m.hs.trans (m.cross.trans m.hb)

/-- Z2: every settled L3 trade has nonnegative surplus. -/
theorem surplusNonNeg {e : Env} (m : Match e) : 0 ≤ surplus m := by
  exact sub_nonneg.mpr (valuationChain m)

/-- Z3: every certified L3 trace has nonnegative realized surplus. -/
theorem realizedSurplusNonNeg {e : Env} (t : Trace e) : 0 ≤ realizedSurplus t := by
  induction t with
  | nil => simp [realizedSurplus]
  | cons m t ih =>
      change 0 ≤ surplus m + realizedSurplus t
      exact add_nonneg (surplusNonNeg m) ih

/-- A one-round L3 simulation is the realized surplus of its certified trace. -/
theorem simL3NonNeg {n : ℕ} (e : Env) (s : Seed n) : 0 ≤ simL3 e s := by
  exact realizedSurplusNonNeg (traceL3 e s)

/-- Z4: dividing certified realized surplus by a positive maximum-feasible scale is nonnegative. -/
theorem efficiencyNonNeg {e : Env} (t : Trace e) {mfs : ℚ} (hmfs : 0 < mfs) :
    0 ≤ realizedSurplus t / mfs := by
  exact div_nonneg (realizedSurplusNonNeg t) (le_of_lt hmfs)

/-! ## Z5--Z8: inverted markets -/

def witnessEnv : Env where
  vB := 1
  vS := 2
  pmax := 3
  hpos := by decide

/-- Z5: the designated L0 seed trades at surplus `-1`.  Kernel checked. -/
theorem l0NegWitness :
    let s : Seed 3 := (⟨1, by decide⟩, ⟨0, by decide⟩)
    simL0 witnessEnv s = -1 ∧ simL0 witnessEnv s < 0 := by
  norm_num [simL0, tryL0, l0Bid, l0Ask, gridPt, l0Surplus, witnessEnv]

/-- Z6: a negative L0 realization is strictly below the L3 realization at the same seed. -/
theorem pointwiseFlagship {n : ℕ} (e : Env) (s₀ : Seed n)
    (hneg : simL0 e s₀ < 0) :
    simL0 e s₀ < simL3 e s₀ := by
  exact lt_of_lt_of_le hneg (simL3NonNeg e s₀)

/-- Z7: every L0 realization is nonpositive in an inverted market. -/
theorem l0Nonpos_inverted {n : ℕ} (e : Env) (hinv : e.vB ≤ e.vS) (s : Seed n) :
    simL0 e s ≤ 0 := by
  by_cases hcross : l0Ask e n s.2 ≤ l0Bid e n s.1
  · simp [simL0, tryL0, hcross, l0Surplus, sub_nonpos.mpr hinv]
  · simp [simL0, tryL0, hcross]

/-- Monotone-filter engine: a pointwise bound implies finite-population FSD. -/
theorem FSD_from_pointwise {n : ℕ} {f g : Seed n → ℚ} {Ω : Finset (Seed n)}
    (hpoint : ∀ s, g s ≤ f s) :
    FSDom f g Ω := by
  intro t
  apply Finset.card_le_card
  intro s hs
  simp only [Finset.mem_filter] at hs ⊢
  exact ⟨hs.1, hs.2.trans (hpoint s)⟩

/-- Z8: L3 FSD-dominates L0 in every inverted market. -/
theorem FSD_inverted {n : ℕ} (e : Env) (Ω : Finset (Seed n)) (hinv : e.vB ≤ e.vS) :
    FSDom (simL3 e) (simL0 e) Ω := by
  apply FSD_from_pointwise
  intro s
  exact (l0Nonpos_inverted e hinv s).trans (simL3NonNeg e s)

/-! ## Z9: productive markets -/

private theorem l3Bid_le_l0Bid {n : ℕ} (e : Env) (i : Fin (n + 1))
    (hvBmax : e.vB ≤ e.pmax) :
    l3Bid e n i ≤ l0Bid e n i := by
  exact gridPt_mono_hi n i hvBmax

private theorem l0Ask_le_l3Ask {n : ℕ} (e : Env) (i : Fin (n + 1))
    (hvS : 0 ≤ e.vS) :
    l0Ask e n i ≤ l3Ask e n i := by
  exact gridPt_mono_lo n i hvS

private theorem l3Bid_admissible {n : ℕ} (e : Env) (i : Fin (n + 1))
    (hvB : 0 ≤ e.vB) :
    BuyerAdmissible e (l3Bid e n i) := by
  exact gridPt_le_hi n i hvB

private theorem l3Ask_admissible {n : ℕ} (e : Env) (i : Fin (n + 1))
    (hvSmax : e.vS ≤ e.pmax) :
    SellerAdmissible e (l3Ask e n i) := by
  exact lo_le_gridPt n i hvSmax

/--
Z9 pointwise engine.  Following the Agda proof shape, this splits on the
internal L3 crossing test, allowing the constructed match fields to reduce
definitionally.  A crossing L3 draw forces the same-index L0 draw to cross.
-/
theorem l3LE_l0_productive {n : ℕ} (e : Env) (s : Seed n)
    (hprod : e.vS ≤ e.vB) (hvS : 0 ≤ e.vS) (hvBmax : e.vB ≤ e.pmax) :
    simL3 e s ≤ simL0 e s := by
  have hvB : 0 ≤ e.vB := hvS.trans hprod
  have hvSmax : e.vS ≤ e.pmax := hprod.trans hvBmax
  have hb : l3Bid e n s.1 ≤ e.vB := l3Bid_admissible e s.1 hvB
  have hs : e.vS ≤ l3Ask e n s.2 := l3Ask_admissible e s.2 hvSmax
  by_cases hcross : l3Ask e n s.2 ≤ l3Bid e n s.1
  · have hcross0 : l0Ask e n s.2 ≤ l0Bid e n s.1 :=
      (l0Ask_le_l3Ask e s.2 hvS).trans
        (hcross.trans (l3Bid_le_l0Bid e s.1 hvBmax))
    simp [simL3, traceL3, tryL3, hcross, hb, hs, simL0, tryL0, hcross0,
      realizedSurplus, surplus, l0Surplus]
  · simp [simL3, traceL3, tryL3, hcross, realizedSurplus]
    by_cases hcross0 : l0Ask e n s.2 ≤ l0Bid e n s.1
    · simp [simL0, tryL0, hcross0, l0Surplus, sub_nonneg.mpr hprod]
    · simp [simL0, tryL0, hcross0]

/-- Z9: L0 FSD-dominates L3 in every productive, bounded market. -/
theorem FSD_productive {n : ℕ} (e : Env) (Ω : Finset (Seed n))
    (hprod : e.vS ≤ e.vB) (hvS : 0 ≤ e.vS) (hvBmax : e.vB ≤ e.pmax) :
    FSDom (simL0 e) (simL3 e) Ω := by
  apply FSD_from_pointwise
  intro s
  exact l3LE_l0_productive e s hprod hvS hvBmax

/-! ## Z10: sum-level expectation surrogates -/

/-- Z10a: L0's finite uniform sum is at most L3's in an inverted market. -/
theorem expected_inverted {n : ℕ} (e : Env) (Ω : Finset (Seed n)) (hinv : e.vB ≤ e.vS) :
    sumOver (simL0 e) Ω ≤ sumOver (simL3 e) Ω := by
  unfold sumOver
  exact Finset.sum_le_sum fun s _hs => l0Nonpos_inverted e hinv s |>.trans (simL3NonNeg e s)

/-- Z10b: L3's finite uniform sum is at most L0's in a productive, bounded market. -/
theorem expected_productive {n : ℕ} (e : Env) (Ω : Finset (Seed n))
    (hprod : e.vS ≤ e.vB) (hvS : 0 ≤ e.vS) (hvBmax : e.vB ≤ e.pmax) :
    sumOver (simL3 e) Ω ≤ sumOver (simL0 e) Ω := by
  unfold sumOver
  exact Finset.sum_le_sum fun s _hs => l3LE_l0_productive e s hprod hvS hvBmax

/-! ## Kernel-checked fidelity and cross-check tables -/

/-- Supplied `n = 3` grid fidelity table, checked by kernel-verified normalization. -/
theorem witnessGridFidelity :
    List.ofFn (fun i : Fin 4 => l3Bid witnessEnv 3 i) = [0, 1/4, 1/2, 3/4] ∧
    List.ofFn (fun i : Fin 4 => l3Ask witnessEnv 3 i) = [2, 9/4, 5/2, 11/4] ∧
    List.ofFn (fun i : Fin 4 => l0Bid witnessEnv 3 i) = [0, 3/4, 3/2, 9/4] := by
  simp only [List.ofFn_succ, List.ofFn_zero]
  norm_num [l3Bid, l3Ask, l0Bid, gridPt, witnessEnv]

def marketEnv : Env where
  vB := 3
  vS := 1
  pmax := 4
  hpos := by decide

abbrev Ω3 : Finset (Seed 3) := Finset.univ

private theorem witnessL3_no_cross (s : Seed 3) :
    ¬l3Ask witnessEnv 3 s.2 ≤ l3Bid witnessEnv 3 s.1 := by
  have hbid : l3Bid witnessEnv 3 s.1 ≤ 1 :=
    gridPt_le_hi 3 s.1 (by norm_num [witnessEnv])
  have hask : 2 ≤ l3Ask witnessEnv 3 s.2 :=
    lo_le_gridPt 3 s.2 (by norm_num [witnessEnv])
  intro hcross
  linarith

private theorem marketL3Cross_iff_index (s : Seed 3) :
    l3Ask marketEnv 3 s.2 ≤ l3Bid marketEnv 3 s.1 ↔
      4 + 3 * s.2.val ≤ 3 * s.1.val := by
  rcases s with ⟨i, j⟩
  change gridPt 1 4 3 j ≤ gridPt 0 3 3 i ↔
    4 + 3 * j.val ≤ 3 * i.val
  unfold gridPt
  norm_num only [Fin.isValue, Nat.cast_ofNat, zero_add, sub_zero]
  constructor
  · intro h
    have hq : (4 : ℚ) + 3 * (j : ℚ) ≤ 3 * (i : ℚ) := by linarith
    exact_mod_cast hq
  · intro h
    have hq : (4 : ℚ) + 3 * (j : ℚ) ≤ 3 * (i : ℚ) := by exact_mod_cast h
    linarith

/-- In the inverted witness market, L0 trades on 10 of 16 seeds. -/
theorem witnessL0TradeCount :
    (Ω3.filter (fun s => (tryL0 witnessEnv s).isSome)).card = 10 := by
  have hf :
      Ω3.filter (fun s => (tryL0 witnessEnv s).isSome) =
        Ω3.filter (fun s => s.2 ≤ s.1) := by
    apply Finset.filter_congr
    intro s _hs
    exact (tryL0_isSome_iff witnessEnv s).trans (l0Cross_iff_index witnessEnv s)
  rw [hf]
  decide

/-- In the inverted witness market, L3 trades on 0 of 16 seeds. -/
theorem witnessL3TradeCount :
    (Ω3.filter (fun s => (tryL3 witnessEnv s).isSome)).card = 0 := by
  have hf :
      Ω3.filter (fun s => (tryL3 witnessEnv s).isSome) =
        Ω3.filter (fun _s => False) := by
    apply Finset.filter_congr
    intro s _hs
    rw [tryL3_isSome_iff witnessEnv s (by norm_num [witnessEnv])
      (by norm_num [witnessEnv])]
    simp [witnessL3_no_cross s]
  rw [hf]
  decide

/-- In the productive market, L0 trades on 10 of 16 seeds. -/
theorem marketL0TradeCount :
    (Ω3.filter (fun s => (tryL0 marketEnv s).isSome)).card = 10 := by
  have hf :
      Ω3.filter (fun s => (tryL0 marketEnv s).isSome) =
        Ω3.filter (fun s => s.2 ≤ s.1) := by
    apply Finset.filter_congr
    intro s _hs
    exact (tryL0_isSome_iff marketEnv s).trans (l0Cross_iff_index marketEnv s)
  rw [hf]
  decide

/-- In the productive market, L3 trades on 3 of 16 seeds. -/
theorem marketL3TradeCount :
    (Ω3.filter (fun s => (tryL3 marketEnv s).isSome)).card = 3 := by
  have hf :
      Ω3.filter (fun s => (tryL3 marketEnv s).isSome) =
        Ω3.filter (fun s => 4 + 3 * s.2.val ≤ 3 * s.1.val) := by
    apply Finset.filter_congr
    intro s _hs
    exact (tryL3_isSome_iff marketEnv s (by norm_num [marketEnv])
      (by norm_num [marketEnv])).trans
      (marketL3Cross_iff_index s)
  rw [hf]
  decide

/-- Every settling L0 seed in the inverted witness market realizes surplus `-1`. -/
theorem witnessL0TradeSurplus (s : Seed 3) (htrade : (tryL0 witnessEnv s).isSome) :
    simL0 witnessEnv s = -1 := by
  rw [simL0_eq_surplus_of_trade witnessEnv s htrade]
  norm_num [witnessEnv]

/-- Every settling L0 seed in the productive market realizes surplus `2`. -/
theorem marketL0TradeSurplus (s : Seed 3) (htrade : (tryL0 marketEnv s).isSome) :
    simL0 marketEnv s = 2 := by
  rw [simL0_eq_surplus_of_trade marketEnv s htrade]
  norm_num [marketEnv]

/-- Every settling L3 seed in the productive market realizes surplus `2`. -/
theorem marketL3TradeSurplus (s : Seed 3) (htrade : (tryL3 marketEnv s).isSome) :
    simL3 marketEnv s = 2 := by
  rw [simL3_eq_surplus_of_trade marketEnv s htrade]
  norm_num [marketEnv]

/-! ## Acceptance audit -/

#print axioms lo_le_gridPt
#print axioms gridPt_le_hi
#print axioms gridPt_mono_hi
#print axioms gridPt_mono_lo
#print axioms simL0_eq_surplus_of_trade
#print axioms simL3_eq_surplus_of_trade
#print axioms tryL0_isSome_iff
#print axioms tryL3_isSome_iff
#print axioms l0Cross_iff_index
#print axioms valuationChain
#print axioms surplusNonNeg
#print axioms realizedSurplusNonNeg
#print axioms simL3NonNeg
#print axioms efficiencyNonNeg
#print axioms l0NegWitness
#print axioms pointwiseFlagship
#print axioms l0Nonpos_inverted
#print axioms FSD_from_pointwise
#print axioms FSD_inverted
#print axioms l3LE_l0_productive
#print axioms FSD_productive
#print axioms expected_inverted
#print axioms expected_productive
#print axioms witnessGridFidelity
#print axioms witnessL0TradeCount
#print axioms witnessL3TradeCount
#print axioms marketL0TradeCount
#print axioms marketL3TradeCount
#print axioms witnessL0TradeSurplus
#print axioms marketL0TradeSurplus
#print axioms marketL3TradeSurplus

end ZIT
