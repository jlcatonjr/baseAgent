"""KF-03 follow-up (adversarial review RA-adv-3): implement the DOCUMENTED stop rule for Sugarscape's bilateral trade
("repeating until the MRS cross", sugarscape_agents.py:919-922) and compare populations with the shipped loop.

Arms (each 3 seeds x 60 ticks, n=300, exchange=True; plus the GA/basic arm):
  shipped       the model's own `_trade_pair` (cap 50; breaks only on exact equality)
  cross_stop    the same loop body, but break as soon as the direction would reverse (rates have crossed), cap 50
  cross_10000   cross_stop with the cap raised to 10,000 (does the cap still bind once the rule is right?)
  shipped_10000 the shipped loop with cap 10,000 (the auditor's original counterfactual)
Guard: the re-implementation with crossing disabled reproduces the shipped model exactly.
"""
from __future__ import annotations

import math
import statistics

import _model_audit_common as C  # noqa: E402
import models.sugarscape_agents as SA
from models.sugarscape import SugarscapeModel

_orig = SA.Market._trade_pair
STATS = []


def make(cross_stop: bool, cap: int | None):
    def trade(self, a, b):
        did, first, units = False, None, 0
        for _ in range(cap or self.max_units_per_pair):
            ra, rb = a.sugar_reservation(), b.sugar_reservation()
            if not (ra > rb or rb > ra):
                break
            buyer, seller = (a, b) if ra > rb else (b, a)
            if cross_stop:
                if first is None:
                    first = buyer
                elif buyer is not first:      # the reservations have crossed: stop (documented rule)
                    break
            vb, vs = buyer.sugar_reservation(), seller.sugar_reservation()
            price = math.sqrt(vb * vs)
            if not (vs < price < vb):
                break
            if seller.good["sugar"] < 1 or buyer.good["spice"] < price:
                break
            if (buyer.would_cross_target(buyer.good["sugar"] + 1, buyer.good["spice"] - price)
                    or seller.would_cross_target(seller.good["sugar"] - 1, seller.good["spice"] + price)):
                break
            buyer.good["sugar"] += 1
            buyer.good["spice"] -= price
            seller.good["sugar"] -= 1
            seller.good["spice"] += price
            buyer.sugar = buyer.good["sugar"]
            seller.sugar = seller.good["sugar"]
            self.period_prices.append(price)
            did, units = True, units + 1
        if did:
            STATS.append(units)
        return did
    return trade


# guard
ref = SugarscapeModel(n=300, seed=0, exchange=True).run(20)
SA.Market._trade_pair = make(False, None)
chk = SugarscapeModel(n=300, seed=0, exchange=True).run(20)
assert ref.data("population") == chk.data("population") and repr(ref.data("average_price")) == repr(chk.data("average_price"))

ARMS = {"shipped": (False, None), "cross_stop": (True, None), "cross_10000": (True, 10000), "shipped_10000": (False, 10000)}
CONFIGS = {"exchange_optimizers": dict(exchange=True), "ga_basic": dict(exchange=True, reproduction=True, breeds="basic")}
out = {}
for cname, kw in CONFIGS.items():
    out[cname] = {}
    for arm, (cs, cap) in ARMS.items():
        SA.Market._trade_pair = make(cs, cap)
        STATS.clear()
        pops, prices = [], []
        for s in range(3):
            m = SugarscapeModel(n=300, seed=s, **kw).run(60)
            pops.append(m.data("population")[-1])
            pr = [p for p in m.data("average_price") if p == p]
            prices.append(statistics.median(pr) if pr else None)
        out[cname][arm] = {"final_population_by_seed": pops, "median_period_price_by_seed": prices,
                           "trading_pairs": len(STATS), "median_units": statistics.median(STATS) if STATS else None,
                           "share_at_50": (sum(1 for u in STATS if u >= 50) / len(STATS)) if STATS else None}
SA.Market._trade_pair = _orig
C.write("sugarscape_crossing_stop", {"target": "model-sugarscape", "errors": ["E-SCH-05", "E-PAR-03"],
         "guard_reimplementation_matches_model": True, "seeds": [0, 1, 2], "ticks": 60, "n": 300, "results": out})
for c in out:
    for a in out[c]:
        print(c, a, out[c][a])
