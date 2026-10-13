"""Probe (E-RNG-01, E-RNG-02, E-RNG-04, E-SWE-04): reproducibility of models/cda.CDAMarketModel.

Cells: institution x strategy over Kevin's symmetric 15+15 world (tests/test_cda_model.py SYM) and the harness
schedule. For each cell: same seed twice in-process; a digest of (period_records, quotes, wealth) under
PYTHONHASHSEED = 0, 1, 12345 in fresh subprocesses; two models interleaved in one process vs fresh. Zero-effect
treatment switches: llm_agents=1e-12 (no LLM trader selected; stub backend never asked) vs plain, and
information="private" for plain traders vs "none".
Run from the repository root:  python3 Projects/ABMBestPracticesAudit/probes/cda_determinism.py
"""
import hashlib, json, os, pathlib, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from models.cda.model import CDAMarketModel

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/cda_determinism.json"
SYM = ([110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
       [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108])
CELLS = [("harness", "ZI-C"), ("harness", "ZIP"), ("kevin_cda", "ZI-C"), ("kevin_cda", "ZI-U"),
         ("kevin_cda", "TAKE"), ("kevin_cda", "ZIP"), ("kevin_cda", "GD"), ("call", "ZI-C"), ("call", "ZI-U")]

class Stub:
    def __init__(self): self.calls = 0
    def answer(self, prompt, **kw):
        self.calls += 1; return "60"

def build(inst, strat, seed, **kw):
    return CDAMarketModel(SYM, institution=inst, strategies=strat, seed=seed, c_min=10, v_max=110, **kw)

def dig(m, periods=5):
    m.run(periods)
    doc = dict(r=m.period_records, q=[(q["aid"], q["side"], q["price"], q["status"]) for q in m.market.quotes],
               w={k: str(v) for k, v in m.wealth.items()})
    return hashlib.sha256(json.dumps(doc, sort_keys=True, default=str).encode()).hexdigest()[:16]

if len(sys.argv) > 1 and sys.argv[1] == "--child":
    print(json.dumps({f"{i}|{s}": dig(build(i, s, 11)) for i, s in CELLS})); sys.exit(0)

res = {"probe": "cda_determinism", "cells": [f"{i}|{s}" for i, s in CELLS]}
res["same_process_repeat_identical"] = {f"{i}|{s}": dig(build(i, s, 11)) == dig(build(i, s, 11)) for i, s in CELLS}
here = {f"{i}|{s}": dig(build(i, s, 11)) for i, s in CELLS}
hs = {}
for h in ("0", "1", "12345"):
    out = subprocess.run([sys.executable, __file__, "--child"], env=dict(os.environ, PYTHONHASHSEED=h),
                         capture_output=True, text=True, cwd=ROOT).stdout.strip()
    hs[h] = json.loads(out)
res["pythonhashseed_identical"] = {c: len({hs[h][c] for h in hs} | {here[c]}) == 1 for c in here}
# interleaved
inter = {}
for i, s in CELLS:
    a, b = build(i, s, 11), build(i, s, 12)
    for _ in range(5):
        a.run_period(); b.run_period()
    fa, fb = build(i, s, 11), build(i, s, 12)
    fa.run(5); fb.run(5)
    inter[f"{i}|{s}"] = a.period_records == fa.period_records and b.period_records == fb.period_records
res["interleaved_equals_fresh"] = inter
# zero-effect switches
sw = {}
for i, s in [("harness", "ZI-C"), ("kevin_cda", "ZI-C"), ("kevin_cda", "ZIP"), ("kevin_cda", "GD")]:
    rows = []
    for seed in range(5):
        base = dig(build(i, s, seed))
        st = Stub(); mt = build(i, s, seed, llm_agents=1e-12, backend=st)
        n_llm = sum(type(t).__name__ == "LLMTrader" for t in mt.agents)
        rows.append(dict(seed=seed, llm_selected=n_llm, backend_calls_after=None,
                         llm_fraction_identical=(dig(mt) == base),
                         info_private_identical=(dig(build(i, s, seed, information="private")) == base)))
    sw[f"{i}|{s}"] = rows
res["zero_effect_switches"] = sw
res["llm_fraction_identical_count"] = {c: sum(r["llm_fraction_identical"] for r in v) for c, v in sw.items()}
res["info_private_identical_count"] = {c: sum(r["info_private_identical"] for r in v) for c, v in sw.items()}
OUT.write_text(json.dumps(res, indent=1))
print(json.dumps({k: v for k, v in res.items() if k != "zero_effect_switches"}, indent=1))
