#!/usr/bin/env python3
"""T3-1 acceptance (offline, zero spend): Experiment 1's 0.2 driver (`sim/ac_sim02.py`, on models/cda) against the record
and against the 0.1 driver at v0.1.0.

Two checks, both in a scratch directory OUTSIDE any git repository, from COMMITTED content (`git archive`; with
`--uncommitted` the working tree's files instead, for development only):

  * oracle: the replay oracle (T0-3, `exp1_replay_oracle.py`, unchanged) judges the 0.2 driver as a candidate tree: every
    control run re-run from its seed must hash to its recorded trace_sha once the start event carries the recorded code
    identity, and every saved stream must replay to its own hash. The candidate tree is `<scratch>/candidate/`: an
    export of this repository's 0.2 files (`tree/`) and `sim/ac_sim.py`, a three-line shim that imports `run_one`,
    `replay_run` and `CODE_ID` from the exported `ac_sim02.py` (the oracle imports a candidate's `sim/ac_sim.py`).
  * scripted: for the LLM arms LLM-A, LLM-B and LLM-B-U, scripted runs (a scripted backend; nothing leaves the machine;
    no key is read) are journaled by Kevin's `ac_sim.py` at v0.1.0 in client custody (`MediatedClient`) and by the 0.2
    driver in endowment custody (`endowment_custody`, T2-5). Scenarios per arm: `full` (two periods, two provider
    timeouts), `stop` (a process stop during call 100, resumed from the journal and finalized), `budget` (a per-trader
    budget of 2 exhausted by failed attempts, live and again after resumption), `capped` (the steep world, Q=5 and the
    menu descending) and `trading` (the lopsided world); the last two reply with pseudo-random options, so that quotes
    cross, trades happen and fills are booked at turns and at period end. Accepted when every journal is equal record by record after removing `wall`, `latency_ms` and the
    start event's code identity, and the rendered prompts (every prompt text by its hash) are byte-identical.

Each export runs in its own subprocess (`python -I`, a clean environment, cwd the scratch directory), so this
repository's own packages cannot shadow the exported copy.

Usage:
  python experiments/harness/t31_driver_acceptance.py scripted [--workdir DIR] [--keep] [--uncommitted]
  python experiments/harness/t31_driver_acceptance.py oracle (--per-cell N | --all) [--workdir DIR] [--keep] [--uncommitted]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[2]
KEVIN = "Projects/AgenticCapital/experiment1"
SELF = "experiments/harness/t31_driver_acceptance.py"
ORACLE = REPO / "experiments" / "harness" / "exp1_replay_oracle.py"
# what Kevin's ac_sim.py imports from the harness at v0.1.0 (as t25_custody_equivalence.py exports it)
V01_HARNESS = ("augment", "baseagent", "models", "experiments/agenticcapital_production",
               "experiments/harness/llm_uniformity.json", "experiments/harness/uniformity_policy_pin.py")
# what the 0.2 driver imports, in the repository's layout
V02_PATHS = ("augment", "baseagent", "models", "experiments/agenticcapital_production",
             "experiments/harness/llm_uniformity.json", "experiments/harness/uniformity_policy_pin.py",
             # 0.2.3: the manifest's reasoning_reporting evidence, which the 0.2 identity now hashes (v02_data_files)
             "experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe.json.gz",
             "experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe_gemini-int31.json.gz",
             f"{KEVIN}/sim", f"{KEVIN}/config")
DROP_KEYS = ("wall", "latency_ms")
BIG = 10 ** 6                                    # a per-trader budget that never binds (full, stop, capped)
ARMS = ("LLM-A", "LLM-B", "LLM-B-U")
SCENARIOS = ("full", "stop", "budget", "capped", "trading")
SHIM = ("import os, sys\n"
        "sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tree', "
        "'Projects', 'AgenticCapital', 'experiment1', 'sim'))\n"
        "from ac_sim02 import run_one, replay_run, CODE_ID  # noqa: E402,F401  (the 0.2 driver, T3-1)\n")


# ------------------------------------------------------------------------------------------------ the scripted backend
# Shared with tests/test_ac_sim02.py (one scripted backend for the fast tests and the acceptance runs).
PROFILE = {"provider": "scripted", "slug": "test-backend", "temperature": 1.0, "max_tokens": 8}


def n_options(prompt):
    return sum(1 for line in prompt.splitlines() if line[:1].isdigit() and ": " in line)


class Crash(BaseException):
    """A process stop (not an Exception, so nothing catches it)."""


class Script:
    """Kevin's ScriptBackend (test_ac_sim.py): a reply by a rule on the prompt's hash; listed calls time out, or stop the
    process (Crash). With `trading`, a usable reply is a pseudo-random option (by prompt and call number), so that
    quotes cross, trades happen and fills are booked."""
    KINDS = ["ok", "ok", "ok", "refuse", "ok", "garbage", "ok", "empty", "ok", "range"]

    def __init__(self, fail=(), crash=(), trading=False):
        self.calls = 0; self.fail = set(fail); self.crash = set(crash); self.trading = trading

    def answer(self, prompt):
        self.calls += 1
        if self.calls in self.crash:
            raise Crash()
        if self.calls in self.fail:
            raise TimeoutError("provider timeout")
        h = int(hashlib.sha256(f"{prompt}{self.calls if self.trading else ''}".encode()).hexdigest(), 16)
        kind = self.KINDS[h % len(self.KINDS)]
        n = n_options(prompt)
        if self.trading and kind == "ok":
            return str(1 + (h // 7) % n)
        return {"ok": str(n // 3), "refuse": "I can't help with trading decisions.", "garbage": "bid 55 please",
                "empty": "   ", "range": str(n + 4)}[kind]


# ------------------------------------------------------------------------------------------------ child
def child(which: str, scratch: str, out: str) -> int:
    if which == "v01":
        sys.path.insert(0, os.path.join(scratch, "experiment1", "sim"))
        import ac_sim as S                                                  # noqa: E402  (Kevin's, at v0.1.0)
    else:
        sys.path.insert(0, os.path.join(scratch, "tree", KEVIN, "sim"))
        import ac_sim02 as S                                                # noqa: E402  (the 0.2 driver)
    from experiments.agenticcapital_production import decider as DC, journal as J   # noqa: E402

    profile = PROFILE

    def client(backend, budget):
        if which == "v01":
            return DC.MediatedClient(backend, profile, budget=budget)       # client custody (0.1)
        c, _manager = DC.endowment_custody(backend, profile, budget=budget)  # endowment custody (0.2, T2-5)
        return c

    prompts, summary = {}, {}
    for label in ARMS:
        arm = S.llm_arm(label, profile)
        d = os.path.join(out, label); os.makedirs(d)

        def keep(res, scen):
            prompts.update(res["prompts"] or {})
            summary[f"{label}/{scen}"] = dict(
                {k: res[k] for k in ("opportunities", "usable", "no_quote", "model_calls", "quotes", "late_bookings",
                                     "violations", "wealth", "periods")},
                trades=sum(p["trades"] for p in res["periods"]), measures=S.run_measures(res))
        p = os.path.join(d, "full.jsonl"); j = J.Journal(p)
        try:
            keep(S.run_one("symmetric", arm, None, 5, periods=2, client=client(Script(fail={7, 30}), BIG), journal=j),
                 "full")
        finally:
            j.close()
        p = os.path.join(d, "stop.jsonl"); j = J.Journal(p)
        try:
            S.run_one("symmetric", arm, None, 5, periods=2, client=client(Script(crash={100}), BIG), journal=j)
            raise AssertionError("expected the simulated process stop")
        except Crash:
            pass
        finally:
            j.close()
        keep(J.resume_from_journal(p, client(Script(), BIG)), "stop")
        keep(J.finalize_journal(p)[0], "stop-finalized")
        p = os.path.join(d, "budget.jsonl"); j = J.Journal(p)
        try:
            S.run_one("symmetric", arm, None, 5, periods=1, client=client(Script(fail={1, 2, 3}), 2), journal=j)
            raise AssertionError("expected an infrastructure halt")
        except DC.InfrastructureInterrupt:
            pass
        finally:
            j.close()
        try:
            J.resume_from_journal(p, client(Script(), 2))
            raise AssertionError("expected the per-trader budget to stop the resumed run")
        except DC.InfrastructureInterrupt as stop:
            assert all(a["kind"] == "rate-limited" for a in stop.pending["att"]), stop.pending
        p = os.path.join(d, "capped.jsonl"); j = J.Journal(p)
        try:
            keep(S.run_one("steep", arm, 5, 11, periods=3, descending=True,
                           client=client(Script(fail={3}, trading=True), BIG), journal=j), "capped")
        finally:
            j.close()
        p = os.path.join(d, "trading.jsonl"); j = J.Journal(p)
        try:
            keep(S.run_one("lopsided", arm, None, 7, periods=3, client=client(Script(fail={11}, trading=True), BIG),
                           journal=j), "trading")
        finally:
            j.close()
    with open(os.path.join(out, "prompts.json"), "w") as f:
        json.dump(prompts, f, sort_keys=True)
    with open(os.path.join(out, "summary.json"), "w") as f:
        json.dump(summary, f, sort_keys=True)
    return 0


# ------------------------------------------------------------------------------------------------ parent
def normalize(path: pathlib.Path) -> list:
    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k, v in x.items() if k not in DROP_KEYS}
        if isinstance(x, list):
            return [strip(v) for v in x]
        return x
    recs = []
    for line in path.read_text().splitlines():
        r = strip(json.loads(line))
        if r.get("k") == "start" and "j" not in r:
            r.pop("code", None)                                     # the code identity
        recs.append(r)
    return recs


def _extract(tree_ish: str, dest: pathlib.Path, paths=()) -> None:
    r = subprocess.run(["git", "-C", str(REPO), "archive", "--format=tar", tree_ish, *paths],
                       capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tf:
        tf.extractall(dest, filter="data")


def export_v01(dest: pathlib.Path, ref: str = "v0.1.0") -> None:
    """Kevin's experiment1 (without results/) at `ref`, with the harness it imports in experiment1/baseAgent."""
    exp = dest / "experiment1"; exp.mkdir(parents=True)
    names = subprocess.run(["git", "-C", str(REPO), "ls-tree", "--name-only", f"{ref}:{KEVIN}"], capture_output=True,
                           text=True, check=True).stdout.split()
    _extract(f"{ref}:{KEVIN}", exp, [n for n in names if n != "results"])
    ba = exp / "baseAgent"; ba.mkdir()
    _extract(ref, ba, V01_HARNESS)


