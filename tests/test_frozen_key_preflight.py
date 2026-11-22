"""The frozen-key audit preflight (OD10, 2026-11-21): the wrapper fails closed, and both signers run it first.

The wrapper runs infrastructureManagement's audit from a private copy after checking its pinned sha256s. These tests
never need that checkout: they cover the fail-closed paths and the wiring, plus one live run when the checkout and the
pinned interpreter are present.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "scripts" / "operator" / "frozen-key-audit.sh"
SIGN_RELEASE = ROOT / "scripts" / "operator" / "sign-release.sh"
SIGN_DECISION = ROOT / "scripts" / "sign_security_decision.py"
PY313 = Path("/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13")
IM = Path.home() / "githubrepositories" / "infrastructureManagement"


def _run(env_extra: dict[str, str], *args: str, p: bool = True) -> subprocess.CompletedProcess:
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), **env_extra}
    cmd = ["/bin/bash", "-p", str(WRAPPER), *args] if p else ["/bin/bash", str(WRAPPER), *args]
    return subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=120)


def _pins() -> tuple[str, str]:
    text = WRAPPER.read_text()
    get = lambda k: next(ln.split("=", 1)[1].split()[0] for ln in text.splitlines() if ln.startswith(k + "="))
    return get("AUDIT_SHA256"), get("BASELINE_SHA256")


def test_pins_are_full_sha256s_and_the_interpreter_is_not_configurable():
    audit, base = _pins()
    assert len(audit) == 64 and len(base) == 64 and all(c in "0123456789abcdef" for c in audit + base)
    text = WRAPPER.read_text()
    assert "PY=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13" in text
    assert "${FROZEN_KEY_AUDIT_PY" not in text and '"$PY" -I' in text and "env -i" in text


def test_refuses_without_bash_p():
    r = _run({}, p=False)
    assert r.returncode == 2 and "/bin/bash -p" in r.stderr


def test_missing_im_checkout_fails_closed(tmp_path):
    r = _run({"IMR": str(tmp_path / "absent")})
    assert r.returncode == 2 and "STOP" in r.stderr and "CLEAN" not in r.stdout


@pytest.mark.skipif(not PY313.exists(), reason="the pinned python.org 3.13 interpreter is not installed here")
def test_tampered_script_or_baseline_fails_closed(tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "references").mkdir()
    (tmp_path / "scripts" / "frozen_key_audit.py").write_text("import sys; sys.exit(0)\n")   # would report clean
    base = WRAPPER.read_text().split('BASE="$IMR/references/', 1)[1].split('"', 1)[0]
    (tmp_path / "references" / base).write_text("{}\n")
    r = _run({"IMR": str(tmp_path)})
    assert r.returncode == 2 and "hash mismatch" in r.stderr and "CLEAN" not in r.stdout


@pytest.mark.skipif(not (PY313.exists() and (IM / "scripts" / "frozen_key_audit.py").exists()),
                    reason="needs the infrastructureManagement checkout and python.org 3.13")
def test_live_audit_of_this_repository_is_clean():
    r = _run({"IMR": str(IM)})
    assert r.returncode == 0, r.stdout + r.stderr
    assert "FROZEN-KEY AUDIT: CLEAN" in r.stdout


def test_sign_release_refuses_frozen_keys_and_audits_before_the_prompt():
    text = SIGN_RELEASE.read_text()
    assert 'FROZEN_KEYS=" op-2026 jim-operator-2026-10 op1 "' in text
    refuse = text.index('[[ "$FROZEN_KEYS" != *" $KEY_ID "* ]]')
    audit = text.index('scripts/operator/frozen-key-audit.sh" "$REPO" || die')
    assert text.index("KEY_ID=") < refuse < text.index("# ---- 1. the record")
    assert audit < text.index('check_only_stop "signing $ARG"') < text.index('ask "Sign release')


@pytest.mark.skipif(os.uname().sysname != "Darwin", reason="sign-release.sh runs only on the operator's Mac")
def test_sign_release_stops_on_a_frozen_key_at_the_pins():
    # The pinned KEY_ID is jim-operator-2026-10 until the OD10 rotation. CHECK_ONLY=1 skips the terminal check, so the
    # script reaches the pins and must refuse there, before reading the record, a key or the Keychain.
    if "KEY_ID=jim-operator-2026-10" not in SIGN_RELEASE.read_text():
        pytest.skip("KEY_ID has moved off the frozen key")
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "CHECK_ONLY": "1"}
    r = subprocess.run(["/bin/bash", "-p", str(SIGN_RELEASE), "references/releases/x.json"], env=env,
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    assert r.returncode == 1 and "jim-operator-2026-10 is frozen (OD10" in r.stderr


def test_sign_security_decision_runs_the_audit_before_writing():
    text = SIGN_DECISION.read_text()
    call = text.index('"frozen-key-audit.sh"')
    assert '["/bin/bash", "-p", str(audit)], check=False, timeout=600' in text and "audit_rc != 0" in text
    assert "except subprocess.TimeoutExpired:\n        audit_rc = 2" in text
    assert call < text.index("with args.log.open(") < text.index("write_atomic(args.log")


def test_a_directory_removed_mid_scan_is_not_clean():
    # rev 6 reports "N dirs removed mid-scan" and still exits 0; IM's rule is to re-run, so the wrapper must not say CLEAN.
    text = WRAPPER.read_text()
    i = text.index("dirs removed mid-scan")
    assert text.index('stop "no mid-scan count') > i and text.index('re-run the audit"') > i
    assert text.index('re-run the audit"') < text.index('echo "FROZEN-KEY AUDIT: CLEAN"')
