"""Information treatments as capability grants (P3: the Hayek hypothesis, Smith 1982).

Composition (same sentence in the metaplan, P3 and P4): P4 step 1 ships `CDAMarketModel(information="none")`
with a hook that calls `models.cda.information.mint(model, trader, treatment)`; P3 owns `information.py` only and
never edits `model.py`. `mint` is called once per trader at construction, after the base endowment (market
handle, RNG, optional ShoutFeed) is granted, and returns the extra capabilities (name -> capability) the model
adds with `Endowment.augmented`. It consumes **no random draws** (the placebo check in
`tests/test_cda_information.py`).

Treatments (the string passed as `CDAMarketModel(information=...)`):

* ``"none"`` — nothing is minted.
* ``"private"`` — `history` (`HistoryView`: public trades by period and the public shout events of P4's
  `ShoutFeed`) and `own_quote` (`OwnQuoteView`: whether the standing quote on the trader's side is its own).
  The trader's own value or cost is agent state it already holds; nothing here adds anyone else's.
* ``"complete:aggregate"`` / ``"complete:named"`` — the private views plus `schedule` (`ScheduleView`) with the
  stated content. The content choice travels **inside the treatment string** so that it reaches `mint` without
  any change to `model.py`, and so that P4's trace metadata (`information=`) records it verbatim. A bare
  ``"complete"`` is an error: Smith (1982)'s complete-information treatment content is UNVERIFIED (the paper is
  closed-access; see `Projects/AgenticCapital/integration/P3-smith1982-verification.md`), so the experimenter must
  choose, and there is no default.

`ScheduleView` content: ``"named"`` returns every trader's value or cost list tagged by trader id;
``"aggregate"`` returns only the sorted demand and supply steps, with no identities. ``"aggregate"`` is
implemented as a **narrowing** of ``"named"`` (`ScheduleView.narrow("aggregate")`), so either can be granted later
without new code; the reverse (widening) is refused. Units per trader and the number of periods are parameters of
the view (`CDAMarketModel` holds one unit per trader, so `mint` passes one-element lists and `periods=None`).

`OwnQuoteView` is **Tier-B parity** with Kevin Vallier's prompt (`experiment1/sim/prompts.py` marks each standing
quote "yours" / "not yours"); it is not part of Smith's design and is labelled so (`OwnQuoteView.TIER`).

`render_information(views)` turns a mapping of these views into prompt text, and `InformedLLMTrader` is an LLM
trader (a `models.zi_traders.LLMTrader` subclass) whose `_choose_price` appends that text to the handle-based
context, so the treatment actually reaches a model. With no views its prompt is byte-identical to
`LLMTrader`'s. NOTE: P4's `CDAMarketModel` builds only `ZITrader` / `CDATrader` and has no LLM-trader parameter,
so `InformedLLMTrader` cannot yet be placed in a `CDAMarketModel` without a `model.py` change (reported in P3's
hand-back, not made here); it can be composed by hand (as the tests do) or used with
`ZIMarketModel(llm_agent_cls=InformedLLMTrader)`, where it holds no views and behaves as `LLMTrader`.

Institutions: the history is read from the public event log, which the ``"harness"`` and ``"kevin_cda"``
institutions publish; the ``"call"`` market clears outside `submit_bid` / `submit_ask`, publishes no events, so
its `HistoryView` is empty and `OwnQuoteView` is always False.

Honest ceiling (as `baseagent/capability.py` states): in Python these views are discipline, not a runtime
boundary. Each view's public methods return only public data (plus, for `OwnQuoteView`, one bit about the holder
itself); the underlying market and schedule remain reachable through private attributes. A real boundary is the
WASM or SES tier.
"""
from __future__ import annotations

import pathlib
import sys
from typing import Mapping, Sequence

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from baseagent import Capability  # noqa: E402

from models.cda.capabilities import ShoutFeed  # noqa: E402
from models.cda.market import ShoutEvent  # noqa: E402
from models.zi_traders import LLMTrader  # noqa: E402

#: Base treatments; "complete" must carry a content suffix ("complete:aggregate" / "complete:named").
TREATMENTS = ("none", "private", "complete")
#: `ScheduleView` contents. No default (Smith 1982's complete-information content is UNVERIFIED).
CONTENTS = ("aggregate", "named")
#: Every accepted treatment string.
TREATMENT_STRINGS = ("none", "private") + tuple(f"complete:{c}" for c in CONTENTS)
#: Endowment names the views are granted under (render order).
VIEW_NAMES = ("schedule", "history", "own_quote")


