"""Probe: module-level mutable state in the core (E-SWE-04, E-AGT-05): two models in one process vs a fresh
process; shared NO_ENDOWMENT instance; Endowment copy semantics."""
import json, pathlib, sys, subprocess, hashlib
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from baseagent import Agent, Model, Grid, Endowment, RandomActivation, NO_ENDOWMENT
OUT = pathlib.Path(__file__).resolve().parents[1] / "data/probes/architecture_modstate.json"
SRC = r'''
from baseagent import Agent, Model, Grid, Endowment, RandomActivation
import json, hashlib
class W(Agent):
    __slots__ = ()
    def step(self):
        loc = self.cap("locale"); r = self.cap("rng"); e = loc.empty_cells()
        if e: loc.move_to(r.choice(e))
class WM(Model):
    def __init__(self, seed):
        super().__init__(seed=seed, scheduler=RandomActivation())
        self.grid = Grid(8, 8); cells = [(x, y) for x in range(8) for y in range(8)]; self.rng.shuffle(cells)
        for i in range(10):
            a = W(aid=i); self.grid.place(a, cells[i])
            a.endowment = Endowment(locale=self.grid.locale_for(a), rng=self.rng_substream(i)); self.add(a)
        self.collect("pos", lambda mm: [mm.grid.position_of(a) for a in sorted(mm.agents, key=lambda a: a.aid)])
def h(seed): return hashlib.sha256(json.dumps(WM(seed).run(30).data("pos")).encode()).hexdigest()
'''
ns = {}; exec(SRC, ns)
inproc = [ns["h"](42), ns["h"](7), ns["h"](42)]
fresh = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT)!r})\n" + SRC + "\nprint(h(42))"],
                       capture_output=True, text=True, check=True).stdout.strip()
res = {"in_process_seed42_first": inproc[0], "in_process_seed42_after_other_model": inproc[2],
       "fresh_process_seed42": fresh, "all_equal": len({inproc[0], inproc[2], fresh}) == 1}
# shared default endowment
a, b = Agent(aid=1), Agent(aid=2)
res["default_endowment_shared_instance"] = a.endowment is b.endowment is NO_ENDOWMENT
caps = {"x": [1]}
e = Endowment(**caps); caps["y"] = 2
res["endowment_copies_mapping"] = e.names() == ("x",)
res["endowment_values_shallow"] = e.get("x") is caps["x"]
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
