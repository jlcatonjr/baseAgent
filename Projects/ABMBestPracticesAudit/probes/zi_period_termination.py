"""Probe (E-SCH-05, E-DOC-02, E-SCH-06): how does a ZI trading period actually end?

Runs ZIMarketModel.run_period (unmodified) over 20 seeds x 25 periods at the default max_ticks=200 and records,
per period, the ticks used, whether the period hit the cap or broke on quiescence, whether the book was empty at
period end, and the tick of the last trade. Then sweeps max_ticks and reports run_simulation-style efficiency.
Observation only: Market._execute is wrapped in-process to log (buyer, seller, price, tick).
Run from the repository root:  python3 Projects/ABMBestPracticesAudit/probes/zi_period_termination.py
"""
import json, pathlib, statistics as st, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import models.zi_traders as Z

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/zi_period_termination.json"
SEEDS, PERIODS = list(range(20)), 25

LOG = []
_orig = Z.Market._execute
def _exec(self, buyer, seller, price):
    LOG.append((buyer.aid, seller.aid, price))
    return _orig(self, buyer, seller, price)
Z.Market._execute = _exec

def run(seed, max_ticks, quiescence=8):
    m = Z.ZIMarketModel(seed=seed)
    tick_of_trade = {}
    orig_step = m.scheduler.step
    state = {"t": 0}
    def step(agents, rng):
        n0 = len(m.market.transactions)
        orig_step(agents, rng)
        for _ in range(len(m.market.transactions) - n0):
            tick_of_trade.setdefault(state["p"], []).append(state["t"])
        state["t"] += 1
    m.scheduler.step = step
    rows, surplus = [], 0
    for p in range(PERIODS):
        state["p"], state["t"] = p, 0
        t0 = m.ticks
        prices = m.run_period(max_ticks=max_ticks, quiescence=quiescence)
        used = m.ticks - t0
        book_empty = m.market.best_bid is None and m.market.best_ask is None
        surplus += sum(a.surplus for a in m.agents)
        tt = tick_of_trade.get(p, [])
        rows.append(dict(period=p, ticks=used, trades=len(prices), hit_cap=(used == max_ticks),
                         book_empty_at_end=book_empty, last_trade_tick=(max(tt) if tt else None)))
    return rows, surplus / (m.max_surplus * PERIODS)

res = {"probe": "zi_period_termination", "seeds": SEEDS, "periods": PERIODS, "quiescence": 8}
rows_all = []
for s in SEEDS:
    rows, _ = run(s, 200)
    rows_all += rows
n = len(rows_all)
res["default_cap_200"] = dict(
    periods=n,
    periods_hitting_cap=sum(r["hit_cap"] for r in rows_all),
    periods_quiescence_break=sum(not r["hit_cap"] for r in rows_all),
    periods_book_nonempty_at_end=sum(not r["book_empty_at_end"] for r in rows_all),
    last_trade_tick_mean=st.mean(r["last_trade_tick"] for r in rows_all if r["last_trade_tick"] is not None),
    last_trade_tick_max=max(r["last_trade_tick"] for r in rows_all if r["last_trade_tick"] is not None),
    trades_per_period_mean=st.mean(r["trades"] for r in rows_all),
)
sweep = {}
for cap in (5, 10, 20, 50, 100, 200, 400):
    effs = [run(s, cap)[1] for s in SEEDS]
    sweep[str(cap)] = dict(efficiency_mean=round(st.mean(effs), 4), efficiency_sd=round(st.stdev(effs), 4),
                           efficiency_min=round(min(effs), 4), efficiency_max=round(max(effs), 4))
res["efficiency_by_max_ticks"] = sweep
OUT.write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
