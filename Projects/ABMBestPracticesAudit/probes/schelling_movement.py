"""E-SPC-03 / E-SPC-04 probe (Schelling): does `NeighbourCensus.move_to` refuse an off-grid, a far (beyond
move_radius) or an occupied cell? After a normal run, do occupancy and positions agree?"""
from __future__ import annotations

import _model_audit_common as C  # noqa: E402
from models.schelling import SchellingModel


def attempt(target_fn):
    m = SchellingModel(width=10, height=10, seed=1)
    a = m.agents[0]
    census = a.cap("census")
    here = m.grid.position_of(a)
    target = target_fn(m, a, here)
    try:
        census.move_to(target)
        raised = None
    except Exception as e:  # noqa: BLE001
        raised = f"{type(e).__name__}: {e}"
    pos = m.grid.position_of(a)
    in_bounds = 0 <= pos[0] < m.grid.width and 0 <= pos[1] < m.grid.height
    off_grid_keys = [c for c in m.grid._occupant if not (0 <= c[0] < 10 and 0 <= c[1] < 10)]
    # does the agent still count neighbours at its (possibly bogus) new cell?
    try:
        counts = census.same_other_counts()
    except Exception as e:  # noqa: BLE001
        counts = f"{type(e).__name__}"
    return {"from": here, "target": target, "raised": raised, "pos_after": pos, "in_bounds_after": in_bounds,
            "off_grid_occupancy_keys": off_grid_keys, "census_counts_after": counts}


def far_empty(m, a, here):
    best = None
    for x in range(10):
        for y in range(10):
            if m.grid.occupant((x, y)) is None:
                d = min(abs(x - here[0]), 10 - abs(x - here[0])) + min(abs(y - here[1]), 10 - abs(y - here[1]))
                if best is None or d > best[0]:
                    best = (d, (x, y))
    return best[1]


def occupied(m, a, here):
    return next(m.grid.position_of(b) for b in m.agents[1:])


cases = {
    "off_grid_999_999": attempt(lambda m, a, h: (999, 999)),
    "negative_cell": attempt(lambda m, a, h: (-3, -3)),
    "far_empty_in_bounds_beyond_move_radius_on_10x10_(move_radius=6)": attempt(far_empty),
    "occupied_cell": attempt(occupied),
}


def invariants(m):
    pos = [m.grid.position_of(a) for a in m.agents]
    return {
        "n_agents": len(m.agents), "n_occupied": len(m.grid._occupant), "n_pos_entries": len(m.grid._pos),
        "positions_unique": len(set(pos)) == len(pos),
        "all_in_bounds": all(0 <= x < m.grid.width and 0 <= y < m.grid.height for x, y in pos),
        "occupant_matches_agent": all(m.grid.occupant(p) is a for p, a in zip(pos, m.agents)),
    }


after_runs = {}
for s in range(5):
    m = SchellingModel(seed=s).run(40)
    after_runs[s] = invariants(m)

# Normal-path moves: are all actual moves within move_radius of the origin (Chebyshev on the torus)?
viol = 0
moves = 0
m = SchellingModel(seed=11)
orig = type(m.agents[0].cap("census")).move_to


def checked(self, cell):
    global viol, moves
    here = self._locale.here()
    W, H = self._locale._grid.width, self._locale._grid.height
    dx = min(abs(cell[0] - here[0]), W - abs(cell[0] - here[0]))
    dy = min(abs(cell[1] - here[1]), H - abs(cell[1] - here[1]))
    moves += 1
    if max(dx, dy) > self._move_radius:
        viol += 1
    return orig(self, cell)


type(m.agents[0].cap("census")).move_to = checked
m.run(40)
type(m.agents[0].cap("census")).move_to = orig

C.write("schelling_movement", {
    "target": "model-schelling", "errors": ["E-SPC-03", "E-SPC-04"],
    "direct_move_attempts": cases, "invariants_after_40_ticks_seeds_0_4": after_runs,
    "rule_path_moves": moves, "rule_path_moves_beyond_move_radius": viol,
})
