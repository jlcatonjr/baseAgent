"""Runtime verification of the two links a script card depends on (tests and audits; never on a model's hot path).

* **L1, ABM file to card.** `trace_rule_calls` records, with `sys.setprofile`, every call of a seam's own code
  objects during a run of the plain model (including plain agents routed through `minimal_decide`), with the
  arguments projected at the call event (so 3.13's live `f_locals` is never kept). A non-empty log proves the plain
  agent runs exactly the code object the card is extracted from; `extract._load` has already proved that code object
  is what the named file compiles to.
* **L2, card to agent.** `trace_cards` records every `Card` that `render` returns during a script-mode run, with the
  deciding agent's id. `RecordingBackend` wraps a backend and records exactly what reached it (prompt, tool specs).
  `prompts_are_cards` checks each prompt is a recorded card's text, and its tool specs are that card's.

Pairing (`paired`) is by (agent id, ordinal): the n-th decision of agent a in the plain run against the n-th card of
agent a in the script run. Plain and script runs stay in step when the script-mode model follows its cards with the
RNG tool and live draws (tests/test_script_seams.py shows those runs are identical).
"""
from __future__ import annotations

import sys
from contextlib import contextmanager
from typing import Callable

from .extract import sha256_text


def _agent_id(frame):
    f = frame.f_back
    while f is not None:
        me = f.f_locals.get("self")
        if me is not None and hasattr(me, "aid") and hasattr(me, "endowment"):
            return me.aid
        f = f.f_back
    return None


@contextmanager
def trace_rule_calls(projectors: dict):
    """`projectors`: {function: project(args: dict) -> JSON-plain}. Yields a list of (agent id, qualname, projection)
    in call order. Only calls of exactly these code objects are recorded."""
    targets = {fn.__code__: (fn.__qualname__, proj) for fn, proj in projectors.items()}
    log: list = []
    prev = sys.getprofile()

    def prof(frame, event, arg):
        if event == "call":
            hit = targets.get(frame.f_code)
            if hit is not None:
                co = frame.f_code
                names = co.co_varnames[:co.co_argcount + co.co_kwonlyargcount]
                args = {n: frame.f_locals[n] for n in names if n in frame.f_locals}
                log.append((_agent_id(frame), hit[0], hit[1](args)))

    sys.setprofile(prof)
    try:
        yield log
    finally:
        sys.setprofile(prev)


@contextmanager
def trace_cards():
    """Yields a list of (agent id, Card) for every card `render` returns while active."""
    from . import card as card_mod
    target = card_mod.render.__code__
    log: list = []
    prev = sys.getprofile()

    def prof(frame, event, arg):
        if event == "return" and frame.f_code is target and arg is not None:
            agent = frame.f_locals.get("agent")
            log.append((getattr(agent, "aid", None), arg))

    sys.setprofile(prof)
    try:
        yield log
    finally:
        sys.setprofile(prev)


class RecordingBackend:
    """Wraps a backend; records every request that reaches it (after `ModelAccess` mediation)."""

    def __init__(self, inner) -> None:
        self.inner, self.requests = inner, []

    def answer(self, prompt, **kw):
        self.requests.append({"prompt": prompt, "tools": None})
        return self.inner.answer(prompt, **kw)

    def answer_with_tools(self, prompt, *, tools, tool_exec, sampling=None):
        self.requests.append({"prompt": prompt, "tools": tools})
        return self.inner.answer_with_tools(prompt, tools=tools, tool_exec=tool_exec, sampling=sampling)


def prompts_are_cards(requests: list, cards: list) -> list:
    """Problems found (empty when every request is exactly one recorded card's text and tool specs, one request per
    card)."""
    problems = []
    if len(requests) != len(cards):
        problems.append(f"{len(requests)} requests for {len(cards)} cards")
    for i, (r, (_aid, c)) in enumerate(zip(requests, cards)):    # in order: request i is card i, exactly
        if sha256_text(r["prompt"]) != c.card_sha256:
            problems.append(f"request {i}: prompt is not card {i}")
        elif (r["tools"] or []) != (c.tool_specs or []):
            problems.append(f"request {i}: tool specs differ from card {i}'s")
    return problems


def paired(plain: list, script: list) -> tuple[list, list]:
    """Group two [(agent id, item)] logs by agent and pair them by ordinal. Returns (pairs, problems)."""
    from collections import defaultdict
    a, b = defaultdict(list), defaultdict(list)
    for aid, x in plain:
        a[aid].append(x)
    for aid, x in script:
        b[aid].append(x)
    problems = []
    if set(a) != set(b):
        problems.append(f"agents differ: plain-only {sorted(set(a) - set(b))[:5]}, script-only "
                        f"{sorted(set(b) - set(a))[:5]}")
    pairs = []
    for aid in sorted(set(a) & set(b), key=repr):
        if len(a[aid]) != len(b[aid]):
            problems.append(f"agent {aid}: {len(a[aid])} plain decisions vs {len(b[aid])} cards")
        pairs += [(aid, x, y) for x, y in zip(a[aid], b[aid])]
    return pairs, problems


__all__ = ["trace_rule_calls", "trace_cards", "RecordingBackend", "prompts_are_cards", "paired"]
