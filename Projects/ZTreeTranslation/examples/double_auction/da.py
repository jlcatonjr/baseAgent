"""da.py: the manual's contracts-table double auction [ZT §3.6] translated to baseAgent Python.

It follows the manual's contracts-table encoding and button logic; 03 §3.2 lists every departure
(stop rules, one-sided views, no withdraw button). The market keeps z-Tree's
append-only encoding (Seller / Buyer / Creator / Price with -1 = open and -2 = withdrawn,
[ZT §3.6.2]), the accept-button program (cancel both counterparties' other open offers, then settle
[ZT §3.6.7]), and the checkers (no short-selling, improvement rule [ZT §3.6.8]) as fail-closed
preconditions of model-minted handles. The human subjects are replaced by ZI-C policies
(Gode and Sunder 1993) that act only through those handles (guide §3, §6.2).

It reuses the symmetric schedule of models/zi_traders.py (20 buyers, 20 sellers, CE price 105,
max surplus 1000) so its numbers can be read next to the in-repo ZI market's.

Run (repo root):  python3 Projects/ZTreeTranslation/examples/double_auction/da.py [seed] [periods]
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")))

from baseagent.agent import Agent  # noqa: E402
from baseagent.capability import Capability  # noqa: E402
from baseagent.model import Model  # noqa: E402
from models.zi_traders import competitive_equilibrium, make_schedule  # noqa: E402

OPEN, WITHDRAWN = -1, -2
CEILING = 200


class Contracts:
    """z-Tree's contracts table: ordered, append-only, never deleted [ZT §3.6.2]."""

    def __init__(self) -> None:
        self.rows: list[dict] = []

    def new(self, **cells) -> dict:  # contracts.new { … } [ZT §3.6.10]
        rec = {"Seller": 0, "Buyer": 0, "Creator": 0, "Price": 0, **cells}
        self.rows.append(rec)
        return rec

    def maximum(self, cond, col):  # empty selection: [UNSPECIFIED] (01 U4); convention = None
        vals = [r[col] for r in self.rows if cond(r)]
        return max(vals) if vals else None

    def minimum(self, cond, col):
        vals = [r[col] for r in self.rows if cond(r)]
        return min(vals) if vals else None


class OfferList(Capability):
    """Contract list box view: the open offers of ONE side, as (opaque ref, price) [ZT §3.6.5].

    Condition `Buyer == -1` shows open asks; `Seller == -1` shows open bids. Identities are not
    exposed: the list box shows only the items placed in it (here, Price). Each `open()` call mints
    fresh **per-view opaque refs** (unforgeable object tokens, not row indices) and records which
    offer each maps to; `resolve` re-checks membership on accept (guide §6.2), so a subject can only
    accept an offer it was actually shown, and the refs leak neither row indices nor log counts.
    """

    __slots__ = ("_m", "_side", "_refs")

    def __init__(self, model: "DoubleAuction", side: str) -> None:
        self._m, self._side, self._refs = model, side, {}

    def open(self) -> list[tuple[object, int]]:
        col = "Buyer" if self._side == "ask" else "Seller"
        self._refs = {}  # refs are valid only for the latest view of this list box
        out: list[tuple[object, int]] = []
        for i, r in enumerate(self._m.contracts.rows):
            if r[col] == OPEN:
                ref = object()  # opaque, unforgeable; identity is the only handle to the offer
                self._refs[ref] = i
                out.append((ref, r["Price"]))
        return out

    def resolve(self, ref: object) -> int | None:
        """Row index for a ref this view minted, else None (membership re-check, guide §6.2)."""
        return self._refs.get(ref)


