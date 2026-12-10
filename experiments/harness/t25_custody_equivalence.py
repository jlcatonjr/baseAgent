#!/usr/bin/env python3
"""T2-5 acceptance check (offline, zero spend): Experiment 1's scripted runs journal the same in endowment custody on
this tree as in client custody at v0.1.0, once each record's `wall` and `latency_ms` and the start event's code identity
(`code`) are removed.

What it does
------------
1. Makes a scratch directory OUTSIDE any git repository (Kevin's import-time pin check then records fixture runs).
2. `git archive`s Kevin's `Projects/AgenticCapital/experiment1/` (without `results/`, which is never read) and the
   harness packages Kevin's `ac_sim.py` imports (`augment/`, `baseagent/`, `models/`, the production layer
   `experiments/agenticcapital_production/`, the uniformity manifest and its pin) twice: from `v0.1.0` into
   `<scratch>/v010/` and from `HEAD` into `<scratch>/head/`. Only COMMITTED content is exported.
3. Runs this script in `--child` mode in a SUBPROCESS per export (`python -I`, cwd = the scratch dir, a clean
   environment), so this repository's own packages cannot shadow the exported copy. The child drives three scripted
   scenarios (a scripted backend; nothing leaves the machine; no key is read), each journaled:
     * `full`: a complete two-period LLM-B run with two provider timeouts (error receipts);
     * `stop`: a process stop during call 100 (a request without a receipt), then resumption from the journal;
     * `budget`: a per-trader budget of 2 with three failed first attempts: the run halts on budget exhaustion
       (rate-limited attempts), and a resumption under the same budget halts again;
   at v0.1.0 in client custody (`MediatedClient`), at HEAD in client custody and in endowment custody
   (`endowment_custody`: each trader holds its ModelAccess in its Endowment).
4. Compares the normalized journals record by record: every HEAD journal must equal v0.1.0's.

Usage:  python experiments/harness/t25_custody_equivalence.py [--keep] [--workdir DIR] [--ref v0.1.0]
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
HARNESS_DIRS = ("augment", "baseagent", "models", "experiments/agenticcapital_production",
                "experiments/harness/llm_uniformity.json", "experiments/harness/uniformity_policy_pin.py")
SELF = "experiments/harness/t25_custody_equivalence.py"
DROP_KEYS = ("wall", "latency_ms")              # wall-clock fields; the start event's `code` is dropped separately
BIG = 10 ** 6                                   # a per-trader budget that never binds (the full and stop scenarios)


# ------------------------------------------------------------------------------------------------ child
def child(scratch: str, out: str, modes: list) -> int:
    sys.path.insert(0, os.path.join(scratch, "experiment1", "sim"))
    import ac_sim as S                                                  # noqa: E402  (the exported copy)
    from experiments.agenticcapital_production import decider as DC, journal as J   # noqa: E402

    profile = {"provider": "scripted", "slug": "test-backend", "temperature": 1.0, "max_tokens": 8}

    def n_options(prompt):
        return sum(1 for line in prompt.splitlines() if line[:1].isdigit() and ": " in line)

    class Script:
        """Kevin's ScriptBackend (test_ac_sim.py): a reply by a rule on the prompt's hash; listed calls time out, or
        stop the process (Crash)."""
        KINDS = ["ok", "ok", "ok", "refuse", "ok", "garbage", "ok", "empty", "ok", "range"]

        def __init__(self, fail=(), crash=()):
            self.calls = 0; self.fail = set(fail); self.crash = set(crash)

        def answer(self, prompt):
            self.calls += 1
            if self.calls in self.crash:
                raise Crash()
            if self.calls in self.fail:
                raise TimeoutError("provider timeout")
            kind = self.KINDS[int(hashlib.sha256(prompt.encode()).hexdigest(), 16) % len(self.KINDS)]
            n = n_options(prompt)
            return {"ok": str(n // 3), "refuse": "I can't help with trading decisions.", "garbage": "bid 55 please",
                    "empty": "   ", "range": str(n + 4)}[kind]

    class Crash(BaseException):
        """A process stop (not an Exception, so nothing catches it)."""

    def client(mode, backend, budget):
        if mode == "client":
            return DC.MediatedClient(backend, profile, budget=budget)
        c, _manager = DC.endowment_custody(backend, profile, budget=budget)
        return c

    arm = S.llm_arm("LLM-B", profile)
    result = {}
    for mode in modes:
        d = os.path.join(out, mode); os.makedirs(d)
        # full
        p = os.path.join(d, "full.jsonl"); j = J.Journal(p)
        try:
            S.run_one("symmetric", arm, None, 5, periods=2, client=client(mode, Script(fail={7, 30}), BIG), journal=j)
        finally:
            j.close()
        # stop during call 100, then resume
        p = os.path.join(d, "stop.jsonl"); j = J.Journal(p)
        try:
            S.run_one("symmetric", arm, None, 5, periods=2, client=client(mode, Script(crash={100}), BIG), journal=j)
            raise AssertionError("expected the simulated process stop")
        except Crash:
            pass
        finally:
            j.close()
        J.resume_from_journal(p, client(mode, Script(), BIG))
        J.finalize_journal(p)
        # per-trader budget exhaustion, live and after resumption
        p = os.path.join(d, "budget.jsonl"); j = J.Journal(p)
        try:
            S.run_one("symmetric", arm, None, 5, periods=1, client=client(mode, Script(fail={1, 2, 3}), 2), journal=j)
            raise AssertionError("expected an infrastructure halt")
        except DC.InfrastructureInterrupt:
            pass
        finally:
            j.close()
        try:
            J.resume_from_journal(p, client(mode, Script(), 2))
            raise AssertionError("expected the per-trader budget to stop the resumed run")
        except DC.InfrastructureInterrupt as stop:
            assert all(a["kind"] == "rate-limited" for a in stop.pending["att"]), stop.pending
        result[mode] = sorted(os.listdir(d))
    print(json.dumps(result))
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


def _export(ref: str, dest: pathlib.Path) -> None:
    exp = dest / "experiment1"; exp.mkdir(parents=True)
    names = subprocess.run(["git", "-C", str(REPO), "ls-tree", "--name-only", f"{ref}:{KEVIN}"], capture_output=True,
                           text=True, check=True).stdout.split()
    _extract(f"{ref}:{KEVIN}", exp, [n for n in names if n != "results"])       # results/ is never read
    ba = exp / "baseAgent"; ba.mkdir()
    have = [p for p in HARNESS_DIRS
            if subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", f"{ref}:{p}"], capture_output=True).returncode == 0]
    _extract(ref, ba, have)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--child", nargs=2, metavar=("SCRATCH", "OUT"), help=argparse.SUPPRESS)
    ap.add_argument("--modes", default="client,endowment", help=argparse.SUPPRESS)
    ap.add_argument("--workdir", help="parent directory for the scratch dir (default: system temp)")
    ap.add_argument("--ref", default="v0.1.0", help="the reference tree (default v0.1.0)")
    ap.add_argument("--keep", action="store_true", help="keep the scratch directory")
    a = ap.parse_args(argv)
    if a.child:
        return child(a.child[0], a.child[1], a.modes.split(","))
    scratch = pathlib.Path(tempfile.mkdtemp(prefix="t25-custody-", dir=a.workdir))
    try:
        if subprocess.run(["git", "-C", str(scratch), "rev-parse"], capture_output=True).returncode == 0:
            raise SystemExit(f"{scratch} is inside a git repository; choose --workdir outside any repository")
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(scratch), "LANG": "C.UTF-8"}
        runs = {}
        _extract("HEAD", scratch, (SELF,))                              # this script, run as each export's child
        for tag, ref, modes in (("ref", a.ref, "client"), ("head", "HEAD", a.modes)):
            dest = scratch / tag
            _export(ref, dest)
            out = scratch / f"out-{tag}"; out.mkdir()
            r = subprocess.run([sys.executable, "-I", str(scratch / SELF), "--child", str(dest), str(out),
                                "--modes", modes], cwd=scratch, env=env, capture_output=True, text=True, timeout=1800)
            if r.returncode != 0:
                sys.stderr.write(r.stdout + r.stderr)
                print(f"T2-5 CUSTODY EQUIVALENCE: FAIL (the {tag} child failed)")
                return 1
            runs[tag] = out
        ok = True
        for scen in ("full", "stop", "budget"):
            want = normalize(runs["ref"] / "client" / f"{scen}.jsonl")
            for mode in a.modes.split(","):
                got = normalize(runs["head"] / mode / f"{scen}.jsonl")
                same = got == want
                ok &= same
                first = next((i for i, (x, y) in enumerate(zip(want, got)) if x != y), None)
                print(f"{scen:7s} {mode:9s} records {len(got)} vs {a.ref} {len(want)}: "
                      f"{'IDENTICAL' if same else f'DIFFER (first at record {first})'}")
        print(f"T2-5 CUSTODY EQUIVALENCE: {'PASS' if ok else 'FAIL'}")
        return 0 if ok else 1
    finally:
        if a.keep:
            print(f"kept {scratch}")
        else:
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
