import AgenticCapital.ZITCallAuction

/-!
# Identity-preserving call-auction profits (wave 5A)

Wave 4 deliberately separated the aggregate profit list from population
positions.  This module closes that interface fence.  Cleared `RoundOrder`
occurrences are consumed while the population is traversed from left to right;
membership and `Multiset.erase` make the allocation deterministic even when
orders coincide exactly.  In the usual tie case, the wave-4 `RoundOrder`
linear order (quote, bankroll, lineage) decides first.  If all three fields
coincide, the first still-unassigned population occurrence owns the order.

No definition below selects a witness by choice.
-/

namespace ZIT

/-! ## A5.1: deterministic ownership allocation -/

/-- The cleared buyer orders, with multiplicity, from exactly the wave-4 prefix. -/
def settledBuyerBook (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) : Multiset RoundOrder :=
  ↑((settledOrders env draw P s).map Prod.fst)

/-- The cleared seller orders, with multiplicity, from exactly the wave-4 prefix. -/
def settledSellerBook (env : MarketEnv) (draw : DrawScheme env nGrid)
    (P : Pop) (s : Seed nGrid) : Multiset RoundOrder :=
  ↑((settledOrders env draw P s).map Prod.snd)

/-- One population-position allocation record.  `side = true` means buyer. -/
structure OwnedAllocation where
  owner : ℕ
  trader : TraderState
  order : RoundOrder
  side : Bool
  cleared : Bool
  deriving DecidableEq

/-- The payment encoded by an ownership record. -/
def OwnedAllocation.profit (env : MarketEnv) (p : ℚ)
    (o : OwnedAllocation) : ℚ :=
  if o.cleared then
    if o.side then env.val o.order.lineage - p
    else p - env.cost o.order.lineage
  else 0

