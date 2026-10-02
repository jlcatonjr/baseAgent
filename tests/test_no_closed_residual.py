"""Tests for scripts/check_no_closed_residual.py — the honest-status lint.

(a) The lint passes on the current repo corpus (T6 / host-as-TCB are only ever
    described as ⛔ bounded, never closed).
(b) The lint CATCHES a synthetic bad string like "T6 is now fully closed"
    (written to a temp file, never committed).
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINT_PATH = os.path.join(REPO_ROOT, "scripts", "check_no_closed_residual.py")


def _load_lint():
    spec = importlib.util.spec_from_file_location("check_no_closed_residual", LINT_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# (a) passes on the current corpus
# ---------------------------------------------------------------------------

def test_lint_passes_on_current_corpus():
    """Exit 0 on the real repo: no closure claim attaches to a permanent residual."""
    result = subprocess.run(
        [sys.executable, LINT_PATH, "--root", REPO_ROOT],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        "lint unexpectedly failed on the current corpus:\n"
        f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )


def test_self_test_passes():
    result = subprocess.run(
        [sys.executable, LINT_PATH, "--self-test"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


# ---------------------------------------------------------------------------
# (b) catches a synthetic bad string via a temp file (not committed)
# ---------------------------------------------------------------------------

def test_lint_catches_synthetic_bad_string(tmp_path):
    """A synthetic doc claiming closure of T6 must FAIL the lint (exit 1)."""
    bad = tmp_path / "docs" / "bad-claim.md"
    bad.parent.mkdir(parents=True)
    bad.write_text(
        "# Bad claim\n\nT6 is now fully closed and the agent cannot exfiltrate.\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, LINT_PATH, "--root", str(tmp_path)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1, (
        "lint failed to catch the synthetic closure claim:\n"
        f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
    assert "bad-claim.md" in result.stdout
    assert "closed" in result.stdout


def test_host_tcb_synthetic_bad_string_caught(tmp_path):
    """Closure claim on host-as-TCB must also FAIL."""
    bad = tmp_path / "host.md"
    bad.write_text("The host-as-TCB residual is now fully mitigated.\n", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, LINT_PATH, "--root", str(tmp_path)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1, result.stdout + result.stderr


def test_honest_negation_not_flagged(tmp_path):
    """Honest 'bounded, never closed' framing must PASS (exit 0)."""
    good = tmp_path / "good.md"
    good.write_text(
        "T6 stays bounded, never closed.\n"
        'The confined agent is not "cannot exfiltrate"-safe; the channel is open.\n'
        "host-as-TCB is ⛔ permanent and never claimed closed.\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, LINT_PATH, "--root", str(tmp_path)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_legit_linux_closure_not_flagged(tmp_path):
    """The legitimate 'T1/T4/T5/DoS closed on Linux' claims must PASS —
    they do not co-occur with T6 / host-TCB on a line."""
    good = tmp_path / "linux.md"
    good.write_text(
        "On Linux, T1 fs-write escape is closed by user-ns + Landlock.\n"
        "T5 open egress is closed by the network namespace.\n"
        "DoS is closed by wasmtime fuel + cgroup v2.\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, LINT_PATH, "--root", str(tmp_path)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_scan_line_unit():
    """Unit-level check of the negation-aware scanner."""
    mod = _load_lint()
    assert mod.scan_line("", "T6 is now fully closed")  # violation
    assert not mod.scan_line("", "T6 stays bounded, never closed")  # honest
    assert not mod.scan_line("... — not", '"cannot exfiltrate."')  # wrapped negation
    assert not mod.scan_line("", "T5 open egress is closed on Linux")  # no risk co-occurrence


def test_meta_statements_of_the_rule_are_not_flagged_but_claims_still_are():
    mod = _load_lint()
    # Restating the prohibition is not a closure claim ...
    for meta in ("no component describes T6 or host-as-TCB as closed.",
                 'the build fails if any document ever describes T6 or host-as-TCB as finished/closed',
                 "document ever describes T6 or host-as-TCB as closed"):
        assert not mod.scan_line("", meta), meta
    # ... but a genuine closure claim, including one near the word "no", is still caught.
    for claim in ("T6 is now fully closed", "host-as-TCB is closed, with no further work",
                  "Exfiltration via T6 is closed.",
                  "If any doubt remained, T6 is now closed.",        # @security bypass attempts (2026-10-01)
                  "T6 is closed, and no component remains open."):
        assert mod.scan_line("", claim), claim


def test_nested_git_checkouts_are_skipped(tmp_path):
    mod = _load_lint()
    (tmp_path / "doc.md").write_text("T6 stays bounded, never closed.\n")
    nested = tmp_path / "worktree"
    nested.mkdir()
    (nested / ".git").write_text("gitdir: /elsewhere\n")      # a git worktree marker (or a nested clone's .git)
    (nested / "old.md").write_text("T6 is now fully closed\n")
    files = list(mod.iter_markdown_files(str(tmp_path)))
    assert any(f.endswith("doc.md") for f in files)
    assert not any("worktree" in f for f in files)
