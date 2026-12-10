# ZIT Wave 3 manifest

Source: `AgenticCapital/ZITEntryCapacity.lean`

Imports: `AgenticCapital.ZITProfitWealth` (Wave 2 D9--D15 contract, which imports Wave 1).

## Specification repair

The prose rule `bankroll >= sigma` is inconsistent with its own strict `GoodPop` invariant: an agent with bankroll exactly `sigma` would spawn, remain in the population with bankroll zero, and falsify `GoodPop` immediately. The formal `spawnable` test is therefore the smallest one-symbol repair, `sigma < bankroll`, meaning that the parent can pay the spawn cost and remain solvent. All supplied bonanza and no-trade traces are unchanged.

## Definitions D16--D22

- D16: `Pop`, `popSize`, and `totalWealth` model position-indexed trader populations, headcount, and aggregate bankroll.
- D17: `Institution` supplies length-preserving profit vectors and a realized-surplus cap; `IRInstitution` adds componentwise nonnegative profit; `realizedMarketSurplus` is the distributed-profit sum.
- D18: `market`, `rent`, `exit`, `entryParents`, `entryChildren`, `entry`, and `step` implement the fixed market-to-rent-to-exit-to-entry order. Entry is deterministic, appends one same-lineage child per spawnable parent, and conserves wealth.
- D19: `traj` iterates `step` over a seed stream; `survivors` counts the post-exit, pre-entry population in each round.
- D20: `GoodPop` says every round-start bankroll is strictly positive.
- D21: `Extinct` says trajectory headcount is zero.
- D22: `survives` reuses Wave 2's polymorphic `wealth` process and requires strict solvency through an inclusive horizon.

## Theorem inventory

- `traj_zero`: the trajectory starts at `P0`.
- `traj_succ`: the successor trajectory state is one four-phase step.
- `entry_conserve`: spawning transfers `sigma` from each parent to its child without changing aggregate wealth.
- `spawn_rate`: entry creates at most one child per survivor, so post-entry size is at most twice pre-entry size.
- `market_length`: the institution's profit-length invariant makes the market phase roster-preserving.
- `market_wealth`: market wealth equals prior wealth plus realized market surplus.
- `good_market`: individual rationality preserves strict positivity through the market phase.
- `exit_credit`: removed debt can increase recorded wealth by at most one rent tick per removed trader.
- `good_step`: the exit filter and strict-spawn repair make every successor population good.
- `traj_good`: a good initial population remains good along the trajectory (L-inv).
- `traj_wealth_nonneg`: every good trajectory state has nonnegative aggregate wealth (L-W-nonneg).
- `step_potential`: one-step wealth is at most prior wealth plus `Smax` minus survivor rent.
- `traj_step_potential`: trajectory form of the one-step potential inequality.
- `step_empty`: an empty population maps to an empty population.
- `absorbing`: extinction persists for the next round (L-absorbing).
- `extinction_permanent`: extinction persists for every later offset.
- `survivor_rent_bound`: E1a, `c * sum_{t<T} survivors(t) <= W(P0) + T*Smax`.
- `carrying_capacity`: E1b, `c * sum_{t<T} n(t+1) <= 2 * (W(P0) + T*Smax)`.
- `extinction`: E4, when `Smax < c`, extinction occurs at some natural `T <= W(P0)/(c-Smax)+1` and remains permanent.
- `L3_survival_floor`: E5a, any nonnegative-profit wealth process survives through `T` when `T*c < w0`.
- `L3_buyer_survival_floor`: E5a instantiated for the L3 buyer.
- `L3_seller_survival_floor`: E5a instantiated for the L3 seller.
- `L0_early_death_witness`: E5b's constant-seed L0 seller has wealth `1/8` after round one and `-7/4` after round two, hence is bankrupt by round two.
- `L3_same_budget_survives_seven`: the same `w0 = 2`, `c = 1/4` budget keeps both L3 roles solvent through round seven.
- `bonanza_trajectory_crosscheck`: bonanza bankrolls are `[3/4,1]`, `[1/2,3/4,1]`, and `[1/4,1/2,3/4,1]` after rounds one through three.
- `bonanza_size_crosscheck`: the corresponding bonanza headcounts are `2`, `3`, and `4`.
- `bonanza_capacity_crosscheck`: the concrete `T = 3` E1b arithmetic is `9/4 <= 8`.
- `bonanza_lineage_crosscheck`: every round-three bonanza trader retains lineage zero.
- `noTrade_extinction_crosscheck`: no-trade headcount is zero at rounds four and five.

## Scope

- Required E1a, E1b, E4, E5a, and E5b are implemented.
- Optional E1c and E5c are not attempted.
- Wave 4 call-auction internals and the deferred lineage-stake theorems are not implemented.

## Verification

- Repository replay: Lean `4.28.0-rc1` with the repository Mathlib checkout.
- Clean stable replay: Lean `4.32.1` with Mathlib `v4.32.1` in `/private/tmp/ZITStableCheck-20260901`.
- Build order in both environments: `ZITSinglePair.lean`, `ZITProfitWealth.lean`, then `ZITEntryCapacity.lean`, with the containing project root on `LEAN_PATH`.
- The source contains no `sorry`, declaration `axiom`, `unsafe`, `native_decide`, or `admit`.
- Every printed theorem dependency is a subset of `{propext, Classical.choice, Quot.sound}`; no theorem reports `sorryAx`.
- As in the final Wave 2 source, concrete rational checks use `norm_num`. This produces ordinary kernel-checked proof terms; direct `decide` does not reduce nontrivial imported rational operations in either accepted toolchain, and `native_decide` remains forbidden.
