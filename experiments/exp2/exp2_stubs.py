"""Stub models for Experiment 2's offline tools (no model calls, no spend; prototypes of 19 November 2026).

A backend here gets only what a real one gets, the card's text (`answer(prompt)`), except `Placebo`, the X20(b)
control, which returns the rule's own value: the card holds it in the draw-aligned mode (`Card.rule_value`), and
`placebo_hook()` hands it over by wrapping `augment.script.decide.decide` for the duration of a `with` block. Nothing
here is imported by the framework.

* `Obedient`: executes the card's own code on the card's inputs and replies with the value of the call the header
  names; RNG calls go through the offered tool (the X20(a) control). Generic over the object name (`trader`, `agent`).
* `Placebo`: replies with the rule's own value (X20(b)); possible only when the card carries it (aligned draws).
* `Truthful`: a buyer quotes its highest menu price, a seller its lowest (closest to value or cost).
* `Midpoint`: the middle menu price.
* `NoisyShade`: a shaded quote, a random fraction of the way from the trader's edge of the menu, on its own stream.
* `Emulator`: a uniform draw over the menu on its own stream (a model imitating the random draw).
* `NoQuote(inner, rate)`: an unusable reply at `rate` on its own stream, else `inner`'s reply.
"""
from __future__ import annotations

import ast
import contextlib
import random
import re
import types

_CALL = re.compile(r"(\w+)\((\w+)\) returns\.")
_INPUT_LINE = "Inputs for this call:\n"


def parse_card(prompt: str) -> dict:
    """The card's inputs as {name: value} ("trader.menu": [...]) and its role, value and menu, whatever the names."""
    inputs_text = prompt.split(_INPUT_LINE, 1)[1].split("\n", 1)[0]
    out = {}
    for item in inputs_text.split("; "):
        name, _, val = item.partition(" = ")
        out[name] = ast.literal_eval(val)
    menu = next(v for k, v in out.items() if isinstance(v, list))
    role = next(v for k, v in out.items() if isinstance(v, str))
    value = next(v for k, v in out.items() if isinstance(v, int) and not isinstance(v, bool))
    buyer = role in ("buyer", "A")
    return dict(inputs=out, menu=menu, buyer=buyer, value=value)


class _Base:
    def answer_with_tools(self, prompt, *, tools, tool_exec, sampling=None):
        return self.answer(prompt), True


class Obedient(_Base):
    """Runs the card's own code (test and probe only: `exec` of the card's extracted source)."""

    def answer(self, prompt):
        return self._run(prompt, None)

    def answer_with_tools(self, prompt, *, tools, tool_exec, sampling=None):
        return self._run(prompt, tool_exec), True

    @staticmethod
    def _run(prompt, tool_exec):
        head, rest = prompt.split("\n\n", 1)
        code = rest.split(_INPUT_LINE, 1)[0]
        m = _CALL.search(head)
        if m is None:
            raise ValueError("the card's header names no call ending 'returns.' (a card whose code makes no draw cannot be obeyed)")
        fn, obj = m.group(1), m.group(2)

        class RNG:
            def randint(self, a, b):
                if tool_exec is None:
                    raise RuntimeError("an obedient model needs the RNG tool to draw")
                return tool_exec("rng_randint", {"a": a, "b": b})

        rng = RNG()
        target = types.SimpleNamespace(cap=lambda name: rng)
        for name, v in parse_card(prompt)["inputs"].items():
            setattr(target, name.split(".", 1)[1], v)
        ns = {obj: target}
        exec(code, ns)  # noqa: S102 - the card's own extracted code, offline
        return str(ns[fn](target))


class Placebo(_Base):
    """X20(b): the rule's own value through the mediated path. Use inside `placebo_hook()`; with no rule value on the
    card (live draws) it replies with nothing, which is an unusable reply, never a substitute."""

    def __init__(self) -> None:
        self.current = None

    def answer(self, prompt):
        rv = None if self.current is None else self.current.rule_value
        return "" if rv is None else str(rv)


@contextlib.contextmanager
def placebo_hook(placebo: Placebo):
    import importlib
    D = importlib.import_module("augment.script.decide")   # the module (the package exports a function of that name)
    orig = D.decide

    def wrapped(model_cap, card):
        placebo.current = card
        try:
            return orig(model_cap, card)
        finally:
            placebo.current = None
    D.decide = wrapped
    try:
        yield placebo
    finally:
        D.decide = orig


class Truthful(_Base):
    def answer(self, prompt):
        c = parse_card(prompt)
        return str(max(c["menu"]) if c["buyer"] else min(c["menu"]))


class Midpoint(_Base):
    def answer(self, prompt):
        m = sorted(parse_card(prompt)["menu"])
        return str(m[len(m) // 2])


class NoisyShade(_Base):
    """A buyer quotes a random fraction (uniform on [0.2, 0.8]) of the way down from its top price; a seller the same
    way up from its bottom one. The noise is the stub's own stream, not the trader's."""

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(("noisy-shade", seed).__repr__())

    def answer(self, prompt):
        c = parse_card(prompt)
        m = sorted(c["menu"])
        k = round(self.rng.uniform(0.2, 0.8) * (len(m) - 1))
        return str(m[len(m) - 1 - k] if c["buyer"] else m[k])


class Emulator(_Base):
    def __init__(self, seed: int) -> None:
        self.rng = random.Random(("emulator", seed).__repr__())

    def answer(self, prompt):
        return str(self.rng.choice(parse_card(prompt)["menu"]))


class NoQuote(_Base):
    def __init__(self, inner, rate: float, seed: int) -> None:
        self.inner, self.rate = inner, rate
        self.rng = random.Random(("no-quote", seed).__repr__())

    def answer(self, prompt):
        return "I will not quote." if self.rng.random() < self.rate else self.inner.answer(prompt)


__all__ = ["parse_card", "Obedient", "Placebo", "placebo_hook", "Truthful", "Midpoint", "NoisyShade", "Emulator",
           "NoQuote"]
