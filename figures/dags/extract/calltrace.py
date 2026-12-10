"""Extract each model's runtime call structure as a class-level DAG (python3 figures/dags/extract/calltrace.py).

Each model runs briefly under sys.setprofile. Every call from one repository function to another is recorded as
caller -> callee, then aggregated to class level (a method belongs to its class; a module-level function stands alone).
Each node cites where its first observed function is defined; each edge cites its first observed call site and carries
the number of calls. Mutual calls (a cycle at class level, e.g. a driver that calls an agent which calls back into the
driver) are condensed into one node and recorded in provenance findings. Nothing is written outside out/extracted/.

Experiment 1 runs in the offline scratch copy of the pinned harness (281a8de) built by the ABM audit's helper, with a
scripted model in place of an LLM; no network, no LLM, no pilot data.
"""
import collections
import json
import os
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _common import REPO, write_spec  # noqa: E402
from imports import condense  # noqa: E402

RUNS = {  # id -> (title, [snippets]); each snippet is one observed run, run from the repository root
    "M-ZI-calls": ("ZI traders (baseagent/markets/zi_traders.py)", [
        "from models.zi_traders import ZIMarketModel\nm=ZIMarketModel(seed=1)\nTRACE_ON()\nm.run_period(max_ticks=40)\nTRACE_OFF()",
        "from models.zi_traders import ZIMarketModel\nm=ZIMarketModel(seed=2)\nTRACE_ON()\nm.run_period()\nm.run_period()\nTRACE_OFF()"]),
    "M-CDA-calls": ("CDA package (baseagent.markets.cda)", [
        "from models.cda.model import CDAMarketModel\nS=([110,103,96,89,82,75,68,61,54,47],[10,17,24,31,38,45,52,59,66,73])\n"
        "m=CDAMarketModel(S,institution='kevin_cda',strategies='GD',seed=3,c_min=10,v_max=110)\nTRACE_ON()\nm.run(2)\nTRACE_OFF()",
        "from models.cda.model import CDAMarketModel\nS=([110,103,96,89,82,75,68,61,54,47],[10,17,24,31,38,45,52,59,66,73])\n"
        "m=CDAMarketModel(S,institution='call',strategies='ZI-C',seed=4,c_min=10,v_max=110)\nTRACE_ON()\nm.run(3)\nTRACE_OFF()"]),
    "M-SCH-calls": ("Schelling (models/schelling.py)", [
        "from models.schelling import SchellingModel\nm=SchellingModel(seed=1)\nTRACE_ON()\nm.run(3)\nTRACE_OFF()",
        "from models.schelling import SchellingModel\nm=SchellingModel(seed=2)\nTRACE_ON()\nm.run(12)\nTRACE_OFF()"]),
    "M-SUG-calls": ("Sugarscape (models/sugarscape.py)", [
        "from models.sugarscape import SugarscapeModel\nm=SugarscapeModel(n=120,seed=1,exchange=True)\nTRACE_ON()\nm.run(3)\nTRACE_OFF()",
        "from models.sugarscape import SugarscapeModel\nm=SugarscapeModel(n=150,seed=2,exchange=True,reproduction=True)\nTRACE_ON()\nm.run(12)\nTRACE_OFF()"]),
    "M-AX-calls": ("Axtell firms (models/axtell_firms.py)", [
        "from models.axtell_firms import AxtellModel, ModelParams\nm=AxtellModel(seed=1,params=ModelParams(n_max=200))\nTRACE_ON()\nm.run_period()\nTRACE_OFF()",
        "from models.axtell_firms import AxtellModel, ModelParams\nm=AxtellModel(seed=2,params=ModelParams(n_max=300))\nTRACE_ON()\nm.run_period()\nm.run_period()\nm.run_period()\nTRACE_OFF()"]),
}
EXP1_RUNS = [  # run in the scratch copy at the pin, from experiment1/sim
    "import ac_sim as S\nTRACE_ON()\nS.run_one('symmetric','ZI-C',None,4242)\nS.run_one('symmetric','GD',5,4243)\nTRACE_OFF()",
    "import ac_sim as S, test_ac_sim as T\nTRACE_ON()\nS.Run('symmetric',T.arm('LLM-B'),None,4244,record=True,client=T.client(T.MiddleBackend())).run()\nTRACE_OFF()",
]
PRELUDE = r'''
import sys, os, json, collections
ROOTS = [os.path.realpath(p) for p in json.loads(os.environ["CT_ROOTS"])]
NAMES = json.loads(os.environ["CT_NAMES"])
sys.path[:0] = ROOTS[:1]
calls = collections.Counter(); first = {}; defs = {}
same_object = collections.Counter()
def rel(f):
    if f.startswith("<"):
        return None
    f = os.path.realpath(f)
    for r, n in zip(ROOTS, NAMES):
        if f.startswith(r + os.sep):
            return n + os.path.relpath(f, r)
    return None
def prof(frame, event, arg):
    if event != "call": return
    callee = frame.f_code; cf = rel(callee.co_filename)
    if cf is None or "/tests/" in cf or "figures/dags" in cf: return
    caller = frame.f_back
    if caller is None: return
    rf = rel(caller.f_code.co_filename)
    if rf is None or "figures/dags" in rf: return
    a = (rf, getattr(caller.f_code, "co_qualname", caller.f_code.co_name))
    b = (cf, getattr(callee, "co_qualname", callee.co_name))
    s1, s2 = caller.f_locals.get("self"), frame.f_locals.get("self")
    if s1 is not None and s1 is s2:
        same_object[(a[1].split(".")[0], b[1].split(".")[0])] += 1   # a method calling a method on the same object
        return
    defs.setdefault(a, caller.f_code.co_firstlineno); defs.setdefault(b, callee.co_firstlineno)
    calls[(a, b)] += 1; first.setdefault((a, b), caller.f_lineno)
def TRACE_ON(): sys.setprofile(prof)
def TRACE_OFF(): sys.setprofile(None)
'''
DUMP = r'''
json.dump({"calls": [[a[0], a[1], b[0], b[1], n, first[(a, b)]] for (a, b), n in calls.items()],
           "defs": [[k[0], k[1], v] for k, v in defs.items()],
           "same_object": [[a, b, n] for (a, b), n in same_object.items()]}, sys.stdout)
'''


