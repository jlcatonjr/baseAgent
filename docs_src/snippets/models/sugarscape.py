"""Sugarscape (one good) on the Python reference: die-off to a plateau, skewed surviving wealth."""
from models.sugarscape import SugarscapeModel, gini

model = SugarscapeModel(n=400, width=50, height=50, seed=42).run(150)
pop = model.data("population")
print(f"population: tick 0 = {pop[0]}, tick 150 = {pop[-1]}, minimum = {min(pop)}")
print(f"Gini of surviving sugar: {gini([a.sugar for a in model.agents]):.3f}")
print("agent holds:", model.agents[0].endowment)
