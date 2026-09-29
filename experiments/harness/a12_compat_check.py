#!/usr/bin/env python3
"""A12 compatibility check (P2 §3, offline, zero spend): Kevin Vallier's REAL Experiment 1 code drives the new
canonical OpenRouter backends (`augment/backends/openrouter.py`) through the harness's `CapabilityManager`.

What it does
------------
1. Makes a scratch directory OUTSIDE any git repository (default: a fresh system temp dir) and verifies that
   `git rev-parse` fails there — so Kevin's import-time pin check sees no git HEAD and records a FIXTURE run
   (`CODE_ID['harness_head'] is None`; paid runs would refuse it).
2. `git archive`s Kevin's `Projects/AgenticCapital/experiment1/` from HEAD into `<scratch>/experiment1/`, and the
   current HEAD's harness packages (`augment/`, `baseagent/`, `models/`) into `<scratch>/experiment1/baseAgent/`,
   which is where Kevin's `ac_sim.py` imports the harness from. Only COMMITTED content is exported.
3. Runs the checks in a SUBPROCESS with a clean environment (`python -I`: no PYTHONPATH, no user site, no
   script-dir or cwd on sys.path; cwd = the scratch dir), so this repository's own `models`/`augment` cannot
   shadow the exported copy.

The child asserts, over a scripted offline transport (nothing leaves the machine; no key is read):
  * chat (pinned llama profile) and Jev (decisions) runs complete through Kevin's `MediatedClient`;
  * `meta` reaches the opportunity events AND the journal receipts, JSON-plain;
  * Kevin's `finalize_journal` reconciles every receipt's meta with its committed decision and replays the journal
    from disk to the same trace hash; `replay_run` reproduces the trace from the recorded replies;
  * Kevin's paid-run coordinator (`llm_runner.run_cell`, fixture=True) reserves, settles each receipt at
    `meta['cost']` (the cost reader) and records the served `[provider, model]` pair (the drift reader); a
    receipt served by another provider halts the directory (`ProviderDrift`).

Usage:  python experiments/harness/a12_compat_check.py [--keep] [--workdir DIR]
"""
from __future__ import annotations

import argparse
import io
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[2]
KEVIN = "Projects/AgenticCapital/experiment1"
HARNESS_DIRS = ("augment", "baseagent", "models")

