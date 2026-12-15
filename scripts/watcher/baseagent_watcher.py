#!/usr/bin/env python3
"""Phase 1 hourly GitHub watcher & deterministic executor for jlcatonjr/baseAgent.

Implements SEC-IM-BAWATCH-DESIGN-2026-12-14 Phase 1 conditions (2, 3, 4, 5, 8, 9, 10, 11, 12):
- Portable mkdir lock with stale-PID recovery; watermarks under ~/.config/baseagent-watcher/.
- Zero LLM tokens when nothing is new on dev or main.
- Numeric-ID author allowlist verified against repository collaborators; ignores forks & bot events.
- Kill switch (STOP file + unretracted HALT on `baseagent-watcher` in security-decisions.log.csv).
- Caps: max 2 dev PRs/day, 3 replies/hour, 10 replies/day, per-event attempt cap, per-event
  idempotency key, turn/cost/daily budget limits.
- Deterministic GitHub App executor: unsets GH_TOKEN, uses empty GH_CONFIG_DIR, looks up the
  fleet-agent private key in macOS Keychain, mints per-action downscoped installation tokens,
  and asserts bot identity (fleet-agent[bot]) & baseAgent-only scope before every write.
- Reply content safety scan (Cond 5): rejects external links, markdown images, foreign @mentions,
  and S-5 secret/private-path/hostname leaks before drafting or sending.
- Runtime sandbox assertion (Cond 8): verifies non-operator UID, unset SSH_AUTH_SOCK, no GitHub
  tokens, and no access to operator home or Keychain before invoking the dev path, else HALT.
- Phase 1 strict boundaries: AUTO_SEND_ENABLED=False (drafts to outbox only; operator types SEND),
  AUTO_MERGE_ENABLED=False (dev PRs always go to human review).
- S-8 clean audit logs (no machine paths or hostnames): actions-report.log, watcher-alerts.log,
  and 3-hour heartbeat staleness check.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import os
import pwd
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

REPO_OWNER = "jlcatonjr"
REPO_NAME = "baseAgent"
REPO_FULL_NAME = f"{REPO_OWNER}/{REPO_NAME}"
WATCHED_BRANCHES = ("dev", "main")
ALLOWED_COLLABORATOR_LOGINS = frozenset({"jlcatonjr", "jsschuler", "selfreferencing"})
BOT_APP_SLUG = "fleet-agent"
BOT_LOGIN = f"{BOT_APP_SLUG}[bot]"

TRIAGE_MODEL = "qwen/qwen4-35b-a3b"
DEV_MODEL = "z-ai/glm-5.3"
VALID_VERDICTS = frozenset({"NO_ACTION", "DRAFT_REPLY", "DEV_OR_REMEDIATION", "ESCALATE"})

MAX_DEV_PRS_PER_DAY = 2
MAX_REPLIES_PER_HOUR = 3
MAX_REPLIES_PER_DAY = 10
MAX_ATTEMPTS_PER_EVENT = 2
MAX_TURNS_PER_RUN = 12
MAX_COST_USD_PER_RUN = 0.50
DAILY_BUDGET_USD = 2.00
DEFAULT_TRIAGE_COST_USD = 0.01
DEFAULT_DEV_COST_USD = 0.15
HEARTBEAT_STALE_SECONDS = 3 * 3600

DEFAULT_KEYCHAIN_SERVICE = "baseagent-fleet-agent-pem"
DEFAULT_KEYCHAIN_ACCOUNT = "fleet-agent"
DEFAULT_SCAN_PYTHON = "/opt/agentteams-signer/venv-v1.1.3/bin/python"

# Phase 2 & Phase 3 hooks — hard-disabled in Phase 1 (require signed Rule 11 authorizations).
AUTO_SEND_ENABLED = False
AUTO_MERGE_ENABLED = False

# Minimal GitHub App permissions for per-action token scoping (no workflows, no administration).
APP_ACTION_PERMISSIONS: dict[str, dict[str, str]] = {
    "draft_comment": {"issues": "write", "pull_requests": "write", "metadata": "read"},
    "open_pr": {"contents": "write", "pull_requests": "write", "metadata": "read"},
    "read_only": {"metadata": "read", "checks": "read", "actions": "read", "issues": "read", "pull_requests": "read"},
}

_S8_PATH_RE = re.compile(r"(/Users/[^\s\"'<>]+|/home/[^\s\"'<>]+|C:\\Users\\[^\s\"'<>]+)")
_S8_LOCAL_HOST_RE = re.compile(r"\b[A-Za-z0-9][A-Za-z0-9-]*\.(?:local|lan|home|internal|corp)\b", re.IGNORECASE)

_URL_RE = re.compile(r"(?:https?://|ftp://|mailto:|\bwww\.)", re.IGNORECASE)
_MD_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_HTML_IMG_RE = re.compile(r"<\s*img\b", re.IGNORECASE)
_MD_LINK_RE = re.compile(r"\[[^\]]*\]\([^)]+\)")
_MD_REFLINK_RE = re.compile(r"^\s*\[[^\]]+\]:\s*\S+", re.MULTILINE)
_MENTION_RE = re.compile(r"(?<![A-Za-z0-9._%+-])@([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))")
_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("api_key", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16})\b")),
    ("credential_assignment", re.compile(r"(?i)\b(?:bearer|token|api[_-]?key|secret)\s*[:=]\s*['\"]?[A-Za-z0-9_\-.]{16,}")),
)

_SCRUB_ENV_KEYS = (
    "GH_TOKEN",
    "GITHUB_TOKEN",
    "GH_ENTERPRISE_TOKEN",
    "GH_HOST",
    "GH_CONFIG_DIR",
    "SSH_AUTH_SOCK",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "CURL_CA_BUNDLE",
    "GIT_SSL_CAINFO",
    "GIT_SSL_NO_VERIFY",
    "GIT_EXEC_PATH",
    "GIT_CONFIG_PARAMETERS",
    "GIT_CONFIG_COUNT",
    "http_proxy",
    "https_proxy",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "all_proxy",
    "NO_PROXY",
    "no_proxy",
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _local_hostnames() -> set[str]:
    names: set[str] = set()
    for raw in (socket.gethostname(), os.uname().nodename if hasattr(os, "uname") else ""):
        raw = (raw or "").strip()
        if not raw or raw.lower() in {"localhost", "localhost.localdomain"}:
            continue
        names.add(raw)
        short = raw.split(".", 1)[0]
        if len(short) >= 3 and short.lower() != "localhost":
            names.add(short)
    return names


def sanitize_s8(text: str, extra_hostnames: tuple[str, ...] = ()) -> str:
    """Strip local home-directory paths and hostnames so logs remain S-8 clean."""
    out = _S8_PATH_RE.sub("<redacted-path>", text)
    out = _S8_LOCAL_HOST_RE.sub("<redacted-host>", out)
    hostnames = _local_hostnames() | {h.strip() for h in extra_hostnames if h and h.strip()}
    for host in sorted(hostnames, key=len, reverse=True):
        out = re.sub(rf"\b{re.escape(host)}\b", "<redacted-host>", out, flags=re.IGNORECASE)
    return out


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def default_config_dir() -> Path:
    return Path(os.environ.get("BASEAGENT_WATCHER_CONFIG_DIR", "~/.config/baseagent-watcher")).expanduser()


def default_decisions_log() -> Path:
    override = os.environ.get("BASEAGENT_WATCHER_DECISIONS_LOG")
    if override:
        return Path(override).expanduser()
    return Path(__file__).resolve().parents[2] / "references" / "security-decisions.log.csv"


class WatcherHaltedError(RuntimeError):
    """Raised when the kill switch (STOP file, decisions log HALT, or sandbox violation) is active."""


class PhaseBoundaryError(RuntimeError):
    """Raised when a Phase 2/3 capability is invoked while disabled in Phase 1."""


class ReplyContentError(ValueError):
    """Raised when a drafted or outgoing reply fails Condition 5 content safety checks."""


class RateCapError(RuntimeError):
    """Raised when hourly/daily reply rate caps are exceeded."""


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
    """Return (is_halted, reason). Checked before every write.

    Condition 2: an active HALT on the `baseagent-watcher` family is cleared ONLY by an
    explicit RETRACT row — never by a subsequent PASS or CONDITIONAL PASS row.
    """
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
                if "RETRACT" in verdict:
                    halted = False
                    halt_reason = ""
                elif "HALT" in verdict:
                    halted = True
                    ts = row.get("timestamp") or row.get("date") or "unknown"
                    halt_reason = f"unretracted HALT on baseagent-watcher in decisions log ({ts})"
        if halted:
            return True, halt_reason

    return False, ""


def validate_reply_content(
    body: str,
    *,
    allowed_logins: frozenset[str] = ALLOWED_COLLABORATOR_LOGINS,
    run_external_scan: bool = True,
    scan_python: str | None = None,
) -> list[str]:
    """Condition 5 reply content safety scan.

    Returns a list of violation descriptions (empty list means clean).
    Rejects empty text, external links, markdown/HTML images, foreign @mentions,
    S-5 secrets, local home paths, local hostnames, and (when installed) agentteams.scan failures.
    """
    violations: list[str] = []
    text = (body or "").strip()
    if not text:
        return ["reply body is empty"]

    if _MD_IMAGE_RE.search(text) or _HTML_IMG_RE.search(text):
        violations.append("markdown or HTML images are forbidden in replies")

    if _URL_RE.search(text) or _MD_LINK_RE.search(text) or _MD_REFLINK_RE.search(text):
        violations.append("external links are forbidden in replies")

    allowed_lower = {login.lower() for login in allowed_logins}
    foreign_mentions = sorted({m.group(1) for m in _MENTION_RE.finditer(text) if m.group(1).lower() not in allowed_lower})
    if foreign_mentions:
        violations.append(f"foreign @mentions are forbidden: {', '.join('@' + u for u in foreign_mentions)}")

    if _S8_PATH_RE.search(text):
        violations.append("S-5/S-8 violation: local home-directory path detected in reply")

    if _S8_LOCAL_HOST_RE.search(text):
        violations.append("S-5/S-8 violation: local hostname detected in reply")
    for host in _local_hostnames():
        if re.search(rf"\b{re.escape(host)}\b", text, flags=re.IGNORECASE):
            violations.append("S-5/S-8 violation: machine hostname detected in reply")
            break

    for label, pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            violations.append(f"S-5 violation: potential secret ({label}) detected in reply")

    if run_external_scan and not violations:
        scanner = scan_python or os.environ.get("BASEAGENT_WATCHER_SCAN_PYTHON", DEFAULT_SCAN_PYTHON)
        if scanner and os.path.isfile(scanner) and os.access(scanner, os.X_OK):
            with tempfile.TemporaryDirectory(prefix="bw-scan-") as tmpdir:
                sample = Path(tmpdir) / "reply.txt"
                sample.write_text(text, encoding="utf-8")
                proc = subprocess.run(
                    [scanner, "-I", "-m", "agentteams.scan", tmpdir],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if proc.returncode != 0:
                    violations.append("S-5 violation: agentteams.scan rejected reply content")

    return violations


def assert_dev_sandbox_isolation(
    *,
    logger: WatcherLogger | None = None,
    env: dict[str, str] | None = None,
    current_uid: int | None = None,
    operator_uid: int | None = None,
    operator_home: Path | None = None,
    can_read_fn: Callable[[Path], bool] | None = None,
) -> None:
    """Condition 8 runtime sandbox assertion before invoking the dev path.

    Verifies:
    - non-root, non-operator UID;
    - SSH_AUTH_SOCK, GH_TOKEN, and GITHUB_TOKEN are unset/empty;
    - current HOME is not the operator home;
    - operator home directory and operator Keychain are not readable.

    Raises WatcherHaltedError (HALT) on any violation.
    """
    actual_env = os.environ if env is None else env
    uid = os.getuid() if current_uid is None else current_uid
    read_check = (lambda p: os.access(p, os.R_OK)) if can_read_fn is None else can_read_fn

    def _halt(reason: str) -> None:
        if logger is not None:
            logger.record_alert("HIGH", "DEV_SANDBOX_VIOLATION", reason)
        raise WatcherHaltedError(f"Condition 8 dev sandbox violation: {reason}")

    if uid == 0:
        _halt("dev path must not run as root (UID 0)")

    resolved_op_uid = operator_uid
    if resolved_op_uid is None:
        op_uid_env = (actual_env.get("BASEAGENT_WATCHER_OPERATOR_UID") or "").strip()
        op_user_env = (actual_env.get("BASEAGENT_WATCHER_OPERATOR_USER") or "").strip()
        if op_uid_env:
            try:
                resolved_op_uid = int(op_uid_env)
            except ValueError:
                _halt("invalid BASEAGENT_WATCHER_OPERATOR_UID")
        elif op_user_env:
            try:
                resolved_op_uid = pwd.getpwnam(op_user_env).pw_uid
            except KeyError:
                _halt("configured BASEAGENT_WATCHER_OPERATOR_USER not found")
        else:
            _halt("operator UID/user not configured; cannot verify non-operator UID")

    if uid == resolved_op_uid:
        _halt("dev path is running as operator UID; separate low-privilege user required")

    if (actual_env.get("SSH_AUTH_SOCK") or "").strip():
        _halt("SSH_AUTH_SOCK must be unset in dev sandbox")

    if (actual_env.get("GH_TOKEN") or "").strip() or (actual_env.get("GITHUB_TOKEN") or "").strip():
        _halt("GH_TOKEN / GITHUB_TOKEN must be unset in dev sandbox")

    resolved_op_home = operator_home
    if resolved_op_home is None:
        op_home_env = (actual_env.get("BASEAGENT_WATCHER_OPERATOR_HOME") or "").strip()
        if op_home_env:
            resolved_op_home = Path(op_home_env)
        else:
            try:
                resolved_op_home = Path(pwd.getpwuid(resolved_op_uid).pw_dir)
            except KeyError:
                resolved_op_home = None

    if resolved_op_home is not None:
        current_home = Path(actual_env.get("HOME", "")).resolve() if actual_env.get("HOME") else None
        op_home_resolved = resolved_op_home.resolve()
        if current_home is not None and (current_home == op_home_resolved or op_home_resolved in current_home.parents):
            _halt("dev sandbox HOME must not be the operator home directory")
        if read_check(op_home_resolved):
            _halt("dev sandbox has read access to operator home directory")
        keychain_dir = op_home_resolved / "Library" / "Keychains"
        keychain_db = keychain_dir / "login.keychain-db"
        if read_check(keychain_dir) or read_check(keychain_db):
            _halt("dev sandbox has read access to operator Keychain")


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
    if not isinstance(author_id, int) or isinstance(author_id, bool):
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
    text = raw.strip()
    if not text.startswith("{"):
        # Extract the last JSON object if Goose emitted surrounding whitespace/metadata.
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    data = json.loads(text)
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
    reply_timestamps: list[float] = field(default_factory=list)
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
            reply_timestamps=[float(ts) for ts in raw.get("reply_timestamps", [])],
            last_success_epoch=float(raw.get("last_success_epoch", 0.0)),
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        cutoff = time.time() - 48 * 3600
        pruned_replies = [ts for ts in self.reply_timestamps if ts >= cutoff]
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {
                    "watermarks": self.watermarks,
                    "processed_keys": self.processed_keys[-5000:],
                    "attempts": self.attempts,
                    "dev_prs_by_day": self.dev_prs_by_day,
                    "spend_usd_by_day": self.spend_usd_by_day,
                    "reply_timestamps": pruned_replies,
                    "last_success_epoch": self.last_success_epoch,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        tmp.replace(path)

    def record_spend(self, day: str, cost_usd: float) -> float:
        delta = max(0.0, float(cost_usd))
        new_total = round(self.spend_usd_by_day.get(day, 0.0) + delta, 6)
        self.spend_usd_by_day[day] = new_total
        return new_total

    def check_reply_rate_caps(self, now_epoch: float | None = None) -> tuple[bool, str]:
        now = time.time() if now_epoch is None else now_epoch
        in_last_hour = sum(1 for ts in self.reply_timestamps if (now - ts) < 3600)
        if in_last_hour >= MAX_REPLIES_PER_HOUR:
            return False, f"hourly reply cap ({MAX_REPLIES_PER_HOUR}/h) reached"
        in_last_day = sum(1 for ts in self.reply_timestamps if (now - ts) < 86400)
        if in_last_day >= MAX_REPLIES_PER_DAY:
            return False, f"daily reply cap ({MAX_REPLIES_PER_DAY}/d) reached"
        return True, "ok"

    def record_reply(self, now_epoch: float | None = None) -> None:
        self.reply_timestamps.append(time.time() if now_epoch is None else now_epoch)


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


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _parse_target_issue_number(target: str) -> int:
    match = re.search(r"(?:issue|pr)#(\d+)$", target.strip(), flags=re.IGNORECASE)
    if not match:
        raise ValueError(f"cannot extract issue/PR number from target: {target!r}")
    return int(match.group(1))


class GitHubAppExecutor:
    """Deterministic non-LLM executor acting as the fleet-agent GitHub App."""

    def __init__(
        self,
        config_dir: Path,
        decisions_log: Path,
        logger: WatcherLogger,
        *,
        api_request_fn: Callable[[str, str, str, dict[str, Any] | None], Any] | None = None,
        keychain_lookup_fn: Callable[[str, str], str] | None = None,
        jwt_sign_fn: Callable[[str, str], str] | None = None,
    ) -> None:
        self.config_dir = config_dir
        self.decisions_log = decisions_log
        self.logger = logger
        self.outbox_dir = config_dir / "outbox"
        self._api_request_fn = api_request_fn
        self._keychain_lookup_fn = keychain_lookup_fn
        self._jwt_sign_fn = jwt_sign_fn

    def _assert_not_halted(self) -> None:
        halted, reason = check_kill_switch(self.config_dir, self.decisions_log)
        if halted:
            self.logger.record_alert("HIGH", "KILL_SWITCH", reason)
            raise WatcherHaltedError(reason)

    @staticmethod
    def clean_gh_env(base_env: dict[str, str] | None = None) -> tuple[dict[str, str], tempfile.TemporaryDirectory[str]]:
        """Unset GH_TOKEN / GITHUB_TOKEN / proxy / SSH overrides and point GH_CONFIG_DIR to an empty dir."""
        env = dict(os.environ if base_env is None else base_env)
        for key in _SCRUB_ENV_KEYS:
            env.pop(key, None)
        empty_cfg = tempfile.TemporaryDirectory(prefix="gh-empty-cfg-")
        env["GH_CONFIG_DIR"] = empty_cfg.name
        return env, empty_cfg

    def load_app_config(self) -> dict[str, str]:
        """Load GitHub App ID, installation ID, and Keychain coordinates from app.json / env."""
        cfg_file = self.config_dir / "app.json"
        data: dict[str, Any] = {}
        if cfg_file.exists():
            data = json.loads(cfg_file.read_text(encoding="utf-8"))
        app_id = str(os.environ.get("BASEAGENT_WATCHER_APP_ID") or data.get("app_id") or "").strip()
        inst_id = str(os.environ.get("BASEAGENT_WATCHER_INSTALLATION_ID") or data.get("installation_id") or "").strip()
        kc_service = str(
            os.environ.get("BASEAGENT_WATCHER_KEYCHAIN_SERVICE") or data.get("keychain_service") or DEFAULT_KEYCHAIN_SERVICE
        ).strip()
        kc_account = str(
            os.environ.get("BASEAGENT_WATCHER_KEYCHAIN_ACCOUNT") or data.get("keychain_account") or DEFAULT_KEYCHAIN_ACCOUNT
        ).strip()
        if not app_id.isdigit() or not inst_id.isdigit():
            raise RuntimeError("app_id and installation_id must be numeric (set in app.json or environment)")
        return {
            "app_id": app_id,
            "installation_id": inst_id,
            "keychain_service": kc_service,
            "keychain_account": kc_account,
        }

    def fetch_private_key_from_keychain(self, service: str, account: str) -> str:
        """Retrieve fleet-agent PEM private key from macOS Keychain (never written to repo or logs)."""
        if self._keychain_lookup_fn is not None:
            pem = self._keychain_lookup_fn(service, account)
        else:
            env, tmp_cfg = self.clean_gh_env()
            try:
                proc = subprocess.run(
                    ["/usr/bin/security", "find-generic-password", "-s", service, "-a", account, "-w"],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
            finally:
                tmp_cfg.cleanup()
            if proc.returncode != 0:
                raise RuntimeError(f"failed to retrieve GitHub App key from macOS Keychain (service={service})")
            pem = proc.stdout.strip()
        pem = pem.replace("\\n", "\n").strip()
        if "PRIVATE KEY-----" not in pem:
            # Support base64-encoded PEM stored in Keychain.
            try:
                decoded = base64.b64decode(pem).decode("utf-8").strip()
                if "PRIVATE KEY-----" in decoded:
                    pem = decoded
            except Exception:
                pass
        if "PRIVATE KEY-----" not in pem:
            raise RuntimeError("Keychain item is not a valid PEM private key")
        return pem + "\n"

    def build_app_jwt(self, app_id: str, private_key_pem: str, now_epoch: int | None = None) -> str:
        """Mint a short-lived RS256 GitHub App JWT using openssl."""
        if self._jwt_sign_fn is not None:
            return self._jwt_sign_fn(app_id, private_key_pem)
        now = int(time.time()) if now_epoch is None else int(now_epoch)
        header = _b64url(json.dumps({"alg": "RS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
        payload = _b64url(
            json.dumps({"iat": now - 60, "exp": now + 540, "iss": str(app_id)}, separators=(",", ":")).encode("utf-8")
        )
        signing_input = f"{header}.{payload}".encode("ascii")

        env, tmp_cfg = self.clean_gh_env()
        fd, key_path = tempfile.mkstemp(prefix="bw-app-key-", suffix=".pem")
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(private_key_pem)
            openssl_bin = "/usr/bin/openssl" if os.path.exists("/usr/bin/openssl") else "openssl"
            proc = subprocess.run(
                [openssl_bin, "dgst", "-sha256", "-sign", key_path, "-binary"],
                input=signing_input,
                env=env,
                capture_output=True,
                check=False,
            )
            if proc.returncode != 0:
                raise RuntimeError("openssl failed to sign GitHub App JWT")
            signature = _b64url(proc.stdout)
            return f"{header}.{payload}.{signature}"
        finally:
            try:
                os.unlink(key_path)
            except OSError:
                pass
            tmp_cfg.cleanup()

    def github_api_request(
        self,
        method: str,
        path: str,
        *,
        token: str,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        """Perform an authenticated HTTPS request to api.github.com without proxy overrides."""
        if not path.startswith("/") or "://" in path or ".." in path.split("/"):
            raise ValueError(f"invalid GitHub API path: {path!r}")
        if self._api_request_fn is not None:
            return self._api_request_fn(method, path, token, payload)

        url = f"https://api.github.com{path}"
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "baseagent-github-watcher/1.0",
        }
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(req, timeout=30) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"GitHub API {method} {path} failed with HTTP {exc.code}") from exc

    def assert_bot_identity(self, jwt_token: str, installation_token: str) -> None:
        """Condition 9: assert the authenticated identity is fleet-agent[bot] scoped only to baseAgent."""
        app_info = self.github_api_request("GET", "/app", token=jwt_token)
        slug = str(app_info.get("slug") or "").strip()
        resolved_login = f"{slug}[bot]" if slug else ""
        if resolved_login != BOT_LOGIN:
            self.logger.record_alert("HIGH", "BOT_IDENTITY_MISMATCH", f"expected {BOT_LOGIN}, got {resolved_login or 'unknown'}")
            raise RuntimeError(f"bot identity assertion failed: expected {BOT_LOGIN}, got {resolved_login!r}")

        repos_resp = self.github_api_request("GET", "/installation/repositories", token=installation_token)
        repos = repos_resp.get("repositories", []) if isinstance(repos_resp, dict) else []
        repo_names = {str(r.get("full_name") or "").lower() for r in repos}
        if repo_names != {REPO_FULL_NAME.lower()}:
            self.logger.record_alert("HIGH", "TOKEN_SCOPE_MISMATCH", f"installation token scope mismatch: {sorted(repo_names)}")
            raise RuntimeError(f"installation token must be scoped strictly to {REPO_FULL_NAME}, got {sorted(repo_names)}")

    def mint_scoped_token(self, action: str) -> str:
        """Condition 9: mint a per-action downscoped installation token from Keychain and assert bot identity."""
        if action not in APP_ACTION_PERMISSIONS:
            raise ValueError(f"unknown GitHub App action scope: {action!r}")
        cfg = self.load_app_config()
        pem = self.fetch_private_key_from_keychain(cfg["keychain_service"], cfg["keychain_account"])
        jwt_token = self.build_app_jwt(cfg["app_id"], pem)
        body = {
            "repositories": [REPO_NAME],
            "permissions": APP_ACTION_PERMISSIONS[action],
        }
        resp = self.github_api_request(
            "POST",
            f"/app/installations/{cfg['installation_id']}/access_tokens",
            token=jwt_token,
            payload=body,
        )
        token = str(resp.get("token") or "").strip() if isinstance(resp, dict) else ""
        if not token:
            raise RuntimeError(f"failed to mint scoped installation token for action={action}")
        self.assert_bot_identity(jwt_token, token)
        return token

    def fetch_collaborator_ids(self, token: str) -> dict[int, str]:
        """Condition 4: fetch repository collaborators and resolve numeric IDs for allowlisted logins."""
        rows = self.github_api_request("GET", f"/repos/{REPO_FULL_NAME}/collaborators?per_page=100", token=token)
        allowed: dict[int, str] = {}
        if isinstance(rows, list):
            for user in rows:
                login = str(user.get("login") or "").strip()
                uid = user.get("id")
                if login in ALLOWED_COLLABORATOR_LOGINS and isinstance(uid, int) and not isinstance(uid, bool):
                    allowed[uid] = login
        return allowed

    def fetch_bot_user_id(self, token: str) -> int | None:
        """Resolve numeric user ID for fleet-agent[bot] to ignore bot self-events."""
        try:
            encoded = urllib.parse.quote(BOT_LOGIN, safe="")
            data = self.github_api_request("GET", f"/users/{encoded}", token=token)
            uid = data.get("id") if isinstance(data, dict) else None
            return uid if isinstance(uid, int) and not isinstance(uid, bool) else None
        except Exception:
            return None

    def poll_github_events(self, state: WatcherState, token: str) -> list[dict[str, Any]]:
        """Poll watched branches, issues, comments, and PRs since stored watermark."""
        since_iso = str(state.watermarks.get("since_iso") or "").strip()
        since_q = f"&since={urllib.parse.quote(since_iso, safe='')}" if since_iso else ""
        events: list[dict[str, Any]] = []

        # 1. Watched branch head commits
        for branch in WATCHED_BRANCHES:
            ref_data = self.github_api_request(
                "GET", f"/repos/{REPO_FULL_NAME}/commits/{urllib.parse.quote(branch, safe='')}", token=token
            )
            sha = str(ref_data.get("sha") or "") if isinstance(ref_data, dict) else ""
            prev_sha = state.watermarks.get(f"branch:{branch}")
            if sha and sha != prev_sha:
                author = (ref_data.get("author") or {}) if isinstance(ref_data, dict) else {}
                commit_msg = str(((ref_data.get("commit") or {}).get("message") or ""))
                events.append(
                    {
                        "id": f"commit-{branch}-{sha[:12]}",
                        "idempotency_key": f"commit:{branch}:{sha}",
                        "type": "branch_commit",
                        "branch": branch,
                        "author_id": author.get("id"),
                        "author_login": author.get("login") or "",
                        "is_fork": False,
                        "target": f"branch/{branch}",
                        "head_sha": sha,
                        "title": commit_msg.splitlines()[0] if commit_msg else "",
                        "body": commit_msg,
                    }
                )

        # 2. Issue & PR comments
        comments = self.github_api_request(
            "GET", f"/repos/{REPO_FULL_NAME}/issues/comments?sort=updated&direction=asc&per_page=50{since_q}", token=token
        )
        if isinstance(comments, list):
            for c in comments:
                cid = c.get("id")
                user = c.get("user") or {}
                issue_url = str(c.get("issue_url") or "")
                issue_num = issue_url.rstrip("/").split("/")[-1]
                if not cid or not issue_num.isdigit():
                    continue
                events.append(
                    {
                        "id": f"comment-{cid}",
                        "idempotency_key": f"comment:{cid}:{c.get('updated_at', '')}",
                        "type": "issue_comment",
                        "author_id": user.get("id"),
                        "author_login": user.get("login") or "",
                        "is_fork": False,
                        "target": f"issue#{issue_num}",
                        "head_sha": "",
                        "body": str(c.get("body") or ""),
                    }
                )

        # 3. Open PRs targeting watched branches
        prs = self.github_api_request(
            "GET", f"/repos/{REPO_FULL_NAME}/pulls?state=open&sort=updated&direction=desc&per_page=30", token=token
        )
        if isinstance(prs, list):
            for pr in prs:
                base_ref = str(((pr.get("base") or {}).get("ref") or ""))
                if base_ref not in WATCHED_BRANCHES:
                    continue
                updated_at = str(pr.get("updated_at") or "")
                if since_iso and updated_at and updated_at <= since_iso:
                    continue
                head = pr.get("head") or {}
                head_repo = head.get("repo") or {}
                head_full = str(head_repo.get("full_name") or "").lower()
                is_fork = bool(head_repo.get("fork")) or (head_full != REPO_FULL_NAME.lower())
                user = pr.get("user") or {}
                pr_num = pr.get("number")
                head_sha = str(head.get("sha") or "")
                events.append(
                    {
                        "id": f"pr-{pr_num}-{head_sha[:12]}",
                        "idempotency_key": f"pr:{pr_num}:{head_sha}",
                        "type": "pull_request",
                        "branch": base_ref,
                        "author_id": user.get("id"),
                        "author_login": user.get("login") or "",
                        "is_fork": is_fork,
                        "target": f"pr#{pr_num}",
                        "head_sha": head_sha,
                        "title": str(pr.get("title") or ""),
                        "body": "" if is_fork else str(pr.get("body") or ""),
                    }
                )

        return events

    def write_draft_reply(
        self,
        *,
        event_id: str,
        target: str,
        head_sha: str,
        body: str,
        run_external_scan: bool = True,
    ) -> Path:
        """Phase 1: validate reply content (Cond 5) and write draft to local outbox only."""
        self._assert_not_halted()
        violations = validate_reply_content(body, run_external_scan=run_external_scan)
        if violations:
            reason = "; ".join(violations)
            self.logger.record_alert("HIGH", "REPLY_CONTENT_BLOCKED", f"event={event_id}: {reason}")
            raise ReplyContentError(reason)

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

    def send_draft_reply(
        self,
        draft_path: Path,
        state: WatcherState,
        *,
        now_epoch: float | None = None,
        run_external_scan: bool = True,
    ) -> dict[str, Any]:
        """Phase 1 operator-confirmed SEND: re-check kill switch, content scan, rate caps, and post as fleet-agent[bot]."""
        self._assert_not_halted()
        data = json.loads(draft_path.read_text(encoding="utf-8"))
        if data.get("repo") != REPO_FULL_NAME:
            raise ValueError(f"draft repo mismatch: expected {REPO_FULL_NAME}, got {data.get('repo')!r}")
        if data.get("status") == "sent":
            raise ValueError(f"draft already sent: {draft_path.name}")

        body = str(data.get("body") or "")
        violations = validate_reply_content(body, run_external_scan=run_external_scan)
        if violations:
            reason = "; ".join(violations)
            self.logger.record_alert("HIGH", "REPLY_CONTENT_BLOCKED", f"send-draft {draft_path.name}: {reason}")
            raise ReplyContentError(reason)

        ok, cap_reason = state.check_reply_rate_caps(now_epoch=now_epoch)
        if not ok:
            self.logger.record_alert("WARN", "REPLY_RATE_CAP", cap_reason)
            raise RateCapError(cap_reason)

        target = str(data.get("target") or "")
        issue_num = _parse_target_issue_number(target)
        token = self.mint_scoped_token("draft_comment")
        resp = self.github_api_request(
            "POST",
            f"/repos/{REPO_FULL_NAME}/issues/{issue_num}/comments",
            token=token,
            payload={"body": body},
        )
        state.record_reply(now_epoch=now_epoch)
        data["status"] = "sent"
        data["sent_at"] = utc_now_iso()
        if isinstance(resp, dict) and resp.get("html_url"):
            data["comment_url"] = resp["html_url"]
        draft_path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self.logger.record_action(
            action="send_reply",
            target=target,
            head_sha=str(data.get("head_sha") or ""),
            body=body,
            event_id=str(data.get("event_id") or draft_path.stem),
            verdict="OPERATOR_SEND",
        )
        return resp if isinstance(resp, dict) else {}

    def open_pr_for_branch(self, *, branch: str, title: str, body: str, base: str = "dev") -> dict[str, Any]:
        """Open a human-reviewed PR from a watcher/* branch using an open_pr downscoped token."""
        self._assert_not_halted()
        if not branch.startswith("watcher/") or ".." in branch:
            raise ValueError(f"dev PR branch must start with watcher/: {branch!r}")
        if base not in WATCHED_BRANCHES:
            raise ValueError(f"unsupported base branch: {base!r}")
        token = self.mint_scoped_token("open_pr")
        resp = self.github_api_request(
            "POST",
            f"/repos/{REPO_FULL_NAME}/pulls",
            token=token,
            payload={"title": title, "body": body, "head": branch, "base": base},
        )
        return resp if isinstance(resp, dict) else {}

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


def run_triage_recipe(event: dict[str, Any], *, recipe_path: Path | None = None) -> str:
    """Invoke Goose triage recipe (JSON-only, no extensions) in a scrubbed environment."""
    recipe = recipe_path or (Path(__file__).resolve().parent / "triage-recipe.yaml")
    env, tmp_cfg = GitHubAppExecutor.clean_gh_env()
    try:
        proc = subprocess.run(
            [
                "goose",
                "run",
                "--no-session",
                "--recipe",
                str(recipe),
                "--params",
                f"event_json={json.dumps(event, sort_keys=True)}",
            ],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        tmp_cfg.cleanup()
    if proc.returncode != 0:
        raise RuntimeError(f"goose triage recipe failed (exit {proc.returncode})")
    return proc.stdout


def run_dev_recipe(
    event: dict[str, Any],
    triage: dict[str, Any],
    *,
    executor: GitHubAppExecutor,
    repo_dir: Path,
    recipe_path: Path | None = None,
) -> dict[str, Any]:
    """Invoke Goose dev/remediation recipe inside the verified sandbox and open a PR."""
    assert_dev_sandbox_isolation(logger=executor.logger)
    recipe = recipe_path or (Path(__file__).resolve().parent / "dev-remediation-recipe.yaml")
    safe_id = re.sub(r"[^A-Za-z0-9._-]+", "-", str(event.get("id") or "event")).strip("-")
    branch = f"watcher/{safe_id}"
    env, tmp_cfg = GitHubAppExecutor.clean_gh_env()
    try:
        proc = subprocess.run(
            [
                "goose",
                "run",
                "--no-session",
                "--recipe",
                str(recipe),
                "--params",
                f"event_json={json.dumps(event, sort_keys=True)}",
                "--params",
                f"branch_name={branch}",
            ],
            cwd=str(repo_dir),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        tmp_cfg.cleanup()
    if proc.returncode != 0:
        raise RuntimeError(f"goose dev recipe failed (exit {proc.returncode})")
    summary_data = json.loads(proc.stdout.strip())
    if summary_data.get("status") != "READY_FOR_PR":
        return {"pr_url": "", "head_sha": str(event.get("head_sha") or ""), "summary": str(summary_data.get("summary") or "")}

    token = executor.mint_scoped_token("open_pr")
    env, tmp_cfg = GitHubAppExecutor.clean_gh_env()
    ask_fd, ask_path = tempfile.mkstemp(prefix="bw-askpass-")
    try:
        os.fchmod(ask_fd, 0o700)
        with os.fdopen(ask_fd, "w", encoding="utf-8") as fh:
            fh.write('#!/bin/sh\ncase "$1" in Username*) echo x-access-token;; *) printf "%s\\n" "$BW_APP_TOKEN";; esac\n')
        env["BW_APP_TOKEN"] = token
        env["GIT_ASKPASS"] = ask_path
        env["GIT_TERMINAL_PROMPT"] = "0"
        push_proc = subprocess.run(
            [
                "git",
                "-C",
                str(repo_dir),
                "-c",
                "credential.helper=",
                "-c",
                "core.hooksPath=/dev/null",
                "push",
                "--no-verify",
                "--no-follow-tags",
                "--recurse-submodules=no",
                f"https://github.com/{REPO_FULL_NAME}.git",
                f"refs/heads/{branch}:refs/heads/{branch}",
            ],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if push_proc.returncode != 0:
            raise RuntimeError(f"failed to push dev branch {branch}")
    finally:
        try:
            os.unlink(ask_path)
        except OSError:
            pass
        tmp_cfg.cleanup()

    pr = executor.open_pr_for_branch(
        branch=branch,
        title=f"fix(watcher): {triage.get('reason') or event.get('id')}",
        body=str(summary_data.get("summary") or ""),
        base="dev",
    )
    return {
        "pr_url": str(pr.get("html_url") or ""),
        "head_sha": str((pr.get("head") or {}).get("sha") or event.get("head_sha") or ""),
        "summary": str(summary_data.get("summary") or ""),
        "cost_usd": float(summary_data.get("cost_usd", DEFAULT_DEV_COST_USD)),
    }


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
    dev_fn: Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]] | None = None,
    sandbox_check_fn: Callable[[], None] | None = None,
    today: str | None = None,
    now_epoch: float | None = None,
) -> dict[str, int]:
    """Deterministic Phase 1 event loop with zero-token fast path, caps, sandbox check, and kill switch."""
    day = utc_today() if today is None else today
    stats = {"seen": len(events), "trusted": 0, "skipped": 0, "triaged": 0, "drafted": 0, "dev_prs": 0, "escalated": 0}

    if not events:
        state.last_success_epoch = time.time() if now_epoch is None else now_epoch
        return stats

    verify_sandbox = (lambda: assert_dev_sandbox_isolation(logger=logger)) if sandbox_check_fn is None else sandbox_check_fn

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
        triage_cost = float(triage.get("cost_usd", DEFAULT_TRIAGE_COST_USD))
        if triage_cost > MAX_COST_USD_PER_RUN:
            logger.record_alert("HIGH", "RUN_COST_CAP", f"event={event_id}: triage cost ${triage_cost:.2f} exceeded run cap")
            state.record_spend(day, triage_cost)
            break
        state.record_spend(day, triage_cost)
        stats["triaged"] += 1

        verdict = triage["verdict"]
        target = str(event.get("target") or REPO_FULL_NAME)
        head_sha = str(event.get("head_sha") or "")

        if verdict == "NO_ACTION":
            state.processed_keys.append(idem_key)
        elif verdict == "DRAFT_REPLY":
            ok_cap, cap_reason = state.check_reply_rate_caps(now_epoch=now_epoch)
            if not ok_cap:
                logger.record_alert("WARN", "REPLY_RATE_CAP", f"event={event_id}: {cap_reason}")
                stats["escalated"] += 1
                continue
            body = str(triage.get("draft_reply") or "").strip()
            executor.write_draft_reply(event_id=event_id, target=target, head_sha=head_sha, body=body)
            state.record_reply(now_epoch=now_epoch)
            state.processed_keys.append(idem_key)
            stats["drafted"] += 1
        elif verdict == "DEV_OR_REMEDIATION":
            if state.dev_prs_by_day.get(day, 0) >= MAX_DEV_PRS_PER_DAY:
                logger.record_alert("WARN", "DAILY_PR_CAP", f"event={event_id}: daily PR cap ({MAX_DEV_PRS_PER_DAY}) reached")
                stats["escalated"] += 1
                continue
            executor._assert_not_halted()
            if dev_fn is not None:
                verify_sandbox()
                res = dev_fn(event, triage)
                dev_cost = float(res.get("cost_usd", DEFAULT_DEV_COST_USD))
                state.record_spend(day, dev_cost)
                logger.record_action(
                    action="open_pr",
                    target=str(res.get("pr_url") or target),
                    head_sha=str(res.get("head_sha") or head_sha),
                    body=str(res.get("summary") or ""),
                    event_id=event_id,
                    verdict=verdict,
                )
            else:
                state.record_spend(day, DEFAULT_DEV_COST_USD)
            state.dev_prs_by_day[day] = state.dev_prs_by_day.get(day, 0) + 1
            state.processed_keys.append(idem_key)
            stats["dev_prs"] += 1
        elif verdict == "ESCALATE":
            logger.record_alert("WARN", "ESCALATE", f"event={event_id}: {triage.get('reason', 'escalated by triage')}")
            state.processed_keys.append(idem_key)
            stats["escalated"] += 1

    state.last_success_epoch = time.time() if now_epoch is None else now_epoch
    return stats


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="baseAgent Phase 1 hourly GitHub watcher & deterministic executor.")
    parser.add_argument("--check-kill-switch", action="store_true", help="Exit 2 if STOP file or unretracted HALT is active.")
    parser.add_argument("--validate-draft", metavar="PATH", help="Validate a draft JSON reply against Condition 5 safety rules.")
    parser.add_argument("--send-draft", metavar="PATH", help="Post an operator-confirmed draft reply as fleet-agent[bot].")
    parser.add_argument("--config-dir", metavar="DIR", help="Override watcher config directory.")
    parser.add_argument("--decisions-log", metavar="PATH", help="Override security-decisions.log.csv path.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    config_dir = Path(args.config_dir).expanduser() if args.config_dir else default_config_dir()
    decisions_log = Path(args.decisions_log).expanduser() if args.decisions_log else default_decisions_log()
    log_dir = config_dir / "logs"
    logger = WatcherLogger(log_dir)
    state_path = config_dir / "state.json"

    if args.check_kill_switch:
        halted, reason = check_kill_switch(config_dir, decisions_log)
        if halted:
            print(f"HALTED: {sanitize_s8(reason)}", file=sys.stderr)
            return 2
        return 0

    if args.validate_draft:
        draft_data = json.loads(Path(args.validate_draft).read_text(encoding="utf-8"))
        violations = validate_reply_content(str(draft_data.get("body") or ""))
        if violations:
            print(f"BLOCKED: {sanitize_s8('; '.join(violations))}", file=sys.stderr)
            return 2
        return 0

    executor = GitHubAppExecutor(config_dir, decisions_log, logger)

    with PortableDirLock(config_dir / "lock"):
        state = WatcherState.load(state_path)
        if args.send_draft:
            try:
                resp = executor.send_draft_reply(Path(args.send_draft), state)
            except (WatcherHaltedError, ReplyContentError, RateCapError, ValueError, RuntimeError) as exc:
                print(f"ERROR: {sanitize_s8(str(exc))}", file=sys.stderr)
                return 2
            state.save(state_path)
            url = resp.get("html_url", "")
            if url:
                print(f"Sent via {BOT_LOGIN}: {url}")
            else:
                print(f"Sent via {BOT_LOGIN}.")
            return 0

        check_heartbeat_staleness(state, logger)
        halted, reason = check_kill_switch(config_dir, decisions_log)
        if halted:
            logger.record_alert("HIGH", "KILL_SWITCH", reason)
            return 2

        poll_start_iso = utc_now_iso()
        read_token = executor.mint_scoped_token("read_only")
        allowed_user_ids = executor.fetch_collaborator_ids(read_token)
        bot_user_id = executor.fetch_bot_user_id(read_token)
        events = executor.poll_github_events(state, read_token)

        repo_dir = Path(__file__).resolve().parents[2]
        dev_runner = lambda ev, tr: run_dev_recipe(ev, tr, executor=executor, repo_dir=repo_dir)
        process_events(
            events=events,
            allowed_user_ids=allowed_user_ids,
            bot_user_id=bot_user_id,
            state=state,
            executor=executor,
            logger=logger,
            triage_fn=run_triage_recipe,
            dev_fn=dev_runner,
        )

        # Advance watermarks after successful processing
        state.watermarks["since_iso"] = poll_start_iso
        for ev in events:
            if ev.get("type") == "branch_commit" and ev.get("branch") and ev.get("head_sha"):
                state.watermarks[f"branch:{ev['branch']}"] = ev["head_sha"]
        state.last_success_epoch = time.time()
        state.save(state_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
