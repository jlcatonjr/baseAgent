import AgenticCapital.ZITEntryCapacity

/-!
# ZIT call-auction institution (wave 4)

Order books are `Multiset ℚ`, and matchings are sub-multiset selections.  This
is deliberate: the upstream Agda `greedy-optimal` postulate was false precisely
because its alternative ask list was unrelated to the actual asks; over
multisets that defect is inexpressible.

The experimental harness must use this same breakeven-prefix, uniform k-price,
capacity-`Q` convention.  A simulation deviation is an explicit interface
fence, never a silent change of institution.
-/

namespace ZIT

/-! ## D23: multiset order books -/

abbrev Bids := Multiset ℚ
abbrev Asks := Multiset ℚ

def ascSort (M : Multiset ℚ) : List ℚ := M.sort (· ≤ ·)
def descSort (M : Multiset ℚ) : List ℚ := M.sort (· ≥ ·)

def bidsDesc (B : Bids) : List ℚ := descSort B
def asksAsc (A : Asks) : List ℚ := ascSort A
def asksDesc (A : Asks) : List ℚ := descSort A

theorem ascSort_sorted (M : Multiset ℚ) : (ascSort M).Pairwise (· ≤ ·) := by
  exact Multiset.pairwise_sort M (· ≤ ·)

theorem descSort_sorted (M : Multiset ℚ) : (descSort M).Pairwise (· ≥ ·) := by
  exact Multiset.pairwise_sort M (· ≥ ·)

theorem asksAsc_sorted (A : Asks) : (asksAsc A).Pairwise (· ≤ ·) :=
  ascSort_sorted A

theorem bidsDesc_sorted (B : Bids) : (bidsDesc B).Pairwise (· ≥ ·) :=
  descSort_sorted B

theorem asksDesc_sorted (A : Asks) : (asksDesc A).Pairwise (· ≥ ·) :=
  descSort_sorted A

@[simp] theorem coe_ascSort (M : Multiset ℚ) : (↑(ascSort M) : Multiset ℚ) = M := by
  exact Multiset.sort_eq M (· ≤ ·)

@[simp] theorem coe_descSort (M : Multiset ℚ) : (↑(descSort M) : Multiset ℚ) = M := by
  exact Multiset.sort_eq M (· ≥ ·)

/-! ## D24: breakeven prefix -/

def bookPairs (B : Bids) (A : Asks) : List (ℚ × ℚ) :=
  List.zip (bidsDesc B) (asksAsc A)

def crosses (p : ℚ × ℚ) : Prop := p.2 ≤ p.1

instance instDecidableCrosses (p : ℚ × ℚ) : Decidable (crosses p) := by
  unfold crosses
  infer_instance

def mstar (B : Bids) (A : Asks) : ℕ :=
  ((bookPairs B A).takeWhile (fun p => decide (crosses p))).length

