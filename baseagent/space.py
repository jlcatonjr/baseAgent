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

import inspect
import operator
import types
import warnings
from collections import namedtuple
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
        """Put `agent` on `cell` (wrapped on a torus). Raises `ValueError` if the cell is occupied, malformed or off a
        bounded grid."""
        cell = self.cell(cell)
        if cell in self._occupant:
            raise ValueError(f"cell {cell} already occupied")
        self._occupant[cell] = agent
        self._pos[id(agent)] = cell

    def move(self, agent: object, cell: tuple[int, int]) -> None:
        """Move a placed `agent` to `cell` (wrapped on a torus). Raises `ValueError` if another agent occupies it;
        moving to its own cell is allowed."""
        cell = self.cell(cell)
        old = self._pos[id(agent)]
        if cell != old and cell in self._occupant:
            raise ValueError(f"cell {cell} already occupied")
        del self._occupant[old]
        self._occupant[cell] = agent
        self._pos[id(agent)] = cell

    def remove(self, agent: object) -> None:
        """Take a placed `agent` off the grid, freeing its cell."""
        cell = self._pos.pop(id(agent))
        del self._occupant[cell]

    def position_of(self, agent: object) -> tuple[int, int]:
        """The cell a placed `agent` occupies (`KeyError` if it is not on the grid)."""
        return self._pos[id(agent)]

    def neighbourhood(self, cell: tuple[int, int], radius: int = 1, moore: bool = True) -> Iterator[tuple[int, int]]:
        """Yield the cells within `radius` of `cell`, excluding `cell` itself: the Moore square, or with `moore=False`
        the von Neumann diamond (Manhattan distance). Wrapped on a torus; cells off a bounded grid are skipped."""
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
                   move_radius: int | None = None, expose: tuple[str, ...] | None = None) -> "LocaleView":
        """Mint the scoped capability an agent is endowed with for spatial interaction.

        `radius` bounds what the agent perceives; `move_radius` (default `radius`; 0 = perceive but never move)
        bounds where it may move. `expose` names the neighbour attributes `neighbours()` may reveal, as read-only
        `Neighbour` facets (since 1.1); without it `neighbours()` returns agent objects (deprecated; facets become
        the default in 2.0). All three are fixed here: the agent cannot widen them."""
        return LocaleView(self, agent, radius, moore, move_radius, expose=expose)


_SCALAR_TYPES = frozenset({int, float, str, bool, type(None)})
_warned_object_neighbours = False


def _facet_value(value: object, where: str) -> object:
    """`value` if it is immutable plain data (int, float, str, bool, None, or a tuple of these); else TypeError."""
    if type(value) in _SCALAR_TYPES:
        return value
    if type(value) is tuple:
        return tuple(_facet_value(v, where) for v in value)
    raise TypeError(f"{where} is a {type(value).__name__}; a neighbour facet carries only immutable plain data "
                    f"(int, float, str, bool, None, or tuples of these)")


def _warn_object_neighbours() -> None:
    global _warned_object_neighbours
    if not _warned_object_neighbours:
        warnings.warn("LocaleView.neighbours() returns agent objects, through which their capabilities are "
                      "reachable; mint the view with locale_for(..., expose=(...)) to get read-only facets. "
                      "Facets become the default in baseAgent 2.0.", DeprecationWarning, stacklevel=3)
        _warned_object_neighbours = True


def _check_expose(expose) -> tuple[str, ...] | None:
    if expose is None:
        return None
    if isinstance(expose, str) or not all(isinstance(n, str) for n in expose):
        raise TypeError("expose must be a tuple of attribute names, e.g. expose=('kind',)")
    for n in expose:
        if not n.isidentifier() or n.startswith("_"):
            raise ValueError(f"expose: {n!r} is not a public attribute name")
    return tuple(dict.fromkeys(("aid", *expose)))


_FACET_TYPES: dict[tuple[str, ...], type] = {}
_CHECKED: set[tuple[type, tuple[str, ...]]] = set()


def _facet_type(fields: tuple[str, ...]) -> type:
    """The read-only `Neighbour` facet type for these fields (a slotted namedtuple, cached per field set)."""
    t = _FACET_TYPES.get(fields)
    if t is None:
        base = namedtuple("Neighbour", fields)
        t = type("Neighbour", (base,), {
            "__slots__": (), "__module__": __name__,
            "__doc__": "A read-only facet of a neighbouring agent (since 1.1): its `aid` and the attributes the model "
                       "exposed, copied when `neighbours()` was called. It holds no reference to the agent."})
        _FACET_TYPES[fields] = t
    return t


def _check_class(cls: type, fields: tuple[str, ...]) -> None:
    """Refuse properties and other descriptors among `fields` on `cls` (checked once per class and field set)."""
    for name in fields:
        static = inspect.getattr_static(cls, name, None)
        if static is not None and not isinstance(static, types.MemberDescriptorType):
            raise TypeError(f"neighbour attribute {name!r} is a {type(static).__name__} on {cls.__name__}; "
                            f"a facet reads only plain data attributes")
    _CHECKED.add((cls, fields))


def _row_getter(fields: tuple[str, ...]):
    """A function agent -> tuple of `fields` (attrgetter returns a bare value for a single name)."""
    if len(fields) == 1:
        get = operator.attrgetter(fields[0])
        return lambda o: (get(o),)
    return operator.attrgetter(*fields)


