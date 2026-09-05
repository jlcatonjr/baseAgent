import AgenticCapital.ZITOwnedProfits
import Mathlib.Algebra.BigOperators.Fin

/-!
# Abstract continuous-double-auction output interface (wave 5B)

This module deliberately does not model arrival order, time priority, or the
internal order-book transition system.  A protocol supplies a certified round
output.  The population results consume only that output, so the discharge
covers Jim's CDA harness and any other implementation producing the same
evidence-bearing interface.
-/

namespace ZIT

/-! ## B5.1: certified CDA outputs -/

/-- One executed CDA trade.  Invalid indices and uncertified spreads cannot be
represented: indices are `Fin`, and all market inequalities are fields. -/
structure CDATrade (env : MarketEnv) (P : Pop) where
  buyer : Fin P.length
  seller : Fin P.length
  price : ℚ
  bid : ℚ
  ask : ℚ
  ask_le_price : ask ≤ price
  price_le_bid : price ≤ bid
  bid_admissible : bid ≤ env.val P[buyer].lineage
  ask_admissible : env.cost P[seller].lineage ≤ ask

/-- The occurrence-level owner diary of a list of CDA trades. -/
def cdaOwners {env : MarketEnv} {P : Pop}
    (trades : List (CDATrade env P)) : List ℕ :=
  trades.flatMap fun t => [t.buyer.val, t.seller.val]

/--
A certified CDA round.  `oneUnit` is cross-side: an agent cannot occur twice
as buyer, twice as seller, or once on each side.  `capacity` is the finite
commons hypothesis used by the population theorem.
-/
structure CDARound (env : MarketEnv) (P : Pop) where
  trades : List (CDATrade env P)
  oneUnit : (cdaOwners trades).Nodup
  capacity : trades.length ≤ env.Q

/-! ## B5.2: identity-preserving population-order profits -/

def cdaBuyerGain (env : MarketEnv) (P : Pop) (t : CDATrade env P) : ℚ :=
  env.val P[t.buyer].lineage - t.price

def cdaSellerGain (env : MarketEnv) (P : Pop) (t : CDATrade env P) : ℚ :=
  t.price - env.cost P[t.seller].lineage

def cdaTradeSurplus (env : MarketEnv) (P : Pop) (t : CDATrade env P) : ℚ :=
  env.val P[t.buyer].lineage - env.cost P[t.seller].lineage

/-- The contribution of one executed trade to population position `i`. -/
def cdaContribution (env : MarketEnv) (P : Pop) (t : CDATrade env P)
    (i : Fin P.length) : ℚ :=
  (if i = t.buyer then cdaBuyerGain env P t else 0) +
    (if i = t.seller then cdaSellerGain env P t else 0)

/-- Population-order profits for an arbitrary list of certified trades. -/
def cdaProfitsFromTrades (env : MarketEnv) (P : Pop)
    (trades : List (CDATrade env P)) : List ℚ :=
  List.ofFn fun i => (trades.map fun t => cdaContribution env P t i).sum

/-- B5.2: the profit vector emitted by a certified CDA round. -/
def cdaProfits (env : MarketEnv) (P : Pop) (round : CDARound env P) : List ℚ :=
  cdaProfitsFromTrades env P round.trades

theorem cdaProfits_length (env : MarketEnv) (P : Pop) (round : CDARound env P) :
    (cdaProfits env P round).length = P.length := by
  simp [cdaProfits, cdaProfitsFromTrades]

theorem cdaBuyerGain_nonneg (env : MarketEnv) (P : Pop)
    (t : CDATrade env P) : 0 ≤ cdaBuyerGain env P t := by
  unfold cdaBuyerGain
  linarith [t.price_le_bid, t.bid_admissible]

theorem cdaSellerGain_nonneg (env : MarketEnv) (P : Pop)
    (t : CDATrade env P) : 0 ≤ cdaSellerGain env P t := by
  unfold cdaSellerGain
  linarith [t.ask_le_price, t.ask_admissible]

theorem cdaTradeSurplus_nonneg (env : MarketEnv) (P : Pop)
    (t : CDATrade env P) : 0 ≤ cdaTradeSurplus env P t := by
  unfold cdaTradeSurplus
  linarith [t.ask_le_price, t.price_le_bid,
    t.bid_admissible, t.ask_admissible]

