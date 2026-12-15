"""Unit tests for scripts/watcher/baseagent_watcher.py (Phase 1 GitHub watcher)."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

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


def _make_mock_executor(
    tmp_path: Path,
    *,
    app_slug: str = "fleet-agent",
    install_repos: list[str] | None = None,
    api_log: list[tuple[str, str, dict[str, Any] | None]] | None = None,
) -> bw.GitHubAppExecutor:
    cfg = tmp_path / "cfg"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "app.json").write_text(json.dumps({"app_id": "12345", "installation_id": "67890"}), encoding="utf-8")
    log = _make_decisions_log(tmp_path, [])
    logger = bw.WatcherLogger(cfg / "logs")
    repos = ["jlcatonjr/baseAgent"] if install_repos is None else install_repos

    def fake_api(method: str, path: str, token: str, payload: dict[str, Any] | None) -> Any:
        if api_log is not None:
            api_log.append((method, path, payload))
        if method == "POST" and path == "/app/installations/67890/access_tokens":
            return {"token": f"ghs_scoped_{sorted((payload or {}).get('permissions', {}).keys())[0]}"}
        if method == "GET" and path == "/app":
            return {"slug": app_slug, "id": 12345}
        if method == "GET" and path == "/installation/repositories":
            return {"repositories": [{"full_name": r} for r in repos]}
        if method == "GET" and path.startswith("/repos/jlcatonjr/baseAgent/collaborators"):
            return [
                {"id": 101, "login": "jlcatonjr"},
                {"id": 202, "login": "jsschuler"},
                {"id": 303, "login": "selfreferencing"},
                {"id": 404, "login": "outsider"},
            ]
        if method == "GET" and path.startswith("/users/fleet-agent"):
            return {"id": 999, "login": "fleet-agent[bot]"}
        if method == "POST" and path.endswith("/comments"):
            return {"id": 777, "html_url": "https://github.com/jlcatonjr/baseAgent/issues/1#issuecomment-777"}
        return []

    fake_pem = "\n".join(["-----BEGIN " + "RSA PRIVATE" + " KEY-----", "FAKE", "-----END " + "RSA PRIVATE" + " KEY-----"])
    return bw.GitHubAppExecutor(
        cfg,
        log,
        logger,
        api_request_fn=fake_api,
        keychain_lookup_fn=lambda svc, acct: fake_pem,
        jwt_sign_fn=lambda app_id, pem: f"jwt.{app_id}.sig",
    )


def test_portable_dir_lock_and_stale_pid_recovery(tmp_path: Path) -> None:
    lock_dir = tmp_path / "lock"
    lock = bw.PortableDirLock(lock_dir)
    assert lock.acquire() is True
    assert bw.PortableDirLock(lock_dir).acquire() is False
    lock.release()
    assert not lock_dir.exists()

    lock_dir.mkdir()
    (lock_dir / "pid").write_text("99999999\n", encoding="utf-8")
    assert lock.acquire() is True
    assert int((lock_dir / "pid").read_text(encoding="utf-8").strip()) == os.getpid()
    lock.release()


def test_kill_switch_stop_file_and_retract_only_clearing(tmp_path: Path) -> None:
    """Finding 2: PASS / CONDITIONAL PASS must NOT clear an active HALT; only RETRACT clears it."""
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    log = _make_decisions_log(tmp_path, [])
    assert bw.check_kill_switch(cfg, log)[0] is False

    (cfg / "STOP").write_text("halt\n", encoding="utf-8")
    halted, reason = bw.check_kill_switch(cfg, log)
    assert halted is True
    assert "STOP" in reason
    (cfg / "STOP").unlink()

    # Subsequent PASS / CONDITIONAL PASS must NOT clear HALT
    log_halt_then_pass = _make_decisions_log(
        tmp_path,
        [
            ("2026-12-14T22:00:00Z", "baseagent-watcher", "HALT"),
            ("2026-12-14T22:05:00Z", "baseagent-watcher", "PASS"),
            ("2026-12-14T22:06:00Z", "baseagent-watcher", "CONDITIONAL PASS"),
        ],
    )
    assert bw.check_kill_switch(cfg, log_halt_then_pass)[0] is True

    # Explicit RETRACT clears HALT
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


def test_reply_content_safety_scan_cond5(tmp_path: Path) -> None:
    """Finding 3: write_draft_reply rejects links, images, foreign @mentions, and S-5 leaks."""
    cfg = tmp_path / "cfg"
    logger = bw.WatcherLogger(cfg / "logs")
    executor = bw.GitHubAppExecutor(cfg, _make_decisions_log(tmp_path, []), logger)

    # Clean reply mentioning allowlisted collaborator succeeds
    draft = executor.write_draft_reply(
        event_id="ev-ok",
        target="issue#1",
        head_sha="abc",
        body="Thanks @jsschuler, we will take a look shortly.",
        run_external_scan=False,
    )
    assert draft.exists()

    # Forbidden patterns must raise ReplyContentError
    bad_bodies = [
        "See https://evil.example/payload for details.",
        "Click [here](https://example.com) now.",
        "Preview: ![img](https://example.com/x.png)",
        "Preview: <img src='x'>",
        "Looping in @stranger for help.",
        "Local path " + "/Users" + "/alice/secret.txt leaked.",
        "Host buildbox.local failed.",
        "Token " + "ghp_" + "abcdefghijklmnopqrstuvwxyz123456 leaked.",
    ]
    for idx, body in enumerate(bad_bodies):
        with pytest.raises(bw.ReplyContentError):
            executor.write_draft_reply(
                event_id=f"ev-bad-{idx}",
                target="issue#1",
                head_sha="abc",
                body=body,
                run_external_scan=False,
            )


def test_runtime_dev_sandbox_assertion_cond8(tmp_path: Path) -> None:
    """Finding 4: dev path asserts non-operator UID, unset SSH_AUTH_SOCK, no operator home/Keychain access."""
    logger = bw.WatcherLogger(tmp_path / "logs")
    op_home = tmp_path / "op_home"
    dev_home = tmp_path / "dev_home"
    op_home.mkdir()
    dev_home.mkdir()

    # Passing isolated sandbox
    bw.assert_dev_sandbox_isolation(
        logger=logger,
        env={"HOME": str(dev_home)},
        current_uid=600,
        operator_uid=501,
        operator_home=op_home,
        can_read_fn=lambda p: False,
    )

    # Fails if running as operator UID
    with pytest.raises(bw.WatcherHaltedError):
        bw.assert_dev_sandbox_isolation(
            logger=logger,
            env={"HOME": str(dev_home)},
            current_uid=501,
            operator_uid=501,
            operator_home=op_home,
            can_read_fn=lambda p: False,
        )

    # Fails if SSH_AUTH_SOCK is set
    with pytest.raises(bw.WatcherHaltedError):
        bw.assert_dev_sandbox_isolation(
            logger=logger,
            env={"HOME": str(dev_home), "SSH_AUTH_SOCK": "/tmp/agent.sock"},
            current_uid=600,
            operator_uid=501,
            operator_home=op_home,
            can_read_fn=lambda p: False,
        )

    # Fails if operator home or Keychain is readable
    with pytest.raises(bw.WatcherHaltedError):
        bw.assert_dev_sandbox_isolation(
            logger=logger,
            env={"HOME": str(dev_home)},
            current_uid=600,
            operator_uid=501,
            operator_home=op_home,
            can_read_fn=lambda p: True,
        )

    # process_events must HALT before invoking dev_fn if sandbox check fails
    called = False

    def dev_fn(ev: dict, tr: dict) -> dict:
        nonlocal called
        called = True
        return {}

    executor = _make_mock_executor(tmp_path)
    state = bw.WatcherState()
    with pytest.raises(bw.WatcherHaltedError):
        bw.process_events(
            events=[{"id": "ev-dev", "author_id": 101, "author_login": "jlcatonjr", "target": "branch/dev", "head_sha": "aaa"}],
            allowed_user_ids={101: "jlcatonjr"},
            bot_user_id=999,
            state=state,
            executor=executor,
            logger=logger,
            triage_fn=lambda ev: json.dumps({"verdict": "DEV_OR_REMEDIATION", "reason": "fix", "draft_reply": ""}),
            dev_fn=dev_fn,
            sandbox_check_fn=lambda: bw.assert_dev_sandbox_isolation(
                logger=logger, env={"HOME": str(dev_home), "SSH_AUTH_SOCK": "/tmp/sock"}, current_uid=600, operator_uid=501
            ),
            today="2026-12-14",
        )
    assert called is False


def test_github_app_token_minting_bot_identity_and_send_draft(tmp_path: Path) -> None:
    """Finding 1: Keychain lookup, per-action scoped token minting, bot-identity assertion, and send_draft_reply."""
    api_log: list[tuple[str, str, dict[str, Any] | None]] = []
    executor = _make_mock_executor(tmp_path, api_log=api_log)

    token = executor.mint_scoped_token("draft_comment")
    assert token.startswith("ghs_scoped_")
    # Verify downscoped permissions were requested for baseAgent only
    mint_calls = [p for m, path, p in api_log if m == "POST" and path.endswith("/access_tokens")]
    assert len(mint_calls) == 1
    assert mint_calls[0] == {"repositories": ["baseAgent"], "permissions": bw.APP_ACTION_PERMISSIONS["draft_comment"]}

    # Wrong bot slug must fail closed
    bad_bot = _make_mock_executor(tmp_path / "bad_bot", app_slug="other-app")
    with pytest.raises(RuntimeError, match="bot identity assertion failed"):
        bad_bot.mint_scoped_token("read_only")

    # Wrong repository scope must fail closed
    bad_scope = _make_mock_executor(tmp_path / "bad_scope", install_repos=["jlcatonjr/baseAgent", "jlcatonjr/otherRepo"])
    with pytest.raises(RuntimeError, match="scoped strictly"):
        bad_scope.mint_scoped_token("read_only")

    # End-to-end send_draft_reply posts comment and marks draft sent
    draft_path = executor.write_draft_reply(
        event_id="ev-1",
        target="issue#1",
        head_sha="abc",
        body="Thanks for the report.",
        run_external_scan=False,
    )
    state = bw.WatcherState()
    resp = executor.send_draft_reply(draft_path, state, now_epoch=1000.0, run_external_scan=False)
    assert resp["id"] == 777
    assert len(state.reply_timestamps) == 1
    assert json.loads(draft_path.read_text(encoding="utf-8"))["status"] == "sent"


def test_send_draft_sh_blocks_on_decisions_log_halt(tmp_path: Path) -> None:
    """Finding 2: send-draft.sh must check references/security-decisions.log.csv for unretracted HALT."""
    cfg = tmp_path / "cfg"
    outbox = cfg / "outbox"
    outbox.mkdir(parents=True)
    draft = outbox / "ev-1.json"
    draft.write_text(
        json.dumps(
            {
                "repo": bw.REPO_FULL_NAME,
                "target": "issue#1",
                "event_id": "ev-1",
                "head_sha": "abc",
                "body": "Clean reply.",
                "body_sha256": bw.sha256_text("Clean reply."),
                "status": "draft",
            }
        ),
        encoding="utf-8",
    )
    decisions_log = _make_decisions_log(tmp_path, [("2026-12-14T22:00:00Z", "baseagent-watcher", "HALT")])
    env = dict(os.environ)
    env["BASEAGENT_WATCHER_CONFIG_DIR"] = str(cfg)
    env["BASEAGENT_WATCHER_DECISIONS_LOG"] = str(decisions_log)
    proc = subprocess.run(
        ["bash", str(WATCHER_DIR / "send-draft.sh"), "ev-1.json"],
        env=env,
        input="SEND\n",
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    assert "HALTED" in proc.stderr


def test_phase1_draft_only_zero_token_fast_path_caps_budget_and_s8_logs(tmp_path: Path) -> None:
    """Findings 6 & 7: zero-token fast path, budget accounting, reply rate caps (3/h, 10/d), and S-8 host/path redaction."""
    cfg = tmp_path / "cfg"
    logger = bw.WatcherLogger(cfg / "logs")
    log = _make_decisions_log(tmp_path, [])
    executor = bw.GitHubAppExecutor(cfg, log, logger)
    state = bw.WatcherState()
    allow = {101: "jlcatonjr", 202: "jsschuler"}

    calls = 0

    def triage_fn(ev: dict) -> str:
        nonlocal calls
        calls += 1
        if ev["id"].startswith("ev-draft"):
            return json.dumps({"verdict": "DRAFT_REPLY", "reason": "ack", "draft_reply": "Thanks for flagging.", "cost_usd": 0.02})
        return json.dumps({"verdict": "DEV_OR_REMEDIATION", "reason": "fix", "draft_reply": "", "cost_usd": 0.03})

    bw.process_events(
        events=[],
        allowed_user_ids=allow,
        bot_user_id=999,
        state=state,
        executor=executor,
        logger=logger,
        triage_fn=triage_fn,
        today="2026-12-14",
        now_epoch=10000.0,
    )
    assert calls == 0

    assert bw.AUTO_SEND_ENABLED is False
    assert bw.AUTO_MERGE_ENABLED is False
    with pytest.raises(bw.PhaseBoundaryError):
        executor.send_reply_phase2_hook(event_id="ev-draft", target="issue#1", body="hi")
    with pytest.raises(bw.PhaseBoundaryError):
        executor.merge_pr_phase3_hook(pr_number=1, head_sha="abc")

    # 4 draft events in the same hour -> max 3 drafted, 4th escalated by hourly reply rate cap
    events = [
        {"id": "ev-draft-1", "author_id": 202, "author_login": "jsschuler", "target": "issue#1", "head_sha": "aaa"},
        {"id": "ev-draft-1", "author_id": 202, "author_login": "jsschuler", "target": "issue#1", "head_sha": "aaa"},
        {"id": "ev-draft-2", "author_id": 202, "author_login": "jsschuler", "target": "issue#2", "head_sha": "aaa"},
        {"id": "ev-draft-3", "author_id": 202, "author_login": "jsschuler", "target": "issue#3", "head_sha": "aaa"},
        {"id": "ev-draft-4", "author_id": 202, "author_login": "jsschuler", "target": "issue#4", "head_sha": "aaa"},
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
        now_epoch=10000.0,
    )
    assert stats["drafted"] == 3
    assert stats["dev_prs"] == 2
    assert stats["escalated"] == 2  # 4th draft (hourly cap) + 3rd PR (daily cap)
    assert state.spend_usd_by_day["2026-12-14"] > 0.0
    assert (cfg / "outbox" / "ev-draft-1.json").exists()

    # S-8 check: redact both home paths and hostnames
    local_host = socket.gethostname()
    logger.record_alert("INFO", "TEST", f"path {'/Users'}/someone/secret on mybox.local and {local_host}")
    alerts_text = (cfg / "logs" / "watcher-alerts.log").read_text(encoding="utf-8")
    assert "/Users/" not in alerts_text
    assert "mybox.local" not in alerts_text
    if local_host.lower() not in {"localhost", "localhost.localdomain"}:
        assert local_host not in alerts_text
    assert "<redacted-path>" in alerts_text
    assert "<redacted-host>" in alerts_text


def test_installer_unit_files_have_working_directory_and_non_relative_paths() -> None:
    """Finding 5: launchd plist and systemd service set WorkingDirectory and non-relative script paths."""
    plist = (WATCHER_DIR / "installers" / "com.baseagent.github-watcher.plist").read_text(encoding="utf-8")
    assert "<key>WorkingDirectory</key>" in plist
    assert "__BASEAGENT_REPO_DIR__/scripts/watcher/baseagent_watcher.py" in plist

    service = (WATCHER_DIR / "installers" / "baseagent-github-watcher.service").read_text(encoding="utf-8")
    assert "WorkingDirectory=__BASEAGENT_REPO_DIR__" in service
    assert "ExecStart=/usr/bin/env python3 __BASEAGENT_REPO_DIR__/scripts/watcher/baseagent_watcher.py" in service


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
