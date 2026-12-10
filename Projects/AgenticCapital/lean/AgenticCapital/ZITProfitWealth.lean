import AgenticCapital.ZITSinglePair

/-!
# ZIT prices, individual profit, and wealth dynamics (wave 2)

This file extends the wave-1 single-pair API without restating D1--D8.

The accounting is induced-value accounting in the Gode--Sunder sense: buyer
profit is redemption value minus cash paid, while seller profit is cash
received minus cost.  A bankroll is cumulative profit minus cumulative rent,
and fitness is bankroll.  This is the accounting frame consumed by wave 3's
entry and exit dynamics.
-/

namespace ZIT

/-! ## D9: k-double-auction pricing -/

/-- Transaction price for a certified L3 match. -/
def price {e : Env} (k : ℚ) (m : Match e) : ℚ :=
  k * m.bid + (1 - k) * m.ask

/-- Transaction price for an unconstrained L0 match. -/
def l0Price {e : Env} (k : ℚ) (m : L0Match e) : ℚ :=
  k * m.bid + (1 - k) * m.ask

/-- The named equal-weight price for a certified L3 match. -/
def midpoint {e : Env} (m : Match e) : ℚ := price (1 / 2) m

/-- The named equal-weight price for an unconstrained L0 match. -/
def l0Midpoint {e : Env} (m : L0Match e) : ℚ := l0Price (1 / 2) m

/-! ## D10: individual induced-value profits -/

def buyerProfit {e : Env} (k : ℚ) (m : Match e) : ℚ :=
  e.vB - price k m

def sellerProfit {e : Env} (k : ℚ) (m : Match e) : ℚ :=
  price k m - e.vS

def l0BuyerProfit {e : Env} (k : ℚ) (m : L0Match e) : ℚ :=
  e.vB - l0Price k m

def l0SellerProfit {e : Env} (k : ℚ) (m : L0Match e) : ℚ :=
  l0Price k m - e.vS

/-! ## D11: trader state -/

/-- Wave 2's carrier for later population, entry, and lineage layers. -/
structure TraderState where
  bankroll : ℚ
  lineage : ℕ
deriving Repr, DecidableEq

/-- Change only the bankroll; the lineage label is inert in this wave. -/
def TraderState.withBankroll (a : TraderState) (w : ℚ) : TraderState :=
  { a with bankroll := w }

/-- The sole wave-2 theorem mentioning lineage: bankroll updates neglect it. -/
@[simp] theorem TraderState.withBankroll_lineage (a : TraderState) (w : ℚ) :
    (a.withBankroll w).lineage = a.lineage := rfl

/-! ## D12--D13: rent and the one-round map -/

/-- The binding positivity condition for a per-round rent charge. -/
def RentAdmissible (c : ℚ) : Prop := 0 < c

/-- Profit credited to the buyer in one L3 round; no trade credits zero. -/
def buyerProfitOfRound (e : Env) (k : ℚ) {n : ℕ} (s : Seed n) : ℚ :=
  match tryL3 e s with
  | some m => buyerProfit k m
  | none => 0

/-- Profit credited to the seller in one L3 round; no trade credits zero. -/
def sellerProfitOfRound (e : Env) (k : ℚ) {n : ℕ} (s : Seed n) : ℚ :=
  match tryL3 e s with
  | some m => sellerProfit k m
  | none => 0

/-- Profit credited to the buyer in one L0 round; no trade credits zero. -/
def l0BuyerProfitOfRound (e : Env) (k : ℚ) {n : ℕ} (s : Seed n) : ℚ :=
  match tryL0 e s with
  | some m => l0BuyerProfit k m
  | none => 0

/-- Profit credited to the seller in one L0 round; no trade credits zero. -/
def l0SellerProfitOfRound (e : Env) (k : ℚ) {n : ℕ} (s : Seed n) : ℚ :=
  match tryL0 e s with
  | some m => l0SellerProfit k m
  | none => 0

