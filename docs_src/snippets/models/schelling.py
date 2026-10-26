"""Schelling's segregation model on the Python reference, at the settings ports/README.md uses."""
from models.schelling import SchellingModel

model = SchellingModel(width=30, height=30, seed=42).run(40)
seg, unhappy = model.data("segregation"), model.data("unhappy")
print("agents:", len(model.agents))
print(f"segregation: tick 0 = {seg[0]:.3f}, tick 40 = {seg[-1]:.3f}")
print(f"unhappy:     tick 0 = {unhappy[0]}, tick 40 = {unhappy[-1]}")
print("agent 0 holds:", model.agents[0].endowment)