class Trader(Capability):
    """The subject's two buttons: *make offer* (contract creation box) and *accept* (list box).

    `:Subject` is bound here when the model mints the handle. An agent passes only a price or a ref
    it saw in its OfferList. It never passes a subject ID, a table, or a program (confused-deputy
    rule, guide §6.2).
    """

    __slots__ = ("_m", "_sid", "_role", "_offers")

    def __init__(self, model: "DoubleAuction", sid: int, role: str, offers: "OfferList") -> None:
        self._m, self._sid, self._role, self._offers = model, sid, role, offers

    def holds_unit(self) -> bool:
        return self._m.subjects[self._sid]["Goods"] == (1 if self._role == "seller" else 0)

    def make_offer(self, price: int) -> bool:
        m, c = self._m, self._m.contracts
        if not (1 <= price <= CEILING) or not self.holds_unit():  # input item + short-selling
            return False
        if self._role == "buyer":  # improvement rule: Price > contracts.maximum(Seller == -1, Price)
            best = c.maximum(lambda r: r["Seller"] == OPEN, "Price")
            if best is not None and not price > best:
                return False
            c.new(Seller=OPEN, Buyer=self._sid, Creator=self._sid, Price=price)
        else:  # mirror rule for asks: Price < contracts.minimum(Buyer == -1, Price)
            best = c.minimum(lambda r: r["Buyer"] == OPEN, "Price")
            if best is not None and not price < best:
                return False
            c.new(Seller=self._sid, Buyer=OPEN, Creator=self._sid, Price=price)
        m.activity = True
        return True

    def accept(self, ref: object) -> bool:
        m, rows = self._m, self._m.contracts.rows
        row = self._offers.resolve(ref)  # membership re-check: ref must be one this view minted
        if row is None or not self.holds_unit():
            return False
        rec = rows[row]
        mine = "Buyer" if self._role == "buyer" else "Seller"
        if rec[mine] != OPEN or rec["Creator"] == self._sid:  # still open, and not my own [ZT §3.6.8]
            return False
        rec[mine] = self._sid  # the accept-button program [ZT §3.6.7]
        for r in rows:  # contracts.do: withdraw both counterparties' other open offers
            if r["Buyer"] == rec["Buyer"] and r["Seller"] == OPEN:
                r["Seller"] = WITHDRAWN
            if r["Seller"] == rec["Seller"] and r["Buyer"] == OPEN:
                r["Buyer"] = WITHDRAWN
        for sid, s in m.subjects.items():  # subjects.do: settle goods and money
            if sid == rec["Buyer"]:
                s["Goods"] += 1
                s["Money"] -= rec["Price"]
            if sid == rec["Seller"]:
                s["Goods"] -= 1
                s["Money"] += rec["Price"]
        m.activity = True
        return True


class ZISubject(Agent):
    """ZI-C policy (Gode and Sunder 1993) adapted to z-Tree's accept-based institution (a policy design
    choice, recorded in 03 §3): draw a random price inside the no-loss budget. If it crosses the
    best standing counter-offer, accept that offer. Otherwise try to post it (the improvement rule
    may reject the post, which is a legal no-op)."""

    __slots__ = ("role", "valuation")

    def __init__(self, sid: int, endowment, role: str, valuation: int) -> None:
        super().__init__(aid=sid, endowment=endowment)
        self.role, self.valuation = role, valuation  # private value/cost: agent state only

    def step(self) -> None:
        trader, rng, other = self.cap("trader"), self.cap("rng"), self.cap("counter_offers")
        if not trader.holds_unit():
            return
        if self.role == "buyer":
            p = rng.randint(1, self.valuation)
            asks = other.open()  # (opaque ref, price) in display order (= append order)
            if asks:
                # lowest ask, price ties broken by display position k (opaque refs are not orderable);
                # k is monotonic in append order, so selection matches the old row-index tiebreak.
                k = min(range(len(asks)), key=lambda j: (asks[j][1], j))
                ref, ask = asks[k]
                if ask <= p:
                    trader.accept(ref)
                    return
        else:
            p = rng.randint(self.valuation, CEILING)
            bids = other.open()
            if bids:
                k = max(range(len(bids)), key=lambda j: (bids[j][1], -j))
                ref, bid = bids[k]
                if bid >= p:
                    trader.accept(ref)
                    return
        trader.make_offer(p)


