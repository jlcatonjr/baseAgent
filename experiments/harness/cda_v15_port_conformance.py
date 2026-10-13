"""cda_v15_port_conformance.py: check a port of the v15 market against Experiment 1's control record
(conformance/PROTOCOL.md; plan items T4-1 to T4-8).

    python3 experiments/harness/cda_v15_port_conformance.py --port c [--per-cell N] [--shards K] [--build] [--rng]
                                                            [--timeout S] [--report P]

Draw level: every control run's recorded_sha must equal the recorded trace_sha. Replay: the 132 saved streams'
canonical hashes. Inputs: the control record pinned by docs/specs/cda-v15-vectors/vectors.json (sha256 checked; control
arms only, D9). The port runs as `--shards` parallel processes. Exit 0 on zero mismatches.
"""
import argparse
import datetime
import gzip
import platform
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


class PortError(Exception):
    pass


def _env():
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/tmp"), "LANG": "C"}


def run_port(argv, code_text, jobs, timeout=None):
    """jobs: list of (world, arm, Q, seed, grid_step). Returns list of (canonical, recorded, n_events); raises
    PortError on a non-zero exit, an ERROR line, a timeout, a wrong line count or a malformed line."""
    inp = code_text + "\n" + "".join(f"{w} {a} {'none' if q is None else q} {s} {g}\n" for w, a, q, s, g in jobs)
    try:
        p = subprocess.run(argv, input=inp, capture_output=True, text=True, cwd=REPO, env=_env(), timeout=timeout)
    except subprocess.TimeoutExpired:
        raise PortError(f"timed out after {timeout} s")
    except OSError as e:
        raise PortError(f"could not start {argv[0]}: {e}")
    lines = [l for l in p.stdout.splitlines() if l.strip()]
    if p.returncode != 0 or len(lines) != len(jobs) or any(l.startswith("ERROR") for l in lines):
        raise PortError(f"exit {p.returncode}, {len(lines)}/{len(jobs)} lines: {(p.stderr or '')[-300:]} "
                        f"{lines[-1:] if lines else ''}")
    out = []
    for l in lines:
        parts = l.split()
        if len(parts) != 3 or len(parts[0]) != 64 or len(parts[1]) != 64 or not parts[2].isdigit():
            raise PortError(f"malformed output line: {l[:120]!r}")
        out.append((parts[0], parts[1], int(parts[2])))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", required=True)
    ap.add_argument("--per-cell", type=int)
    ap.add_argument("--shards", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--build", action="store_true", help="run the port's build command first")
    ap.add_argument("--rng", action="store_true", help="also run the port's rng_check (docs/specs/rng/rng-vectors.json)")
    ap.add_argument("--timeout", type=float, default=3600, help="seconds allowed per port process")
    ap.add_argument("--report")
    a = ap.parse_args(argv)
    with open(PORTS) as f:
        spec = json.load(f)["ports"][a.port]
    if a.build and spec.get("build"):
        b = subprocess.run(spec["build"], cwd=REPO, capture_output=True, text=True)
        if b.returncode != 0:
            print(f"BUILD FAILED: {b.stderr[-1500:]}", file=sys.stderr)
            return 2
    rng = None
    if a.rng:
        if not spec.get("rng_check"):
            print(f"REFUSED: port {a.port} declares no rng_check", file=sys.stderr)
            return 2
        r = subprocess.run(spec["rng_check"], cwd=REPO, capture_output=True, text=True, env=_env(), timeout=a.timeout)
        rng = {"exit": r.returncode, "summary": (r.stdout.strip().splitlines() or [""])[-1][:200]}
    with open(VECTORS) as f:
        V = json.load(f)
    code_text = _ENC.encode(V["recorded_code_identity"])
    rows = load_rows(V, a.per_cell)
    jobs = [(r["world"], r["arm"], r["Q"], r["seed"], r["grid_step"]) for r in rows]
    k = max(1, min(a.shards, len(jobs)))
    chunks = [jobs[i::k] for i in range(k)]
    idx = [list(range(i, len(jobs), k)) for i in range(k)]
    res = [None] * len(jobs)
    errors = []
    with ThreadPoolExecutor(k) as ex:
        futs = [ex.submit(run_port, spec["run"], code_text, c, a.timeout) for c in chunks]
        for ix, fu in zip(idx, futs):
            try:
                for i, o in zip(ix, fu.result()):
                    res[i] = o
            except PortError as e:
                errors.append(str(e))
    draw_bad = [dict(world=r["world"], arm=r["arm"], Q=r["Q"], seed=r["seed"], grid_step=r["grid_step"])
                for r, o in zip(rows, res) if o is None or o[1] != r["trace_sha"] or o[2] != r["n_events"]]
    ss = V["saved_streams"]
    try:
        rres = run_port(spec["run"], code_text, [(s["world"], s["arm"], s["Q"], s["seed"], s["grid_step"]) for s in ss],
                        a.timeout)
        replay_bad = [s["file"] for s, (c, rec, n) in zip(ss, rres) if c != s["canonical_sha"]]
    except PortError as e:
        errors.append(str(e))
        replay_bad = [s["file"] for s in ss]
    head = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    rep = {"schema": "cda-v15-port-conformance/v1", "port": a.port, "run": spec["run"],
           "date": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "commit": head or None,
           "harness_python": platform.python_version(), "errors": errors[:10], "rng_check": rng,
           "spec": "docs/specs/cda-v15.spec.md (v15)", "record_sha256": V["controls"]["sha256"],
           "draw_level": {"runs": len(rows), "mismatches": len(draw_bad), "first_mismatches": draw_bad[:10]},
           "replay": {"streams": len(ss), "mismatches": len(replay_bad), "first_mismatches": replay_bad[:10]}}
    rng_ok = rng is None or rng["exit"] == 0
    rep["verdict"] = ("ERROR" if errors else "PASS" if not draw_bad and not replay_bad and rng_ok else "MISMATCH")
    text = json.dumps(rep, indent=1, sort_keys=True)
    if a.report:
        with open(a.report, "w") as f:
            f.write(text + "\n")
    print(text)
    return 0 if rep["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
