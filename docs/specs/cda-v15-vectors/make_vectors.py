"""Derive the v15 specification's test vectors from Experiment 1's recorded control runs (plan item T1-6).

    python3 docs/specs/cda-v15-vectors/make_vectors.py            # write vectors.json
    python3 docs/specs/cda-v15-vectors/make_vectors.py --check    # exit 1 unless it regenerates byte-identically

No simulation runs: the vectors are the record made at v0.1.0 (commit 281a8de), transformed. Inputs are only the
control-arm record (results/controls_v15_runs.jsonl.gz and results/events_v15/*.jsonl.gz); anything else is refused
(decision D9). The output, vectors.json, pins the record (the control-run file by sha256 and run count; ports read
world, arm, Q, seed, grid_step, n_events and trace_sha from it), gives the recorded code identity a port substitutes
into its start event, and lists the 132 saved streams: each file's sha256, its recorded trace_sha (checked here to
equal the hash of the saved stream) and its canonical hash (the stream with start.code set to null).
"""
import gzip
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
E1 = os.path.join(REPO, "Projects", "AgenticCapital", "experiment1")
CONTROLS = os.path.join(E1, "results", "controls_v15_runs.jsonl.gz")
EVENTS = os.path.join(E1, "results", "events_v15")
CONFIG = os.path.join(E1, "config", "experiment1_v15.json")
_ENC = json.JSONEncoder(sort_keys=True, separators=(",", ":"))   # the v15 canonical encoding (spec §8)


def sha_events(events):
    return hashlib.sha256(_ENC.encode(events).encode()).hexdigest()


def canonical_sha(events):
    ev = list(events); ev[0] = dict(ev[0], code=None)
    return sha_events(ev)


def _control_arms():
    return {k for k, v in json.load(open(CONFIG))["arms"].items() if v.get("policy") != "llm"}


def _label(arm):
    return arm if isinstance(arm, str) else arm.get("label")


def build():
    arms = _control_arms()
    rows = []
    with gzip.open(CONTROLS, "rt") as f:
        for line in f:
            r = json.loads(line)
            if _label(r["arm"]) not in arms:
                raise SystemExit(f"REFUSED: a non-control arm in the control record: {_label(r['arm'])}")
            rows.append({k: r[k] for k in ("world", "arm", "Q", "seed", "grid_step", "n_events", "trace_sha")})
    rows.sort(key=lambda r: (r["world"], r["arm"], -1 if r["Q"] is None else r["Q"], r["grid_step"], r["seed"]))
    by_key = {(r["world"], r["arm"], r["Q"], r["grid_step"], r["seed"]): r for r in rows}
    streams, code = [], None
    for name in sorted(os.listdir(EVENTS)):
        if re.search(r"pilot|screen|final|llm", name, re.I) or not name.endswith(".jsonl.gz"):
            raise SystemExit(f"REFUSED: {name}")
        raw = open(os.path.join(EVENTS, name), "rb").read()
        ev = [json.loads(x) for x in gzip.decompress(raw).decode().splitlines()]
        s = ev[0]
        if _label(s["arm"]) not in arms:
            raise SystemExit(f"REFUSED: not a control-arm stream: {name}")
        c = _ENC.encode(s["code"])
        if code is None:
            code = c
        elif c != code:
            raise SystemExit("the saved streams carry different code identities")
        row = by_key[(s["world"], _label(s["arm"]), s["Q"], s["grid_step"], s["seed"])]
        if sha_events(ev) != row["trace_sha"] or len(ev) != row["n_events"]:
            raise SystemExit(f"{name}: the saved stream does not hash to its recorded trace_sha")
        streams.append({"file": f"Projects/AgenticCapital/experiment1/results/events_v15/{name}",
                        "file_sha256": hashlib.sha256(raw).hexdigest(), "world": s["world"], "arm": _label(s["arm"]),
                        "Q": s["Q"], "seed": s["seed"], "grid_step": s["grid_step"], "n_events": len(ev),
                        "trace_sha": row["trace_sha"], "canonical_sha": canonical_sha(ev)})
    vectors = {"schema": "baseagent-cda-v15-vectors/v1", "spec": "docs/specs/cda-v15.spec.md",
               "record": "Experiment 1 configuration v15, control arms, made at v0.1.0 (281a8de)",
               "controls": {"file": "Projects/AgenticCapital/experiment1/results/controls_v15_runs.jsonl.gz",
                            "sha256": hashlib.sha256(open(CONTROLS, "rb").read()).hexdigest(), "runs": len(rows),
                            "fields": ["world", "arm", "Q", "seed", "grid_step", "n_events", "trace_sha"]},
               "recorded_code_identity": json.loads(code),
               "saved_streams": streams}
    return json.dumps(vectors, indent=1, sort_keys=True) + "\n"


def main():
    vec = build()
    out_vec = os.path.join(HERE, "vectors.json")
    if "--check" in sys.argv:
        ok = os.path.exists(out_vec) and open(out_vec).read() == vec
        print("vectors:", "regenerate byte-identically" if ok else "DIFFER")
        sys.exit(0 if ok else 1)
    open(out_vec, "w").write(vec)
    print("wrote vectors.json; every saved stream hashes to its record")


if __name__ == "__main__":
    main()