def _facets(occupants: list, fields: tuple[str, ...], getter, facet_type: type) -> list:
    """Facets for `occupants` (batched: one class check per class, one type check over all values)."""
    for cls in {type(o) for o in occupants}:
        if (cls, fields) not in _CHECKED:
            _check_class(cls, fields)
    try:
        rows = [getter(o) for o in occupants]
    except AttributeError as e:
        raise AttributeError(f"a neighbour lacks an exposed attribute: {e}") from None
    if not {type(v) for r in rows for v in r} <= _SCALAR_TYPES:
        rows = [tuple(_facet_value(v, "a neighbour attribute") for v in r) for r in rows]
    new = tuple.__new__
    return [new(facet_type, r) for r in rows]


class LocaleView(Capability):
    """A capability: read the neighbourhood of ONE agent's position, and request a move.

    Scoped to the agent it was minted for, with its reach fixed at mint (since 1.1):
      * perception (`neighbour_cells`, `neighbours`, `occupant`) up to `radius`;
      * move options (`empty_cells`) up to `max(radius, move_radius)`: they disclose which cells are EMPTY that far,
        not who occupies the others;
      * `move_to` only to the current cell or an empty cell within `move_radius` (wrapped on a torus).
    Anything beyond raises `ValueError`. This is the agent's entire spatial authority.

    `neighbours()` returns read-only `Neighbour` facets (namedtuples) (`aid` plus the attributes named in `expose`) when the view
    was minted with `expose`. Without it, it returns the neighbouring agent OBJECTS, through which a holder can reach
    their public attributes, including their endowments: deprecated in 1.1 (a `DeprecationWarning`, once per
    process), and refused in an endowment that also holds an augmentation (`Endowment`). Facets become the default in
    2.0. In Python all of this is discipline, not a runtime boundary (see `capability.py`).
    """

    __slots__ = ("_grid", "_agent", "_radius", "_moore", "_move_radius", "_expose", "_facet")

    def __init__(self, grid: Grid, agent: object, radius: int, moore: bool, move_radius: int | None = None, *,
                 expose: tuple[str, ...] | None = None) -> None:
        radius = operator.index(radius)
        move_radius = radius if move_radius is None else operator.index(move_radius)
        if radius < 0 or move_radius < 0:
            raise ValueError("radius and move_radius must be non-negative")
        self._grid = grid
        self._agent = agent
        self._radius = radius
        self._moore = moore
        self._move_radius = move_radius
        self._expose = _check_expose(expose)
        self._facet = None if self._expose is None else (_row_getter(self._expose), _facet_type(self._expose))

    def here(self) -> tuple[int, int]:
        """The cell the view's holder occupies."""
        return self._grid.position_of(self._agent)

    @property
    def radius(self) -> int:
        """The perception radius fixed at mint."""
        return self._radius

    @property
    def move_radius(self) -> int:
        """The move radius fixed at mint."""
        return self._move_radius

    @property
    def expose(self) -> tuple[str, ...] | None:
        """The neighbour attributes `neighbours()` reveals as facets, or None (agent objects; deprecated)."""
        return self._expose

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
        """The neighbours out to `radius`: `Neighbour` facets when minted with `expose`, else agent objects
        (deprecated in 1.1; facets become the default in 2.0)."""
        occupants = [o for c in self.neighbour_cells(radius) if (o := self._grid.occupant(c)) is not None]
        if self._facet is not None:
            return _facets(occupants, self._expose, *self._facet)
        _warn_object_neighbours()
        return occupants

    def tally(self, name: str, radius: int | None = None) -> dict:
        """Counts of the exposed attribute `name` over the neighbours out to `radius`: {value: count}. The census
        pattern (WIT `census`): no neighbour object or facet leaves the view, only counts. `name` must be one the
        view was minted to expose; values must be immutable plain data. Since 1.1."""
        if self._expose is None or name not in self._expose:
            raise ValueError(f"tally({name!r}): this view exposes {self._expose or 'nothing'}; mint it with "
                             f"expose=({name!r},)")
        occupant, expose, counts, seen = self._grid.occupant, self._expose, {}, None
        for c in self.neighbour_cells(radius):
            o = occupant(c)
            if o is None:
                continue
            cls = type(o)
            if cls is not seen:                          # re-check only when the class changes
                if (cls, expose) not in _CHECKED:
                    _check_class(cls, expose)
                seen = cls
            try:
                v = getattr(o, name)
            except AttributeError:
                raise AttributeError(f"neighbour {cls.__name__} has no exposed attribute {name!r}") from None
            if type(v) not in _SCALAR_TYPES:
                v = _facet_value(v, f"neighbour attribute {name!r}")
            counts[v] = counts.get(v, 0) + 1
        return counts

    def empty_cells(self, radius: int | None = None) -> list[tuple[int, int]]:
        """Empty cells out to `radius` (default: the perception radius; maximum: max(radius, move_radius)), in the
        neighbourhood's order. On a small torus a cell can appear more than once (the neighbourhood wraps)."""
        r = self._radius if radius is None else self._bounded(radius, max(self._radius, self._move_radius),
                                                              "move-option")
        return [c for c in self._grid.neighbourhood(self.here(), r, self._moore) if self._grid.occupant(c) is None]

    def occupant(self, cell: tuple[int, int]) -> object | None:
        """The neighbour at `cell` (within perception reach), or None: a `Neighbour` facet when the view was minted with
        `expose`; otherwise the agent object (deprecated, as `neighbours()`)."""
        # Only cells within this locale's reach may be inspected (POLA — no whole-grid peek).
        if cell not in set(self.neighbour_cells()) and cell != self.here():
            raise ValueError("cell outside this locale's reach")
        o = self._grid.occupant(cell)
        if o is None:
            return None
        if self._facet is not None:
            return _facets([o], self._expose, *self._facet)[0]
        _warn_object_neighbours()
        return o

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
