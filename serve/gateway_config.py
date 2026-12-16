"""serve/gateway_config.py — the shared LLM gateway's configuration: its closed shape and its loader (plan item T4-9).

The gateway (`serve/llm_gateway.py`) takes one JSON file and nothing else. Its shape is closed (an unknown key is
refused), every limit of `@security`'s condition 8 must be set explicitly (none defaults), a session is stored by the
SHA-256 of its handle (never the handle) and a sealed backend names a secret id (never a value). The file must be owned
by the gateway's uid and not writable by group or others. Operator guide: `docs/operator/gateway-0.2.md`.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat

from augment.gateway_client import MAX_REQUEST_BYTES

__all__ = ["GatewayConfigError", "validate_config", "load_config", "load_agentteams_runner_config",
           "handle_sha256", "GATEWAY_TENANT", "LIMIT_KEYS"]

GATEWAY_TENANT = "__gateway__"             # the store tenant of the gateway-wide counters and the audit ledger
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_REL_PATH = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._-]*(/[A-Za-z0-9._-]+)*\Z")
_DOT_SEG = re.compile(r"(^|/)\.[^/]*")

TOP_KEYS = {"socket_dir", "socket_name", "state_db", "journal", "allowed_uid", "limits", "secrets", "sessions"}
TOP_REQUIRED = TOP_KEYS - {"secrets", "socket_name"}
LIMIT_KEYS = {"run_call_cap", "spend_ceiling_microusd", "call_cost_microusd", "concurrency", "max_request_bytes",
              "timeout_s"}
SESSION_KEYS_LIVE = {"name", "handle_sha256", "mode", "budget", "agent_budget", "caveats", "backend"}
SESSION_KEYS_REPLAY = {"name", "handle_sha256", "mode", "recording"}
CAVEAT_KEYS = {"max_prompt_len", "deny_substring", "prompt_prefix"}
BACKEND_KINDS = {
    "sealed": {"kind", "profile", "backend_kind", "secret_id"},
    "scripted": {"kind", "replies", "meta"},
    "agentteams": {"kind", "runner_config", "runner_config_sha256", "reservation_multiplier", "secret_id"},
}
SECRETS_KEYS = {"provider", "directory"}


class GatewayConfigError(ValueError):
    """The configuration is malformed, incomplete or unsafe; the gateway does not start."""


def handle_sha256(handle: str) -> str:
    """The digest the configuration stores for a session handle (lowercase hex SHA-256 of its UTF-8 bytes)."""
    return hashlib.sha256(handle.encode("utf-8")).hexdigest()


def _pos_int(v, what):
    if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
        raise GatewayConfigError(f"{what} must be a positive integer (got {v!r})")
    return v


def _validate_agentteams_runner_in_gateway(runner_cfg: dict, b: dict, cfg: dict, what: str) -> None:
    """Enforce Phase 2 gateway-mode semantic invariants on a `baseagent.agentteams-runner/v1` config."""
    from augment.backends.agentteams_runner import RunnerConfigError, validate_runner_config

    try:
        validate_runner_config(runner_cfg)
    except RunnerConfigError as exc:
        raise GatewayConfigError(f"{what}.backend.runner_config: {exc}") from None
    if runner_cfg["data_framing"]["allow_orchestrator_ask_tool"]:
        raise GatewayConfigError(f"{what}.backend.runner_config: allow_orchestrator_ask_tool must be false in gateway mode")
    if b["reservation_multiplier"] < runner_cfg["caps"]["max_internal_calls"]:
        raise GatewayConfigError(
            f"{what}.backend.reservation_multiplier ({b['reservation_multiplier']}) must be >= "
            f"caps.max_internal_calls ({runner_cfg['caps']['max_internal_calls']})"
        )
    if float(cfg["limits"]["timeout_s"]) <= float(runner_cfg["caps"]["deadline_s"]):
        raise GatewayConfigError(
            f"limits.timeout_s ({cfg['limits']['timeout_s']}) must be > "
            f"{what}.backend.runner_config.caps.deadline_s ({runner_cfg['caps']['deadline_s']})"
        )
    inner = runner_cfg["inner_backend"]
    if inner["kind"] == "sealed":
        if "secrets" not in cfg:
            raise GatewayConfigError(f"{what}.backend: sealed inner_backend needs top-level 'secrets' configured")
        sid = b.get("secret_id") or inner.get("secret_id")
        if not isinstance(sid, str) or not NAME.match(sid):
            raise GatewayConfigError(f"{what}.backend: sealed inner_backend requires a plain secret_id")
        sp = inner["profile"].get("seed_policy") if isinstance(inner["profile"], dict) else None
        if sp is not None:
            # Allowed since the gateway binds a run seed and per-call identity (Gateway.bind_run / call_identity,
            # 2026-12-16). Only a known per-call rule; the sealed backend still refuses any call made without them.
            from augment.backends.openrouter import SEED_RULES
            if not isinstance(sp, dict) or set(sp) != {"rule"} or sp["rule"] not in SEED_RULES:
                raise GatewayConfigError(f"{what}.backend: seed_policy must be {{'rule': one of {sorted(SEED_RULES)}}}")


def load_agentteams_runner_config(b: dict, base_dir: str) -> dict:
    """Load and SHA-256-verify an external `runner_config` file anchored to `base_dir` (O_NOFOLLOW + uid/mode)."""
    rc = b["runner_config"]
    if isinstance(rc, dict):
        return rc
    if not isinstance(rc, str) or not _REL_PATH.match(rc) or _DOT_SEG.search(rc):
        raise GatewayConfigError(f"runner_config must be a safe relative path (got {rc!r})")
    want_sha = b.get("runner_config_sha256")
    if not isinstance(want_sha, str) or not _HEX64.match(want_sha):
        raise GatewayConfigError("runner_config_sha256 must be a lowercase hex SHA-256")
    root_real = os.path.realpath(base_dir)
    cur = root_real
    parts = rc.split("/")
    for part in parts[:-1]:
        nxt = os.path.join(cur, part)
        if os.path.islink(nxt) or not os.path.isdir(nxt):
            raise GatewayConfigError(f"runner_config parent invalid or symlink: {part!r}")
        cur = nxt
    target = os.path.join(cur, parts[-1])
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(target, flags)
    except OSError as exc:
        raise GatewayConfigError(f"runner_config unreadable ({type(exc).__name__})") from None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise GatewayConfigError("runner_config is not a regular file")
        if st.st_uid != os.getuid():
            raise GatewayConfigError("runner_config is not owned by the gateway's uid")
        if st.st_mode & 0o022:
            raise GatewayConfigError(f"runner_config is writable by group or others (mode {stat.S_IMODE(st.st_mode):o})")
        if os.path.commonpath([root_real, os.path.realpath(target)]) != root_real:
            raise GatewayConfigError("runner_config escapes config anchor directory")
        chunks = []
        total = 0
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            total += len(chunk)
            if total > 1_048_576:
                raise GatewayConfigError("runner_config exceeds 1 MiB size limit")
            chunks.append(chunk)
        raw = b"".join(chunks)
    finally:
        os.close(fd)
    actual_sha = hashlib.sha256(raw).hexdigest()
    if actual_sha != want_sha:
        raise GatewayConfigError(f"runner_config SHA-256 mismatch: expected {want_sha}, got {actual_sha}")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise GatewayConfigError("runner_config is not valid UTF-8 JSON") from None


def _closed(obj, allowed, required, what):
    if not isinstance(obj, dict):
        raise GatewayConfigError(f"{what} must be an object")
    extra, missing = sorted(set(obj) - allowed), sorted(required - set(obj))
    if extra:
        raise GatewayConfigError(f"{what}: unknown keys {extra} (the configuration is a closed shape)")
    if missing:
        raise GatewayConfigError(f"{what}: missing keys {missing} (every limit is set explicitly, none defaults)")


def validate_config(cfg: dict) -> dict:
    """Check the configuration's closed shape and values; return it. Raises `GatewayConfigError`."""
    _closed(cfg, TOP_KEYS, TOP_REQUIRED, "the configuration")
    for k in ("socket_dir", "state_db", "journal"):
        if not isinstance(cfg[k], str) or not cfg[k]:
            raise GatewayConfigError(f"{k} must be a non-empty path")
    name = cfg.get("socket_name", "gateway.sock")
    if not isinstance(name, str) or not NAME.match(name):
        raise GatewayConfigError("socket_name must be a plain file name")
    if isinstance(cfg["allowed_uid"], bool) or not isinstance(cfg["allowed_uid"], int) or cfg["allowed_uid"] < 0:
        raise GatewayConfigError("allowed_uid must be a non-negative integer")
    lim = cfg["limits"]
    _closed(lim, LIMIT_KEYS, LIMIT_KEYS, "limits")
    for k in LIMIT_KEYS - {"timeout_s"}:
        _pos_int(lim[k], f"limits.{k}")
    if isinstance(lim["timeout_s"], bool) or not isinstance(lim["timeout_s"], (int, float)) or not lim["timeout_s"] > 0:
        raise GatewayConfigError("limits.timeout_s must be a positive number of seconds")
    if lim["max_request_bytes"] > MAX_REQUEST_BYTES:
        raise GatewayConfigError(f"limits.max_request_bytes exceeds the protocol's {MAX_REQUEST_BYTES}")
    if "secrets" in cfg:
        _closed(cfg["secrets"], SECRETS_KEYS, {"provider"}, "secrets")
        if cfg["secrets"]["provider"] != "systemd-creds":
            raise GatewayConfigError("secrets.provider must be 'systemd-creds' (serve/secrets_providers.py)")
    sessions = cfg["sessions"]
    if not isinstance(sessions, list) or not sessions:
        raise GatewayConfigError("sessions must be a non-empty list")
    names, digests = set(), set()
    for i, s in enumerate(sessions):
        what = f"sessions[{i}]"
        mode = s.get("mode") if isinstance(s, dict) else None
        if mode == "live":
            _closed(s, SESSION_KEYS_LIVE, SESSION_KEYS_LIVE, what)
            _pos_int(s["budget"], f"{what}.budget")
            _pos_int(s["agent_budget"], f"{what}.agent_budget")
            cav = s["caveats"]
            _closed(cav, CAVEAT_KEYS, {"max_prompt_len"}, f"{what}.caveats")
            _pos_int(cav["max_prompt_len"], f"{what}.caveats.max_prompt_len")
            if "deny_substring" in cav and (not isinstance(cav["deny_substring"], list)
                                            or not all(isinstance(x, str) and x for x in cav["deny_substring"])):
                raise GatewayConfigError(f"{what}.caveats.deny_substring must be a list of non-empty strings")
            if "prompt_prefix" in cav and not isinstance(cav["prompt_prefix"], str):
                raise GatewayConfigError(f"{what}.caveats.prompt_prefix must be a string")
            b = s["backend"]
            kind = b.get("kind") if isinstance(b, dict) else None
            if kind not in BACKEND_KINDS:
                raise GatewayConfigError(f"{what}.backend.kind must be one of {sorted(BACKEND_KINDS)}")
            if kind == "sealed":
                _closed(b, BACKEND_KINDS[kind], {"kind", "profile", "secret_id"}, f"{what}.backend")
                if "secrets" not in cfg:
                    raise GatewayConfigError("a sealed backend needs the 'secrets' provider configured")
                if not isinstance(b["secret_id"], str) or not NAME.match(b["secret_id"]):
                    raise GatewayConfigError(f"{what}.backend.secret_id must be a plain secret id (never a value)")
            elif kind == "agentteams":
                _closed(b, BACKEND_KINDS[kind], {"kind", "runner_config", "reservation_multiplier"}, f"{what}.backend")
                mult = _pos_int(b["reservation_multiplier"], f"{what}.backend.reservation_multiplier")
                if mult > 12:
                    raise GatewayConfigError(f"{what}.backend.reservation_multiplier must be <= 12 (got {mult})")
                if "secret_id" in b and (not isinstance(b["secret_id"], str) or not NAME.match(b["secret_id"])):
                    raise GatewayConfigError(f"{what}.backend.secret_id must be a plain secret id (never a value)")
                rc = b["runner_config"]
                if isinstance(rc, str):
                    if not _REL_PATH.match(rc) or _DOT_SEG.search(rc):
                        raise GatewayConfigError(f"{what}.backend.runner_config must be a safe relative path")
                    if "runner_config_sha256" not in b or not isinstance(b["runner_config_sha256"], str) \
                            or not _HEX64.match(b["runner_config_sha256"]):
                        raise GatewayConfigError(f"{what}.backend.runner_config_sha256 must be a lowercase hex SHA-256")
                elif isinstance(rc, dict):
                    if "runner_config_sha256" in b:
                        raise GatewayConfigError(f"{what}.backend: runner_config_sha256 is forbidden when runner_config is inline")
                    _validate_agentteams_runner_in_gateway(rc, b, cfg, what)
                else:
                    raise GatewayConfigError(f"{what}.backend.runner_config must be a relative path or inline object")
            else:
                _closed(b, BACKEND_KINDS[kind], {"kind", "replies"}, f"{what}.backend")
                if not isinstance(b["replies"], list) or not all(isinstance(x, str) for x in b["replies"]):
                    raise GatewayConfigError(f"{what}.backend.replies must be a list of strings")
        elif mode == "replay":
            _closed(s, SESSION_KEYS_REPLAY, SESSION_KEYS_REPLAY, what)
            _closed(s["recording"], {"journal", "session"}, {"journal", "session"}, f"{what}.recording")
        else:
            raise GatewayConfigError(f"{what}.mode must be 'live' or 'replay'")
        if not isinstance(s["name"], str) or not NAME.match(s["name"]) or s["name"] == GATEWAY_TENANT:
            raise GatewayConfigError(f"{what}.name must be a plain label")
        if not isinstance(s["handle_sha256"], str) or not _HEX64.match(s["handle_sha256"]):
            raise GatewayConfigError(f"{what}.handle_sha256 must be a lowercase hex SHA-256 (never the handle)")
        if s["name"] in names or s["handle_sha256"] in digests:
            raise GatewayConfigError(f"{what}: a session name or handle digest repeats")
        names.add(s["name"]); digests.add(s["handle_sha256"])
    return cfg


