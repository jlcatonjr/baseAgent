"""A plain baseAgent model: wealth exchange on a grid. No LLM, no confinement cost."""
from baseagent import Agent, Grid, Model


class Trader(Agent):
    def __init__(self, aid, endowment):
        super().__init__(aid, endowment)
        self.wealth = 1

    def step(self):
        locale, rng = self.cap("locale"), self.cap("rng")   # the agent's whole authority
        neighbours = locale.neighbours()
        if self.wealth > 0 and neighbours:
            rng.choice(neighbours).wealth += 1
            self.wealth -= 1
        empty = locale.empty_cells()
        if empty:
            locale.move_to(rng.choice(empty))


class WealthModel(Model):
    def __init__(self, n=50, width=10, height=10, seed=0):
        super().__init__(seed=seed)
        self.grid = Grid(width, height)                     # owned by the model, never handed out
        cells = [(x, y) for x in range(width) for y in range(height)]
        self.rng.shuffle(cells)
        for i in range(n):
            agent = Trader(i, None)
            self.grid.place(agent, cells[i])
            agent.endowment = self.endow(                   # the model is the authority root
                locale=self.grid.locale_for(agent),
                rng=self.rng_substream(i),
            )
            self.add(agent)
        self.collect("max_wealth", lambda m: max(a.wealth for a in m.agents))


model = WealthModel(seed=42).run(20)
print("ticks:", model.ticks)
print("max wealth by tick:", model.data("max_wealth"))
print("total wealth conserved:", sum(a.wealth for a in model.agents) == 50)
