"""Probe: rng_substream key stability across processes/PYTHONHASHSEED; same-seed bit-identity of a core model
across PYTHONHASHSEED; shared model.rng coupling (hypothesis 5; E-RNG-01/02/03/05)."""
import json, os, pathlib, subprocess, sys, hashlib
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = pathlib.Path(__file__).resolve().parents[1] / "data/probes/architecture_rng.json"

CHILD = r'''
import sys, json, hashlib
sys.path.insert(0, sys.argv[1])
from baseagent import Model, Agent, Grid, Endowment, RandomActivation
m = Model(seed=7)
class K: pass
k_obj = K()
class KR:
    def __repr__(self): return "KR()"
draws = {
 "int_key": [m.rng_substream(3).random() for _ in range(1)][0],
 "str_key": m.rng_substream("agent-3").random(),
 "tuple_key": m.rng_substream(("harness", 3)).random(),
 "frozenset_key": m.rng_substream(frozenset({"a","b","c","d","e"})).random(),
 "object_default_repr_key": m.rng_substream(k_obj).random(),
 "object_custom_repr_key": m.rng_substream(KR()).random(),
 "float_key": m.rng_substream(0.1).random(),
}
# a core model run (Wanderer as in tests/test_core.py) -> full position trajectory hash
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
wm = WM(42).run(30)
draws["wander_traj_sha256"] = hashlib.sha256(json.dumps(wm.data("pos")).encode()).hexdigest()
print(json.dumps(draws))
'''
runs = {}
for hs in ("0", "1", "12345"):
    env = dict(os.environ); env["PYTHONHASHSEED"] = hs
    out = subprocess.run([sys.executable, "-c", CHILD, str(ROOT)], capture_output=True, text=True, env=env, check=True)
    runs[hs] = json.loads(out.stdout)
keys = runs["0"].keys()
stable = {k: len({json.dumps(runs[h][k]) for h in runs}) == 1 for k in keys}
res = {"pythonhashseeds": list(runs), "per_key_stable_across_processes": stable, "values": runs}

# Shared stream coupling: scheduler shuffle draws from model.rng; an unrelated model-level draw shifts it.
from baseagent import Model, Agent
order = []
class R(Agent):
    __slots__ = ()
    def step(self): order[-1].append(self.aid)
def orders(extra_draw):
    m = Model(seed=5)
    for i in range(8): m.add(R(aid=i))
    order.clear()
    for _ in range(5):
        if extra_draw: m.rng.random()   # e.g. an environment shock or treatment draw on the main stream
        order.append([]); m.step()
    return [list(o) for o in order]
a, b = orders(False), orders(True)
res["shared_stream_coupling"] = {"activation_orders_identical": a == b,
                                 "ticks_with_different_order": sum(x != y for x, y in zip(a, b))}
import random
res["generator"] = {"model_rng": "random.Random (MT19937)", "substream_seed_derivation":
                    "random.Random(f'{seed}\\x00{key!r}') -> str seed hashed with SHA-512 by CPython"}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
