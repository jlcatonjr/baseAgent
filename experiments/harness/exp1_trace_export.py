"""exp1_trace_export.py: export Experiment 1's saved control streams as baseagent-trace/v1 (plan item T1-3).

Each saved stream (results/events_v15/*.jsonl.gz) becomes one trace that baseAgent's viewer (viz/index.html) and check
runner (`python -m baseagent.checks.trace`) accept:
  frames  one per period (t = the period index), with scalars trades, mean_price and ticks;
  series  the same three, aligned to the frames;
  events  one per trade: t is the turn counted across the run (each period's turns follow the last period's),
          kind "trade", and the period, turn, price, buyer and seller.

Read-only. The inputs are the replay oracle's allowlist (control-arm streams only; decision D9); the output directory
must be outside the repository, and exports are not to be published before John and Kevin release the results.

    python experiments/harness/exp1_trace_export.py --out /tmp/traces            # every saved stream
    python experiments/harness/exp1_trace_export.py --out /tmp/traces --check    # and validate each with the runner
"""
import argparse
import gzip
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import exp1_replay_oracle as O  # noqa: E402  (the allowlist and the control-arm check)


def to_trace(events, name):
    start = events[0]
    if start.get("k") != "start":
        raise O.Refused(f"{name}: the first event is not a start event")
    arm = start["arm"]["label"] if isinstance(start["arm"], dict) else start["arm"]
    frames, trades, offset, ticks = [], [], 0, {}
    for e in events:
        if e["k"] == "opp" and e.get("o") == "trade":
            tr = e["tr"]
            trades.append({"t": offset + e["t"], "kind": "trade", "period": e["p"], "turn": e["t"], "price": tr["price"],
                           "buyer": tr["buyer"], "seller": tr["seller"]})
        elif e["k"] == "pend":
            ticks[e["p"]] = e["ticks"]
            offset += e["ticks"]
    for p in sorted(ticks):
        prices = [x["price"] for x in trades if x["period"] == p]
        frames.append({"t": p, "scalars": {"trades": len(prices), "ticks": ticks[p],
                                            "mean_price": (sum(prices) / len(prices)) if prices else None}})
    series = {k: [f["scalars"][k] for f in frames] for k in ("trades", "mean_price", "ticks")}
    return {"schema": "baseagent-trace/v1",
            "model": f"agenticcapital-experiment1 {arm} {start['world']} Q={start['Q']} grid={start['grid_step']}",
            "seed": start["seed"], "frames": frames, "series": series, "events": trades}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, help="output directory, outside the repository")
    ap.add_argument("--check", action="store_true", help="validate every trace with python -m baseagent.checks.trace")
    a = ap.parse_args(argv)
    out = os.path.realpath(a.out)
    repo = os.path.realpath(O.REPO)
    if out == repo or out.startswith(repo + os.sep):
        print("REFUSED: the output directory must be outside the repository", file=sys.stderr)
        return 2
    try:
        streams = O.load_streams(O.control_arms())
    except O.Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    os.makedirs(out, exist_ok=True)
    bad = 0
    for name, ev in streams:
        path = os.path.join(out, name.replace(".jsonl.gz", ".trace.json"))
        with open(path, "w") as f:
            json.dump(to_trace(ev, name), f, separators=(",", ":"))
        if a.check:
            r = subprocess.run([sys.executable, "-m", "baseagent.checks.trace", path], cwd=O.REPO, capture_output=True,
                               text=True)
            if r.returncode != 0:
                bad += 1
                print(f"FAIL {name}: {r.stdout.strip()[:300]}", file=sys.stderr)
    print(json.dumps({"exported": len(streams), "check_failures": bad if a.check else None}))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
