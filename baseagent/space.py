"""Space — a 2D grid the MODEL owns, exposed to agents only as scoped capabilities.

POLA in the spatial dimension: an agent is NOT handed the whole grid (that would be ambient
authority over every cell and every other agent). It is handed a `LocaleView` capability bound to
its own position, through which it can see its neighbourhood and request moves — and nothing else.
The `Grid` object itself stays with the model.

Since 1.1 the view's reach is fixed when it is minted (ABM audit KF-01): perception up to `radius`, movement to an empty
cell within `move_radius` (default: `radius`), and every cell the grid stores is validated (wrapped on a torus, refused
off a bounded grid). Before 1.1 a radius override reached the whole grid and `move_to` went anywhere.
"""
from __future__ import annotations

import operator
from typing import Iterator

from .capability import Capability


class Grid:
    """A 2D grid of single-occupancy cells, toroidal (default) or bounded. Owned by the model, not by agents.

    The model uses `place`, `move`, `remove`, and reads occupancy; it hands each agent a `LocaleView`
    (a capability) rather than the grid.
    """

    def __init__(self, width: int, height: int, torus: bool = True) -> None:
        self.width = width
        self.height = height
        self.torus = torus
        self._occupant: dict[tuple[int, int], object] = {}
        self._pos: dict[int, tuple[int, int]] = {}  # id(agent) -> cell

    def cell(self, cell) -> tuple[int, int]:
        """`cell` as a stored coordinate: two integers (anything `operator.index` accepts), wrapped on a torus.

        Raises `ValueError` for a malformed cell, or one off a bounded grid."""
        if type(cell) is tuple and len(cell) == 2:                    # fast path: already a stored coordinate
            x, y = cell
            if type(x) is int and type(y) is int and 0 <= x < self.width and 0 <= y < self.height:
                return cell
        try:
            x, y = cell
            x, y = operator.index(x), operator.index(y)
        except (TypeError, ValueError):
            raise ValueError(f"not a cell: {cell!r} (expected two integers)") from None
        w = self._wrap(x, y)
        if w is None:
            raise ValueError(f"cell {cell!r} is off the {self.width}x{self.height} grid")
        return w

    def _wrap(self, x: int, y: int) -> tuple[int, int] | None:
        if self.torus:
            return (x % self.width, y % self.height)
        if 0 <= x < self.width and 0 <= y < self.height:
            return (x, y)
        return None

    def place(self, agent: object, cell: tuple[int, int]) -> None:
        cell = self.cell(cell)
        if cell in self._occupant:
            raise ValueError(f"cell {cell} already occupied")
        self._occupant[cell] = agent
        self._pos[id(agent)] = cell

    def move(self, agent: object, cell: tuple[int, int]) -> None:
        cell = self.cell(cell)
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
        """The agent at `cell`, or None. Cells are looked up as stored: wrapped, in-range coordinates (every cell the
        grid hands out is one; normalize any other with `cell`)."""
        return self._occupant.get(cell)

    def offset(self, a: tuple[int, int], b: tuple[int, int]) -> tuple[int, int]:
        """The per-axis distance (|dx|, |dy|) between stored cells `a` and `b`, the short way round on a torus."""
        dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
        if self.torus:
            dx, dy = min(dx, self.width - dx), min(dy, self.height - dy)
        return dx, dy

    def within(self, a: tuple[int, int], b: tuple[int, int], radius: int, moore: bool = True) -> bool:
        """Whether stored cell `b` lies in `neighbourhood(a, radius, moore)` (or is `a`): Chebyshev distance for Moore,
        Manhattan for von Neumann, wrapped on a torus. O(1); equals the membership test."""
        dx, dy = self.offset(a, b)
        return (max(dx, dy) if moore else dx + dy) <= radius

    def locale_for(self, agent: object, radius: int = 1, moore: bool = True, *,
                   move_radius: int | None = None) -> "LocaleView":
        """Mint the scoped capability an agent is endowed with for spatial interaction.

        `radius` bounds what the agent perceives; `move_radius` (default `radius`; 0 = perceive but never move)
        bounds where it may move. Both are fixed here: the agent cannot widen them."""
        return LocaleView(self, agent, radius, moore, move_radius)


