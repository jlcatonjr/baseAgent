"""An LLM-augmented agent: the same base Agent plus one mediated capability.

ScriptedBackend stands in for a model (no network, no key). Only the CapabilityManager holds the backend;
the agent holds a ModelAccess handle bound to its own id and budget.
"""
from augment import CapabilityManager, request_choice
from augment.sealed import ScriptedBackend
from baseagent import Agent, Model


class Shopper(Agent):
    def __init__(self, aid, endowment):
        super().__init__(aid, endowment)
        self.picks = []

    def step(self):
        choice = request_choice(
            self.cap("model"), ["apples", "bread", "cheese"],
            describe=str, default=lambda: "bread",          # the deterministic rule it falls back to
        )
        self.picks.append((choice.value, choice.decided_by))


backend = ScriptedBackend(["2", "not a number", "0"])     # the third call exceeds the budget
manager = CapabilityManager(backend)                       # the sole holder of the backend

model = Model(seed=0)
shopper = Shopper("s1", model.endow(model=manager.grant("s1", budget=2)))
model.add(shopper)
model.run(3)

print(shopper.picks)
print("calls:", manager.calls_by("s1"), "remaining budget:", manager.remaining_budget("s1"))
