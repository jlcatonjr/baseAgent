"""serve/llm_gateway.py — the shared LLM gateway: one Python process on a Unix-domain socket (plan item T4-9).

Decision D25 places the gateway here after `@security`'s placement review
(`docs/reviews/llm-gateway-placement-2026-10-12.security-review.md`). It speaks the client protocol v1
(`docs/specs/gateway-client-protocol.md`, `augment.gateway_client`) and meets the review's server conditions:

  1. **No TCP listener.** It binds only an `AF_UNIX` socket, created with mode 0600 in a directory of mode 0700 that the
     gateway's own uid owns (an existing directory with any other owner or mode, or a symbolic link, is refused).
  2. **Peer credentials.** Every connection's peer uid and pid are read from the kernel (`LOCAL_PEERCRED` and
     `LOCAL_PEERPID` on macOS, `SO_PEERCRED` on Linux) and audited; a uid other than the configured `allowed_uid` is
     refused before anything is read. An unreadable credential is refused too (fail closed).
  3. **A closed request shape.** Each request is checked with the protocol's own `validate_request` (exactly
     `session`, `aid`, `oid`, `ps`, `prompt`); anything else is refused before a session is looked up.
  4. **Attenuated handles per session.** Each live session has its own `PersistentCapabilityManager` (a
     `CapabilityManager` whose revocations and budgets are written through to `serve/store.py`'s SQLite store), and
     each agent (`aid`) of the session gets one `ModelAccess` from it, with a finite budget, the session's caveats and
     the session's revocation token. Revoking a session or an agent is durable: it survives a gateway restart, and an
     offline `revoke` from the command line takes effect on the running gateway's next request.
  5. **Journal before every call.** The gateway writes a request record and syncs it (`fsync`) before each backend
     call; if that write fails, the call is refused and never made. A receipt follows the call; if the receipt cannot
     be written, the reply is withheld and the client gets `backend-unavailable` (possibly billed), and the request
     stays in the journal as an attempt of unknown outcome.
  6. **Replay is separate from live.** A replay session has no backend and no manager at all: it answers only from a
     recorded gateway journal, and a request with no recording is refused. There is no code path from a replay session
     to a live call.
  7. **Exposure.** A sealed (network) backend is never built in a CI run (`CI` set): the gateway refuses before it
     loads a key, and `augment.sealed.sealed_backend` refuses on its own as well.
  8. **Configured limits (OWASP LLM10).** Every limit is required in the configuration (none defaults) and each refuses
     once exhausted: the per-session call budget, the per-agent budget, the run's call cap (all sessions of this
     gateway), the global spend ceiling, the concurrency cap, the request size limit and the backend timeout
     (`serve/limits.py`'s `TimeoutBackend`). Budgets, the call count and the spend survive a restart.
  9. **Key custody.** Keys are loaded only here, through `serve/secrets_providers.py` (`SystemdCredsProvider`), by
     secret id; the configuration names a secret id, never a value, and the command line takes no key. A reply, a
     journal record or an audit record that would carry a loaded key is withheld. Logs name the session's label, never
     its handle or a key.
 10. **The Wasm host** is a client like any other: it holds a session handle, and the protocol carries no key.

Session handles are bearer credentials. The configuration stores only their SHA-256 (`handle_sha256`); the gateway
compares digests in constant time and labels every record with the session's `name`, never its handle.

Not a boundary by itself (`serve/README.md`): the gateway holds the keys and the managers in one process, so any
process of the same uid can still ptrace it. The review's residual risks stand (a socket separates users, not
processes of one user; T6 stays bounded, never closed; the journal is unsigned).

Entry point (the configuration file is the only input; there is no key argument):
    python -m serve.llm_gateway serve  --config gateway.json
    python -m serve.llm_gateway revoke --config gateway.json --session NAME [--aid AID]
    python -m serve.llm_gateway new-handle
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import logging
import os
import re
import secrets as _secrets
import signal
import socket
import socketserver
import stat
import struct
import sys
import threading
import time
from typing import Callable, Optional

from augment import sealed as _sealed
from augment.caveat import CaveatSet, deny_substring, max_prompt_len, prompt_prefix
from augment.gateway_client import (MAX_REQUEST_BYTES, PROTOCOL, GatewayProtocolError, encode_reply,
                                    validate_request)
from augment.manager import Ask, AskError
from baseagent.production.journal import recover_journal
from serve.audit import AuditSink
from serve.limits import TimeoutBackend
from serve.secrets_providers import SystemdCredsProvider
from serve.store import PersistentCapabilityManager, PersistentPolicyStore

__all__ = ["Gateway", "GatewayConfigError", "GatewayJournal", "JournalWriteFailed", "load_config",
           "validate_config", "peer_credentials", "handle_sha256", "main"]

LOG = logging.getLogger("serve.llm_gateway")

GATEWAY_TENANT = "__gateway__"             # the store tenant of the gateway-wide counters and the audit ledger
SESSION_TOKEN = "session"                  # every grant of a session carries this token id: revoking it revokes all
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_SUN_PATH_MAX = 100                        # macOS sun_path is 104 bytes; Linux 108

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


class JournalWriteFailed(OSError):
    """A journal record could not be written and synced."""


def handle_sha256(handle: str) -> str:
    """The digest the configuration stores for a session handle (lowercase hex SHA-256 of its UTF-8 bytes)."""
    return hashlib.sha256(handle.encode("utf-8")).hexdigest()


def _id_key(v) -> str:
    """A typed key for an `aid` or `oid`: the int 3 and the string "3" are different ids."""
    return f"i:{v}" if isinstance(v, int) else f"s:{v}"


# ------------------------------------------------------------------------------------------------ configuration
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
    if not isinstance(name, str) or not _NAME.match(name):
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
                if not isinstance(b["secret_id"], str) or not _NAME.match(b["secret_id"]):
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
        if not isinstance(s["name"], str) or not _NAME.match(s["name"]) or s["name"] == GATEWAY_TENANT:
            raise GatewayConfigError(f"{what}.name must be a plain label")
        if not isinstance(s["handle_sha256"], str) or not _HEX64.match(s["handle_sha256"]):
            raise GatewayConfigError(f"{what}.handle_sha256 must be a lowercase hex SHA-256 (never the handle)")
        if s["name"] in names or s["handle_sha256"] in digests:
            raise GatewayConfigError(f"{what}: a session name or handle digest repeats")
        names.add(s["name"]); digests.add(s["handle_sha256"])
    return cfg


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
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


# ------------------------------------------------------------------------------------------------ peer credentials
def peer_credentials(conn: socket.socket):
    """(uid, pid) of the process at the other end of a connected AF_UNIX socket, from the kernel. pid is None where
    the platform does not report it. Raises OSError when the uid cannot be read (the caller refuses the connection)."""
    if hasattr(socket, "SO_PEERCRED"):                                      # Linux: struct ucred {pid, uid, gid}
        raw = conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
        pid, uid, _gid = struct.unpack("3i", raw)
        return uid, pid
    if sys.platform == "darwin":                                            # SOL_LOCAL = 0
        local_peercred = getattr(socket, "LOCAL_PEERCRED", 1)
        raw = conn.getsockopt(0, local_peercred, 76)                         # struct xucred
        version, uid = struct.unpack_from("=II", raw)
        if version != 0:                                                    # XUCRED_VERSION
            raise OSError("unexpected xucred version")
        try:
            pid = struct.unpack("=I", conn.getsockopt(0, 2, 4))[0]          # LOCAL_PEERPID
        except OSError:
            pid = None
        return uid, pid
    raise OSError("peer credentials are not available on this platform")


# ------------------------------------------------------------------------------------------------ journal
class GatewayJournal:
    """The gateway's append-only call journal: compact JSON lines (sorted keys), each flushed and synced to disk before
    the caller goes on (the discipline of `baseagent.production.journal.Journal`). A torn final record left by a crash
    is cut aside at start (`recover_journal`), and request ids continue after the largest recorded one."""

    def __init__(self, path: str) -> None:
        self.path = path
        if os.path.exists(path) and os.path.getsize(path) > 0:
            recs, _fix = recover_journal(path)
        else:
            recs = []
        self.next_rid = 1 + max((r.get("rid") or 0 for r in recs if r.get("j") == "req"), default=0)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        self._f = os.fdopen(fd, "a", encoding="utf-8")

    def write(self, rec: dict) -> None:
        try:
            self._f.write(json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                                     allow_nan=False) + "\n")
            self._f.flush()
            os.fsync(self._f.fileno())
        except (OSError, ValueError) as exc:
            raise JournalWriteFailed(f"journal write failed ({type(exc).__name__})") from None

    def close(self) -> None:
        try:
            self._f.close()
        except OSError:
            pass


def load_recording(path: str, session_name: str) -> dict:
    """The replies a live session recorded in a gateway journal: {(aid key, oid key, ps): (value, meta)}. Only requests
    with a successful receipt are recordings; a torn final record is ignored (read-only)."""
    from baseagent.production.journal import scan_journal
    recs, _end, _tail = scan_journal(path)
    reqs = {r["rid"]: r for r in recs if r.get("j") == "req" and r.get("session") == session_name}
    out = {}
    for r in recs:
        if r.get("j") == "recv" and "reply" in r and r.get("rid") in reqs:
            q = reqs[r["rid"]]
            out[(_id_key(q["aid"]), _id_key(q["oid"]), q["ps"])] = (r["reply"], r.get("meta"))
    return out


# ------------------------------------------------------------------------------------------------ the store
class _LockedStore:
    """Serializes every call to one `PersistentPolicyStore` connection shared by the server's threads."""

    def __init__(self, store: PersistentPolicyStore) -> None:
        self._s, self._l = store, threading.RLock()

    def __getattr__(self, name):
        fn = getattr(self._s, name)
        if not callable(fn):
            return fn

        def call(*a, **k):
            with self._l:
                return fn(*a, **k)
        return call


