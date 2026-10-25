"""Two-good Sugarscape with trade and the distributed-GA tier (the canonical DGA configuration)."""
import math

from models.sugarscape import SugarscapeModel

model = SugarscapeModel(n=400, seed=42, exchange=True, reproduction=True,
                        breeds="basic", herding=True).run(150)
pop, price = model.data("population"), model.data("average_price")
late = [p for p in price[-15:] if not math.isnan(p) and p > 0]
print(f"population: tick 0 = {pop[0]}, tick 150 = {pop[-1]}")
print("births:", model.births)
print(f"mean_r: tick 0 = {model.data('mean_r')[0]:.4f}, tick 150 = {model.data('mean_r')[-1]:.4f}")
print(f"geometric-mean price, last 15 ticks: {math.exp(sum(map(math.log, late)) / len(late)):.3f}")
print("agent holds:", model.agents[0].endowment)
