"""T1-6: the v15 specification's vectors and its event table, checked against the recorded control streams."""
import gzip
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VEC = os.path.join(ROOT, "docs/specs/cda-v15-vectors")
sys.path.insert(0, VEC)
import make_vectors as M  # noqa: E402

# docs/specs/cda-v15.spec.md §8: required and optional fields of each event kind (besides e and k)
TABLE = {
    "start": ({"world", "arm", "Q", "seed", "periods", "grid_step", "descending", "code"}, {"run"}),
    "pstart": ({"p"}, set()),
    "turn": ({"p", "t", "order"}, set()),
    "opp": ({"oid", "p", "t", "s", "a", "bk", "n", "d", "who", "r", "q", "o"}, {"st", "llm", "tr", "x"}),
    "book": ({"p", "t", "s", "a", "price", "when"}, set()),
    "pend": ({"p", "stop", "ticks", "bk", "expired", "trades"}, set()),
    "end": ({"wealth"}, set()),
}


def test_vectors_regenerate():
    r = subprocess.run([sys.executable, os.path.join(VEC, "make_vectors.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_every_recorded_event_matches_the_spec_table():
    v = json.load(open(os.path.join(VEC, "vectors.json")))
    kinds = set()
    for s in v["saved_streams"]:
        with gzip.open(os.path.join(ROOT, s["file"]), "rt") as f:
            ev = [json.loads(x) for x in f]
        assert M.canonical_sha(ev) == s["canonical_sha"]
        for i, e in enumerate(ev):
            assert e["e"] == i
            req, opt = TABLE[e["k"]]
            keys = set(e) - {"e", "k"}
            assert req <= keys <= req | opt, (s["file"], e["k"], keys ^ req)
            if e["k"] == "opp":
                assert e["o"] in ("trade", "stand", "ignore", None)
                assert ("tr" in e) == (e["o"] == "trade") and ("x" in e) == (e["o"] == "stand")
                assert ("st" in e) == (e["k"] == "opp" and ev[0]["arm"]["policy"] in ("zip", "gd"))
            if e["k"] == "pend":
                assert e["stop"] in ("turn_limit", "quiet", "capacity")
            if e["k"] == "book":
                assert e["when"] in ("turn", "end") and ((e["t"] is None) == (e["when"] == "end"))
            kinds.add(e["k"])
        assert ev[0]["k"] == "start" and ev[-1]["k"] == "end" and len(ev[-1]["wealth"]) == 30
    assert kinds == set(TABLE)


def test_canonical_hash_ignores_only_the_code_identity():
    ev = [{"e": 0, "k": "start", "code": {"a": 1}}, {"e": 1, "k": "end", "wealth": [100]}]
    other = [dict(ev[0], code={"b": 2}), ev[1]]
    assert M.canonical_sha(ev) == M.canonical_sha(other) != M.sha_events(ev)
