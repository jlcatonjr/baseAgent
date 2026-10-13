"""Probe: Model.run observation count; scheduler removal/newborn semantics; SimultaneousActivation staging
(hypotheses 3, 4) and activation order (E-SCH-01)."""
import json, pathlib, sys, random
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from baseagent import Agent, Model, RandomActivation, SimultaneousActivation, Scheduler
OUT = pathlib.Path(__file__).resolve().parents[1] / "data/probes/architecture_schedule.json"
res = {}

# H3: repeated run() calls
m = Model(seed=0); m.collect("t", lambda mm: mm.ticks)
m.run(5); after_first = list(m.data("t"))
m.run(5)
res["run_twice"] = {"ticks": m.ticks, "observations": len(m.data("t")), "expected_ticks_plus_1": m.ticks + 1,
                    "series": m.data("t"), "after_first_run": after_first}
m2 = Model(seed=0); m2.collect("t", lambda mm: mm.ticks)
for _ in range(3): m2.step()
res["step_only_no_baseline"] = {"ticks": m2.ticks, "observations": len(m2.data("t")), "series": m2.data("t")}

# H4a: removal mid-tick
log = []
class Killer(Agent):
    __slots__ = ("model",)
    def step(self):
        log.append(self.aid)
        victims = [a for a in self.model.agents if a is not self]
        if victims:
            self.model.agents.remove(victims[0]); log.append(f"removed:{victims[0].aid}")
class Plain(Agent):
    __slots__ = ("model",)
    def step(self): log.append(self.aid)
def trial(seed):
    log.clear()
    m = Model(seed=seed)
    k = Killer(aid="K"); k.model = m; m.add(k)
    for i in range(3):
        p = Plain(aid=f"P{i}"); p.model = m; m.add(p)
    m.step()
    removed = [x.split(":")[1] for x in log if isinstance(x, str) and x.startswith("removed:")]
    stepped = [x for x in log if not str(x).startswith("removed:")]
    ki = log.index("K")
    stepped_after_removal = [r for r in removed if r in stepped[stepped.index("K")+1:]]
    return {"log": list(log), "removed": removed, "removed_agent_stepped_after_removal": bool(stepped_after_removal)}
trials = [trial(s) for s in range(20)]
res["removal_mid_tick"] = {"trials": 20,
    "trials_where_removed_agent_still_stepped": sum(t["removed_agent_stepped_after_removal"] for t in trials),
    "example": next((t for t in trials if t["removed_agent_stepped_after_removal"]), trials[0]),
    "core_has_remove_primitive": hasattr(Model, "remove")}

# newborn added mid-tick
log2 = []
class Breeder(Agent):
    __slots__ = ("model",)
    def step(self):
        log2.append(self.aid)
        if self.aid == "B":
            c = Plain(aid="child"); c.model = self.model; self.model.add(c)
m = Model(seed=0); b = Breeder(aid="B"); b.model = m; m.add(b)
log.clear(); m.step()
res["newborn_mid_tick"] = {"child_stepped_same_tick": "child" in log, "population_after": len(m.agents)}

# H4b: SimultaneousActivation staging — an agent that writes live state in step() is not stopped
class Cell(Agent):
    __slots__ = ("state", "nb", "_next")
    def step(self):
        # reads neighbour's state; writes its own LIVE state (no staging)
        self.state = self.nb.state + 1
    def advance(self): pass
m = Model(seed=0, scheduler=SimultaneousActivation())
x, y = Cell(aid="x"), Cell(aid="y"); x.state = y.state = 0; x.nb = y; y.nb = x
m.add(x); m.add(y); m.step()
res["simultaneous_unstaged_write"] = {"x": x.state, "y": y.state,
    "symmetric_if_truly_simultaneous": x.state == y.state,
    "order_source": "list order (SimultaneousActivation.step ignores rng)"}
# Staged correctly:
class SCell(Cell):
    __slots__ = ()
    def step(self): self._next = self.nb.state + 1
    def advance(self): self.state = self._next
m = Model(seed=0, scheduler=SimultaneousActivation())
x, y = SCell(aid="x"), SCell(aid="y"); x.state = y.state = 0; x.nb = y; y.nb = x
m.add(x); m.add(y); m.step()
res["simultaneous_staged"] = {"x": x.state, "y": y.state}

# E-SCH-01: default scheduler order is randomised per tick
orders = []
class Rec(Agent):
    __slots__ = ()
    def step(self): orders[-1].append(self.aid)
m = Model(seed=3)
for i in range(6): m.add(Rec(aid=i))
for _ in range(4):
    orders.append([]); m.step()
res["random_activation_orders"] = orders
res["model_default_scheduler"] = type(Model().scheduler).__name__

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(res, indent=1, default=repr))
print(json.dumps(res, indent=1, default=repr))
