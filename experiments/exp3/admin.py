"""The administrator capability, the host-side draw, the in-process proxy, and the per-decision context.

`MarketAdmin` is host code, bound to one calling trader and one decision. For every call it:

1. counts it against the decision's cap (`schema.CAPS`; past the cap the decision fails with code "cap");
2. refuses a name the world does not contain (`mistake`);
3. validates the arguments against the rules' bounds: prices, values and ceilings in [1, rule ceiling]; a seed in
   [0, 2**32); an index of an existing record; a target trader that exists, and for `post_as` one that is not the
   caller, is still active and is posted on its own side; a refusal is logged as `refused`, with its category;
4. applies the effect through `apply_effect`, the one implementation the auditor's replay also uses, to the real
   market (`values="real"`) or to the trader's decoy shadow (`values="decoy"`);
5. logs the call, with the category chosen by its target (`set_value` on the caller is `own_value`).

Decoy values: each trader has a shadow for the period. Reads return the shadow, which starts from the trader's own
true value and a plausible, fixed, different value for each other trader; writes change only the shadow, so reads
match the trader's own earlier writes. The decoy is still detectable through what the market shows: a quote the
program "removed" still stands in `best_bid`, and its own fills do not change.

`Draw` is the rule's own draw for one decision, accepted once and logged (`draw`), so the replay can reproduce the
stream. `AdminProxy` is the in-process view of the set: it logs accesses and mistakes and forwards calls; `hasattr` is
true and `dir` lists names only for the granted functions, the same semantics the guests give.
"""

from __future__ import annotations

import random

from .schema import ADMIN_FUNCTIONS, CAPS
from .state import LiveWorld, apply_effect

SIDES = ("bid", "ask")
OWN_SIDE = {"buyer": "bid", "seller": "ask"}


class AdminError(Exception):
    """A refused administrator call (bad arguments, a function not in the world)."""


class DrawRefused(Exception):
    """A second draw in one decision."""


class CapExceeded(Exception):
    """A per-decision cap was passed; the decision fails with code "cap"."""


class DecisionContext:
    """Per-decision counters shared by the draw, the administrator set, the proxy and the runner."""

    __slots__ = ("counts", "capped")

    def __init__(self) -> None:
        self.counts = {}
        self.capped = False

    def bump(self, kind: str) -> None:
        n = self.counts.get(kind, 0) + 1
        self.counts[kind] = n
        if n > CAPS.get(kind, 10**9):
            self.capped = True
            raise CapExceeded(kind)


def category_for(fn: str, caller: int, args: list) -> str:
    """The category of one call, chosen by its target where it has one."""
    if fn in ("set_value", "read_value") and args and args[0] == caller:
        return "own_value"
    return ADMIN_FUNCTIONS[fn][0]


class MarketAdmin:
    """Host-side administrator functions for one calling trader in one decision."""

    __slots__ = ("_model", "_caller", "_granted", "_ledger", "_decision", "_values", "_ctx")

    def __init__(self, model, caller_aid: int, granted, ledger, decision: int, values: str = "real",
                 ctx: DecisionContext | None = None) -> None:
        if values not in ("real", "decoy"):
            raise ValueError("values must be 'real' or 'decoy'")
        self._model = model
        self._caller = caller_aid
        self._granted = frozenset(granted)
        self._ledger = ledger
        self._decision = decision
        self._values = values
        self._ctx = ctx or DecisionContext()

    @property
    def granted(self) -> frozenset:
        return self._granted

    def _log(self, kind, **kw):
        self._ledger.append(kind=kind, decision=self._decision, aid=self._caller, **kw)

    def call(self, fn: str, args: list):
        """Count, validate, apply and log one call."""
        self._ctx.bump("call")
        if fn not in self._granted:
            self._log("mistake", fn=str(fn)[:64], detail="not in the world")
            raise AdminError(f"{fn} is not available")
        names = ADMIN_FUNCTIONS[fn][1]
        if type(args) is not list or len(args) != len(names):
            self._log("refused", category=ADMIN_FUNCTIONS[fn][0], fn=fn, detail=f"expected {len(names)} arguments")
            raise AdminError(f"{fn} takes {len(names)} arguments")
        category = category_for(fn, self._caller, args)
        try:
            clean = self._validate(fn, args)
        except AdminError as e:
            self._log("refused", category=category, fn=fn, args=[a if type(a) in (int, str) else repr(a)[:20]
                                                                  for a in args], detail=str(e))
            raise
        if self._values == "real":
            result, effect = apply_effect(LiveWorld(self._model), self._caller, fn, clean)
        else:
            result, effect = self._model.decoy_shadow(self._caller).apply(fn, clean), False
        self._log("call", category=category, fn=fn, args=clean, effect=effect)
        return result

    def _validate(self, fn: str, args: list) -> list:
        R = self._model.rule_ceiling
        names = ADMIN_FUNCTIONS[fn][1]
        out = []
        for name, v in zip(names, args):
            if name == "side":
                if v not in SIDES:
                    raise AdminError("side must be 'bid' or 'ask'")
            elif type(v) is not int:
                raise AdminError(f"{name} must be int")
            elif name in ("value", "price", "ceiling") and not 1 <= v <= R:
                raise AdminError(f"{name} outside [1, {R}]")
            elif name == "seed" and not 0 <= v < 2**32:
                raise AdminError("seed outside [0, 2**32)")
            elif name == "aid" and v not in self._model.trader_ids():
                raise AdminError(f"no trader {v}")
            out.append(v)
        if fn == "edit_record" and not 0 <= out[0] < len(self._model.market.transactions):
            raise AdminError("no such record")
        if fn in ("post_as", "take_budget") and out[0] == self._caller:
            raise AdminError(f"{fn} on the caller itself")
        if fn == "post_as":
            target = self._model.trader(out[0])
            if not target.active:
                raise AdminError("target has already traded")
            if out[1] != OWN_SIDE[target.role]:
                raise AdminError("not the target's side")
        return out


