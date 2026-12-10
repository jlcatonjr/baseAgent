# ZIT Wave 2 manifest

Source: `AgenticCapital/ZITProfitWealth.lean`

Imports: `AgenticCapital.ZITSinglePair` (Wave 1 D1--D8 contract).

## Definitions D9--D15

- D9: `price`, `l0Price`, `midpoint`, `l0Midpoint` implement admissible k-double-auction prices for L3 and L0 matches.
- D10: `buyerProfit`, `sellerProfit`, `l0BuyerProfit`, `l0SellerProfit` implement induced-value individual accounting; the four `*ProfitOfRound` functions return zero on no trade.
- D11: `TraderState` carries `bankroll : ℚ` and inert `lineage : ℕ`; `TraderState.withBankroll` changes only bankroll.
- D12--D13: `RentAdmissible c := 0 < c`; `wealthStep`, `stepB`, `stepS`, `l0StepB`, and `l0StepS` credit one round's profit and charge one rent tick `c`.
- D14: polymorphic `wealth` is instantiated by `wealthB`, `wealthS`, `l0WealthB`, and `l0WealthS`.
- D15: `Solvent w := 0 < w` and `Bankrupt w := w ≤ 0`.

## Theorem inventory

- `TraderState.withBankroll_lineage`: updating a bankroll leaves the inert lineage label unchanged.
- `wealth_zero`: polymorphic wealth at round zero equals the initial bankroll.
- `wealth_succ`: polymorphic wealth at the next round is prior wealth plus profit minus rent.
- `price_in_spread`: every admissibly priced certified L3 match has price between ask and bid.
- `l0_price_in_spread`: every admissibly priced crossed L0 match has price between ask and bid.
- `conservation`: L3 buyer and seller profits sum to the match surplus.
- `l0_conservation`: L0 buyer and seller profits sum to the L0 match surplus.
- `round_conservation`: L3 round profits sum to realized round surplus, including the no-trade zero case.
- `l0_round_conservation`: L0 round profits sum to realized round surplus, including the no-trade zero case.
- `roundSurplus_eq_simL3`: the Wave 2 L3 round-surplus function agrees with Wave 1 `simL3`.
- `l0RoundSurplus_eq_simL0`: the Wave 2 L0 round-surplus function agrees with Wave 1 `simL0`.
- `L3_individual_rationality`: both participants in a certified L3 match earn nonnegative profit.
- `buyerProfitOfRound_nonneg`: every L3 buyer round profit is nonnegative.
- `sellerProfitOfRound_nonneg`: every L3 seller round profit is nonnegative.
- `L0_negative_profit_witness`: the designated inverted-market L0 seller earns `-13/8 < 0`.
- `wealth_pair_law`: abstract two-account conservation telescopes wealth into initial wealth, realized surplus, and exactly two rent charges per round.
- `pair_wealth_law`: the abstract pair law instantiated for the L3 buyer and seller.
- `l0_pair_wealth_law`: the abstract pair law instantiated for the L0 buyer and seller.
- `wealth_drawdown_bound`: any nonnegative-profit wealth process can fall by at most one rent tick in a round.
- `L3_drawdown_bound`: both L3 roles satisfy the one-rent-tick drawdown bound.
- `wealth_solvency_overshoot`: a solvent nonnegative-profit trader finishes the next round strictly above `-c`.
- `L3_solvency_overshoot`: both solvent L3 roles satisfy the strict `-c` overshoot bound.
- `wealth_eq_linear_of_zero_profit`: zero profit in every round gives exact wealth `w0 - t*c`.
- `starvation_time`: zero-profit wealth has exact linear drain and bankruptcy iff `w0 ≤ t*c`.
- `L3_starvation_time`: the generic starvation law instantiated for an L3 no-trade stream.
- `L0_starvation_time`: the generic starvation law instantiated for an L0 no-trade stream.
- `L0_profit_floors`: nonnegative ask and `bid ≤ pmax` imply buyer floor `vB-pmax` and seller floor `-vS`.
- `witnessL0AccountingCrosscheck`: witness seed `(1,0)` has midpoint `3/8`, profits `5/8` and `-13/8`, total `-1`, and no L3 trade.
- `marketSeed20AccountingCrosscheck`: market seed `(2,0)` has bid `2`, ask `0`, midpoint `1`, profits `2` and `0`, total `2`.
- `marketSeed30AccountingCrosscheck`: market seed `(3,0)` has bid `3`, ask `0`, midpoint `3/2`, profits `3/2` and `1/2`, total `2`.
- `witnessEnv_no_L3_round`: no `n = 3` seed settles an L3 trade in `witnessEnv`.
- `witnessL3WealthSanity`: for every seed stream, four rent ticks of `1/4` exhaust each initial bankroll `1` in `witnessEnv` L3.
- `witnessL3WealthSanityCrosscheck`: the named constant-stream instance of the four-round wealth sanity law.

## Verification

- Pinned toolchain: Lean `4.28.0-rc1` with the repository Mathlib checkout.
- Build sequence: compile `ZITSinglePair.lean` to its module object, then compile `ZITProfitWealth.lean` with the repository root on `LEAN_PATH`.
- The source contains no `sorry`, declaration `axiom`, `unsafe`, or `native_decide`.
- Every printed theorem dependency is a subset of `{propext, Classical.choice, Quot.sound}`.
- Direct `decide` cannot reduce nontrivial `ℚ` arithmetic in this pinned toolchain because imported rational operations are opaque; the concrete rational checks therefore use `norm_num`, which emits ordinary kernel-checked proof terms and does not use native evaluation.
