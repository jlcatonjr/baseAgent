"""Probe (E-AGT-03, E-SCH-07, E-OUT-06, E-SCH-04, E-AGT-04): books and attribution in models/cda.

A. CDA institutions (harness, kevin_cda) x strategies: per period, reconcile the recorded gains
   (period_records[*].gains = sum of agent.surplus) and the wealth ledger against the model-side trade log
   (market.trades: buyer/seller aid, price). Count unsettled filled traders at period end. harness institution is
   also run at small max_ticks to expose the deferred-settlement loss (same rule as ZIMarketModel).
B. Call market: wrap models.cda.model.clear_call to capture each period's sealed bids and asks, then re-clear the
   same quotes with three tie-break orders (population order = the model's rule; reversed population order; a
   seeded random order). Same cleared count/price/multiset of quotes, but the owners and so the realized gains can
   differ. Population order puts high-value buyers and low-cost sellers first (ids follow the schedule order).
C. Efficiency denominator under capacity Q (kevin_cda, call): efficiency is gains / max_surplus of the uncapped
   schedule; compare with the best surplus attainable with Q units (sum of the Q largest value-cost pairs).
Run from the repository root:  python3 Projects/ABMBestPracticesAudit/probes/cda_accounting.py
"""
import json, pathlib, random, sys
from fractions import Fraction
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import models.cda.model as CM
from models.cda.institutions import clear_call

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/cda_accounting.json"
SYM = ([110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
       [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108])

def build(inst, strat, seed, **kw):
    return CM.CDAMarketModel(SYM, institution=inst, strategies=strat, seed=seed, c_min=10, v_max=110, **kw)

res = {"probe": "cda_accounting"}
# A
A = {}
for inst, strat, kw in [("harness", "ZI-C", {}), ("harness", "ZI-C", {"max_ticks": 5}),
                        ("harness", "ZIP", {"max_ticks": 5}),
                        ("kevin_cda", "ZI-C", {}), ("kevin_cda", "ZI-U", {}), ("kevin_cda", "TAKE", {}),
                        ("kevin_cda", "ZIP", {}), ("kevin_cda", "GD", {}), ("kevin_cda", "ZI-C", {"Q": 5})]:
    mism = unsettled = periods = late = 0
    rec = true = 0
    for seed in range(10):
        m = build(inst, strat, seed, **kw)
        vals = {a.aid: a.valuation for a in m.agents}
        for p in range(10):
            t0 = len(m.market.trades)
            m.run_period()
            tr = m.market.trades[t0:]
            g_true = sum(vals[t["buyer"]] - vals[t["seller"]] for t in tr)
            g_rec = m.period_records[-1]["gains"]
            periods += 1; rec += g_rec; true += g_true
            if g_rec != g_true: mism += 1
            owners = {t["buyer"] for t in tr} | {t["seller"] for t in tr}
            unsettled += sum(1 for a in m.agents if a.aid in owners and a.active)
            late += m.period_records[-1]["late_bookings"]
        wealth_true = {a.aid: 0 for a in m.agents}
        for t in m.market.trades:
            wealth_true[t["buyer"]] += vals[t["buyer"]] - t["price"]
            wealth_true[t["seller"]] += t["price"] - vals[t["seller"]]
    key = f"{inst}|{strat}|{json.dumps(kw)}"
    A[key] = dict(periods=periods, periods_recorded_gains_ne_trade_log=mism, unsettled_filled_traders=unsettled,
                  late_bookings=late, recorded_gains_total=rec, trade_log_gains_total=true,
                  last_seed_wealth_matches_trade_log=(m.wealth == wealth_true))
res["A_cda_reconciliation"] = A
# B call tie-break
cap = []
_orig = CM.clear_call
def wrapped(bids, asks, **kw):
    cap.append((list(bids), list(asks), kw)); return _orig(bids, asks, **kw)
CM.clear_call = wrapped
B = {}
for strat in ("ZI-C", "ZI-U", "TAKE"):
    for Q in (None, 5):
        cap.clear()
        models = []
        for seed in range(50):
            m = build("call", strat, seed, Q=Q); m.run(10); models.append(m)
        vals = {a.aid: a.valuation for a in models[0].agents}
        n = len(vals)
        tot = {"population": 0, "reversed": 0, "random": 0}
        periods_diff = 0; ties_at_margin = 0
        rng = random.Random(0)
        for bids, asks, kw in cap:
            out = {}
            for name in tot:
                if name == "population": perm = list(range(n))
                elif name == "reversed": perm = list(range(n))[::-1]
                else: perm = list(range(n)); rng.shuffle(perm)
                rank = {o: perm.index(o) for o in range(n)}
                r = clear_call([(p, rank[o]) for p, o in bids], [(p, rank[o]) for p, o in asks], **kw)
                inv = {v: k for k, v in rank.items()}
                g = sum(vals[inv[b]] for b in r.buyers) - sum(vals[inv[s]] for s in r.sellers)
                out[name] = g; tot[name] += g
            if len(set(out.values())) > 1: periods_diff += 1
            r = _orig(bids, asks, **kw)
            if r.cleared:
                mb = sorted(p for p, _ in bids)[::-1][r.cleared - 1]
                ma = sorted(p for p, _ in asks)[r.cleared - 1]
                nb = sum(1 for p, _ in bids if p == mb); na = sum(1 for p, _ in asks if p == ma)
                inb = sum(1 for p in sorted((p for p, _ in bids), reverse=True)[:r.cleared] if p == mb)
                ina = sum(1 for p in sorted(p for p, _ in asks)[:r.cleared] if p == ma)
                if nb > inb or na > ina: ties_at_margin += 1
        ms = models[0].max_surplus * len(cap)
        B[f"call|{strat}|Q={Q}"] = dict(periods=len(cap), periods_tie_straddles_margin=ties_at_margin,
                                        periods_gains_depend_on_tie_order=periods_diff,
                                        efficiency_population_order=round(tot["population"] / ms, 4),
                                        efficiency_reversed_order=round(tot["reversed"] / ms, 4),
                                        efficiency_random_order=round(tot["random"] / ms, 4),
                                        model_reported_efficiency=round(sum(mm.efficiency() for mm in models) / len(models), 4))
CM.clear_call = _orig
res["B_call_tie_break"] = B
# C denominator under Q
v, c = sorted(SYM[0], reverse=True), sorted(SYM[1])
best = lambda q: sum(max(0, v[i] - c[i]) for i in range(min(q, len(v))))
C = {}
for inst in ("kevin_cda", "call"):
    ms = []
    for seed in range(20):
        m = build(inst, "ZI-C", seed, Q=5); m.run(10); ms.append(m.efficiency())
    mean = sum(ms) / len(ms)
    C[inst] = dict(Q=5, max_surplus_uncapped=build(inst, "ZI-C", 0).max_surplus, best_surplus_with_Q=best(5),
                   reported_efficiency_mean=round(mean, 4),
                   efficiency_vs_Q_feasible_best=round(mean * build(inst, "ZI-C", 0).max_surplus / best(5), 4))
res["C_capacity_denominator"] = C
OUT.write_text(json.dumps(res, indent=1, default=str))
print(json.dumps(res, indent=1, default=str))
