"""Narrow capabilities a model defines: a census, a ledger, an attenuated census, and refusal tests."""
from baseagent import Agent, Capability, CapabilityError, Grid, Model


class Census(Capability):
    """Counts of same-kind and other-kind neighbours, nearby empty cells, and a bounded move."""

    __slots__ = ("_locale", "_own")

    def __init__(self, locale, own_kind):
        self._locale, self._own = locale, own_kind

    def same_other(self) -> tuple:
        counts = self._locale.tally("kind")                       # counts only
        same = counts.get(self._own, 0)
        return same, sum(counts.values()) - same

    def empty_cells(self) -> list:
        return self._locale.empty_cells(self._locale.move_radius)

    def move_to(self, cell) -> None:
        self._locale.move_to(cell)                                # the view enforces move_radius


class CountsOnly(Capability):
    """An attenuated census: the counts, nothing else."""

    __slots__ = ("_census",)

    def __init__(self, census):
        self._census = census

    def same_other(self) -> tuple:
        return self._census.same_other()


class Wallet(Capability):
    """Pay another agent by id. The model keeps the balances; the wallet holds only a bound function."""

    __slots__ = ("_pay", "_balance")

    def __init__(self, pay, balance):
        self._pay, self._balance = pay, balance

    def pay(self, to_aid, amount: int) -> bool:
        return self._pay(to_aid, amount)

    def balance(self) -> int:
        return self._balance()


class Resident(Agent):
    def __init__(self, aid, endowment, kind):
        super().__init__(aid, endowment)
        self.kind = kind

    def step(self):
        pass


class Town(Model):
    def __init__(self, seed=0):
        super().__init__(seed=seed)
        self.grid = Grid(8, 8)
        self.balances = {}
        for aid, (cell, kind) in enumerate([((1, 1), 0), ((2, 1), 0), ((1, 2), 1), ((5, 5), 1)]):
            agent = Resident(aid, None, kind)
            self.grid.place(agent, cell)
            locale = self.grid.locale_for(agent, radius=1, move_radius=2, expose=("kind",))
            self.balances[aid] = 10
            agent.endowment = self.endow(census=Census(locale, kind), wallet=self.wallet(aid))
            self.add(agent)

    def wallet(self, payer) -> Wallet:
        def pay(to_aid, amount):
            if type(amount) is not int or amount <= 0 or to_aid not in self.balances or to_aid == payer:
                raise ValueError(f"refused payment {amount!r} to {to_aid!r}")
            if self.balances[payer] < amount:
                return False
            self.balances[payer] -= amount
            self.balances[to_aid] += amount
            return True
        return Wallet(pay, lambda: self.balances[payer])


def refused(fn) -> str:
    """Run `fn`, which must raise; return the exception's type and message."""
    try:
        fn()
    except Exception as e:
        return f"{type(e).__name__}: {e}"
    raise AssertionError("not refused")


town = Town()
a0 = town.agents[0]
census, wallet = a0.cap("census"), a0.cap("wallet")
print("same, other:", census.same_other())
print("pay 3 to agent 3:", wallet.pay(3, 3), "balances:", town.balances)
print("pay 50:", wallet.pay(1, 50))

# Refusals, each checked the way a test would check it.
print(refused(lambda: census.move_to((6, 6))))                    # beyond move_radius 2
print(refused(lambda: census._locale.tally("wealth")))            # an attribute the model did not expose
print(refused(lambda: census._locale.neighbours()[0].endowment))  # a facet carries no endowment
print(refused(lambda: wallet.pay(1, -5)))                         # a malformed amount

# Attenuation: the authority root swaps the census for a narrower one.
a0.endowment = a0.endowment.replaced(census=CountsOnly(census))
print("attenuated:", a0.cap("census").same_other(), refused(lambda: a0.cap("census").move_to((2, 2))))
print(refused(lambda: a0.cap("grid")))
