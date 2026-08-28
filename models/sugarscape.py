"""SUGARSCAPE (Epstein & Axtell 1996, *Growing Artificial Societies*) on baseAgent.

Implements the two classic rules of the "Animation II-2" carrying-capacity model:

  - **Rule G (growback):** every site regrows sugar toward its fixed capacity by a rate
    ``growback`` each tick (the canonical Gα rule; α = 1 here).
  - **Rule M (movement):** each agent looks out to ``vision`` sites in the four principal
    (von Neumann / cardinal) lattice directions, moves to the nearest *unoccupied* visible
    site holding the most sugar (staying put is a candidate), harvests **all** the sugar
    there, then pays its ``metabolism``. An agent whose sugar stock falls below zero dies
    and is removed.

These two rules, with no replacement, reproduce the textbook emergent results: a population
seeded ABOVE the environment's carrying capacity suffers a die-off and then STABILIZES on a
plateau (population non-increasing to a fixed point), and the surviving distribution of
wealth is strongly SKEWED (a Gini coefficient well above zero) — inequality emerging from a
population of agents that differ only in vision/metabolism draws.

POLA (doc 01 §2, §3). The agents are **plain** — no LLM, no augmentation, native/fast. Each
`SugarAgent` reaches the world ONLY through a per-agent **`SugarView`** capability, minted by
the model and scoped to that agent's own position + vision, exactly as `LocaleView` scopes the
core grid. The agent never holds the `SugarField` (the per-cell value grid) nor the `Model`:

  - it may *see* sugar + occupancy at the sites within its own vision, and
  - it may *move + harvest* from its own position,

and nothing else. The whole `SugarField` — every other cell, every capacity, the growback —
stays with the model. Honest ceiling (doc 01 §2, §8): in Python this POLA is discipline +
trust, not a runtime boundary — a hostile plain agent could still reach past the view via
reflection. Plain agents are trusted modeler code by design; the runtime boundary is reserved
for the augmented (LLM) tier, which this model deliberately does not use.

Only the public frozen core (`baseagent`) is imported; the `SugarField` and its scoped
`SugarView` capability live HERE, in the model, so this build never edits `baseagent/`.
"""
from __future__ import annotations

import sys
import pathlib
from typing import Optional

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import Agent, Capability, Endowment, Grid, Model, RandomActivation


# ----------------------------------------------------------------------------------------------
# The environment the MODEL owns (never handed to an agent): a per-cell sugar value grid.
# ----------------------------------------------------------------------------------------------
class SugarField:
    """A grid of sugar values with a fixed per-cell capacity and a growback rule (model-owned).

    This is the resource layer that sits *under* the core `Grid` (which tracks occupancy). It is
    authority over every cell's sugar, so — POLA — it is NEVER endowed to an agent; the model hands
    each agent a `SugarView` scoped to that agent's vision instead.
    """

    def __init__(self, width: int, height: int, growback: int = 1) -> None:
        self.width = width
        self.height = height
        self.growback = growback
        self.capacity: dict[tuple[int, int], int] = {}
        self.sugar: dict[tuple[int, int], int] = {}

    def set_capacity(self, cell: tuple[int, int], cap: int) -> None:
        self.capacity[cell] = cap
        # Sites begin fully grown (at capacity), the classic initial condition.
        self.sugar[cell] = cap

    def sugar_at(self, cell: tuple[int, int]) -> int:
        return self.sugar.get(cell, 0)

    def harvest(self, cell: tuple[int, int]) -> int:
        """Remove and return ALL sugar at a cell (rule M's collection step)."""
        amount = self.sugar.get(cell, 0)
        self.sugar[cell] = 0
        return amount

    def grow(self) -> None:
        """Rule G: every site regrows toward capacity by `growback`, once per tick."""
        gb = self.growback
        for cell, cap in self.capacity.items():
            s = self.sugar[cell]
            if s < cap:
                self.sugar[cell] = min(cap, s + gb)


