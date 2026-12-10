"""`ObservedMarket`: the harness CDA order book plus a quote lifecycle and public shout events.

`ObservedMarket` subclasses `baseagent.markets.zi_traders.Market` (imported, not edited) and changes no matching rule:
every submission goes through `Market.submit_bid` / `Market.submit_ask` unchanged, so draws, fills and
transaction prices are exactly the harness's. On top of that it keeps two model-side records and one public one.

* **Quote lifecycle mirror** (model-side, `quotes`): one record per submission, `qid` in submission order, with
  the owner's `aid`, side, price and a status in the Experiment 1 simulation's vocabulary (`ac_sim.py`, commit `84042e9`):
  `crossed` (the submission traded at once), `taken` (a standing quote that was hit), `cleared` (a same-side
  standing quote removed by a trade), `displaced` (a standing quote improved upon), `standing`, `ignored`
  (did not improve the book), `expired` (still standing when the period ended).
* **Trades** (model-side, `trades`): buyer and seller `aid`, price, the standing and crossing `qid`.
* **Public shout events** (`ShoutEvent`, delivered through the `ShoutFeed` capability): the quote id, side,
  price and outcome, plus the period and turn. They carry **no identity and no valuation**. In an oral double
  auction every shout is public, so ignored shouts are published too (outcome `rejected`); the learners that
  follow Experiment 1's feed rule ("ignored quotes are logged but not announced") simply do not react to them.

Event order within one submission (learners rely on it): first the `resolve` events for earlier quotes whose
status changed (`accepted` for the standing quote that was hit, `rejected` for a cleared same-side quote,
`displaced` for an improved-upon quote), then one `shout` event for the new submission (`accepted` with the
trade price, `standing`, or `rejected`). Expiry at period end publishes `resolve` / `rejected`.

POLA: the market is the model's authority-bearing object; agents reach it only through `MarketHandle`
(post/observe/own fill) and `ShoutFeed` (public events). Neither exposes `quotes` or `trades`.
"""

# Provenance (kept out of the public docs, which name roles only: P09):
# the status vocabulary is Kevin Vallier's, Projects/AgenticCapital/experiment1/sim/ac_sim.py.
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


from ..zi_traders import Market  # noqa: E402  (reused, unmodified)

#: Public outcomes (P4 plan §2).
OUTCOMES = ("accepted", "standing", "displaced", "rejected")

#: Model-side lifecycle status -> public outcome.
PUBLIC_OUTCOME = {
    "crossed": "accepted",
    "taken": "accepted",
    "standing": "standing",
    "displaced": "displaced",
    "cleared": "rejected",
    "expired": "rejected",
    "ignored": "rejected",
}


@dataclass(frozen=True)
class ShoutEvent:
    """One public market event. No trader identity, no valuation.

    kind: "shout" (a new submission) or "resolve" (a status change of an earlier standing quote).
    outcome: one of OUTCOMES. trade_price: the execution price when outcome is "accepted", else None.
    """

    seq: int
    period: int | None
    turn: int | None
    kind: str
    qid: int
    side: str
    price: int
    outcome: str
    trade_price: int | None = None