/-- Settled L3 surplus in one round; no trade realizes zero. -/
def roundSurplus (e : Env) {n : ℕ} (s : Seed n) : ℚ :=
  match tryL3 e s with
  | some m => surplus m
  | none => 0

/-- Settled L0 surplus in one round; no trade realizes zero. -/
def l0RoundSurplus (e : Env) {n : ℕ} (s : Seed n) : ℚ :=
  match tryL0 e s with
  | some m => l0Surplus m
  | none => 0

/-- One generic fixed-roster wealth update: credit profit, then charge rent. -/
def wealthStep {n : ℕ} (π : Seed n → ℚ) (c w : ℚ) (s : Seed n) : ℚ :=
  w + π s - c

def stepB (e : Env) (k c w : ℚ) {n : ℕ} (s : Seed n) : ℚ :=
  wealthStep (buyerProfitOfRound e k) c w s

def stepS (e : Env) (k c w : ℚ) {n : ℕ} (s : Seed n) : ℚ :=
  wealthStep (sellerProfitOfRound e k) c w s

def l0StepB (e : Env) (k c w : ℚ) {n : ℕ} (s : Seed n) : ℚ :=
  wealthStep (l0BuyerProfitOfRound e k) c w s

def l0StepS (e : Env) (k c w : ℚ) {n : ℕ} (s : Seed n) : ℚ :=
  wealthStep (l0SellerProfitOfRound e k) c w s

/-! ## D14: the polymorphic wealth process -/

/--
The reusable fixed-roster wealth recursion.  Its only institutional input is
the per-seed profit function `π`; later population layers reuse this recursion.
-/
def wealth {n : ℕ} (π : Seed n → ℚ) (w0 c : ℚ) (σ : ℕ → Seed n) : ℕ → ℚ
  | 0 => w0
  | t + 1 => wealth π w0 c σ t + π (σ t) - c

@[simp] theorem wealth_zero {n : ℕ} (π : Seed n → ℚ) (w0 c : ℚ)
    (σ : ℕ → Seed n) :
    wealth π w0 c σ 0 = w0 := rfl

@[simp] theorem wealth_succ {n : ℕ} (π : Seed n → ℚ) (w0 c : ℚ)
    (σ : ℕ → Seed n) (t : ℕ) :
    wealth π w0 c σ (t + 1) = wealth π w0 c σ t + π (σ t) - c := rfl

def wealthB (e : Env) (k c w0 : ℚ) {n : ℕ} (σ : ℕ → Seed n) (t : ℕ) : ℚ :=
  wealth (buyerProfitOfRound e k) w0 c σ t

def wealthS (e : Env) (k c w0 : ℚ) {n : ℕ} (σ : ℕ → Seed n) (t : ℕ) : ℚ :=
  wealth (sellerProfitOfRound e k) w0 c σ t

def l0WealthB (e : Env) (k c w0 : ℚ) {n : ℕ} (σ : ℕ → Seed n) (t : ℕ) : ℚ :=
  wealth (l0BuyerProfitOfRound e k) w0 c σ t

def l0WealthS (e : Env) (k c w0 : ℚ) {n : ℕ} (σ : ℕ → Seed n) (t : ℕ) : ℚ :=
  wealth (l0SellerProfitOfRound e k) w0 c σ t

/-! ## D15: solvency predicates -/

def Solvent (w : ℚ) : Prop := 0 < w

def Bankrupt (w : ℚ) : Prop := w ≤ 0

/-! ## P1: transaction prices stay in the crossed spread -/

theorem price_in_spread {e : Env} (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1) (m : Match e) :
    m.ask ≤ price k m ∧ price k m ≤ m.bid := by
  have hgap : 0 ≤ m.bid - m.ask := sub_nonneg.mpr m.cross
  constructor
  · apply sub_nonneg.mp
    calc
      0 ≤ k * (m.bid - m.ask) := mul_nonneg hk.1 hgap
      _ = price k m - m.ask := by unfold price; ring
  · apply sub_nonneg.mp
    calc
      0 ≤ (1 - k) * (m.bid - m.ask) :=
        mul_nonneg (sub_nonneg.mpr hk.2) hgap
      _ = m.bid - price k m := by unfold price; ring

