"""Seeds, keyed substreams, a capability-blind activation order, and a byte-identical trace."""
import hashlib
import random

from augment import CapabilityManager
from augment.sealed import ScriptedBackend
from baseagent import Agent, Model, RandomActivation
from baseagent.trace import Trace


class Walker(Agent):
    def __init__(self, aid, endowment):
        super().__init__(aid, endowment)
        self.x = 0

    def step(self):
        self.x += 1 if self.cap("rng").random() < 0.5 else -1


class Walk(Model):
    def __init__(self, n=5, seed=0):
        super().__init__(seed=seed)
        for i in range(n):
            self.add(Walker(i, self.endow(rng=self.rng_substream(f"walker-{i}"))))   # a stable string key
        self.collect("spread", lambda m: max(a.x for a in m.agents) - min(a.x for a in m.agents))


def trace_of(seed: int) -> str:
    model, tr = Walk(seed=seed), Trace("walk", seed=seed)
    model.run(10)
    tr.series("spread", model.data("spread"))
    return tr.to_json()


# 1. A substream depends only on the seed and the key.
print([Model(seed=7).rng_substream("walker-1").randint(0, 99) for _ in range(2)],
      Model(seed=7).rng_substream("walker-2").randint(0, 99))

# 2. The same seed gives the same trace, byte for byte; another seed gives another.
digest = lambda s: hashlib.sha256(s.encode()).hexdigest()[:12]
print(digest(trace_of(1)), digest(trace_of(1)), digest(trace_of(2)))
print(trace_of(1))

# 3. The scheduler is capability-blind: augmenting one agent does not change the activation order.
plain = [Walker(i, Model().endow()) for i in range(5)]
mixed = list(plain)
mixed[2] = Walker(2, Model().endow(model=CapabilityManager(ScriptedBackend([])).grant(2)))
order = lambda agents: [a.aid for a in RandomActivation().order(agents, random.Random(0))]
print(order(plain), order(mixed))
