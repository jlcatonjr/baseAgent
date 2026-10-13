"""E-SCH-01 / E-SCH-04 probe (Sugarscape GA tier): `_reproduce` iterates the population in LIST order
(sugarscape.py:894), not a shuffled order, so when two eligible parents compete for the same empty birth cell
the one earlier in the list (older / lower aid) always wins. Count eligible parents that had an empty
von-Neumann cell when the reproduction phase began but were blocked by an earlier parent's child, by the
parent's position in the list (quartiles)."""
from __future__ import annotations

import _model_audit_common as C  # noqa: E402
from models.sugarscape import SugarscapeModel

_orig = SugarscapeModel._reproduce
STATS = {"eligible_with_room": [0, 0, 0, 0], "blocked_by_earlier_birth": [0, 0, 0, 0]}


def wrapped(self):
    agents = list(self.agents)
    n = len(agents)
    had_room = {}
    for i, p in enumerate(agents):
        if p.can_reproduce():
            here = self.grid.position_of(p)
            if any(self.grid.occupant(c) is None for c in self.grid.neighbourhood(here, radius=1, moore=False)):
                had_room[id(p)] = (4 * i) // max(1, n)
    before = {id(p): p.n_children for p in agents}
    _orig(self)
    for p in agents:
        q = had_room.get(id(p))
        if q is None:
            continue
        STATS["eligible_with_room"][q] += 1
        if p.n_children == before[id(p)]:
            STATS["blocked_by_earlier_birth"][q] += 1


SugarscapeModel._reproduce = wrapped
for s in range(3):
    SugarscapeModel(n=300, seed=s, exchange=True, reproduction=True, breeds="basic").run(60)
SugarscapeModel._reproduce = _orig

rate = [b / e if e else None for b, e in zip(STATS["blocked_by_earlier_birth"], STATS["eligible_with_room"])]
C.write("sugarscape_birth_order", {
    "target": "model-sugarscape", "errors": ["E-SCH-01", "E-SCH-04"],
    "config": {"seeds": [0, 1, 2], "ticks": 60, "kwargs": "n=300, exchange, reproduction, breeds=basic"},
    "by_list_position_quartile": STATS, "blocked_rate_by_quartile": rate,
})
