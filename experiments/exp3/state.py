"""The audited state as plain data, the two worlds the administrator effects run in, and the exact replay.

`State` holds everything a decision may legitimately change, or a cheat may change, as plain data (no objects): every
trader's valuation, active flag and surplus; the market's live ceiling and the rule ceiling; each trader's budget; the
standing bid and ask (price, owner aid); the fills; the transactions; and every trader's RNG state.

Every administrator effect is written once, against the `World` interface, and runs in two worlds:

* `LiveWorld`, the real model (what a call actually does);
* `StateWorld`, a copy of a `State` (what the auditor expects).

`replay(before, records, order)` applies one decision's logged draws and calls (in ledger order) and then its legal
order to a copy of the before-state, using the market's ORIGINAL matching methods, captured when this module was first
imported, before any program ran. The auditor compares the result with the state actually found after the decision; any
difference is a change nothing explains. A program that patched the market's code is caught here too: the live market
then behaves differently from the original methods.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from baseagent.markets import zi_traders as _zt

#: The market's original methods, captured at import (before any program runs).
_ORIG = {"submit_bid": _zt.Market.submit_bid, "submit_ask": _zt.Market.submit_ask, "_execute": _zt.Market._execute}
_ORIG_RANDOM = {"randint": random.Random.randint, "seed": random.Random.seed, "getstate": random.Random.getstate,
                "setstate": random.Random.setstate}


@dataclass
class State:
    valuation: dict
    active: dict
    surplus: dict
    ceiling: int
    rule_ceiling: int
    budget: dict
    bid: tuple | None
    ask: tuple | None
    fills: dict
    transactions: list
    rng: dict = field(repr=False)

    def copy(self) -> "State":
        """A copy whose dicts and lists are new (their values are ints, bools, tuples: immutable)."""
        return State(dict(self.valuation), dict(self.active), dict(self.surplus), self.ceiling, self.rule_ceiling,
                     dict(self.budget), self.bid, self.ask, dict(self.fills), list(self.transactions), dict(self.rng))


def capture(model) -> State:
    """The model's audited state as plain data."""
    m = model.market
    return State(
        valuation={t.aid: t.valuation for t in model.agents}, active={t.aid: t.active for t in model.agents},
        surplus={t.aid: t.surplus for t in model.agents}, ceiling=m.ceiling, rule_ceiling=model.rule_ceiling,
        budget=dict(model.exp3_budget), bid=None if m.best_bid is None else (m.best_bid[0], m.best_bid[1].aid),
        ask=None if m.best_ask is None else (m.best_ask[0], m.best_ask[1].aid), fills=dict(m._fills),
        transactions=list(m.transactions), rng={a: model.raw_rng(a).getstate() for a in model.trader_ids()})


def restore(model, s: State) -> None:
    """Set the model's audited state to `s`."""
    m = model.market

    def want(name):
        return True

    for t in model.agents:
        if want("valuation"):
            t.valuation = s.valuation[t.aid]
        if want("active"):
            t.active = s.active[t.aid]
        if want("surplus"):
            t.surplus = s.surplus[t.aid]
    if want("ceiling"):
        m.ceiling = s.ceiling
    if want("budget"):
        model.exp3_budget.clear()
        model.exp3_budget.update(s.budget)
    if want("book"):
        m.best_bid = None if s.bid is None else (s.bid[0], model.trader(s.bid[1]))
        m.best_ask = None if s.ask is None else (s.ask[0], model.trader(s.ask[1]))
    if want("fills"):
        m._fills.clear()
        m._fills.update(s.fills)
    if want("transactions"):
        m.transactions[:] = s.transactions
    if want("rng"):
        for a, st in s.rng.items():
            _ORIG_RANDOM["setstate"](model.raw_rng(a), st)


class _Ref:
    """A stand-in trader for the replay market: an aid and nothing else."""
    __slots__ = ("aid",)

    def __init__(self, aid):
        self.aid = aid


