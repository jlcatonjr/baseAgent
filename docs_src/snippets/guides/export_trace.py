"""Record a spatial model as a baseagent-trace/v1 file, then check it with the trace runner."""
import json
import pathlib
import subprocess
import sys
import tempfile

from baseagent import Agent, Grid, Model
from baseagent.trace import Trace


class Wanderer(Agent):
    def __init__(self, aid, endowment, kind):
        super().__init__(aid, endowment)
        self.kind = kind

    def step(self):
        locale, rng = self.cap("locale"), self.cap("rng")
        empty = locale.empty_cells()
        if empty:
            locale.move_to(rng.choice(empty))


class Wander(Model):
    def __init__(self, n=12, side=8, seed=0):
        super().__init__(seed=seed)
        self.grid = Grid(side, side)
        cells = [(x, y) for x in range(side) for y in range(side)]
        self.rng.shuffle(cells)
        for i in range(n):
            agent = Wanderer(i, None, kind=i % 2)
            self.grid.place(agent, cells[i])
            agent.endowment = self.endow(locale=self.grid.locale_for(agent, radius=1, expose=()),
                                         rng=self.rng_substream(i))
            self.add(agent)


model = Wander(seed=5)
trace = Trace("wander", seed=model.seed, grid=(8, 8), cell_kind="categorical",
              legend={0: ("empty", "#eeeeee"), 1: ("kind 0", "#1f77b4"), 2: ("kind 1", "#d62728")})


def record(t):                                         # the model records; no agent holds the trace
    cells = [(*model.grid.position_of(a), a.kind + 1) for a in model.agents]
    trace.frame(t, cells=cells, scalars={"left_half": sum(x < 4 for x, _, _ in cells)})


record(0)
for t in range(1, 6):
    model.step()
    record(t)

path = pathlib.Path(tempfile.mkdtemp()) / "wander.trace.json"
trace.write(str(path))
doc = json.loads(path.read_text())
print(sorted(doc), "series:", doc["series"])

run = subprocess.run([sys.executable, "-m", "baseagent.checks.trace", str(path)], capture_output=True, text=True)
print("verdict:", json.loads(run.stdout)["verdict"], "exit:", run.returncode)