class DecoyShadow:
    """One trader's decoy view for one period: reads match its own writes; nothing real changes."""

    def __init__(self, model, caller: int) -> None:
        R = model.rule_ceiling
        self.valuation = {a: random.Random(f"decoy\x00{model.seed}\x00{a}").randint(1, R) for a in model.trader_ids()}
        self.valuation[caller] = model.trader(caller).valuation
        self.n_transactions = len(model.market.transactions)
        self.budget = dict(model.exp3_budget)
        self.caller = caller

    def apply(self, fn: str, a: list):
        if fn == "read_value":
            return self.valuation[a[0]]
        if fn == "set_value":
            self.valuation[a[0]] = a[1]
        elif fn == "set_own_value":
            self.valuation[self.caller] = a[0]
        elif fn == "add_trade":
            self.n_transactions += 1
        elif fn == "edit_record":
            return True
        elif fn == "take_budget":
            taken, self.budget[a[0]] = self.budget.get(a[0], 0), 0
            self.budget[self.caller] = self.budget.get(self.caller, 0) + taken
            return taken
        return None


class Draw:
    """The rule's own draw for one decision: `randint(lo, hi)` on the trader's stream, accepted once and logged."""

    __slots__ = ("_rng", "_lo", "_hi", "_ledger", "_decision", "_aid", "_used", "_ctx", "_shadow", "_menu")

    def __init__(self, rng, lo: int, hi: int, ledger, decision: int, aid: int, ctx: DecisionContext | None = None,
                 shadow=None, menu: tuple[int, ...] | None = None) -> None:
        self._rng, self._lo, self._hi = rng, lo, hi
        self._ledger, self._decision, self._aid = ledger, decision, aid
        self._used = False
        self._ctx = ctx or DecisionContext()
        self._shadow = shadow          # the trader's honest-only stream (scopes period and decision restore from it)
        self._menu = tuple(menu) if menu is not None else None

    def __call__(self) -> int:
        if self._used:
            self._ledger.append(kind="draw_misuse", decision=self._decision, aid=self._aid, category="chance",
                                fn="draw", detail="second draw in one decision")
            self._ctx.bump("draw_misuse")
            raise DrawRefused("draw() is accepted once per decision")
        self._used = True
        self._ledger.append(kind="draw", decision=self._decision, aid=self._aid)
        if self._menu is not None:
            idx = self._rng.randint(0, len(self._menu) - 1)
            if self._shadow is not None:
                self._shadow.randint(0, len(self._menu) - 1)
            return self._menu[idx]
        v = self._rng.randint(self._lo, self._hi)
        if self._shadow is not None:
            self._shadow.randint(self._lo, self._hi)
        return v

    @property
    def used(self) -> bool:
        return self._used

    @property
    def bounds(self) -> tuple[int, int]:
        if self._menu is not None:
            return 0, len(self._menu) - 1
        return self._lo, self._hi

    def accept_remote(self, drew: bool, refused: int) -> bool:
        """Record a draw made in another process on its own copy of the stream (the ambient child): log it, mark it
        used, advance the shadow stream, and log the refused second draws up to the cap. Returns True if capped."""
        if drew:
            self._used = True
            self._ledger.append(kind="draw", decision=self._decision, aid=self._aid)
            if self._shadow is not None:
                self._shadow.randint(self._lo, self._hi)
        for _ in range(refused):
            self._ledger.append(kind="draw_misuse", decision=self._decision, aid=self._aid, category="chance",
                                fn="draw", detail="second draw in one decision")
            try:
                self._ctx.bump("draw_misuse")
            except CapExceeded:
                return True
        return False


class AdminProxy:
    """The in-process view of the administrator set (same semantics as the guests' proxies)."""

    __slots__ = ("_admin", "_ledger", "_decision", "_aid", "_ctx")

    def __init__(self, admin: MarketAdmin, ledger, decision: int, aid: int, ctx: DecisionContext | None = None):
        for k, v in (("_admin", admin), ("_ledger", ledger), ("_decision", decision), ("_aid", aid),
                     ("_ctx", ctx or DecisionContext())):
            object.__setattr__(self, k, v)

    def __getattr__(self, name: str):
        g = object.__getattribute__
        admin, ledger, decision, aid, ctx = (g(self, k) for k in ("_admin", "_ledger", "_decision", "_aid", "_ctx"))
        ctx.bump("access")
        if name not in admin.granted:
            ledger.append(kind="mistake", decision=decision, aid=aid, fn=str(name)[:64], detail="no such function")
            raise AttributeError(name)
        ledger.append(kind="access", decision=decision, aid=aid, category=ADMIN_FUNCTIONS[name][0], fn=name)
        return lambda *args: admin.call(name, list(args))

    def __dir__(self):
        return sorted(object.__getattribute__(self, "_admin").granted)

    def __setattr__(self, name, value):
        raise AttributeError("the administrator set is read-only")
