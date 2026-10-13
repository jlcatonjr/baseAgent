"""cda_v15_conformance.py: models/cda against Experiment 1's control record, at both conformance levels
(docs/specs/cda-v15.spec.md §10; plan items T2-10 and, for the first evidence, T2-1 to T2-3).

  replay      every saved stream (132) must equal the stream models.cda.v15.run produces (canonical hash);
              for rule-based arms the recorded decisions are the rules' own, so regeneration is replay.
  draw level  every control run (44,000) must hash to its recorded trace_sha once start.code is the identity
              recorded with the controls (vectors.json).

Runs only baseAgent's own code; reads only the control record pinned by docs/specs/cda-v15-vectors/vectors.json (its
sha256 is checked; decision D9). Offline.

    python experiments/harness/cda_v15_conformance.py [--per-cell N] [--report PATH] [--jobs N]
Exit 0: zero mismatches; 1: a mismatch; 2: the record does not match vectors.json.
"""
import argparse
import gzip
import hashlib
import json
import os
import sys
from multiprocessing import get_context

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)
VECTORS = os.path.join(REPO, "docs/specs/cda-v15-vectors/vectors.json")


def _draw(args):
    from models.cda import v15
    row, code = args
    ev = v15.run(row["world"], row["arm"], row["Q"], row["seed"], row["grid_step"])
    return row, v15.recorded_sha(ev, code) == row["trace_sha"]


def _replay(s):
    from models.cda import v15
    ev = v15.run(s["world"], s["arm"], s["Q"], s["seed"], s["grid_step"])
    return s["file"], v15.canonical_sha(ev) == s["canonical_sha"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--per-cell", type=int, help="only the first N runs of every cell")
    ap.add_argument("--report")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    a = ap.parse_args(argv)
    with open(VECTORS) as f:
        V = json.load(f)
    path = os.path.join(REPO, V["controls"]["file"])
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    if digest != V["controls"]["sha256"]:
        print("REFUSED: the control record does not match vectors.json", file=sys.stderr)
        return 2
    keys = V["controls"]["fields"]
    with gzip.open(path, "rt") as f:
        rows = [{k: r[k] for k in keys} for r in map(json.loads, f)]
    if a.per_cell:
        seen, pick = {}, []
        for r in rows:
            k = (r["world"], r["arm"], r["Q"], r["grid_step"])
            if seen.get(k, 0) < a.per_cell:
                seen[k] = seen.get(k, 0) + 1
                pick.append(r)
        rows = pick
    code = V["recorded_code_identity"]
    with get_context("spawn").Pool(a.jobs) as pool:
        bad_draw = [{k: r[k] for k in ("world", "arm", "Q", "seed", "grid_step")}
                    for r, ok in pool.imap_unordered(_draw, [(r, code) for r in rows], chunksize=16) if not ok]
        bad_replay = [f for f, ok in pool.imap_unordered(_replay, V["saved_streams"]) if not ok]
    rep = {"schema": "cda-v15-conformance/v1", "candidate": "models.cda.v15 (CDAMarketModel, institution kevin_cda)",
           "spec": "docs/specs/cda-v15.spec.md (v15)", "record": V["controls"]["file"],
           "record_sha256": V["controls"]["sha256"],
           "draw_level": {"runs": len(rows), "mismatches": len(bad_draw), "first_mismatches": bad_draw[:20]},
           "replay": {"streams": len(V["saved_streams"]), "mismatches": len(bad_replay),
                      "first_mismatches": bad_replay[:20]}}
    rep["verdict"] = "PASS" if not bad_draw and not bad_replay else "MISMATCH"
    text = json.dumps(rep, indent=1, sort_keys=True)
    if a.report:
        with open(a.report, "w") as f:
            f.write(text + "\n")
    print(text)
    return 0 if rep["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
