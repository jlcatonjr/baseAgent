#!/usr/bin/env python3
"""A12 compatibility check (P2 §3, offline, zero spend): Kevin Vallier's REAL Experiment 1 code drives the new
canonical OpenRouter backends (`augment/backends/openrouter.py`) through the harness's `CapabilityManager`.

What it does
------------
1. Makes a scratch directory OUTSIDE any git repository (default: a fresh system temp dir) and verifies that
   `git rev-parse` fails there — so Kevin's import-time pin check sees no git HEAD and records a FIXTURE run
   (`CODE_ID['harness_head'] is None`; paid runs would refuse it).
2. `git archive`s Kevin's `Projects/AgenticCapital/experiment1/` from HEAD into `<scratch>/experiment1/`, and the
   current HEAD's harness packages (`augment/`, `baseagent/`, `models/`, and, since K9 step 3, Experiment 1's
   production layer `experiments/agenticcapital_production/`) into `<scratch>/experiment1/baseAgent/`,
   which is where Kevin's `ac_sim.py` imports the harness from. Only COMMITTED content is exported.
3. Exports the committed driver (`experiments/harness/a12_compat_driver.py`) and runs it in a SUBPROCESS with a clean environment (`python -I`: no PYTHONPATH, no user site, no
   script-dir or cwd on sys.path; cwd = the scratch dir), so this repository's own `models`/`augment` cannot
   shadow the exported copy.

The child asserts, over a scripted offline transport (nothing leaves the machine; no key is read):
  * chat (pinned llama profile) and Jev (decisions) runs complete through the production layer's `MediatedClient`
    (`experiments/agenticcapital_production/decider.py`, the harness's since K9 step 3);
  * `meta` reaches the opportunity events AND the journal receipts, JSON-plain;
  * the production layer's `finalize_journal` (`journal.py`) reconciles every receipt's meta with its committed
    decision and replays the journal from disk to the same trace hash; `replay_run` reproduces the trace from the
    recorded replies;
  * the production layer's paid-run coordinator (`llm_runner.run_cell`, fixture=True) reserves, settles each receipt at
    `meta['cost']` (the cost reader) and records the served `[provider, model]` pair (the drift reader); a
    receipt served by another provider halts the directory (`ProviderDrift`);
  * the served-provider-UNKNOWN cases (meta.provider None): documented, the production layer unchanged.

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
HARNESS_DIRS = ("augment", "baseagent", "models",
                "experiments/agenticcapital_production",    # K9 step 3: Experiment 1's production layer
                # K12: the uniformity manifest and its policy pin, which the production layer now reads (and hashes)
                "experiments/harness/llm_uniformity.json", "experiments/harness/uniformity_policy_pin.py")
DRIVER = "experiments/harness/a12_compat_driver.py"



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
        _extract("HEAD", scratch, (DRIVER,))                  # the committed driver, exported like the rest
        print(f"scratch: {scratch} (outside git: {_outside_git(scratch)}); exported HEAD {head[:12]}")
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(scratch), "LANG": "C.UTF-8"}
        r = subprocess.run([sys.executable, "-I", str(scratch / DRIVER), str(scratch)], cwd=scratch, env=env,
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
