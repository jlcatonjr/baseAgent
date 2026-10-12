"""Probe (E-SCH-05, E-SCH-06, E-PAR-01): how CDAMarketModel periods end, and how sensitive efficiency is to the cap.

kevin_cda: stop reasons (turn_limit / quiet / capacity) per strategy at Kevin's turns=20, and mean efficiency for
turns in {5, 10, 20, 40, 80}. harness: stop reasons at max_ticks=200 (ZI-C, ZIP). Kevin's symmetric 15+15 world,
20 seeds x 10 periods per cell.
Run from the repository root:  python3 Projects/ABMBestPracticesAudit/probes/cda_period_termination.py
"""
import json, pathlib, statistics as st, sys
from collections import Counter
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from models.cda.model import CDAMarketModel

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/cda_period_termination.json"
SYM = ([110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
       [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108])
res = {"probe": "cda_period_termination", "seeds": 20, "periods": 10, "kevin_cda": {}, "harness": {}}
for strat in ("ZI-C", "ZI-U", "TAKE", "ZIP", "GD"):
    row = {}
    for turns in (5, 10, 20, 40, 80):
        effs, stops = [], Counter()
        for seed in range(20):
            m = CDAMarketModel(SYM, institution="kevin_cda", strategies=strat, seed=seed, c_min=10, v_max=110,
                               turns=turns)
            m.run(10)
            effs.append(m.efficiency()); stops.update(r["stop"] for r in m.period_records)
        row[str(turns)] = dict(eff_mean=round(st.mean(effs), 4), eff_sd=round(st.stdev(effs), 4), stops=dict(stops))
    res["kevin_cda"][strat] = row
for strat in ("ZI-C", "ZIP"):
    stops, ticks = Counter(), []
    for seed in range(20):
        m = CDAMarketModel(SYM, institution="harness", strategies=strat, seed=seed, c_min=10, v_max=110)
        m.run(10)
        stops.update(r["stop"] for r in m.period_records); ticks += [r["ticks"] for r in m.period_records]
    res["harness"][strat] = dict(stops=dict(stops), ticks_mean=st.mean(ticks))
OUT.write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
