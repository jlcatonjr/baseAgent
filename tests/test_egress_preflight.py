"""Tests for the egress-netns-wiring.sh --check readiness probe (OP1 deploy-readiness).

The probe validates prerequisites WITHOUT applying anything. On a non-Linux CI/dev host (no nft/ip),
only the fail-closed branch is reachable — so these assert exactly that: --check reports NOT READY and
exits non-zero, while the inert default (no --apply) still previews rules and exits 0 (regression guard
that adding --check did not disturb the existing inert contract). The apply path is never exercised.
"""
from __future__ import annotations

import os
import subprocess

SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "serve", "deploy", "egress-netns-wiring.sh",
)


def _run(*args):
    return subprocess.run(["bash", SCRIPT, *args], capture_output=True, text=True)


def test_script_self_syntax_ok():
    # bash -n must parse the script (the --check probe also runs this on-host).
    assert subprocess.run(["bash", "-n", SCRIPT]).returncode == 0


def test_check_is_fail_closed_when_prereqs_absent():
    proc = _run("--check")
    # No nft/ip on this host -> NOT READY, non-zero. A not-ready host must never read as ready.
    assert proc.returncode != 0
    assert "NOT READY" in proc.stdout
    assert "readiness check (non-applying)" in proc.stdout


def test_check_never_applies():
    # The probe must not hit the apply path — assert the apply-path's own evidence lines are absent.
    out = _run("--check").stdout
    assert "Applied." not in out           # apply-success message
    assert "creating netns" not in out     # apply-path action
    assert "nft -f" not in out


def test_inert_default_still_previews_and_exits_zero():
    proc = _run()  # no --apply, no --check
    assert proc.returncode == 0
    assert "INERT" in proc.stdout
    assert "nftables ruleset that WOULD be installed" in proc.stdout


def test_unknown_arg_rejected():
    assert _run("--bogus").returncode == 2
