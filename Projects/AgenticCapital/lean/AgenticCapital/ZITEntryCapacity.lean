import AgenticCapital.ZITProfitWealth

/-!
# ZIT endogenous entry, exit, and carrying capacity (wave 3)

The institution is abstract in this wave.  It supplies one profit per live
position, an upper bound on realized surplus, and (in the L3 interface)
individual rationality.  Consequently the population theorems below are
institution-independent and cognition-independent.  Wave 4 will discharge
this interface for the concrete call auction.

There is one necessary one-symbol repair to the prose specification.  If an
agent with bankroll exactly `sigma` spawns under the proposed weak test
`sigma <= bankroll`, its retained parent has bankroll zero, contradicting the
required strict round-start invariant `GoodPop`.  The formal transition uses
`sigma < bankroll`: an agent spawns exactly when it can pay the spawn cost and
remain solvent.  This is the smallest repair, and it leaves every supplied
concrete trajectory unchanged.
-/

namespace ZIT

/-! ## D16: populations -/

abbrev Pop := List TraderState

def popSize (P : Pop) : Nat := P.length

def totalWealth (P : Pop) : Rat :=
  (P.map TraderState.bankroll).sum

/-! ## D17: abstract institutions -/

structure Institution (nGrid : Nat) where
  Smax : Rat
  profits : Pop -> Seed nGrid -> List Rat
  len_eq : ∀ P s, (profits P s).length = P.length
  cap : ∀ P s, (profits P s).sum <= Smax

structure IRInstitution (nGrid : Nat) extends Institution nGrid where
  ir : ∀ P s, ∀ pi ∈ profits P s, 0 <= pi

def realizedMarketSurplus {nGrid : Nat} (I : Institution nGrid)
    (P : Pop) (s : Seed nGrid) : Rat :=
  (I.profits P s).sum

/-! ## D18: the four round phases -/

def market {nGrid : Nat} (I : Institution nGrid) (P : Pop)
    (s : Seed nGrid) : Pop :=
  List.zipWith (fun a pi => a.withBankroll (a.bankroll + pi)) P (I.profits P s)

def rent (c : Rat) (P : Pop) : Pop :=
  P.map (fun a => a.withBankroll (a.bankroll - c))

def exit (P : Pop) : Pop :=
  P.filter (fun a => 0 < a.bankroll)

def spawnable (sigma : Rat) (a : TraderState) : Bool :=
  decide (sigma < a.bankroll)

def entryParents (sigma : Rat) (P : Pop) : Pop :=
  P.map fun a =>
    if spawnable sigma a then a.withBankroll (a.bankroll - sigma) else a

def entryChildren (sigma : Rat) (P : Pop) : Pop :=
  (P.filter (spawnable sigma)).map fun a =>
    { bankroll := sigma, lineage := a.lineage }

def entry (sigma : Rat) (P : Pop) : Pop :=
  entryParents sigma P ++ entryChildren sigma P

def step {nGrid : Nat} (I : Institution nGrid) (c sigma : Rat)
    (P : Pop) (s : Seed nGrid) : Pop :=
  entry sigma (exit (rent c (market I P s)))

/-! ## D19--D22: trajectories, survivor counts, and invariants -/

def traj {nGrid : Nat} (I : Institution nGrid) (c sigma : Rat)
    (P0 : Pop) (seeds : Nat -> Seed nGrid) : Nat -> Pop
  | 0 => P0
  | t + 1 => step I c sigma (traj I c sigma P0 seeds t) (seeds t)

@[simp] theorem traj_zero {nGrid : Nat} (I : Institution nGrid)
    (c sigma : Rat) (P0 : Pop) (seeds : Nat -> Seed nGrid) :
    traj I c sigma P0 seeds 0 = P0 := rfl

@[simp] theorem traj_succ {nGrid : Nat} (I : Institution nGrid)
    (c sigma : Rat) (P0 : Pop) (seeds : Nat -> Seed nGrid) (t : Nat) :
    traj I c sigma P0 seeds (t + 1) =
      step I c sigma (traj I c sigma P0 seeds t) (seeds t) := rfl

def survivors {nGrid : Nat} (I : Institution nGrid) (c sigma : Rat)
    (P0 : Pop) (seeds : Nat -> Seed nGrid) (t : Nat) : Nat :=
  (exit (rent c (market I (traj I c sigma P0 seeds t) (seeds t)))).length

def GoodPop (P : Pop) : Prop :=
  ∀ a ∈ P, 0 < a.bankroll

