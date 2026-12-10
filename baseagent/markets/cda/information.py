"""Information treatments as capability grants (P3: the Hayek hypothesis, Smith 1982).

Composition (same sentence in the metaplan, P3 and P4): P4 step 1 ships `CDAMarketModel(information="none")`
with a hook that calls `baseagent.markets.cda.information.mint(model, trader, treatment)`; P3 owns `information.py` only and
never edits `model.py`. `mint` is called once per trader at construction, after the base endowment (market
handle, RNG, optional ShoutFeed, and for LLM traders the mediated `model` handle) is granted, and returns the
extra capabilities (name -> capability) the model adds with `Endowment.augmented`. It consumes **no random
draws** (the placebo check in `tests/test_cda_information.py`).

Treatment grammar (the string passed as `CDAMarketModel(information=...)`; `TREATMENT_STRINGS` is the single
source of the Smith-design values, `EXP1_TREATMENTS` of Experiment 1's; `ALL_TREATMENTS` is every accepted value)::

    treatment := "none" | arm | arm "+tierb" | exp1
    arm       := "private" | "complete:aggregate" | "complete:named"
    exp1      := "exp1:A" | "exp1:B"

* ``"none"`` — nothing is minted (the prompt is byte-identical to `LLMTrader`'s).
* ``"private"`` (Smith's private-information arm) — `own_valuation` (`OwnValuationView`: the holder's own value
  or cost) and `history` (`HistoryView`: **trades only**, prices by period). The standing bid and ask already
  reach the trader through its `MarketHandle`.
* ``"complete:aggregate"`` / ``"complete:named"`` — the private views plus `schedule` (`ScheduleView`) with the
  stated content; under ``named`` the `own_valuation` view also reveals which trader id is the holder's. The
  content choice travels **inside the treatment string** so that it reaches `mint` without any change to
  `model.py`, and P4's trace metadata (`information=`) records it verbatim. A bare ``"complete"`` is an error:
  what subjects saw under complete information in Smith (1982) is UNVERIFIED (the paper is closed-access; see
  Agentic Capital's integration note P3-smith1982-verification), so the content must be chosen explicitly.
* ``"<arm>+tierb"`` — the arm plus the Experiment 1 PI's **Tier-B** additions, which are not part of Smith's design:
  `shouts` (`ShoutView`: every public shout, including rejected ones) and `own_quote` (`OwnQuoteView`: whether the
  standing quote on the holder's side is its own; Experiment 1's prompt marks quotes "yours" / "not yours"). Keeping them
  behind an explicit suffix keeps the none-vs-private contrast free of Tier-B confounds.

* ``"exp1:A"`` / ``"exp1:B"`` (plan item T2-4; docs/specs/cda-v15.spec.md §9) — exactly the inputs of Experiment 1's
  tier A and tier B prompts (Experiment 1's `sim/prompts.py`), each a read-only view. Tier A: `own_valuation` (role
  and value; the id is not revealed) and `rules` (`RulesView`: the holder's own price menu, whether it is
  unconstrained, the capacity Q, the turns and quiescence settings). Tier B adds `book` (`BookView`: the standing bid
  and ask prices), `own_quote_flags` (`OwnQuoteFlagsView.is_mine(side)`: whether the standing quote on each side is
  the holder's) and `trade_count` (`TradeCountView`: trades so far this period). The v15 prompts take **no quote or
  trade history**, so none is minted. `baseagent.markets.cda.exp1_prompt.render_prompt` assembles the prompt from these views only
  and calls Experiment 1's renderer. Experiment 1's institution only (``institution="kevin_cda"``); a plain LLM
  trader is refused.

`ScheduleView` content: ``"named"`` returns every trader's value or cost list tagged by trader id;
``"aggregate"`` returns only the sorted demand and supply steps, with no identities. ``"aggregate"`` is
implemented as a **narrowing** of ``"named"`` (`ScheduleView.narrow("aggregate")`); widening is refused. Units per
trader and the number of periods are parameters of the view (`CDAMarketModel` holds one unit per trader).

`render_information(views)` turns a mapping of these views into prompt text; the history caps `MAX_TRADES` and
`MAX_SHOUTS` are stated in the rendered headers so they are visible in every prompt. `InformedLLMTrader` is an
LLM trader whose `_choose_price` appends that text to the handle-based context. Use it as
`CDAMarketModel(llm_agents=True, backend=..., llm_agent_cls=InformedLLMTrader, information=...)`. Minting a
non-"none" treatment for a plain `LLMTrader` (which would never read the views) raises.

Institutions: the history is read from the public event log, which the ``"harness"`` and ``"kevin_cda"``
institutions publish; the ``"call"`` market publishes no events, so its histories are empty.

Honest ceiling (as `baseagent/capability.py` states): in Python these views are discipline, not a runtime
boundary. Each view's public methods return only public data or data about the holder itself; the underlying
market and schedule remain reachable through private attributes. A real boundary is the WASM or SES tier.
"""

