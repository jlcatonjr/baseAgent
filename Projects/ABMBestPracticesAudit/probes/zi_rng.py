"""Probe (E-RNG-01, E-RNG-02, E-RNG-04, E-SWE-04): reproducibility of the ZI model.

1. Same seed twice in one process -> identical trades (E-RNG-01).
2. Same seed under PYTHONHASHSEED = 0, 1, 12345 in fresh subprocesses -> identical digest (E-RNG-02).
3. Two models interleaved in one process vs fresh runs (E-SWE-04).
4. Treatment switch with zero effect size (E-RNG-04): llm_agents=1e-12 with a stub backend selects no LLM trader
   (so the population is all plain ZITrader, as in the baseline), yet _select_llm draws model.rng once per trader.
   Compare the trade series with the plain baseline. Also agentic_harness=True with harness_prob 0.0 and 1.0
   (the minimal harness is claimed byte-identical; its membership draw uses a dedicated substream).
No network: the backend is an in-process stub that is never asked (no LLM trader exists).
Run from the repository root:  python3 Projects/ABMBestPracticesAudit/probes/zi_rng.py
"""
import hashlib, json, os, pathlib, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import models.zi_traders as Z

OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/zi_rng.json"

class StubBackend:
    def __init__(self): self.calls = 0
    def answer(self, prompt, **kw):
        self.calls += 1
        return "50"

def digest(model, periods=10):
    tr = [model.run_period() for _ in range(periods)]
    return hashlib.sha256(json.dumps(tr).encode()).hexdigest()[:16], tr

if len(sys.argv) > 1 and sys.argv[1] == "--child":
    print(digest(Z.ZIMarketModel(seed=int(sys.argv[2])))[0]); sys.exit(0)

res = {"probe": "zi_rng"}
# 1
a, b = digest(Z.ZIMarketModel(seed=7))[0], digest(Z.ZIMarketModel(seed=7))[0]
res["same_seed_same_process_identical"] = a == b
res["seed_recorded_in_run_simulation_output"] = "seed" in Z.run_simulation(seed=0, periods=1)
# 2
hs = {}
for h in ("0", "1", "12345"):
    env = dict(os.environ, PYTHONHASHSEED=h)
    hs[h] = subprocess.run([sys.executable, __file__, "--child", "7"], env=env, capture_output=True,
                           text=True, cwd=ROOT).stdout.strip()
res["pythonhashseed_digests"] = hs
res["pythonhashseed_identical"] = len(set(hs.values())) == 1 and a in hs.values()
# 3 interleaved
m1, m2 = Z.ZIMarketModel(seed=3), Z.ZIMarketModel(seed=4)
inter1, inter2 = [], []
for _ in range(10):
    inter1.append(m1.run_period()); inter2.append(m2.run_period())
res["interleaved_equals_fresh"] = (inter1 == digest(Z.ZIMarketModel(seed=3))[1] and
                                   inter2 == digest(Z.ZIMarketModel(seed=4))[1])
# 4 treatment switch with zero effect
rows = []
for seed in range(10):
    base = digest(Z.ZIMarketModel(seed=seed))
    be = StubBackend()
    mt = Z.ZIMarketModel(seed=seed, llm_agents=1e-12, backend=be)
    n_llm = sum(isinstance(t, Z.LLMTrader) for t in mt.agents)
    tr = digest(mt)
    h0 = digest(Z.ZIMarketModel(seed=seed, agentic_harness=True, harness_prob=0.0))
    h1 = digest(Z.ZIMarketModel(seed=seed, agentic_harness=True, harness_prob=1.0))
    rows.append(dict(seed=seed, llm_traders_selected=n_llm, backend_calls=be.calls,
                     fractional_switch_identical_to_baseline=(tr[0] == base[0]),
                     harness_p0_identical=(h0[0] == base[0]), harness_p1_identical=(h1[0] == base[0])))
res["treatment_switch_zero_effect"] = rows
res["fractional_switch_identical_count"] = sum(r["fractional_switch_identical_to_baseline"] for r in rows)
res["harness_identical_count"] = sum(r["harness_p0_identical"] and r["harness_p1_identical"] for r in rows)
OUT.write_text(json.dumps(res, indent=1))
print(json.dumps({k: v for k, v in res.items() if k != "treatment_switch_zero_effect"}, indent=1))
print(rows[0])