private theorem cdaContribution_nonneg (env : MarketEnv) (P : Pop)
    (t : CDATrade env P) (i : Fin P.length) :
    0 ≤ cdaContribution env P t i := by
  unfold cdaContribution
  apply add_nonneg
  · split_ifs
    · exact cdaBuyerGain_nonneg env P t
    · exact le_rfl
  · split_ifs
    · exact cdaSellerGain_nonneg env P t
    · exact le_rfl

private theorem cdaProfitAt_nonneg (env : MarketEnv) (P : Pop)
    (trades : List (CDATrade env P)) (i : Fin P.length) :
    0 ≤ (trades.map fun t => cdaContribution env P t i).sum := by
  exact List.sum_nonneg fun _ hmem => by
    rcases List.mem_map.mp hmem with ⟨t, _ht, rfl⟩
    exact cdaContribution_nonneg env P t i

theorem cdaProfits_nonneg (env : MarketEnv) (P : Pop) (round : CDARound env P)
    {pi : ℚ} (hpi : pi ∈ cdaProfits env P round) : 0 ≤ pi := by
  have hall : ∀ x ∈ cdaProfits env P round, 0 ≤ x := by
    rw [cdaProfits, cdaProfitsFromTrades, List.forall_mem_ofFn_iff]
    intro i
    exact cdaProfitAt_nonneg env P round.trades i
  exact hall pi hpi

private theorem cdaContribution_sum (env : MarketEnv) (P : Pop)
    (t : CDATrade env P) :
    (List.ofFn fun i => cdaContribution env P t i).sum =
      cdaBuyerGain env P t + cdaSellerGain env P t := by
  rw [List.sum_ofFn]
  simp [cdaContribution, Finset.sum_add_distrib]

private theorem cdaProfitsFromTrades_sum (env : MarketEnv) (P : Pop)
    (trades : List (CDATrade env P)) :
    (cdaProfitsFromTrades env P trades).sum =
      (trades.map fun t => cdaTradeSurplus env P t).sum := by
  induction trades with
  | nil => simp [cdaProfitsFromTrades]
  | cons trade trades ih =>
      rw [cdaProfitsFromTrades]
      simp only [List.map_cons, List.sum_cons]
      rw [List.sum_ofFn, Finset.sum_add_distrib]
      rw [← List.sum_ofFn, cdaContribution_sum]
      rw [← List.sum_ofFn]
      change cdaBuyerGain env P trade + cdaSellerGain env P trade +
          (cdaProfitsFromTrades env P trades).sum = _
      rw [ih]
      simp [cdaTradeSurplus, cdaBuyerGain, cdaSellerGain]

/-- The CDA profit vector is exactly the sum of its identity-carrying trades. -/
theorem cdaProfits_sum_eq_tradeSurplus (env : MarketEnv) (P : Pop)
    (round : CDARound env P) :
    (cdaProfits env P round).sum =
      (round.trades.map fun t => cdaTradeSurplus env P t).sum := by
  exact cdaProfitsFromTrades_sum env P round.trades

theorem cdaTradeSurplus_le_band (env : MarketEnv) (P : Pop)
    (t : CDATrade env P) :
    cdaTradeSurplus env P t ≤ env.vMax - env.cMin := by
  exact sub_le_sub (env.hval P[t.buyer].lineage)
    (env.hcost P[t.seller].lineage)

theorem cdaProfits_cap (env : MarketEnv) (P : Pop) (round : CDARound env P) :
    (cdaProfits env P round).sum ≤
      (env.Q : ℚ) * (env.vMax - env.cMin) := by
  rw [cdaProfits_sum_eq_tradeSurplus]
  calc
    (round.trades.map fun t => cdaTradeSurplus env P t).sum ≤
        (round.trades.map fun _ => env.vMax - env.cMin).sum := by
      apply List.sum_le_sum
      intro t ht
      exact cdaTradeSurplus_le_band env P t
    _ = (round.trades.length : ℚ) * (env.vMax - env.cMin) := by simp
    _ ≤ (env.Q : ℚ) * (env.vMax - env.cMin) := by
      exact mul_le_mul_of_nonneg_right (by exact_mod_cast round.capacity)
        (sub_nonneg.mpr env.hband)