# ------------------------------------------------------------------------------------------------
# Views
# ------------------------------------------------------------------------------------------------
class HistoryView(Capability):
    """The public record of an oral double auction: trades so far (prices, by period) and every public shout.

    Built on a `ShoutFeed` (read only; it never subscribes, so it cannot perturb learners or draws). Trades are
    the public ``shout`` events with outcome ``accepted`` (one per trade); nothing here carries an identity or a
    valuation. The log is never reset, so the history is retained across periods.
    """

    __slots__ = ("_feed", "_market")

    def __init__(self, feed: ShoutFeed, market) -> None:
        self._feed = feed
        self._market = market          # read for the public clock (current period) only

    def _trades(self) -> list[tuple[int | None, int]]:
        return [(ev.period, ev.trade_price) for ev in self._feed.recent()
                if ev.kind == "shout" and ev.outcome == "accepted"]

    def recent_trades(self, k: int | None = None) -> tuple[tuple[int | None, int], ...]:
        """The last `k` trades (all when k is None) as ``(period, price)``, oldest first."""
        t = self._trades()
        return tuple(t if k is None else t[-k:] if k > 0 else ())

    def recent_shouts(self, k: int | None = None) -> tuple[ShoutEvent, ...]:
        """The last `k` public shout events (all when k is None), oldest first. No identity, no valuation."""
        return self._feed.recent(k)

    def trades_this_period(self) -> tuple[int, ...]:
        """Prices of the trades in the current period (empty before the first period)."""
        period = self._market.period
        if period is None:
            return ()
        return tuple(p for per, p in self._trades() if per == period)

    def trades_by_period(self) -> dict[int | None, tuple[int, ...]]:
        """All trade prices so far, grouped by period (a fresh dict; periods in order)."""
        out: dict[int | None, list[int]] = {}
        for per, p in self._trades():
            out.setdefault(per, []).append(p)
        return {per: tuple(ps) for per, ps in out.items()}


class OwnQuoteView(Capability):
    """Whether the standing quote on the holder's side of the book is the holder's own.

    **Tier-B parity** with Kevin Vallier's prompt (standing quotes marked "yours" / "not yours"); not part of
    Smith (1982)'s design. Returns one bit about the holder itself and nothing about any other trader.
    """

    TIER = "B-parity (Kevin Vallier's prompt; not in Smith 1982)"
    __slots__ = ("_market", "_owner")

    def __init__(self, market, owner) -> None:
        self._market = market
        self._owner = owner

    def standing_quote_is_mine(self) -> bool:
        book = self._market.best_bid if self._owner.role == "buyer" else self._market.best_ask
        return book is not None and book[1].aid == self._owner.aid


class ScheduleView(Capability):
    """All values and costs (complete information). Minted only under ``"complete:<content>"``.

    buyers / sellers: ``{trader_id: [unit values or costs, ...]}`` (any number of units per trader).
    content: ``"named"`` (per-trader lists, tagged by trader id) or ``"aggregate"`` (sorted demand and supply
        steps only). Required, no default.
    periods: the number of periods the schedule is in force, or None when not stated.
    """

    __slots__ = ("_buyers", "_sellers", "_content", "_periods")

    def __init__(self, buyers: Mapping[object, Sequence[int]], sellers: Mapping[object, Sequence[int]], *,
                 content: str, periods: int | None = None) -> None:
        if content not in CONTENTS:
            raise ValueError(f"ScheduleView content must be one of {CONTENTS} (no default), got {content!r}")
        self._buyers = {k: tuple(v) for k, v in buyers.items()}
        self._sellers = {k: tuple(v) for k, v in sellers.items()}
        self._content = content
        self._periods = periods

    @property
    def content(self) -> str:
        return self._content

    @property
    def periods(self) -> int | None:
        return self._periods

    def narrow(self, content: str) -> "ScheduleView":
        """A view with the same schedule and narrower-or-equal content (named -> aggregate). Widening is refused."""
        if content not in CONTENTS:
            raise ValueError(f"unknown content {content!r}; expected one of {CONTENTS}")
        if self._content == "aggregate" and content == "named":
            raise PermissionError("cannot widen an aggregate ScheduleView to named")
        return ScheduleView(self._buyers, self._sellers, content=content, periods=self._periods)

    def demand(self) -> tuple[int, ...]:
        """Demand steps: every buyer unit value, highest first (no identities)."""
        return tuple(sorted((v for vs in self._buyers.values() for v in vs), reverse=True))

    def supply(self) -> tuple[int, ...]:
        """Supply steps: every seller unit cost, lowest first (no identities)."""
        return tuple(sorted(c for cs in self._sellers.values() for c in cs))

    def named(self) -> tuple[tuple[str, object, tuple[int, ...]], ...]:
        """``(role, trader_id, units)`` for every trader, buyers first. Only under content ``"named"``."""
        if self._content != "named":
            raise PermissionError("this ScheduleView grants aggregate content only")
        return (tuple(("buyer", k, v) for k, v in self._buyers.items())
                + tuple(("seller", k, v) for k, v in self._sellers.items()))


