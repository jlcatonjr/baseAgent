"""Tests for wasm/scripts/npm-audit-accept.mjs — the @security C1 npm-audit acceptance filter.

The installer (wasm/scripts/00-install-toolchain.sh) proceeds past a critical `npm audit` finding ONLY
when NPM_AUDIT_ACCEPT is set AND this filter exits 0: every critical finding must be one of the three
accepted `decompress` advisories reached solely via decompress <- @bytecodealliance/weval. Fixtures
under tests/fixtures/npm_audit/ are derived from the real `npm audit --package-lock-only --json` of the
pinned set (2026-09-29), with the chain packages raised to critical to exercise the chain rules.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILTER = os.path.join(ROOT, "wasm", "scripts", "npm-audit-accept.mjs")
FIX = os.path.join(ROOT, "tests", "fixtures", "npm_audit")

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def run(fixture: str | None = None, text: str | None = None) -> subprocess.CompletedProcess:
    data = text if text is not None else open(os.path.join(FIX, fixture), encoding="utf-8").read()
    return subprocess.run(["node", FILTER], input=data, capture_output=True, text=True, timeout=60)


def test_real_shaped_decompress_via_weval_is_accepted():
    r = run("accepted_decompress_via_weval.json")
    assert r.returncode == 0, r.stderr
    assert "only the 3 accepted decompress advisories" in r.stderr


def test_injected_unrelated_critical_is_rejected():
    r = run("rejected_unrelated_critical.json")
    assert r.returncode == 1
    assert "REFUSED" in r.stderr and "evil-pkg" in r.stderr


def test_decompress_with_extra_effect_is_rejected():
    r = run("rejected_decompress_extra_effect.json")
    assert r.returncode == 1
    assert "decompress also required by some-other-extractor" in r.stderr


def test_missing_decompress_finding_is_rejected():
    # An audit with no decompress finding means the accepted set no longer matches reality: re-review.
    r = run(text=json.dumps({"auditReportVersion": 2, "vulnerabilities": {}}))
    assert r.returncode == 1
    assert "expected decompress finding absent" in r.stderr


def test_unreadable_json_is_rejected():
    r = run(text="not json")
    assert r.returncode == 1
    assert "REFUSED" in r.stderr
