"""Axtell firm formation (the upstream continuous-effort baseline) on the Python reference."""
from models.axtell_firms import run_simulation

r = run_simulation(seed=0, periods=40, n_max=1000)
print(f"firms: start = {r['n_max']} singletons, end = {r['final_n_firms']}")
print("largest firm at end:", r["final_largest_firm"])
print(f"mean effort = {r['final_mean_effort']:.3f}, free-rider share = {r['final_free_rider_share']:.3f}")
print("ten largest firms:", r["final_firm_size_distribution"][:10])
print("agent 1 holds:", r["model"].agents[0].endowment)