def _open_store(path: str):
    new = not os.path.exists(path)
    store = PersistentPolicyStore(path, check_same_thread=False)
    if new:
        os.chmod(path, 0o600)
    return _LockedStore(store)


# ------------------------------------------------------------------------------------------------ sessions
class _Session:
    __slots__ = ("name", "mode", "digest", "manager", "caveats", "agent_budget", "budget", "lock", "access",
                 "recording")

    def __init__(self, spec: dict) -> None:
        self.name, self.mode, self.digest = spec["name"], spec["mode"], spec["handle_sha256"]
        self.manager = None                 # a replay session has none: no backend is reachable from it
        self.caveats = None
        self.agent_budget = spec.get("agent_budget")
        self.budget = spec.get("budget")
        self.lock = threading.Lock()
        self.access = {}
        self.recording = None

    def handle_for(self, aid):
        """The agent's one `ModelAccess` in this session (granted on first use, with its finite budget, the session's
        caveats and the session's revocation token; a budget already spent before a restart stays spent)."""
        key = _id_key(aid)
        h = self.access.get(key)
        if h is None:
            left = self.manager.remaining_budget(key)
            h = self.manager.grant(key, budget=self.agent_budget if left is None else left, caveats=self.caveats,
                                   token_id=SESSION_TOKEN)
            self.access[key] = h
        return h


