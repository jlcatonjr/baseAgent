"""Probe: Axtell seed control and process independence (E-RNG-01/02, E-SWE-04).

Runs the same seed in fresh subprocesses under PYTHONHASHSEED=0 and =12345 (and random), hashes the full
per-agent end state (firm_id, effort repr) plus every snapshot, and compares; also runs two models
interleaved in one process vs fresh-process runs.
"""
import hashlib, json, os, pathlib, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / "Projects/ABMBestPracticesAudit/data/probes/axtell_determinism.json"

CHILD = r'''
import hashlib, json, sys
sys.path.insert(0, sys.argv[1])
from models.axtell_firms import run_simulation, AxtellModel, ModelParams
seed = int(sys.argv[2])
r = run_simulation(seed=seed, periods=8, n_max=300)
m = r["model"]
state = sorted((aid, rec.firm_id, repr(rec.effort), tuple(rec.neighbors), repr(rec.theta))
               for aid, rec in m.registry._records.items())
blob = json.dumps({"state": state, "snaps": r["snapshots"]}, sort_keys=True)
print(hashlib.sha256(blob.encode()).hexdigest())
'''

def child(seed, hs):
    env = dict(os.environ)
    env.pop("PYTHONHASHSEED", None)
    if hs is not None:
        env["PYTHONHASHSEED"] = hs
    out = subprocess.run([sys.executable, "-c", CHILD, str(ROOT), str(seed)], env=env,
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()

def in_process_interleaved(seed=4):
    sys.path.insert(0, str(ROOT))
    from models.axtell_firms import AxtellModel, ModelParams
    a = AxtellModel(seed=seed, params=ModelParams(n_max=300))
    b = AxtellModel(seed=seed + 1, params=ModelParams(n_max=300))
    c = AxtellModel(seed=seed, params=ModelParams(n_max=300))
    for _ in range(8):
        a.run_period(); b.run_period()
    for _ in range(8):
        c.run_period()
    sa = sorted((k, r.firm_id, repr(r.effort)) for k, r in a.registry._records.items())
    sc = sorted((k, r.firm_id, repr(r.effort)) for k, r in c.registry._records.items())
    return sa == sc

if __name__ == "__main__":
    res = {}
    for seed in (0, 7):
        res[str(seed)] = {hs or "unset(random)": child(seed, hs) for hs in ("0", "12345", None)}
    out = {"probe": "axtell_determinism", "n_max": 300, "periods": 8, "hashes": res,
           "identical_across_hashseeds": {s: len(set(v.values())) == 1 for s, v in res.items()},
           "seeds_differ": res["0"]["0"] != res["7"]["0"],
           "interleaved_in_process_equals_sequential": in_process_interleaved(),
           "seed_in_output": "run_simulation returns 'seed'; build_trace writes Trace(seed=seed)"}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))
