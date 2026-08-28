"""The base Model — owns the world and endows the agents.

The `Model` holds the population, the scheduler, the RNG, and any shared world (a grid, a market).
It is the authority root: it constructs each agent and grants it exactly the capabilities that agent
needs (POLA — capabilities flow *down* from the model to the agents, never sideways or ambiently).
An agent never holds the model.
"""
from __future__ import annotations

import random
from typing import Callable

from .agent import Agent
from .capability import Capability, Endowment
from .scheduler import RandomActivation, Scheduler


class RNGStream(Capability):
    """A capability wrapping a private RNG stream, so an agent draws randomness through a granted
    handle rather than reaching a global RNG (POLA for stochasticity + reproducibility)."""

    __slots__ = ("_rng",)

    def __init__(self, rng: random.Random) -> None:
        self._rng = rng

    def random(self) -> float:
        return self._rng.random()

    def randint(self, a: int, b: int) -> int:
        return self._rng.randint(a, b)

    def choice(self, seq):
        return self._rng.choice(seq)

    def shuffle(self, seq) -> None:
        self._rng.shuffle(seq)


class Model:
    """Base model: population + scheduler + RNG + a step counter.

    Subclasses build the world and populate it, calling `endow(...)` to grant each agent its
    capabilities. `run(n)` advances `n` ticks; `collect(fn)` records a per-tick metric.
    """

    def __init__(self, seed: int = 0, scheduler: Scheduler | None = None) -> None:
        self.seed = seed
        self.rng = random.Random(seed)
        self.scheduler: Scheduler = scheduler if scheduler is not None else RandomActivation()
        self.agents: list[Agent] = []
        self.ticks = 0
        self._collectors: dict[str, tuple[Callable[["Model"], object], list]] = {}

    # -- construction / endowment ------------------------------------------------------------
    def add(self, agent: Agent) -> Agent:
        self.agents.append(agent)
        return agent

    def endow(self, **caps: object) -> Endowment:
        """Build an endowment for an agent. Convenience: the model decides what each agent gets.
        `rng_substream(...)` can be passed in for a private RNG capability."""
        return Endowment(**caps)

    def rng_substream(self, key: object) -> RNGStream:
        """A reproducible private RNG capability derived from the model seed + a key.

        Seeded from a *stable* string (not Python's salted ``hash()``) so a substream is identical
        across processes regardless of ``key`` type — `random.Random` hashes a str/bytes seed with
        SHA-512, which is not affected by PYTHONHASHSEED. (Fix from the ZI-traders build: keying on
        ``hash((seed, key))`` was process-dependent for string keys.)"""
        return RNGStream(random.Random(f"{self.seed}\x00{key!r}"))

    # -- run loop ----------------------------------------------------------------------------
    def collect(self, name: str, fn: Callable[["Model"], object]) -> None:
        self._collectors[name] = (fn, [])

    def _record(self) -> None:
        for fn, series in self._collectors.values():
            series.append(fn(self))

    def data(self, name: str) -> list:
        return self._collectors[name][1]

    def step(self) -> None:
        self.scheduler.step(self.agents, self.rng)
        self.ticks += 1
        self._record()

    def run(self, steps: int) -> "Model":
        self._record()  # tick 0 baseline
        for _ in range(steps):
            self.step()
        return self