/-! ## B5.3: abstract-protocol discharge -/

/-- A CDA implementation at this altitude is precisely a certified-round producer. -/
abbrev CDAProtocol (env : MarketEnv) (nGrid : ℕ) :=
  ∀ (P : Pop), Seed nGrid → CDARound env P

/-- B5.3: every certified capacity-bounded CDA protocol is an IR institution. -/
def cdaInstitution (env : MarketEnv) (protocol : CDAProtocol env nGrid) :
    IRInstitution nGrid where
  Smax := (env.Q : ℚ) * (env.vMax - env.cMin)
  profits := fun P s => cdaProfits env P (protocol P s)
  len_eq := fun P s => cdaProfits_length env P (protocol P s)
  cap := fun P s => cdaProfits_cap env P (protocol P s)
  ir := fun P s _pi hpi => cdaProfits_nonneg env P (protocol P s) hpi

theorem carrying_capacity_CDA {nGrid : ℕ}
    (env : MarketEnv) (protocol : CDAProtocol env nGrid)
    (c σ : ℚ) (hc : 0 < c) (hσ : 0 < σ)
    (P0 : Pop) (seeds : ℕ → Seed nGrid) (hP0 : GoodPop P0) (T : ℕ) :
    c * (Finset.range T).sum (fun t =>
      (popSize (traj (cdaInstitution env protocol).toInstitution
        c σ P0 seeds (t + 1)) : ℚ)) ≤
      2 * (totalWealth P0 + (T : ℚ) *
        (cdaInstitution env protocol).Smax) := by
  exact carrying_capacity (cdaInstitution env protocol)
    c σ hc hσ P0 seeds hP0 T

theorem extinction_CDA {nGrid : ℕ}
    (env : MarketEnv) (protocol : CDAProtocol env nGrid)
    (c σ : ℚ) (hc : 0 < c) (hσ : 0 < σ)
    (hsub : (cdaInstitution env protocol).Smax < c)
    (P0 : Pop) (seeds : ℕ → Seed nGrid) (hP0 : GoodPop P0) :
    ∃ T : ℕ, (T : ℚ) ≤ totalWealth P0 /
          (c - (cdaInstitution env protocol).Smax) + 1 ∧
      Extinct (cdaInstitution env protocol).toInstitution c σ P0 seeds T ∧
      ∀ u, Extinct (cdaInstitution env protocol).toInstitution
        c σ P0 seeds (T + u) := by
  exact extinction (cdaInstitution env protocol)
    c σ hc hσ hsub P0 seeds hP0

/-! ## B5.4: why capacity is load-bearing -/

/-!
If `CDARound.capacity` is dropped, take `2n` distinct agents, pair the first
`n` with the last `n`, and certify every trade with
`ask = cost = cMin`, `bid = value = vMax`, and any price in the spread.
The owner list is still nodup, so the one-unit convention holds, but there are
`n` trades and total surplus is `n * (vMax - cMin)`.  As `n` is arbitrary,
no population-independent fixed ceiling exists when `vMax - cMin > 0`.
The following kernel-checked calculation is the arithmetic spine of that
family; the missing hypothesis in the uncapped interface is exactly the bound
on the length of this list.
-/

theorem uncapped_CDA_surplus_family (n : ℕ) (vMax cMin : ℚ) :
    (List.replicate n (vMax - cMin)).sum =
      (n : ℚ) * (vMax - cMin) := by
  simp

/-! ## Required wave-5 axiom audit -/

#print axioms cdaProfits_length
#print axioms cdaBuyerGain_nonneg
#print axioms cdaSellerGain_nonneg
#print axioms cdaTradeSurplus_nonneg
#print axioms cdaProfits_nonneg
#print axioms cdaProfits_sum_eq_tradeSurplus
#print axioms cdaTradeSurplus_le_band
#print axioms cdaProfits_cap
#print axioms cdaInstitution
#print axioms carrying_capacity_CDA
#print axioms extinction_CDA
#print axioms uncapped_CDA_surplus_family

end ZIT
