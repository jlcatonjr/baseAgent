"""Validate serve/deploy/denyprobe/expected-result.json — the RB1 deny-probe contract.

This test ONLY checks that the expected-result contract parses and carries the required keys and a
well-formed probe list. It does NOT run the deny-probe: that needs a toolchain-provisioned build host
(StarlingMonkey via jco/componentize-js) and is operator-OOB (see serve/deploy/denyprobe/README.md).

The deny-side of the SES-in-wasm boundary is PENDING; nothing here asserts it is proven.
"""
from __future__ import annotations

import json
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTRACT_PATH = os.path.join(
    REPO_ROOT, "serve", "deploy", "denyprobe", "expected-result.json"
)

REQUIRED_KEYS = {
    "signal",
    "item",
    "phase",
    "mode",
    "ran_in_session",
    "host_requirement",
    "property_under_test",
    "probes",
    "verdict_values",
    "pass_criterion",
    "verdict",
}

REQUIRED_PROBE_KEYS = {"id", "name", "attempt", "expected"}


def _load():
    with open(CONTRACT_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def test_contract_parses():
    data = _load()
    assert isinstance(data, dict)


def test_required_keys_present():
    data = _load()
    missing = REQUIRED_KEYS - set(data)
    assert not missing, f"missing keys: {sorted(missing)}"


def test_signal_and_item():
    data = _load()
    assert data["signal"] == "denyprobe-verdict"
    assert data["item"] == "RB1"


def test_runs_operator_oob_not_in_session():
    data = _load()
    assert data["ran_in_session"] is False
    assert data["mode"] == "operator-OOB"


def test_probes_well_formed():
    data = _load()
    probes = data["probes"]
    assert isinstance(probes, list) and len(probes) >= 3
    ids = set()
    for probe in probes:
        assert REQUIRED_PROBE_KEYS <= set(probe), f"probe missing keys: {probe}"
        assert probe["expected"] == "DENY"
        ids.add(probe["id"])
    assert {"P1", "P2", "P3"} <= ids


def test_verdict_vocabulary_and_default_pending():
    data = _load()
    assert "PASS" in data["verdict_values"]
    assert "FAIL" in data["verdict_values"]
    # Deny-side is not yet shown in-component: the shipped verdict must stay PENDING.
    assert data["verdict"] == "PENDING"


def test_pass_criterion_is_all_deny():
    data = _load()
    assert "every probe" in data["pass_criterion"].lower()
    assert "deny" in data["pass_criterion"].lower()
