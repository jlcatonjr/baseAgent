-- PostulateInconsistency.agda
-- Demonstrates that `greedy-optimal` as stated is FALSE, hence the
-- postulate makes the development inconsistent.
-- Instantiation: bs = [1], as = [] (greedy count 0), as' = [0]
-- (cross count 1, since the ask 0 crosses the bid 1).
-- The postulate then inhabits 1 ≤ℕ 0, from which ⊥ follows.
module PostulateInconsistency where

open import Data.Rational using (0ℚ; 1ℚ)
open import Data.List using ([]; _∷_)
open import Data.Empty using (⊥)
open import SortedOrderBook using (sd-nil; sd-sing)
open import GreedyMatchAuction using (greedy-optimal)

falso : ⊥
falso with greedy-optimal (1ℚ ∷ []) [] (0ℚ ∷ []) sd-sing sd-nil
... | ()