CHILD = r'''
import copy, glob, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "experiment1", "sim"))
import ac_sim as S                      # Kevin's module: inserts ./experiment1/baseAgent on sys.path
import llm_runner as R
from augment.backends import openrouter as OR
from augment import manager as M

BA = os.path.join(HERE, "experiment1", "baseAgent")
assert os.path.dirname(M.__file__).startswith(BA), ("shadowed harness", M.__file__)
assert os.path.dirname(OR.__file__).startswith(BA), ("shadowed backend", OR.__file__)
assert S.CODE_ID["harness_head"] is None, "expected fixture mode (no git HEAD) in the scratch directory"
print("fixture mode: CODE_ID.harness_head = None; harness imported from", BA)
print("harness_files sha256 (manager.py differs from the 7cc1600 pin by design):")
for f, h in sorted(S.CODE_ID["harness_files"].items()):
    print(f"  {h[:16]}  {f}")

LLAMA = "meta-llama/llama-3.1-8b-instruct"
PROFILE = {"provider": "deepinfra/fp8", "slug": LLAMA, "temperature": 1.0, "max_tokens": 8}
JEV = {"provider": "typesafe", "slug": "typesafe/jev-1.13", "temperature": None, "max_tokens": None,
       "jev_instruction": "Choose the option that maximizes your earnings this period."}
OPT = re.compile(r"^(\d+): ", re.M)


class ChatScript:
    """Offline OpenRouter chat: answers the middle option; reports usage.cost and the served provider."""
    def __init__(self, served="DeepInfra"):
        self.served = served; self.calls = 0; self.bodies = []

    def __call__(self, url, body, headers, key, timeout):
        assert url == OR.CHAT_URL and headers == {"X-OpenRouter-Metadata": "enabled"}
        d = json.loads(body); self.calls += 1; self.bodies.append(d)
        assert d["provider"] == {"order": ["deepinfra/fp8"], "allow_fallbacks": False, "require_parameters": True}
        n = len(OPT.findall(d["messages"][0]["content"]))
        pt = len(body) // 4
        out = {"id": f"gen-{self.calls}", "model": LLAMA, "system_fingerprint": None,
               "choices": [{"message": {"role": "assistant", "content": str(n // 2)}}],
               "usage": {"prompt_tokens": pt, "completion_tokens": 1, "cost": round((pt * 0.02 + 0.04) / 1e6, 12),
                         "completion_tokens_details": {"reasoning_tokens": 0}},
               "openrouter_metadata": {"attempts": [{"provider": self.served, "model": LLAMA, "status": 200}]}}
        return 200, json.dumps(out).encode()


class JevScript:
    """Offline decisions API: a fixed distribution peaked at the lowest-index option; argmax is returned."""
    def __init__(self):
        self.calls = 0

    def __call__(self, url, body, headers, key, timeout):
        assert url == OR.DECISIONS_URL
        d = json.loads(body); self.calls += 1
        crit = d["questions"]["choice"]["criteria"]
        assert d["state"].count("\n") > 5 and list(crit) == [str(i) for i in range(len(crit))]
        k = len(crit); probs = {str(i): (0.5 if i == 0 else 0.5 / (k - 1)) for i in range(k)} if k > 1 else {"0": 1.0}
        it = len(body) // 4
        out = {"id": f"dec-{self.calls}", "model": "typesafe/jev-1.13-20260917", "provider": "TypeSafe",
               "answers": {"choice": {"type": "choice", "choice": "0", "probabilities": probs, "confidence": 0.5}},
               "usage": {"input_tokens": it, "output_tokens": 0, "cost": round(it * 0.042 / 1e6, 12)}}
        return 200, json.dumps(out).encode()


def lines(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def check_run(tag, profile, backend_cls, script, arm_label, world, seed):
    be = backend_cls.from_profile(profile, key="offline-dummy", transport=script)
    client = S.MediatedClient(be, profile)
    path = os.path.join(HERE, f"{tag}.journal.jsonl"); j = S.Journal(path)
    out = S.run_one(world, S.llm_arm(arm_label, profile), None, seed, periods=1, client=client, journal=j,
                    fixture=True, record=True)
    j.close()
    opps = [e for e in out["events"] if e["k"] == "opp" and "llm" in e]
    assert opps and all(isinstance(e["llm"].get("meta"), dict) for e in opps), "meta missing from events"
    for e in opps:
        m = e["llm"]["meta"]
        assert json.loads(json.dumps(m)) == m
        assert m["provider_requested"] == profile["provider"] and m["model"] and m["provider"]
        assert isinstance(m["cost"], float) and "offline-dummy" not in json.dumps(m)
    recv = [r for r in lines(path) if r.get("j") == "recv"]
    assert recv and all(isinstance(r.get("meta"), dict) for r in recv), "meta missing from journal receipts"
    assert "offline-dummy" not in open(path).read(), "key leaked into the journal"
    res, st = S.finalize_journal(path)                    # reconciliation (meta included) + replay from disk
    assert res["trace_sha"] == out["trace_sha"], "finalize_journal replay diverged"
    rep = S.replay_run(out["events"])
    assert rep["trace_sha"] == out["trace_sha"], "replay_run diverged"
    print(f"[{tag}] opportunities with a model call: {len(opps)}; receipts with meta: {len(recv)}; "
          f"trace {out['trace_sha'][:16]} == finalize == replay; transport calls {script.calls}")
    print(f"[{tag}] sample meta: {json.dumps(opps[0]['llm']['meta'], sort_keys=True)}")
    return opps


# 1. chat, Tier B (Kevin's LS-B arm), and Jev, Tier A
chat_opps = check_run("chat", PROFILE, OR.ChatBackend, ChatScript(), "LLM-B", "symmetric", 11)
jev_opps = check_run("jev", JEV, OR.JevBackend, JevScript(), "LLM-A", "symmetric", 12)
for e in jev_opps:
    m = e["llm"]["meta"]
    assert m["draw"] == "0" and e["llm"]["ix"] == 0 and abs(sum(m["distribution"].values()) - 1) < 1e-9
print("[jev] draw == parsed index for every opportunity; distribution recorded")

# 2. Kevin's paid-run coordinator: cost reader + drift reader
pricing = {"input_usd_per_mtok": 0.02, "output_usd_per_mtok": 0.04, "max_output_tokens": 8, "input_copies": 1,
           "overhead_tokens": 64}
out_dir = os.path.join(HERE, "runner")
script = ChatScript()
factory = lambda: S.MediatedClient(OR.ChatBackend.from_profile(PROFILE, key="offline-dummy", transport=script), PROFILE)
st = R.run_cell(PROFILE, "LS-B", "pilot", [21], factory, out_dir, periods=1, fixture=True,
                allocation_usd=1.0, pricing=pricing, max_calls_per_run=2000)
assert st["status"] == "complete", st
state = json.load(open(os.path.join(out_dir, "MODEL_STATE.json")))
assert state["served_by"] == ["DeepInfra", LLAMA], state["served_by"]
recs = [r for p in glob.glob(os.path.join(out_dir, "*.journal.jsonl")) for r in lines(p)]
settled = [r for r in recs if r.get("j") == "recv" and "reply" in r]
assert settled and all(r["cost"] == r["meta"]["cost"] for r in settled), "cost reader did not settle at meta.cost"
calls, usd = R.recorded_usage(out_dir)
assert abs(usd - sum(r["meta"]["cost"] for r in settled)) < 1e-12
print(f"[runner] run_cell complete; served_by={state['served_by']}; {len(settled)} receipts settled at meta.cost; "
      f"recorded usage {calls} requests, ${usd:.8f}")

drift = ChatScript(served="Groq")
factory2 = lambda: S.MediatedClient(OR.ChatBackend.from_profile(PROFILE, key="offline-dummy", transport=drift), PROFILE)
try:
    R.run_cell(PROFILE, "LS-B", "pilot", [22], factory2, out_dir, periods=1, fixture=True, max_calls_per_run=2000)
except R.ProviderDrift as exc:
    print(f"[runner] provider change halts the directory as designed: ProviderDrift({str(exc)[:90]}...)")
else:
    raise AssertionError("a receipt served by another provider did not halt the directory")
halt = json.load(open(os.path.join(out_dir, "MODEL_STATE.json")))["halt"]
assert halt and "Groq" in halt["reason"]
print("A12 COMPAT CHECK: PASS")
'''


