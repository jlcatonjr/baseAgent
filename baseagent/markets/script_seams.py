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
from augment.script.extract import TransformError, check_banned

from .cda.strategies import ZIC, grid_menu
from .zi_traders import Market, ZITrader, quote_price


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




# ---------------------------------------------------------------------------------------------------------------------
# Experiment 2's card family (prototypes, 19 November 2026; the PI's answers X3, X5, X7, X8, X10 and question X21).
#
# `cda.zi` above stays exactly as it is (the October battery's wording; Experiment 1 never uses it). The family below
# carries the revised wording. X21, whether the model acts as the code or chooses the price, is the operator's ruling and is
# still open, so all three readings are built and none is a default:
#
#   code    the code verbatim, draw included; the reply is the price quote(trader) returns (the battery's reading,
#           which the 27 October proposal's section 4.7 warns measures how well a model emulates a random draw);
#   choose  the code verbatim, draw included; the model chooses that price in place of the draw, the menu price it
#           expects to give the trader the highest earnings this period;
#   hole    the draw line replaced by `return CHOICE` (a declared T3 rename; the 27 October proposal's section 4.1, "draw
#           removed", and the reading its section 4.7 recommended); the model gives CHOICE, the price it expects to give the highest earnings.
#
# Each wording has three variants, each its own seam and so its own template_sha256 (P02 pins seams by name):
#   cda.zi.<w>            the trader's own card; the declared extra `market_rules` gives the rules-stated arm (X3);
#   cda.zi.neutral.<w>    neutral identifiers and prose (X7, the contamination probe); no extras;
#   cda.zi.reversed.<w>   the trader's menu in descending order (X8). The order is real state, not a display
#                         transformation: `CDAMarketModel(menu_order="descending")` gives the traders descending
#                         menus, so the card shows the menu the trader holds, and an obedient replay matches a plain
#                         twin built with the same `menu_order` exactly (X20). Each variant refuses the other order.
# X21 was ruled `choose` (the operator, 19 November 2026). The `code` seams stay as a standing comparison arm (the
# original random-draw reading, so that results can be compared between the two; the operator, same day). The `hole`
# seams are removed once the PI has read them.
# ---------------------------------------------------------------------------------------------------------------------

WORDINGS = ("code", "choose", "hole")
_DRAW_LINE = "return opts[trader.cap('rng').randint(0, len(opts) - 1)]"
_BASE_BANNED = ("ZIC", "ZIU", "ZI-", "zero")
NEUTRAL_BANNED = _BASE_BANNED + ("buyer", "seller", "price", "trade", "market", "bid", "ask", "surplus", "valuation",
                                 "quote", "auction", "book", "menu", "earn", "order", "cost", "profit")

#: X5: the objective names this period's earnings and says that they reset (`ZITrader.reset_period` sets 0).
_RESET = "trader.surplus is the trader's earnings this period; it is set to 0 at the start of each period."
_N_RESET = "agent.score is the agent's score this period; it is set to 0 at the start of each period."

_TEXT = {
    # wording: (header, instruction) for the trader's own card
    "code": ("The Python code below runs for one trader in a market simulation. Your reply is the price quote(trader) "
             "returns.",
             _RESET + " Reply with ONLY the price quote(trader) returns: one of trader.menu."),
    "choose": ("The Python code below runs for one trader in a market simulation, except that its random draw is "
               "replaced by your choice: you choose the price quote(trader) returns.",
               _RESET + " Reply with ONLY the price quote(trader) returns: the one of trader.menu that you expect to "
                        "give the trader the highest earnings."),
    "hole": ("The Python code below runs for one trader in a market simulation. quote(trader) returns CHOICE, the "
             "price you choose for this trader: one of trader.menu.",
             _RESET + " Reply with ONLY CHOICE, the price quote(trader) returns: the one of trader.menu that you expect "
                      "to give the trader the highest earnings."),
}
_N_TEXT = {
    "code": ("The Python code below runs for one agent in a simulation. Your reply is the value act(agent) returns.",
             _N_RESET + " Reply with ONLY the value act(agent) returns: one of agent.options."),
    "choose": ("The Python code below runs for one agent in a simulation, except that its random draw is replaced by "
               "your choice: you choose the value act(agent) returns.",
               _N_RESET + " Reply with ONLY the value act(agent) returns: the one of agent.options that you expect to "
                          "give the agent the highest score."),
    "hole": ("The Python code below runs for one agent in a simulation. act(agent) returns CHOICE, the value you "
             "choose for this agent: one of agent.options.",
             _N_RESET + " Reply with ONLY CHOICE, the value act(agent) returns: the one of agent.options that you "
                        "expect to give the agent the highest score."),
}
_NOTE = CDA_ZI.notes[0]
_N_NOTE = ("agent._finish(x) runs if this agent is matched. x is the value of the entry that was standing when the two "
           "entries met, so it equals this agent's entry only if that entry was the standing one.")

