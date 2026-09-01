"""Tests for the egress-netns-wiring.sh --check readiness probe (OP1 deploy-readiness).

The probe validates prerequisites WITHOUT applying anything. On a non-Linux CI/dev host (no nft/ip),
only the fail-closed branch is reachable — so these assert exactly that: --check reports NOT READY and
exits non-zero, while the inert default (no --apply) still previews rules and exits 0 (regression guard
that adding --check did not disturb the existing inert contract). The apply path is never exercised.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile

SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "serve", "deploy", "egress-netns-wiring.sh",
)


def _run(*args):
    return subprocess.run(["bash", SCRIPT, *args], capture_output=True, text=True)


def _minimal_bin_without(*hidden):
    """A PATH dir with the tools --check needs (bash/uname/id/…) but NOT `hidden`, so this test is
    HERMETIC: it exercises the fail-closed branch on ANY host — including one where nft/ip ARE installed
    — instead of silently depending on the host lacking them."""
    d = tempfile.mkdtemp(prefix="eg-minbin-")
    for tool in ("bash", "uname", "id", "sed", "grep", "cat", "head", "tail", "tr", "awk",
                 "dirname", "mkdir", "rm", "env", "printf"):
        if tool in hidden:
            continue
        src = shutil.which(tool)
        if src:
            os.symlink(src, os.path.join(d, tool))
    return d


def test_script_self_syntax_ok():
    # bash -n must parse the script (the --check probe also runs this on-host).
    assert subprocess.run(["bash", "-n", SCRIPT]).returncode == 0


def test_check_is_fail_closed_when_prereqs_absent():
    # Hermetic: hide nft + ip from PATH so --check hits the fail-closed branch regardless of whether the
    # host has them installed. A not-ready host must never read as ready.
    bindir = _minimal_bin_without("nft", "ip")
    env = dict(os.environ, PATH=bindir)
    proc = subprocess.run(["bash", SCRIPT, "--check"], capture_output=True, text=True, env=env)
    assert proc.returncode != 0, proc.stdout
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