def unit(qual):
    """Class-level unit of a qualname: 'Cls.meth' -> 'Cls'; a module-level function stays itself (nested locals ->
    enclosing). Leaf helpers are folded later (fold_leaves), which cannot create a cycle."""
    q = qual.split(".<locals>")[0]
    parts = q.split(".")
    return parts[0] if len(parts) > 1 else q


def run_snippet(snippet, roots, names, cwd):
    env = dict(os.environ, CT_ROOTS=json.dumps(roots), CT_NAMES=json.dumps(names), PYTHONHASHSEED="0")
    env.pop("PYTHONPATH", None)
    p = subprocess.run([sys.executable, "-c", PRELUDE + snippet + DUMP], cwd=cwd, env=env, capture_output=True, text=True, timeout=1800)
    if p.returncode != 0:
        raise SystemExit(f"trace failed:\n{p.stderr[-3000:]}")
    return json.loads(p.stdout.strip().splitlines()[-1])


def to_spec(gid, title, raws, context):
    defs, same, runs_seen = {}, collections.Counter(), collections.defaultdict(set)
    calls_all = []
    for i, raw in enumerate(raws):
        defs.update({(f, q): line for f, q, line in raw["defs"]})
        for a, b, n in raw.get("same_object", []):
            same[(a, b)] += n
        calls_all += [(i, *c) for c in raw["calls"]]
    callers = {(af, unit(aq)) for _, af, aq, bf, bq, n, line in calls_all if (af, unit(aq)) != (bf, unit(bq))}
    folded = set()

    def fold(f, u):
        if u[:1].islower() and (f, u) not in callers:
            folded.add((f, u))
            return (f, "(helpers)")
        return (f, u)
    agg, first_site, node_def = collections.Counter(), {}, {}
    for i, af, aq, bf, bq, n, line in calls_all:
        a, b = fold(af, unit(aq)), fold(bf, unit(bq))
        node_def.setdefault(a, (af, defs.get((af, aq)), aq)); node_def.setdefault(b, (bf, defs.get((bf, bq)), bq))
        if a == b:
            continue
        agg[(a, b)] += n
        runs_seen[(a, b)].add(i)
        first_site.setdefault((a, b), (af, line))
    ids = {k: (f"{k[0].rsplit('/', 1)[-1].removesuffix('.py')}:{k[1]}") for k in node_def}
    rep, findings = condense(sorted(ids.values()), [(ids[a], ids[b], None) for (a, b) in agg])

    def repo_path(f):
        return f if not f.startswith("experiment1/") else "Projects/AgenticCapital/experiment1/" + f.split("/", 1)[1]

    def cluster_of(f):
        return ("test" if "/test_" in f else "exp1" if f.startswith("experiment1/") else "hosted" if f.startswith(("baseagent/production", "experiments/agenticcapital_production")) else
                "model" if f.startswith(("baseagent/markets/", "models/")) else "core" if f.startswith("baseagent/") else
                "augment" if f.startswith("augment/") else "model")
    nodes, edges = {}, {}
    for k, nid in ids.items():
        r = rep[nid]
        if r in nodes:
            continue
        f, line, qual = node_def[k]
        members = sorted(x for x in ids.values() if rep[x] == r)
        if r.startswith("cycle:"):
            mclusters = {cluster_of(kk[0]) for kk, v in ids.items() if rep[v] == r}
            nodes[r] = {"id": r, "label": "MUTUAL CALLS (condensed):\n" + "\n".join(members), "kind": "cycle",
                        "cluster": mclusters.pop() if len(mclusters) == 1 else "mixed", "evidence": [{"path": repo_path(f)}]}
            continue
        ev = {"path": repo_path(f)}
        if k[1] != "(helpers)" and line:
            ev["lines"] = str(line)
            # the cited line is the definition of the first observed function of this unit: anchor on its `def`
            # (a decorated function's recorded line is its first decorator: cite a few lines; a lambda or other local
            #  function is cited by line only, since its enclosing name is not on that line)
            if "<locals>" not in qual and not qual.split(".")[-1].startswith("<"):
                ev["expect"] = f"def {qual.split('.')[-1]}"
                ev["lines"] = f"{line}-{line + 3}"
        cl = cluster_of(f)
        kind = "stub" if cl == "test" else "experiment" if cl == "exp1" else "class"
        label = r.replace(":", "\n")
        nodes[r] = {"id": r, "label": label, "kind": kind, "cluster": cl, "evidence": [ev]}
    n_runs = len(raws)
    for (a, b), n in agg.items():
        ra, rb = rep[ids[a]], rep[ids[b]]
        if ra == rb:
            continue
        f, line = first_site[(a, b)]
        key = (ra, rb)
        if key in edges:
            edges[key]["_n"] += n
            edges[key]["_runs"] |= runs_seen[(a, b)]
        else:
            edges[key] = {"from": ra, "to": rb, "rel": "calls", "_n": n, "_runs": set(runs_seen[(a, b)]),
                          "evidence": [{"path": repo_path(f), "lines": str(line)}]}
    for e in edges.values():
        k = len(e.pop("_runs"))
        e["label"] = f"{e.pop('_n'):,}" + ("" if k == n_runs else f" ({k}/{n_runs} runs)")
    pairs = sorted({f"{a}→{b}" for (a, b) in same if a != b})
    notes = [f"Observed in {n_runs} short runs ({context}); a branch these runs did not take is absent. Edge label = calls; '(k/{n_runs} runs)' = seen in only k runs.",
             f"Calls between methods of the same object are not drawn ({sum(same.values()):,} calls; class pairs: {', '.join(pairs) or 'none'}).",
             f"{len(folded)} leaf helper functions (calling no other repository code) are folded into one '(helpers)' node per module.",
             "Return values are not edges (they would form cycles); recursion and callbacks between classes are condensed into one double-outlined node."]
    if findings:
        notes.append("Condensed: " + "; ".join(" ↔ ".join(f["members"]) for f in findings))
    if pairs:
        findings = findings + [{"kind": "same-object-calls-not-drawn", "pairs": pairs}]
    order = [("test", "Test stand-ins (a scripted model in place of an LLM)", "#fbe3e3"), ("exp1", "Experiment 1 (its own code)", "#f4f3f0"),
             ("hosted", "Hosted production layer", "#ece3f5"), ("mixed", "Condensed across layers", "#fff8e0"),
             ("model", "Model code", "#fdf8ec"), ("augment", "baseAgent augmentation", "#eef4fc"), ("core", "baseAgent core", "#e9f5e9")]
    clusters = [{"id": c, "label": l, "fill": f} for c, l, f in order if any(n["cluster"] == c for n in nodes.values())]
    return {"id": gid, "level": "model", "title": f"{gid} · {title}: runtime calls (extracted by profiling)",
            "question": "Which classes call which while the model runs? Arrow = caller → callee.",
            "notes": notes, "layout": {"rankdir": "TB"},   # no layer_order: frameworks call up into model code (inversion of control)
            "allow_warnings": ["transitive"], "clusters": clusters,
            "nodes": list(nodes.values()), "edges": list(edges.values())}, findings