# ----------------------------------------------------------------------------------------------
# The scoped capability an agent IS endowed with (its entire authority over the world).
# ----------------------------------------------------------------------------------------------
class SugarView(Capability):
    """A capability minted per-agent: see sugar+occupancy within THIS agent's vision, and
    move+harvest from THIS agent's position — and nothing else (POLA, like `LocaleView`).

    Vision is read along the four principal lattice directions (von Neumann / cardinal), out to
    `vision` cells — Sugarscape's rule-M sight pattern. The view can neither query arbitrary cells
    nor touch any other agent's position; it holds references to the model's grid + field but
    exposes only attenuated, self-scoped authority over them.
    """

    __slots__ = ("_grid", "_field", "_agent", "_vision")

    def __init__(self, grid: Grid, field: SugarField, agent: object, vision: int) -> None:
        self._grid = grid
        self._field = field
        self._agent = agent
        self._vision = vision

    # -- wrap helper (public grid attributes only; no private access) --------------------------
    def _wrap(self, x: int, y: int) -> Optional[tuple[int, int]]:
        g = self._grid
        if g.torus:
            return (x % g.width, y % g.height)
        if 0 <= x < g.width and 0 <= y < g.height:
            return (x, y)
        return None

    def here(self) -> tuple[int, int]:
        return self._grid.position_of(self._agent)

    def _visible_axis_cells(self) -> list[tuple[tuple[int, int], int]]:
        """Cells along N/S/E/W out to vision, as (cell, distance) pairs (rule-M sight)."""
        cx, cy = self.here()
        out: list[tuple[tuple[int, int], int]] = []
        for d in range(1, self._vision + 1):
            for dx, dy in ((d, 0), (-d, 0), (0, d), (0, -d)):
                w = self._wrap(cx + dx, cy + dy)
                if w is not None:
                    out.append((w, d))
        return out

    def look(self) -> list[tuple[tuple[int, int], int, int]]:
        """The rule-M candidate set: the agent's own site plus every UNOCCUPIED visible site.

        Returns a list of ``(cell, sugar, distance)``. The own site (distance 0) is always a
        candidate so that "stay put" competes with moving. Occupied visible sites are excluded.
        """
        here = self.here()
        candidates: list[tuple[tuple[int, int], int, int]] = [
            (here, self._field.sugar_at(here), 0)
        ]
        for cell, dist in self._visible_axis_cells():
            if cell != here and self._grid.occupant(cell) is None:
                candidates.append((cell, self._field.sugar_at(cell), dist))
        return candidates

    def move_to(self, cell: tuple[int, int]) -> None:
        self._grid.move(self._agent, cell)

    def harvest(self) -> int:
        """Collect ALL sugar at the agent's current site."""
        return self._field.harvest(self.here())


# ----------------------------------------------------------------------------------------------
# The plain agent (no LLM): state + rule-M step, acting only through its SugarView.
# ----------------------------------------------------------------------------------------------
class SugarAgent(Agent):
    """A plain Sugarscape agent: vision, metabolism, and a sugar stock. Rule M each step.

    It reaches the world only via its ``sugar`` capability (a `SugarView`). No model back-reference,
    no `SugarField`, no LLM. Death (sugar < 0) is signalled by clearing ``alive``; the model reaps.
    """

    __slots__ = ("vision", "metabolism", "sugar", "alive")

    def __init__(self, aid: object, vision: int, metabolism: int, sugar: int,
                 endowment: Endowment) -> None:
        super().__init__(aid=aid, endowment=endowment)
        self.vision = vision
        self.metabolism = metabolism
        self.sugar = sugar
        self.alive = True

    def step(self) -> None:
        if not self.alive:
            return
        view = self.cap("sugar")

        # Rule M (Epstein & Axtell): pick the most sugar, the nearest among those, and — critically
        # — a RANDOM choice among the remaining ties. A deterministic coordinate tie-break instead
        # biases every ambiguous move one fixed way: on the concentric equal-sugar rings around each
        # peak many candidates tie, so agents drift toward one corner. Random ties keep the
        # population symmetric around the peaks (still reproducible: the RNG is the agent's seeded
        # substream).
        candidates = view.look()
        max_sugar = max(sugar for _, sugar, _ in candidates)
        min_dist = min(dist for _, sugar, dist in candidates if sugar == max_sugar)
        winners = [cell for cell, sugar, dist in candidates if sugar == max_sugar and dist == min_dist]
        best_cell = winners[0] if len(winners) == 1 else self.cap("rng").choice(winners)

        if best_cell != view.here():
            view.move_to(best_cell)

        # Harvest all sugar at the destination, then pay metabolism.
        self.sugar += view.harvest()
        self.sugar -= self.metabolism
        if self.sugar < 0:
            self.alive = False  # starved — the model removes it at end of tick