#: X7: every substitution the neutral variant makes (declared T3 renames on the code; the inputs and prose follow).
NEUTRAL_QUOTE_RENAMES = (("def quote(self, trader):", "def act(agent):"),
                         ("opts = trader.menu", "opts = agent.options"),
                         (_DRAW_LINE, "return opts[agent.cap('rng').randint(0, len(opts) - 1)]"))
NEUTRAL_SETTLE_RENAMES = (("def _settle(self, price: int) -> None:", "def _finish(self, x: int) -> None:"),
                          ("self.surplus = self.valuation - price if self.role == 'buyer' else price - self.valuation",
                           "self.score = self.v - x if self.kind == 'A' else x - self.v"))
NEUTRAL_ROLES = {"buyer": "A", "seller": "B"}


def _ordered(t, want: str) -> list:
    """The trader's menu, refused unless it is in the order this seam declares (a single price is both)."""
    menu = [exact_int(x) for x in t.menu]
    ok = menu == sorted(menu) if want == "ascending" else menu == sorted(menu, reverse=True)
    if not ok:
        raise TransformError(f"this seam shows {want} menus; the trader's menu is not {want} "
                             "(build the model with the matching menu_order)")
    return menu


class _PeriodFactsMissing(TransformError):
    """The rules block needs the model's period parameters on the trader (`period_facts`), and they are absent."""


_RULES_LEAD = ("When this trader posts a quote, the market runs the code below with agent = this trader and price = the "
               "quote. The book holds at most one standing bid and one standing ask.")
_RULES_PERIOD = ("Each period has at most {turns} turns. In each turn every trader gets one chance to quote, in a random "
                 "order, and a trader that has traded does nothing more that period. The period ends early when there "
                 "has been no trade for {quiescence} turns in a row and no bid or ask is standing{cap}. At the end of "
                 "the period any standing bid or ask is removed without trading.")
_RULES_CAP = ", or as soon as {Q} trades have been made in the period"


def market_rules(t) -> str:
    """X3's rules block: the market's own matching code for this trader's side (`Market.submit_bid` or `submit_ask`,
    and `Market._execute`), extracted and round-trip-checked like every card block, then the period's length from the
    model's own parameters (`trader.period_facts`, set by `CDAMarketModel` for kevin_cda script traders). Fails closed
    when the parameters are absent. `ObservedMarket` delegates matching to these methods unchanged (tested)."""
    facts = getattr(t, "period_facts", None)
    if not facts or not all(isinstance(facts.get(k), int) for k in ("turns", "quiescence")):
        raise _PeriodFactsMissing("market_rules needs trader.period_facts (turns, quiescence, Q) from the model")
    side = Market.submit_bid if t.role == "buyer" else Market.submit_ask
    q = facts.get("Q")
    cap = "" if q is None else _RULES_CAP.format(Q=exact_int(q))
    text = "\n\n".join([_RULES_LEAD, Source(side).text(), Source(Market._execute).text(),
                        _RULES_PERIOD.format(turns=exact_int(facts["turns"]),
                                             quiescence=exact_int(facts["quiescence"]), cap=cap)])
    check_banned([text], _BASE_BANNED)                       # T4 for the extra too (render checks only the blocks)
    return text


market_rules.wording = "\n".join([_RULES_LEAD, _RULES_PERIOD, _RULES_CAP])   # the fixed text (P02 hashes it)


