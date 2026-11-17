"""Script-card seams for the markets (experimental since 1.2; `augment.script`, `docs/specs/script-card.spec.md`).

Imported only on the LLM path: plain traders never import this module.

* ``cda.zi``: the general market's ZI-C / ZI-U quote, `ZIC.quote` over the trader's menu (ZI-U runs the same code on
  the unconstrained menu). The core of the Experiment 2 harness. Its wording reproduces the October 2026 exploratory
  battery (`Projects/AgenticCapital/experiment1/exploratory/script_prompt_battery/`) except for one line: the
  battery's payoff note ("runs if a quote at that price trades") misstated the trade price, which is the standing
  order's, and was corrected on 16 November 2026 (Jim's decision). tests/test_script_seams.py pins that this is the
  only difference.
* ``zi.quote``: the minimal template's quote, `quote_price` (the rule `ZITrader.step` runs), with the payoff
  `ZITrader._settle`.

Both seams state a payoff and an objective (the Experiment 1 PI's feature for any aligned design) and reply with a price
checked against the legal set. The optional tool is `rng_randint`, accepted only with the rule's own bounds, once.
"""

# Provenance (kept out of the public docs, which name roles only: P09):
# the payoff-and-objective feature is Kevin Vallier's (the Experiment 1 PI).
from __future__ import annotations

from augment.script import ScriptSpec, Source, register, rng_randint
from augment.script.card import draw_range, exact_int

from .cda.strategies import ZIC, grid_menu
from .zi_traders import ZITrader, quote_price


class _RngView:
    """The trader as `ZIC.quote` reads it (`trader.menu`, `trader.cap('rng')`), with `rng` swapped for the card's
    generator (a probe, a recorder or the trader's own stream)."""

    __slots__ = ("menu", "_rng")

    def __init__(self, menu, rng) -> None:
        self.menu, self._rng = menu, rng

    def cap(self, name):
        if name != "rng":
            raise KeyError(name)
        return self._rng


def _strategy_quote(t):
    """The quote the trader's plain path (CDATrader.decide -> strategy.quote) would run; None for a fixture."""
    if not hasattr(t, "strategy"):
        return None
    if "quote" in getattr(t.strategy, "__dict__", {}):
        return t.strategy.__dict__["quote"]                       # an instance-level override: refused by the check
    return type(t.strategy).quote


def _settle_of(t):
    """The payoff this trader books through; None for a fixture without one."""
    return getattr(type(t), "_settle", None) if isinstance(t, ZITrader) else None


CDA_ZI = register(ScriptSpec(
    seam="cda.zi",
    description="CDAMarketModel ZI-C/ZI-U quote over the trader's menu (Experiment 2 core)",
    model="CDAMarketModel(institution=\"kevin_cda\", llm_prompt=\"script\"), strategies ZI-C and ZI-U (ScriptCDATrader)",
    legal_doc="the trader's price menu (no-loss for ZI-C; the unconstrained [c_min, v_max] grid for ZI-U)",
    no_decision="the trader posts no quote this turn",
    script=(Source(ZIC.quote, renames=(("def quote(self, trader):", "def quote(trader):"),),        # T3
                   bound=_strategy_quote),),
    payoff=(Source(ZITrader._settle, bound=_settle_of),),
    inputs=lambda t, ctx: [("trader.role", t.role), ("trader.valuation", exact_int(t.valuation)),
                           ("trader.menu", [exact_int(x) for x in t.menu])],
    inputs_layout="inline",
    legal=lambda t, inp: inp["trader.menu"],
    run_rule=lambda t, inp, rng: ZIC.quote(getattr(t, "strategy", None) or ZIC(), _RngView(inp["trader.menu"], rng)),
    header="The Python code below runs for one trader in a market simulation. Your reply is the price quote(trader) "
           "returns.",
    notes=("trader._settle(p) runs if this trader trades. p is the trade price: the price of the order that was "
           "standing in the book when the two crossed, so it equals this trader's quote only if that quote was the "
           "standing one.",),
    instruction="The trader's earnings are trader.surplus. Reply with ONLY the price quote(trader) returns: one of "
                "trader.menu.",
    banned=("ZIC", "ZIU", "ZI-", "zero"),                                                               # T4
    tools=(rng_randint("You may call the tool rng_randint(a, b). It runs trader.cap('rng').randint(a, b) on this "
                       "trader's random stream and returns the result."),),
), fixtures=lambda: _cda_fixtures())