class ObservedMarket(Market):
    """`Market` with a quote-lifecycle mirror and a public event stream (matching rules unchanged)."""

    def __init__(self, ceiling: int) -> None:
        # Lifecycle state must exist before Market.__init__ calls reset_period().
        self.quotes: list[dict] = []                     # model-side: includes owner aid
        self.trades: list[dict] = []                     # model-side: includes buyer/seller aid
        self.events: list[ShoutEvent] = []               # public log
        self._listeners: list[Callable[[ShoutEvent], None]] = []
        self._book_qid: dict[str, int | None] = {"bid": None, "ask": None}
        self.period: int | None = None
        self.turn: int | None = None
        super().__init__(ceiling=ceiling)

    def standing_qid(self, side: str) -> int | None:
        """The quote id standing on `side` ("bid" or "ask"), or None. Model-side read (the quote mirror)."""
        return self._book_qid[side]

    # -- clock + listeners (model-side) --------------------------------------------------------
    def set_clock(self, period: int | None, turn: int | None) -> None:
        """Set the period and turn stamped on the quotes and events that follow."""
        self.period, self.turn = period, turn

    def subscribe(self, listener: Callable[[ShoutEvent], None]) -> None:
        """Register a public-event listener. Delivery is synchronous, in subscription order."""
        self._listeners.append(listener)

    def _publish(self, kind: str, qid: int, outcome: str, trade_price: int | None = None) -> None:
        q = self.quotes[qid]
        ev = ShoutEvent(seq=len(self.events), period=self.period, turn=self.turn, kind=kind, qid=qid,
                        side=q["side"], price=q["price"], outcome=outcome, trade_price=trade_price)
        self.events.append(ev)
        for fn in self._listeners:
            fn(ev)

    # -- period boundary ------------------------------------------------------------------------
    def expire_standing(self, clear_book: bool = False) -> list[int]:
        """Mark still-standing quotes `expired` (public outcome `rejected`). With `clear_book`, also empty the
        harness book now (Experiment 1's end-of-period rule); otherwise the next `reset_period` empties it."""
        expired = []
        for side in ("bid", "ask"):
            qid = self._book_qid[side]
            if qid is not None:
                self.quotes[qid]["status"] = "expired"
                expired.append(qid)
        self._book_qid = {"bid": None, "ask": None}
        if clear_book:
            self.best_bid = None
            self.best_ask = None
        for qid in expired:
            self._publish("resolve", qid, "rejected")
        return expired

    def reset_period(self) -> None:
        """Expire the standing quotes (published as `rejected`), then start a new period as `Market.reset_period`
        does."""
        if hasattr(self, "_book_qid"):
            self.expire_standing()
        super().reset_period()

    # -- submissions (matching delegated to Market, unchanged) ---------------------------------
    def submit_bid(self, agent: object, price: int) -> int | None:
        """`Market.submit_bid` with matching unchanged; the quote is recorded in the lifecycle mirror and its events are
        published."""
        pre = (self.best_bid, self.best_ask)
        res = super().submit_bid(agent, price)
        self._observe("bid", agent, price, res, pre)
        return res

    def submit_ask(self, agent: object, price: int) -> int | None:
        """`Market.submit_ask` with matching unchanged; the quote is recorded in the lifecycle mirror and its events are
        published."""
        pre = (self.best_bid, self.best_ask)
        res = super().submit_ask(agent, price)
        self._observe("ask", agent, price, res, pre)
        return res

    def _observe(self, side: str, agent: object, price: int, res: int | None, pre: tuple) -> None:
        other = "ask" if side == "bid" else "bid"
        qid = len(self.quotes)
        q = dict(qid=qid, period=self.period, turn=self.turn, aid=agent.aid, side=side, price=price,
                 status=None, exec_price=None)
        self.quotes.append(q)
        if res is not None:
            opp_qid, same_qid = self._book_qid[other], self._book_qid[side]
            pre_bid, pre_ask = pre
            cp_aid = (pre_ask if side == "bid" else pre_bid)[1].aid
            q["status"], q["exec_price"] = "crossed", res
            if opp_qid is not None:
                self.quotes[opp_qid]["status"] = "taken"
                self.quotes[opp_qid]["exec_price"] = res
            if same_qid is not None:
                self.quotes[same_qid]["status"] = "cleared"
            self.trades.append(dict(
                tid=len(self.trades), period=self.period, standing_qid=opp_qid, crossing_qid=qid,
                buyer=agent.aid if side == "bid" else cp_aid, seller=cp_aid if side == "bid" else agent.aid,
                price=res))
            self._book_qid = {"bid": None, "ask": None}
            if opp_qid is not None:
                self._publish("resolve", opp_qid, "accepted", res)
            if same_qid is not None:
                self._publish("resolve", same_qid, "rejected")
            self._publish("shout", qid, "accepted", res)
            return
        now = self.best_bid if side == "bid" else self.best_ask
        before = pre[0] if side == "bid" else pre[1]
        if now is not before:                           # the book improved on this side
            same_qid = self._book_qid[side]
            q["status"] = "standing"
            self._book_qid[side] = qid
            if same_qid is not None:
                self.quotes[same_qid]["status"] = "displaced"
                self._publish("resolve", same_qid, "displaced")
            self._publish("shout", qid, "standing")
        else:
            q["status"] = "ignored"
            self._publish("shout", qid, "rejected")
