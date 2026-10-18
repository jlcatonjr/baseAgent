"""Guards for scripts/operator/tag-release.sh, baseAgent's tracked release signer (@security, 2026-10-18).

They check the hardening that the release scripts rely on, without signing anything or touching the network: the file
parses, it starts in privileged mode, its whole body is inside the keyword-only privileged check (so a plain `bash`
start runs nothing even when `exit` and `printf` are shadowed by imported functions), and it refuses malformed input.
"""
import os
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SIGNER = ROOT / "scripts" / "operator" / "tag-release.sh"
BASH = shutil.which("bash") or "/bin/bash"


def _env(**extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDECODE", "CLAUDE_CODE"))}
    env.update(extra)
    return env


def _run(args, **env):
    return subprocess.run([BASH, *args], capture_output=True, text=True, env=_env(**env), timeout=60)


def test_the_signer_parses_and_starts_in_privileged_mode():
    assert _run(["-n", str(SIGNER)]).returncode == 0
    lines = SIGNER.read_text().splitlines()
    assert lines[0] == "#!/bin/bash -p"
    body = [l for l in lines[1:] if l.strip() and not l.lstrip().startswith("#")]
    assert body[0] == "if [[ $- == *p* ]]; then"          # the first statement: a keyword-only test
    assert body[-1] == "fi"                                  # it encloses the whole script


def test_a_plain_start_runs_nothing_even_with_shadowed_builtins():
    r = _run([str(SIGNER)], **{"BASH_FUNC_exit%%": "() { :; }", "BASH_FUNC_exec%%": "() { echo SHADOWED_EXEC; }"})
    assert "SHADOWED_EXEC" not in r.stdout + r.stderr
    assert "nothing was run" in r.stderr
    assert "usage" not in r.stderr


GH_PRESENT = any(os.access(p, os.X_OK) for p in ("/opt/homebrew/bin/gh", "/usr/local/bin/gh"))


@pytest.mark.skipif(not GH_PRESENT, reason="the signer stops first (fail-closed) when gh is not at its fixed paths")
@pytest.mark.parametrize("args, message", [
    (["abc", "/nonexistent"], "the commit must be 40 hex characters"),
    (["a" * 40, "/nonexistent", "extra"], "exactly two arguments"),
])
def test_privileged_start_refuses_malformed_input(args, message):
    r = _run(["-p", str(SIGNER), *args])
    assert r.returncode != 0 and message in r.stderr


def test_without_gh_at_its_fixed_paths_the_signer_stops_before_anything_else():
    if GH_PRESENT:
        pytest.skip("gh is installed here")
    r = _run(["-p", str(SIGNER), "a" * 40, "/nonexistent"])
    assert r.returncode != 0 and "gh not found" in r.stderr


def test_a_preset_marker_with_a_foreign_variable_is_refused():
    r = subprocess.run(["/usr/bin/env", "-i", "_TAGREL_CLEAN=1", f"HOME={os.environ.get('HOME', '/tmp')}",
                        "PATH=/usr/bin:/bin:/usr/sbin:/sbin", "SSL_CERT_FILE=/nonexistent",
                        BASH, "-p", str(SIGNER)], capture_output=True, text=True, timeout=60)
    assert r.returncode != 0 and "unexpected environment variable SSL_CERT_FILE" in r.stderr