def default_backend_factory(spec: dict, load_key: Callable[[str], str]):
    """Build a session's backend. `scripted` (tests and dry runs: no network, no key); `sealed` (the frozen-profile
    OpenRouter backend, `augment.sealed`): refused in a CI run before the key is loaded."""
    if spec["kind"] == "scripted":
        return _sealed.ScriptedBackend(spec["replies"], meta=spec.get("meta"))
    if _sealed._ci():
        raise _sealed.SealedBackendRefused("a CI run never builds a network backend (gateway review, condition 7)")
    profile = spec["profile"]
    if isinstance(profile, str):
        with open(profile, "r", encoding="utf-8") as f:
            profile = json.load(f)
    return _sealed.sealed_backend(profile, kind=spec.get("backend_kind", "chat"), key=load_key(spec["secret_id"]))


# ------------------------------------------------------------------------------------------------ the gateway
class Gateway:
    """The gateway over one configuration. `start()` serves in a background thread (tests); `serve_forever()` serves
    in the calling thread (the entry point); `close()` stops and removes the socket.

    `secret_provider` (default: `SystemdCredsProvider` from the configuration) and `backend_factory` (default:
    `default_backend_factory`) are injection points for tests; the configuration never carries a key."""

    def __init__(self, cfg: dict, *, secret_provider=None, backend_factory=None) -> None:
        self.cfg = validate_config(cfg)
        self.limits = dict(cfg["limits"])
        self.allowed_uid = cfg["allowed_uid"]
        self._provider = secret_provider
        if self._provider is None and "secrets" in cfg:
            self._provider = SystemdCredsProvider(cfg["secrets"].get("directory"))
        self._loaded_secrets: list = []
        self._lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(self.limits["concurrency"])
        self.store = _open_store(cfg["state_db"])
        self.audit = AuditSink(self.store, tenant=GATEWAY_TENANT)
        factory = backend_factory or default_backend_factory
        self.sessions: list = []
        for spec in cfg["sessions"]:
            s = _Session(spec)
            if s.mode == "live":
                backend = factory(spec["backend"], self._load_key)
                cav = spec["caveats"]
                caveats = [max_prompt_len(cav["max_prompt_len"])]
                caveats += [deny_substring(x) for x in cav.get("deny_substring", ())]
                if "prompt_prefix" in cav:
                    caveats.append(prompt_prefix(cav["prompt_prefix"]))
                s.caveats = CaveatSet(*caveats)
                s.manager = PersistentCapabilityManager(TimeoutBackend(backend, timeout_s=self.limits["timeout_s"]),
                                                        self.store, tenant=s.name)
                left = self.store.budgets(GATEWAY_TENANT).get(f"session:{s.name}")
                if left is None:
                    self.store.set_budget(GATEWAY_TENANT, f"session:{s.name}", s.budget)
            else:
                s.recording = load_recording(spec["recording"]["journal"], spec["recording"]["session"])
            self.sessions.append(s)
        counters = self.store.budgets(GATEWAY_TENANT)
        self._run_calls = counters.get("run_calls", 0)
        self._spend = counters.get("spend_microusd", 0)
        self.journal = GatewayJournal(cfg["journal"])
        self.socket_path = os.path.join(cfg["socket_dir"], cfg.get("socket_name", "gateway.sock"))
        self._server = None
        self._thread = None

    # -- keys (condition 9) --------------------------------------------------------------------------------------
    def _load_key(self, secret_id: str) -> str:
        if self._provider is None:
            raise GatewayConfigError("no secrets provider is configured")
        value = self._provider.get(secret_id)              # SecretUnavailable (id only) on any failure: fail closed
        self._loaded_secrets.append(value)
        return value

    def _carries_secret(self, *texts) -> bool:
        return any(sec and sec in t for sec in self._loaded_secrets for t in texts if t)

    # -- revocation (condition 4) ----------------------------------------------------------------------------------
    def _session_named(self, name):
        for s in self.sessions:
            if s.name == name:
                return s
        raise KeyError(f"no session named {name!r}")

    def revoke_session(self, name: str) -> None:
        s = self._session_named(name)
        self.store.add_revoked_token(name, SESSION_TOKEN)
        if s.manager is not None:
            s.manager.revoke_token(SESSION_TOKEN)
        self.audit.record("-", "revoke-session", session=name)

    def revoke_agent(self, name: str, aid) -> None:
        s = self._session_named(name)
        self.store.add_revoked(name, _id_key(aid))
        if s.manager is not None:
            s.manager.revoke(_id_key(aid))
        self.audit.record(_id_key(aid), "revoke-agent", session=name)

    def _revoked(self, s: _Session, aid) -> bool:
        # read the durable store on every request, so an offline `revoke` reaches a running gateway at once
        return SESSION_TOKEN in self.store.revoked_tokens(s.name) or _id_key(aid) in self.store.revoked_agents(s.name)

    # -- one request ------------------------------------------------------------------------------------------------
    def _lookup(self, handle: str):
        d = handle_sha256(handle)
        found = None
        for s in self.sessions:
            if hmac.compare_digest(s.digest, d):
                found = s
        return found

    def _persist_counters(self, s: Optional[_Session] = None, left: Optional[int] = None) -> None:
        self.store.set_budget(GATEWAY_TENANT, "run_calls", self._run_calls)
        self.store.set_budget(GATEWAY_TENANT, "spend_microusd", self._spend)
        if s is not None:
            self.store.set_budget(GATEWAY_TENANT, f"session:{s.name}", left)

    def dispatch(self, req: dict, uid=None, pid=None) -> Ask:
        """Answer one validated request (the closed shape is already checked)."""
        s = self._lookup(req["session"])
        aid, oid, ps = req["aid"], req["oid"], req["ps"]
        if s is None:
            self.audit.record(_id_key(aid), "refused", reason="unknown session", uid=uid, pid=pid)
            return Ask.err(AskError(AskError.REFUSED, "unknown session"))
        if self._revoked(s, aid):
            self.audit.record(_id_key(aid), "refused", session=s.name, reason="revoked", uid=uid, pid=pid)
            return Ask.err(AskError(AskError.REFUSED, "capability revoked"))
        if s.mode == "replay":                                              # condition 6: never a live call
            rec = s.recording.get((_id_key(aid), _id_key(oid), ps))
            self.audit.record(_id_key(aid), "replay", session=s.name, oid=_id_key(oid), hit=rec is not None,
                              uid=uid, pid=pid)
            if rec is None:
                return Ask.err(AskError(AskError.REFUSED, "replay: no recording for this request"))
            return Ask.ok(rec[0], meta=rec[1])
        cost = self.limits["call_cost_microusd"]
        with self._lock:                                                    # condition 8: reserve before the call
            left = self.store.budgets(GATEWAY_TENANT).get(f"session:{s.name}", 0)
            why = ("session budget" if left <= 0 else
                   "run call cap" if self._run_calls >= self.limits["run_call_cap"] else
                   "spend ceiling" if self._spend + cost > self.limits["spend_ceiling_microusd"] else None)
            if why:
                self.audit.record(_id_key(aid), "rate-limited", session=s.name, reason=why, uid=uid, pid=pid)
                return Ask.err(AskError(AskError.RATE_LIMITED, why))
            self._run_calls += 1; self._spend += cost; left -= 1
            self._persist_counters(s, left)
            rid = self.journal.next_rid; self.journal.next_rid += 1
            try:                                                            # condition 5: journal, synced, first
                self.journal.write({"j": "req", "rid": rid, "session": s.name, "aid": aid, "oid": oid, "ps": ps,
                                    "wall": time.time()})
            except JournalWriteFailed:
                self._run_calls -= 1; self._spend -= cost; left += 1
                self._persist_counters(s, left)
                self.audit.record(_id_key(aid), "refused", session=s.name, reason="journal write failed",
                                  uid=uid, pid=pid)
                LOG.error("journal write failed; call refused (session=%s)", s.name)
                return Ask.err(AskError(AskError.REFUSED, "journal write failed"))
        with s.lock:
            res = s.handle_for(aid).ask(req["prompt"])
        with self._lock:
            if not res.is_ok and res.error.kind in (AskError.RATE_LIMITED, AskError.REFUSED):
                self._run_calls -= 1; self._spend -= cost                   # denied before the provider: not billed
                left = self.store.budgets(GATEWAY_TENANT).get(f"session:{s.name}", 0) + 1
                self._persist_counters(s, left)
            elif res.is_ok and isinstance(res.meta, dict) and isinstance(res.meta.get("cost"), (int, float)) \
                    and not isinstance(res.meta.get("cost"), bool) and res.meta["cost"] >= 0:
                self._spend += int(round(res.meta["cost"] * 1_000_000)) - cost   # the provider's reported cost
                self._persist_counters()
        if res.is_ok and self._carries_secret(res.value, json.dumps(res.meta)):  # condition 9
            res = Ask.err(AskError(AskError.BACKEND_UNAVAILABLE, "reply withheld"))
        rec = ({"j": "recv", "rid": rid, "reply": res.value, "meta": res.meta} if res.is_ok else
               {"j": "recv", "rid": rid, "err": {"kind": res.error.kind, "reason": res.error.reason or ""}})
        if not res.is_ok and self._carries_secret(res.error.reason):
            rec["err"]["reason"] = "withheld"
            res = Ask.err(AskError(res.error.kind, "withheld"))
        try:
            self.journal.write(rec)
        except JournalWriteFailed:
            LOG.error("journal receipt failed; reply withheld (session=%s)", s.name)
            res = Ask.err(AskError(AskError.BACKEND_UNAVAILABLE, "journal receipt failed"))
        self.audit.record(_id_key(aid), "ask", session=s.name, oid=_id_key(oid), rid=rid,
                          outcome="ok" if res.is_ok else res.error.kind, uid=uid, pid=pid)
        LOG.info("ask session=%s rid=%s outcome=%s", s.name, rid, "ok" if res.is_ok else res.error.kind)
        return res

    # -- one connection ---------------------------------------------------------------------------------------------
    def _read_line(self, conn) -> bytes:
        limit = self.limits["max_request_bytes"]
        buf = bytearray()
        while b"\n" not in buf:
            chunk = conn.recv(65536)
            if not chunk:
                break
            buf += chunk
            if len(buf) > limit + 1:
                raise GatewayProtocolError("request too large")
        line, sep, _ = bytes(buf).partition(b"\n")
        if len(line) + len(sep) > limit:
            raise GatewayProtocolError("request too large")
        if not sep:
            raise GatewayProtocolError("the request line is not terminated")
        return line

    def handle_connection(self, conn: socket.socket) -> None:
        try:
            uid, pid = peer_credentials(conn)
        except OSError:
            uid = pid = None
        if uid is None or uid != self.allowed_uid:                           # condition 2
            self.audit.record("-", "peer-refused", uid=uid, pid=pid)
            LOG.warning("connection refused: peer uid=%s pid=%s", uid, pid)
            self._send(conn, Ask.err(AskError(AskError.REFUSED, "peer not allowed")))
            return
        if not self._slots.acquire(blocking=False):                         # condition 8: concurrency cap
            self.audit.record("-", "rate-limited", reason="concurrency cap", uid=uid, pid=pid)
            self._send(conn, Ask.err(AskError(AskError.RATE_LIMITED, "concurrency cap")))
            return
        try:
            conn.settimeout(float(self.limits["timeout_s"]))
            try:
                line = self._read_line(conn)
                try:
                    req = json.loads(line.decode("utf-8"))
                except (UnicodeDecodeError, ValueError):
                    raise GatewayProtocolError("the request is not UTF-8 JSON") from None
                validate_request(req)                                        # condition 3: the closed shape
            except GatewayProtocolError as exc:
                reason = str(exc) if str(exc) == "request too large" else "malformed request"
                self.audit.record("-", "refused", reason=reason, uid=uid, pid=pid)
                self._send(conn, Ask.err(AskError(AskError.REFUSED, reason)))
                return
            except OSError:
                return
            try:
                res = self.dispatch(req, uid, pid)
            except Exception as exc:                                        # noqa: BLE001  fail closed, never silent
                LOG.error("internal error (%s); the call's outcome is unknown", type(exc).__name__)
                res = Ask.err(AskError(AskError.BACKEND_UNAVAILABLE, "gateway internal error"))
            self._send(conn, res)
        finally:
            self._slots.release()

    @staticmethod
    def _send(conn, res: Ask) -> None:
        try:
            conn.sendall(encode_reply(res))
        except OSError:
            pass

    # -- the socket (condition 1) -------------------------------------------------------------------------------------
    def _prepare_socket_dir(self) -> None:
        d = self.cfg["socket_dir"]
        if not os.path.lexists(d):
            os.mkdir(d, 0o700)
            os.chmod(d, 0o700)
        st = os.lstat(d)
        if not stat.S_ISDIR(st.st_mode):
            raise GatewayConfigError("socket_dir is not a directory (or is a symbolic link)")
        if st.st_uid != os.getuid():
            raise GatewayConfigError("socket_dir is not owned by the gateway's uid")
        if stat.S_IMODE(st.st_mode) != 0o700:
            raise GatewayConfigError(f"socket_dir has mode {stat.S_IMODE(st.st_mode):o}, not 700")
        if len(self.socket_path.encode()) > _SUN_PATH_MAX:
            raise GatewayConfigError("the socket path is too long for AF_UNIX; choose a shorter socket_dir")
        if os.path.lexists(self.socket_path):
            if not stat.S_ISSOCK(os.lstat(self.socket_path).st_mode):
                raise GatewayConfigError("the socket path exists and is not a socket")
            os.unlink(self.socket_path)                                      # a stale socket from a previous run

    def bind(self) -> None:
        self._prepare_socket_dir()
        gw = self

        class _Handler(socketserver.BaseRequestHandler):
            def handle(self):
                gw.handle_connection(self.request)

        class _Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
            daemon_threads = True

        old = os.umask(0o177)                                               # the socket is born 0600
        try:
            self._server = _Server(self.socket_path, _Handler)
        finally:
            os.umask(old)
        os.chmod(self.socket_path, 0o600)
        self.journal.write({"j": "gateway-start", "pid": os.getpid(), "protocol": PROTOCOL, "wall": time.time()})
        self.audit.record("-", "gateway-start", pid=os.getpid(), sessions=[s.name for s in self.sessions])
        LOG.info("gateway listening on a Unix-domain socket (%d sessions)", len(self.sessions))

    def start(self) -> "Gateway":
        self.bind()
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05},
                                        daemon=True)
        self._thread.start()
        return self

    def serve_forever(self) -> None:
        self.bind()
        try:
            self._server.serve_forever(poll_interval=0.2)
        finally:
            self.close()

    def close(self) -> None:
        if self._server is not None:
            if self._thread is not None:
                self._server.shutdown()
            self._server.server_close()
            self._server = None
            try:
                os.unlink(self.socket_path)
            except OSError:
                pass
        self.journal.close()