def export_v02(dest: pathlib.Path, uncommitted: bool) -> None:
    """The 0.2 driver and what it imports, in the repository's layout, at HEAD (or the working tree)."""
    dest.mkdir(parents=True)
    if not uncommitted:
        _extract("HEAD", dest, V02_PATHS)
        return
    for rel in V02_PATHS:
        src = REPO / rel
        if src.is_dir():
            shutil.copytree(src, dest / rel, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest / rel)


def _scratch(workdir):
    scratch = pathlib.Path(tempfile.mkdtemp(prefix="t31-", dir=workdir))
    if subprocess.run(["git", "-C", str(scratch), "rev-parse"], capture_output=True).returncode == 0:
        shutil.rmtree(scratch, ignore_errors=True)
        raise SystemExit(f"{scratch} is inside a git repository; choose --workdir outside any repository")
    return scratch


def _env(scratch):
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(scratch), "LANG": "C.UTF-8"}


def scripted(a) -> dict:
    scratch = _scratch(a.workdir)
    try:
        if a.uncommitted:
            (scratch / SELF).parent.mkdir(parents=True); shutil.copy2(REPO / SELF, scratch / SELF)
        else:
            _extract("HEAD", scratch, (SELF,))
        export_v01(scratch / "v01")
        export_v02(scratch / "v02" / "tree", a.uncommitted)
        outs = {}
        for which in ("v01", "v02"):
            out = scratch / f"out-{which}"; out.mkdir()
            r = subprocess.run([sys.executable, "-I", str(scratch / SELF), "--child", which, str(scratch / which),
                                str(out)], cwd=scratch, env=_env(scratch), capture_output=True, text=True, timeout=3600)
            if r.returncode != 0:
                sys.stderr.write(r.stdout + r.stderr)
                raise SystemExit(f"T3-1 SCRIPTED: FAIL (the {which} child failed)")
            outs[which] = out
        rows, ok = [], True
        for label in ARMS:
            for scen in SCENARIOS:
                want = normalize(outs["v01"] / label / f"{scen}.jsonl")
                got = normalize(outs["v02"] / label / f"{scen}.jsonl")
                same = got == want
                ok &= same
                first = next((i for i, (x, y) in enumerate(zip(want, got)) if x != y), None)
                rows.append({"arm": label, "scenario": scen, "records": len(got), "records_v010": len(want),
                             "requests": sum(1 for r in got if r.get("j") == "req"),
                             "identical": same, **({} if same else {"first_difference": first})})
                print(f"{label:8s} {scen:7s} records {len(got):6d} vs v0.1.0 {len(want):6d}: "
                      f"{'IDENTICAL' if same else f'DIFFER (first at record {first})'}")
        p1 = json.loads((outs["v01"] / "prompts.json").read_text())
        p2 = json.loads((outs["v02"] / "prompts.json").read_text())
        same_prompts = p1 == p2 and all(hashlib.sha256(t.encode()).hexdigest() == h for h, t in p2.items())
        ok &= same_prompts
        s1 = json.loads((outs["v01"] / "summary.json").read_text())
        s2 = json.loads((outs["v02"] / "summary.json").read_text())
        ok &= s1 == s2
        print(f"prompts: {len(p2)} distinct texts from the 0.2 driver, {len(p1)} from v0.1.0: "
              f"{'BYTE-IDENTICAL' if same_prompts else 'DIFFER'}; result summaries {'equal' if s1 == s2 else 'DIFFER'}")
        print(f"T3-1 SCRIPTED: {'PASS' if ok else 'FAIL'}")
        return {"verdict": "PASS" if ok else "FAIL", "journals": rows,
                "prompts": {"distinct_texts": len(p2), "distinct_texts_v010": len(p1), "byte_identical": same_prompts},
                "result_summaries_equal": s1 == s2,
                "requests_total": sum(r["requests"] for r in rows)}
    finally:
        if a.keep:
            print(f"kept {scratch}")
        else:
            shutil.rmtree(scratch, ignore_errors=True)


