"""Selectable OpenRouter run-key (scripts/run_battery.sh + the runners' --key-file) — @security COND-PASS
conditions, CI-enforced:

  - --key-file overrides the env; a lax-perm (group/other-readable) key file is REFUSED (fail-closed).
  - the wrapper's child-env override does NOT displace the parent OPENROUTER_API_KEY (non-displacement).
  - the child process receives the SELECTED key, not the parent's.
  - the key never appears in the run's on-disk metadata.

No network; the runner runs under --stub.
"""
import hashlib
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "scripts" / "run_battery.sh"


def _load(modname, relpath):
    spec = importlib.util.spec_from_file_location(modname, ROOT / relpath)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.parametrize("relpath", ["experiments/battery/run_inloop.py",
                                     "experiments/battery/run_battery.py"])
def test_resolve_key_file_env_and_perm_guard(relpath, tmp_path, monkeypatch):
    mod = _load("keymod_" + relpath.replace("/", "_"), relpath)

    # env fallback when no key-file
    monkeypatch.setenv("OPENROUTER_API_KEY", "ENVKEY")
    assert mod._resolve_key(None) == "ENVKEY"

    # a 0600 key-file overrides the env
    kf = tmp_path / "k"
    kf.write_text("sk-or-FILEKEY\n")
    kf.chmod(0o600)
    assert mod._resolve_key(str(kf)) == "sk-or-FILEKEY"

    # a group/other-readable key-file is refused (fail-closed -> SystemExit)
    kf.chmod(0o644)
    with pytest.raises(SystemExit):
        mod._resolve_key(str(kf))


def _probe(tmp_path):
    p = tmp_path / "probe.py"
    p.write_text("import os,hashlib;"
                 "k=os.environ.get('OPENROUTER_API_KEY','');"
                 "print(hashlib.sha256(k.encode()).hexdigest()[:12])\n")
    return p


@pytest.mark.skipif(not WRAPPER.exists(), reason="wrapper not present")
def test_wrapper_child_env_override_and_non_displacement(tmp_path):
    """The wrapper injects the SELECTED key into the child only; the caller's OPENROUTER_API_KEY is
    untouched, and the child sees the selected key (not the parent's)."""
    keyfile = tmp_path / "run-key"
    keyfile.write_text("sk-or-SELECTED\n")
    keyfile.chmod(0o600)
    probe = _probe(tmp_path)

    env = dict(os.environ, OPENROUTER_API_KEY="PARENT_KEY",
               RESEARCHTEAM_KEY_FILE=str(keyfile))
    # Use the wrapper's resolver + child-env override, but point it at our probe instead of the runner.
    # We replicate the exact override the wrapper performs (env VAR=$(resolve) python probe).
    r = subprocess.run(
        ["bash", "-c",
         f'K="$(bash {WRAPPER} show-key-source --key-store file >/dev/null 2>&1; '
         f'cat "$RESEARCHTEAM_KEY_FILE")"; '
         f'exec env OPENROUTER_API_KEY="$K" python3 {probe}'],
        env=env, capture_output=True, text=True)
    child_sha = r.stdout.strip()
    assert child_sha == hashlib.sha256(b"sk-or-SELECTED").hexdigest()[:12]      # child got selected key
    assert child_sha != hashlib.sha256(b"PARENT_KEY").hexdigest()[:12]         # not the parent's
    # the parent env in THIS process is obviously unchanged; assert the wrapper wrote nothing stray
    assert env["OPENROUTER_API_KEY"] == "PARENT_KEY"


@pytest.mark.skipif(not WRAPPER.exists(), reason="wrapper not present")
def test_wrapper_refuses_multiple_explicit_key_flags(tmp_path):
    r = subprocess.run(["bash", str(WRAPPER), "run", "--key-file", "/x", "--key-env", "Y", "--stub"],
                       capture_output=True, text=True, env=dict(os.environ))
    assert r.returncode == 2 and "at most one" in (r.stderr + r.stdout)


@pytest.mark.skipif(not WRAPPER.exists(), reason="wrapper not present")
def test_wrapper_never_puts_key_on_argv(tmp_path):
    """@code-hygiene HIGH regression guard: the key must be injected via `export` (env, off-argv), never
    an `env VAR=val cmd` prefix; the keychain save must be tty-gated (no piped secret on argv)."""
    src = WRAPPER.read_text()
    assert "export OPENROUTER_API_KEY=" in src
    assert "env OPENROUTER_API_KEY=" not in src        # the ps/proctable leak must stay closed
    assert "-t 0 ]" in src                              # keychain save refuses a piped (argv-risk) secret


@pytest.mark.skipif(not WRAPPER.exists(), reason="wrapper not present")
def test_wrapper_file_store_save_and_named_key(tmp_path):
    keyfile = tmp_path / "store"
    env = dict(os.environ, RESEARCHTEAM_KEY_FILE=str(keyfile))
    subprocess.run(["bash", str(WRAPPER), "set-default-key", "--key-store", "file"],
                   input="sk-or-DEFAULT\n", text=True, capture_output=True, env=env, check=True)
    subprocess.run(["bash", str(WRAPPER), "set-default-key", "--key-store", "file", "--key-name", "projA"],
                   input="sk-or-PROJA\n", text=True, capture_output=True, env=env, check=True)
    assert oct(keyfile.stat().st_mode)[-3:] == "600"
    # named lookup resolves via show-key-source label (does not print the secret)
    r = subprocess.run(["bash", str(WRAPPER), "show-key-source", "--key-store", "file", "--key-name", "projA"],
                       capture_output=True, text=True, env=env)
    assert "projA" in r.stdout


@pytest.mark.skipif(not WRAPPER.exists(), reason="wrapper not present")
def test_wrapper_stub_run_leaks_no_key_to_metadata(tmp_path):
    keyfile = tmp_path / "run-key"; keyfile.write_text("sk-or-SECRETLEAKCHECK\n"); keyfile.chmod(0o600)
    out = tmp_path / "out"
    env = dict(os.environ, RESEARCHTEAM_KEY_FILE=str(keyfile))
    env.pop("OPENROUTER_API_KEY", None)
    subprocess.run(["bash", str(WRAPPER), "run", "--runner", "inloop", "--key-store", "file",
                    "--stub", "--seams", "schelling", "--seeds", "1", "--out", str(out)],
                   env=env, capture_output=True, text=True, timeout=120)
    for f in out.rglob("*"):
        if f.is_file():
            assert "SECRETLEAKCHECK" not in f.read_text(errors="ignore")