# ------------------------------------------------------------------------------------------------ entry point
def _parse_aid(v: str):
    return int(v) if v.isdigit() else v


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m serve.llm_gateway",
                                 description="The shared LLM gateway on a Unix-domain socket (T4-9). Keys are never "
                                             "taken on the command line: the configuration names secret ids only.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("serve", help="serve the configured sessions")
    p.add_argument("--config", required=True)
    p = sub.add_parser("revoke", help="durably revoke a session (or one agent of it); works while the gateway runs")
    p.add_argument("--config", required=True)
    p.add_argument("--session", required=True)
    p.add_argument("--aid", help="revoke only this agent (digits are an integer id)")
    sub.add_parser("new-handle", help="print a fresh session handle and the digest the configuration stores")
    a = ap.parse_args(argv)
    if a.cmd == "new-handle":
        h = _secrets.token_urlsafe(32)
        print(json.dumps({"handle": h, "handle_sha256": handle_sha256(h)}))
        return 0
    cfg = load_config(a.config)
    if a.cmd == "revoke":
        names = {s["name"] for s in cfg["sessions"]}
        if a.session not in names:
            print(f"no session named {a.session!r}", file=sys.stderr)
            return 2
        store = _open_store(cfg["state_db"])
        if a.aid is None:
            store.add_revoked_token(a.session, SESSION_TOKEN)
        else:
            store.add_revoked(a.session, _id_key(_parse_aid(a.aid)))
        AuditSink(store, tenant=GATEWAY_TENANT).record(
            "-" if a.aid is None else _id_key(_parse_aid(a.aid)), "revoke-offline", session=a.session)
        store.close()
        return 0
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    gw = Gateway(cfg)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        gw.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