# Provenance (kept out of the public docs, which name roles only: P09):
# the Tier-B additions and the prompts are Kevin Vallier's (the Experiment 1 PI), Projects/AgenticCapital/experiment1/sim/prompts.py;
# the Smith (1982) note is Projects/AgenticCapital/integration/P3-smith1982-verification.md.
from __future__ import annotations

from typing import Iterable, Mapping, Sequence


from baseagent import Capability  # noqa: E402

from .capabilities import ShoutFeed  # noqa: E402
from .market import ShoutEvent  # noqa: E402
from ..zi_traders import LLMTrader  # noqa: E402

#: `ScheduleView` contents. No default (the complete-information content is unverified).
CONTENTS = ("aggregate", "named")
#: Smith-design arms.
ARMS = ("private",) + tuple(f"complete:{c}" for c in CONTENTS)
#: Suffix that adds the Experiment 1 PI's Tier-B views (all public shouts, own-quote flag).
TIERB = "+tierb"
#: Every accepted treatment string (the single source).
TREATMENT_STRINGS = ("none",) + ARMS + tuple(a + TIERB for a in ARMS)
#: Experiment 1's prompt tiers (plan item T2-4).
EXP1_TREATMENTS = ("exp1:A", "exp1:B")
#: Every value `CDAMarketModel(information=...)` accepts.
ALL_TREATMENTS = TREATMENT_STRINGS + EXP1_TREATMENTS
#: Endowment names of the Experiment 1 views, per tier (tier B adds the book, the own-quote flag, the trade count).
EXP1_VIEW_NAMES = {"A": ("own_valuation", "rules"),
                   "B": ("own_valuation", "rules", "book", "own_quote_flags", "trade_count")}
#: Endowment names the views are granted under (render order).
VIEW_NAMES = ("own_valuation", "schedule", "history", "shouts", "own_quote")
#: History caps shown in prompts (and stated in the rendered headers).
MAX_TRADES = 20
MAX_SHOUTS = 10


# ------------------------------------------------------------------------------------------------
# Views
# ------------------------------------------------------------------------------------------------
class OwnValuationView(Capability):
    """The holder's own value (buyer) or cost (seller); under named content, also its trader id."""

    __slots__ = ("_owner", "_reveal_id")

    def __init__(self, owner, *, reveal_id: bool = False) -> None:
        self._owner = owner
        self._reveal_id = reveal_id

    def role(self) -> str:
        return self._owner.role

    def valuation(self) -> int:
        return self._owner.valuation

    def trader_id(self):
        """The holder's id in a named schedule, or None when the grant does not reveal it."""
        return self._owner.aid if self._reveal_id else None


class HistoryView(Capability):
    """The public trade record: prices so far, by period (Smith's arms; no shouts, no identities).

    Trades are the public ``shout`` events with outcome ``accepted`` (one per trade), read through a `ShoutFeed`
    (read only; it never subscribes). The scan is incremental: only events published since the last call are
    examined. The event log is never reset, so the history is retained across periods.
    """

    __slots__ = ("_feed", "_market", "_seen", "_trades")

    def __init__(self, feed: ShoutFeed, market) -> None:
        self._feed = feed
        self._market = market          # read for the public clock and log length only
        self._seen = 0
        self._trades: list[tuple[int | None, int]] = []

    def _all(self) -> list[tuple[int | None, int]]:
        new = len(self._market.events) - self._seen
        if new > 0:
            for ev in self._feed.recent(new):
                if ev.kind == "shout" and ev.outcome == "accepted":
                    self._trades.append((ev.period, ev.trade_price))
            self._seen += new
        return self._trades

    def recent_trades(self, k: int | None = None) -> tuple[tuple[int | None, int], ...]:
        """The last `k` trades (all when k is None) as ``(period, price)``, oldest first."""
        t = self._all()
        return tuple(t if k is None else t[-k:] if k > 0 else ())

    def trades_this_period(self) -> tuple[int, ...]:
        """Prices of the trades in the current period (empty before the first period)."""
        period = self._market.period
        if period is None:
            return ()
        return tuple(p for per, p in self._all() if per == period)

    def trades_by_period(self) -> dict[int | None, tuple[int, ...]]:
        """All trade prices so far, grouped by period (a fresh dict; periods in order)."""
        return group_by_period(self._all())