def Extinct {nGrid : Nat} (I : Institution nGrid) (c sigma : Rat)
    (P0 : Pop) (seeds : Nat -> Seed nGrid) (t : Nat) : Prop :=
  popSize (traj I c sigma P0 seeds t) = 0

def survives {nGrid : Nat} (pi : Seed nGrid -> Rat) (w0 c : Rat)
    (seeds : Nat -> Seed nGrid) (T : Nat) : Prop :=
  ∀ t ≤ T, 0 < wealth pi w0 c seeds t

/-! ## List accounting helpers -/

private theorem totalWealth_zipWith_add (P : Pop) (ps : List Rat)
    (hlen : ps.length = P.length) :
    totalWealth
        (List.zipWith (fun a pi => a.withBankroll (a.bankroll + pi)) P ps) =
      totalWealth P + ps.sum := by
  induction P generalizing ps with
  | nil =>
      have : ps = [] := List.length_eq_zero_iff.mp (by simpa using hlen)
      subst ps
      simp [totalWealth]
  | cons a P ih =>
      cases ps with
      | nil => simp at hlen
      | cons pi ps =>
          have hlen' : ps.length = P.length := by
            simp only [List.length_cons] at hlen
            omega
          change (a.bankroll + pi) +
              totalWealth
                (List.zipWith (fun a pi =>
                  a.withBankroll (a.bankroll + pi)) P ps) =
            a.bankroll + totalWealth P + (pi + ps.sum)
          rw [ih ps hlen']
          ring

private theorem good_zipWith_add (P : Pop) (ps : List Rat)
    (hlen : ps.length = P.length) (hP : GoodPop P)
    (hps : ∀ pi ∈ ps, 0 <= pi) :
    GoodPop
      (List.zipWith (fun a pi => a.withBankroll (a.bankroll + pi)) P ps) := by
  induction P generalizing ps with
  | nil => simp [GoodPop]
  | cons a P ih =>
      cases ps with
      | nil => simp at hlen
      | cons pi ps =>
          have hlen' : ps.length = P.length := by
            simp only [List.length_cons] at hlen
            omega
          have ha : 0 < a.bankroll := hP a (by simp)
          have hP' : GoodPop P := by
            intro b hb
            exact hP b (by simp [hb])
          have hpi : 0 <= pi := hps pi (by simp)
          have hps' : ∀ x ∈ ps, 0 <= x := by
            intro x hx
            exact hps x (by simp [hx])
          simp only [List.zipWith_cons_cons]
          intro b hb
          simp only [List.mem_cons] at hb
          rcases hb with rfl | hb
          · simpa [TraderState.withBankroll] using add_pos_of_pos_of_nonneg ha hpi
          · exact ih ps hlen' hP' hps' b hb

private theorem totalWealth_rent (c : Rat) (P : Pop) :
    totalWealth (rent c P) = totalWealth P - (P.length : Rat) * c := by
  induction P with
  | nil => simp [rent, totalWealth]
  | cons a P ih =>
      change (a.bankroll - c) + totalWealth (rent c P) =
        a.bankroll + totalWealth P - ((P.length + 1 : Nat) : Rat) * c
      rw [ih]
      push_cast
      ring

def removedCount (P : Pop) : Nat :=
  (P.filter (fun a => !(decide (0 < a.bankroll)))).length

private theorem removedCount_add_exit_length (P : Pop) :
    removedCount P + (exit P).length = P.length := by
  induction P with
  | nil => simp [removedCount, exit]
  | cons a P ih =>
      by_cases h : 0 < a.bankroll
      · simpa [removedCount, exit, h, Nat.add_assoc] using congrArg Nat.succ ih
      · simpa [removedCount, exit, h, Nat.add_assoc, Nat.add_comm,
          Nat.add_left_comm] using congrArg Nat.succ ih

private theorem exit_credit_general (c : Rat) (P : Pop)
    (hlower : ∀ a ∈ P, a.bankroll <= 0 -> -c <= a.bankroll) :
    totalWealth (exit P) <=
      totalWealth P + (removedCount P : Rat) * c := by
  induction P with
  | nil => simp [exit, totalWealth, removedCount]
  | cons a P ih =>
      have htail : ∀ b ∈ P, b.bankroll <= 0 -> -c <= b.bankroll := by
        intro b hb hnonpos
        exact hlower b (by simp [hb]) hnonpos
      have hi := ih htail
      by_cases hpos : 0 < a.bankroll
      · simp [exit, totalWealth, removedCount, hpos] at hi ⊢
        linarith
      · have hnonpos : a.bankroll <= 0 := le_of_not_gt hpos
        have ha := hlower a (by simp) hnonpos
        simp [exit, totalWealth, removedCount, hpos] at hi ⊢
        linarith

private theorem good_exit (P : Pop) : GoodPop (exit P) := by
  intro a ha
  simp only [exit, List.mem_filter] at ha
  exact of_decide_eq_true ha.2

private theorem good_entry (sigma : Rat) (hsigma : 0 < sigma) (P : Pop)
    (hP : GoodPop P) : GoodPop (entry sigma P) := by
  intro a ha
  simp only [entry, List.mem_append] at ha
  rcases ha with hparent | hchild
  · simp only [entryParents, List.mem_map] at hparent
    rcases hparent with ⟨b, hb, rfl⟩
    by_cases hspawn : sigma < b.bankroll
    · simp only [spawnable, hspawn, decide_true, if_true]
      change 0 < b.bankroll - sigma
      exact sub_pos.mpr hspawn
    · simp only [spawnable, hspawn, decide_false, Bool.false_eq]
      exact hP b hb
  · simp only [entryChildren, List.mem_map, List.mem_filter] at hchild
    rcases hchild with ⟨b, _hb, rfl⟩
    exact hsigma

private theorem totalWealth_nonneg_of_good (P : Pop) (hP : GoodPop P) :
    0 <= totalWealth P := by
  induction P with
  | nil => simp [totalWealth]
  | cons a P ih =>
      have ha : 0 < a.bankroll := hP a (by simp)
      have htail : GoodPop P := by
        intro b hb
        exact hP b (by simp [hb])
      simp [totalWealth]
      exact add_nonneg ha.le (ih htail)

/-! ## Required induction scaffold -/

/-- L-entry-conserve: spawning transfers wealth without creating it. -/
theorem entry_conserve (sigma : Rat) (P : Pop) :
    totalWealth (entry sigma P) = totalWealth P := by
  have hparts :
      totalWealth (entryParents sigma P) + totalWealth (entryChildren sigma P) =
        totalWealth P := by
    induction P with
    | nil => simp [entryParents, entryChildren, totalWealth]
    | cons a P ih =>
        by_cases hspawn : sigma < a.bankroll
        · simp [entryParents, entryChildren, totalWealth, spawnable, hspawn,
            TraderState.withBankroll] at ih ⊢
          linarith
        · simp [entryParents, entryChildren, totalWealth, spawnable, hspawn,
            TraderState.withBankroll] at ih ⊢
          linarith
  simpa [entry, totalWealth] using hparts

/-- L-spawn-rate: each survivor creates at most one child. -/
theorem spawn_rate (sigma : Rat) (P : Pop) :
    popSize (entry sigma P) <= 2 * P.length := by
  unfold popSize entry entryParents entryChildren
  simp only [List.length_append, List.length_map]
  have hfilter : (P.filter (spawnable sigma)).length <= P.length :=
    List.length_filter_le _ _
  omega

theorem market_length {nGrid : Nat} (I : Institution nGrid) (P : Pop)
    (s : Seed nGrid) : (market I P s).length = P.length := by
  simp [market, List.length_zipWith, I.len_eq]

theorem market_wealth {nGrid : Nat} (I : Institution nGrid) (P : Pop)
    (s : Seed nGrid) :
    totalWealth (market I P s) =
      totalWealth P + realizedMarketSurplus I P s := by
  unfold market realizedMarketSurplus
  exact totalWealth_zipWith_add P (I.profits P s) (I.len_eq P s)

theorem good_market {nGrid : Nat} (I : IRInstitution nGrid) (P : Pop)
    (s : Seed nGrid) (hP : GoodPop P) :
    GoodPop (market I.toInstitution P s) := by
  unfold market
  exact good_zipWith_add P (I.profits P s) (I.len_eq P s) hP (I.ir P s)

/-- L-exit-credit: discarded debt is bounded by one rent tick per removal. -/
theorem exit_credit {nGrid : Nat} (I : IRInstitution nGrid) (c : Rat)
    (P : Pop) (s : Seed nGrid) (hP : GoodPop P) :
    let R := rent c (market I.toInstitution P s)
    totalWealth (exit R) <=
      totalWealth R + (removedCount R : Rat) * c := by
  dsimp only
  apply exit_credit_general
  intro a ha hnonpos
  simp only [rent, List.mem_map] at ha
  rcases ha with ⟨b, hb, rfl⟩
  have hbpos : 0 < b.bankroll := good_market I P s hP b hb
  change -c <= b.bankroll - c
  linarith

/-- L-inv at one transition. -/
theorem good_step {nGrid : Nat} (I : IRInstitution nGrid) (c sigma : Rat)
    (hsigma : 0 < sigma) (P : Pop) (s : Seed nGrid) (_hP : GoodPop P) :
    GoodPop (step I.toInstitution c sigma P s) := by
  exact good_entry sigma hsigma _ (good_exit _)

/-- L-inv along the full trajectory. -/
theorem traj_good {nGrid : Nat} (I : IRInstitution nGrid) (c sigma : Rat)
    (hsigma : 0 < sigma) (P0 : Pop) (seeds : Nat -> Seed nGrid)
    (hP0 : GoodPop P0) (t : Nat) :
    GoodPop (traj I.toInstitution c sigma P0 seeds t) := by
  induction t with
  | zero => simpa using hP0
  | succ t ih =>
      exact good_step I c sigma hsigma _ (seeds t) ih

/-- L-W-nonneg: total trajectory wealth is nonnegative. -/
theorem traj_wealth_nonneg {nGrid : Nat} (I : IRInstitution nGrid)
    (c sigma : Rat) (hsigma : 0 < sigma) (P0 : Pop)
    (seeds : Nat -> Seed nGrid) (hP0 : GoodPop P0) (t : Nat) :
    0 <= totalWealth (traj I.toInstitution c sigma P0 seeds t) := by
  exact totalWealth_nonneg_of_good _ (traj_good I c sigma hsigma P0 seeds hP0 t)

/-- L-step-potential for one round. -/
theorem step_potential {nGrid : Nat} (I : IRInstitution nGrid) (c sigma : Rat)
    (P : Pop) (s : Seed nGrid) (hP : GoodPop P) :
    totalWealth (step I.toInstitution c sigma P s) <=
      totalWealth P + I.Smax -
        ((exit (rent c (market I.toInstitution P s))).length : Rat) * c := by
  let M := market I.toInstitution P s
  let R := rent c M
  let X := exit R
  have hentry : totalWealth (entry sigma X) = totalWealth X := entry_conserve sigma X
  have hexit : totalWealth X <= totalWealth R + (removedCount R : Rat) * c := by
    simpa [R, M] using exit_credit I c P s hP
  have hrent : totalWealth R = totalWealth M - (M.length : Rat) * c := by
    simpa [R] using totalWealth_rent c M
  have hmarket : totalWealth M =
      totalWealth P + realizedMarketSurplus I.toInstitution P s := by
    simpa [M] using market_wealth I.toInstitution P s
  have hcap : realizedMarketSurplus I.toInstitution P s <= I.Smax := I.cap P s
  have hcountNat : removedCount R + X.length = P.length := by
    calc
      removedCount R + X.length = R.length := removedCount_add_exit_length R
      _ = M.length := by simp [R, rent]
      _ = P.length := market_length I.toInstitution P s
  have hcountRat : (removedCount R : Rat) + (X.length : Rat) = (P.length : Rat) := by
    exact_mod_cast hcountNat
  have hMlenRat : (M.length : Rat) = (P.length : Rat) := by
    exact_mod_cast market_length I.toInstitution P s
  have hdebt : (removedCount R : Rat) * c =
      ((P.length : Rat) - (X.length : Rat)) * c := by
    rw [← hcountRat]
    ring
  change totalWealth (entry sigma X) <=
    totalWealth P + I.Smax - (X.length : Rat) * c
  rw [hentry]
  rw [hrent, hmarket] at hexit
  rw [hMlenRat, hdebt] at hexit
  linarith

/-- Trajectory form of L-step-potential. -/
theorem traj_step_potential {nGrid : Nat} (I : IRInstitution nGrid)
    (c sigma : Rat) (hsigma : 0 < sigma) (P0 : Pop)
    (seeds : Nat -> Seed nGrid) (hP0 : GoodPop P0) (t : Nat) :
    totalWealth (traj I.toInstitution c sigma P0 seeds (t + 1)) <=
      totalWealth (traj I.toInstitution c sigma P0 seeds t) + I.Smax -
        (survivors I.toInstitution c sigma P0 seeds t : Rat) * c := by
  exact step_potential I c sigma _ (seeds t)
    (traj_good I c sigma hsigma P0 seeds hP0 t)

/-- L-absorbing for one step from an empty population. -/
theorem step_empty {nGrid : Nat} (I : Institution nGrid) (c sigma : Rat)
    (s : Seed nGrid) : step I c sigma [] s = [] := by
  have hp : I.profits [] s = [] :=
    List.length_eq_zero_iff.mp (by simpa using I.len_eq [] s)
  simp [step, market, rent, exit, entry, entryParents, entryChildren, hp]

/-- L-absorbing on trajectories. -/
theorem absorbing {nGrid : Nat} (I : Institution nGrid) (c sigma : Rat)
    (P0 : Pop) (seeds : Nat -> Seed nGrid) (t : Nat)
    (ht : Extinct I c sigma P0 seeds t) :
    Extinct I c sigma P0 seeds (t + 1) := by
  unfold Extinct popSize at ht ⊢
  have hempty : traj I c sigma P0 seeds t = [] := List.length_eq_zero_iff.mp ht
  simp [traj_succ, hempty, step_empty]

theorem extinction_permanent {nGrid : Nat} (I : Institution nGrid)
    (c sigma : Rat) (P0 : Pop) (seeds : Nat -> Seed nGrid) (t u : Nat)
    (ht : Extinct I c sigma P0 seeds t) :
    Extinct I c sigma P0 seeds (t + u) := by
  induction u with
  | zero => simpa using ht
  | succ u ih =>
      rw [Nat.add_succ]
      exact absorbing I c sigma P0 seeds (t + u) ih

/-! ## E1: carrying-capacity bounds -/

private theorem potential_telescope {nGrid : Nat} (I : IRInstitution nGrid)
    (c sigma : Rat) (hsigma : 0 < sigma) (P0 : Pop)
    (seeds : Nat -> Seed nGrid) (hP0 : GoodPop P0) (T : Nat) :
    totalWealth (traj I.toInstitution c sigma P0 seeds T) +
        c * (Finset.range T).sum (fun t =>
          (survivors I.toInstitution c sigma P0 seeds t : Rat)) <=
      totalWealth P0 + (T : Rat) * I.Smax := by
  induction T with
  | zero => simp
  | succ T ih =>
      have hstep := traj_step_potential I c sigma hsigma P0 seeds hP0 T
      rw [Finset.sum_range_succ]
      push_cast
      nlinarith

/-- E1a: cumulative survivor rent is paid by initial wealth plus capped surplus. -/
theorem survivor_rent_bound {nGrid : Nat} (I : IRInstitution nGrid)
    (c sigma : Rat) (hsigma : 0 < sigma) (P0 : Pop)
    (seeds : Nat -> Seed nGrid) (hP0 : GoodPop P0) (T : Nat) :
    c * (Finset.range T).sum (fun t =>
        (survivors I.toInstitution c sigma P0 seeds t : Rat)) <=
      totalWealth P0 + (T : Rat) * I.Smax := by
  have htel := potential_telescope I c sigma hsigma P0 seeds hP0 T
  have hnonneg := traj_wealth_nonneg I c sigma hsigma P0 seeds hP0 T
  linarith

/-- E1b: the inclusive rounds `1,...,T` obey the factor-two carrying bound. -/
theorem carrying_capacity {nGrid : Nat} (I : IRInstitution nGrid)
    (c sigma : Rat) (hc : 0 < c) (hsigma : 0 < sigma) (P0 : Pop)
    (seeds : Nat -> Seed nGrid) (hP0 : GoodPop P0) (T : Nat) :
    c * (Finset.range T).sum (fun t =>
        (popSize (traj I.toInstitution c sigma P0 seeds (t + 1)) : Rat)) <=
      2 * (totalWealth P0 + (T : Rat) * I.Smax) := by
  have hpoint : ∀ t,
      (popSize (traj I.toInstitution c sigma P0 seeds (t + 1)) : Rat) <=
        2 * (survivors I.toInstitution c sigma P0 seeds t : Rat) := by
    intro t
    exact_mod_cast
      (spawn_rate sigma
        (exit (rent c
          (market I.toInstitution
            (traj I.toInstitution c sigma P0 seeds t) (seeds t)))))
  have hsum :
      (Finset.range T).sum (fun t =>
        (popSize (traj I.toInstitution c sigma P0 seeds (t + 1)) : Rat)) <=
        2 * (Finset.range T).sum (fun t =>
          (survivors I.toInstitution c sigma P0 seeds t : Rat)) := by
    calc
      _ <= (Finset.range T).sum (fun t =>
          2 * (survivors I.toInstitution c sigma P0 seeds t : Rat)) :=
        Finset.sum_le_sum fun t _ht => hpoint t
      _ = _ := by rw [Finset.mul_sum]
  have hrent := survivor_rent_bound I c sigma hsigma P0 seeds hP0 T
  nlinarith [mul_le_mul_of_nonneg_left hsum hc.le]

/-! ## E4: extinction below one rent tick of surplus -/

private theorem survivor_positive_of_later_nonextinct {nGrid : Nat}
    (I : Institution nGrid) (c sigma : Rat) (P0 : Pop)
    (seeds : Nat -> Seed nGrid) {t T : Nat} (ht : t < T)
    (hT : ¬Extinct I c sigma P0 seeds T) :
    1 <= survivors I c sigma P0 seeds t := by
  by_contra hsurv
  have hzero : survivors I c sigma P0 seeds t = 0 := by omega
  have hnext : Extinct I c sigma P0 seeds (t + 1) := by
    have hspawn := spawn_rate sigma
      (exit (rent c (market I (traj I c sigma P0 seeds t) (seeds t))))
    have hzero' :
        (exit (rent c
          (market I (traj I c sigma P0 seeds t) (seeds t)))).length = 0 := by
      simpa [survivors] using hzero
    rw [hzero'] at hspawn
    have hlen : popSize
        (entry sigma
          (exit (rent c
            (market I (traj I c sigma P0 seeds t) (seeds t))))) = 0 :=
      Nat.eq_zero_of_le_zero hspawn
    simpa [Extinct, traj_succ, step] using hlen
  have hle : t + 1 <= T := by omega
  have hperm := extinction_permanent I c sigma P0 seeds (t + 1)
    (T - (t + 1)) hnext
  have hadd : t + 1 + (T - (t + 1)) = T := Nat.add_sub_of_le hle
  exact hT (hadd ▸ hperm)

/-- E4: if capped surplus is below one rent tick, extinction occurs by the
floor bound and is permanent. -/
theorem extinction {nGrid : Nat} (I : IRInstitution nGrid)
    (c sigma : Rat) (hc : 0 < c) (hsigma : 0 < sigma)
    (hsub : I.Smax < c) (P0 : Pop) (seeds : Nat -> Seed nGrid)
    (hP0 : GoodPop P0) :
    exists T : Nat,
      (T : Rat) <= totalWealth P0 / (c - I.Smax) + 1 ∧
      Extinct I.toInstitution c sigma P0 seeds T ∧
      ∀ u : Nat, Extinct I.toInstitution c sigma P0 seeds (T + u) := by
  have hdelta : 0 < c - I.Smax := sub_pos.mpr hsub
  have hW : 0 <= totalWealth P0 := totalWealth_nonneg_of_good P0 hP0
  let q : Rat := totalWealth P0 / (c - I.Smax)
  let T : Nat := Nat.floor q + 1
  have hq : 0 <= q := div_nonneg hW hdelta.le
  have hbound : (T : Rat) <= q + 1 := by
    dsimp [T]
    push_cast
    simpa [add_comm] using add_le_add_right (Nat.floor_le hq) 1
  have hext : Extinct I.toInstitution c sigma P0 seeds T := by
    by_contra hnot
    have hsurv : ∀ t ∈ Finset.range T,
        (1 : Rat) <= (survivors I.toInstitution c sigma P0 seeds t : Rat) := by
      intro t ht
      exact_mod_cast survivor_positive_of_later_nonextinct
        I.toInstitution c sigma P0 seeds (Finset.mem_range.mp ht) hnot
    have hsum : (T : Rat) <= (Finset.range T).sum (fun t =>
          (survivors I.toInstitution c sigma P0 seeds t : Rat)) := by
      calc
        (T : Rat) = (Finset.range T).sum (fun _t => (1 : Rat)) := by simp
        _ <= _ := Finset.sum_le_sum hsurv
    have hrent := survivor_rent_bound I c sigma hsigma P0 seeds hP0 T
    have hbudget : (T : Rat) * (c - I.Smax) <= totalWealth P0 := by
      nlinarith [mul_le_mul_of_nonneg_left hsum hc.le]
    have hqLT : q < (T : Rat) := by
      dsimp [T]
      push_cast
      exact Nat.lt_floor_add_one q
    have htooLarge : totalWealth P0 < (T : Rat) * (c - I.Smax) := by
      rw [show totalWealth P0 = q * (c - I.Smax) by
        dsimp [q]
        field_simp]
      exact mul_lt_mul_of_pos_right hqLT hdelta
    linarith
  refine ⟨T, ?_, hext, ?_⟩
  · simpa [q] using hbound
  · intro u
    exact extinction_permanent I.toInstitution c sigma P0 seeds T u hext

/-! ## E5: the Alchian survival sandwich -/

private theorem wealth_lower_bound {nGrid : Nat} (pi : Seed nGrid -> Rat)
    (w0 c : Rat) (seeds : Nat -> Seed nGrid)
    (hpi : ∀ s, 0 <= pi s) (t : Nat) :
    w0 - (t : Rat) * c <= wealth pi w0 c seeds t := by
  induction t with
  | zero => simp
  | succ t ih =>
      rw [wealth_succ]
      push_cast
      nlinarith [hpi (seeds t)]

/-- E5a: nonnegative profit gives a deterministic survival floor. -/
theorem L3_survival_floor {nGrid : Nat} (pi : Seed nGrid -> Rat)
    (w0 c : Rat) (hc : 0 < c) (seeds : Nat -> Seed nGrid)
    (hpi : ∀ s, 0 <= pi s) (T : Nat)
    (hbudget : (T : Rat) * c < w0) :
    survives pi w0 c seeds T := by
  intro t ht
  have hcast : (t : Rat) <= (T : Rat) := by exact_mod_cast ht
  have htc : (t : Rat) * c <= (T : Rat) * c :=
    mul_le_mul_of_nonneg_right hcast hc.le
  have hlower := wealth_lower_bound pi w0 c seeds hpi t
  linarith

theorem L3_buyer_survival_floor {nGrid : Nat} (e : Env) (k w0 c : Rat)
    (hk : 0 <= k ∧ k <= 1) (hc : 0 < c)
    (seeds : Nat -> Seed nGrid) (T : Nat)
    (hbudget : (T : Rat) * c < w0) :
    survives (buyerProfitOfRound e k) w0 c seeds T := by
  exact L3_survival_floor _ w0 c hc seeds
    (buyerProfitOfRound_nonneg e k hk) T hbudget

theorem L3_seller_survival_floor {nGrid : Nat} (e : Env) (k w0 c : Rat)
    (hk : 0 <= k ∧ k <= 1) (hc : 0 < c)
    (seeds : Nat -> Seed nGrid) (T : Nat)
    (hbudget : (T : Rat) * c < w0) :
    survives (sellerProfitOfRound e k) w0 c seeds T := by
  exact L3_survival_floor _ w0 c hc seeds
    (sellerProfitOfRound_nonneg e k hk) T hbudget

/-- E5b: the designated L0 seller dies by round two, while either L3 role
with the same bankroll and rent survives through round seven. -/
theorem L0_early_death_witness :
    l0WealthS witnessEnv (1 / 2) (1 / 4) 2 witnessConstantStream 1 = 1 / 8 ∧
    l0WealthS witnessEnv (1 / 2) (1 / 4) 2 witnessConstantStream 2 = -7 / 4 ∧
    Bankrupt
      (l0WealthS witnessEnv (1 / 2) (1 / 4) 2 witnessConstantStream 2) := by
  norm_num [l0WealthS, wealth, l0SellerProfitOfRound, tryL0, l0Ask, l0Bid,
    gridPt, witnessEnv, l0SellerProfit, l0Price, Bankrupt, witnessConstantStream]

theorem L3_same_budget_survives_seven :
    survives (buyerProfitOfRound witnessEnv (1 / 2)) 2 (1 / 4)
        witnessConstantStream 7 ∧
      survives (sellerProfitOfRound witnessEnv (1 / 2)) 2 (1 / 4)
        witnessConstantStream 7 := by
  constructor
  · exact L3_buyer_survival_floor witnessEnv (1 / 2) 2 (1 / 4)
      (by norm_num) (by norm_num) witnessConstantStream 7 (by norm_num)
  · exact L3_seller_survival_floor witnessEnv (1 / 2) 2 (1 / 4)
      (by norm_num) (by norm_num) witnessConstantStream 7 (by norm_num)

/-! ## Concrete kernel cross-checks -/

def firstBonus : Pop -> List Rat
  | [] => []
  | _a :: P => 1 :: List.replicate P.length 0

def bonanza (nGrid : Nat) : IRInstitution nGrid where
  Smax := 1
  profits P _s := firstBonus P
  len_eq P _s := by cases P <;> simp [firstBonus]
  cap P _s := by cases P <;> simp [firstBonus]
  ir P _s pi hpi := by
    cases P with
    | nil => simp [firstBonus] at hpi
    | cons a P =>
        simp only [firstBonus, List.mem_cons] at hpi
        rcases hpi with rfl | hpi
        · norm_num
        · have hzero : pi = 0 := (List.mem_replicate.mp hpi).2
          subst pi
          norm_num

def noTrade (nGrid : Nat) : IRInstitution nGrid where
  Smax := 0
  profits P _s := List.replicate P.length 0
  len_eq P _s := by simp
  cap P _s := by simp
  ir P _s pi hpi := by
    have hzero : pi = 0 := (List.mem_replicate.mp hpi).2
    subst pi
    norm_num

def singletonInitial : Pop := [{ bankroll := 1, lineage := 0 }]

def zeroSeedStream : Nat -> Seed 3 :=
  fun _ => (⟨0, by decide⟩, ⟨0, by decide⟩)

theorem bonanza_trajectory_crosscheck :
    (traj (bonanza 3).toInstitution (1 / 4) 1 singletonInitial
        zeroSeedStream 1).map TraderState.bankroll = [3 / 4, 1] ∧
    (traj (bonanza 3).toInstitution (1 / 4) 1 singletonInitial
        zeroSeedStream 2).map TraderState.bankroll = [1 / 2, 3 / 4, 1] ∧
    (traj (bonanza 3).toInstitution (1 / 4) 1 singletonInitial
        zeroSeedStream 3).map TraderState.bankroll = [1 / 4, 1 / 2, 3 / 4, 1] := by
  norm_num [traj, step, market, rent, exit, entry, entryParents, entryChildren,
    spawnable, bonanza, firstBonus, List.replicate, singletonInitial, zeroSeedStream,
    TraderState.withBankroll]

theorem bonanza_size_crosscheck :
    popSize (traj (bonanza 3).toInstitution (1 / 4) 1 singletonInitial
        zeroSeedStream 1) = 2 ∧
    popSize (traj (bonanza 3).toInstitution (1 / 4) 1 singletonInitial
        zeroSeedStream 2) = 3 ∧
    popSize (traj (bonanza 3).toInstitution (1 / 4) 1 singletonInitial
        zeroSeedStream 3) = 4 := by
  norm_num [popSize, traj, step, market, rent, exit, entry, entryParents,
    entryChildren, spawnable, bonanza, firstBonus, List.replicate, singletonInitial,
    zeroSeedStream, TraderState.withBankroll]

theorem bonanza_capacity_crosscheck :
    (1 / 4 : Rat) *
        ((2 : Rat) + 3 + 4) <= 2 * ((1 : Rat) + 3 * 1) := by
  norm_num

theorem bonanza_lineage_crosscheck :
    ∀ a ∈ traj (bonanza 3).toInstitution (1 / 4) 1 singletonInitial
      zeroSeedStream 3, a.lineage = 0 := by
  norm_num [traj, step, market, rent, exit, entry, entryParents, entryChildren,
    spawnable, bonanza, firstBonus, List.replicate, singletonInitial, zeroSeedStream,
    TraderState.withBankroll]

theorem noTrade_extinction_crosscheck :
    popSize (traj (noTrade 3).toInstitution (1 / 4) 1 singletonInitial
        zeroSeedStream 4) = 0 ∧
    popSize (traj (noTrade 3).toInstitution (1 / 4) 1 singletonInitial
        zeroSeedStream 5) = 0 := by
  norm_num [popSize, traj, step, market, rent, exit, entry, entryParents,
    entryChildren, spawnable, noTrade, singletonInitial, zeroSeedStream,
    TraderState.withBankroll]

/-! ## Acceptance audit -/

#print axioms traj_zero
#print axioms traj_succ
#print axioms entry_conserve
#print axioms spawn_rate
#print axioms market_length
#print axioms market_wealth
#print axioms good_market
#print axioms exit_credit
#print axioms good_step
#print axioms traj_good
#print axioms traj_wealth_nonneg
#print axioms step_potential
#print axioms traj_step_potential
#print axioms step_empty
#print axioms absorbing
#print axioms extinction_permanent
#print axioms survivor_rent_bound
#print axioms carrying_capacity
#print axioms extinction
#print axioms L3_survival_floor
#print axioms L3_buyer_survival_floor
#print axioms L3_seller_survival_floor
#print axioms L0_early_death_witness
#print axioms L3_same_budget_survives_seven
#print axioms bonanza_trajectory_crosscheck
#print axioms bonanza_size_crosscheck
#print axioms bonanza_capacity_crosscheck
#print axioms bonanza_lineage_crosscheck
#print axioms noTrade_extinction_crosscheck

end ZIT
