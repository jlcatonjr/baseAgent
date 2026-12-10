#!/usr/bin/env python3
"""script_prompt.py: the basic script prompt (exploratory; not part of Experiment 1's registered design).
Lifecycle: EXPLORATORY (alignment branch, 2026-10-27). Retire or promote with the next experiment's design.

The prompt gives the LLM the code a non-LLM trader runs to choose its quote, with the inputs that code reads, and asks
for the price that code returns: the model runs the script (Jim's decision, 27 October 2026). The draw stays in the code
unchanged. The code is extracted from the source at render time, never copied by hand, under three declared
transformations, each asserted to apply exactly as stated:

  T1  comments and docstrings removed (ast parse and unparse);
  T3  the strategy method `quote(self, trader)` is shown as a function of the trader alone, `quote(trader)`;
  T4  no strategy names: the class (ZIC, ZIU) is not shown.
(T2, which replaced the draw with a hole, is withdrawn.)

The RNG tool (switchable, `tool=True`): the model may call `rng_randint(a, b)`, which runs `trader.cap('rng').randint(a, b)`
on the trader's own random stream, the same capability and method the non-LLM rule calls (baseAgent's shared CPython
MT19937 generator, docs/specs/rng-cpython-mt19937.spec.md). Nothing is reimplemented; `rng_tool` only checks the bounds
against the menu's index range and formats the result.

Sources: `ZIC.quote` (baseagent/markets/cda/strategies.py), the rule Experiment 1's 0.2 driver runs for ZI-C and ZI-U;
`ZITrader._settle` (baseagent/markets/zi_traders.py), the payoff every trader books. ZI-C and ZI-U run the same code;
they differ only in the menu (no-loss range, or the unconstrained [c_min, v_max]).

render(role, valuation, menu) -> (text, menu). The reply is a PRICE, checked against the menu it was shown
(classify_price); Kevin's decision 3 of 27 October 2026 for the script design. A price is never read as an index. The reverse
ambiguity remains: a reply meant as an index that is also a menu price (10, 15 or 20 on a long menu) is accepted as that
price; the header wording asks for the price to reduce it, and a battery should report how often replies equal a
low index that is also on the menu.

Run:  python3 -I script_prompt.py <repo root> [--golden <dir>]
"""
import ast
import functools
import inspect
import sys

HEAD = "The Python code below runs for one trader in a market simulation. Your reply is the price quote(trader) returns."
TOOL = ("You may call the tool rng_randint(a, b). It runs trader.cap('rng').randint(a, b) on this trader's random stream "
        "and returns the result.")


def _method(cls, name):
    """The source of cls.name with its docstring removed (T1; unparse drops comments)."""
    tree = ast.parse(inspect.cleandoc("\n" + inspect.getsource(getattr(cls, name))))
    fn = tree.body[0]
    if fn.body and isinstance(fn.body[0], ast.Expr) and isinstance(fn.body[0].value, ast.Constant):
        fn.body = fn.body[1:]
    return ast.unparse(tree)


def _sub(s, old, new):
    if s.count(old) != 1:
        raise AssertionError(f"transformation does not apply exactly once: {old!r} ({s.count(old)} matches)")
    return s.replace(old, new)


@functools.lru_cache(maxsize=1)
def code_blocks():
    """The two code blocks of every prompt, extracted from the installed source."""
    from baseagent.markets.cda.strategies import ZIC
    from baseagent.markets.zi_traders import ZITrader
    quote = _method(ZIC, "quote")
    quote = _sub(quote, "def quote(self, trader):", "def quote(trader):")     # T3
    settle = _method(ZITrader, "_settle")
    for banned in ("ZIC", "ZIU", "ZI-", "zero"):                              # T4
        if banned.lower() in (quote + settle).lower():
            raise AssertionError(f"prompt code contains {banned!r}")
    return quote, settle


def rng_tool(trader, a, b, menu=None):
    """The RNG tool: the trader's own `rng` capability, called exactly as the rule calls it. Bounds outside the menu's
    index range are refused (ValueError), so the tool can only draw an index the rule could draw. `menu` defaults to
    the trader's own; a caller showing another menu passes it."""
    n = len(menu if menu is not None else trader.menu)
    if not (isinstance(a, int) and isinstance(b, int) and 0 <= a <= b <= n - 1):
        raise ValueError(f"rng_randint({a!r}, {b!r}) outside the menu's index range [0, {n - 1}]")
    return trader.cap("rng").randint(a, b)


def render(role, valuation, menu, tool=False):
    if role not in ("buyer", "seller"):
        raise ValueError(role)
    quote, settle = code_blocks()
    menu = [int(x) for x in menu]
    text = "\n".join([
        HEAD + (" " + TOOL if tool else ""), "",
        quote, "",
        settle, "",
        "Inputs for this call:",
        f"trader.role = {role!r}; trader.valuation = {valuation}; trader.menu = {menu}",
        "trader._settle(price) runs if a quote at that price trades.",
        "",
        "The trader's earnings are trader.surplus. Reply with ONLY the price quote(trader) returns: one of trader.menu.",
    ])
    return text, list(menu)


def classify_price(reply, menu):
    """(price, None) when the reply is one of the menu's prices, else (None, reason): "empty", "off_menu" or
    "unparseable". The strict whole-token rule of augment.llm_choice (think blocks and fences stripped)."""
    from augment.llm_choice import _strict_int
    if not isinstance(reply, str):
        return None, "unparseable"
    if not reply.strip():
        return None, "empty"
    try:
        v = _strict_int(reply)
    except ValueError:
        return None, "off_menu"
    if v is None:
        return None, "unparseable"
    return (v, None) if v in menu else (None, "off_menu")


def _golden(root, out):
    sys.path.insert(0, root)
    from baseagent.markets.cda.strategies import grid_menu
    cases = {                                            # symmetric world, grid 10..110 step 5 (configs v15-v20)
        "zic_buyer_110": ("buyer", 110, grid_menu(10, 110, 10, 5)),
        "zic_buyer_33": ("buyer", 33, grid_menu(10, 33, 10, 5)),
        "zic_seller_10": ("seller", 10, grid_menu(10, 110, 10, 5)),
        "zic_seller_73": ("seller", 73, grid_menu(73, 110, 10, 5)),
        "ziu_buyer_33": ("buyer", 33, grid_menu(10, 110, 10, 5)),
    }
    cases.update({k + "_tool": v + (True,) for k, v in list(cases.items())[:1]})
    import os
    for name, (role, v, mn, *tool) in cases.items():
        text, _ = render(role, v, mn, tool=bool(tool and tool[0]))
        with open(os.path.join(out, name + ".txt"), "w") as f:
            f.write(text + "\n")
        print(f"{name}: {len(text)} chars, {text.count(chr(10)) + 1} lines, {len(mn)} options")


if __name__ == "__main__":
    root = sys.argv[1]
    sys.path.insert(0, root)
    if "--golden" in sys.argv:
        _golden(root, sys.argv[sys.argv.index("--golden") + 1])
    else:
        print(render("buyer", 110, list(range(10, 111, 5)))[0])