theorem l0_price_in_spread {e : Env} (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1)
    (m : L0Match e) :
    m.ask ≤ l0Price k m ∧ l0Price k m ≤ m.bid := by
  have hgap : 0 ≤ m.bid - m.ask := sub_nonneg.mpr m.cross
  constructor
  · apply sub_nonneg.mp
    calc
      0 ≤ k * (m.bid - m.ask) := mul_nonneg hk.1 hgap
      _ = l0Price k m - m.ask := by unfold l0Price; ring
  · apply sub_nonneg.mp
    calc
      0 ≤ (1 - k) * (m.bid - m.ask) :=
        mul_nonneg (sub_nonneg.mpr hk.2) hgap
      _ = m.bid - l0Price k m := by unfold l0Price; ring

/-! ## P2: conservation of realized surplus -/

theorem conservation {e : Env} (k : ℚ) (m : Match e) :
    buyerProfit k m + sellerProfit k m = surplus m := by
  unfold buyerProfit sellerProfit surplus
  ring

theorem l0_conservation {e : Env} (k : ℚ) (m : L0Match e) :
    l0BuyerProfit k m + l0SellerProfit k m = l0Surplus m := by
  unfold l0BuyerProfit l0SellerProfit l0Surplus
  ring

theorem round_conservation {n : ℕ} (e : Env) (k : ℚ) (s : Seed n) :
    buyerProfitOfRound e k s + sellerProfitOfRound e k s = roundSurplus e s := by
  cases h : tryL3 e s with
  | none => simp [buyerProfitOfRound, sellerProfitOfRound, roundSurplus, h]
  | some m =>
      simpa [buyerProfitOfRound, sellerProfitOfRound, roundSurplus, h] using
        conservation k m

theorem l0_round_conservation {n : ℕ} (e : Env) (k : ℚ) (s : Seed n) :
    l0BuyerProfitOfRound e k s + l0SellerProfitOfRound e k s = l0RoundSurplus e s := by
  cases h : tryL0 e s with
  | none => simp [l0BuyerProfitOfRound, l0SellerProfitOfRound, l0RoundSurplus, h]
  | some m =>
      simpa [l0BuyerProfitOfRound, l0SellerProfitOfRound, l0RoundSurplus, h] using
        l0_conservation k m

theorem roundSurplus_eq_simL3 {n : ℕ} (e : Env) (s : Seed n) :
    roundSurplus e s = simL3 e s := by
  cases h : tryL3 e s with
  | none => simp [roundSurplus, simL3, traceL3, realizedSurplus, h]
  | some m => simp [roundSurplus, simL3, traceL3, realizedSurplus, h]

theorem l0RoundSurplus_eq_simL0 {n : ℕ} (e : Env) (s : Seed n) :
    l0RoundSurplus e s = simL0 e s := by
  cases h : tryL0 e s with
  | none => simp [l0RoundSurplus, simL0, h]
  | some m => simp [l0RoundSurplus, simL0, h]

/-! ## P3: L3 individual rationality -/

theorem L3_individual_rationality {e : Env} (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1)
    (m : Match e) :
    0 ≤ buyerProfit k m ∧ 0 ≤ sellerProfit k m := by
  have hp := price_in_spread k hk m
  have hb : m.bid ≤ e.vB := m.hb
  have hs : e.vS ≤ m.ask := m.hs
  constructor
  · unfold buyerProfit
    linarith
  · unfold sellerProfit
    linarith

theorem buyerProfitOfRound_nonneg {n : ℕ} (e : Env) (k : ℚ)
    (hk : 0 ≤ k ∧ k ≤ 1) (s : Seed n) :
    0 ≤ buyerProfitOfRound e k s := by
  cases h : tryL3 e s with
  | none => simp [buyerProfitOfRound, h]
  | some m =>
      simpa [buyerProfitOfRound, h] using (L3_individual_rationality k hk m).1