# ------------------------------------------------------------------------------------------------
# Minting
# ------------------------------------------------------------------------------------------------
def parse_treatment(treatment: str) -> tuple[str, str | None]:
    """``"none"`` -> ("none", None); ``"complete:named"`` -> ("complete", "named"). Raises ValueError otherwise."""
    if treatment in ("none", "private"):
        return treatment, None
    if treatment == "complete":
        raise ValueError(
            "information treatment 'complete' needs a ScheduleView content: use 'complete:aggregate' or "
            "'complete:named' (Smith 1982's complete-information content is unverified; there is no default)")
    base, sep, content = treatment.partition(":") if isinstance(treatment, str) else ("", "", "")
    if base == "complete" and sep and content in CONTENTS:
        return base, content
    raise ValueError(f"unknown information treatment {treatment!r}; expected one of {TREATMENT_STRINGS}")


def schedule_view(model, content: str) -> ScheduleView:
    """The model's schedule as a `ScheduleView` (one unit per trader, ids as `CDAMarketModel` assigns them:
    buyers ``0..nb-1`` then sellers). ``"aggregate"`` is minted as a narrowing of ``"named"``."""
    nb = len(model.values)
    named = ScheduleView({k: [v] for k, v in enumerate(model.values)},
                         {nb + k: [c] for k, c in enumerate(model.costs)},
                         content="named", periods=getattr(model, "schedule_periods", None))
    return named if content == "named" else named.narrow(content)


def mint(model, trader, treatment: str) -> dict:
    """Capabilities to add to `trader`'s endowment under `treatment`. Consumes no random draws."""
    base, content = parse_treatment(treatment)
    if base == "none":
        return {}
    caps = dict(history=HistoryView(ShoutFeed(model.market), model.market),
                own_quote=OwnQuoteView(model.market, trader))
    if base == "complete":
        caps["schedule"] = schedule_view(model, content)
    return caps


# ------------------------------------------------------------------------------------------------
# Rendering + the informed LLM trader
# ------------------------------------------------------------------------------------------------
def _join(xs) -> str:
    return ", ".join(str(x) for x in xs)


def _render_shout(ev: ShoutEvent) -> str:
    what = "shout" if ev.kind == "shout" else "earlier"
    tail = f" at {ev.trade_price}" if ev.outcome == "accepted" and ev.trade_price is not None else ""
    return f"{what} {ev.side} {ev.price} {ev.outcome}{tail}"


def render_information(views: Mapping[str, object], *, max_trades: int = 20, max_shouts: int = 10) -> str:
    """Prompt text for the granted views (keys from `VIEW_NAMES`; others ignored). "" when none is granted."""
    lines: list[str] = []
    sched = views.get("schedule")
    if sched is not None:
        if sched.content == "named":
            parts = [f"{role} {tid}: {_join(units)}" for role, tid, units in sched.named()]
            lines.append("Complete information, all values and costs by trader: " + "; ".join(parts) + ".")
        else:
            lines.append("Complete information, market demand steps (values, highest first): "
                         f"{_join(sched.demand())}; supply steps (costs, lowest first): {_join(sched.supply())}.")
        if sched.periods is not None:
            lines.append(f"The schedule is in force for {sched.periods} periods.")
    hist = views.get("history")
    if hist is not None:
        trades = hist.recent_trades(max_trades)
        if trades:
            by: dict = {}
            for per, p in trades:
                by.setdefault(per, []).append(p)
            lines.append(f"Public trade history (last {len(trades)} trades, prices by period): "
                         + "; ".join(f"period {per}: {_join(ps)}" for per, ps in by.items()) + ".")
        else:
            lines.append("Public trade history: no trades yet.")
        shouts = hist.recent_shouts(max_shouts)
        if shouts:
            lines.append(f"Recent public shouts (last {len(shouts)}, oldest first): "
                         + "; ".join(_render_shout(ev) for ev in shouts) + ".")
        else:
            lines.append("Recent public shouts: none yet.")
    own = views.get("own_quote")
    if own is not None:
        lines.append("The standing quote on your side is "
                     + ("yours." if own.standing_quote_is_mine() else "not yours (or there is none)."))
    return "\n".join(lines)


class InformedLLMTrader(LLMTrader):
    """An `LLMTrader` whose price prompt adds `render_information` of its granted information views.

    It reads only the views in its own endowment (names in `VIEW_NAMES`); with none, its context and
    therefore its prompt are byte-identical to `LLMTrader`'s. The price range, fail-closed default and
    `request_value` seam are unchanged.
    """

    __slots__ = ()

    def information_views(self) -> dict:
        return {n: self.cap(n) for n in VIEW_NAMES if self.endowment.has(n)}

    def _choose_price(self, lo: int, hi: int, market) -> int:
        from augment.llm_choice import request_value
        rng = self.cap("rng")
        context = (
            f"You are a {self.role} in a continuous double auction. Public state: "
            f"best bid={market.best_bid()}, best ask={market.best_ask()}, ceiling={market.ceiling()}."
        )
        info = render_information(self.information_views())
        if info:
            context = context + "\n" + info
        choice = request_value(
            self.cap("model"), lo, hi,
            default=lambda: rng.randint(lo, hi),
            context=context,
        )
        self.decided_by = choice.decided_by
        self.decide_reason = choice.reason
        return choice.value