def main(only=None):
    import platform
    for gid, (title, snippets) in RUNS.items():
        if only and gid not in only:
            continue
        raws = [run_snippet(sn, [str(REPO)], [""], str(REPO)) for sn in snippets]
        spec, findings = to_spec(gid, title, raws, "seeds and horizons in extract/calltrace.py RUNS")
        spec["trace"] = {"python": platform.python_version(), "runs": snippets}
        inputs = sorted({REPO / n["evidence"][0]["path"] for n in spec["nodes"]} | {pathlib.Path(__file__)})
        write_spec(spec, "calltrace.py", inputs, findings)
        print(gid, len(spec["nodes"]), "nodes", len(spec["edges"]), "edges")
    if not only or "M-EXP1-calls" in only:
        sys.path.insert(0, str(REPO / "Projects/ABMBestPracticesAudit/probes"))
        import exp1_common as C
        import hashlib
        import shutil
        root, dst = C.build_scratch()
        try:
            h = hashlib.sha256()
            for f in sorted((dst / "baseAgent").rglob("*.py")):
                h.update(f.read_bytes())
            raws = [run_snippet(sn, [str(dst / "baseAgent"), str(dst / "sim")], ["", "experiment1/sim/"], str(dst / "sim")) for sn in EXP1_RUNS]
        finally:
            shutil.rmtree(root, ignore_errors=True)
        spec, findings = to_spec("M-EXP1-calls", "Experiment 1 at the pinned harness", raws,
                                 "ZI-C and GD control runs, and a scripted-model run, at harness 281a8de")
        exp1 = "Projects/AgenticCapital/experiment1/"
        for item in spec["nodes"] + spec["edges"]:        # baseAgent code is cited as traced: at the pin (v0.1.0)
            for ev in item.get("evidence", []):
                if not ev["path"].startswith(exp1):
                    ev["rev"] = "v0.1.0"
        spec["notes"].insert(0, "Traced against an offline export of the pinned harness 281a8de; baseAgent files are cited at "
                                "v0.1.0 (that commit), Experiment 1's own files in the working tree.")
        spec["trace"] = {"python": platform.python_version(), "runs": EXP1_RUNS, "pin": C.PIN, "pinned_py_sha256": h.hexdigest()}
        inputs = sorted({REPO / n["evidence"][0]["path"] for n in spec["nodes"] if "rev" not in n["evidence"][0]}
                        | {pathlib.Path(__file__)})
        write_spec(spec, "calltrace.py", inputs, findings)
        print("M-EXP1-calls", len(spec["nodes"]), "nodes", len(spec["edges"]), "edges")


if __name__ == "__main__":
    main(set(sys.argv[1:]) or None)
