"""Experiment 2's X20 control backends (P03; offline controls, never a model): the driver's twin of each trader's RNG
substream, and two backends that answer a script card the way the rule would, behind the same CapabilityManager,
decider and journal as a real model.

* `TwinStreams`: `model.rng_substream(aid)` is deterministic (the model seed and the trader's key), so the driver can
  hold its own copy. In aligned draws a script trader draws exactly once per decision (its rule's draw, at render), so
  the twin's next draw is the rule's own value for that decision, computed driver-side and never through the agent.
  A twin advances only when its backend is asked: a control run is re-run from its start, never resumed from a
  recorded prefix (whose replies would not advance it).
* `PlaceboBackend` (X20b): replies with the rule's own value. `ObedientBackend` (X20a): executes the card's own code
  blocks with the twin as the trader's RNG (an `exec` of the card's extracted source; offline only).
"""
from __future__ import annotations

import contextlib
import contextvars

__all__ = ["TwinStreams", "PlaceboBackend", "ObedientBackend"]


class TwinStreams:
    """The driver's twin of each trader's RNG substream, from the same model seed and key."""

    def __init__(self, model) -> None:
        self._s = {a.aid: model.rng_substream(a.aid) for a in model.agents}
        self._menus = {a.aid: list(a.menu) for a in model.agents}

    def rule_value(self, aid):
        """The rule's own value for `aid`'s next decision (one draw over its menu, as `ZIC.quote` makes it)."""
        menu = self._menus[aid]
        return menu[self._s[aid].randint(0, len(menu) - 1)]

    def stream(self, aid):
        return self._s[aid]


class _IdentityBackend:
    """A backend that learns which trader it is answering for from the decider's call identity
    (`decider.call_identity` -> backend.call_identity(aid, period, number)), as a sealed backend's seed rule does."""

    def __init__(self) -> None:
        self._aid = contextvars.ContextVar("exp2_control_aid", default=None)
        self.calls = 0

    @contextlib.contextmanager
    def call_identity(self, aid, period, number):
        tok = self._aid.set(aid)
        try:
            yield
        finally:
            self._aid.reset(tok)

    def bind_run(self, run_seed):  # the decider binds a sealed backend to the run's seed; nothing to bind here
        return None

    def _current(self):
        aid = self._aid.get()
        if aid is None:
            raise RuntimeError("a control backend was asked outside a call identity")
        return aid


class PlaceboBackend(_IdentityBackend):
    """X20(b): the minimal-harness placebo. It replies with the rule's own value for the trader whose turn it is."""

    def __init__(self, twins: TwinStreams) -> None:
        super().__init__()
        self._twins = twins

    def answer(self, prompt):
        self.calls += 1
        return str(self._twins.rule_value(self._current()))


class ObedientBackend(_IdentityBackend):
    """X20(a): the obedient exact replay. It executes the card's own code blocks on the card's inputs, with the twin
    stream as the trader's RNG, and replies with the value of the call the card's header names. (Offline control
    only: `exec` of the card's extracted source.)"""

    def __init__(self, twins: TwinStreams) -> None:
        super().__init__()
        self._twins = twins

    def answer(self, prompt):
        import ast
        import re
        import types
        self.calls += 1
        head, rest = prompt.split("\n\n", 1)
        code = rest.split("Inputs for this call:\n", 1)[0]
        m = re.search(r"(\w+)\((\w+)\) returns\.", head)
        if m is None:
            raise RuntimeError("the card names no call to obey")
        fn, obj = m.group(1), m.group(2)
        rng = self._twins.stream(self._current())
        target = types.SimpleNamespace(cap=lambda name: rng)
        inputs = rest.split("Inputs for this call:\n", 1)[1].split("\n", 1)[0]
        for item in inputs.split("; "):
            name, _, val = item.partition(" = ")
            setattr(target, name.split(".", 1)[1], ast.literal_eval(val))
        ns = {obj: target}
        blocks = code.split("\n\n")                  # the script and payoff blocks; an extra block (prose) is skipped
        for b in blocks:
            if b.lstrip().startswith("def "):
                exec(b, ns)  # noqa: S102 - the card's own extracted code, offline control
        return str(ns[fn](target))
