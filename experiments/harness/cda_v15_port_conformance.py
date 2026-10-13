"""cda_v15_port_conformance.py: check a port of the v15 market against Experiment 1's control record
(conformance/PROTOCOL.md; plan items T4-1 to T4-8).

    python3 experiments/harness/cda_v15_port_conformance.py --port c [--per-cell N] [--shards K] [--build] [--report P]

Draw level: every control run's recorded_sha must equal the recorded trace_sha. Replay: the 132 saved streams'
canonical hashes. Inputs: the control record pinned by docs/specs/cda-v15-vectors/vectors.json (sha256 checked; control
arms only, D9). The port runs as `--shards` parallel processes. Exit 0 on zero mismatches.
"""
import argparse
import gzip
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VECTORS = os.path.join(REPO, "docs/specs/cda-v15-vectors/vectors.json")
PORTS = os.path.join(REPO, "conformance/ports.json")
_ENC = json.JSONEncoder(sort_keys=True, separators=(",", ":"))


def load_rows(V, per_cell=None):
    path = os.path.join(REPO, V["controls"]["file"])
    with open(path, "rb") as f:
        if hashlib.sha256(f.read()).hexdigest() != V["controls"]["sha256"]:
            raise SystemExit("REFUSED: the control record does not match vectors.json")
    with gzip.open(path, "rt") as f:
        rows = [{k: r[k] for k in ("world", "arm", "Q", "seed", "grid_step", "trace_sha", "n_events")}
                for r in map(json.loads, f)]
    if per_cell:
        seen, pick = {}, []
        for r in rows:
            k = (r["world"], r["arm"], r["Q"], r["grid_step"])
            if seen.get(k, 0) < per_cell:
                seen[k] = seen.get(k, 0) + 1
                pick.append(r)
        rows = pick
    return rows


def run_port(argv, code_text, jobs):
    """jobs: list of (world, arm, Q, seed, grid_step). Returns list of (canonical, recorded, n_events) or raises."""
    inp = code_text + "\n" + "".join(f"{w} {a} {'none' if q is None else q} {s} {g}\n" for w, a, q, s, g in jobs)
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/tmp"), "LANG": "C"}
    p = subprocess.run(argv, input=inp, capture_output=True, text=True, cwd=REPO, env=env)
    lines = [l for l in p.stdout.splitlines() if l.strip()]
    if p.returncode != 0 or len(lines) != len(jobs) or any(l.startswith("ERROR") for l in lines):
        raise RuntimeError(f"port failed (exit {p.returncode}): {(p.stderr or '')[-500:]} {lines[-1:] if lines else ''}")
    out = []
    for l in lines:
        c, r, n = l.split()
        out.append((c, r, int(n)))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", required=True)
    ap.add_argument("--per-cell", type=int)
    ap.add_argument("--shards", type=int, default=os.cpu_count())
    ap.add_argument("--build", action="store_true", help="run the port's build command first")
    ap.add_argument("--report")
    a = ap.parse_args(argv)
    with open(PORTS) as f:
        spec = json.load(f)["ports"][a.port]
    if a.build and spec.get("build"):
        b = subprocess.run(spec["build"], cwd=REPO, capture_output=True, text=True)
        if b.returncode != 0:
            print(f"BUILD FAILED: {b.stderr[-1500:]}", file=sys.stderr)
            return 2
    with open(VECTORS) as f:
        V = json.load(f)
    code_text = _ENC.encode(V["recorded_code_identity"])
    rows = load_rows(V, a.per_cell)
    jobs = [(r["world"], r["arm"], r["Q"], r["seed"], r["grid_step"]) for r in rows]
    k = max(1, min(a.shards, len(jobs)))
    chunks = [jobs[i::k] for i in range(k)]
    idx = [list(range(i, len(jobs), k)) for i in range(k)]
    res = [None] * len(jobs)
    with ThreadPoolExecutor(k) as ex:
        for ix, out in zip(idx, ex.map(lambda c: run_port(spec["run"], code_text, c), chunks)):
            for i, o in zip(ix, out):
                res[i] = o
    draw_bad = [dict(world=r["world"], arm=r["arm"], Q=r["Q"], seed=r["seed"], grid_step=r["grid_step"])
                for r, (c, rec, n) in zip(rows, res) if rec != r["trace_sha"] or n != r["n_events"]]
    ss = V["saved_streams"]
    rres = run_port(spec["run"], code_text, [(s["world"], s["arm"], s["Q"], s["seed"], s["grid_step"]) for s in ss])
    replay_bad = [s["file"] for s, (c, rec, n) in zip(ss, rres) if c != s["canonical_sha"]]
    rep = {"schema": "cda-v15-port-conformance/v1", "port": a.port, "run": spec["run"],
           "spec": "docs/specs/cda-v15.spec.md (v15)", "record_sha256": V["controls"]["sha256"],
           "draw_level": {"runs": len(rows), "mismatches": len(draw_bad), "first_mismatches": draw_bad[:10]},
           "replay": {"streams": len(ss), "mismatches": len(replay_bad), "first_mismatches": replay_bad[:10]}}
    rep["verdict"] = "PASS" if not draw_bad and not replay_bad else "MISMATCH"
    text = json.dumps(rep, indent=1, sort_keys=True)
    if a.report:
        with open(a.report, "w") as f:
            f.write(text + "\n")
    print(text)
    return 0 if rep["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
