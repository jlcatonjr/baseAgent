"""Unit tests for scripts/watcher/baseagent_watcher.py (Phase 1 GitHub watcher)."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest

WATCHER_DIR = Path(__file__).resolve().parents[1] / "scripts" / "watcher"
sys.path.insert(0, str(WATCHER_DIR))

import baseagent_watcher as bw  # noqa: E402


def _make_decisions_log(tmp_path: Path, rows: list[tuple[str, str, str]]) -> Path:
    p = tmp_path / "security-decisions.log.csv"
    lines = ["timestamp,family,decision"]
    for ts, fam, dec in rows:
        lines.append(f"{ts},{fam},{dec}")
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def test_portable_dir_lock_and_stale_pid_recovery(tmp_path: Path) -> None:
    lock_dir = tmp_path / "lock"
    lock = bw.PortableDirLock(lock_dir)
    assert lock.acquire() is True
    # Active PID cannot be stolen
    assert bw.PortableDirLock(lock_dir).acquire() is False
    lock.release()
    assert not lock_dir.exists()

    # Simulate stale lock with a dead PID
    lock_dir.mkdir()
    (lock_dir / "pid").write_text("99999999\n", encoding="utf-8")
    assert lock.acquire() is True
    assert int((lock_dir / "pid").read_text(encoding="utf-8").strip()) == os.getpid()
    lock.release()


def test_kill_switch_stop_file_and_decisions_log(tmp_path: Path) -> None:
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    log = _make_decisions_log(tmp_path, [])
    assert bw.check_kill_switch(cfg, log)[0] is False

    (cfg / "STOP").write_text("halt\n", encoding="utf-8")
    halted, reason = bw.check_kill_switch(cfg, log)
    assert halted is True
    assert "STOP" in reason
    (cfg / "STOP").unlink()

    log_halt = _make_decisions_log(tmp_path, [("2026-12-14T22:00:00Z", "baseagent-watcher", "HALT")])
    assert bw.check_kill_switch(cfg, log_halt)[0] is True

    log_retract = _make_decisions_log(
        tmp_path,
        [
            ("2026-12-14T22:00:00Z", "baseagent-watcher", "HALT"),
            ("2026-12-14T22:05:00Z", "baseagent-watcher", "RETRACT"),
        ],
    )
    assert bw.check_kill_switch(cfg, log_retract)[0] is False


def test_numeric_author_allowlist_and_fork_and_bot_rejection() -> None:
    allow = {101: "jlcatonjr", 202: "jsschuler", 303: "selfreferencing"}
    assert bw.is_trusted_event({"author_id": 202, "author_login": "jsschuler"}, allow, bot_user_id=999)[0] is True
    assert bw.is_trusted_event({"author_id": 404, "author_login": "outsider"}, allow, bot_user_id=999)[0] is False
    assert bw.is_trusted_event({"author_id": 202, "author_login": "jsschuler", "is_fork": True}, allow)[0] is False
    assert bw.is_trusted_event({"author_id": 999, "author_login": "fleet-agent[bot]"}, allow, bot_user_id=999)[0] is False


def test_phase1_draft_only_zero_token_fast_path_caps_and_s8_logs(tmp_path: Path) -> None:
    cfg = tmp_path / "cfg"
    logger = bw.WatcherLogger(cfg / "logs")
    log = _make_decisions_log(tmp_path, [])
    executor = bw.GitHubAppExecutor(cfg, log, logger)
    state = bw.WatcherState()
    allow = {101: "jlcatonjr", 202: "jsschuler"}

    # Zero-token fast path: triage_fn must not be called when events is empty
    calls = 0

    def triage_fn(ev: dict) -> str:
        nonlocal calls
        calls += 1
        if ev["id"] == "ev-draft":
            return json.dumps({"verdict": "DRAFT_REPLY", "reason": "ack", "draft_reply": "Thanks for flagging."})
        return json.dumps({"verdict": "DEV_OR_REMEDIATION", "reason": "fix", "draft_reply": ""})

    bw.process_events(
        events=[],
        allowed_user_ids=allow,
        bot_user_id=999,
        state=state,
        executor=executor,
        logger=logger,
        triage_fn=triage_fn,
        today="2026-12-14",
    )
    assert calls == 0

    # Phase 2 & Phase 3 hooks must fail closed in Phase 1
    assert bw.AUTO_SEND_ENABLED is False
    assert bw.AUTO_MERGE_ENABLED is False
    with pytest.raises(bw.PhaseBoundaryError):
        executor.send_reply_phase2_hook(event_id="ev-draft", target="issue#1", body="hi")
    with pytest.raises(bw.PhaseBoundaryError):
        executor.merge_pr_phase3_hook(pr_number=1, head_sha="abc")

    # Draft reply + daily PR cap (max 2) + idempotency key
    events = [
        {"id": "ev-draft", "author_id": 202, "author_login": "jsschuler", "target": "issue#1", "head_sha": "aaa"},
        {"id": "ev-draft", "author_id": 202, "author_login": "jsschuler", "target": "issue#1", "head_sha": "aaa"},
        {"id": "ev-pr-1", "author_id": 101, "author_login": "jlcatonjr", "target": "branch/dev", "head_sha": "bbb"},
        {"id": "ev-pr-2", "author_id": 101, "author_login": "jlcatonjr", "target": "branch/dev", "head_sha": "ccc"},
        {"id": "ev-pr-3", "author_id": 101, "author_login": "jlcatonjr", "target": "branch/dev", "head_sha": "ddd"},
    ]
    stats = bw.process_events(
        events=events,
        allowed_user_ids=allow,
        bot_user_id=999,
        state=state,
        executor=executor,
        logger=logger,
        triage_fn=triage_fn,
        today="2026-12-14",
    )
    assert stats["drafted"] == 1
    assert stats["dev_prs"] == 2
    assert stats["escalated"] == 1
    assert (cfg / "outbox" / "ev-draft.json").exists()

    # S-8 check: no local home paths in logs
    logger.record_alert("INFO", "TEST", "path /Users/someone/secret should be redacted")
    alerts_text = (cfg / "logs" / "watcher-alerts.log").read_text(encoding="utf-8")
    assert "/Users/" not in alerts_text
    assert "<redacted-path>" in alerts_text


def test_heartbeat_staleness_alert(tmp_path: Path) -> None:
    logger = bw.WatcherLogger(tmp_path / "logs")
    now = time.time()
    state = bw.WatcherState(last_success_epoch=now - (4 * 3600))
    assert bw.check_heartbeat_staleness(state, logger, now_epoch=now) is True
    assert "HEARTBEAT_STALE" in (tmp_path / "logs" / "watcher-alerts.log").read_text(encoding="utf-8")


def test_triage_recipe_has_no_extensions() -> None:
    recipe = (WATCHER_DIR / "triage-recipe.yaml").read_text(encoding="utf-8")
    assert 'model: "qwen/qwen4-35b-a3b"' in recipe
    assert "extensions: []" in recipe