theorem sellerProfitOfRound_nonneg {n : ℕ} (e : Env) (k : ℚ)
    (hk : 0 ≤ k ∧ k ≤ 1) (s : Seed n) :
    0 ≤ sellerProfitOfRound e k s := by
  cases h : tryL3 e s with
  | none => simp [sellerProfitOfRound, h]
  | some m =>
      simpa [sellerProfitOfRound, h] using (L3_individual_rationality k hk m).2

/-! ## P4: an explicit L0 negative-profit witness -/

theorem L0_negative_profit_witness :
    let s : Seed 3 := (⟨1, by decide⟩, ⟨0, by decide⟩)
    (tryL0 witnessEnv s).map (fun m => l0SellerProfit (1 / 2) m) = some (-13 / 8) ∧
      (-13 / 8 : ℚ) < 0 := by
  norm_num [tryL0, l0Bid, l0Ask, gridPt, witnessEnv, l0SellerProfit, l0Price]

/-! ## W1: the two-trader aggregate wealth law -/

/-- Institution-independent two-account conservation telescope. -/
theorem wealth_pair_law {n : ℕ} (πB πS rs : Seed n → ℚ)
    (hconserve : ∀ s, πB s + πS s = rs s)
    (w0B w0S c : ℚ) (σ : ℕ → Seed n) (T : ℕ) :
    wealth πB w0B c σ T + wealth πS w0S c σ T =
      w0B + w0S + (Finset.range T).sum (fun t => rs (σ t)) -
        (2 : ℚ) * (T : ℚ) * c := by
  induction T with
  | zero => simp
  | succ T ih =>
      rw [wealth_succ, wealth_succ]
      calc
        wealth πB w0B c σ T + πB (σ T) - c +
              (wealth πS w0S c σ T + πS (σ T) - c) =
            (wealth πB w0B c σ T + wealth πS w0S c σ T) +
              (πB (σ T) + πS (σ T)) - 2 * c := by ring
        _ = (w0B + w0S + (Finset.range T).sum (fun t => rs (σ t)) -
              (2 : ℚ) * (T : ℚ) * c) + rs (σ T) - 2 * c := by
            rw [ih, hconserve (σ T)]
        _ = w0B + w0S + (Finset.range T).sum (fun t => rs (σ t)) + rs (σ T) -
              (2 : ℚ) * ((T + 1 : ℕ) : ℚ) * c := by
            push_cast
            ring
        _ = w0B + w0S + (Finset.range (T + 1)).sum (fun t => rs (σ t)) -
              (2 : ℚ) * ((T + 1 : ℕ) : ℚ) * c := by
            rw [Finset.sum_range_succ]
            ring

/-- W1 for the certified L3 regime; `2` is visibly the fixed trader count. -/
theorem pair_wealth_law {n : ℕ} (e : Env) (k c w0B w0S : ℚ)
    (σ : ℕ → Seed n) (T : ℕ) :
    wealthB e k c w0B σ T + wealthS e k c w0S σ T =
      w0B + w0S + (Finset.range T).sum (fun t => roundSurplus e (σ t)) -
        (2 : ℚ) * (T : ℚ) * c := by
  unfold wealthB wealthS
  exact wealth_pair_law _ _ _ (round_conservation e k) w0B w0S c σ T

/-- W1 for the unconstrained L0 regime. -/
theorem l0_pair_wealth_law {n : ℕ} (e : Env) (k c w0B w0S : ℚ)
    (σ : ℕ → Seed n) (T : ℕ) :
    l0WealthB e k c w0B σ T + l0WealthS e k c w0S σ T =
      w0B + w0S + (Finset.range T).sum (fun t => l0RoundSurplus e (σ t)) -
        (2 : ℚ) * (T : ℚ) * c := by
  unfold l0WealthB l0WealthS
  exact wealth_pair_law _ _ _ (l0_round_conservation e k) w0B w0S c σ T

