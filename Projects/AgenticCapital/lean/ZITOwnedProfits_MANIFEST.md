# ZITOwnedProfits manifest — Wave 5A

Date: 2026-09-03  
Toolchain: Lean 4 / Mathlib v4.32.1  
Module: `AgenticCapital.ZITOwnedProfits`

## Acceptance statement

**THE ATTRIBUTION FENCE IS DISCHARGED.** Cleared `RoundOrder` occurrences are
consumed with multiplicity and paid to deterministic population positions;
the resulting list remains aggregate-identical to Wave 4 and re-instantiates
`IRInstitution` with the same cap.

## Spec mapping and statement inventory

- A5.1 — `settledBuyerBook`, `settledSellerBook`, `OwnedAllocation`,
  `OwnedAllocation.profit`, `ownedAllocationsAux`, `ownedAllocations`, and
  `ownedProfits` (lines 22–84).  The recursion traverses population order and
  uses decidable multiset membership plus `erase`; definitions contain no
  choice-selected witnesses.
- Population/identity laws — `ownedProfits_length` (146),
  `ownedAllocations_population_order` (174), and
  `ownedAllocation_lineage_identity` (248).
- A5.2 — `ownedProfits_sum_eq_callProfits` (352).
- A5.3 — `owned_cleared_bid_iff_wave4` (496) and
  `owned_cleared_ask_iff_wave4` (503) are equality-of-multiset statements, so
  both directions and duplicate occurrences are covered;
  `ownedAllocation_payment_characterization` (510) and
  `owned_owner_payment_characterization` (521) give the exact buyer/seller
  payments and zero for every uncleared owner.
- Exact numeric boundary —
  `ownedAllocation_nonzero_iff_cleared_and_strict` (541).
- A5.4 — `ownedProfits_nonneg` (576), `callAuctionOwned` (615),
  `carrying_capacity_call_auction_owned` (626), and
  `extinction_call_auction_owned` (639).  The cap field rewrites with A5.2 and
  invokes Wave 4's `callProfits_cap`; it is not reproved from scratch.
- Required in-file axiom audit: lines 655–667 cover every delivered theorem
  and the `callAuctionOwned` definition.

## Tie and multiplicity discipline

Wave 4 first sorts by its `RoundOrder` linear order (quote, bankroll, lineage).
Wave 5 consumes the resulting cleared multiset while scanning the population
left-to-right.  Thus two equal quotes with distinguishable identity fields are
resolved by Wave 4, and two completely equal `RoundOrder` occurrences are
resolved by first still-unassigned population occurrence.  The bid/ask book
equalities prove that exactly the cleared multiplicity—and no extra
occurrence—is paid.

## Permitted-fallback flag

The spec's literal unqualified phrase “receives nonzero iff cleared” is false
under the accepted weak inequalities.  A cleared buyer may have
`bid = price = value`, or a cleared seller may have
`cost = price = ask`, and therefore receive exactly zero.  The source flags
this explicitly and proves the strongest faithful statements: exact cleared
book equivalence, exact owner payment, uncleared implies zero, and
`profit ≠ 0 ↔ cleared ∧ strict gain`.  No strict-margin premise was silently
added.  All other A5 items are delivered.

## Heartbeats and forbidden constructs

- Elevated `maxHeartbeats`: none in this module.
- `sorry`: none.
- New `axiom`: none.
- `native_decide`: none.
- `unsafe`: none.
- `partial def`: none.

The printed axiom sets are exactly `propext`, `Classical.choice`, and
`Quot.sound`; no `sorryAx` appears.

## Accepted-file / integration touches

- `ZITSinglePair.lean`: no changes.
- `ZITProfitWealth.lean`: no changes.
- `ZITEntryCapacity.lean`: no changes.
- `ZITCallAuction.lean`: no changes; A2b remains open at its existing source
  flag.
- New root `AgenticCapital.lean`, lines 1–6: imports the four accepted modules
  and the two Wave 5 modules.
- `lakefile.lean`: two-line `lean_lib AgenticCapital` target registration plus
  its comment; this repairs the previously missing named build target required
  by the spec.
- `.gitignore`: one negation line for the new root `AgenticCapital.lean`, so
  the required root import is reviewable rather than hidden by the existing
  root-`*.lean` ignore rule.

## Verification

An isolated full `lake build AgenticCapital` succeeded against Mathlib
v4.32.1 at revision `520045ab14e26149ee970e2e617ca04b09bde5d6`
(`8662` jobs).  Final hashes are reported with the return packet.