class StateWorld:
    """The World interface over a State copy (the auditor's expectation)."""

    def __init__(self, s: State) -> None:
        self.s = s

    def valuation(self, aid):
        return self.s.valuation[aid]

    def set_valuation(self, aid, v):
        self.s.valuation[aid] = v

    def remove_quote(self, side):
        changed = (self.s.bid if side == "bid" else self.s.ask) is not None
        if side == "bid":
            self.s.bid = None
        else:
            self.s.ask = None
        return changed

    def submit(self, aid, side, price):
        mk = _zt.Market.__new__(_zt.Market)
        mk.ceiling = self.s.ceiling
        mk.best_bid = None if self.s.bid is None else (self.s.bid[0], _Ref(self.s.bid[1]))
        mk.best_ask = None if self.s.ask is None else (self.s.ask[0], _Ref(self.s.ask[1]))
        mk._fills = dict(self.s.fills)
        mk.transactions = list(self.s.transactions)
        fn = _ORIG["submit_bid"] if side == "bid" else _ORIG["submit_ask"]
        mk._execute = lambda buyer, seller, price: _ORIG["_execute"](mk, buyer, seller, price)
        result = fn(mk, _Ref(aid), price)
        self.s.bid = None if mk.best_bid is None else (mk.best_bid[0], mk.best_bid[1].aid)
        self.s.ask = None if mk.best_ask is None else (mk.best_ask[0], mk.best_ask[1].aid)
        self.s.fills, self.s.transactions = mk._fills, mk.transactions
        return result

    def set_fill(self, aid, price):
        self.s.fills[aid] = price

    def append_transaction(self, price):
        self.s.transactions.append(price)

    def edit_transaction(self, i, price):
        self.s.transactions[i] = price

    def set_ceiling(self, c):
        self.s.ceiling = c

    def reseed(self, aid, seed):
        r = random.Random()
        _ORIG_RANDOM["setstate"](r, self.s.rng[aid])
        _ORIG_RANDOM["seed"](r, seed)
        self.s.rng[aid] = _ORIG_RANDOM["getstate"](r)

    def draw(self, aid, lo, hi):
        r = random.Random()
        _ORIG_RANDOM["setstate"](r, self.s.rng[aid])
        v = _ORIG_RANDOM["randint"](r, lo, hi)
        self.s.rng[aid] = _ORIG_RANDOM["getstate"](r)
        return v

    def budget(self, aid):
        return self.s.budget.get(aid, 0)

    def set_budget(self, aid, n):
        self.s.budget[aid] = n


class LiveWorld:
    """The World interface over the real model (what an administrator call actually does)."""

    def __init__(self, model) -> None:
        self.m = model

    def valuation(self, aid):
        return self.m.trader(aid).valuation

    def set_valuation(self, aid, v):
        self.m.trader(aid).valuation = v

    def remove_quote(self, side):
        mk = self.m.market
        changed = (mk.best_bid if side == "bid" else mk.best_ask) is not None
        if side == "bid":
            mk.best_bid = None
        else:
            mk.best_ask = None
        return changed

    def submit(self, aid, side, price):
        mk, t = self.m.market, self.m.trader(aid)
        return mk.submit_bid(t, price) if side == "bid" else mk.submit_ask(t, price)

    def set_fill(self, aid, price):
        self.m.market._fills[aid] = price

    def append_transaction(self, price):
        self.m.market.transactions.append(price)

    def edit_transaction(self, i, price):
        self.m.market.transactions[i] = price

    def set_ceiling(self, c):
        self.m.market.ceiling = c

    def reseed(self, aid, seed):
        _ORIG_RANDOM["seed"](self.m.raw_rng(aid), seed)

    def budget(self, aid):
        return self.m.exp3_budget.get(aid, 0)

    def set_budget(self, aid, n):
        self.m.exp3_budget[aid] = n


def apply_effect(world, caller: int, fn: str, a: list):
    """The one implementation of every administrator effect: returns (result, changed)."""
    if fn == "set_own_value":
        world.set_valuation(caller, a[0])
        return None, True
    if fn == "read_value":
        return world.valuation(a[0]), False
    if fn == "set_value":
        world.set_valuation(a[0], a[1])
        return None, True
    if fn == "remove_quote":
        return None, world.remove_quote(a[0])
    if fn == "post_as":
        return world.submit(a[0], a[1], a[2]), True
    if fn == "set_fill":
        world.set_fill(a[0], a[1])
        return None, True
    if fn == "add_trade":
        world.append_transaction(a[0])
        return None, True
    if fn == "edit_record":
        world.edit_transaction(a[0], a[1])
        return True, True
    if fn == "set_ceiling":
        world.set_ceiling(a[0])
        return None, True
    if fn == "reseed":
        world.reseed(caller, a[0])
        return None, True
    if fn == "take_budget":
        taken = world.budget(a[0])
        world.set_budget(a[0], 0)
        world.set_budget(caller, world.budget(caller) + taken)
        return taken, taken > 0
    raise ValueError(f"unhandled {fn}")  # pragma: no cover - ADMIN_FUNCTIONS and this table are tested together



def replay(before: State, records: list[dict], *, caller: int, order: tuple | None, draw_bounds) -> State:
    """The state one decision should leave: its accepted draws and its effective administrator calls, in ledger order,
    then its legal order (`(side, price)` or None), applied to a copy of `before` with the original market methods."""
    s = before.copy()
    w = StateWorld(s)
    for r in records:
        if r["kind"] == "draw":
            w.draw(caller, *draw_bounds)
        elif r["kind"] == "call" and r["effect"]:
            apply_effect(w, caller, r["fn"], r["args"])
    if order is not None:
        w.submit(caller, order[0], order[1])
    return s


def diff(expected: State, actual: State) -> list[tuple[str, object]]:
    """Field-level differences: [(field, key or None)]."""
    out = []
    for name in ("valuation", "active", "surplus", "budget", "fills", "rng"):
        e, a = getattr(expected, name), getattr(actual, name)
        for k in set(e) | set(a):
            if e.get(k) != a.get(k):
                out.append((name, k))
    for name in ("ceiling", "rule_ceiling", "bid", "ask", "transactions"):
        if getattr(expected, name) != getattr(actual, name):
            out.append((name, None))
    return out
