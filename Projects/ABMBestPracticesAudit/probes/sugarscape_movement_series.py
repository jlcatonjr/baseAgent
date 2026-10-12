"""E-SPC-03 / E-OUT-05 / E-SPC-01 probe (Sugarscape).

* `SugarView.move_to` / `ResourceView.move_to` with an off-grid cell, a cell beyond the agent's vision, a
  diagonal (off-axis) cell, and an occupied cell: is each refused?
* rule-path moves: every executed move lies on a cardinal axis within `vision` (torus-aware) — counted.
* series length vs ticks across repeated `run()` calls, and the S10 controller's capital delta read from it.
* the split landscape: is it bounded (torus off) as documented, and do bounded-grid agents ever leave it?
"""
from __future__ import annotations

import _model_audit_common as C  # noqa: E402
import models.sugarscape_agents as SA
from models.sugarscape import SugarscapeModel


def attempt(label, target_fn, **kw):
    m = SugarscapeModel(n=20, width=20, height=20, seed=3, **kw)
    a = m.agents[0]
    view = a.cap("resource" if kw.get("exchange") else "sugar")
    here = view.here()
    target = target_fn(m, a, here)
    try:
        view.move_to(target)
        raised = None
    except Exception as e:  # noqa: BLE001
        raised = f"{type(e).__name__}: {e}"
    pos = m.grid.position_of(a)
    try:
        h = view.harvest() if not kw.get("exchange") else view.harvest_both()
    except Exception as e:  # noqa: BLE001
        h = f"{type(e).__name__}"
    return {"case": label, "vision": a.vision, "from": here, "target": target, "raised": raised,
            "pos_after": pos, "in_bounds": 0 <= pos[0] < 20 and 0 <= pos[1] < 20, "harvest_after": h}


def free_cell(m, pred):
    for x in range(20):
        for y in range(20):
            if m.grid.occupant((x, y)) is None and pred((x, y)):
                return (x, y)


cases = []
for kw in ({}, {"exchange": True}):
    cases.append(attempt("off_grid_(999,999)", lambda m, a, h: (999, 999), **kw))
    cases.append(attempt("beyond_vision_on_axis",
                         lambda m, a, h: free_cell(m, lambda c: c[1] == h[1] and
                                                   min(abs(c[0] - h[0]), 20 - abs(c[0] - h[0])) > a.vision), **kw))
    cases.append(attempt("diagonal_off_axis",
                         lambda m, a, h: free_cell(m, lambda c: c[0] != h[0] and c[1] != h[1]), **kw))
    cases.append(attempt("occupied", lambda m, a, h: m.grid.position_of(m.agents[1]), **kw))

# rule-path move legality
viol = {"moves": 0, "off_axis_or_beyond_vision": 0}
_orig = SA.SugarView.move_to


def checked(self, cell):
    here = self.here()
    g = self._grid
    dx = min(abs(cell[0] - here[0]), g.width - abs(cell[0] - here[0])) if g.torus else abs(cell[0] - here[0])
    dy = min(abs(cell[1] - here[1]), g.height - abs(cell[1] - here[1])) if g.torus else abs(cell[1] - here[1])
    viol["moves"] += 1
    if (dx and dy) or max(dx, dy) > self._vision:
        viol["off_axis_or_beyond_vision"] += 1
    return _orig(self, cell)


SA.SugarView.move_to = checked
for s in range(3):
    SugarscapeModel(n=400, seed=s).run(100)
    SugarscapeModel(n=300, seed=s, exchange=True, reproduction=True, breeds="evolve").run(40)
SA.SugarView.move_to = _orig

# series length
m = SugarscapeModel(n=100, width=30, height=30, seed=1)
m.run(10)
first = len(m.data("population"))
m.run(5)
series = {"ticks": m.ticks, "len_population": len(m.data("population")), "len_after_run10": first,
          "expected_ticks_plus_1": m.ticks + 1}

# split landscape boundary
ms = SugarscapeModel(n=200, seed=2, exchange=True, landscape="split").run(40)
peaks = SugarscapeModel(n=10, seed=2)
split = {"split_torus": ms.grid.torus, "peaks_torus": peaks.grid.torus,
         "all_in_bounds_after_40": all(0 <= ms.grid.position_of(a)[0] < 50 and 0 <= ms.grid.position_of(a)[1] < 50
                                       for a in ms.agents)}

C.write("sugarscape_movement_series", {
    "target": "model-sugarscape", "errors": ["E-SPC-03", "E-OUT-05", "E-SPC-01"],
    "direct_move_attempts": cases, "rule_path_move_check": viol, "series_length": series,
    "landscape_boundary": split,
})
