"""Experiment 1's tier A and tier B prompts, rendered from a trader's granted views only (plan item T2-4).

Kevin Vallier's renderer (`Projects/AgenticCapital/experiment1/sim/prompts.py`, `render`) is reused unchanged. It is
loaded by path, from the bytes whose SHA-256 is checked against `PROMPTS_SHA256` (the `prompts` entry of Experiment
1's recorded code identity, docs/specs/cda-v15-vectors/vectors.json, which is also its hash at v0.1.0), so a changed
renderer fails closed instead of silently changing the prompts. `ac_sim.py` is never imported (it composes a code
identity at import); `prompts.py` imports nothing.

What a prompt is built from (docs/specs/cda-v15.spec.md §9; `ac_sim.Run.decide_llm`), and the view each input comes
from (`models.cda.information`, treatments ``"exp1:A"`` and ``"exp1:B"``):

* role, value: ``own_valuation`` (role(), valuation()); tiers A and B.
* menu, unconstrained, cap, turns, quiescence: ``rules`` (menu(), unconstrained(), capacity(), turns(),
  quiescence()); tiers A and B.
* the book's prices: ``book`` (bid(), ask()); tier B.
* the book's own-quote flags: ``own_quote`` (is_mine("bid"), is_mine("ask")); tier B.
* trades_so_far: ``trade_count`` (trades_this_period()); tier B.

The tier is B exactly when the ``book`` view is granted. ``descending`` (the reversed-menu diagnostic) is a
presentation setting of the run, passed by the caller. There is no quote or trade history input: the v15 prompts
do not show one. Tier A's call in `ac_sim` passes ``trades_so_far`` too, but tier A never prints it; here a tier A
trader holds no trade count and passes None (the text is the same).

Default deny: a trader under ``"none"`` (the default) holds none of these views, and `prompt_inputs` raises
`CapabilityError` on the first one it lacks. Nothing here reads the trader's `MarketHandle` (which can post), the
model, or another trader.
"""
from __future__ import annotations

import hashlib
import pathlib
import types

from baseagent import CapabilityError  # noqa: F401  (re-exported for callers and tests)

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROMPTS_PATH = ROOT / "Projects" / "AgenticCapital" / "experiment1" / "sim" / "prompts.py"
#: Experiment 1's recorded code identity, `prompts` (unchanged since v0.1.0).
PROMPTS_SHA256 = "ead2fbb53a499a52f0ac191602ced90e5ebecddf972f698ad3432b1201c14dcf"

_RENDERER: types.ModuleType | None = None


def renderer() -> types.ModuleType:
    """Kevin's `prompts` module, loaded once from bytes whose SHA-256 must equal `PROMPTS_SHA256`."""
    global _RENDERER
    if _RENDERER is None:
        src = PROMPTS_PATH.read_bytes()
        sha = hashlib.sha256(src).hexdigest()
        if sha != PROMPTS_SHA256:
            raise RuntimeError(f"{PROMPTS_PATH} has SHA-256 {sha}, not Experiment 1's recorded {PROMPTS_SHA256}; "
                               "re-pin PROMPTS_SHA256 only with a deliberate change to the prompts")
        mod = types.ModuleType("models.cda._exp1_prompts")
        mod.__file__ = str(PROMPTS_PATH)
        exec(compile(src, str(PROMPTS_PATH), "exec"), mod.__dict__)
        _RENDERER = mod
    return _RENDERER


def prompt_inputs(trader) -> dict:
    """The renderer's arguments for `trader`, read from its granted views only (see the module docstring)."""
    own, rules = trader.cap("own_valuation"), trader.cap("rules")
    inputs = dict(role=own.role(), value=own.valuation(), menu=list(rules.menu()),
                  unconstrained=rules.unconstrained(), cap=rules.capacity(), turns=rules.turns(),
                  quiescence=rules.quiescence())
    if trader.endowment.has("book"):
        book, mine, count = trader.cap("book"), trader.cap("own_quote"), trader.cap("trade_count")
        bid, ask = book.bid(), book.ask()
        inputs.update(tier="B", trades_so_far=count.trades_this_period(),
                      book={"bid": None if bid is None else (bid, mine.is_mine("bid")),
                            "ask": None if ask is None else (ask, mine.is_mine("ask"))})
    else:
        inputs.update(tier="A", book=None, trades_so_far=None)
    return inputs


def render_prompt(trader, *, descending: bool = False) -> tuple[str, list]:
    """(prompt text, options) for `trader`'s current decision, as Experiment 1's `decide_llm` renders it."""
    i = prompt_inputs(trader)
    return renderer().render(i.pop("tier"), i.pop("role"), i.pop("value"), i.pop("menu"), i.pop("book"),
                             descending=descending, **i)