/-! ## W2: L3 drawdown and solvency overshoot bounds -/

theorem wealth_drawdown_bound {n : ℕ} (π : Seed n → ℚ) (w0 c : ℚ)
    (σ : ℕ → Seed n) (t : ℕ) (hπ : ∀ s, 0 ≤ π s) :
    wealth π w0 c σ (t + 1) ≥ wealth π w0 c σ t - c := by
  rw [wealth_succ]
  linarith [hπ (σ t)]

theorem L3_drawdown_bound {n : ℕ} (e : Env) (k c w0B w0S : ℚ)
    (hk : 0 ≤ k ∧ k ≤ 1) (σ : ℕ → Seed n) (t : ℕ) :
    wealthB e k c w0B σ (t + 1) ≥ wealthB e k c w0B σ t - c ∧
      wealthS e k c w0S σ (t + 1) ≥ wealthS e k c w0S σ t - c := by
  constructor
  · unfold wealthB
    exact wealth_drawdown_bound _ _ _ _ _ (buyerProfitOfRound_nonneg e k hk)
  · unfold wealthS
    exact wealth_drawdown_bound _ _ _ _ _ (sellerProfitOfRound_nonneg e k hk)

theorem wealth_solvency_overshoot {n : ℕ} (π : Seed n → ℚ) (w0 c : ℚ)
    (σ : ℕ → Seed n) (t : ℕ) (hπ : ∀ s, 0 ≤ π s)
    (hsolv : Solvent (wealth π w0 c σ t)) :
    wealth π w0 c σ (t + 1) > -c := by
  have hdraw := wealth_drawdown_bound π w0 c σ t hπ
  unfold Solvent at hsolv
  linarith

theorem L3_solvency_overshoot {n : ℕ} (e : Env) (k c w0B w0S : ℚ)
    (hk : 0 ≤ k ∧ k ≤ 1) (σ : ℕ → Seed n) (t : ℕ)
    (hB : Solvent (wealthB e k c w0B σ t))
    (hS : Solvent (wealthS e k c w0S σ t)) :
    wealthB e k c w0B σ (t + 1) > -c ∧
      wealthS e k c w0S σ (t + 1) > -c := by
  constructor
  · unfold wealthB at hB ⊢
    exact wealth_solvency_overshoot _ _ _ _ _ (buyerProfitOfRound_nonneg e k hk) hB
  · unfold wealthS at hS ⊢
    exact wealth_solvency_overshoot _ _ _ _ _ (sellerProfitOfRound_nonneg e k hk) hS

/-! ## W3: exact starvation time -/

theorem wealth_eq_linear_of_zero_profit {n : ℕ} (π : Seed n → ℚ) (w0 c : ℚ)
    (σ : ℕ → Seed n) (hzero : ∀ t, π (σ t) = 0) (t : ℕ) :
    wealth π w0 c σ t = w0 - (t : ℚ) * c := by
  induction t with
  | zero => simp
  | succ t ih =>
      rw [wealth_succ, ih, hzero t]
      push_cast
      ring

theorem starvation_time {n : ℕ} (π : Seed n → ℚ) (w0 c : ℚ)
    (σ : ℕ → Seed n) (hzero : ∀ t, π (σ t) = 0) (t : ℕ) :
    wealth π w0 c σ t = w0 - (t : ℚ) * c ∧
      (Bankrupt (wealth π w0 c σ t) ↔ w0 ≤ (t : ℚ) * c) := by
  have hw := wealth_eq_linear_of_zero_profit π w0 c σ hzero t
  constructor
  · exact hw
  · rw [hw]
    unfold Bankrupt
    constructor <;> intro h <;> linarith

