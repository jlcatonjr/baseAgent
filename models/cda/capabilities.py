"""`ShoutFeed`: the capability that delivers public market events to a learner (ZIP, GD).

A trader endowed with a `ShoutFeed` may (a) subscribe one listener, which the market calls synchronously for every
public `ShoutEvent`, and (b) read the public event log. It cannot submit orders (that is `MarketHandle`), read
the model-side quote or trade records, or learn any trader's identity or valuation: `ShoutEvent` carries none.

Honest ceiling (as `baseagent/capability.py` states): in Python this is discipline, not a runtime boundary; the
underlying object is reachable through private attributes.
"""
from __future__ import annotations

import pathlib
import sys
from typing import Callable

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from baseagent import Capability  # noqa: E402

from models.cda.market import ObservedMarket, ShoutEvent  # noqa: E402


class ShoutFeed(Capability):
    """Public shout events of one `ObservedMarket`, attenuated to subscribe + read."""

    __slots__ = ("_market", "_subscribed")

    def __init__(self, market: ObservedMarket) -> None:
        self._market = market
        self._subscribed = False

    def subscribe(self, listener: Callable[[ShoutEvent], None]) -> None:
        """Register this holder's single listener (a second subscription through the same grant is refused)."""
        if self._subscribed:
            raise RuntimeError("this ShoutFeed grant already has a listener")
        self._subscribed = True
        self._market.subscribe(listener)

    def recent(self, k: int | None = None) -> tuple[ShoutEvent, ...]:
        """The last `k` public events (all when k is None), oldest first."""
        ev = self._market.events
        return tuple(ev if k is None else ev[-k:] if k > 0 else ())