class LocaleView(Capability):
    """A capability: read the neighbourhood of ONE agent's position, and request a move.

    Scoped to the agent it was minted for, with its reach fixed at mint (since 1.1):
      * perception (`neighbour_cells`, `neighbours`, `occupant`) up to `radius`;
      * move options (`empty_cells`) up to `max(radius, move_radius)`: they disclose which cells are EMPTY that far,
        not who occupies the others;
      * `move_to` only to the current cell or an empty cell within `move_radius` (wrapped on a torus).
    Anything beyond raises `ValueError`. This is the agent's entire spatial authority.

    Not bounded here: `neighbours()` returns the neighbouring agent OBJECTS, through which a holder can reach their
    public attributes, including their endowments. Grant a narrower, model-defined view (a census of counts) when
    that matters. In Python all of this is discipline, not a runtime boundary (see `capability.py`).
    """

    __slots__ = ("_grid", "_agent", "_radius", "_moore", "_move_radius")

    def __init__(self, grid: Grid, agent: object, radius: int, moore: bool, move_radius: int | None = None) -> None:
        radius = operator.index(radius)
        move_radius = radius if move_radius is None else operator.index(move_radius)
        if radius < 0 or move_radius < 0:
            raise ValueError("radius and move_radius must be non-negative")
        self._grid = grid
        self._agent = agent
        self._radius = radius
        self._moore = moore
        self._move_radius = move_radius

    def here(self) -> tuple[int, int]:
        return self._grid.position_of(self._agent)

    @property
    def radius(self) -> int:
        """The perception radius fixed at mint."""
        return self._radius

    @property
    def move_radius(self) -> int:
        """The move radius fixed at mint."""
        return self._move_radius

    def _bounded(self, radius: int, limit: int, what: str) -> int:
        r = operator.index(radius)
        if r < 0 or r > limit:
            raise ValueError(f"{what} radius {r} is outside this view's reach (0..{limit}, fixed at mint)")
        return r

    def neighbour_cells(self, radius: int | None = None) -> list[tuple[int, int]]:
        """The cells around this agent, out to `radius` (default and maximum: the perception radius)."""
        r = self._radius if radius is None else self._bounded(radius, self._radius, "perception")
        return list(self._grid.neighbourhood(self.here(), r, self._moore))

    def neighbours(self, radius: int | None = None) -> list[object]:
        return [o for c in self.neighbour_cells(radius) if (o := self._grid.occupant(c)) is not None]

    def empty_cells(self, radius: int | None = None) -> list[tuple[int, int]]:
        """Empty cells out to `radius` (default: the perception radius; maximum: max(radius, move_radius)), in the
        neighbourhood's order. On a small torus a cell can appear more than once (the neighbourhood wraps)."""
        r = self._radius if radius is None else self._bounded(radius, max(self._radius, self._move_radius),
                                                              "move-option")
        return [c for c in self._grid.neighbourhood(self.here(), r, self._moore) if self._grid.occupant(c) is None]

    def occupant(self, cell: tuple[int, int]) -> object | None:
        # Only cells within this locale's reach may be inspected (POLA — no whole-grid peek).
        if cell not in set(self.neighbour_cells()) and cell != self.here():
            raise ValueError("cell outside this locale's reach")
        return self._grid.occupant(cell)

    def move_to(self, cell: tuple[int, int]) -> None:
        """Move to `cell`: the current cell (no move) or an empty cell within the move radius. Raises `ValueError`
        for anything else (too far, off a bounded grid, malformed, occupied)."""
        here = self.here()
        if cell == here:                                                   # staying put
            return
        target = self._grid.cell(cell)
        if target == here:
            return
        if not self._grid.within(here, target, self._move_radius, self._moore):
            raise ValueError(f"cell {cell!r} is outside this view's move radius {self._move_radius}")
        self._grid.move(self._agent, target)
