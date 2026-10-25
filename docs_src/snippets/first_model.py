"""A plain baseAgent model: wealth exchange on a grid. No LLM, no confinement cost."""
from baseagent import Agent, Capability, Grid, Model


class Exchange(Capability):
    """The agent's whole authority: give one unit to a random neighbour, or wander to a nearby empty cell.
    It sees neighbours only as read-only facets (an id), and pays through the model's ledger."""

    __slots__ = ("_locale", "_rng", "_pay")

    def __init__(self, locale, rng, pay):
        self._locale, self._rng, self._pay = locale, rng, pay

    def give(self) -> bool:
        neighbours = self._locale.neighbours()      # facets: Neighbour(aid=...), never agent objects
        return bool(neighbours) and self._pay(self._rng.choice(neighbours).aid)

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
            locale = self.grid.locale_for(agent, radius=1, move_radius=1, expose=())   # reach fixed here
            agent.endowment = self.endow(                    # the model is the authority root
                exchange=Exchange(locale, self.rng_substream(i), self.ledger(agent)),
            )
            self.add(agent)
        self.collect("max_wealth", lambda m: max(a.wealth for a in m.agents))

    def ledger(self, payer):
        """The model keeps the books: `payer` may pay one unit to an agent it names by id."""
        def pay(aid) -> bool:
            if payer.wealth <= 0:
                return False
            payer.wealth -= 1
            self.agents[aid].wealth += 1
            return True
        return pay


model = WealthModel(seed=42).run(20)
print("ticks:", model.ticks)
print("max wealth by tick:", model.data("max_wealth"))
print("total wealth conserved:", sum(a.wealth for a in model.agents) == 50)
print("trader 0 holds:", model.agents[0].endowment)