def oracle(a) -> dict:
    scratch = _scratch(a.workdir)
    try:
        cand = scratch / "candidate"
        export_v02(cand / "tree", a.uncommitted)
        (cand / "sim").mkdir()
        (cand / "sim" / "ac_sim.py").write_text(SHIM)
        report = scratch / "oracle-report.json"
        cmd = [sys.executable, str(ORACLE), "--workdir", str(scratch / "oracle"), "--replay", "--candidate", str(cand),
               "--report", str(report)] + (["--all"] if a.all else ["--per-cell", str(a.per_cell)])
        r = subprocess.run(cmd, cwd=scratch, env=_env(scratch), capture_output=True, text=True, timeout=7200)
        if not report.exists():
            sys.stderr.write(r.stdout + r.stderr)
            raise SystemExit("T3-1 ORACLE: the oracle wrote no report")
        rep = json.loads(report.read_text())
        print(json.dumps({k: rep[k] for k in ("draw_level", "replay", "verdict")}, indent=1, sort_keys=True))
        return rep
    finally:
        if a.keep:
            print(f"kept {scratch}")
        else:
            shutil.rmtree(scratch, ignore_errors=True)


def main(argv=None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if argv[:1] == ["--child"]:
        return child(argv[1], argv[2], argv[3])
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("check", choices=("scripted", "oracle"))
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--per-cell", type=int, default=3)
    g.add_argument("--all", action="store_true")
    ap.add_argument("--workdir", help="parent directory for the scratch dir (default: system temp)")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--uncommitted", action="store_true", help="export the working tree (development only)")
    ap.add_argument("--json", help="also write the result as JSON here")
    a = ap.parse_args(argv)
    res = scripted(a) if a.check == "scripted" else oracle(a)
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    return 0 if res["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
