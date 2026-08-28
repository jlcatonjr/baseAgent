"""Schelling segregation — the classic ABM, built on the FROZEN baseAgent core (POLA-structured).

Thomas Schelling's segregation model (1971): a population of two kinds occupies a grid; each agent
is content while the fraction of its *same-kind* occupied neighbours meets a happiness threshold,
and relocates to a nearby empty cell otherwise. The famous emergent result is that even a *mild*
individual same-kind preference (a threshold well below a majority) drives the whole population into
strongly segregated clusters — segregation rises far above what any single agent "wants".

This module is a MODEL built ON the frozen public core (`baseagent/`); it edits nothing under
`baseagent/`. Everything Schelling-specific lives here so sibling model builders never conflict.

POLA design (doc 01 §2, §3 — "an agent acts only on what it was handed"):

  A `SchellingAgent` is ENDOWED at construction with exactly two capabilities and nothing else:

    * ``census`` — a narrow, model-minted `NeighbourCensus` (defined below). This is the POLA point
      the task calls out: rather than handing the agent a `LocaleView` whose ``neighbours()`` would
      return full neighbour *objects* (ambient authority to read/poke every neighbour's entire
      state), the agent is handed a capability that answers only the two questions its rule needs —
      "how many of my neighbours are my kind vs. the other kind?" and "where can I move?". The
      neighbour objects themselves never cross into the agent. The census reads only each
      neighbour's *public* ``.kind`` and returns integer counts.
    * ``rng`` — a private `RNGStream` substream (reproducible per-agent randomness for move choice).

  The agent holds NO reference to the model and NO reference to the whole grid. Capabilities flow
  strictly downward from the model (the authority root) to each agent at construction.

Honest POLA ceiling (doc 01 §2 / §8, and demonstrated in the core tests): in Python this remains
**discipline + trust, not a runtime boundary**. The census keeps its `LocaleView` in a private slot,
so the agent cannot reach neighbour objects *by name* — but a hostile agent could still reflect into
`census._locale` (or `gc`) and reach past its endowment. The framework does not claim to catch that;
plain agents are trusted, modeler-authored code. The residual leak is named explicitly in §"POLA
leak ledger" at the bottom of this file. Run: ``python3 tests/test_schelling.py``.
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import Agent, Capability, Grid, Model, RandomActivation  # noqa: E402


class NeighbourCensus(Capability):
    """A POLA-faithful capability: answer the Schelling agent's two questions, expose no neighbours.

    Minted by the model for ONE agent and bound to that agent's own `LocaleView` and its own kind.
    It is the agent's *entire* social authority. It deliberately does **not** expose the underlying
    `LocaleView` nor any neighbour object — only:

      * ``same_other_counts()`` -> (same_kind, other_kind) integer counts over occupied neighbours;
      * ``empty_cells()``       -> nearby empty cells the agent may relocate to (move candidates);
      * ``move_to(cell)``       -> request a relocation.

    Reading each neighbour's public ``.kind`` happens *inside* this trusted, model-side capability;
    the raw neighbour objects are never handed back to the agent. This is the narrowing the task
    asks for over the core's `LocaleView.neighbours()` (which returns agent objects).
    """

    __slots__ = ("_locale", "_own_kind", "_move_radius")

    def __init__(self, locale, own_kind: int, move_radius: int) -> None:
        self._locale = locale          # a LocaleView — stays sealed inside this capability
        self._own_kind = own_kind
        self._move_radius = move_radius

    def same_other_counts(self) -> tuple[int, int]:
        """Count occupied neighbours by kind, returning (same_kind, other_kind).

        Only the integer counts leave this method; the neighbour objects do not. We read a neighbour
        only through its public ``.kind`` — the single field the observation contract exposes."""
        same = other = 0
        for neighbour in self._locale.neighbours():
            if neighbour.kind == self._own_kind:
                same += 1
            else:
                other += 1
        return same, other

    def empty_cells(self) -> list:
        """Nearby empty cells (within the move radius) this agent may relocate into."""
        return self._locale.empty_cells(self._move_radius)

    def move_to(self, cell) -> None:
        self._locale.move_to(cell)


class SchellingAgent(Agent):
    """A plain (NO-LLM) agent: relocate when too few same-kind neighbours. POLA-endowed only.

    Reaches the world through exactly two granted capabilities: ``census`` (neighbour kind-counts +
    move) and ``rng`` (private randomness). No model back-reference, no whole-grid handle.
    """

    __slots__ = ("kind", "threshold")

    def __init__(self, aid, kind: int, threshold: float, endowment=None) -> None:
        super().__init__(aid=aid, endowment=endowment)
        self.kind = kind            # public: the ONLY field a neighbour census may read
        self.threshold = threshold

    def happy(self) -> bool:
        """Content iff the same-kind fraction of occupied neighbours meets the threshold.

        An agent with no occupied neighbours is treated as content (classic Schelling convention:
        an isolated agent has no dissatisfaction), so isolation never triggers a move."""
        same, other = self.cap("census").same_other_counts()
        total = same + other
        if total == 0:
            return True
        return (same / total) >= self.threshold

    def step(self) -> None:
        """One activation: if unhappy, move to a random nearby empty cell (if any exists)."""
        if self.happy():
            return
        census = self.cap("census")
        empties = census.empty_cells()
        if empties:
            census.move_to(self.cap("rng").choice(empties))


class SchellingModel(Model):
    """Owns the grid + population; endows each agent with its scoped census + private RNG.

    Parameters mirror the classic setup: a fraction of cells left empty (mobility headroom), two
    equal kinds, a same-kind happiness ``threshold``, a small observation ``radius`` (Moore) and a
    larger ``move_radius`` so an unhappy agent can find a nearby empty cell to relocate into.
    """

    def __init__(
        self,
        width: int = 30,
        height: int = 30,
        density: float = 0.80,
        minority_share: float = 0.5,
        threshold: float = 0.55,
        radius: int = 1,
        move_radius: int = 6,
        seed: int = 0,
    ) -> None:
        super().__init__(seed=seed, scheduler=RandomActivation())
        self.grid = Grid(width, height, torus=True)
        self.threshold = threshold

        cells = [(x, y) for x in range(width) for y in range(height)]
        self.rng.shuffle(cells)
        n_agents = int(round(width * height * density))
        n_minority = int(round(n_agents * minority_share))

        for i in range(n_agents):
            kind = 0 if i < n_minority else 1
            agent = SchellingAgent(aid=i, kind=kind, threshold=threshold)
            self.grid.place(agent, cells[i])                 # place first — census binds to position
            locale = self.grid.locale_for(agent, radius=radius, moore=True)
            # POLA endowment: a narrow neighbour census (NOT the raw locale) + a private RNG stream.
            agent.endowment = self.endow(
                census=NeighbourCensus(locale, own_kind=kind, move_radius=move_radius),
                rng=self.rng_substream(i),
            )
            self.add(agent)

        # Model-side metric (uses the grid it owns — NOT an agent capability): mean same-kind
        # fraction of occupied neighbours across the population (the segregation index).
        self.collect("segregation", lambda m: m.mean_same_kind_fraction())
        self.collect("unhappy", lambda m: m.count_unhappy())

    # -- model-owned observation (authority root; not exposed to agents) -------------------------
    def mean_same_kind_fraction(self) -> float:
        """Mean over agents of (same-kind occupied neighbours / all occupied neighbours).

        Agents with no occupied neighbours are omitted from the mean (their fraction is undefined),
        matching the ``happy()`` isolation convention."""
        fracs = []
        for agent in self.agents:
            cell = self.grid.position_of(agent)
            same = total = 0
            for nb_cell in self.grid.neighbourhood(cell, radius=1, moore=True):
                occ = self.grid.occupant(nb_cell)
                if occ is not None:
                    total += 1
                    if occ.kind == agent.kind:
                        same += 1
            if total:
                fracs.append(same / total)
        return sum(fracs) / len(fracs) if fracs else 0.0

    def count_unhappy(self) -> int:
        return sum(1 for a in self.agents if not a.happy())


# --------------------------------------------------------------------------------------------------
# POLA leak ledger (doc 01 §8 style — honest about residuals):
#
#   1. Discipline, not a boundary (INHERITED from the core, doc 01 §2). `NeighbourCensus` seals the
#      `LocaleView` in a private slot, so a SchellingAgent cannot reach neighbour *objects* by name —
#      but `object.__getattribute__(census, "_locale")` (or `gc`) still reaches it. Plain agents are
#      trusted modeler code; the runtime boundary is reserved for the augmented (LLM) tier.
#
#   2. Public `.kind` coupling (NARROW, intentional). The census reads `neighbour.kind`. That single
#      field is the deliberate observation contract; no other neighbour state is touched. This is
#      strictly narrower than the core `LocaleView.neighbours()`, which returns whole agent objects.
#
#   3. Move candidates are *nearby* only (POLA-positive). `empty_cells()` is bounded by the locale's
#      move radius — an agent never enumerates the whole grid, so relocation carries no global-view
#      authority. (A global "any empty cell" move would segregate slightly faster but would hand the
#      agent whole-grid knowledge it must not have.)
# --------------------------------------------------------------------------------------------------
