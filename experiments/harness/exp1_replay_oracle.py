"""exp1_replay_oracle.py: check a candidate implementation against Experiment 1's control record (plan item T0-3).

Two checks, both offline:
  (a) draw-level: re-run control runs from their seeds; each run's event stream, with its `start` event's `code` set to
      the code identity recorded with the controls, must hash to the recorded trace_sha;
  (b) replay: every saved event stream (results/events_v15/) is replayed from its recorded decisions; the replayed
      stream, with the same substitution, must hash to the saved stream's own hash.

Why the substitution: the start event carries the code identity (ac_sim.py, `emit('start', ..., code=CODE_ID)`), so
every candidate other than the recorded code changes the trace hash by construction. Putting the recorded identity back
compares everything else, which is the science: the draws, the decisions, the trades and their order.

Inputs (allowlist, fail-closed; decision D9): results/controls_v15_runs.jsonl.gz and results/events_v15/*.jsonl.gz,
and only rows whose arm is a non-LLM control arm in the v15 configuration. Pilot, screens, final and LLM-arm records
are refused.

The reference candidate `v0.1.0` is built in a scratch directory outside the repository: baseAgent from
`git archive v0.1.0`, beside copies of Experiment 1's science files, each checked by sha256 against the identity
recorded with the controls. Workers run with sockets blocked and credential-like environment variables removed.

    python experiments/harness/exp1_replay_oracle.py --workdir /tmp/x --per-cell 3 --replay --report /tmp/x/report.json
    python experiments/harness/exp1_replay_oracle.py --workdir /tmp/x --all --replay
    python experiments/harness/exp1_replay_oracle.py --workdir /tmp/x --per-cell 3 --replay --candidate /path/to/tree

A candidate tree has Experiment 1's layout (sim/ac_sim.py exposing run_one and replay_run, config/, baseAgent/). Its
files are not checked against the record: a candidate is expected to differ in code, and only its streams are judged.

Exit status: 0 zero mismatches; 1 a mismatch; 2 a refused input or a setup failure.
"""
import argparse
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from multiprocessing import get_context

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
E1 = os.path.join(REPO, "Projects", "AgenticCapital", "experiment1")
VERSION = "v15"
CONTROLS = os.path.join(E1, "results", f"controls_{VERSION}_runs.jsonl.gz")
EVENTS = os.path.join(E1, "results", f"events_{VERSION}")
CONFIG = os.path.join(E1, "config", f"experiment1_{VERSION}.json")
REFUSED = re.compile(r"pilot|screen|final|llm", re.I)
SCIENCE = {"ac_sim": "sim/ac_sim.py", "prompts": "sim/prompts.py", "config": f"config/experiment1_{VERSION}.json"}
_ENC = json.JSONEncoder(sort_keys=True, separators=(",", ":"))   # ac_sim's canonical encoder (ac_sim.py:136)


class Refused(Exception):
    pass


def canon_sha(events):
    return hashlib.sha256(_ENC.encode(events).encode()).hexdigest()


def substituted_sha(events, code):
    ev = list(events)
    ev[0] = dict(ev[0], code=code)
    return canon_sha(ev)


def _sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _allowed(path):
    rel = os.path.relpath(os.path.realpath(path), os.path.realpath(E1))
    if REFUSED.search(rel) or not (rel == os.path.relpath(CONTROLS, E1) or
                                   (rel.startswith(os.path.relpath(EVENTS, E1) + os.sep) and rel.endswith(".jsonl.gz"))):
        raise Refused(f"input outside the allowlist: {rel}")
    return path


def control_arms():
    arms = json.load(open(CONFIG))["arms"]
    return {k for k, v in arms.items() if v.get("policy") != "llm"}


