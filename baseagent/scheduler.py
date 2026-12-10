"""Schedulers — capability-blind activation of agents.

A scheduler decides the ORDER in which agents are activated each tick. It is deliberately blind to
what capabilities agents hold: it treats a plain agent and an LLM-augmented agent identically as
objects with `step()` (doc 01 §6 — one scheduler, mixed populations). Two classic activation
regimes are provided; both are `O(n)` per tick and hold no per-agent state beyond the population.
"""
from __future__ import annotations

import random
from typing import Iterable

from .agent import Agent


class Scheduler:
    """Base scheduler. `step(agents, rng)` activates the population once."""

    def order(self, agents: list[Agent], rng: random.Random) -> Iterable[Agent]:  # pragma: no cover
        """The order in which `agents` are activated this tick; a subclass implements it."""
        raise NotImplementedError

    def step(self, agents: list[Agent], rng: random.Random) -> None:
        """Activate the population once: call each agent's `step()` in `order(agents, rng)`."""
        for a in self.order(agents, rng):
            a.step()


class RandomActivation(Scheduler):
    """Activate every agent once per tick, in a fresh random order (MESA's default regime)."""

    def order(self, agents: list[Agent], rng: random.Random) -> Iterable[Agent]:
        """A fresh random permutation of `agents`: a copy shuffled with `rng` (the population list is unchanged)."""
        shuffled = list(agents)
        rng.shuffle(shuffled)
        return shuffled


class SimultaneousActivation(Scheduler):
    """Two-phase: every agent computes into a staged buffer, then all commit.

    Agents implement `step()` (stage) and `advance()` (commit). Used where an agent must not see
    other agents' *this-tick* moves while deciding (e.g. cellular-automaton-style updates).
    """

    def step(self, agents: list[Agent], rng: random.Random) -> None:
        """Call every agent's `step()` (stage), then every agent's `advance()` where it defines one (commit), in
        population order."""
        for a in agents:
            a.step()
        for a in agents:
            advance = getattr(a, "advance", None)
            if advance is not None:
                advance()

    def order(self, agents: list[Agent], rng: random.Random) -> Iterable[Agent]:
        """The population in its own order (`rng` is not used)."""
        return agents
