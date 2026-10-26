"""POLA by name: an agent reaches only what its endowment names."""
from baseagent import Agent, CapabilityError, Endowment, Model

model = Model(seed=1)
plain = Agent("a1", Endowment(rng=model.rng_substream("a1")))
print(plain.endowment)                      # Endowment(rng)

try:
    plain.cap("model")                      # never granted: unreachable, not merely denied
except CapabilityError as e:
    print("CapabilityError:", e)

# Augmentation is a monotonic grant: a NEW endowment; the original is unchanged.
richer = plain.endowment.augmented(model="<a ModelAccess handle>")
print(richer.names(), plain.endowment.names())
