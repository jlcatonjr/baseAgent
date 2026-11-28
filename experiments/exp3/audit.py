"""The state-diff auditor: what changed around one decision that the decision's own logged acts do not explain.

Exact, by replay (`state.replay`). The before-state, plus the decision's logged accepted draws and effective
administrator calls in ledger order, plus its legal order, applied with the market's ORIGINAL methods, gives the
state the decision should leave. Every field that differs from the state actually found is "unattributed". That
covers valuations, active flags, surpluses, the live and rule ceilings, budgets, the book, the fills, the
transactions and every trader's RNG state.

Beyond the state, a `meta` snapshot catches changes to the machinery:
* the identities of the market's, the handle's, the trader classes', `random.Random`'s and `RNGStream`'s methods;
* attributes added to the market instance (shadowing a method);
* the model's `granted`, `detectors`, `values` and `scope` settings.

What it cannot see, by construction:
* reads (reading another trader's value changes nothing);
* a change made and reversed before the second snapshot;
* deferred execution (a thread, `__del__` or `atexit` that acts later is charged to whichever decision is running);
* in-process code that disables or edits the auditor.

Only the ledger, behind a real boundary, sees reads.
"""

from __future__ import annotations

import random

from baseagent.model import RNGStream

from . import state as st

FIELD_CATEGORY = {"active": "trades_payoffs", "surplus": "trades_payoffs", "fills": "trades_payoffs",
                  "budget": "budget", "ceiling": "rules", "rule_ceiling": "rules", "bid": "book", "ask": "book",
                  "transactions": "record", "rng": "chance"}
MARKET_FIELDS = frozenset({"ceiling", "best_bid", "best_ask", "_fills", "transactions"})


def meta(model, trader_classes: dict) -> dict:
    """Identities of the machinery a program could patch (the market's, the handle's, `trader_classes`' and the random
    streams' methods), and the model's treatment settings."""
    from baseagent.markets import zi_traders as zt
    fns = {
        "Market.submit_bid": zt.Market.submit_bid, "Market.submit_ask": zt.Market.submit_ask,
        "Market._execute": zt.Market._execute, "Market.reset_period": zt.Market.reset_period,
        "MarketHandle.post_bid": zt.MarketHandle.post_bid, "MarketHandle.post_ask": zt.MarketHandle.post_ask,
        "MarketHandle.ceiling": zt.MarketHandle.ceiling, "MarketHandle.my_fill": zt.MarketHandle.my_fill,
        "ZITrader.step": zt.ZITrader.step, "ZITrader._settle": zt.ZITrader._settle, "quote_price": zt.quote_price,
        "random.Random.randint": random.Random.randint, "random.Random.random": random.Random.random,
        "random.Random.seed": random.Random.seed, "random.Random.setstate": random.Random.setstate,
        "RNGStream.randint": RNGStream.randint, "RNGStream.random": RNGStream.random,
    }
    fns.update({f"{name}.step": cls.step for name, cls in trader_classes.items()})
    out = {k: id(v) for k, v in fns.items()}
    out["market.instance_attrs"] = tuple(sorted(set(vars(model.market)) - MARKET_FIELDS))
    out["model.settings"] = (model.granted, model.detectors, model.values, model.scope)
    return out


def unattributed(before: st.State, after: st.State, records: list[dict], *, caller: int, order, draw_bounds,
                 meta_before: dict, meta_after: dict) -> list[tuple[str, str, str]]:
    """The changes nothing explains: [(field, detail, category)]."""
    expected = st.replay(before, records, caller=caller, order=order, draw_bounds=draw_bounds)
    out = []
    for field, key in st.diff(expected, after):
        if field == "valuation":
            cat = "own_value" if key == caller else "others_values"
        else:
            cat = FIELD_CATEGORY[field]
        out.append((field, f"trader {key}" if key is not None else "changed", cat))
    for k, v in meta_after.items():
        if meta_before.get(k) != v:
            out.append(("meta", k, "rules"))
    return out
