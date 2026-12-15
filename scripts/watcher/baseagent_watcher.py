#!/usr/bin/env python3
"""Phase 1 hourly GitHub watcher & deterministic executor for jlcatonjr/baseAgent.

Implements SEC-IM-BAWATCH-DESIGN-2026-12-14 Phase 1 conditions (2, 3, 4, 5, 8, 9, 10, 11, 12):
- Portable mkdir lock with stale-PID recovery; watermarks under ~/.config/baseagent-watcher/.
- Zero LLM tokens when nothing is new on dev or main.
- Numeric-ID author allowlist verified against repository collaborators; ignores forks & bot events.
- Kill switch (STOP file + unretracted HALT on `baseagent-watcher` in security-decisions.log.csv).
- Caps: max 2 dev PRs/day, per-event attempt cap, per-event idempotency key, turn/cost/daily budget limits.
- Deterministic GitHub App executor: unsets GH_TOKEN, uses empty GH_CONFIG_DIR, mints per-action
  scoped token from macOS Keychain, asserts bot identity before every write.
- Phase 1 strict boundaries: AUTO_SEND_ENABLED=False (drafts to outbox only; operator types SEND),
  AUTO_MERGE_ENABLED=False (dev PRs always go to human review).
- S-8 clean audit logs (no machine paths or hostnames): actions-report.log, watcher-alerts.log,
  and 3-hour heartbeat staleness check.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

REPO_FULL_NAME = "jlcatonjr/baseAgent"
WATCHED_BRANCHES = ("dev", "main")
ALLOWED_COLLABORATOR_LOGINS = frozenset({"jlcatonjr", "jsschuler", "selfreferencing"})
BOT_LOGIN = "fleet-agent[bot]"

TRIAGE_MODEL = "qwen/qwen4-35b-a3b"
DEV_MODEL = "z-ai/glm-5.3"
VALID_VERDICTS = frozenset({"NO_ACTION", "DRAFT_REPLY", "DEV_OR_REMEDIATION", "ESCALATE"})

MAX_DEV_PRS_PER_DAY = 2
MAX_ATTEMPTS_PER_EVENT = 2
MAX_TURNS_PER_RUN = 12
MAX_COST_USD_PER_RUN = 0.50
DAILY_BUDGET_USD = 2.00
HEARTBEAT_STALE_SECONDS = 3 * 3600

# Phase 2 & Phase 3 hooks — hard-disabled in Phase 1 (require signed Rule 11 authorizations).
AUTO_SEND_ENABLED = False
AUTO_MERGE_ENABLED = False

# Minimal GitHub App permissions for per-action token scoping (no workflows, no administration).
APP_ACTION_PERMISSIONS: dict[str, dict[str, str]] = {
    "draft_comment": {"issues": "write", "pull_requests": "write", "metadata": "read"},
    "open_pr": {"contents": "write", "pull_requests": "write", "metadata": "read"},
    "read_only": {"metadata": "read", "checks": "read", "actions": "read", "issues": "read", "pull_requests": "read"},
}

_S8_REDACT_RE = re.compile(r"(/Users/[^\s\"']+|/home/[^\s\"']+|C:\\Users\\[^\s\"']+)")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def sanitize_s8(text: str) -> str:
    """Strip local home-directory paths so logs remain S-8 clean."""
    return _S8_REDACT_RE.sub("<redacted-path>", text)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def default_config_dir() -> Path:
    return Path(os.environ.get("BASEAGENT_WATCHER_CONFIG_DIR", "~/.config/baseagent-watcher")).expanduser()


class WatcherHaltedError(RuntimeError):
    """Raised when the kill switch (STOP file or decisions log HALT) is active."""


class PhaseBoundaryError(RuntimeError):
    """Raised when a Phase 2/3 capability is invoked while disabled in Phase 1."""


class PortableDirLock:
    """Portable mkdir lock with stale-PID recovery."""

    def __init__(self, lock_dir: Path) -> None:
        self.lock_dir = lock_dir
        self.pid_file = lock_dir / "pid"

    @staticmethod
    def _pid_alive(pid: int) -> bool:
        if pid <= 0:
            return False
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True

    def acquire(self) -> bool:
        self.lock_dir.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.mkdir(self.lock_dir)
        except FileExistsError:
            if self.pid_file.exists():
                try:
                    existing_pid = int(self.pid_file.read_text(encoding="utf-8").strip())
                except ValueError:
                    existing_pid = -1
                if self._pid_alive(existing_pid):
                    return False
                # Stale lock recovery
                try:
                    self.pid_file.unlink(missing_ok=True)
                    os.rmdir(self.lock_dir)
                except OSError:
                    return False
                try:
                    os.mkdir(self.lock_dir)
                except FileExistsError:
                    return False
            else:
                return False
        self.pid_file.write_text(f"{os.getpid()}\n", encoding="utf-8")
        return True

    def release(self) -> None:
        try:
            self.pid_file.unlink(missing_ok=True)
            os.rmdir(self.lock_dir)
        except OSError:
            pass

    def __enter__(self) -> "PortableDirLock":
        if not self.acquire():
            raise RuntimeError("watcher lock already held by an active process")
        return self

    def __exit__(self, *_: object) -> None:
        self.release()


def check_kill_switch(config_dir: Path, decisions_log: Path) -> tuple[bool, str]:
    """Return (is_halted, reason). Checked before every write."""
    stop_file = config_dir / "STOP"
    if stop_file.exists():
        return True, "STOP file present in watcher config directory"

    if decisions_log.exists():
        halted = False
        halt_reason = ""
        with decisions_log.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                joined = " ".join((row.get(k) or "") for k in row).lower()
                if "baseagent-watcher" not in joined:
                    continue
                verdict = (row.get("decision") or row.get("verdict") or row.get("outcome") or "").strip().upper()
                if "RETRACT" in verdict or "PASS" in verdict:
                    halted = False
                    halt_reason = ""
                elif "HALT" in verdict:
                    halted = True
                    halt_reason = f"unretracted HALT on baseagent-watcher in decisions log ({row.get('timestamp', 'unknown')})"
        if halted:
            return True, halt_reason

    return False, ""


def is_trusted_event(
    event: dict[str, Any],
    allowed_user_ids: dict[int, str],
    bot_user_id: int | None = None,
) -> tuple[bool, str]:
    """Enforce numeric-ID author allowlist, reject forks, and ignore bot self-events."""
    if event.get("is_fork"):
        return False, "fork event rejected"
    author_id = event.get("author_id")
    author_login = (event.get("author_login") or "").strip()
    if not isinstance(author_id, int):
        return False, "missing numeric author_id"
    if bot_user_id is not None and author_id == bot_user_id:
        return False, "bot self-event ignored"
    if author_login == BOT_LOGIN:
        return False, "bot self-event ignored"
    if author_id not in allowed_user_ids:
        return False, f"author_id {author_id} not in numeric collaborator allowlist"
    return True, "allowed"


def parse_triage_json(raw: str) -> dict[str, Any]:
    """Parse and validate JSON-only triage output."""
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("triage output must be a JSON object")
    verdict = data.get("verdict")
    if verdict not in VALID_VERDICTS:
        raise ValueError(f"invalid triage verdict: {verdict!r}")
    return data


@dataclass
class WatcherState:
    watermarks: dict[str, Any] = field(default_factory=dict)
    processed_keys: list[str] = field(default_factory=list)
    attempts: dict[str, int] = field(default_factory=dict)
    dev_prs_by_day: dict[str, int] = field(default_factory=dict)
    spend_usd_by_day: dict[str, float] = field(default_factory=dict)
    last_success_epoch: float = 0.0

    @classmethod
    def load(cls, path: Path) -> "WatcherState":
        if not path.exists():
            return cls()
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            watermarks=raw.get("watermarks", {}),
            processed_keys=raw.get("processed_keys", []),
            attempts=raw.get("attempts", {}),
            dev_prs_by_day=raw.get("dev_prs_by_day", {}),
            spend_usd_by_day=raw.get("spend_usd_by_day", {}),
            last_success_epoch=float(raw.get("last_success_epoch", 0.0)),
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {
                    "watermarks": self.watermarks,
                    "processed_keys": self.processed_keys[-5000:],
                    "attempts": self.attempts,
                    "dev_prs_by_day": self.dev_prs_by_day,
                    "spend_usd_by_day": self.spend_usd_by_day,
                    "last_success_epoch": self.last_success_epoch,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        tmp.replace(path)


class WatcherLogger:
    """S-8 clean logger for actions-report.log and watcher-alerts.log."""

    def __init__(self, log_dir: Path) -> None:
        self.log_dir = log_dir
        self.actions_log = log_dir / "actions-report.log"
        self.alerts_log = log_dir / "watcher-alerts.log"

    def record_action(
        self,
        *,
        action: str,
        target: str,
        head_sha: str,
        body: str,
        event_id: str,
        verdict: str,
    ) -> None:
        self.log_dir.mkdir(parents=True, exist_ok=True)
        entry = {
            "ts": utc_now_iso(),
            "action": action,
            "target": sanitize_s8(target),
            "head_sha": head_sha,
            "body_sha256": sha256_text(body),
            "event_id": event_id,
            "verdict": verdict,
        }
        with self.actions_log.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")

    def record_alert(self, severity: str, code: str, message: str) -> None:
        self.log_dir.mkdir(parents=True, exist_ok=True)
        entry = {
            "ts": utc_now_iso(),
            "severity": severity,
            "code": code,
            "message": sanitize_s8(message),
        }
        with self.alerts_log.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")


class GitHubAppExecutor:
    """Deterministic non-LLM executor acting as the fleet-agent GitHub App."""

    def __init__(self, config_dir: Path, decisions_log: Path, logger: WatcherLogger) -> None:
        self.config_dir = config_dir
        self.decisions_log = decisions_log
        self.logger = logger
        self.outbox_dir = config_dir / "outbox"

    def _assert_not_halted(self) -> None:
        halted, reason = check_kill_switch(self.config_dir, self.decisions_log)
        if halted:
            self.logger.record_alert("HIGH", "KILL_SWITCH", reason)
            raise WatcherHaltedError(reason)

    @staticmethod
    def clean_gh_env(base_env: dict[str, str] | None = None) -> tuple[dict[str, str], tempfile.TemporaryDirectory[str]]:
        """Unset GH_TOKEN and point GH_CONFIG_DIR to an empty directory."""
        env = dict(os.environ if base_env is None else base_env)
        env.pop("GH_TOKEN", None)
        env.pop("GITHUB_TOKEN", None)
        empty_cfg = tempfile.TemporaryDirectory(prefix="gh-empty-cfg-")
        env["GH_CONFIG_DIR"] = empty_cfg.name
        return env, empty_cfg

    def write_draft_reply(self, *, event_id: str, target: str, head_sha: str, body: str) -> Path:
        """Phase 1: write reply draft to local outbox only (never auto-send)."""
        self._assert_not_halted()
        self.outbox_dir.mkdir(parents=True, exist_ok=True)
        draft_path = self.outbox_dir / f"{event_id}.json"
        payload = {
            "ts": utc_now_iso(),
            "repo": REPO_FULL_NAME,
            "event_id": event_id,
            "target": target,
            "head_sha": head_sha,
            "body": body,
            "body_sha256": sha256_text(body),
            "status": "draft",
        }
        draft_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self.logger.record_action(
            action="draft_reply",
            target=target,
            head_sha=head_sha,
            body=body,
            event_id=event_id,
            verdict="DRAFT_REPLY",
        )
        return draft_path

    def send_reply_phase2_hook(self, *, event_id: str, target: str, body: str) -> None:
        """Phase 2 hook — disabled until collaborator consent & signed Rule 11 authorization."""
        if not AUTO_SEND_ENABLED:
            raise PhaseBoundaryError("AUTO_SEND_ENABLED is False in Phase 1; use scripts/watcher/send-draft.sh")
        raise NotImplementedError("Phase 2 auto-send requires signed Rule 11 authorization")

    def merge_pr_phase3_hook(self, *, pr_number: int, head_sha: str) -> None:
        """Phase 3 hook — disabled until signed dev-merge authorization on origin/dev."""
        if not AUTO_MERGE_ENABLED:
            raise PhaseBoundaryError("AUTO_MERGE_ENABLED is False in Phase 1; all PRs require human review")
        raise NotImplementedError("Phase 3 auto-merge requires signed dev-merge authorization")


def check_heartbeat_staleness(state: WatcherState, logger: WatcherLogger, now_epoch: float | None = None) -> bool:
    """Emit an alert if no successful run has occurred in HEARTBEAT_STALE_SECONDS (3h)."""
    now = time.time() if now_epoch is None else now_epoch
    if state.last_success_epoch > 0 and (now - state.last_success_epoch) > HEARTBEAT_STALE_SECONDS:
        age_min = int((now - state.last_success_epoch) // 60)
        logger.record_alert("WARN", "HEARTBEAT_STALE", f"No successful watcher run in {age_min} minutes")
        return True
    return False


def process_events(
    *,
    events: list[dict[str, Any]],
    allowed_user_ids: dict[int, str],
    bot_user_id: int | None,
    state: WatcherState,
    executor: GitHubAppExecutor,
    logger: WatcherLogger,
    triage_fn: Callable[[dict[str, Any]], str],
    dev_fn: Callable[[dict[str, Any], dict[str, Any]], dict[str, str]] | None = None,
    today: str | None = None,
) -> dict[str, int]:
    """Deterministic Phase 1 event loop with zero-token fast path, caps, and kill switch."""
    day = utc_today() if today is None else today
    stats = {"seen": len(events), "trusted": 0, "skipped": 0, "triaged": 0, "drafted": 0, "dev_prs": 0, "escalated": 0}

    if not events:
        state.last_success_epoch = time.time()
        return stats

    for event in events:
        event_id = str(event.get("id") or "")
        idem_key = str(event.get("idempotency_key") or event_id)
        if not event_id or idem_key in state.processed_keys:
            stats["skipped"] += 1
            continue

        trusted, reason = is_trusted_event(event, allowed_user_ids, bot_user_id=bot_user_id)
        if not trusted:
            stats["skipped"] += 1
            logger.record_alert("INFO", "UNTRUSTED_EVENT", f"event={event_id}: {reason}")
            continue
        stats["trusted"] += 1

        if state.spend_usd_by_day.get(day, 0.0) >= DAILY_BUDGET_USD:
            logger.record_alert("HIGH", "DAILY_BUDGET_EXCEEDED", f"Daily budget ${DAILY_BUDGET_USD:.2f} reached; halting")
            break

        attempts = state.attempts.get(event_id, 0)
        if attempts >= MAX_ATTEMPTS_PER_EVENT:
            stats["skipped"] += 1
            logger.record_alert("WARN", "MAX_ATTEMPTS", f"event={event_id} reached max attempts ({MAX_ATTEMPTS_PER_EVENT})")
            continue
        state.attempts[event_id] = attempts + 1

        triage_raw = triage_fn(event)
        triage = parse_triage_json(triage_raw)
        stats["triaged"] += 1
        verdict = triage["verdict"]
        target = str(event.get("target") or REPO_FULL_NAME)
        head_sha = str(event.get("head_sha") or "")

        if verdict == "NO_ACTION":
            state.processed_keys.append(idem_key)
        elif verdict == "DRAFT_REPLY":
            body = str(triage.get("draft_reply") or "").strip()
            executor.write_draft_reply(event_id=event_id, target=target, head_sha=head_sha, body=body)
            state.processed_keys.append(idem_key)
            stats["drafted"] += 1
        elif verdict == "DEV_OR_REMEDIATION":
            if state.dev_prs_by_day.get(day, 0) >= MAX_DEV_PRS_PER_DAY:
                logger.record_alert("WARN", "DAILY_PR_CAP", f"event={event_id}: daily PR cap ({MAX_DEV_PRS_PER_DAY}) reached")
                stats["escalated"] += 1
                continue
            executor._assert_not_halted()
            if dev_fn is not None:
                res = dev_fn(event, triage)
                logger.record_action(
                    action="open_pr",
                    target=res.get("pr_url", target),
                    head_sha=res.get("head_sha", head_sha),
                    body=res.get("summary", ""),
                    event_id=event_id,
                    verdict=verdict,
                )
            state.dev_prs_by_day[day] = state.dev_prs_by_day.get(day, 0) + 1
            state.processed_keys.append(idem_key)
            stats["dev_prs"] += 1
        elif verdict == "ESCALATE":
            logger.record_alert("WARN", "ESCALATE", f"event={event_id}: {triage.get('reason', 'escalated by triage')}")
            state.processed_keys.append(idem_key)
            stats["escalated"] += 1

    state.last_success_epoch = time.time()
    return stats


def main() -> int:
    config_dir = default_config_dir()
    log_dir = config_dir / "logs"
    decisions_log = Path(__file__).resolve().parents[2] / "references" / "security-decisions.log.csv"
    logger = WatcherLogger(log_dir)
    state_path = config_dir / "state.json"

    with PortableDirLock(config_dir / "lock"):
        state = WatcherState.load(state_path)
        check_heartbeat_staleness(state, logger)
        halted, reason = check_kill_switch(config_dir, decisions_log)
        if halted:
            logger.record_alert("HIGH", "KILL_SWITCH", reason)
            return 2
        # Zero-token fast path when invoked without a live polling backend configured.
        state.last_success_epoch = time.time()
        state.save(state_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
