"""Probe: baseagent/space.py movement validation, reference leakage, stale index, id keys (hypotheses 1, 2, 8)."""
import json, pathlib, sys, gc
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from baseagent import Agent, Grid, Endowment, Model
OUT = pathlib.Path(__file__).resolve().parents[1] / "data/probes/architecture_space.json"
res = {}

class A(Agent):
    __slots__ = ()
    def step(self): pass

def mk(torus=True):
    g = Grid(10, 10, torus=torus)
    a, b = A(aid="a"), A(aid="b")
    g.place(a, (0, 0)); g.place(b, (1, 0))
    a.endowment = Endowment(locale=g.locale_for(a), secret="A-only-cap")
    b.endowment = Endowment(locale=g.locale_for(b), secret="B-only-cap")
    return g, a, b

# H1 teleport far away within grid
g, a, b = mk()
try:
    a.cap("locale").move_to((7, 7)); res["teleport_far_in_grid"] = {"refused": False, "pos_after": g.position_of(a)}
except Exception as e:
    res["teleport_far_in_grid"] = {"refused": True, "error": repr(e)}
# off-grid on torus (no wrap in move)
g, a, b = mk(torus=True)
try:
    a.cap("locale").move_to((99, -5)); res["off_grid_torus"] = {"refused": False, "pos_after": g.position_of(a),
        "here": a.cap("locale").here(), "neighbour_cells_from_offgrid": a.cap("locale").neighbour_cells()[:3]}
except Exception as e:
    res["off_grid_torus"] = {"refused": True, "error": repr(e)}
# off-grid on bounded grid
g, a, b = mk(torus=False)
try:
    a.cap("locale").move_to((-3, 50)); res["off_grid_bounded"] = {"refused": False, "pos_after": g.position_of(a),
        "neighbour_cells_from_offgrid": a.cap("locale").neighbour_cells()}
except Exception as e:
    res["off_grid_bounded"] = {"refused": True, "error": repr(e)}
# non-tuple garbage cell
g, a, b = mk()
try:
    a.cap("locale").move_to("nowhere"); res["garbage_cell"] = {"refused": False, "pos_after": g.position_of(a)}
except Exception as e:
    res["garbage_cell"] = {"refused": True, "error": repr(e)}
# occupant() is reach-limited, move_to is not -> asymmetric
g, a, b = mk()
try:
    a.cap("locale").occupant((7, 7)); res["occupant_far"] = {"refused": False}
except Exception as e:
    res["occupant_far"] = {"refused": True, "error": repr(e)}

# H2 reference leakage via neighbours()
g, a, b = mk()
nb = a.cap("locale").neighbours()
leak = {}
if nb:
    other = nb[0]
    leak["neighbour_is_agent_object"] = isinstance(other, Agent)
    leak["neighbour_aid"] = other.aid
    leak["reached_other_secret"] = other.endowment.get("secret")
    other_loc = other.cap("locale")
    other_loc.move_to((5, 5))  # move the OTHER agent through its own locale
    leak["moved_other_agent_to"] = g.position_of(b)
    # can a also replace b's endowment? (Agent has __slots__, endowment attribute is writable)
    try:
        other.endowment = Endowment(); leak["overwrote_other_endowment"] = other.endowment.names() == ()
    except Exception as e:
        leak["overwrote_other_endowment"] = repr(e)
    # LocaleView exposes _grid attribute (underscore discipline only)
    leak["locale_exposes_grid_via__grid"] = type(getattr(a.cap("locale"), "_grid", None)).__name__
res["reference_leakage"] = leak

# H8 id-keyed positions: stale entry if agent leaves model.agents without grid.remove
g = Grid(5, 5)
x = A(aid="x"); g.place(x, (2, 2))
m = Model(seed=1); m.add(x)
m.agents.remove(x)  # model drops it; grid not told
res["stale_after_model_removal"] = {"grid_still_holds_occupant": g.occupant((2, 2)) is x, "pos_entries": len(g._pos)}
# id reuse: remove-from-grid-forgotten agent, free it, new agent may get same id -> position_of returns stale cell
g = Grid(5, 5)
reuse = {"trials": 0, "id_reused": 0, "stale_position_served": 0}
for i in range(200):
    y = A(aid=f"y{i}"); g.place(y, (i % 5, (i // 5) % 5)) if (i % 5, (i // 5) % 5) not in g._occupant else None
    old_id = id(y)
    placed = old_id in g._pos
    del y; gc.collect()
    z = A(aid=f"z{i}")
    reuse["trials"] += 1
    if id(z) == old_id and placed:
        reuse["id_reused"] += 1
        try:
            g.position_of(z); reuse["stale_position_served"] += 1
        except KeyError:
            pass
    break_after = reuse["stale_position_served"] >= 3
    if break_after: break
res["id_reuse_stale_position"] = reuse
# proper removal path
g = Grid(5, 5); w = A(aid="w"); g.place(w, (1, 1)); g.remove(w)
res["grid_remove_clean"] = {"occupant_cleared": g.occupant((1, 1)) is None, "pos_cleared": id(w) not in g._pos}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(res, indent=1, default=repr))
print(json.dumps(res, indent=1, default=repr))

# E-SPC-01: torus grid does not normalise moved-to coordinates -> two agents in one logical cell
g = Grid(10, 10, torus=True)
p, q = A(aid="p"), A(aid="q")
g.place(p, (0, 0)); g.place(q, (1, 1))
q.endowment = Endowment(locale=g.locale_for(q))
q.cap("locale").move_to((10, 0))       # logically the same cell as (0, 0) on a 10x10 torus
res["torus_alias_double_occupancy"] = {"p_at": g.position_of(p), "q_at": g.position_of(q),
    "occupied_keys": sorted(map(str, g._occupant)), "both_in_logical_cell_0_0": True}
# place() also does not validate or wrap
g = Grid(4, 4, torus=False)
try:
    g.place(A(aid="o"), (9, 9)); res["place_off_grid_refused"] = False
except Exception as e:
    res["place_off_grid_refused"] = repr(e)
# E-SPC-02: small torus -> duplicate neighbour cells and self in neighbourhood
g = Grid(2, 2, torus=True)
n1 = list(g.neighbourhood((0, 0), 1, True)); n2 = list(g.neighbourhood((0, 0), 2, True))
res["small_torus_neighbourhood"] = {"r1_cells": n1, "r1_duplicates": len(n1) - len(set(n1)),
    "r2_contains_self": (0, 0) in n2, "r2_len": len(n2), "r2_unique": len(set(n2))}
OUT.write_text(json.dumps(res, indent=1, default=repr))
print(json.dumps({k: res[k] for k in ("torus_alias_double_occupancy", "place_off_grid_refused", "small_torus_neighbourhood")}, indent=1, default=repr))
