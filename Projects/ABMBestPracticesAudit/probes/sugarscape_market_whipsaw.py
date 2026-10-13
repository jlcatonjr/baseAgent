"""E-SCH-05 / E-DOC-02 / E-VER-01 probe (Sugarscape exchange tier): does `Market._trade_pair` stop when the two
reservation valuations CROSS (as its docstring says, sugarscape_agents.py:964-977 and 919-922), or does the pair
reverse direction and keep trading until the 50-unit cap? Re-implements the loop body verbatim
(sugarscape_agents.py:979-1007) with a per-unit direction log; the guard below asserts the re-implementation
yields exactly the model's own trajectory."""
from __future__ import annotations

import math
import statistics

import _model_audit_common as C  # noqa: E402
import models.sugarscape_agents as SA
from models.sugarscape import SugarscapeModel

_orig = SA.Market._trade_pair
LOG = []


def logged(self, a, b):
    dirs = []
    spice_a0 = a.good["spice"]
    sugar_a0 = a.good["sugar"]
    for _ in range(self.max_units_per_pair):
        ra, rb = a.sugar_reservation(), b.sugar_reservation()
        if not (ra > rb or rb > ra):
            break
        buyer, seller = (a, b) if ra > rb else (b, a)
        vb, vs = buyer.sugar_reservation(), seller.sugar_reservation()
        price = math.sqrt(vb * vs)
        if not (vs < price < vb):
            break
        if seller.good["sugar"] < 1 or buyer.good["spice"] < price:
            break
        if (buyer.would_cross_target(buyer.good["sugar"] + 1, buyer.good["spice"] - price)
                or seller.would_cross_target(seller.good["sugar"] - 1, seller.good["spice"] + price)):
            break
        dirs.append(buyer is a)
        buyer.good["sugar"] += 1
        buyer.good["spice"] -= price
        seller.good["sugar"] -= 1
        seller.good["spice"] += price
        buyer.sugar = buyer.good["sugar"]
        seller.sugar = seller.good["sugar"]
        self.period_prices.append(price)
    LOG.append({"units": len(dirs), "reversals": sum(1 for i in range(1, len(dirs)) if dirs[i] != dirs[i - 1]),
                "net_sugar_a": a.good["sugar"] - sugar_a0, "net_spice_a": a.good["spice"] - spice_a0})
    return bool(dirs)


# guard: re-implementation == model
ref = SugarscapeModel(n=300, seed=0, exchange=True).run(20)
SA.Market._trade_pair = logged
chk = SugarscapeModel(n=300, seed=0, exchange=True).run(20)
assert ref.data("population") == chk.data("population") and repr(ref.data("average_price")) == repr(chk.data("average_price"))

out = {}
for label, kw in (("exchange_optimizers", dict(exchange=True)),
                  ("ga_basic", dict(exchange=True, reproduction=True, breeds="basic"))):
    LOG.clear()
    for s in range(3):
        SugarscapeModel(n=300, seed=s, **kw).run(30)
    u = [r["units"] for r in LOG if r["units"] > 0]
    rv = [r["reversals"] for r in LOG if r["units"] > 0]
    out[label] = {"trading_pairs": len(u), "median_units": statistics.median(u),
                  "share_hitting_cap_50": sum(1 for x in u if x >= 50) / len(u),
                  "median_reversals": statistics.median(rv),
                  "share_with_ge_10_reversals": sum(1 for x in rv if x >= 10) / len(rv),
                  "share_net_sugar_change_le_1_unit": sum(1 for r in LOG if r["units"] > 0
                                                           and abs(r["net_sugar_a"]) <= 1) / len(u)}
SA.Market._trade_pair = _orig

C.write("sugarscape_market_whipsaw", {
    "target": "model-sugarscape", "errors": ["E-SCH-05", "E-DOC-02", "E-VER-01", "E-PAR-03"],
    "reimplementation_matches_model": True, "seeds": [0, 1, 2], "ticks": 30, "results": out,
})
