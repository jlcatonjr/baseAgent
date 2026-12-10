"""The base Agent — a standard OOP ABM object, POLA-endowed.

An `Agent` is deliberately the same mental model as NetLogo/MASON/MESA/Repast/Agents.jl: an object
with state and a `step()` the scheduler invokes each tick. What makes it POLA is that it reaches the
world *only* through its `Endowment` — there is no `self.model` back-reference handing it ambient
authority. A plain agent holds no adversarial capability and runs native/fast (doc 01 §2). An LLM
agent is *this same base* whose endowment additionally includes an LLM capability (doc 01 §4) — the
augmentation changes the endowment, not the class.
"""
from __future__ import annotations

from .capability import Endowment, NO_ENDOWMENT


class Agent:
    """Base agent: an identity, an endowment (grant-only capabilities), and a `step()`.

    Subclasses add state fields and implement `step()`. They obtain authority via `self.cap(name)`
    (which raises if not endowed) — never via a global or a back-reference to the model.
    """

    __slots__ = ("aid", "endowment")

    def __init__(self, aid: object, endowment: Endowment | None = None) -> None:
        self.aid = aid
        self.endowment = endowment if endowment is not None else NO_ENDOWMENT

    def cap(self, name: str) -> object:
        """Fetch a granted capability by name (raises CapabilityError if not endowed)."""
        return self.endowment.get(name)

    def step(self) -> None:  # pragma: no cover - overridden by subclasses
        """One activation. Override in subclasses. The base does nothing (a valid inert agent)."""
        raise NotImplementedError(f"{type(self).__name__}.step() is not implemented")

    def __repr__(self) -> str:
        return f"{type(self).__name__}(aid={self.aid!r})"
