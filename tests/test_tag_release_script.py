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
    (["abc", "/nonexistent", "/nonexistent"], "the commit must be 40 hex characters"),
    (["a" * 40, "/nonexistent"], "exactly three arguments"),
    (["a" * 40, "/nonexistent", "/nonexistent", "extra"], "exactly three arguments"),
])
def test_privileged_start_refuses_malformed_input(args, message):
    r = _run(["-p", str(SIGNER), *args])
    assert r.returncode != 0 and message in r.stderr


@pytest.mark.skipif(not GH_PRESENT, reason="the signer stops first (fail-closed) when gh is not at its fixed paths")
def test_a_push_key_path_with_shell_characters_is_refused(tmp_path):
    release_key = tmp_path / "release_key"
    release_key.write_text("not a key\n")
    r = _run(["-p", str(SIGNER), "a" * 40, str(release_key), str(tmp_path / "push key;id")], TAGGER_EMAIL="t@example.invalid")
    assert r.returncode != 0 and "the push key path must be absolute and contain only" in r.stderr


@pytest.mark.skipif(not GH_PRESENT, reason="the signer stops first (fail-closed) when gh is not at its fixed paths")
def test_relative_key_paths_are_refused(tmp_path):
    release_key = tmp_path / "release_key"
    release_key.write_text("not a key\n")
    r = _run(["-p", str(SIGNER), "a" * 40, "release_key", "/abs/push_key"], TAGGER_EMAIL="t@example.invalid")
    assert r.returncode != 0 and "the release key path must be absolute" in r.stderr
    r = _run(["-p", str(SIGNER), "a" * 40, str(release_key), "push_key"], TAGGER_EMAIL="t@example.invalid")
    assert r.returncode != 0 and "the push key path must be absolute" in r.stderr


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


@pytest.mark.parametrize("value", ["1", "y", "yes"])
def test_assume_yes_is_refused_before_anything_runs(value):
    # The SIGN and PUSH prompts publish a signed tag: the operator always types them (ruling 2026-11-19).
    r = _run(["-p", str(SIGNER), "a" * 40, "/nonexistent", "/nonexistent"], ASSUME_YES=value)
    assert r.returncode != 0 and "ASSUME_YES is refused" in r.stderr


def test_check_only_accepts_only_unset_or_1():
    r = _run(["-p", str(SIGNER), "a" * 40, "/nonexistent", "/nonexistent"], CHECK_ONLY="yes")
    assert r.returncode != 0 and "CHECK_ONLY must be unset or 1" in r.stderr


def test_transport_is_ssh_only_with_the_pinned_options():
    text = SIGNER.read_text()
    assert 'URL="git@github.com:jlcatonjr/baseAgent.git"' in text
    assert "https://github.com/jlcatonjr/baseAgent.git" not in text   # no HTTPS transport
    assert "auth git-credential" not in text                          # no credential helper for git
    assert "GIT_TERMINAL_PROMPT=0" in text
    for opt in ("-F /dev/null", "IdentitiesOnly=yes", "IdentityAgent=none", "BatchMode=yes",
                "PasswordAuthentication=no", "KbdInteractiveAuthentication=no", "StrictHostKeyChecking=yes",
                "GlobalKnownHostsFile=/dev/null", "HostKeyAlgorithms=ssh-ed25519", "ControlPath=none"):
        assert opt in text, opt
    assert '"$PUSH_FP" != "$RELEASE_FP"' in text                     # the release key is never a push key
    assert "PUSHX" not in text


@pytest.mark.skipif(not os.access("/usr/bin/ssh-keygen", os.X_OK), reason="needs ssh-keygen")
def test_the_pinned_host_key_has_the_published_fingerprint(tmp_path):
    text = SIGNER.read_text()
    key = text.split('GITHUB_HOSTKEY="', 1)[1].split('"', 1)[0]
    fp = text.split('GITHUB_HOSTKEY_FP="', 1)[1].split('"', 1)[0]
    assert fp == "SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU"   # GitHub's published ed25519 fingerprint
    (tmp_path / "k.pub").write_text(key + "\n")
    out = subprocess.run(["/usr/bin/ssh-keygen", "-lf", str(tmp_path / "k.pub")], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.split()[1] == fp


def test_check_only_stops_before_the_sign_prompt_and_no_tag_is_deleted_or_moved():
    text = SIGNER.read_text()
    assert text.index('if [[ "$CHECK_ONLY" == 1 ]]; then') < text.index('ask "SIGN')
    for bad in ("tag -d", "tag --delete", "push --delete", "--force", "tag -f"):
        assert bad not in text, bad
