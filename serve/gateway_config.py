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

__all__ = ["GatewayConfigError", "validate_config", "load_config", "handle_sha256", "GATEWAY_TENANT", "LIMIT_KEYS"]

GATEWAY_TENANT = "__gateway__"             # the store tenant of the gateway-wide counters and the audit ledger
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")

TOP_KEYS = {"socket_dir", "socket_name", "state_db", "journal", "allowed_uid", "limits", "secrets", "sessions"}
TOP_REQUIRED = TOP_KEYS - {"secrets", "socket_name"}
LIMIT_KEYS = {"run_call_cap", "spend_ceiling_microusd", "call_cost_microusd", "concurrency", "max_request_bytes",
              "timeout_s"}
SESSION_KEYS_LIVE = {"name", "handle_sha256", "mode", "budget", "agent_budget", "caveats", "backend"}
SESSION_KEYS_REPLAY = {"name", "handle_sha256", "mode", "recording"}
CAVEAT_KEYS = {"max_prompt_len", "deny_substring", "prompt_prefix"}
BACKEND_KINDS = {"sealed": {"kind", "profile", "backend_kind", "secret_id"},
                 "scripted": {"kind", "replies", "meta"}}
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
    for s in cfg["sessions"]:
        if s["mode"] == "replay":
            s["recording"]["journal"] = os.path.join(base, s["recording"]["journal"])
        elif s["backend"]["kind"] == "sealed" and isinstance(s["backend"]["profile"], str):
            s["backend"]["profile"] = os.path.join(base, s["backend"]["profile"])
    return cfg

