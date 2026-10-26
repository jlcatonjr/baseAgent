"""The CDA market: the same schedule under three institutions, and a learning strategy (Python reference)."""
from baseagent.markets.cda.model import CDAMarketModel

for institution in ("harness", "kevin_cda", "call"):
    m = CDAMarketModel(institution=institution, strategies="ZI-C", seed=0)
    m.run(25)
    print(f"{institution:9s} ZI-C  efficiency = {m.efficiency():.4f}")

zip_market = CDAMarketModel(institution="kevin_cda", strategies="ZIP", seed=0)
zip_market.run(25)
print(f"kevin_cda ZIP   efficiency = {zip_market.efficiency():.4f}")
print("ZIP trader 0 holds:", zip_market.agents[0].endowment)