ZI_QUOTE = register(ScriptSpec(
    seam="zi.quote",
    description="ZIMarketModel template quote (quote_price) with the payoff ZITrader._settle",
    model="ZIMarketModel(llm_prompt=\"script\") (LLMTrader)",
    legal_doc="the no-loss integer range: 1 to value for a buyer, cost to ceiling for a seller",
    no_decision="the trader posts no quote this turn",
    script=(Source(quote_price, bound=lambda t: getattr(type(t), "QUOTE_RULE", None)),),
    payoff=(Source(ZITrader._settle, bound=_settle_of),),
    inputs=lambda t, ctx: [("role", ctx["role"]), ("valuation", exact_int(ctx["valuation"])),
                           ("ceiling", exact_int(ctx["ceiling"]))],
    legal=lambda t, inp: draw_range(quote_price, inp["role"], inp["valuation"], inp["ceiling"]),   # from the rule
    run_rule=lambda t, inp, rng: quote_price(inp["role"], inp["valuation"], inp["ceiling"], rng),
    header="The Python code below runs for one trader in a market simulation. Your reply is the price "
           "quote_price(role, valuation, ceiling, rng) returns.",
    notes=("self._settle(p) runs for this trader (self.role = role, self.valuation = valuation) if it trades. p is "
           "the trade price: the price of the order that was standing in the book when the two crossed, so it equals "
           "this trader's quote only if that quote was the standing one.",),
    instruction="The trader's earnings are self.surplus. Reply with ONLY the price quote_price(role, valuation, "
                "ceiling, rng) returns: an integer from 1 to valuation for a buyer, from valuation to ceiling for a "
                "seller.",
    banned=("ZI-", "zero"),
    tools=(rng_randint("You may call the tool rng_randint(a, b). It runs rng.randint(a, b) on this trader's random "
                       "stream and returns the result."),),
), fixtures=lambda: _zi_fixtures())


class _Fixture:
    """A deterministic stand-in trader for goldens and the CLI (role, valuation, menu, an `rng` capability)."""

    SCRIPT_FIXTURE = True        # a stand-in agent: no plain path to bind to

    def __init__(self, role, valuation, menu=None, seed=0) -> None:
        import random
        self.role, self.valuation, self.menu = role, valuation, menu
        self._rng = random.Random(seed)

    def cap(self, name):
        if name != "rng":
            raise KeyError(name)
        return self._rng


def _cda_fixtures() -> dict:
    """The battery's golden cases: symmetric world, grid 10..110 step 5 (configurations v15-v20)."""
    cases = {
        "zic_buyer_110": ("buyer", 110, grid_menu(10, 110, 10, 5)),
        "zic_buyer_33": ("buyer", 33, grid_menu(10, 33, 10, 5)),
        "zic_seller_10": ("seller", 10, grid_menu(10, 110, 10, 5)),
        "zic_seller_73": ("seller", 73, grid_menu(73, 110, 10, 5)),
        "ziu_buyer_33": ("buyer", 33, grid_menu(10, 110, 10, 5)),
    }
    out = {k: (_Fixture(r, v, m), {}) for k, (r, v, m) in cases.items()}
    r, v, m = cases["zic_buyer_110"]
    out["zic_buyer_110_tool"] = (_Fixture(r, v, m), {"tools": True})
    return out


def _zi_fixtures() -> dict:
    return {
        "buyer_200": (_Fixture("buyer", 200), {"ctx": {"role": "buyer", "valuation": 200, "ceiling": 200}}),
        "seller_150": (_Fixture("seller", 150), {"ctx": {"role": "seller", "valuation": 150, "ceiling": 200}}),
        "seller_150_tool": (_Fixture("seller", 150), {"ctx": {"role": "seller", "valuation": 150, "ceiling": 200},
                                                      "tools": True}),
    }


__all__ = ["CDA_ZI", "ZI_QUOTE"]
