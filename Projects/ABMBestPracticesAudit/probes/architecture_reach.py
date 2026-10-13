"""Probe: LocaleView radius override (information set, E-AGT-01) and identity collisions (E-AGT-04)."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from baseagent import Agent, Grid, Endowment, Model
from augment.manager import CapabilityManager
OUT = pathlib.Path(__file__).resolve().parents[1] / "data/probes/architecture_reach.json"
res = {}
class A(Agent):
    __slots__ = ()
    def step(self): pass
g = Grid(20, 20, torus=False)
agents = [A(aid=i) for i in range(6)]
cells = [(0, 0), (19, 19), (10, 10), (5, 15), (15, 5), (2, 18)]
for a, c in zip(agents, cells): g.place(a, c)
loc = g.locale_for(agents[0], radius=1)
res["radius_override"] = {"minted_radius": 1, "neighbours_default": len(loc.neighbours()),
    "neighbours_radius_100": len(loc.neighbours(radius=100)),
    "empty_cells_radius_100": len(loc.empty_cells(radius=100)),
    "occupant_far_still_refused": None}
try:
    loc.occupant((19, 19)); res["radius_override"]["occupant_far_still_refused"] = False
except ValueError:
    res["radius_override"]["occupant_far_still_refused"] = True
# duplicate aid: Model.add does not check; manager keys by agent_id
m = Model(seed=0); m.add(A(aid=7)); m.add(A(aid=7))
res["model_add_accepts_duplicate_aid"] = [a.aid for a in m.agents]
class E:
    def answer(self, p, *, sampling=None): return "1"
mgr = CapabilityManager(E())
h1 = mgr.grant(7, budget=5); h2 = mgr.grant(7, budget=1)
h1.ask("x")
res["manager_duplicate_aid"] = {"remaining_after_one_call_on_first_handle": mgr.remaining_budget(7),
    "note": "second grant to the same agent_id overwrote the first handle's budget; both handles share one ledger"}
mgr.revoke(7)
res["manager_duplicate_aid"]["revoking_one_revokes_both"] = (not h1.ask("x").is_ok) and (not h2.ask("x").is_ok)
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