class ShoutView(Capability):
    """**Tier-B**: every public shout event (incl. rejected ones). No identity, no valuation."""

    TIER = "B (Kevin Vallier's prompt; not in Smith 1982)"
    __slots__ = ("_feed",)

    def __init__(self, feed: ShoutFeed) -> None:
        self._feed = feed

    def recent_shouts(self, k: int | None = None) -> tuple[ShoutEvent, ...]:
        """The last `k` public shout events (all when k is None), oldest first."""
        return self._feed.recent(k)


class OwnQuoteView(Capability):
    """**Tier-B**: whether the standing quote on the holder's side of the book is the holder's own.

    One bit about the holder itself and nothing about any other trader.
    """

    TIER = "B (Kevin Vallier's prompt; not in Smith 1982)"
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


class BookView(Capability):
    """**Experiment 1 tier B**: the standing bid and ask *prices* (public). No owner, no valuation, no posting."""

    TIER = "B (Experiment 1's tier B prompt)"
    __slots__ = ("_market",)

    def __init__(self, market) -> None:
        self._market = market

    def bid(self) -> int | None:
        return self._market.best_bid_price()

    def ask(self) -> int | None:
        return self._market.best_ask_price()


class OwnQuoteFlagsView(Capability):
    """**Experiment 1 tier B**: for each side of the book, whether the standing quote is the holder's own.

    The prompt flags both sides "yours" / "not yours" (`ac_sim.decide_llm`). Bits about the holder itself only; it
    does not say who else holds a quote.
    """

    TIER = "B (Experiment 1's tier B prompt)"
    __slots__ = ("_market", "_owner")

    def __init__(self, market, owner) -> None:
        self._market = market
        self._owner = owner

    def is_mine(self, side: str) -> bool:
        """Whether the standing quote on `side` ("bid" or "ask") is the holder's (False when none stands)."""
        if side not in ("bid", "ask"):
            raise ValueError(f"side must be 'bid' or 'ask', got {side!r}")
        book = self._market.best_bid if side == "bid" else self._market.best_ask
        return book is not None and book[1].aid == self._owner.aid


class TradeCountView(Capability):
    """**Experiment 1 tier B**: the number of trades so far this period (public). Prices and parties are not given."""

    TIER = "B (Experiment 1's tier B prompt)"
    __slots__ = ("_market",)

    def __init__(self, market) -> None:
        self._market = market

    def trades_this_period(self) -> int:
        return len(self._market.transactions)


class RulesView(Capability):
    """**Experiment 1 tiers A and B**: the market rules a prompt states and the holder's own price menu.

    A value snapshot taken at minting (the rules and the menu do not change during a run): the turns per period, the
    quiescence setting, the capacity Q (None when uncapped), whether the holder's menu is unconstrained, and the
    holder's menu (derived from its own valuation and the public grid). It holds no reference to the model.
    """

    __slots__ = ("_turns", "_quiescence", "_capacity", "_unconstrained", "_menu")

    def __init__(self, *, turns: int, quiescence: int, capacity: int | None, unconstrained: bool,
                 menu: Sequence[int]) -> None:
        self._turns, self._quiescence, self._capacity = int(turns), int(quiescence), capacity
        self._unconstrained, self._menu = bool(unconstrained), tuple(menu)

    def turns(self) -> int:
        return self._turns

    def quiescence(self) -> int:
        return self._quiescence

    def capacity(self) -> int | None:
        return self._capacity

    def unconstrained(self) -> bool:
        return self._unconstrained

    def menu(self) -> tuple[int, ...]:
        return self._menu