private theorem takeWhile_index_iff_of_prefixClosed
    {α : Type*} (P : α → Prop) [DecidablePred P] (l : List α)
    (hclosed : ∀ {i j : ℕ} (hi : i < l.length) (hj : j < l.length),
      i ≤ j → P l[j] → P l[i])
    {i : ℕ} (hi : i < l.length) :
    i < (l.takeWhile (fun x => decide (P x))).length ↔ P l[i] := by
  induction l generalizing i with
  | nil => simp at hi
  | cons a l ih =>
      cases i with
      | zero =>
          by_cases ha : P a <;> simp [ha]
      | succ i =>
          have hi' : i < l.length := by simpa using hi
          by_cases ha : P a
          · have hclosed' : ∀ {p q : ℕ} (hp : p < l.length) (hq : q < l.length),
                p ≤ q → P l[q] → P l[p] := by
              intro p q hp hq hpq hqP
              exact hclosed (i := p + 1) (j := q + 1) (by simpa using hp)
                (by simpa using hq) (Nat.succ_le_succ hpq) (by simpa using hqP)
            simpa [ha] using ih hclosed' hi'
          · have hnot : ¬P l[i] := by
              intro hPi
              apply ha
              exact hclosed (i := 0) (j := i + 1) (by simp)
                (by simpa using hi') (Nat.zero_le _) (by simpa using hPi)
            simp [ha, hnot]

private theorem bookPairs_cross_prefixClosed (B : Bids) (A : Asks) :
    ∀ {i j : ℕ} (hi : i < (bookPairs B A).length)
      (hj : j < (bookPairs B A).length),
      i ≤ j → crosses (bookPairs B A)[j] → crosses (bookPairs B A)[i] := by
  intro i j hi hj hij hjcross
  have hiB : i < (bidsDesc B).length := by
    exact hi.trans_le (by simp [bookPairs, List.length_zip])
  have hjB : j < (bidsDesc B).length := by
    exact hj.trans_le (by simp [bookPairs, List.length_zip])
  have hiA : i < (asksAsc A).length := by
    exact hi.trans_le (by simp [bookPairs, List.length_zip])
  have hjA : j < (asksAsc A).length := by
    exact hj.trans_le (by simp [bookPairs, List.length_zip])
  have hb : (bidsDesc B)[j] ≤ (bidsDesc B)[i] :=
    (bidsDesc_sorted B).rel_get_of_le (a := ⟨i, hiB⟩) (b := ⟨j, hjB⟩) hij
  have ha : (asksAsc A)[i] ≤ (asksAsc A)[j] :=
    (asksAsc_sorted A).rel_get_of_le (a := ⟨i, hiA⟩) (b := ⟨j, hjA⟩) hij
  simp only [crosses, bookPairs, List.getElem_zip] at hjcross ⊢
  exact ha.trans (hjcross.trans hb)

theorem mstar_le_pairs_length (B : Bids) (A : Asks) :
    mstar B A ≤ (bookPairs B A).length := by
  exact (List.takeWhile_prefix (fun p => decide (crosses p))).length_le

def pairAt (B : Bids) (A : Asks) (i : ℕ) : ℚ × ℚ :=
  (bookPairs B A).getD i (0, 0)

theorem pairAt_eq_getElem (B : Bids) (A : Asks) {i : ℕ}
    (hi : i < (bookPairs B A).length) :
    pairAt B A i = (bookPairs B A)[i] := by
  simp [pairAt, List.getD_eq_getElem?_getD, List.getElem?_eq_getElem hi]

/-- C1: crossing is exactly the initial segment of the sorted bid/ask zip. -/
theorem prefix_property (B : Bids) (A : Asks) {i : ℕ}
    (hi : i < (bookPairs B A).length) :
    i < mstar B A ↔ crosses (pairAt B A i) := by
  unfold mstar
  rw [pairAt_eq_getElem B A hi]
  apply takeWhile_index_iff_of_prefixClosed (P := crosses) (l := bookPairs B A)
    (hclosed := bookPairs_cross_prefixClosed B A) hi

theorem prefix_property_forward (B : Bids) (A : Asks) {i : ℕ}
    (hi : i < mstar B A) : crosses (pairAt B A i) := by
  have hip : i < (bookPairs B A).length := hi.trans_le (mstar_le_pairs_length B A)
  exact (prefix_property B A hip).mp hi

theorem prefix_property_reverse (B : Bids) (A : Asks) {i : ℕ}
    (hi : i < (bookPairs B A).length)
    (hcross : crosses (pairAt B A i)) : i < mstar B A :=
  (prefix_property B A hi).mpr hcross

/-! ## D25: marginal uniform price -/

def marginalPair (B : Bids) (A : Asks) : ℚ × ℚ :=
  pairAt B A (mstar B A - 1)

def pstar (k : ℚ) (B : Bids) (A : Asks) : ℚ :=
  k * (marginalPair B A).1 + (1 - k) * (marginalPair B A).2

/-- C2: the marginal k-price lies inside every cleared spread. -/
theorem uniform_price_in_every_spread (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1)
    (B : Bids) (A : Asks) (hm : 0 < mstar B A) {i : ℕ}
    (hi : i < mstar B A) :
    (pairAt B A i).2 ≤ pstar k B A ∧
      pstar k B A ≤ (pairAt B A i).1 := by
  let j := mstar B A - 1
  have hjm : j < mstar B A := by dsimp [j]; omega
  have hip : i < (bookPairs B A).length := hi.trans_le (mstar_le_pairs_length B A)
  have hjp : j < (bookPairs B A).length := hjm.trans_le (mstar_le_pairs_length B A)
  have hij : i ≤ j := by dsimp [j]; omega
  have hiB : i < (bidsDesc B).length := by
    exact hip.trans_le (by simp [bookPairs, List.length_zip])
  have hjB : j < (bidsDesc B).length := by
    exact hjp.trans_le (by simp [bookPairs, List.length_zip])
  have hiA : i < (asksAsc A).length := by
    exact hip.trans_le (by simp [bookPairs, List.length_zip])
  have hjA : j < (asksAsc A).length := by
    exact hjp.trans_le (by simp [bookPairs, List.length_zip])
  have hb : (bidsDesc B)[j] ≤ (bidsDesc B)[i] :=
    (bidsDesc_sorted B).rel_get_of_le (a := ⟨i, hiB⟩) (b := ⟨j, hjB⟩) hij
  have ha : (asksAsc A)[i] ≤ (asksAsc A)[j] :=
    (asksAsc_sorted A).rel_get_of_le (a := ⟨i, hiA⟩) (b := ⟨j, hjA⟩) hij
  have hjcross0 := prefix_property_forward B A hjm
  have hjcross : crosses (bookPairs B A)[j] := by
    rwa [pairAt_eq_getElem B A hjp] at hjcross0
  simp only [crosses, bookPairs, List.getElem_zip] at hjcross
  have hprice : (asksAsc A)[j] ≤
        k * (bidsDesc B)[j] + (1 - k) * (asksAsc A)[j] ∧
      k * (bidsDesc B)[j] + (1 - k) * (asksAsc A)[j] ≤ (bidsDesc B)[j] := by
    constructor <;> nlinarith [mul_nonneg hk.1 (sub_nonneg.mpr hjcross),
      mul_nonneg (sub_nonneg.mpr hk.2) (sub_nonneg.mpr hjcross)]
  have hmarg : marginalPair B A = (bookPairs B A)[j] := by
    unfold marginalPair
    exact pairAt_eq_getElem B A (by simpa [j] using hjp)
  rw [pstar, hmarg]
  rw [pairAt_eq_getElem B A hip]
  simp only [bookPairs, List.getElem_zip]
  exact ⟨ha.trans hprice.1, hprice.2.trans hb⟩

/-! ## D26--D27: capacity and executed trades -/

def cleared (Q : ℕ) (B : Bids) (A : Asks) : ℕ := min (mstar B A) Q

def executed (k : ℚ) (Q : ℕ) (B : Bids) (A : Asks) : List (ℚ × ℚ × ℚ) :=
  ((bookPairs B A).take (cleared Q B A)).map
    (fun p => (p.1, p.2, pstar k B A))

theorem cleared_le_mstar (Q : ℕ) (B : Bids) (A : Asks) :
    cleared Q B A ≤ mstar B A := Nat.min_le_left _ _

theorem cleared_le_capacity (Q : ℕ) (B : Bids) (A : Asks) :
    cleared Q B A ≤ Q := Nat.min_le_right _ _

/-! ## Matchings and D28 welfare benchmark -/

def IsMatching (V C : Multiset ℚ) (M : List (ℚ × ℚ)) : Prop :=
  (↑(M.map Prod.fst) : Multiset ℚ) ≤ V ∧
    (↑(M.map Prod.snd) : Multiset ℚ) ≤ C

def IsCrossingMatching (V C : Multiset ℚ) (M : List (ℚ × ℚ)) : Prop :=
  IsMatching V C M ∧ ∀ p ∈ M, crosses p

def matchSurplus (M : List (ℚ × ℚ)) : ℚ :=
  (M.map (fun p => p.1 - p.2)).sum

def maxFeasibleSurplus (V C : Multiset ℚ) : ℚ :=
  ((List.zip (descSort V) (ascSort C)).map
    (fun p => max (p.1 - p.2) 0)).sum

/-- A1a: total matching surplus depends only on selected values and costs. -/
theorem pairing_invariance (M : List (ℚ × ℚ)) :
    matchSurplus M = (M.map Prod.fst).sum - (M.map Prod.snd).sum := by
  induction M with
  | nil => simp [matchSurplus]
  | cons p M ih =>
      change p.1 - p.2 + matchSurplus M =
        p.1 + (M.map Prod.fst).sum - (p.2 + (M.map Prod.snd).sum)
      rw [ih]
      ring

private theorem fin_orderEmbedding_index_le {n m : ℕ} (f : Fin n ↪o Fin m)
    (i : Fin n) : (i : ℕ) ≤ (f i : ℕ) := by
  cases n with
  | zero => exact Fin.elim0 i
  | succ n =>
      induction i using Fin.induction with
      | zero => exact Nat.zero_le _
      | succ i ih =>
          have hlt : f i.castSucc < f i.succ := f.strictMono Fin.castSucc_lt_succ
          exact Nat.succ_le_of_lt (lt_of_le_of_lt ih hlt)

private theorem sum_sublist_le_take_of_pairwise_ge {xs ys : List ℚ}
    (hsub : List.Sublist xs ys) (hys : ys.Pairwise (· ≥ ·)) :
    xs.sum ≤ (ys.take xs.length).sum := by
  obtain ⟨f, hf⟩ :=
    List.sublist_iff_exists_fin_orderEmbedding_get_eq.mp hsub
  have hlen : xs.length ≤ ys.length := hsub.length_le
  apply List.Forall₂.sum_le_sum
  rw [List.forall₂_iff_get]
  constructor
  · exact (List.length_take_of_le hlen).symm
  · intro i hix hit
    let ix : Fin xs.length := ⟨i, hix⟩
    have hiys : i < ys.length := hix.trans_le hlen
    have hindex : (ix : ℕ) ≤ (f ix : ℕ) := fin_orderEmbedding_index_le f ix
    have hrel : ys.get (f ix) ≤ ys.get ⟨i, hiys⟩ :=
      hys.rel_get_of_le (a := ⟨i, hiys⟩) (b := f ix) hindex
    change xs[i] ≤ (ys.take xs.length)[i]
    rw [List.getElem_take]
    simpa [ix] using (hf ix).trans_le hrel

private theorem sum_take_le_sublist_of_pairwise_le {xs ys : List ℚ}
    (hsub : List.Sublist xs ys) (hys : ys.Pairwise (· ≤ ·)) :
    (ys.take xs.length).sum ≤ xs.sum := by
  obtain ⟨f, hf⟩ :=
    List.sublist_iff_exists_fin_orderEmbedding_get_eq.mp hsub
  have hlen : xs.length ≤ ys.length := hsub.length_le
  apply List.Forall₂.sum_le_sum
  rw [List.forall₂_iff_get]
  constructor
  · exact List.length_take_of_le hlen
  · intro i hit hix
    let ix : Fin xs.length := ⟨i, hix⟩
    have hiys : i < ys.length := hix.trans_le hlen
    have hindex : (ix : ℕ) ≤ (f ix : ℕ) := fin_orderEmbedding_index_le f ix
    have hrel : ys.get ⟨i, hiys⟩ ≤ ys.get (f ix) :=
      hys.rel_get_of_le (a := ⟨i, hiys⟩) (b := f ix) hindex
    change (ys.take xs.length)[i] ≤ xs[i]
    rw [List.getElem_take]
    simpa [ix] using hrel.trans_eq (hf ix).symm

/-- A1b (top): a selected sub-multiset cannot beat the same-size top prefix. -/
theorem top_k_bound (V S : Multiset ℚ) (hS : S ≤ V) :
    (descSort S).sum ≤ ((descSort V).take S.card).sum := by
  have hsp : List.Subperm (descSort S) (descSort V) := by
    apply Multiset.coe_le.mp
    simpa using hS
  have hsub : List.Sublist (descSort S) (descSort V) :=
    List.sublist_of_subperm_of_sortedGE hsp (descSort_sorted S).sortedGE
      (descSort_sorted V).sortedGE
  have hcard : (descSort S).length = S.card := by
    simpa [descSort] using
      (Multiset.length_sort (s := S) (fun x y : ℚ => x ≥ y))
  simpa [hcard] using sum_sublist_le_take_of_pairwise_ge hsub (descSort_sorted V)

/-- A1b (bottom): a selected sub-multiset cannot beat the same-size bottom prefix. -/
theorem bottom_k_bound (C S : Multiset ℚ) (hS : S ≤ C) :
    ((ascSort C).take S.card).sum ≤ (ascSort S).sum := by
  have hsp : List.Subperm (ascSort S) (ascSort C) := by
    apply Multiset.coe_le.mp
    simpa using hS
  have hsub : List.Sublist (ascSort S) (ascSort C) :=
    List.sublist_of_subperm_of_sortedLE hsp (ascSort_sorted S).sortedLE
      (ascSort_sorted C).sortedLE
  have hcard : (ascSort S).length = S.card := by
    simpa [ascSort] using
      (Multiset.length_sort (s := S) (fun x y : ℚ => x ≤ y))
  simpa [hcard] using sum_take_le_sublist_of_pairwise_le hsub (ascSort_sorted C)

/-- A1c: any prefix sum is bounded by the sum of all positive parts. -/
theorem positive_part_domination (L : List ℚ) (k : ℕ) :
    (L.take k).sum ≤ (L.map (fun x => max x 0)).sum := by
  calc
    (L.take k).sum ≤ ((L.take k).map (fun x => max x 0)).sum := by
      simpa using List.sum_le_sum (l := L.take k) (f := id)
        (g := fun x => max x 0) (fun x _hx => le_max_left x 0)
    _ ≤ (L.map (fun x => max x 0)).sum := by
      rw [List.map_take]
      have hsplit := List.sum_take_add_sum_drop (L.map (fun x => max x 0)) k
      have hdrop : 0 ≤ ((L.map (fun x => max x 0)).drop k).sum := by
        exact List.sum_nonneg fun x hx => by
          obtain ⟨y, _hy, rfl⟩ := List.mem_map.mp (List.mem_of_mem_drop hx)
          exact le_max_right y 0
      linarith

private theorem sum_descSort_eq (M : Multiset ℚ) :
    (descSort M).sum = M.sum := by
  calc
    (descSort M).sum = (↑(descSort M) : Multiset ℚ).sum :=
      (Multiset.sum_coe _).symm
    _ = M.sum := by rw [coe_descSort]

private theorem sum_ascSort_eq (M : Multiset ℚ) :
    (ascSort M).sum = M.sum := by
  calc
    (ascSort M).sum = (↑(ascSort M) : Multiset ℚ).sum :=
      (Multiset.sum_coe _).symm
    _ = M.sum := by rw [coe_ascSort]

private theorem sum_zip_sub_take : ∀ (k : ℕ) (xs ys : List ℚ),
    k ≤ (List.zip xs ys).length →
    (((List.zip xs ys).take k).map (fun p => p.1 - p.2)).sum =
      (xs.take k).sum - (ys.take k).sum := by
  intro k
  induction k with
  | zero => simp
  | succ k ih =>
      intro xs ys hk
      cases xs with
      | nil => simp at hk
      | cons x xs =>
          cases ys with
          | nil => simp at hk
          | cons y ys =>
              have hk' : k ≤ (List.zip xs ys).length := by simpa using hk
              simp only [List.zip_cons_cons, List.take_succ_cons, List.map_cons,
                List.sum_cons]
              rw [ih xs ys hk']
              ring

set_option maxHeartbeats 4000000 in
/-- A1: no matching drawn from the books has surplus above the sorted positive-part benchmark. -/
theorem surplus_optimality (V C : Multiset ℚ) (M : List (ℚ × ℚ))
    (hM : IsMatching V C M) :
    matchSurplus M ≤ maxFeasibleSurplus V C := by
  let SV : Multiset ℚ := ↑(M.map Prod.fst)
  let SC : Multiset ℚ := ↑(M.map Prod.snd)
  have hSV : SV ≤ V := hM.1
  have hSC : SC ≤ C := hM.2
  have htop0 := top_k_bound V SV hSV
  have hbot0 := bottom_k_bound C SC hSC
  have hcardV : SV.card = M.length := by simp [SV]
  have hcardC : SC.card = M.length := by simp [SC]
  have hsumV : (descSort SV).sum = (M.map Prod.fst).sum := by
    rw [sum_descSort_eq]
    exact Multiset.sum_coe _
  have hsumC : (ascSort SC).sum = (M.map Prod.snd).sum := by
    rw [sum_ascSort_eq]
    exact Multiset.sum_coe _
  have htop : (M.map Prod.fst).sum ≤ ((descSort V).take M.length).sum := by
    rw [hcardV, hsumV] at htop0
    exact htop0
  have hbot : ((ascSort C).take M.length).sum ≤ (M.map Prod.snd).sum := by
    rw [hcardC, hsumC] at hbot0
    exact hbot0
  have hlenV : M.length ≤ V.card := by
    have h := Multiset.card_le_card hSV
    rw [hcardV] at h
    exact h
  have hlenC : M.length ≤ C.card := by
    have h := Multiset.card_le_card hSC
    rw [hcardC] at h
    exact h
  have hzip : M.length ≤ (List.zip (descSort V) (ascSort C)).length := by
    rw [List.length_zip,
      show (descSort V).length = V.card by
        simpa [descSort] using
          (Multiset.length_sort (s := V) (fun x y : ℚ => x ≥ y)),
      show (ascSort C).length = C.card by
        simpa [ascSort] using
          (Multiset.length_sort (s := C) (fun x y : ℚ => x ≤ y))]
    exact Nat.le_min.mpr ⟨hlenV, hlenC⟩
  let Z := List.zip (descSort V) (ascSort C)
  have hprefix :
      ((Z.take M.length).map (fun p => p.1 - p.2)).sum =
        ((descSort V).take M.length).sum - ((ascSort C).take M.length).sum := by
    exact sum_zip_sub_take M.length (descSort V) (ascSort C) hzip
  calc
    matchSurplus M = (M.map Prod.fst).sum - (M.map Prod.snd).sum := pairing_invariance M
    _ ≤ ((descSort V).take M.length).sum - ((ascSort C).take M.length).sum :=
      sub_le_sub htop hbot
    _ = ((Z.take M.length).map (fun p => p.1 - p.2)).sum := hprefix.symm
    _ = ((Z.map (fun p => p.1 - p.2)).take M.length).sum := by
      rw [List.map_take]
    _ ≤ ((Z.map (fun p => p.1 - p.2)).map (fun x => max x 0)).sum :=
      positive_part_domination (Z.map (fun p => p.1 - p.2)) M.length
    _ = maxFeasibleSurplus V C := by
      simp only [maxFeasibleSurplus, Z, List.map_map]
      rfl

/-- The exact welfare-maximizing matching: all strictly positive sorted spreads. -/
def welfareMatching (V C : Multiset ℚ) : List (ℚ × ℚ) :=
  (List.zip (descSort V) (ascSort C)).filter
    (fun p => decide (0 < p.1 - p.2))

private theorem map_fst_zip_sublist {α β : Type*} (xs : List α) : ∀ ys : List β,
    List.Sublist ((List.zip xs ys).map Prod.fst) xs := by
  induction xs with
  | nil => intro ys; simp
  | cons x xs ih =>
      intro ys
      cases ys with
      | nil => simp
      | cons y ys => simpa using (ih ys).cons_cons x

private theorem map_snd_zip_sublist {α β : Type*} (ys : List β) : ∀ xs : List α,
    List.Sublist ((List.zip xs ys).map Prod.snd) ys := by
  induction ys with
  | nil => intro xs; simp
  | cons y ys ih =>
      intro xs
      cases xs with
      | nil => simp
      | cons x xs => simpa using (ih xs).cons_cons y

theorem welfareMatching_isMatching (V C : Multiset ℚ) :
    IsMatching V C (welfareMatching V C) := by
  let Z := List.zip (descSort V) (ascSort C)
  have hfilt : List.Sublist (welfareMatching V C) Z := by
    exact List.filter_sublist
  constructor
  · have hcoe : (↑((welfareMatching V C).map Prod.fst) : Multiset ℚ) ≤
        ↑(descSort V) := by
      apply Multiset.coe_le.mpr
      have h1 : List.Sublist ((welfareMatching V C).map Prod.fst)
          (Z.map Prod.fst) := hfilt.map _
      have h2 : List.Sublist (Z.map Prod.fst) (descSort V) := by
        exact map_fst_zip_sublist (descSort V) (ascSort C)
      exact (h1.trans h2).subperm
    simpa using hcoe
  · have hcoe : (↑((welfareMatching V C).map Prod.snd) : Multiset ℚ) ≤
        ↑(ascSort C) := by
      apply Multiset.coe_le.mpr
      have h1 : List.Sublist ((welfareMatching V C).map Prod.snd)
          (Z.map Prod.snd) := hfilt.map _
      have h2 : List.Sublist (Z.map Prod.snd) (ascSort C) := by
        exact map_snd_zip_sublist (ascSort C) (descSort V)
      exact (h1.trans h2).subperm
    simpa using hcoe

private theorem filter_positive_surplus_eq : ∀ L : List (ℚ × ℚ),
    matchSurplus (L.filter (fun p => decide (0 < p.1 - p.2))) =
      (L.map (fun p => max (p.1 - p.2) 0)).sum := by
  intro L
  induction L with
  | nil => simp [matchSurplus]
  | cons p L ih =>
      have ih' :
          matchSurplus (L.filter (fun q => decide (q.2 < q.1))) =
            (L.map (fun q => max (q.1 - q.2) 0)).sum := by
        simpa [sub_pos] using ih
      have ih'' :
          ((L.filter (fun q => decide (q.2 < q.1))).map
            (fun q => q.1 - q.2)).sum =
            (L.map (fun q => max (q.1 - q.2) 0)).sum := by
        simpa only [matchSurplus] using ih'
      by_cases hp : 0 < p.1 - p.2
      · have hcross : p.2 < p.1 := sub_pos.mp hp
        simp [matchSurplus, hcross, ih'', max_eq_left (le_of_lt hp)]
      · have hp' : p.1 - p.2 ≤ 0 := le_of_not_gt hp
        have hcross : ¬p.2 < p.1 := by linarith
        simp [matchSurplus, hcross, ih'', max_eq_right hp']

/-- A1d: the upper bound is attained by an actual sub-multiset matching. -/
theorem surplus_achieved (V C : Multiset ℚ) :
    ∃ M, IsMatching V C M ∧ matchSurplus M = maxFeasibleSurplus V C := by
  refine ⟨welfareMatching V C, welfareMatching_isMatching V C, ?_⟩
  exact filter_positive_surplus_eq (List.zip (descSort V) (ascSort C))

/-! ## A2: volume-greedy scan -/

def greedyPairs : List ℚ → List ℚ → List (ℚ × ℚ)
  | [], _ => []
  | _, [] => []
  | b :: bs, a :: as =>
      if a ≤ b then (b, a) :: greedyPairs bs as
      else greedyPairs (b :: bs) as
termination_by bs as => bs.length + as.length

def greedyMatching (B : Bids) (A : Asks) : List (ℚ × ℚ) :=
  greedyPairs (bidsDesc B) (asksDesc A)

def greedyCount (B : Bids) (A : Asks) : ℕ := (greedyMatching B A).length

private theorem greedyPairs_crossing (as : List ℚ) : ∀ bs : List ℚ,
    ∀ p ∈ greedyPairs bs as, crosses p := by
  induction as with
  | nil =>
      intro bs p hp
      cases bs <;> simp [greedyPairs] at hp
  | cons a as ih =>
      intro bs p hp
      cases bs with
      | nil => simp [greedyPairs] at hp
      | cons b bs =>
          by_cases h : a ≤ b
          · simp only [greedyPairs, h, if_pos, List.mem_cons] at hp
            rcases hp with rfl | hp
            · exact h
            · exact ih bs p hp
          · simp only [greedyPairs, h, if_neg] at hp
            exact ih (b :: bs) p hp

private theorem greedyPairs_fst_sublist (as : List ℚ) : ∀ bs : List ℚ,
    List.Sublist ((greedyPairs bs as).map Prod.fst) bs := by
  induction as with
  | nil =>
      intro bs
      cases bs <;> simp [greedyPairs]
  | cons a as ih =>
      intro bs
      cases bs with
      | nil => simp [greedyPairs]
      | cons b bs =>
          by_cases h : a ≤ b
          · simp only [greedyPairs, h, if_pos, List.map_cons]
            exact (ih bs).cons_cons b
          · simp only [greedyPairs, h, if_neg]
            exact ih (b :: bs)

private theorem greedyPairs_snd_sublist (as : List ℚ) : ∀ bs : List ℚ,
    List.Sublist ((greedyPairs bs as).map Prod.snd) as := by
  induction as with
  | nil =>
      intro bs
      cases bs <;> simp [greedyPairs]
  | cons a as ih =>
      intro bs
      cases bs with
      | nil => simp [greedyPairs]
      | cons b bs =>
          by_cases h : a ≤ b
          · simp only [greedyPairs, h, if_pos, List.map_cons]
            exact (ih bs).cons_cons a
          · simp only [greedyPairs, h, if_neg]
            exact (ih (b :: bs)).cons a

/-- A2a: the descending/descending scan returns an achievable crossing matching. -/
theorem greedy_achievable (B : Bids) (A : Asks) :
    IsCrossingMatching B A (greedyMatching B A) ∧
      (greedyMatching B A).length = greedyCount B A := by
  constructor
  · constructor
    · constructor
      · have hcoe : (↑((greedyMatching B A).map Prod.fst) : Multiset ℚ) ≤
            ↑(bidsDesc B) :=
          Multiset.coe_le.mpr (greedyPairs_fst_sublist (asksDesc A) (bidsDesc B)).subperm
        exact hcoe.trans_eq (by exact coe_descSort B)
      · have hcoe : (↑((greedyMatching B A).map Prod.snd) : Multiset ℚ) ≤
            ↑(asksDesc A) :=
          Multiset.coe_le.mpr (greedyPairs_snd_sublist (asksDesc A) (bidsDesc B)).subperm
        exact hcoe.trans_eq (by exact coe_descSort A)
    · exact greedyPairs_crossing (asksDesc A) (bidsDesc B)
  · rfl

/-- Exchange case (i): use a free head bid in place of the old bid. -/
theorem exchange_raise_bid {V C : Multiset ℚ} {M : List (ℚ × ℚ)}
    {b' b a : ℚ} (hM : IsMatching V C ((b', a) :: M))
    (hfree : (↑(b :: M.map Prod.fst) : Multiset ℚ) ≤ V)
    (htail : ∀ p ∈ M, crosses p) (h : a ≤ b) :
    IsCrossingMatching V C ((b, a) :: M) := by
  constructor
  · constructor
    · simpa using hfree
    · simpa [IsMatching] using hM.2
  · intro p hp
    rcases List.mem_cons.mp hp with rfl | hp
    · exact h
    · exact htail p hp

/-- Exchange case (ii): use a free head ask in place of the old ask. -/
theorem exchange_lower_ask {V C : Multiset ℚ} {M : List (ℚ × ℚ)}
    {b a' a : ℚ} (hM : IsMatching V C ((b, a') :: M))
    (hfree : (↑(a :: M.map Prod.snd) : Multiset ℚ) ≤ C)
    (htail : ∀ p ∈ M, crosses p) (h : a ≤ b) :
    IsCrossingMatching V C ((b, a) :: M) := by
  constructor
  · constructor
    · simpa [IsMatching] using hM.1
    · simpa using hfree
  · intro p hp
    rcases List.mem_cons.mp hp with rfl | hp
    · exact h
    · exact htail p hp