theorem L3_starvation_time {n : ℕ} (e : Env) (k w0 c : ℚ)
    (σ : ℕ → Seed n) (hnoTrade : ∀ t, tryL3 e (σ t) = none) (t : ℕ) :
    wealthB e k c w0 σ t = w0 - (t : ℚ) * c ∧
      (Bankrupt (wealthB e k c w0 σ t) ↔ w0 ≤ (t : ℚ) * c) := by
  unfold wealthB
  apply starvation_time
  intro u
  simp [buyerProfitOfRound, hnoTrade u]

theorem L0_starvation_time {n : ℕ} (e : Env) (k w0 c : ℚ)
    (σ : ℕ → Seed n) (hnoTrade : ∀ t, tryL0 e (σ t) = none) (t : ℕ) :
    l0WealthB e k c w0 σ t = w0 - (t : ℚ) * c ∧
      (Bankrupt (l0WealthB e k c w0 σ t) ↔ w0 ≤ (t : ℚ) * c) := by
  unfold l0WealthB
  apply starvation_time
  intro u
  simp [l0BuyerProfitOfRound, hnoTrade u]

/-! ## W4: explicit L0 profit floors -/

theorem L0_profit_floors {e : Env} (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1)
    (m : L0Match e) (hask : 0 ≤ m.ask) (hbid : m.bid ≤ e.pmax) :
    e.vB - e.pmax ≤ l0BuyerProfit k m ∧ -e.vS ≤ l0SellerProfit k m := by
  have hp := l0_price_in_spread k hk m
  constructor
  · unfold l0BuyerProfit
    linarith
  · unfold l0SellerProfit
    linarith

/-! ## Kernel-checked concrete accounting cross-checks -/

theorem witnessL0AccountingCrosscheck :
    let s : Seed 3 := (⟨1, by decide⟩, ⟨0, by decide⟩)
    (tryL0 witnessEnv s).map (fun m => l0Price (1 / 2) m) = some (3 / 8) ∧
    (tryL0 witnessEnv s).map (fun m => l0BuyerProfit (1 / 2) m) = some (5 / 8) ∧
    (tryL0 witnessEnv s).map (fun m => l0SellerProfit (1 / 2) m) = some (-13 / 8) ∧
    (tryL0 witnessEnv s).map
        (fun m => l0BuyerProfit (1 / 2) m + l0SellerProfit (1 / 2) m) = some (-1) ∧
    tryL3 witnessEnv s = none := by
  norm_num [tryL0, tryL3, l0Bid, l0Ask, l3Bid, l3Ask, gridPt, witnessEnv,
    l0Price, l0BuyerProfit, l0SellerProfit]

theorem marketSeed20AccountingCrosscheck :
    let s : Seed 3 := (⟨2, by decide⟩, ⟨0, by decide⟩)
    (tryL0 marketEnv s).map (fun m => m.bid) = some 2 ∧
    (tryL0 marketEnv s).map (fun m => m.ask) = some 0 ∧
    (tryL0 marketEnv s).map (fun m => l0Price (1 / 2) m) = some 1 ∧
    (tryL0 marketEnv s).map (fun m => l0BuyerProfit (1 / 2) m) = some 2 ∧
    (tryL0 marketEnv s).map (fun m => l0SellerProfit (1 / 2) m) = some 0 ∧
    (tryL0 marketEnv s).map
        (fun m => l0BuyerProfit (1 / 2) m + l0SellerProfit (1 / 2) m) = some 2 := by
  norm_num [tryL0, l0Bid, l0Ask, gridPt, marketEnv, l0Price, l0BuyerProfit,
    l0SellerProfit]

theorem marketSeed30AccountingCrosscheck :
    let s : Seed 3 := (⟨3, by decide⟩, ⟨0, by decide⟩)
    (tryL0 marketEnv s).map (fun m => m.bid) = some 3 ∧
    (tryL0 marketEnv s).map (fun m => m.ask) = some 0 ∧
    (tryL0 marketEnv s).map (fun m => l0Price (1 / 2) m) = some (3 / 2) ∧
    (tryL0 marketEnv s).map (fun m => l0BuyerProfit (1 / 2) m) = some (3 / 2) ∧
    (tryL0 marketEnv s).map (fun m => l0SellerProfit (1 / 2) m) = some (1 / 2) ∧
    (tryL0 marketEnv s).map
        (fun m => l0BuyerProfit (1 / 2) m + l0SellerProfit (1 / 2) m) = some 2 := by
  norm_num [tryL0, l0Bid, l0Ask, gridPt, marketEnv, l0Price, l0BuyerProfit,
    l0SellerProfit]

