"""Tests for serve/deploy/denyprobe/run-denyprobe.sh — the RB1 runner's OWNED logic (toolchain gate).

The runner deliberately does NOT re-implement the verdict derivation (deny_probe.mjs owns that). Its own
job is toolchain detection + fail-closed PENDING, and THAT is what these hermetic tests drive. On a host
without the full {jco, wasm-tools, node} set the runner must emit VERDICT: PENDING and exit non-zero, so a
missing toolchain can never be read as a PASS. The build/run path needs a toolchain host and is not
exercised here (by design — see serve/deploy/denyprobe/README.md).
"""
from __future__ import annotations

import json
import os
import subprocess

RUNNER = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "serve", "deploy", "denyprobe", "run-denyprobe.sh",
)


def test_runner_self_syntax_ok():
    assert subprocess.run(["bash", "-n", RUNNER]).returncode == 0


def test_missing_toolchain_is_pending_and_nonzero(tmp_path):
    # Hermetic: force the toolchain ABSENT (empty PATH) regardless of the host, so this asserts the
    # fail-closed PENDING path even on a build host that has jco/node installed.
    out = tmp_path / "verdict.json"
    # Realistic toolchain-less host: coreutils present (/usr/bin:/bin) but jco/node absent (they live in
    # /opt/homebrew/bin here, which we exclude). No local node_modules/.bin/jco either.
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", str(tmp_path))}
    proc = subprocess.run(["/bin/bash", RUNNER, "--out", str(out)],
                          capture_output=True, text=True, env=env)
    assert proc.returncode != 0, "missing toolchain must be a non-zero exit (fail-closed)"
    assert "VERDICT: PENDING" in proc.stdout
    assert "VERDICT: PASS" not in proc.stdout
    data = json.loads(out.read_text())
    assert data["verdict"] == "PENDING"
    assert data["item"] == "RB1"
    assert data["observed"] is None
    # The reason must name the missing toolchain so the operator knows what to provision.
    assert "missing" in data["reason"].lower()


def test_runner_does_not_reimplement_verdict_logic():
    # Guard against drift: the runner must NOT contain its own PASS/FAIL derivation — that belongs to
    # deny_probe.mjs. It may only ever emit PENDING itself (the toolchain-absent case).
    text = open(RUNNER, encoding="utf-8").read()
    assert 'deny_probe.mjs' in text, "runner must delegate to the harness"
    # The only verdict literal the runner writes is PENDING; PASS/FAIL must not be assigned by the shell.
    assert '"verdict": "PASS"' not in text
    assert '"verdict": "FAIL"' not in text
