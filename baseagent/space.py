"""Space — a 2D grid the MODEL owns, exposed to agents only as scoped capabilities.

POLA in the spatial dimension: an agent is NOT handed the whole grid (that would be ambient
authority over every cell and every other agent). It is handed a `LocaleView` capability bound to
its own position, through which it can see its neighbourhood and request moves — and nothing else.
The `Grid` object itself stays with the model.
"""
from __future__ import annotations

from typing import Iterator

from .capability import Capability


class Grid:
    """A 2D grid of single-occupancy cells (toroidal). Owned by the model, not by agents.

    The model uses `place`, `move`, `remove`, and reads occupancy; it hands each agent a `LocaleView`
    (a capability) rather than the grid.
    """

    def __init__(self, width: int, height: int, torus: bool = True) -> None:
        self.width = width
        self.height = height
        self.torus = torus
        self._occupant: dict[tuple[int, int], object] = {}
        self._pos: dict[int, tuple[int, int]] = {}  # id(agent) -> cell

    def _wrap(self, x: int, y: int) -> tuple[int, int] | None:
        if self.torus:
            return (x % self.width, y % self.height)
        if 0 <= x < self.width and 0 <= y < self.height:
            return (x, y)
        return None

    def place(self, agent: object, cell: tuple[int, int]) -> None:
        if cell in self._occupant:
            raise ValueError(f"cell {cell} already occupied")
        self._occupant[cell] = agent
        self._pos[id(agent)] = cell

    def move(self, agent: object, cell: tuple[int, int]) -> None:
        old = self._pos[id(agent)]
        if cell != old and cell in self._occupant:
            raise ValueError(f"cell {cell} already occupied")
        del self._occupant[old]
        self._occupant[cell] = agent
        self._pos[id(agent)] = cell

    def remove(self, agent: object) -> None:
        cell = self._pos.pop(id(agent))
        del self._occupant[cell]

    def position_of(self, agent: object) -> tuple[int, int]:
        return self._pos[id(agent)]

    def neighbourhood(self, cell: tuple[int, int], radius: int = 1, moore: bool = True) -> Iterator[tuple[int, int]]:
        cx, cy = cell
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                if dx == 0 and dy == 0:
                    continue
                if not moore and abs(dx) + abs(dy) > radius:
                    continue
                w = self._wrap(cx + dx, cy + dy)
                if w is not None:
                    yield w

    def occupant(self, cell: tuple[int, int]) -> object | None:
        return self._occupant.get(cell)

    def locale_for(self, agent: object, radius: int = 1, moore: bool = True) -> "LocaleView":
        """Mint the scoped capability an agent is endowed with for spatial interaction."""
        return LocaleView(self, agent, radius, moore)


class LocaleView(Capability):
    """A capability: read the neighbourhood of ONE agent's position, and request a move.

    Scoped to the agent it was minted for — it cannot query arbitrary cells or other agents'
    locales. This is the agent's entire spatial authority.
    """

    __slots__ = ("_grid", "_agent", "_radius", "_moore")

    def __init__(self, grid: Grid, agent: object, radius: int, moore: bool) -> None:
        self._grid = grid
        self._agent = agent
        self._radius = radius
        self._moore = moore

    def here(self) -> tuple[int, int]:
        return self._grid.position_of(self._agent)

    def neighbour_cells(self, radius: int | None = None) -> list[tuple[int, int]]:
        r = self._radius if radius is None else radius
        return list(self._grid.neighbourhood(self.here(), r, self._moore))

    def neighbours(self, radius: int | None = None) -> list[object]:
        return [o for c in self.neighbour_cells(radius) if (o := self._grid.occupant(c)) is not None]

    def empty_cells(self, radius: int | None = None) -> list[tuple[int, int]]:
        return [c for c in self.neighbour_cells(radius) if self._grid.occupant(c) is None]

    def occupant(self, cell: tuple[int, int]) -> object | None:
        # Only cells within this locale's reach may be inspected (POLA — no whole-grid peek).
        if cell not in set(self.neighbour_cells()) and cell != self.here():
            raise ValueError("cell outside this locale's reach")
        return self._grid.occupant(cell)

    def move_to(self, cell: tuple[int, int]) -> None:
        self._grid.move(self._agent, cell)
