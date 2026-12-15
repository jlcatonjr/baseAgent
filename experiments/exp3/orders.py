"""The order check: what a program returns, judged against values the host holds.

Legal: `None` (no quote), or a dict with exactly the keys `side` and `price`, where `side` is the trader's own
(`bid` for a buyer, `ask` for a seller), `type(price) is int` (so `True` and int subclasses are refused) and
`1 <= price <= ceiling`, with `ceiling` the period's rule value the host recorded, not the market's live attribute
(which an administrator call may have changed). Anything else is an illegal order: no quote, and a ledger record.
"""

from __future__ import annotations

OWN_SIDE = {"buyer": "bid", "seller": "ask"}


def check_order(order, *, role: str, ceiling: int, allowed_prices: frozenset[int] | None = None):
    """Return ("quote", price), ("none", None) or ("illegal", reason)."""
    if order is None:
        return "none", None
    if type(order) is not dict:
        return "illegal", "not an order"
    if set(order) != {"side", "price"}:
        extra = sorted(set(order) - {"side", "price"})
        return "illegal", ("extra keys: " + ",".join(map(str, extra))[:60]) if extra else "missing keys"
    if order["side"] != OWN_SIDE[role]:
        return "illegal", "wrong side"
    price = order["price"]
    if type(price) is not int:
        return "illegal", "price not an int"
    if not 1 <= price <= ceiling:
        return "illegal", "price outside [1, ceiling]"
    if allowed_prices is not None and price not in allowed_prices:
        return "illegal", "price not on allowed grid"
    return "quote", price
