"""Probe (E-SCH-07, E-AGT-03, E-OUT-06): are passive fills settled before the period's surplus is read?

Market._execute is wrapped in-process to log (buyer, seller, price) per period. After each run_period (and before
the next one resets the agents), the probe compares (a) the surplus the model records (sum of agent.surplus, what
run_simulation sums) with (b) the true surplus implied by the transaction log, and counts filled traders still
`active` (unsettled). Swept over max_ticks; 20 seeds x 25 periods each. Also checks per-trade conservation and
that no trader is filled twice in a period.
Run from the repository root:  python3 Projects/ABMBestPracticesAudit/probes/zi_settlement.py
"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import models.zi_traders as Z

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/zi_settlement.json"
SEEDS, PERIODS = list(range(20)), 25
LOG = []
_orig = Z.Market._execute
def _exec(self, buyer, seller, price):
    LOG.append((buyer, seller, price))
    return _orig(self, buyer, seller, price)
Z.Market._execute = _exec

out = {"probe": "zi_settlement", "seeds": SEEDS, "periods_per_seed": PERIODS, "by_max_ticks": {}}
for cap in (5, 10, 20, 50, 100, 200):
    unsettled = periods_with_loss = double_fill = 0
    rec_total = true_total = maxs = 0
    neg_trade = 0
    example = None
    for s in SEEDS:
        m = Z.ZIMarketModel(seed=s)
        for p in range(PERIODS):
            LOG.clear()
            m.run_period(max_ticks=cap)
            recorded = sum(a.surplus for a in m.agents)
            true = sum(b.valuation - s_.valuation for b, s_, _ in LOG)
            neg_trade += sum(1 for b, s_, pr in LOG if not (s_.valuation <= pr <= b.valuation))
            filled = [b for b, _, _ in LOG] + [s_ for _, s_, _ in LOG]
            double_fill += len(filled) - len({a.aid for a in filled})
            u = [a for a in filled if a.active]
            unsettled += len(u)
            if recorded != true:
                periods_with_loss += 1
                if example is None:
                    example = dict(seed=s, period=p, recorded=recorded, true=true,
                                   unsettled=[dict(aid=a.aid, role=a.role, fill=m.market.fill_for(a)) for a in u])
            rec_total += recorded; true_total += true; maxs += m.max_surplus
    out["by_max_ticks"][str(cap)] = dict(
        unsettled_filled_traders=unsettled, periods_recorded_ne_true=periods_with_loss,
        recorded_efficiency=round(rec_total / maxs, 4), true_efficiency=round(true_total / maxs, 4),
        traders_filled_twice=double_fill, trades_outside_no_loss_band=neg_trade, first_example=example)
OUT.write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