def _extract(tree_ish: str, dest: pathlib.Path, paths=()) -> None:
    """`git archive <tree_ish> [paths]` from this repository, extracted into `dest` (no shell)."""
    r = subprocess.run(["git", "-C", str(REPO), "archive", "--format=tar", tree_ish, *paths],
                       capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tf:
        tf.extractall(dest, filter="data")


def _outside_git(d: pathlib.Path) -> bool:
    r = subprocess.run(["git", "-C", str(d), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return r.returncode != 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--workdir", help="parent directory for the scratch dir (default: system temp)")
    ap.add_argument("--keep", action="store_true", help="keep the scratch directory")
    a = ap.parse_args(argv)
    dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", *HARNESS_DIRS],
                           capture_output=True, text=True).stdout.strip()
    if dirty:
        print("note: uncommitted harness changes are NOT exported (HEAD only):\n" + dirty)
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    scratch = pathlib.Path(tempfile.mkdtemp(prefix="a12-compat-", dir=a.workdir))
    try:
        if not _outside_git(scratch):
            raise SystemExit(f"{scratch} is inside a git repository; choose --workdir outside any repository")
        exp = scratch / "experiment1"
        exp.mkdir()
        _extract(f"HEAD:{KEVIN}", exp)
        ba = exp / "baseAgent"
        if ba.exists():
            raise SystemExit("unexpected experiment1/baseAgent in the archive")
        ba.mkdir()
        _extract("HEAD", ba, HARNESS_DIRS)
        (scratch / "child.py").write_text(CHILD)
        print(f"scratch: {scratch} (outside git: {_outside_git(scratch)}); exported HEAD {head[:12]}")
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(scratch), "LANG": "C.UTF-8"}
        r = subprocess.run([sys.executable, "-I", str(scratch / "child.py")], cwd=scratch, env=env,
                           capture_output=True, text=True, timeout=900)
        sys.stdout.write(r.stdout)
        if r.returncode != 0:
            sys.stderr.write(r.stderr)
            print("A12 COMPAT CHECK: FAIL")
            return 1
        return 0
    finally:
        if a.keep:
            print(f"kept {scratch}")
        else:
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