/--
Traverse the remaining population and consume cleared-order occurrences.
The fixed `P0` supplies the one wave-4 uniform price; `next` is the actual
population position of the head of `P`.
-/
def ownedAllocationsAux (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (P0 : Pop) (s : Seed nGrid) :
    ℕ → Pop → Multiset RoundOrder → Multiset RoundOrder →
      List OwnedAllocation
  | _, [], _, _ => []
  | next, a :: P, buyers, sellers =>
      if env.role a.lineage then
        let o := buyerOrder draw s a
        let hit := o ∈ buyers
        { owner := next, trader := a, order := o, side := true,
          cleared := hit } ::
          ownedAllocationsAux env draw k P0 s (next + 1) P
            (if hit then buyers.erase o else buyers) sellers
      else
        let o := sellerOrder draw s a
        let hit := o ∈ sellers
        { owner := next, trader := a, order := o, side := false,
          cleared := hit } ::
          ownedAllocationsAux env draw k P0 s (next + 1) P buyers
            (if hit then sellers.erase o else sellers)

/-- The identity-preserving ownership ledger in population order. -/
def ownedAllocations (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (P : Pop) (s : Seed nGrid) : List OwnedAllocation :=
  ownedAllocationsAux env draw k P s 0 P
    (settledBuyerBook env draw P s) (settledSellerBook env draw P s)

/-- A5.1: identity-preserving profits in population order. -/
def ownedProfits (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (P : Pop) (s : Seed nGrid) : List ℚ :=
  (ownedAllocations env draw k P s).map
    (OwnedAllocation.profit env (callPrice env draw k P s))

private theorem owned_map_fst_zip_sublist {α β : Type*} (xs : List α) :
    ∀ ys : List β, List.Sublist ((List.zip xs ys).map Prod.fst) xs := by
  induction xs with
  | nil => intro ys; simp
  | cons x xs ih =>
      intro ys
      cases ys with
      | nil => simp
      | cons y ys => simpa using (ih ys).cons_cons x

private theorem owned_map_snd_zip_sublist {α β : Type*} (ys : List β) :
    ∀ xs : List α, List.Sublist ((List.zip xs ys).map Prod.snd) ys := by
  induction ys with
  | nil => intro xs; simp
  | cons y ys ih =>
      intro xs
      cases xs with
      | nil => simp
      | cons x xs => simpa using (ih xs).cons_cons y

private theorem settledBuyerBook_le (env : MarketEnv)
    (draw : DrawScheme env nGrid) (P : Pop) (s : Seed nGrid) :
    settledBuyerBook env draw P s ≤ roundBuyerOrders env draw P s := by
  have ht : List.Sublist (settledOrders env draw P s)
      (List.zip (buyerOrdersDesc env draw P s) (sellerOrdersAsc env draw P s)) :=
    List.take_sublist _ _
  have hb := (ht.map Prod.fst).trans
    (owned_map_fst_zip_sublist (buyerOrdersDesc env draw P s)
      (sellerOrdersAsc env draw P s))
  calc
    settledBuyerBook env draw P s ≤
        ↑(buyerOrdersDesc env draw P s) := Multiset.coe_le.mpr hb.subperm
    _ = roundBuyerOrders env draw P s := Multiset.sort_eq _ _

private theorem settledSellerBook_le (env : MarketEnv)
    (draw : DrawScheme env nGrid) (P : Pop) (s : Seed nGrid) :
    settledSellerBook env draw P s ≤ roundSellerOrders env draw P s := by
  have ht : List.Sublist (settledOrders env draw P s)
      (List.zip (buyerOrdersDesc env draw P s) (sellerOrdersAsc env draw P s)) :=
    List.take_sublist _ _
  have hs := (ht.map Prod.snd).trans
    (owned_map_snd_zip_sublist (sellerOrdersAsc env draw P s)
      (buyerOrdersDesc env draw P s))
  calc
    settledSellerBook env draw P s ≤
        ↑(sellerOrdersAsc env draw P s) := Multiset.coe_le.mpr hs.subperm
    _ = roundSellerOrders env draw P s := Multiset.sort_eq _ _

private theorem ownedAllocationsAux_length (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P0 : Pop) (s : Seed nGrid)
    (next : ℕ) (P : Pop) (buyers sellers : Multiset RoundOrder) :
    (ownedAllocationsAux env draw k P0 s next P buyers sellers).length =
      P.length := by
  induction P generalizing next buyers sellers with
  | nil => simp [ownedAllocationsAux]
  | cons a P ih =>
      cases hr : env.role a.lineage <;>
        simp [ownedAllocationsAux, hr, ih]

/-- `ownedProfits` has exactly one entry per population position. -/
theorem ownedProfits_length (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (P : Pop) (s : Seed nGrid) :
    (ownedProfits env draw k P s).length = P.length := by
  simp [ownedProfits, ownedAllocations, ownedAllocationsAux_length]

private theorem ownedAllocationsAux_traders (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P0 : Pop) (s : Seed nGrid)
    (next : ℕ) (P : Pop) (buyers sellers : Multiset RoundOrder) :
    (ownedAllocationsAux env draw k P0 s next P buyers sellers).map
      OwnedAllocation.trader = P := by
  induction P generalizing next buyers sellers with
  | nil => simp [ownedAllocationsAux]
  | cons a P ih =>
      cases hr : env.role a.lineage <;>
        simp [ownedAllocationsAux, hr, ih]

private theorem ownedAllocationsAux_owners (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P0 : Pop) (s : Seed nGrid)
    (next : ℕ) (P : Pop) (buyers sellers : Multiset RoundOrder) :
    (ownedAllocationsAux env draw k P0 s next P buyers sellers).map
      OwnedAllocation.owner = List.range' next P.length := by
  induction P generalizing next buyers sellers with
  | nil => simp [ownedAllocationsAux]
  | cons a P ih =>
      cases hr : env.role a.lineage <;>
        simp [ownedAllocationsAux, hr, ih, List.range'_succ]

/-- The ownership ledger is literally in population order. -/
theorem ownedAllocations_population_order (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P : Pop) (s : Seed nGrid) :
    (ownedAllocations env draw k P s).map OwnedAllocation.trader = P ∧
    (ownedAllocations env draw k P s).map OwnedAllocation.owner =
      List.range P.length := by
  constructor
  · exact ownedAllocationsAux_traders env draw k P s 0 P _ _
  · simpa [ownedAllocations, List.range_eq_range'] using
      ownedAllocationsAux_owners env draw k P s 0 P
        (settledBuyerBook env draw P s) (settledSellerBook env draw P s)

private theorem ownedAllocationsAux_lineage (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P0 : Pop) (s : Seed nGrid)
    (next : ℕ) (P : Pop) (buyers sellers : Multiset RoundOrder)
    {allocation : OwnedAllocation}
    (ha : allocation ∈
      ownedAllocationsAux env draw k P0 s next P buyers sellers) :
    allocation.order.lineage = allocation.trader.lineage := by
  induction P generalizing next buyers sellers with
  | nil => simp [ownedAllocationsAux] at ha
  | cons a P ih =>
      cases hr : env.role a.lineage with
      | false =>
          let o := sellerOrder draw s a
          by_cases hit : o ∈ sellers
          · have hmem : allocation =
                { owner := next, trader := a, order := o, side := false,
                  cleared := true } ∨
                allocation ∈ ownedAllocationsAux env draw k P0 s
                  (next + 1) P buyers (sellers.erase o) := by
              simpa [ownedAllocationsAux, hr, o, hit] using ha
            rcases hmem with hEq | hTail
            · subst allocation
              simp [o, sellerOrder]
            · exact ih (next := next + 1) (buyers := buyers)
                (sellers := sellers.erase o) hTail
          · have hmem : allocation =
                { owner := next, trader := a, order := o, side := false,
                  cleared := false } ∨
                allocation ∈ ownedAllocationsAux env draw k P0 s
                  (next + 1) P buyers sellers := by
              simpa [ownedAllocationsAux, hr, o, hit] using ha
            rcases hmem with hEq | hTail
            · subst allocation
              simp [o, sellerOrder]
            · exact ih (next := next + 1) (buyers := buyers)
                (sellers := sellers) hTail
      | true =>
          let o := buyerOrder draw s a
          by_cases hit : o ∈ buyers
          · have hmem : allocation =
                { owner := next, trader := a, order := o, side := true,
                  cleared := true } ∨
                allocation ∈ ownedAllocationsAux env draw k P0 s
                  (next + 1) P (buyers.erase o) sellers := by
              simpa [ownedAllocationsAux, hr, o, hit] using ha
            rcases hmem with hEq | hTail
            · subst allocation
              simp [o, buyerOrder]
            · exact ih (next := next + 1) (buyers := buyers.erase o)
                (sellers := sellers) hTail
          · have hmem : allocation =
                { owner := next, trader := a, order := o, side := true,
                  cleared := false } ∨
                allocation ∈ ownedAllocationsAux env draw k P0 s
                  (next + 1) P buyers sellers := by
              simpa [ownedAllocationsAux, hr, o, hit] using ha
            rcases hmem with hEq | hTail
            · subst allocation
              simp [o, buyerOrder]
            · exact ih (next := next + 1) (buyers := buyers)
                (sellers := sellers) hTail

/-- Every allocation's carried order belongs to that exact population agent. -/
theorem ownedAllocation_lineage_identity (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P : Pop) (s : Seed nGrid)
    {allocation : OwnedAllocation}
    (ha : allocation ∈ ownedAllocations env draw k P s) :
    allocation.order.lineage = allocation.trader.lineage := by
  exact ownedAllocationsAux_lineage env draw k P s 0 P _ _ ha

private theorem ownedAllocationsAux_sum (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P0 : Pop) (s : Seed nGrid)
    (next : ℕ) (P : Pop) (buyers sellers : Multiset RoundOrder)
    (hbuyers : buyers ≤ roundBuyerOrders env draw P s)
    (hsellers : sellers ≤ roundSellerOrders env draw P s) :
    ((ownedAllocationsAux env draw k P0 s next P buyers sellers).map
        (OwnedAllocation.profit env (callPrice env draw k P0 s))).sum =
      (buyers.map (fun o => env.val o.lineage - callPrice env draw k P0 s)).sum +
      (sellers.map (fun o => callPrice env draw k P0 s - env.cost o.lineage)).sum := by
  induction P generalizing next buyers sellers with
  | nil =>
      have hb0 : buyers = 0 := by
        exact bot_unique (by simpa [roundBuyerOrders, buyerAgents] using hbuyers)
      have hs0 : sellers = 0 := by
        exact bot_unique (by simpa [roundSellerOrders, sellerAgents] using hsellers)
      subst buyers
      subst sellers
      simp [ownedAllocationsAux]
  | cons a P ih =>
      cases hr : env.role a.lineage with
      | false =>
          let o := sellerOrder draw s a
          have hbTail : buyers ≤ roundBuyerOrders env draw P s := by
            simpa [roundBuyerOrders, buyerAgents, hr] using hbuyers
          have hsCons : sellers ≤ o ::ₘ roundSellerOrders env draw P s := by
            simpa [o, roundSellerOrders, sellerAgents, hr] using hsellers
          by_cases hit : o ∈ sellers
          · have hsTail : sellers.erase o ≤ roundSellerOrders env draw P s :=
              Multiset.erase_le_iff_le_cons.mpr hsCons
            have hrec := ih (next := next + 1) (buyers := buyers)
              (sellers := sellers.erase o) hbTail hsTail
            have hsum :
                (sellers.map (fun x =>
                  callPrice env draw k P0 s - env.cost x.lineage)).sum =
                  (callPrice env draw k P0 s - env.cost o.lineage) +
                    ((sellers.erase o).map (fun x =>
                      callPrice env draw k P0 s - env.cost x.lineage)).sum := by
              rw [← Multiset.cons_erase hit]
              simp
            simp only [ownedAllocationsAux, OwnedAllocation.profit, hr, o, hit,
              Bool.false_eq_true, if_false, if_true, decide_true,
              List.map_cons, List.sum_cons]
            rw [hrec, hsum]
            dsimp [o, sellerOrder]
            ring
          · have hsTail : sellers ≤ roundSellerOrders env draw P s :=
              (Multiset.le_cons_of_notMem hit).mp hsCons
            have hrec := ih (next := next + 1) (buyers := buyers)
              (sellers := sellers) hbTail hsTail
            simp [ownedAllocationsAux, OwnedAllocation.profit, hr, o, hit, hrec]
      | true =>
          let o := buyerOrder draw s a
          have hbCons : buyers ≤ o ::ₘ roundBuyerOrders env draw P s := by
            simpa [o, roundBuyerOrders, buyerAgents, hr] using hbuyers
          have hsTail : sellers ≤ roundSellerOrders env draw P s := by
            simpa [roundSellerOrders, sellerAgents, hr] using hsellers
          by_cases hit : o ∈ buyers
          · have hbTail : buyers.erase o ≤ roundBuyerOrders env draw P s :=
              Multiset.erase_le_iff_le_cons.mpr hbCons
            have hrec := ih (next := next + 1) (buyers := buyers.erase o)
              (sellers := sellers) hbTail hsTail
            have hsum :
                (buyers.map (fun x =>
                  env.val x.lineage - callPrice env draw k P0 s)).sum =
                  (env.val o.lineage - callPrice env draw k P0 s) +
                    ((buyers.erase o).map (fun x =>
                      env.val x.lineage - callPrice env draw k P0 s)).sum := by
              rw [← Multiset.cons_erase hit]
              simp
            simp only [ownedAllocationsAux, OwnedAllocation.profit, hr, o, hit,
              if_true, decide_true, List.map_cons, List.sum_cons]
            rw [hrec, hsum]
            dsimp [o, buyerOrder]
            ring
          · have hbTail : buyers ≤ roundBuyerOrders env draw P s :=
              (Multiset.le_cons_of_notMem hit).mp hbCons
            have hrec := ih (next := next + 1) (buyers := buyers)
              (sellers := sellers) hbTail hsTail
            simp [ownedAllocationsAux, OwnedAllocation.profit, hr, o, hit, hrec]

private theorem split_trade_profits_sum (env : MarketEnv) (price : ℚ)
    (trades : List (RoundOrder × RoundOrder)) :
    (trades.map (fun t => env.val t.1.lineage - price)).sum +
      (trades.map (fun t => price - env.cost t.2.lineage)).sum =
      (trades.flatMap fun t =>
        [env.val t.1.lineage - price, price - env.cost t.2.lineage]).sum := by
  induction trades with
  | nil => simp
  | cons trade trades ih =>
      simp only [List.map_cons, List.sum_cons, List.flatMap_cons,
        List.sum_append, List.sum_nil]
      rw [← ih]
      ring

/-! ## A5.2: aggregate agreement -/

/-- A5.2: ownership only permutes where the wave-4 aggregate is paid. -/
theorem ownedProfits_sum_eq_callProfits (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P : Pop) (s : Seed nGrid) :
    (ownedProfits env draw k P s).sum =
      (callProfits env draw k P s).sum := by
  rw [ownedProfits, ownedAllocations]
  rw [ownedAllocationsAux_sum env draw k P s 0 P
    (settledBuyerBook env draw P s) (settledSellerBook env draw P s)
    (settledBuyerBook_le env draw P s) (settledSellerBook_le env draw P s)]
  rw [callProfits, List.sum_append, List.sum_replicate]
  simp only [nsmul_zero, add_zero]
  simp only [settledBuyerBook, settledSellerBook, Multiset.sum_coe,
    Multiset.map_coe, List.map_map, Function.comp_def]
  exact split_trade_profits_sum env (callPrice env draw k P s)
    (settledOrders env draw P s)

/-! ## A5.3: individual faithfulness -/

def ownedClearedBidBook (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (P : Pop) (s : Seed nGrid) : Multiset RoundOrder :=
  ↑(((ownedAllocations env draw k P s).filter
      (fun o => o.side && o.cleared)).map OwnedAllocation.order)

def ownedClearedAskBook (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (P : Pop) (s : Seed nGrid) : Multiset RoundOrder :=
  ↑(((ownedAllocations env draw k P s).filter
      (fun o => (!o.side) && o.cleared)).map OwnedAllocation.order)

private theorem ownedAllocationsAux_bidBook (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P0 : Pop) (s : Seed nGrid)
    (next : ℕ) (P : Pop) (buyers sellers : Multiset RoundOrder)
    (hbuyers : buyers ≤ roundBuyerOrders env draw P s)
    (hsellers : sellers ≤ roundSellerOrders env draw P s) :
    ↑(((ownedAllocationsAux env draw k P0 s next P buyers sellers).filter
        (fun o => o.side && o.cleared)).map OwnedAllocation.order) = buyers := by
  induction P generalizing next buyers sellers with
  | nil =>
      have hb0 : buyers = 0 := by
        exact bot_unique (by simpa [roundBuyerOrders, buyerAgents] using hbuyers)
      subst buyers
      simp [ownedAllocationsAux]
  | cons a P ih =>
      cases hr : env.role a.lineage with
      | false =>
          let o := sellerOrder draw s a
          have hbTail : buyers ≤ roundBuyerOrders env draw P s := by
            simpa [roundBuyerOrders, buyerAgents, hr] using hbuyers
          have hsCons : sellers ≤ o ::ₘ roundSellerOrders env draw P s := by
            simpa [o, roundSellerOrders, sellerAgents, hr] using hsellers
          by_cases hit : o ∈ sellers
          · have hsTail : sellers.erase o ≤ roundSellerOrders env draw P s :=
              Multiset.erase_le_iff_le_cons.mpr hsCons
            simpa [ownedAllocationsAux, hr, o, hit] using
              ih (next := next + 1) (buyers := buyers)
                (sellers := sellers.erase o) hbTail hsTail
          · have hsTail : sellers ≤ roundSellerOrders env draw P s :=
              (Multiset.le_cons_of_notMem hit).mp hsCons
            simpa [ownedAllocationsAux, hr, o, hit] using
              ih (next := next + 1) (buyers := buyers)
                (sellers := sellers) hbTail hsTail
      | true =>
          let o := buyerOrder draw s a
          have hbCons : buyers ≤ o ::ₘ roundBuyerOrders env draw P s := by
            simpa [o, roundBuyerOrders, buyerAgents, hr] using hbuyers
          have hsTail : sellers ≤ roundSellerOrders env draw P s := by
            simpa [roundSellerOrders, sellerAgents, hr] using hsellers
          by_cases hit : o ∈ buyers
          · have hbTail : buyers.erase o ≤ roundBuyerOrders env draw P s :=
              Multiset.erase_le_iff_le_cons.mpr hbCons
            have hrec := ih (next := next + 1) (buyers := buyers.erase o)
              (sellers := sellers) hbTail hsTail
            have hdecomp : buyers = o ::ₘ buyers.erase o :=
              (Multiset.cons_erase hit).symm
            simp [ownedAllocationsAux, hr, o, hit]
            change o ::ₘ
              ↑(((ownedAllocationsAux env draw k P0 s (next + 1) P
                (buyers.erase o) sellers).filter
                (fun x => x.side && x.cleared)).map OwnedAllocation.order) = buyers
            rw [hrec]
            exact hdecomp.symm
          · have hbTail : buyers ≤ roundBuyerOrders env draw P s :=
              (Multiset.le_cons_of_notMem hit).mp hbCons
            simpa [ownedAllocationsAux, hr, o, hit] using
              ih (next := next + 1) (buyers := buyers)
                (sellers := sellers) hbTail hsTail

private theorem ownedAllocationsAux_askBook (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P0 : Pop) (s : Seed nGrid)
    (next : ℕ) (P : Pop) (buyers sellers : Multiset RoundOrder)
    (hbuyers : buyers ≤ roundBuyerOrders env draw P s)
    (hsellers : sellers ≤ roundSellerOrders env draw P s) :
    ↑(((ownedAllocationsAux env draw k P0 s next P buyers sellers).filter
        (fun o => (!o.side) && o.cleared)).map OwnedAllocation.order) = sellers := by
  induction P generalizing next buyers sellers with
  | nil =>
      have hs0 : sellers = 0 := by
        exact bot_unique (by simpa [roundSellerOrders, sellerAgents] using hsellers)
      subst sellers
      simp [ownedAllocationsAux]
  | cons a P ih =>
      cases hr : env.role a.lineage with
      | false =>
          let o := sellerOrder draw s a
          have hbTail : buyers ≤ roundBuyerOrders env draw P s := by
            simpa [roundBuyerOrders, buyerAgents, hr] using hbuyers
          have hsCons : sellers ≤ o ::ₘ roundSellerOrders env draw P s := by
            simpa [o, roundSellerOrders, sellerAgents, hr] using hsellers
          by_cases hit : o ∈ sellers
          · have hsTail : sellers.erase o ≤ roundSellerOrders env draw P s :=
              Multiset.erase_le_iff_le_cons.mpr hsCons
            have hrec := ih (next := next + 1) (buyers := buyers)
              (sellers := sellers.erase o) hbTail hsTail
            have hdecomp : sellers = o ::ₘ sellers.erase o :=
              (Multiset.cons_erase hit).symm
            simp [ownedAllocationsAux, hr, o, hit]
            change o ::ₘ
              ↑(((ownedAllocationsAux env draw k P0 s (next + 1) P buyers
                (sellers.erase o)).filter
                (fun x => (!x.side) && x.cleared)).map OwnedAllocation.order) = sellers
            rw [hrec]
            exact hdecomp.symm
          · have hsTail : sellers ≤ roundSellerOrders env draw P s :=
              (Multiset.le_cons_of_notMem hit).mp hsCons
            simpa [ownedAllocationsAux, hr, o, hit] using
              ih (next := next + 1) (buyers := buyers)
                (sellers := sellers) hbTail hsTail
      | true =>
          let o := buyerOrder draw s a
          have hbCons : buyers ≤ o ::ₘ roundBuyerOrders env draw P s := by
            simpa [o, roundBuyerOrders, buyerAgents, hr] using hbuyers
          have hsTail : sellers ≤ roundSellerOrders env draw P s := by
            simpa [roundSellerOrders, sellerAgents, hr] using hsellers
          by_cases hit : o ∈ buyers
          · have hbTail : buyers.erase o ≤ roundBuyerOrders env draw P s :=
              Multiset.erase_le_iff_le_cons.mpr hbCons
            simpa [ownedAllocationsAux, hr, o, hit] using
              ih (next := next + 1) (buyers := buyers.erase o)
                (sellers := sellers) hbTail hsTail
          · have hbTail : buyers ≤ roundBuyerOrders env draw P s :=
              (Multiset.le_cons_of_notMem hit).mp hbCons
            simpa [ownedAllocationsAux, hr, o, hit] using
              ih (next := next + 1) (buyers := buyers)
                (sellers := sellers) hbTail hsTail

/-- Bidirectional, multiplicity-sensitive ownership characterization for bids. -/
theorem owned_cleared_bid_iff_wave4 (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P : Pop) (s : Seed nGrid) :
    ownedClearedBidBook env draw k P s = settledBuyerBook env draw P s := by
  exact ownedAllocationsAux_bidBook env draw k P s 0 P _ _
    (settledBuyerBook_le env draw P s) (settledSellerBook_le env draw P s)

/-- Bidirectional, multiplicity-sensitive ownership characterization for asks. -/
theorem owned_cleared_ask_iff_wave4 (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P : Pop) (s : Seed nGrid) :
    ownedClearedAskBook env draw k P s = settledSellerBook env draw P s := by
  exact ownedAllocationsAux_askBook env draw k P s 0 P _ _
    (settledBuyerBook_le env draw P s) (settledSellerBook_le env draw P s)

/-- A cleared owner gets the appropriate side's exact uniform-price payment. -/
theorem ownedAllocation_payment_characterization (env : MarketEnv) (p : ℚ)
    (o : OwnedAllocation) :
    (o.cleared = false → o.profit env p = 0) ∧
    (o.side = true → o.cleared = true →
      o.profit env p = env.val o.order.lineage - p) ∧
    (o.side = false → o.cleared = true →
      o.profit env p = p - env.cost o.order.lineage) := by
  cases hs : o.side <;> cases hc : o.cleared <;>
    simp [OwnedAllocation.profit, hs, hc]

/-- A5.3 at the owner grain: the paid lineage is the owner's lineage. -/
theorem owned_owner_payment_characterization (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (P : Pop) (s : Seed nGrid)
    {o : OwnedAllocation} (ho : o ∈ ownedAllocations env draw k P s) :
    (o.cleared = false →
      o.profit env (callPrice env draw k P s) = 0) ∧
    (o.side = true → o.cleared = true →
      o.profit env (callPrice env draw k P s) =
        env.val o.trader.lineage - callPrice env draw k P s) ∧
    (o.side = false → o.cleared = true →
      o.profit env (callPrice env draw k P s) =
        callPrice env draw k P s - env.cost o.trader.lineage) := by
  have hlineage := ownedAllocation_lineage_identity env draw k P s ho
  cases hs : o.side <;> cases hc : o.cleared <;>
    simp [OwnedAllocation.profit, hs, hc, hlineage]

/--
Exact numeric nonzero characterization.  The extra strict-gain conjunct is
mathematically necessary: a cleared order on a zero-rent boundary is paid
exactly `0`.
-/
theorem ownedAllocation_nonzero_iff_cleared_and_strict
    (env : MarketEnv) (p : ℚ) (o : OwnedAllocation) :
    o.profit env p ≠ 0 ↔
      o.cleared = true ∧
        (if o.side then env.val o.order.lineage - p
         else p - env.cost o.order.lineage) ≠ 0 := by
  cases hs : o.side <;> cases hc : o.cleared <;>
    simp [OwnedAllocation.profit, hs, hc]

private theorem settledBuyerGain_nonneg (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1)
    (P : Pop) (s : Seed nGrid) {o : RoundOrder}
    (ho : o ∈ settledBuyerBook env draw P s) :
    0 ≤ env.val o.lineage - callPrice env draw k P s := by
  rcases Multiset.mem_coe.mp ho with ho
  rcases List.mem_map.mp ho with ⟨trade, htrade, rfl⟩
  apply callProfits_nonneg env draw k hk P s
  apply List.mem_append.mpr
  left
  simp only [clearedTradeProfits, List.mem_flatMap]
  exact ⟨trade, htrade, by simp⟩

private theorem settledSellerGain_nonneg (env : MarketEnv)
    (draw : DrawScheme env nGrid) (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1)
    (P : Pop) (s : Seed nGrid) {o : RoundOrder}
    (ho : o ∈ settledSellerBook env draw P s) :
    0 ≤ callPrice env draw k P s - env.cost o.lineage := by
  rcases Multiset.mem_coe.mp ho with ho
  rcases List.mem_map.mp ho with ⟨trade, htrade, rfl⟩
  apply callProfits_nonneg env draw k hk P s
  apply List.mem_append.mpr
  left
  simp only [clearedTradeProfits, List.mem_flatMap]
  exact ⟨trade, htrade, by simp⟩

theorem ownedProfits_nonneg (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1) (P : Pop) (s : Seed nGrid)
    {pi : ℚ} (hpi : pi ∈ ownedProfits env draw k P s) : 0 ≤ pi := by
  rcases List.mem_map.mp hpi with ⟨allocation, ha, rfl⟩
  cases hc : allocation.cleared with
  | false => simp [OwnedAllocation.profit, hc]
  | true =>
      cases hs : allocation.side with
      | false =>
          have hmem : allocation.order ∈ ownedClearedAskBook env draw k P s := by
            apply Multiset.mem_coe.mpr
            apply List.mem_map.mpr
            refine ⟨allocation, ?_, rfl⟩
            exact List.mem_filter.mpr ⟨ha, by simp [hs, hc]⟩
          rw [owned_cleared_ask_iff_wave4] at hmem
          simpa [OwnedAllocation.profit, hc, hs] using
            settledSellerGain_nonneg env draw k hk P s hmem
      | true =>
          have hmem : allocation.order ∈ ownedClearedBidBook env draw k P s := by
            apply Multiset.mem_coe.mpr
            apply List.mem_map.mpr
            refine ⟨allocation, ?_, rfl⟩
            exact List.mem_filter.mpr ⟨ha, by simp [hs, hc]⟩
          rw [owned_cleared_bid_iff_wave4] at hmem
          simpa [OwnedAllocation.profit, hc, hs] using
            settledBuyerGain_nonneg env draw k hk P s hmem

/-!
The literal unconditional statement `profit ≠ 0 ↔ cleared` is false under
the accepted weak admissibility inequalities: a buyer may have
`bid = price = value` (and likewise a seller may have `cost = price = ask`).
The two book equalities above are the bidirectional identity characterization;
`ownedAllocation_nonzero_iff_cleared_and_strict` records the exact numeric
boundary.  No strict-margin assumption is silently added.
-/

/-! ## A5.4: re-discharge of the wave-3 interface -/

/-- The call auction with profits paid to the actual deterministic owners. -/
def callAuctionOwned (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1) : IRInstitution nGrid where
  Smax := (env.Q : ℚ) * (env.vMax - env.cMin)
  profits := ownedProfits env draw k
  len_eq := ownedProfits_length env draw k
  cap := by
    intro P s
    rw [ownedProfits_sum_eq_callProfits]
    exact callProfits_cap env draw k P s
  ir := ownedProfits_nonneg env draw k hk

theorem carrying_capacity_call_auction_owned {nGrid : ℕ}
    (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1)
    (c σ : ℚ) (hc : 0 < c) (hσ : 0 < σ)
    (P0 : Pop) (seeds : ℕ → Seed nGrid) (hP0 : GoodPop P0) (T : ℕ) :
    c * (Finset.range T).sum (fun t =>
      (popSize (traj (callAuctionOwned env draw k hk).toInstitution
        c σ P0 seeds (t + 1)) : ℚ)) ≤
      2 * (totalWealth P0 + (T : ℚ) *
        (callAuctionOwned env draw k hk).Smax) := by
  exact carrying_capacity (callAuctionOwned env draw k hk)
    c σ hc hσ P0 seeds hP0 T

theorem extinction_call_auction_owned {nGrid : ℕ}
    (env : MarketEnv) (draw : DrawScheme env nGrid)
    (k : ℚ) (hk : 0 ≤ k ∧ k ≤ 1)
    (c σ : ℚ) (hc : 0 < c) (hσ : 0 < σ)
    (hsub : (callAuctionOwned env draw k hk).Smax < c)
    (P0 : Pop) (seeds : ℕ → Seed nGrid) (hP0 : GoodPop P0) :
    ∃ T : ℕ, (T : ℚ) ≤ totalWealth P0 /
          (c - (callAuctionOwned env draw k hk).Smax) + 1 ∧
      Extinct (callAuctionOwned env draw k hk).toInstitution c σ P0 seeds T ∧
      ∀ u, Extinct (callAuctionOwned env draw k hk).toInstitution
        c σ P0 seeds (T + u) := by
  exact extinction (callAuctionOwned env draw k hk)
    c σ hc hσ hsub P0 seeds hP0

/-! ## Required wave-5 axiom audit -/

#print axioms ownedProfits_length
#print axioms ownedAllocations_population_order
#print axioms ownedAllocation_lineage_identity
#print axioms ownedProfits_sum_eq_callProfits
#print axioms owned_cleared_bid_iff_wave4
#print axioms owned_cleared_ask_iff_wave4
#print axioms ownedAllocation_payment_characterization
#print axioms owned_owner_payment_characterization
#print axioms ownedAllocation_nonzero_iff_cleared_and_strict
#print axioms ownedProfits_nonneg
#print axioms callAuctionOwned
#print axioms carrying_capacity_call_auction_owned
#print axioms extinction_call_auction_owned

end ZIT
