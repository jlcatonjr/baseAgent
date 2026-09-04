# ZITCDAInterface manifest — Wave 5B

Date: 2026-09-03  
Toolchain: Lean 4 / Mathlib v4.32.1  
Module: `AgenticCapital.ZITCDAInterface`

## Spec mapping and statement inventory

- B5.1 — `CDATrade` (line 20) carries finite buyer/seller indices, price, bid,
  ask, spread evidence, and both admissibility inequalities.  `cdaOwners` (32)
  is the literal owner diary.  `CDARound` (41) requires cross-side owner
  `Nodup` and `trades.length ≤ Q`.
- B5.2 — `cdaBuyerGain`, `cdaSellerGain`, `cdaTradeSurplus`,
  `cdaContribution`, `cdaProfitsFromTrades`, and `cdaProfits` (48–70).
  `cdaProfits_length` (72), `cdaProfits_nonneg` (111), and
  `cdaProfits_sum_eq_tradeSurplus` (144) certify the population-order vector.
- B5.3 — `cdaTradeSurplus_le_band` (150), `cdaProfits_cap` (156),
  `CDAProtocol` (174), and `cdaInstitution` (178) discharge
  `IRInstitution` with `Smax = Q * (vMax - cMin)`.
  `carrying_capacity_CDA` (186) and `extinction_CDA` (198) are direct Wave 3
  instantiations.
- B5.4 — the load-bearing-capacity comment (lines 210–223) gives the explicit
  `2n`-agent / `n`-trade family, and `uncapped_CDA_surplus_family` (225)
  kernel-checks its `n * (vMax - cMin)` arithmetic.
- Required in-file axiom audit: lines 232–243 cover every delivered theorem
  and the `cdaInstitution` definition.

## Altitude and interface honesty

`CDAProtocol` is abstract over sequencing, time priority, and internal book
dynamics.  It is concrete about the complete executed-trade output.  The
theorem therefore applies to any harness—including Jim's—only when that
harness produces the certified `CDARound` fields.  It is an interface theorem,
not an analogy claim.

## Fallback flags

None.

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
  its comment; required because the live root previously had no such target.
- `.gitignore`: one negation line for the new root `AgenticCapital.lean`, so
  the required root import is not hidden by the existing root-`*.lean` rule.

## Verification

An isolated full `lake build AgenticCapital` succeeded against Mathlib
v4.32.1 at revision `520045ab14e26149ee970e2e617ca04b09bde5d6`
(`8662` jobs).  Final hashes are reported with the return packet.
