"""O10 — operator-configurable alert thresholds (serve/telemetry.alert_rules_from_config).

Proves real SLO values can be injected via a JSON rules file OR per-rule threshold env overrides, and
that every malformed input is rejected fail-closed (no partial/placeholder set ever silently loads).
"""
import json

import pytest

from serve.telemetry import (
    ALERT_RULES_FILE_ENV, ALERT_THRESHOLD_ENV_PREFIX, AlertRuleError, DEFAULT_ALERT_RULES,
    alert_rules_from_config,
)


def _by_id(rules):
    return {r.id: r for r in rules}


def test_no_config_returns_validated_defaults():
    rules = alert_rules_from_config(env={})
    assert len(rules) == len(DEFAULT_ALERT_RULES)
    assert _by_id(rules)["dlp-block-rate"].threshold == 0.05  # placeholder default unchanged


def test_env_threshold_override_applies():
    env = {f"{ALERT_THRESHOLD_ENV_PREFIX}dlp_block_rate": "0.02",
           f"{ALERT_THRESHOLD_ENV_PREFIX}volume_anomaly": "250"}
    rules = _by_id(alert_rules_from_config(env=env))
    assert rules["dlp-block-rate"].threshold == 0.02
    assert rules["volume-anomaly"].threshold == 250.0
    assert rules["injection-hit"].threshold == 1  # untouched


def test_env_unknown_rule_id_fails_closed():
    with pytest.raises(AlertRuleError):
        alert_rules_from_config(env={f"{ALERT_THRESHOLD_ENV_PREFIX}not_a_rule": "1"})


def test_env_non_numeric_threshold_fails_closed():
    with pytest.raises(AlertRuleError):
        alert_rules_from_config(env={f"{ALERT_THRESHOLD_ENV_PREFIX}dlp_block_rate": "high"})


def test_rules_file_replaces_defaults(tmp_path):
    rf = tmp_path / "rules.json"
    rf.write_text(json.dumps([
        {"id": "my-slo", "signal": "egress.dlp.block.rate", "threshold": 0.01,
         "window": 120, "severity": "critical"},
    ]))
    rules = alert_rules_from_config(env={ALERT_RULES_FILE_ENV: str(rf)})
    assert [r.id for r in rules] == ["my-slo"]
    assert rules[0].threshold == 0.01


def test_rules_file_not_a_list_fails_closed(tmp_path):
    rf = tmp_path / "bad.json"
    rf.write_text(json.dumps({"id": "x"}))  # object, not a list
    with pytest.raises(AlertRuleError):
        alert_rules_from_config(env={ALERT_RULES_FILE_ENV: str(rf)})


def test_missing_rules_file_fails_closed(tmp_path):
    with pytest.raises(AlertRuleError):
        alert_rules_from_config(env={ALERT_RULES_FILE_ENV: str(tmp_path / "nope.json")})


def test_rules_file_with_unknown_field_fails_closed(tmp_path):
    rf = tmp_path / "extra.json"
    rf.write_text(json.dumps([
        {"id": "x", "signal": "s", "threshold": 1, "window": 60, "severity": "warning", "bogus": 1},
    ]))
    with pytest.raises(AlertRuleError):
        alert_rules_from_config(env={ALERT_RULES_FILE_ENV: str(rf)})
