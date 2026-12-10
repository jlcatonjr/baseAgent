"""T1-3: the trace exporter's transform and its output guard (synthetic streams only)."""
import importlib.util
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "experiments", "harness"))
spec = importlib.util.spec_from_file_location("exporter", os.path.join(ROOT, "experiments/harness/exp1_trace_export.py"))
X = importlib.util.module_from_spec(spec)
spec.loader.exec_module(X)

STREAM = [
    {"k": "start", "e": 0, "arm": {"label": "ZI-C", "policy": "zi"}, "world": "symmetric", "Q": None, "grid_step": 5,
     "seed": 7, "periods": 2, "code": {}},
    {"k": "pstart", "e": 1, "p": 0},
    {"k": "opp", "e": 2, "p": 0, "t": 0, "o": "trade", "tr": {"price": 60, "buyer": 1, "seller": 4}},
    {"k": "opp", "e": 3, "p": 0, "t": 2, "o": "stand"},
    {"k": "opp", "e": 4, "p": 0, "t": 3, "o": "trade", "tr": {"price": 70, "buyer": 2, "seller": 5}},
    {"k": "pend", "e": 5, "p": 0, "ticks": 4, "trades": 2},
    {"k": "pstart", "e": 6, "p": 1},
    {"k": "opp", "e": 7, "p": 1, "t": 1, "o": "trade", "tr": {"price": 65, "buyer": 1, "seller": 5}},
    {"k": "pend", "e": 8, "p": 1, "ticks": 3, "trades": 1},
    {"k": "pstart", "e": 9, "p": 2},
    {"k": "pend", "e": 10, "p": 2, "ticks": 5, "trades": 0},
    {"k": "end", "e": 11, "wealth": {}},
]


def test_transform():
    t = X.to_trace(STREAM, "x")
    assert t["schema"] == "baseagent-trace/v1" and t["seed"] == 7
    assert [e["t"] for e in t["events"]] == [0, 3, 5]             # period 1's turn 1 follows period 0's 4 ticks
    assert t["series"]["trades"] == [2, 1, 0]
    assert t["series"]["mean_price"] == [65.0, 65.0, None]
    assert [f["t"] for f in t["frames"]] == [0, 1, 2]


def test_the_trace_passes_the_check_runner(tmp_path):
    p = tmp_path / "x.trace.json"
    p.write_text(json.dumps(X.to_trace(STREAM, "x")))
    r = subprocess.run([sys.executable, "-m", "baseagent.checks.trace", str(p)], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_output_inside_the_repository_is_refused():
    assert X.main(["--out", os.path.join(ROOT, "tmp", "traces")]) == 2
    assert X.main(["--out", ROOT]) == 2
