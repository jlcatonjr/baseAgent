"""Institutions for `CDAMarketModel` that are not the harness CDA: Experiment 1's CDA variant and the call market.

* `kevin_cda` — Experiment 1's CDA variant (`ac_sim.py` `Run.run_period` / `end_period`, commit `84042e9`;
  `config/experiment1_v8.json`): the harness book and matching rule, grid menus, a fixed number of quote turns,
  the quiescence stop, a first-come-first-served stop at capacity `Q`, and end-of-period expiry and booking of
  late fills. Its period driver lives in `CDAMarketModel._period_kevin` (settings are model parameters).
* `call` — a uniform-price call market, as formalized in Agentic Capital's Lean development,
  `ZITCallAuction.lean` (`bookPairs`, `mstar`, `pstar`, `cleared`, `executed`) and `ZITOwnedProfits.lean`
  (`ownedAllocations`, `ownedProfits_sum_eq_callProfits`), with the attribution fence of
  `HARNESS_ALIGNMENT.md` §2 discharged by carrying owners through the sort (`clear_call`).

Call-market rule (`clear_call`):

1. Sort bids descending and asks ascending, each order carrying its owner; equal prices keep population order.
2. `m*` = the length of the **breakeven prefix**: the longest initial run of pairs `(bid_i, ask_i)` with
   `ask_i <= bid_i` (Lean `mstar`; the crossing pairs provably form a prefix, `prefix_property`).
3. Cleared units `m = m*` or `min(m*, Q)` when a capacity `Q` is given (Lean `cleared`; `Q=None` = no cap).
4. One uniform price `p* = k*bid_(m*) + (1-k)*ask_(m*)` on the marginal pair of the breakeven prefix, `k = 1/2`
   by default (Lean `pstar` / `marginalPair`, which index the untruncated prefix at `mstar - 1`; the price lies in
   every cleared spread, `uniform_price_in_every_spread`). With `m* = 0` nothing clears and there is no price.
   `price_pair="cleared"` prices on the last cleared pair instead (see `clear_call`).
5. The owners of the first `m` sorted bids and asks clear; each cleared buyer earns `value - p*`, each cleared
   seller `p* - cost`, everyone else 0 — paid to the owners, not to population positions (the fence).

Declared deviation (tie-break): Lean's `RoundOrder` breaks equal quotes by (bankroll, lineage) under its linear
order, and consumes identical orders in population order. This harness has no bankroll or lineage in a period,
so equal quotes are broken by population order on both sides (earlier trader first). Aggregate cleared count,
price and the multiset of cleared quotes are unaffected; which of two equal-quote traders clears at the margin
can differ from the Lean ledger.
"""

# Provenance (kept out of the public docs, which name roles only: P09):
# kevin_cda is Kevin Vallier's CDA variant (Projects/AgenticCapital/experiment1/sim/ac_sim.py); the call market's Lean
# development is Projects/AgenticCapital/lean/AgenticCapital/.
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

#: The institutions `CDAMarketModel(institution=...)` accepts: the harness CDA, Experiment 1's CDA variant and the call market.
INSTITUTIONS = ("harness", "kevin_cda", "call")
DEFERRED_INSTITUTIONS = ("posted_offer",)


@dataclass(frozen=True)
class CallResult:
    """Outcome of one call-market clearing. Owners are the caller's owner keys (population indices)."""

    m_star: int
    cleared: int
    price: Fraction | None
    buyers: tuple = field(default_factory=tuple)     # owners of cleared bids, in sorted order
    sellers: tuple = field(default_factory=tuple)    # owners of cleared asks, in sorted order
    pairs: tuple = field(default_factory=tuple)      # ((bid, ask), ...) cleared, in sorted order


def clear_call(bids, asks, Q: int | None = None, k=Fraction(1, 2), price_pair: str = "breakeven") -> CallResult:
    """Clear one call-market round.

    bids, asks: sequences of `(price, owner)` where `owner` is the trader's population index (its tie-break key).
    Q: capacity in units (None = no truncation). k: the price weight on the marginal bid, 0 <= k <= 1.
    price_pair: "breakeven" (default; Lean `pstar`, the pair at index m*-1 even when Q truncates) or "cleared"
    (the last cleared pair, index m-1). The two coincide unless Q < m*. `HARNESS_ALIGNMENT.md` §1 says "the
    marginal cleared pair" while the Lean definition indexes the untruncated prefix; the Lean is the default
    because §1 asks the harness to match the formal institution exactly. Both prices lie in every cleared spread.
    """
    k = Fraction(k)
    if not (0 <= k <= 1):
        raise ValueError("k must lie in [0, 1]")
    if price_pair not in ("breakeven", "cleared"):
        raise ValueError("price_pair must be 'breakeven' or 'cleared'")
    if Q is not None and Q < 0:
        raise ValueError("Q must be None or >= 0")
    b = sorted(bids, key=lambda o: (-o[0], o[1]))
    a = sorted(asks, key=lambda o: (o[0], o[1]))
    m_star = 0
    for (bp, _), (ap, _) in zip(b, a):
        if ap <= bp:
            m_star += 1
        else:
            break
    m = m_star if Q is None else min(m_star, Q)
    if m_star == 0 or m == 0:
        return CallResult(m_star=m_star, cleared=0, price=None)
    j = m_star - 1 if price_pair == "breakeven" else m - 1
    bm, am = b[j][0], a[j][0]
    price = k * Fraction(bm) + (1 - k) * Fraction(am)
    return CallResult(m_star=m_star, cleared=m, price=price,
                      buyers=tuple(o for _, o in b[:m]), sellers=tuple(o for _, o in a[:m]),
                      pairs=tuple((b[i][0], a[i][0]) for i in range(m)))
