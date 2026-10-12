"""Runtime trace: which baseAgent code executes when Experiment 1 runs (python3 <this> from the repo root).

Builds the offline scratch copy of Experiment 1 against the pinned harness (281a8de, harness-a12-v5) with the helper
from the ABM best-practices audit (`git archive`, no network), then runs, under sys.setprofile:
  control      one ZI-C run and one GD run (non-LLM comparators), symmetric world
  llm_stub     one LLM-B run with the test suite's scripted MiddleBackend (no network, no LLM, no pilot data)
and records every Python function called, grouped by the module it lives in. Output: data/runtime-trace.json.
"""
import json, pathlib, sys
REPO = pathlib.Path(__file__).resolve().parents[5]
sys.path.insert(0, str(REPO / "Projects/ABMBestPracticesAudit/probes"))
import exp1_common as C  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[1] / "data" / "runtime-trace.json"
SNIPPET = r'''
import json, sys, collections, pathlib, os
BA = os.path.abspath(os.path.join(os.getcwd(), "..", "baseAgent"))
SIM = os.getcwd()
calls = collections.Counter()
def prof(frame, event, arg):
    if event != "call":
        return
    f = frame.f_code.co_filename
    if f.startswith(BA):
        mod = os.path.relpath(f, BA)
    elif f.startswith(SIM):
        mod = "experiment1/sim/" + os.path.relpath(f, SIM)
    else:
        return
    calls[(mod, getattr(frame.f_code, "co_qualname", frame.f_code.co_name))] += 1
import ac_sim as S
import test_ac_sim as T
out = {}
for label, fn in (
    ("control", lambda: [S.run_one("symmetric", "ZI-C", None, 4242), S.run_one("symmetric", "GD", None, 4243)]),
    ("llm_stub", lambda: [S.Run("symmetric", T.arm("LLM-B"), None, 4244, record=True, client=T.client(T.MiddleBackend())).run()]),
):
    calls.clear()
    sys.setprofile(prof)
    try:
        fn()
    finally:
        sys.setprofile(None)
    out[label] = [[m, q, n] for (m, q), n in sorted(calls.items())]
json.dump(out, sys.stdout)
'''

def main():
    root, dst = C.build_scratch()
    try:
        p = C.run_in_scratch(dst, SNIPPET, timeout=3600)
        if p.returncode != 0:
            sys.exit("probe failed:\n" + p.stderr[-4000:])
        raw = json.loads(p.stdout)
    finally:
        import shutil
        shutil.rmtree(root, ignore_errors=True)
    def layer(mod):
        for pre, l in (("baseagent/", "baseagent core"), ("augment/", "augment"), ("models/zi_traders", "models/zi_traders"),
                       ("models/cda", "models/cda"), ("experiments/agenticcapital_production", "production layer"),
                       ("experiments/harness", "harness"), ("experiment1/sim", "experiment1/sim")):
            if mod.startswith(pre):
                return l
        return "other"
    res = {"schema": "integration-runtime-trace/v1", "date": "2026-10-12", "pin": C.PIN,
           "method": "sys.setprofile over Experiment 1's own driver in an offline scratch copy; scripted backend for the LLM arm",
           "runs": {}}
    for label, rows in raw.items():
        by_layer, by_module = {}, {}
        for mod, q, n in rows:
            l = layer(mod)
            by_layer.setdefault(l, {"functions": 0, "calls": 0})
            by_layer[l]["functions"] += 1; by_layer[l]["calls"] += n
            by_module.setdefault(mod, []).append({"function": q, "calls": n})
        res["runs"][label] = {"by_layer": by_layer, "by_module": by_module}
    OUT.write_text(json.dumps(res, indent=1) + "\n")
    for label, r in res["runs"].items():
        print(label, json.dumps(r["by_layer"]))
        for mod, fs in r["by_module"].items():
            if not mod.startswith("experiment1"):
                print("   ", mod, [f"{f['function']}×{f['calls']}" for f in fs][:14])

main()