def group_by_period(trades: Iterable[tuple[object, int]]) -> dict:
    """``[(period, price), ...]`` -> ``{period: (price, ...)}`` in first-seen period order."""
    out: dict = {}
    for per, p in trades:
        out.setdefault(per, []).append(p)
    return {per: tuple(ps) for per, ps in out.items()}


# ------------------------------------------------------------------------------------------------
# Minting
# ------------------------------------------------------------------------------------------------
def parse_treatment(treatment: str) -> tuple[str, str | None, bool]:
    """``"none"`` -> ("none", None, False); ``"complete:named+tierb"`` -> ("complete", "named", True).

    Strict: anything outside `ALL_TREATMENTS` raises ValueError. ``"exp1:B"`` -> ("exp1", "B", False).
    """
    if isinstance(treatment, str) and treatment in EXP1_TREATMENTS:
        return "exp1", treatment.partition(":")[2], False
    if treatment == "complete" or treatment == "complete" + TIERB:
        raise ValueError(
            "information treatment 'complete' needs an explicit ScheduleView content: 'complete:aggregate' or "
            "'complete:named' (optionally with '+tierb'). What subjects saw under complete information is "
            "unverified, so there is no default")
    if not isinstance(treatment, str) or treatment not in TREATMENT_STRINGS:
        raise ValueError(f"unknown information treatment {treatment!r}; expected one of {ALL_TREATMENTS}")
    tierb = treatment.endswith(TIERB)
    arm = treatment[:-len(TIERB)] if tierb else treatment
    base, _, content = arm.partition(":")
    return base, (content or None), tierb


def schedule_view(model, content: str) -> ScheduleView:
    """The model's schedule as a `ScheduleView` (one unit per trader, ids as `CDAMarketModel` assigns them:
    buyers ``0..nb-1`` then sellers; periods from `model.schedule_periods` when the model states it, else None).
    ``"aggregate"`` is minted as a narrowing of ``"named"``."""
    nb = len(model.values)
    named = ScheduleView({k: [v] for k, v in enumerate(model.values)},
                         {nb + k: [c] for k, c in enumerate(model.costs)},
                         content="named", periods=getattr(model, "schedule_periods", None))
    return named if content == "named" else named.narrow(content)


def mint(model, trader, treatment: str) -> dict:
    """Capabilities to add to `trader`'s endowment under `treatment`. Consumes no random draws.

    Raises TypeError when a non-"none" treatment is minted for an LLM trader that cannot read it (a plain
    `LLMTrader`): the treatment would be granted but never reach the prompt (a silent null treatment).
    """
    base, content, tierb = parse_treatment(treatment)
    if base == "none":
        return {}
    if base == "exp1":
        return mint_exp1(model, trader, content)
    if isinstance(trader, LLMTrader) and not isinstance(trader, InformedLLMTrader):
        raise TypeError(
            f"information treatment {treatment!r} would be minted for {type(trader).__name__} {trader.aid}, "
            "which never reads it (a silent null treatment); pass llm_agent_cls=InformedLLMTrader "
            "(baseagent.markets.cda.information)")
    caps = dict(own_valuation=OwnValuationView(trader, reveal_id=(content == "named")),
                history=HistoryView(ShoutFeed(model.market), model.market))
    if base == "complete":
        caps["schedule"] = schedule_view(model, content)
    if tierb:
        caps["shouts"] = ShoutView(ShoutFeed(model.market))
        caps["own_quote"] = OwnQuoteView(model.market, trader)
    return caps


