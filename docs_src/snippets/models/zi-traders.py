"""Zero-intelligence-constrained traders in a continuous double auction (Python reference)."""
from baseagent.markets.zi_traders import ZIMarketModel, run_simulation

r = run_simulation(seed=0, periods=25)
print(f"CE price = {r['ce_price']}, CE quantity = {r['ce_quantity']}")
print(f"efficiency = {r['efficiency']:.4f}")
print(f"mean price (all trades) = {r['mean_price_all']:.2f}")
print(f"mean trades per period = {r['trades_per_period_mean']:.2f}")
print("trader 0 holds:", ZIMarketModel(seed=0).agents[0].endowment)
