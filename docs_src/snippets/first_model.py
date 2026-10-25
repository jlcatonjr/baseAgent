"""A plain baseAgent model: wealth exchange on a grid. No LLM, no confinement cost."""
from baseagent import Agent, Capability, Grid, Model


class Exchange(Capability):
    """The agent's whole authority: give one unit to a random neighbour, or wander to a nearby empty cell.
    Neighbour objects stay inside this capability; the agent never receives them."""

    __slots__ = ("_locale", "_rng", "_me")

    def __init__(self, locale, rng, me):
        self._locale, self._rng, self._me = locale, rng, me

    def give(self) -> bool:
        neighbours = self._locale.neighbours()
        if self._me.wealth <= 0 or not neighbours:
            return False
        self._rng.choice(neighbours).wealth += 1
        self._me.wealth -= 1
        return True

    def wander(self) -> None:
        empty = self._locale.empty_cells()          # within the move radius the model minted
        if empty:
            self._locale.move_to(self._rng.choice(empty))


class Trader(Agent):
    def __init__(self, aid, endowment):
        super().__init__(aid, endowment)
        self.wealth = 1

    def step(self):
        exchange = self.cap("exchange")
        exchange.give()
        exchange.wander()


class WealthModel(Model):
    def __init__(self, n=50, width=10, height=10, seed=0):
        super().__init__(seed=seed)
        self.grid = Grid(width, height)                     # owned by the model, never handed out
        cells = [(x, y) for x in range(width) for y in range(height)]
        self.rng.shuffle(cells)
        for i in range(n):
            agent = Trader(i, None)
            self.grid.place(agent, cells[i])
            locale = self.grid.locale_for(agent, radius=1, move_radius=1)   # reach fixed here
            agent.endowment = self.endow(                    # the model is the authority root
                exchange=Exchange(locale, self.rng_substream(i), agent),
            )
            self.add(agent)
        self.collect("max_wealth", lambda m: max(a.wealth for a in m.agents))


model = WealthModel(seed=42).run(20)
print("ticks:", model.ticks)
print("max wealth by tick:", model.data("max_wealth"))
print("total wealth conserved:", sum(a.wealth for a in model.agents) == 50)
print("trader 0 holds:", model.agents[0].endowment)