# ----------------------------------------------------------------------------------------------
# The model: builds the sugar landscape, endows each agent with its scoped view, runs G + M.
# ----------------------------------------------------------------------------------------------
class SugarscapeModel(Model):
    """Owns the `Grid` (occupancy) + `SugarField` (sugar), endows agents, and drives G then M.

    Default parameters follow the classic carrying-capacity setup: a 50x50 torus, a two-peak sugar
    landscape (max capacity 4), agents with vision U[1,6], metabolism U[1,4], initial sugar U[5,25],
    seeded ABOVE carrying capacity so the population dies off to a plateau.
    """

    # Two sugar "mountains" and concentric capacity rings (Euclidean distance -> capacity).
    _RINGS = ((6, 4), (12, 3), (18, 2), (24, 1))

    def __init__(self, n: int = 400, width: int = 50, height: int = 50, growback: int = 1,
                 vision_max: int = 6, metabolism_max: int = 4,
                 sugar_min: int = 5, sugar_max: int = 25, seed: int = 0) -> None:
        super().__init__(seed=seed, scheduler=RandomActivation())
        self.grid = Grid(width, height, torus=True)
        self.field = SugarField(width, height, growback=growback)
        self._build_landscape(width, height)

        cells = [(x, y) for x in range(width) for y in range(height)]
        self.rng.shuffle(cells)
        if n > len(cells):
            raise ValueError("more agents than cells")
        for i in range(n):
            vision = self.rng.randint(1, vision_max)
            metabolism = self.rng.randint(1, metabolism_max)
            sugar = self.rng.randint(sugar_min, sugar_max)
            # construct, place (view is bound to position), then endow the scoped view.
            a = SugarAgent(aid=i, vision=vision, metabolism=metabolism, sugar=sugar,
                           endowment=Endowment())
            self.grid.place(a, cells[i])
            a.endowment = Endowment(
                sugar=SugarView(self.grid, self.field, a, vision),
                rng=self.rng_substream(i),  # private stream for the rule-M random tie-break (POLA)
            )
            self.add(a)

        self.collect("population", lambda m: len(m.agents))
        self.collect("total_sugar", lambda m: sum(ag.sugar for ag in m.agents))

    def _build_landscape(self, width: int, height: int) -> None:
        peaks = ((round(0.70 * width), round(0.30 * height)),
                 (round(0.30 * width), round(0.70 * height)))
        for x in range(width):
            for y in range(height):
                cap = 0
                for px, py in peaks:
                    d = ((x - px) ** 2 + (y - py) ** 2) ** 0.5
                    for radius, ring_cap in self._RINGS:
                        if d <= radius:
                            cap = max(cap, ring_cap)
                            break
                self.field.set_capacity((x, y), cap)

    def _reap(self) -> None:
        dead = [a for a in self.agents if not a.alive]
        for a in dead:
            self.grid.remove(a)
        if dead:
            self.agents = [a for a in self.agents if a.alive]

    def step(self) -> None:
        self.field.grow()                          # Rule G
        self.scheduler.step(self.agents, self.rng)  # Rule M (per agent)
        self._reap()                                # remove the starved
        self.ticks += 1
        self._record()


def gini(values: list[float]) -> float:
    """Gini coefficient of a list of non-negative wealth values (0 = equal, ->1 = concentrated)."""
    xs = sorted(v for v in values)
    n = len(xs)
    total = sum(xs)
    if n == 0 or total == 0:
        return 0.0
    cum = 0.0
    for i, x in enumerate(xs, start=1):
        cum += i * x
    # Standard ordered-sample Gini.
    return (2.0 * cum) / (n * total) - (n + 1.0) / n


if __name__ == "__main__":
    m = SugarscapeModel(n=400, seed=42).run(150)
    pop = m.data("population")
    wealth = [a.sugar for a in m.agents]
    print(f"population: start={pop[0]} peak={max(pop)} final={pop[-1]} "
          f"min_after_dieoff={min(pop)}")
    print(f"carrying capacity (final plateau) ~= {pop[-1]}")
    print(f"final Gini (surviving wealth) = {gini(wealth):.3f}")