def mint_exp1(model, trader, tier: str) -> dict:
    """Experiment 1's tier A or B views for `trader` (see the module docstring). Consumes no random draws.

    Only under Experiment 1's institution (the prompts state its rules).

    ``READS_EXP1_VIEWS`` is the opt-in hook for LLM traders: an `LLMTrader` subclass sets the class attribute
    ``READS_EXP1_VIEWS = True`` to declare that it renders its prompt with `baseagent.markets.cda.exp1_prompt.render_prompt`
    (Experiment 1's LLM trader class, plan item T3-1, will set it). Without it the grant would never reach a prompt
    (a silent null treatment) and TypeError is raised. Rule-based traders (`CDATrader`) need no opt-in.
    """
    if tier not in EXP1_VIEW_NAMES:
        raise ValueError(f"unknown Experiment 1 tier {tier!r}")
    if getattr(model, "institution", None) != "kevin_cda":
        raise ValueError("the Experiment 1 treatments state Kevin Vallier's rules; they need institution='kevin_cda'")
    if isinstance(trader, LLMTrader) and not getattr(trader, "READS_EXP1_VIEWS", False):
        raise TypeError(
            f"information treatment 'exp1:{tier}' would be minted for {type(trader).__name__} {trader.aid}, which "
            "never renders Experiment 1's prompt (a silent null treatment); its class must set READS_EXP1_VIEWS "
            "and render with baseagent.markets.cda.exp1_prompt.render_prompt")
    strategy = getattr(trader, "strategy", None)
    if strategy is not None:                        # a CDATrader: its own, already granted menu
        unconstrained, menu = strategy.unconstrained, trader.menu
    else:
        unconstrained = bool(getattr(trader, "unconstrained", False))
        menu = model.menu_for(trader.role, trader.valuation, unconstrained)
    caps = dict(own_valuation=OwnValuationView(trader),
                rules=RulesView(turns=model.turns, quiescence=model.quiescence, capacity=model.Q,
                                unconstrained=unconstrained, menu=menu))
    if tier == "B":
        caps.update(book=BookView(model.market), own_quote_flags=OwnQuoteFlagsView(model.market, trader),
                    trade_count=TradeCountView(model.market))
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


def render_information(views: Mapping[str, object]) -> str:
    """Prompt text for the granted views (keys from `VIEW_NAMES`; others ignored). "" when none is granted."""
    lines: list[str] = []
    own = views.get("own_valuation")
    if own is not None:
        tid = own.trader_id()
        if tid is not None:
            lines.append(f"You are {own.role()} {tid} in the schedule below.")
        lines.append(f"Your {'value' if own.role() == 'buyer' else 'cost'} is {own.valuation()}.")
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
        head = f"Public trade history (up to the last {MAX_TRADES} trades, prices by period)"
        by = group_by_period(hist.recent_trades(MAX_TRADES))
        lines.append(head + (": " + "; ".join(f"period {per}: {_join(ps)}" for per, ps in by.items()) + "."
                             if by else ": no trades yet."))
    shouts_view = views.get("shouts")
    if shouts_view is not None:
        head = f"Recent public shouts (up to the last {MAX_SHOUTS}, oldest first)"
        shouts = shouts_view.recent_shouts(MAX_SHOUTS)
        lines.append(head + (": " + "; ".join(_render_shout(ev) for ev in shouts) + "." if shouts
                             else ": none yet."))
    oq = views.get("own_quote")
    if oq is not None:
        lines.append("The standing quote on your side is "
                     + ("yours." if oq.standing_quote_is_mine() else "not yours (or there is none)."))
    return "\n".join(lines)


class InformedLLMTrader(LLMTrader):
    """An `LLMTrader` whose price prompt adds `render_information` of its granted information views.

    It reads only the views in its own endowment (names in `VIEW_NAMES`); with none, its prompt is
    byte-identical to `LLMTrader`'s. The price range, fail-closed default and `request_value` seam are unchanged.

    `_choose_price` duplicates `LLMTrader._choose_price`'s context line (`baseagent/markets/zi_traders.py`, which P3 does not
    edit); the duplication is guarded by the byte-identity test in `tests/test_cda_information.py`. A public
    context hook on `LLMTrader` (so subclasses only append) is a follow-up.

    It declares `NO_QUOTE_ENTRY` for its own `_choose_price`, which passes `on_unusable` as `LLMTrader`'s does, so
    `llm_on_unusable="no_quote"` (since 1.2) reaches it.
    """

    __slots__ = ()

    #: This class's override on the no-quote path (`baseagent.markets.zi_traders.check_no_quote_entry`).
    NO_QUOTE_ENTRY = ("_choose_price",)

    def information_views(self) -> dict:
        """The information views this trader is endowed with, by name: those of `VIEW_NAMES` its endowment holds."""
        return {n: self.cap(n) for n in VIEW_NAMES if self.endowment.has(n)}

    def _choose_price(self, lo: int, hi: int, market) -> int | None:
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
            on_unusable=self.on_unusable,
        )
        self.decided_by = choice.decided_by
        self.decide_reason = choice.reason
        return choice.value