class DoubleAuction(Model):
    def __init__(self, seed: int = 0) -> None:
        super().__init__(seed=seed)  # default RandomActivation: a fresh random order every tick
        self.values, self.costs = make_schedule()
        self.contracts = Contracts()
        self.subjects: dict[int, dict] = {}
        self.activity = False
        sid = 0
        for role, vals in (("buyer", self.values), ("seller", self.costs)):
            for v in vals:
                sid += 1
                self.subjects[sid] = {"Role": role, "Valuation": v, "Goods": 0, "Money": 0}
                offers = OfferList(self, "ask" if role == "buyer" else "bid")
                caps = self.endow(trader=Trader(self, sid, role, offers),
                                  counter_offers=offers,
                                  rng=self.rng_substream(("policy", sid)))
                self.add(ZISubject(sid, caps, role, v))

    def run_period(self, max_ticks: int = 200, quiescence: int = 8) -> dict:
        """One auction stage. It ends at the timeout budget, after `quiescence` idle ticks, or on
        AuctionStop when no trade is possible [ZT §3.6.9]. The time base is a modeling choice
        (guide §4.11)."""
        self.contracts = Contracts()  # contracts has period lifetime [ZT §3.13.1]
        for s in self.subjects.values():  # period start: sellers hold 1 unit; money resets
            s["Goods"], s["Money"] = (1 if s["Role"] == "seller" else 0), 0
        idle = 0
        for _ in range(max_ticks):
            self.activity = False
            self.step()
            idle = 0 if self.activity else idle + 1
            buyers_left = any(s["Goods"] == 0 for s in self.subjects.values() if s["Role"] == "buyer")
            sellers_left = any(s["Goods"] == 1 for s in self.subjects.values() if s["Role"] == "seller")
            if idle >= quiescence or not (buyers_left and sellers_left):  # AuctionStop = 1
                break
        trades = [r for r in self.contracts.rows if r["Seller"] > 0 and r["Buyer"] > 0]
        surplus = 0
        for s in self.subjects.values():  # Profit = value - price (buyer) / price - cost (seller)
            if s["Role"] == "buyer" and s["Goods"] == 1:
                surplus += s["Valuation"] + s["Money"]
            if s["Role"] == "seller" and s["Goods"] == 0:
                surplus += s["Money"] - s["Valuation"]
        return {"trades": trades, "surplus": surplus, "log_len": len(self.contracts.rows)}


def main(seed: int = 42, periods: int = 25) -> None:
    m = DoubleAuction(seed)
    ce_price, q_star, max_surplus = competitive_equilibrium(m.values, m.costs)
    effs, all_prices, n_trades = [], [], []
    for _ in range(periods):
        rec = m.run_period()
        # invariants of the z-Tree encoding: an append-only log, conserved goods and money
        assert sum(s["Goods"] for s in m.subjects.values()) == len(m.costs)
        assert sum(s["Money"] for s in m.subjects.values()) == 0
        assert all(r["Buyer"] != 0 and r["Seller"] != 0 for r in m.contracts.rows)
        effs.append(rec["surplus"] / max_surplus)
        n_trades.append(len(rec["trades"]))
        all_prices += [r["Price"] for r in rec["trades"]]
    print(f"seed={seed} periods={periods} CE_price={ce_price} q*={q_star} max_surplus={max_surplus}")
    print(f"mean_efficiency={sum(effs) / len(effs):.4f} min_efficiency={min(effs):.4f}")
    print(f"mean_trades_per_period={sum(n_trades) / len(n_trades):.2f}")
    print(f"mean_trade_price={sum(all_prices) / len(all_prices):.2f}")


if __name__ == "__main__":
    if not __debug__:  # the invariant checks are asserts; refuse to run them vacuously
        sys.exit("da.py: run without -O")
    a = sys.argv[1:]
    main(int(a[0]) if a else 42, int(a[1]) if len(a) > 1 else 25)