def load_config(path: str) -> dict:
    """Read, check and validate the configuration file. The file must be owned by the gateway's uid and not writable by
    group or others (checked on the opened file, so it cannot be swapped between the check and the read): whoever can
    write it chooses the sessions, the limits and the secret ids the gateway loads."""
    with open(path, "r", encoding="utf-8") as f:
        st = os.fstat(f.fileno())
        if st.st_uid != os.getuid():
            raise GatewayConfigError(f"{path}: not owned by the gateway's uid")
        if st.st_mode & 0o022:
            raise GatewayConfigError(f"{path}: writable by group or others (mode {stat.S_IMODE(st.st_mode):o})")
        try:
            cfg = json.load(f)
        except ValueError:
            raise GatewayConfigError(f"{path}: not JSON") from None
    base = os.path.dirname(os.path.abspath(path))
    cfg = validate_config(cfg)
    for k in ("socket_dir", "state_db", "journal"):            # relative paths are relative to the config file
        cfg[k] = os.path.join(base, cfg[k])
    for i, s in enumerate(cfg["sessions"]):
        if s["mode"] == "replay":
            s["recording"]["journal"] = os.path.join(base, s["recording"]["journal"])
        elif s["backend"]["kind"] == "sealed" and isinstance(s["backend"]["profile"], str):
            s["backend"]["profile"] = os.path.join(base, s["backend"]["profile"])
        elif s["backend"]["kind"] == "agentteams" and isinstance(s["backend"]["runner_config"], str):
            rc = load_agentteams_runner_config(s["backend"], base)
            _validate_agentteams_runner_in_gateway(rc, s["backend"], cfg, f"sessions[{i}]")
    return cfg