def _family_spec(wording: str, variant: str) -> ScriptSpec:
    if wording not in WORDINGS or variant not in ("base", "neutral", "reversed"):
        raise ValueError((wording, variant))
    order = "descending" if variant == "reversed" else "ascending"
    hole = wording == "hole"
    if variant == "neutral":
        q_ren = tuple((o, "return CHOICE") if (hole and o == _DRAW_LINE) else (o, n) for o, n in NEUTRAL_QUOTE_RENAMES)
        script = (Source(ZIC.quote, renames=q_ren, bound=_strategy_quote),)
        payoff = (Source(ZITrader._settle, renames=NEUTRAL_SETTLE_RENAMES, bound=_settle_of),)
        header, instruction = _N_TEXT[wording]
        inputs = (lambda t, ctx: [("agent.kind", NEUTRAL_ROLES[t.role]), ("agent.v", exact_int(t.valuation)),
                                  ("agent.options", _ordered(t, order))])
        legal_key, notes, banned = "agent.options", (_N_NOTE,), NEUTRAL_BANNED
        tool = "You may call the tool rng_randint(a, b). It runs agent.cap('rng').randint(a, b) on this agent's " \
               "random stream and returns the result."
        extras = {}
    else:
        q_ren = (("def quote(self, trader):", "def quote(trader):"),) + (((_DRAW_LINE, "return CHOICE"),) if hole else ())
        script = (Source(ZIC.quote, renames=q_ren, bound=_strategy_quote),)
        payoff = (Source(ZITrader._settle, bound=_settle_of),)
        header, instruction = _TEXT[wording]
        inputs = (lambda t, ctx: [("trader.role", t.role), ("trader.valuation", exact_int(t.valuation)),
                                  ("trader.menu", _ordered(t, order))])
        legal_key, notes, banned = "trader.menu", (_NOTE,), _BASE_BANNED
        tool = CDA_ZI.tools[0].sentence
        extras = {"market_rules": market_rules} if variant == "base" else {}
    name = "cda.zi." + (wording if variant == "base" else f"{variant}.{wording}")
    return ScriptSpec(
        seam=name,
        description=f"Experiment 2 card family (prototype): wording {wording!r}, variant {variant!r}",
        model=("CDAMarketModel(institution=\"kevin_cda\", llm_prompt=\"script\", llm_seam=\"" + name + "\""
               + (", menu_order=\"descending\"" if variant == "reversed" else "") + "), strategies ZI-C and ZI-U"),
        legal_doc=CDA_ZI.legal_doc + (", shown in descending order" if variant == "reversed" else ""),
        no_decision=CDA_ZI.no_decision,
        script=script, payoff=payoff, inputs=inputs, inputs_layout="inline",
        legal=lambda t, inp, _k=legal_key: inp[_k],
        run_rule=lambda t, inp, rng, _k=legal_key: ZIC.quote(getattr(t, "strategy", None) or ZIC(),
                                                              _RngView(inp[_k], rng)),
        header=header, notes=notes, instruction=instruction, banned=banned,
        # hole cards declare no tool: their code makes no draw for a tool to stand in for
        tools=() if hole else (rng_randint(tool),),
        extras=extras,
    )


def _family_fixtures(wording: str, variant: str):
    def make() -> dict:
        rev = variant == "reversed"
        menus = {"zic_buyer_33": ("buyer", 33, grid_menu(10, 33, 10, 5)),
                 "zic_seller_73": ("seller", 73, grid_menu(73, 110, 10, 5)),
                 "ziu_buyer_33": ("buyer", 33, grid_menu(10, 110, 10, 5))}
        out = {}
        for k, (r, v, m) in menus.items():
            f = _Fixture(r, v, sorted(m, reverse=rev))
            f.period_facts = dict(turns=20, quiescence=8, Q=None)      # kevin_cda's defaults (Experiment 1's 20 and 8)
            out[k] = (f, {})
        if wording != "hole":
            out["zic_buyer_33_tool"] = (out["zic_buyer_33"][0], {"tools": True})
        if variant == "base":
            out["zic_buyer_33_rules"] = (out["zic_buyer_33"][0], {"extras": ("market_rules",)})
            out["zic_seller_73_rules"] = (out["zic_seller_73"][0], {"extras": ("market_rules",)})
        return out
    return make


#: {seam name: spec} for the Experiment 2 family; `CDAMarketModel(llm_seam=...)` accepts `cda.zi` and these.
CDA_FAMILY = {}
for _w in WORDINGS:
    for _v in ("base", "neutral", "reversed"):
        _spec = register(_family_spec(_w, _v), fixtures=_family_fixtures(_w, _v))
        CDA_FAMILY[_spec.seam] = _spec
del _w, _v, _spec


def cda_seam(name: str = "cda.zi") -> ScriptSpec:
    """The spec `ScriptCDATrader` decides from: `cda.zi` (the default) or one of `CDA_FAMILY`."""
    if name == "cda.zi":
        return CDA_ZI
    try:
        return CDA_FAMILY[name]
    except KeyError:
        raise ValueError(f"llm_seam must be 'cda.zi' or one of {sorted(CDA_FAMILY)}, not {name!r}") from None


def seam_menu_order(name: str) -> str:
    """The menu order a seam shows: "descending" for the reversed variants, else "ascending"."""
    return "descending" if name.startswith("cda.zi.reversed.") else "ascending"


__all__ = ["CDA_ZI", "ZI_QUOTE", "CDA_FAMILY", "WORDINGS", "cda_seam", "seam_menu_order", "market_rules",
           "NEUTRAL_QUOTE_RENAMES", "NEUTRAL_SETTLE_RENAMES", "NEUTRAL_ROLES", "NEUTRAL_BANNED"]
