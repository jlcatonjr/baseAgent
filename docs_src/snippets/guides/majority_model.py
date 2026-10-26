"""A complete small model: majority voting on a full torus, under both schedulers."""
from baseagent import Agent, Capability, Grid, Model, RandomActivation, SimultaneousActivation


class Poll(Capability):
    """The agent's whole authority: count its neighbours' opinions. No move, no neighbour objects."""

    __slots__ = ("_locale",)

    def __init__(self, locale):
        self._locale = locale

    def counts(self) -> dict:
        return self._locale.tally("opinion")        # {opinion: count}, counts only


class Voter(Agent):
    def __init__(self, aid, endowment, opinion):
        super().__init__(aid, endowment)
        self.opinion = opinion
        self._next = opinion

    def step(self):                                  # decide: adopt the strict majority, else keep
        counts = self.cap("poll").counts()
        ones, zeros = counts.get(1, 0), counts.get(0, 0)
        self._next = 1 if ones > zeros else 0 if zeros > ones else self.opinion

    def advance(self):                               # commit (called by SimultaneousActivation only)
        self.opinion = self._next


class SequentialVoter(Voter):
    def step(self):                                  # under RandomActivation: decide and commit at once
        super().step()
        self.advance()


class MajorityModel(Model):
    def __init__(self, scheduler, voter_cls, side=10, seed=0):
        super().__init__(seed=seed, scheduler=scheduler)
        self.grid = Grid(side, side)                 # the model owns the grid
        for i, cell in enumerate((x, y) for x in range(side) for y in range(side)):
            agent = voter_cls(i, None, opinion=self.rng.randint(0, 1))
            self.grid.place(agent, cell)
            locale = self.grid.locale_for(agent, radius=1, move_radius=0, expose=("opinion",))
            agent.endowment = self.endow(poll=Poll(locale))
            self.add(agent)
        self.collect("ones", lambda m: sum(a.opinion for a in m.agents))


for name, scheduler, cls in [("RandomActivation", RandomActivation(), SequentialVoter),
                             ("SimultaneousActivation", SimultaneousActivation(), Voter)]:
    model = MajorityModel(scheduler, cls, seed=3).run(6)
    print(f"{name:22} ones by tick: {model.data('ones')}")
print("voter 0 holds:", model.agents[0].endowment)