def load_controls(arms):
    rows = []
    with gzip.open(_allowed(CONTROLS), "rt") as f:
        for line in f:
            r = json.loads(line)
            label = r["arm"] if isinstance(r["arm"], str) else r["arm"].get("label")
            if label not in arms:
                raise Refused(f"a non-control arm in the control record: {label}")
            rows.append({k: r[k] for k in ("world", "arm", "Q", "seed", "grid_step", "trace_sha")})
    return rows


def load_streams(arms):
    out = []
    for name in sorted(os.listdir(EVENTS)):
        p = _allowed(os.path.join(EVENTS, name))
        with gzip.open(p, "rt") as f:
            ev = [json.loads(line) for line in f]
        arm = ev[0]["arm"]
        label = arm if isinstance(arm, str) else arm.get("label")
        if ev[0].get("k") != "start" or label not in arms or (not isinstance(arm, str) and arm.get("policy") == "llm"):
            raise Refused(f"not a control-arm stream: {name}")
        out.append((name, ev))
    return out


def recorded_code(streams):
    codes = {_ENC.encode(ev[0]["code"]) for _, ev in streams}
    if len(codes) != 1:
        raise Refused(f"the saved streams carry {len(codes)} different code identities")
    return json.loads(codes.pop())


def build_reference(workdir, code):
    """baseAgent at v0.1.0 (git archive) beside copies of the science files, checked against the recorded identity."""
    w, r = os.path.realpath(workdir), os.path.realpath(REPO)
    if w == r or w.startswith(r + os.sep):
        raise Refused("the work directory must be outside the repository")
    root = os.path.join(workdir, "experiment1")
    if os.path.exists(root):
        shutil.rmtree(root)
    os.makedirs(os.path.join(root, "baseAgent"))
    tag = subprocess.run(["git", "-C", REPO, "rev-parse", "v0.1.0^{commit}"], capture_output=True, text=True, check=True)
    if tag.stdout.strip() != code["harness_commit"]:
        raise Refused(f"v0.1.0 is {tag.stdout.strip()[:12]}, the record's harness is {code['harness_commit'][:12]}")
    arch = subprocess.run(["git", "-C", REPO, "archive", "--format=tar", "v0.1.0"], capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(arch.stdout)) as t:
        t.extractall(os.path.join(root, "baseAgent"), filter="data") if sys.version_info >= (3, 12) else \
            t.extractall(os.path.join(root, "baseAgent"))
    for part in ("harness_files", "production_files"):
        for rel, h in code[part].items():
            if _sha(os.path.join(root, "baseAgent", rel)) != h:
                raise Refused(f"v0.1.0's {rel} differs from the recorded identity")
    os.makedirs(os.path.join(root, "sim")); os.makedirs(os.path.join(root, "config"))
    for name in os.listdir(os.path.join(E1, "sim")):
        if name.endswith(".py"):
            shutil.copy2(os.path.join(E1, "sim", name), os.path.join(root, "sim", name))
    shutil.copy2(CONFIG, os.path.join(root, "config", os.path.basename(CONFIG)))
    for part, rel in SCIENCE.items():
        if _sha(os.path.join(root, rel)) != code[part]:
            raise Refused(f"{rel} differs from the recorded identity ({part})")
    for m, h in code["sim_modules"].items():
        if _sha(os.path.join(root, "sim", m)) != h:
            raise Refused(f"sim/{m} differs from the recorded identity")
    return root


# ------------------------------------------------------------------------------------------------ workers
_S = None
_CODE = None


def _init(root, code):
    """Each worker: no sockets, no credential-like variables, the candidate's ac_sim on the path."""
    import socket
    def _blocked(*a, **k):
        raise OSError("network access is blocked in the replay oracle")
    socket.socket = _blocked; socket.create_connection = _blocked
    for k in list(os.environ):
        if re.search(r"KEY|TOKEN|SECRET|PASSWORD|OPENROUTER|ANTHROPIC|OPENAI", k, re.I):
            del os.environ[k]
    global _S, _CODE
    sys.path.insert(0, os.path.join(root, "sim"))
    import ac_sim
    _S, _CODE = ac_sim, code