/-- The finite `n = 3` fact underlying the stream-independent wealth check. -/
theorem witnessEnv_no_L3_round : ∀ s : Seed 3, tryL3 witnessEnv s = none := by
  intro s
  have hbid : l3Bid witnessEnv 3 s.1 ≤ 1 :=
    gridPt_le_hi 3 s.1 (by norm_num [witnessEnv])
  have hask : 2 ≤ l3Ask witnessEnv 3 s.2 :=
    lo_le_gridPt 3 s.2 (by norm_num [witnessEnv])
  have hcross : ¬l3Ask witnessEnv 3 s.2 ≤ l3Bid witnessEnv 3 s.1 := by
    intro h
    linarith
  simp [tryL3, hcross]

/-- Four rent ticks exhaust either L3 bankroll, independently of the seed stream. -/
theorem witnessL3WealthSanity (σ : ℕ → Seed 3) :
    wealthB witnessEnv (1 / 2) (1 / 4) 1 σ 4 = 0 ∧
      wealthS witnessEnv (1 / 2) (1 / 4) 1 σ 4 = 0 := by
  constructor
  · unfold wealthB
    rw [wealth_eq_linear_of_zero_profit]
    · norm_num
    · intro t
      simp [buyerProfitOfRound, witnessEnv_no_L3_round (σ t)]
  · unfold wealthS
    rw [wealth_eq_linear_of_zero_profit]
    · norm_num
    · intro t
      simp [sellerProfitOfRound, witnessEnv_no_L3_round (σ t)]

def witnessConstantStream : ℕ → Seed 3 :=
  fun _ => (⟨1, by decide⟩, ⟨0, by decide⟩)

/-- A direct kernel computation of the four-round wealth sanity check. -/
theorem witnessL3WealthSanityCrosscheck :
    wealthB witnessEnv (1 / 2) (1 / 4) 1 witnessConstantStream 4 = 0 ∧
      wealthS witnessEnv (1 / 2) (1 / 4) 1 witnessConstantStream 4 = 0 := by
  exact witnessL3WealthSanity witnessConstantStream

/-! ## Acceptance audit -/

#print axioms TraderState.withBankroll_lineage
#print axioms wealth_zero
#print axioms wealth_succ
#print axioms price_in_spread
#print axioms l0_price_in_spread
#print axioms conservation
#print axioms l0_conservation
#print axioms round_conservation
#print axioms l0_round_conservation
#print axioms roundSurplus_eq_simL3
#print axioms l0RoundSurplus_eq_simL0
#print axioms L3_individual_rationality
#print axioms buyerProfitOfRound_nonneg
#print axioms sellerProfitOfRound_nonneg
#print axioms L0_negative_profit_witness
#print axioms wealth_pair_law
#print axioms pair_wealth_law
#print axioms l0_pair_wealth_law
#print axioms wealth_drawdown_bound
#print axioms L3_drawdown_bound
#print axioms wealth_solvency_overshoot
#print axioms L3_solvency_overshoot
#print axioms wealth_eq_linear_of_zero_profit
#print axioms starvation_time
#print axioms L3_starvation_time
#print axioms L0_starvation_time
#print axioms L0_profit_floors
#print axioms witnessL0AccountingCrosscheck
#print axioms marketSeed20AccountingCrosscheck
#print axioms marketSeed30AccountingCrosscheck
#print axioms witnessEnv_no_L3_round
#print axioms witnessL3WealthSanity
#print axioms witnessL3WealthSanityCrosscheck

end ZIT
