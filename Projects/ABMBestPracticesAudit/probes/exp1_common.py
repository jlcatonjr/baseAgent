"""Shared setup for the Experiment 1 probes (ABM best-practices audit, 2026-10-12).

Experiment 1's simulation (Projects/AgenticCapital/experiment1/sim/ac_sim.py) imports the harness from a nested
checkout at experiment1/baseAgent, which is absent in this working tree. Following the repository's own precedent
(experiments/harness/cda_parity_check.py), this helper builds a scratch copy OUTSIDE any git repository, offline:

  * experiment1/{sim,config} copied from the current working tree (read only);
  * experiment1/baseAgent = `git archive 281a8de baseagent augment models experiments/agenticcapital_production
    experiments/harness` (the pinned commit, harness-a12-v5), extracted as a non-git copy, so the identity records
    harness_head None (fixture mode: no paid work is possible).

No network, no LLM, no repository file is written. Pilot result files are never copied or read.
"""
import io
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[3]
EXP1 = REPO / 'Projects/AgenticCapital/experiment1'
PIN = '281a8def88e91143d6722989c0718cadc51548ed'
HARNESS_PATHS = ('baseagent', 'augment', 'models', 'experiments/agenticcapital_production', 'experiments/harness')
AUDIT = REPO / 'Projects/ABMBestPracticesAudit'


def build_scratch(extra_dirs=()):
    root = pathlib.Path(tempfile.mkdtemp(prefix='exp1_audit_'))
    dst = root / 'experiment1'
    dst.mkdir()
    for d in ('sim', 'config') + tuple(extra_dirs):
        shutil.copytree(EXP1 / d, dst / d, ignore=shutil.ignore_patterns('__pycache__', 'pilot_*'))
    tar = subprocess.run(['git', '-C', str(REPO), 'archive', PIN] + list(HARNESS_PATHS),
                         capture_output=True, check=True).stdout
    ba = dst / 'baseAgent'
    ba.mkdir()
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(ba)
    return root, dst


def run_in_scratch(dst, code, env_extra=None, timeout=1800):
    """Run a Python snippet in experiment1/sim of the scratch copy, isolated (-I is not used because the sim relies
    on its own sys.path inserts; the cwd is the scratch sim directory, outside any repository)."""
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    if env_extra:
        env.update(env_extra)
    p = subprocess.run([sys.executable, '-c', code], cwd=str(dst / 'sim'), capture_output=True, text=True,
                       env=env, timeout=timeout)
    return p
