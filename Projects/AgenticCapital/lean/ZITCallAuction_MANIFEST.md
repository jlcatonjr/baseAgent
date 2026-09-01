# ZIT Wave 4 manifest

Source: `AgenticCapital/ZITCallAuction.lean` (imports Waves 1--3).  Target toolchain:
Lean 4 / Mathlib v4.32.1.

## Clearing and pricing

- `ascSort_sorted` — ascending multiset sort is pairwise nondecreasing.
- `descSort_sorted` — descending multiset sort is pairwise nonincreasing.
- `asksAsc_sorted` — the ascending ask book is sorted.
- `bidsDesc_sorted` — the descending bid book is sorted.
- `asksDesc_sorted` — the descending ask book used by the volume scan is sorted.
- `coe_ascSort` — ascending sorting preserves the underlying multiset.
- `coe_descSort` — descending sorting preserves the underlying multiset.
- `mstar_le_pairs_length` — the breakeven-prefix length is within the bid/ask zip.
- `pairAt_eq_getElem` — the total pair lookup agrees with indexed lookup in range.
- `prefix_property` — a sorted book pair crosses exactly when its index is below `mstar`.
- `prefix_property_forward` — every index below `mstar` crosses.
- `prefix_property_reverse` — every in-range crossing index lies below `mstar`.
- `uniform_price_in_every_spread` — the marginal k-price lies in every cleared spread for `0 <= k <= 1`.
- `cleared_le_mstar` — capacity-truncated clearing never exceeds the breakeven count.
- `cleared_le_capacity` — capacity-truncated clearing never exceeds `Q`.

## Welfare optimality

- `pairing_invariance` — total matching surplus is selected values minus selected costs.
- `top_k_bound` — a selected sub-multiset's sum is at most the same-size top prefix.
- `bottom_k_bound` — a selected sub-multiset's sum is at least the same-size bottom prefix.
- `positive_part_domination` — any prefix sum is bounded by the sum of all positive parts.
- `surplus_optimality` — every book-respecting matching is bounded by `maxFeasibleSurplus`.
- `welfareMatching_isMatching` — the strictly positive sorted spreads form a valid matching.
- `surplus_achieved` — an actual matching realizes `maxFeasibleSurplus`.

## Volume scan and exchanges

- `greedy_achievable` — the descending/descending scan returns a crossing matching of length `greedyCount`.
- `exchange_raise_bid` — exchange case (i) installs a free head bid while preserving matching and crossing.
- `exchange_lower_ask` — exchange case (ii) installs a free head ask while preserving matching and crossing.
- `exchange_crosswise` — exchange case (iii) uncrosses two pairs while preserving both participant multisets.
- **`count_optimality` / A2b — NOT DELIVERED:** the exact universal cardinality theorem remains explicitly flagged in the source; no weaker theorem is substituted, as permitted by the task's stated fallback.

## Executable checks

- `divergence_witness` — the A3 books have `mstar = 1`, welfare benchmark `5`, and greedy count `2`.
- `divergence_value_surplus` — the specified greedy value matching has surplus `4 < 5`.
- `a3_clearing_crosscheck` — at `Q = 2`, `k = 1/2`, clearing is one unit at price `7/2`.
- `a3_profit_crosscheck` — cleared buyer and seller profits are `5/2`, total `5`, below the numeric cap `10`.
- `a3_cost7_has_no_admissible_ask` — formally records that cost `7` exceeds every supplied A3 ask.
- `empty_books_crosscheck` — empty books have zero clearing and zero feasible surplus.

## Concrete institution

- `round_bids_desc_eq` — sorting identity-carrying buyer orders yields the same quote list as the bid book.
- `round_asks_asc_eq` — sorting identity-carrying seller orders yields the same quote list as the ask book.
- `settledOrders_length` — identity-carrying settled orders have length `cleared Q`.
- `callProfits_length` — the concrete payoff list has exactly the population length.
- `callProfits_nonneg` — every concrete call-auction payoff is nonnegative for `0 <= k <= 1`.
- `callProfits_cap` — realized payoff sum is at most `Q * (vMax - cMin)`.
- `settledValueMatching_isMatching` — the executed value/cost pairs select actual population participants at most once.
- `callProfits_sum_eq_matchSurplus` — buyer and seller profits conserve executed value surplus.
- `round_cap` — realized surplus is bounded by the exact round value/cost welfare benchmark.
- `carrying_capacity_call_auction` — Wave 3's carrying-capacity inequality instantiated at `callAuction`.
- `extinction_call_auction` — Wave 3's permanent-extinction theorem instantiated at `callAuction`.

## Data inconsistency recorded by the formalization

The requested full A3 institutional cell cannot satisfy D30 with asks `{2,4,6}` and costs
`{1,5,7}`: no ask is at least cost `7`.  The pure book/arithmetic checks are retained exactly,
and `a3_cost7_has_no_admissible_ask` kernel-checks the incompatibility.  Constructing a concrete
`DrawScheme` for that cell would require correcting either the ask book or the cost book.