def _draw(row):
    """A candidate's exception counts as a mismatch, reported as text (its class may not unpickle in the parent)."""
    try:
        res = _S.run_one(row["world"], row["arm"], row["Q"], row["seed"], record=True, grid_step=row["grid_step"])
        return row, substituted_sha(res["events"], _CODE), None
    except Exception as e:                              # noqa: BLE001
        return row, None, f"{type(e).__name__}: {e}"[:300]


def _replay(item):
    name, ev = item
    ev = list(ev); ev[0] = dict(ev[0], code=_S.CODE_ID)      # the candidate's own identity, so replay_run accepts it
    try:
        res = _S.replay_run(ev)
        return name, substituted_sha(res["events"], _CODE), None
    except Exception as e:                              # noqa: BLE001  (e.g. ReplayMismatch: an event differed)
        return name, None, f"{type(e).__name__}: {e}"[:300]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--workdir", required=True, help="scratch directory outside the repository")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--per-cell", type=int, help="the first N control seeds of every cell")
    g.add_argument("--all", action="store_true", help="every control run")
    ap.add_argument("--replay", action="store_true", help="also replay every saved stream")
    ap.add_argument("--candidate", help="judge this tree instead of the v0.1.0 reference (outside the repository)")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--report", help="write the JSON report here")
    a = ap.parse_args(argv)
    try:
        arms = control_arms()
        rows = load_controls(arms)
        streams = load_streams(arms)
        code = recorded_code(streams)
        if a.candidate:
            root = os.path.realpath(a.candidate)
            if root == os.path.realpath(REPO) or root.startswith(os.path.realpath(REPO) + os.sep):
                raise Refused("the candidate tree must be outside the repository")
            if not os.path.isfile(os.path.join(root, "sim", "ac_sim.py")):
                raise Refused("the candidate tree has no sim/ac_sim.py")
        else:
            root = build_reference(os.path.abspath(a.workdir), code)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    if a.per_cell:
        seen, pick = {}, []
        for r in rows:
            k = (r["world"], r["arm"], r["Q"], r["grid_step"])
            if seen.get(k, 0) < a.per_cell:
                seen[k] = seen.get(k, 0) + 1; pick.append(r)
        rows = pick
    report = {"schema": "exp1-replay-oracle/v1",
              "candidate": "a candidate tree (--candidate)" if a.candidate else "v0.1.0 (git archive) + Experiment 1 science files",
              "record": f"controls_{VERSION}", "harness_commit": code["harness_commit"],
              "inputs": {os.path.relpath(CONTROLS, E1): _sha(CONTROLS)}, "draw_level": {}, "replay": {}}
    with get_context("spawn").Pool(a.jobs, initializer=_init, initargs=(root, code)) as pool:
        mism = [{"world": r["world"], "arm": r["arm"], "Q": r["Q"], "seed": r["seed"], "grid_step": r["grid_step"],
                 **({"error": err} if err else {})}
                for r, h, err in pool.imap_unordered(_draw, rows, chunksize=8) if h != r["trace_sha"]]
        report["draw_level"] = {"runs": len(rows), "mismatches": len(mism), "first_mismatches": mism[:20]}
        if a.replay:
            want = {n: substituted_sha(ev, code) for n, ev in streams}
            bad = [dict(stream=n, **({"error": err} if err else {}))
                   for n, h, err in pool.imap_unordered(_replay, streams) if h != want[n]]
            report["replay"] = {"streams": len(streams), "mismatches": len(bad), "first_mismatches": bad[:20]}
    ok = not report["draw_level"]["mismatches"] and not report["replay"].get("mismatches")
    report["verdict"] = "PASS" if ok else "MISMATCH"
    text = json.dumps(report, indent=1, sort_keys=True)
    if a.report:
        with open(a.report, "w") as f:
            f.write(text + "\n")
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