/-- Exchange case (iii): uncrossing two used pairs preserves both participant multisets. -/
theorem exchange_crosswise {V C : Multiset ℚ} {M : List (ℚ × ℚ)}
    {b b' a a' : ℚ} (hM : IsMatching V C ((b, a') :: (b', a) :: M))
    (htail : ∀ p ∈ M, crosses p)
    (hhead : a ≤ b) (hold : a ≤ b') (ha' : a' ≤ a) :
    IsCrossingMatching V C ((b, a) :: (b', a') :: M) := by
  constructor
  · constructor
    · simpa [IsMatching] using hM.1
    · calc
        (↑(a :: a' :: M.map Prod.snd) : Multiset ℚ) =
            ↑(a' :: a :: M.map Prod.snd) := by
              exact Multiset.coe_eq_coe.mpr (List.Perm.swap _ _ _)
        _ ≤ C := by simpa [IsMatching] using hM.2
  · intro p hp
    simp only [List.mem_cons] at hp
    rcases hp with rfl | rfl | hp
    · exact hhead
    · exact ha'.trans hold
    · exact htail p hp

/-!
`count_optimality` (A2b) is intentionally flagged as **not yet discharged** in this
artifact.  A2a and the three exchange-feasibility lemmas above are retained at the exact
multiset surface; no weaker cardinality claim is substituted for A2b.
-/

/-! ## A3 executable divergence witness -/

def a3Values : Multiset ℚ := 6 ::ₘ 4 ::ₘ {1}
def a3Costs : Multiset ℚ := 1 ::ₘ 5 ::ₘ {7}
def a3Bids : Multiset ℚ := 5 ::ₘ 3 ::ₘ {1}
def a3Asks : Multiset ℚ := 2 ::ₘ 4 ::ₘ {6}

private theorem a3_bids_desc : bidsDesc a3Bids = [5, 3, 1] := by
  have h5 : ∀ b ∈ (3 ::ₘ {1} : Multiset ℚ), (5 : ℚ) ≥ b := by norm_num
  have h3 : ∀ b ∈ ({1} : Multiset ℚ), (3 : ℚ) ≥ b := by norm_num
  simp only [a3Bids, bidsDesc, descSort]
  rw [Multiset.sort_cons 5 _ _ h5, Multiset.sort_cons 3 _ _ h3]
  simp

private theorem a3_asks_asc : asksAsc a3Asks = [2, 4, 6] := by
  have h2 : ∀ a ∈ (4 ::ₘ {6} : Multiset ℚ), (2 : ℚ) ≤ a := by norm_num
  have h4 : ∀ a ∈ ({6} : Multiset ℚ), (4 : ℚ) ≤ a := by norm_num
  simp only [a3Asks, asksAsc, ascSort]
  rw [Multiset.sort_cons 2 _ _ h2, Multiset.sort_cons 4 _ _ h4]
  simp

private theorem a3_asks_desc : asksDesc a3Asks = [6, 4, 2] := by
  have h6 : ∀ a ∈ (4 ::ₘ {2} : Multiset ℚ), (6 : ℚ) ≥ a := by norm_num
  have h4 : ∀ a ∈ ({2} : Multiset ℚ), (4 : ℚ) ≥ a := by norm_num
  rw [show a3Asks = 6 ::ₘ 4 ::ₘ {2} by decide]
  simp only [asksDesc, descSort]
  rw [Multiset.sort_cons 6 _ _ h6, Multiset.sort_cons 4 _ _ h4]
  simp

private theorem a3_values_desc : descSort a3Values = [6, 4, 1] := by
  have h6 : ∀ v ∈ (4 ::ₘ {1} : Multiset ℚ), (6 : ℚ) ≥ v := by norm_num
  have h4 : ∀ v ∈ ({1} : Multiset ℚ), (4 : ℚ) ≥ v := by norm_num
  simp only [a3Values, descSort]
  rw [Multiset.sort_cons 6 _ _ h6, Multiset.sort_cons 4 _ _ h4]
  simp

private theorem a3_costs_asc : ascSort a3Costs = [1, 5, 7] := by
  have h1 : ∀ c ∈ (5 ::ₘ {7} : Multiset ℚ), (1 : ℚ) ≤ c := by norm_num
  have h5 : ∀ c ∈ ({7} : Multiset ℚ), (5 : ℚ) ≤ c := by norm_num
  simp only [a3Costs, ascSort]
  rw [Multiset.sort_cons 1 _ _ h1, Multiset.sort_cons 5 _ _ h5]
  simp

/--
maximizing trade count and maximizing surplus are different objectives — the upstream
"market efficiency in the Pareto sense" gloss on greedy matching conflated them; greedy maximizes
volume, the breakeven prefix maximizes welfare.
-/
theorem divergence_witness :
    mstar a3Bids a3Asks = 1 ∧
    maxFeasibleSurplus a3Values a3Costs = 5 ∧
    greedyCount a3Bids a3Asks = 2 := by
  rw [show mstar a3Bids a3Asks = 1 by
      norm_num [mstar, bookPairs, a3_bids_desc, a3_asks_asc, crosses],
    show maxFeasibleSurplus a3Values a3Costs = 5 by
      norm_num [maxFeasibleSurplus, a3_values_desc, a3_costs_asc],
    show greedyCount a3Bids a3Asks = 2 by
      norm_num [greedyCount, greedyMatching, greedyPairs, a3_bids_desc, a3_asks_desc]]
  decide

def a3GreedyValueMatching : List (ℚ × ℚ) := [(6, 5), (4, 1)]

theorem divergence_value_surplus :
    matchSurplus a3GreedyValueMatching = 4 ∧
      matchSurplus a3GreedyValueMatching < maxFeasibleSurplus a3Values a3Costs := by
  have hmax : maxFeasibleSurplus a3Values a3Costs = 5 := divergence_witness.2.1
  rw [hmax]
  norm_num [a3GreedyValueMatching, matchSurplus]

theorem a3_clearing_crosscheck :
    mstar a3Bids a3Asks = 1 ∧
      cleared 2 a3Bids a3Asks = 1 ∧
      pstar (1 / 2) a3Bids a3Asks = 7 / 2 := by
  have hm : mstar a3Bids a3Asks = 1 := divergence_witness.1
  have hc : cleared 2 a3Bids a3Asks = 1 := by norm_num [cleared, hm]
  have hp : pstar (1 / 2) a3Bids a3Asks = 7 / 2 := by
    norm_num [pstar, marginalPair, pairAt, mstar, bookPairs, a3_bids_desc,
      a3_asks_asc, crosses, List.getD_eq_getElem?_getD]
  rw [hm, hc, hp]
  norm_num

theorem a3_profit_crosscheck :
    (6 : ℚ) - 7 / 2 = 5 / 2 ∧
      (7 : ℚ) / 2 - 1 = 5 / 2 ∧
      (5 : ℚ) / 2 + 5 / 2 = 5 ∧
      5 ≤ (2 : ℚ) * (6 - 1) := by
  norm_num

/-- The supplied A3 costs/asks cannot all satisfy D30: cost `7` exceeds every ask. -/
theorem a3_cost7_has_no_admissible_ask :
    ∀ a ∈ a3Asks, ¬(7 : ℚ) ≤ a := by
  intro a ha
  simp [a3Asks] at ha
  rcases ha with rfl | rfl | rfl <;> norm_num

theorem empty_books_crosscheck :
    mstar (0 : Bids) (0 : Asks) = 0 ∧
    cleared 2 (0 : Bids) (0 : Asks) = 0 ∧
    maxFeasibleSurplus 0 0 = 0 := by
  norm_num [mstar, cleared, bookPairs, bidsDesc, asksAsc, descSort, ascSort,
    maxFeasibleSurplus]

/-! ## D29--D31: typed markets and concrete round books -/

structure MarketEnv where
  role : ℕ → Bool
  val : ℕ → ℚ
  cost : ℕ → ℚ
  vMax : ℚ
  cMin : ℚ
  Q : ℕ
  hval : ∀ l : ℕ, val l ≤ vMax
  hcost : ∀ l : ℕ, cMin ≤ cost l
  hband : cMin ≤ vMax

/--
The discharge quantifies over arbitrary admissible bidding behavior — ZI grid draws are one
instance, and an LLM choosing bids is another; this quantifier is exactly what makes the
carrying-capacity bound bind the LLM experimental cells.
-/
structure DrawScheme (env : MarketEnv) (nGrid : ℕ) where
  bidOf : TraderState → Seed nGrid → ℚ
  askOf : TraderState → Seed nGrid → ℚ
  bid_admissible : ∀ a s, bidOf a s ≤ env.val a.lineage
  ask_admissible : ∀ a s, env.cost a.lineage ≤ askOf a s

def buyerAgents (env : MarketEnv) (P : Pop) : List TraderState :=
  P.filter fun a => env.role a.lineage

def sellerAgents (env : MarketEnv) (P : Pop) : List TraderState :=
  P.filter fun a => !(env.role a.lineage)

/-- An order carries every identity field needed to reconstruct its trader after sorting. -/
structure RoundOrder where
  quote : ℚ
  bankroll : ℚ
  lineage : ℕ
  deriving DecidableEq

def RoundOrder.key (o : RoundOrder) : ℚ ×ₗ (ℚ ×ₗ ℕ) :=
  toLex (o.quote, toLex (o.bankroll, o.lineage))

private theorem RoundOrder.key_injective : Function.Injective RoundOrder.key := by
  intro ⟨q, b, l⟩ ⟨q', b', l'⟩ h
  simp [RoundOrder.key] at h
  rcases h with ⟨rfl, rfl, rfl⟩
  rfl

instance : LinearOrder RoundOrder :=
  LinearOrder.lift' RoundOrder.key RoundOrder.key_injective

private theorem RoundOrder.quote_mono {x y : RoundOrder} (h : x ≤ y) :
    x.quote ≤ y.quote := by
  change RoundOrder.key x ≤ RoundOrder.key y at h
  exact Prod.Lex.monotone_fst _ _ h

def buyerOrder (draw : DrawScheme env nGrid) (s : Seed nGrid)
    (a : TraderState) : RoundOrder :=
  ⟨draw.bidOf a s, a.bankroll, a.lineage⟩

def sellerOrder (draw : DrawScheme env nGrid) (s : Seed nGrid)
    (a : TraderState) : RoundOrder :=
  ⟨draw.askOf a s, a.bankroll, a.lineage⟩

def roundBuyerOrders (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) : Multiset RoundOrder :=
  ↑((buyerAgents env P).map (buyerOrder draw s))

def roundSellerOrders (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) : Multiset RoundOrder :=
  ↑((sellerAgents env P).map (sellerOrder draw s))

def buyerOrdersDesc (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) : List RoundOrder :=
  (roundBuyerOrders env draw P s).sort (· ≥ ·)

def sellerOrdersAsc (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) : List RoundOrder :=
  (roundSellerOrders env draw P s).sort (· ≤ ·)

def roundBids (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) : Bids :=
  (roundBuyerOrders env draw P s).map RoundOrder.quote

def roundAsks (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) : Asks :=
  (roundSellerOrders env draw P s).map RoundOrder.quote

private theorem buyerOrder_quotes_sorted (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) :
    ((buyerOrdersDesc env draw P s).map RoundOrder.quote).Pairwise (· ≥ ·) := by
  have hs : (buyerOrdersDesc env draw P s).Pairwise (· ≥ ·) := by
    exact Multiset.pairwise_sort _ _
  exact hs.map _ fun x y h => RoundOrder.quote_mono h

private theorem sellerOrder_quotes_sorted (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) :
    ((sellerOrdersAsc env draw P s).map RoundOrder.quote).Pairwise (· ≤ ·) := by
  have hs : (sellerOrdersAsc env draw P s).Pairwise (· ≤ ·) := by
    exact Multiset.pairwise_sort _ _
  exact hs.map _ fun x y h => RoundOrder.quote_mono h

theorem round_bids_desc_eq (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) :
    bidsDesc (roundBids env draw P s) =
      (buyerOrdersDesc env draw P s).map RoundOrder.quote := by
  apply List.Perm.eq_of_pairwise' (bidsDesc_sorted _) (buyerOrder_quotes_sorted env draw P s)
  apply Multiset.coe_eq_coe.mp
  change (↑(descSort (roundBids env draw P s)) : Multiset ℚ) = _
  rw [coe_descSort]
  change (roundBuyerOrders env draw P s).map RoundOrder.quote =
    (↑((buyerOrdersDesc env draw P s).map RoundOrder.quote) : Multiset ℚ)
  change (roundBuyerOrders env draw P s).map RoundOrder.quote =
    (↑(buyerOrdersDesc env draw P s) : Multiset RoundOrder).map RoundOrder.quote
  rw [show (↑(buyerOrdersDesc env draw P s) : Multiset RoundOrder) =
      roundBuyerOrders env draw P s by exact Multiset.sort_eq _ _]

theorem round_asks_asc_eq (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) :
    asksAsc (roundAsks env draw P s) =
      (sellerOrdersAsc env draw P s).map RoundOrder.quote := by
  apply List.Perm.eq_of_pairwise' (asksAsc_sorted _) (sellerOrder_quotes_sorted env draw P s)
  apply Multiset.coe_eq_coe.mp
  change (↑(ascSort (roundAsks env draw P s)) : Multiset ℚ) = _
  rw [coe_ascSort]
  change (roundSellerOrders env draw P s).map RoundOrder.quote =
    (↑((sellerOrdersAsc env draw P s).map RoundOrder.quote) : Multiset ℚ)
  change (roundSellerOrders env draw P s).map RoundOrder.quote =
    (↑(sellerOrdersAsc env draw P s) : Multiset RoundOrder).map RoundOrder.quote
  rw [show (↑(sellerOrdersAsc env draw P s) : Multiset RoundOrder) =
      roundSellerOrders env draw P s by exact Multiset.sort_eq _ _]

def settledOrders (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) : List (RoundOrder × RoundOrder) :=
  (List.zip (buyerOrdersDesc env draw P s) (sellerOrdersAsc env draw P s)).take
    (cleared env.Q (roundBids env draw P s) (roundAsks env draw P s))

def callPrice (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (P : Pop) (s : Seed nGrid) : ℚ :=
  pstar k (roundBids env draw P s) (roundAsks env draw P s)

def clearedTradeProfits (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (P : Pop) (s : Seed nGrid) : List ℚ :=
  (settledOrders env draw P s).flatMap fun p =>
    [env.val p.1.lineage - callPrice env draw k P s,
      callPrice env draw k P s - env.cost p.2.lineage]

def callProfits (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (P : Pop) (s : Seed nGrid) : List ℚ :=
  clearedTradeProfits env draw k P s ++
    List.replicate (P.length - 2 * (settledOrders env draw P s).length) 0

private theorem buyer_seller_length (env : MarketEnv) (P : Pop) :
    (buyerAgents env P).length + (sellerAgents env P).length = P.length := by
  induction P with
  | nil => simp [buyerAgents, sellerAgents]
  | cons a P ih =>
      have ih' :
          (List.filter (fun a => env.role a.lineage) P).length +
            (List.filter (fun a => !env.role a.lineage) P).length = P.length := by
        simpa [buyerAgents, sellerAgents] using ih
      simp only [buyerAgents, sellerAgents, List.filter_cons, List.length_cons]
      cases h : env.role a.lineage <;> simp [h] <;> omega

private theorem buyerOrdersDesc_length (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) :
    (buyerOrdersDesc env draw P s).length = (buyerAgents env P).length := by
  rw [buyerOrdersDesc, Multiset.length_sort]
  simp [roundBuyerOrders]

private theorem sellerOrdersAsc_length (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) :
    (sellerOrdersAsc env draw P s).length = (sellerAgents env P).length := by
  rw [sellerOrdersAsc, Multiset.length_sort]
  simp [roundSellerOrders]

theorem settledOrders_length (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) :
    (settledOrders env draw P s).length =
      cleared env.Q (roundBids env draw P s) (roundAsks env draw P s) := by
  let B := roundBids env draw P s
  let A := roundAsks env draw P s
  have hc : cleared env.Q B A ≤ (bookPairs B A).length :=
    (cleared_le_mstar env.Q B A).trans (mstar_le_pairs_length B A)
  have hz :
      (List.zip (buyerOrdersDesc env draw P s) (sellerOrdersAsc env draw P s)).length =
        (bookPairs B A).length := by
    simp [bookPairs, B, A, round_bids_desc_eq, round_asks_asc_eq]
  rw [settledOrders, List.length_take_of_le (by simpa [B, A, hz] using hc)]

private theorem settledOrders_twice_le_pop (env : MarketEnv)
    (draw : DrawScheme env nGrid) (P : Pop) (s : Seed nGrid) :
    2 * (settledOrders env draw P s).length ≤ P.length := by
  have htake : (settledOrders env draw P s).length ≤
      (List.zip (buyerOrdersDesc env draw P s) (sellerOrdersAsc env draw P s)).length := by
    exact (List.length_take_le' _ _)
  have hb : (settledOrders env draw P s).length ≤ (buyerAgents env P).length := by
    rw [List.length_zip, buyerOrdersDesc_length, sellerOrdersAsc_length] at htake
    exact htake.trans (Nat.min_le_left _ _)
  have hs : (settledOrders env draw P s).length ≤ (sellerAgents env P).length := by
    rw [List.length_zip, buyerOrdersDesc_length, sellerOrdersAsc_length] at htake
    exact htake.trans (Nat.min_le_right _ _)
  calc
    2 * (settledOrders env draw P s).length =
        (settledOrders env draw P s).length + (settledOrders env draw P s).length := by omega
    _ ≤ (buyerAgents env P).length + (sellerAgents env P).length := Nat.add_le_add hb hs
    _ = P.length := buyer_seller_length env P

private theorem clearedTradeProfits_length (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P : Pop) (s : Seed nGrid) :
    (clearedTradeProfits env draw k P s).length =
      2 * (settledOrders env draw P s).length := by
  simp [clearedTradeProfits, List.length_flatMap, mul_comm]

theorem callProfits_length (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (P : Pop) (s : Seed nGrid) :
    (callProfits env draw k P s).length = P.length := by
  rw [callProfits, List.length_append, clearedTradeProfits_length, List.length_replicate]
  have htwo := settledOrders_twice_le_pop env draw P s
  omega

private theorem buyerOrder_admissible (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) {o : RoundOrder}
    (ho : o ∈ buyerOrdersDesc env draw P s) :
    o.quote ≤ env.val o.lineage := by
  have ho' : o ∈ roundBuyerOrders env draw P s := by
    simpa [buyerOrdersDesc] using ho
  have hol : o ∈ (buyerAgents env P).map (buyerOrder draw s) := by
    simpa [roundBuyerOrders] using ho'
  obtain ⟨a, _ha, rfl⟩ := List.mem_map.mp hol
  exact draw.bid_admissible a s

private theorem sellerOrder_admissible (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) {o : RoundOrder}
    (ho : o ∈ sellerOrdersAsc env draw P s) :
    env.cost o.lineage ≤ o.quote := by
  have ho' : o ∈ roundSellerOrders env draw P s := by
    simpa [sellerOrdersAsc] using ho
  have hol : o ∈ (sellerAgents env P).map (sellerOrder draw s) := by
    simpa [roundSellerOrders] using ho'
  obtain ⟨a, _ha, rfl⟩ := List.mem_map.mp hol
  exact draw.ask_admissible a s

private theorem settled_order_spread (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1) (P : Pop) (s : Seed nGrid)
    {p : RoundOrder × RoundOrder} (hp : p ∈ settledOrders env draw P s) :
    p.2.quote ≤ callPrice env draw k P s ∧
      callPrice env draw k P s ≤ p.1.quote := by
  let B := roundBids env draw P s
  let A := roundAsks env draw P s
  obtain ⟨i, hi, hget⟩ := List.mem_iff_getElem.mp hp
  have hlen := settledOrders_length env draw P s
  have hic : i < cleared env.Q B A := by simpa [B, A, hlen] using hi
  have him : i < mstar B A := hic.trans_le (cleared_le_mstar env.Q B A)
  have hm : 0 < mstar B A := Nat.zero_lt_of_lt him
  have hiz : i < (bookPairs B A).length := him.trans_le (mstar_le_pairs_length B A)
  have hraw :
      (List.zip (buyerOrdersDesc env draw P s) (sellerOrdersAsc env draw P s))[i]'(by
        exact hi.trans_le (List.length_take_le' _ _)) = p := by
    unfold settledOrders at hget
    -- v4.34.1: `simpa only [List.getElem_take] using hget` no longer fires on this term
    rw [← hget]; exact (List.getElem_take).symm
  have hpair : pairAt B A i = (p.1.quote, p.2.quote) := by
    rw [pairAt_eq_getElem B A hiz]
    simp only [bookPairs, B, A, round_bids_desc_eq, round_asks_asc_eq,
      List.getElem_zip, List.getElem_map]
    simpa only [List.getElem_zip] using
      congrArg (fun q => (q.1.quote, q.2.quote)) hraw
  have hu := uniform_price_in_every_spread k hk B A hm him
  simpa [callPrice, B, A, hpair] using hu

private theorem settled_order_members (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) {p : RoundOrder × RoundOrder}
    (hp : p ∈ settledOrders env draw P s) :
    p.1 ∈ buyerOrdersDesc env draw P s ∧
      p.2 ∈ sellerOrdersAsc env draw P s := by
  have hz : p ∈ List.zip (buyerOrdersDesc env draw P s) (sellerOrdersAsc env draw P s) :=
    List.mem_of_mem_take hp
  exact List.of_mem_zip hz

theorem callProfits_nonneg (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1) (P : Pop) (s : Seed nGrid)
    {pi : ℚ} (hpi : pi ∈ callProfits env draw k P s) : 0 ≤ pi := by
  rcases List.mem_append.mp hpi with htrade | hzero
  · simp only [clearedTradeProfits, List.mem_flatMap] at htrade
    obtain ⟨p, hp, hpi⟩ := htrade
    have hm := settled_order_members env draw P s hp
    have hspread := settled_order_spread env draw k hk P s hp
    have hb := buyerOrder_admissible env draw P s hm.1
    have hs := sellerOrder_admissible env draw P s hm.2
    simp only [List.mem_cons, List.not_mem_nil, or_false] at hpi
    rcases hpi with rfl | rfl <;> linarith
  · have hz : pi = 0 := List.eq_of_mem_replicate hzero
    simpa [hz]

private theorem clearedTradeProfits_sum (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P : Pop) (s : Seed nGrid) :
    (clearedTradeProfits env draw k P s).sum =
      ((settledOrders env draw P s).map
        (fun p => env.val p.1.lineage - env.cost p.2.lineage)).sum := by
  unfold clearedTradeProfits
  induction settledOrders env draw P s with
  | nil => simp
  | cons p ps ih => simp [ih]; ring

theorem callProfits_cap (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (P : Pop) (s : Seed nGrid) :
    (callProfits env draw k P s).sum ≤
      (env.Q : ℚ) * (env.vMax - env.cMin) := by
  rw [callProfits, List.sum_append, List.sum_replicate]
  simp only [nsmul_zero, add_zero]
  rw [clearedTradeProfits_sum]
  calc
    ((settledOrders env draw P s).map
      (fun p => env.val p.1.lineage - env.cost p.2.lineage)).sum
        ≤ ((settledOrders env draw P s).map
          (fun _ => env.vMax - env.cMin)).sum := by
            apply List.sum_le_sum
            intro p hp
            exact sub_le_sub (env.hval p.1.lineage) (env.hcost p.2.lineage)
    _ = ((settledOrders env draw P s).length : ℚ) *
        (env.vMax - env.cMin) := by simp
    _ ≤ (env.Q : ℚ) * (env.vMax - env.cMin) := by
      have hq : (settledOrders env draw P s).length ≤ env.Q := by
        rw [settledOrders_length]
        exact cleared_le_capacity env.Q _ _
      have hband : 0 ≤ env.vMax - env.cMin := sub_nonneg.mpr env.hband
      exact mul_le_mul_of_nonneg_right (by exact_mod_cast hq) hband

/-- D31: the concrete capacity-truncated, uniform-price call-auction institution. -/
def callAuction (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1) : IRInstitution nGrid where
  Smax := (env.Q : ℚ) * (env.vMax - env.cMin)
  profits := callProfits env draw k
  len_eq := callProfits_length env draw k
  cap := callProfits_cap env draw k
  ir := callProfits_nonneg env draw k hk

def roundValueBook (env : MarketEnv) (P : Pop) : Multiset ℚ :=
  ↑((buyerAgents env P).map (fun a => env.val a.lineage))

def roundCostBook (env : MarketEnv) (P : Pop) : Multiset ℚ :=
  ↑((sellerAgents env P).map (fun a => env.cost a.lineage))

def settledValueMatching (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) : List (ℚ × ℚ) :=
  (settledOrders env draw P s).map
    (fun p => (env.val p.1.lineage, env.cost p.2.lineage))

theorem settledValueMatching_isMatching (env : MarketEnv)
    (draw : DrawScheme env nGrid) (P : Pop) (s : Seed nGrid) :
    IsMatching (roundValueBook env P) (roundCostBook env P)
      (settledValueMatching env draw P s) := by
  let Z := List.zip (buyerOrdersDesc env draw P s) (sellerOrdersAsc env draw P s)
  have ht : List.Sublist (settledOrders env draw P s) Z := by
    exact List.take_sublist _ _
  have hbsub : List.Sublist ((settledOrders env draw P s).map Prod.fst)
      (buyerOrdersDesc env draw P s) :=
    (ht.map Prod.fst).trans (map_fst_zip_sublist _ _)
  have hssub : List.Sublist ((settledOrders env draw P s).map Prod.snd)
      (sellerOrdersAsc env draw P s) :=
    (ht.map Prod.snd).trans (map_snd_zip_sublist _ _)
  constructor
  · have horders :
        (↑((settledOrders env draw P s).map Prod.fst) : Multiset RoundOrder) ≤
          roundBuyerOrders env draw P s := by
      calc
        (↑((settledOrders env draw P s).map Prod.fst) : Multiset RoundOrder) ≤
            ↑(buyerOrdersDesc env draw P s) := Multiset.coe_le.mpr hbsub.subperm
        _ = roundBuyerOrders env draw P s := Multiset.sort_eq _ _
    have hm := Multiset.map_le_map
      (f := fun o : RoundOrder => env.val o.lineage) horders
    simpa [settledValueMatching, roundValueBook, roundBuyerOrders, buyerOrder,
      List.map_map, Function.comp_def] using hm
  · have horders :
        (↑((settledOrders env draw P s).map Prod.snd) : Multiset RoundOrder) ≤
          roundSellerOrders env draw P s := by
      calc
        (↑((settledOrders env draw P s).map Prod.snd) : Multiset RoundOrder) ≤
            ↑(sellerOrdersAsc env draw P s) := Multiset.coe_le.mpr hssub.subperm
        _ = roundSellerOrders env draw P s := Multiset.sort_eq _ _
    have hm := Multiset.map_le_map
      (f := fun o : RoundOrder => env.cost o.lineage) horders
    simpa [settledValueMatching, roundCostBook, roundSellerOrders, sellerOrder,
      List.map_map, Function.comp_def] using hm

theorem callProfits_sum_eq_matchSurplus (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P : Pop) (s : Seed nGrid) :
    (callProfits env draw k P s).sum =
      matchSurplus (settledValueMatching env draw P s) := by
  rw [callProfits, List.sum_append, List.sum_replicate]
  simp only [nsmul_zero, add_zero, clearedTradeProfits_sum]
  simp [matchSurplus, settledValueMatching, List.map_map, Function.comp_def]

/-- T3': realized round surplus is bounded by the exact feasible-surplus benchmark. -/
theorem round_cap (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (P : Pop) (s : Seed nGrid) :
    (callProfits env draw k P s).sum ≤
      maxFeasibleSurplus (roundValueBook env P) (roundCostBook env P) := by
  rw [callProfits_sum_eq_matchSurplus]
  exact surplus_optimality _ _ _ (settledValueMatching_isMatching env draw P s)

/-- T4/E1b: Wave 3's carrying-capacity inequality for the concrete call auction. -/
theorem carrying_capacity_call_auction {nGrid : ℕ}
    (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1)
    (c σ : ℚ) (hc : 0 < c) (hσ : 0 < σ)
    (P0 : Pop) (seeds : ℕ → Seed nGrid) (hP0 : GoodPop P0) (T : ℕ) :
    c * (Finset.range T).sum (fun t =>
      (popSize (traj (callAuction env draw k hk).toInstitution c σ P0 seeds (t + 1)) : ℚ)) ≤
      2 * (totalWealth P0 + (T : ℚ) * (callAuction env draw k hk).Smax) := by
  exact carrying_capacity (callAuction env draw k hk) c σ hc hσ P0 seeds hP0 T

/-- T4/E4: if even one agent's rent exceeds capacity, extinction is permanent. -/
theorem extinction_call_auction {nGrid : ℕ}
    (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1)
    (c σ : ℚ) (hc : 0 < c) (hσ : 0 < σ)
    (hsub : (callAuction env draw k hk).Smax < c)
    (P0 : Pop) (seeds : ℕ → Seed nGrid) (hP0 : GoodPop P0) :
    ∃ T : ℕ, (T : ℚ) ≤ totalWealth P0 /
          (c - (callAuction env draw k hk).Smax) + 1 ∧
      Extinct (callAuction env draw k hk).toInstitution c σ P0 seeds T ∧
      ∀ u, Extinct (callAuction env draw k hk).toInstitution c σ P0 seeds (T + u) := by
  exact extinction (callAuction env draw k hk) c σ hc hσ hsub P0 seeds hP0

end ZIT
