"""augment.gateway_client — the client side of the shared LLM gateway protocol, v1 (baseAgent 0.2, plan item T2-8).

A recorded design decision places the shared gateway (plan item T4-9, not built here) in one Python process on a
Unix-domain socket (`docs/reviews/llm-gateway-placement-2026-10-12.security-review.md`). This module is the protocol's
Python client and its pure encoders, so a language port, the Wasm host and the gateway agree on one wire format.
The full protocol is `docs/specs/gateway-client-protocol.md`.

Wire format (one request per connection):
  * the client connects to the socket (AF_UNIX, SOCK_STREAM), sends ONE request line and reads ONE reply line; the
    gateway then closes the connection. A line is compact UTF-8 JSON terminated by "\\n".
  * request: exactly the keys `session`, `aid`, `oid`, `ps`, `prompt` (condition 3: a closed shape). `session` is the
    opaque session handle the gateway issued; `aid` the agent id and `oid` the opportunity id (each a non-negative int
    or a non-empty str of at most 128 characters); `ps` the lowercase hex SHA-256 of the prompt's UTF-8 bytes;
    `prompt` the text. A client cannot name a backend, model, endpoint, key or sampling setting, and any other key is
    refused (`validate_request`).
  * reply: `{"ok": true, "value": str, "meta": object|null}` or
    `{"ok": false, "error": {"kind": "rate-limited"|"refused"|"backend-unavailable", "reason": str}}`, mirroring the
    WIT `result<string, ask-error>`; nothing else.

Before connecting, the client checks that the socket's directory is owned by the current user with mode 0700
(`check_socket_directory`); otherwise nothing is sent and `ask` returns `Ask.err(backend-unavailable)`.

`GatewayClient.ask(aid, oid, ps, text)` has the signature of the production layer's model clients
(`baseagent.production.decider`) and returns an `augment.Ask`. A connection, timeout or malformed-reply failure is
returned as `Ask.err(backend-unavailable)` (the call's outcome is unknown, so it is treated as possibly billed); a
request this client would have to send malformed raises `GatewayProtocolError` before anything is sent.

The session handle is a bearer credential: it never appears in `repr`, and it is the only authority the client holds.
The client holds no key and no backend.
"""

# Provenance (kept out of the public docs, which name roles only: P09):
# the gateway's placement is decision D25.
from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import stat
from typing import Optional

from .manager import Ask, AskError

#: The protocol name and version this client speaks (`docs/specs/gateway-client-protocol.md`).
PROTOCOL = "baseagent-gateway/v1"
#: The exact keys of a request: session handle, agent id, opportunity id, prompt SHA-256, prompt text.
REQUEST_KEYS = ("session", "aid", "oid", "ps", "prompt")
#: The error kinds a reply may carry; each becomes an `Ask` error of that kind.
ERROR_KINDS = (AskError.RATE_LIMITED, AskError.REFUSED, AskError.BACKEND_UNAVAILABLE)
#: The largest request line the client sends, in bytes (262,144). The gateway may set a lower limit.
MAX_REQUEST_BYTES = 256 * 1024
#: The largest reply line the client accepts, in bytes (1,048,576).
MAX_REPLY_BYTES = 1024 * 1024
MAX_ID_CHARS = 128
_HEX64 = re.compile(r"^[0-9a-f]{64}$")

__all__ = ["PROTOCOL", "REQUEST_KEYS", "ERROR_KINDS", "MAX_REQUEST_BYTES", "MAX_REPLY_BYTES", "GatewayProtocolError",
           "UnsafeSocketDirectory", "check_socket_directory", "prompt_sha256", "validate_request", "encode_request", "encode_reply", "decode_reply", "GatewayClient"]


class GatewayProtocolError(ValueError):
    """A request or reply that does not follow the v1 protocol."""


class UnsafeSocketDirectory(OSError):
    """The socket's directory is not owned by the current user with mode 0700 (the client refuses to connect)."""


def check_socket_directory(path: str) -> None:
    """Before connecting: the socket's directory must exist, be a real directory (not a symbolic link), be owned by
    the current user and have mode 0700 (the gateway review's condition 1, checked from the client side; `@security`'s
    T4-9 follow-up). Raises `UnsafeSocketDirectory` otherwise."""
    d = os.path.dirname(os.path.abspath(path)) or "."
    try:
        st = os.lstat(d)
    except OSError as exc:
        raise UnsafeSocketDirectory(f"the socket directory cannot be checked ({type(exc).__name__})") from None
    if not stat.S_ISDIR(st.st_mode):
        raise UnsafeSocketDirectory("the socket directory is not a directory (or is a symbolic link)")
    if st.st_uid != os.getuid():
        raise UnsafeSocketDirectory("the socket directory is not owned by the current user")
    if stat.S_IMODE(st.st_mode) != 0o700:
        raise UnsafeSocketDirectory(f"the socket directory has mode {stat.S_IMODE(st.st_mode):o}, not 700")


def prompt_sha256(prompt: str) -> str:
    """The `ps` field for `prompt`: the lowercase hex SHA-256 of its UTF-8 bytes."""
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def _id_ok(v) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return v >= 0
    return isinstance(v, str) and 0 < len(v) <= MAX_ID_CHARS


def validate_request(req) -> dict:
    """Check a decoded request against the closed v1 shape; return it, or raise `GatewayProtocolError`. The gateway
    applies the same check to every request it reads."""
    if not isinstance(req, dict):
        raise GatewayProtocolError("a request must be a JSON object")
    keys = set(req)
    if keys != set(REQUEST_KEYS):
        extra, missing = sorted(keys - set(REQUEST_KEYS)), sorted(set(REQUEST_KEYS) - keys)
        raise GatewayProtocolError(f"a request has exactly the keys {list(REQUEST_KEYS)}"
                                   f"{'; extra ' + str(extra) if extra else ''}{'; missing ' + str(missing) if missing else ''}")
    if not isinstance(req["session"], str) or not req["session"] or len(req["session"]) > 512:
        raise GatewayProtocolError("session must be a non-empty string of at most 512 characters")
    for k in ("aid", "oid"):
        if not _id_ok(req[k]):
            raise GatewayProtocolError(f"{k} must be a non-negative int or a non-empty str of at most {MAX_ID_CHARS}")
    if not isinstance(req["prompt"], str):
        raise GatewayProtocolError("prompt must be a string")
    if not isinstance(req["ps"], str) or not _HEX64.match(req["ps"]):
        raise GatewayProtocolError("ps must be a lowercase hex SHA-256")
    if req["ps"] != prompt_sha256(req["prompt"]):
        raise GatewayProtocolError("ps is not the SHA-256 of the prompt")
    return req


def encode_request(session: str, aid, oid, ps: str, prompt: str) -> bytes:
    """One request line (compact UTF-8 JSON plus "\\n"), after `validate_request`; at most `MAX_REQUEST_BYTES`."""
    req = validate_request({"session": session, "aid": aid, "oid": oid, "ps": ps, "prompt": prompt})
    line = json.dumps(req, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    if len(line) > MAX_REQUEST_BYTES:
        raise GatewayProtocolError(f"the request is {len(line)} bytes; the limit is {MAX_REQUEST_BYTES}")
    return line


def encode_reply(result: Ask) -> bytes:
    """One reply line for an `Ask` (the gateway's side; also used by test servers)."""
    if result.is_ok:
        obj = {"ok": True, "value": result.value, "meta": result.meta}
    else:
        obj = {"ok": False, "error": {"kind": result.error.kind, "reason": result.error.reason or ""}}
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"


def decode_reply(line: bytes) -> Ask:
    """The `Ask` a reply line encodes; raises `GatewayProtocolError` for anything outside the v1 reply shape."""
    try:
        obj = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise GatewayProtocolError("the reply is not UTF-8 JSON") from None
    if not isinstance(obj, dict) or not isinstance(obj.get("ok"), bool):
        raise GatewayProtocolError("the reply must be an object with a boolean 'ok'")
    if obj["ok"]:
        if set(obj) != {"ok", "value", "meta"} or not isinstance(obj["value"], str) \
                or not (obj["meta"] is None or isinstance(obj["meta"], dict)):
            raise GatewayProtocolError("an ok reply is exactly {ok, value: str, meta: object|null}")
        return Ask.ok(obj["value"], meta=obj["meta"])
    err = obj.get("error")
    if set(obj) != {"ok", "error"} or not isinstance(err, dict) or set(err) != {"kind", "reason"} \
            or err["kind"] not in ERROR_KINDS or not isinstance(err["reason"], str):
        raise GatewayProtocolError("an error reply is exactly {ok: false, error: {kind, reason}} with a known kind")
    return Ask.err(AskError(err["kind"], err["reason"]))


class GatewayClient:
    """A client of the gateway at the Unix-domain socket `path`, for one session. It holds the session handle only."""

    __slots__ = ("_path", "_session", "_timeout")

    def __init__(self, path: str, session: str, *, timeout: float = 120.0) -> None:
        if not isinstance(session, str) or not session:
            raise GatewayProtocolError("session must be a non-empty string")
        if not (isinstance(timeout, (int, float)) and timeout > 0):
            raise ValueError("timeout must be a positive number of seconds")
        self._path, self._session, self._timeout = str(path), session, float(timeout)

    def __repr__(self) -> str:                    # never the session handle
        return f"GatewayClient(path={self._path!r})"

    __str__ = __repr__

    def ask(self, aid, oid, ps: str, text: str) -> Ask:
        """Send one request and return its `Ask`. A malformed request raises before anything is sent; a transport
        or reply failure returns `Ask.err(backend-unavailable)` with a reason naming the failure class only."""
        line = encode_request(self._session, aid, oid, ps, text)
        try:
            check_socket_directory(self._path)       # before connecting; nothing is sent to an unsafe directory
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(self._timeout)
                s.connect(self._path)
                s.sendall(line)
                try:
                    s.shutdown(socket.SHUT_WR)       # optional half-close; the gateway may already have replied
                except OSError:
                    pass
                reply = self._read_line(s)
            return decode_reply(reply)
        except (OSError, GatewayProtocolError) as exc:
            return Ask.err(AskError(AskError.BACKEND_UNAVAILABLE, f"gateway: {type(exc).__name__}"))

    @staticmethod
    def _read_line(s) -> bytes:
        buf = bytearray()
        while b"\n" not in buf:
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
            if len(buf) > MAX_REPLY_BYTES:
                raise GatewayProtocolError(f"the reply exceeds {MAX_REPLY_BYTES} bytes")
        line, sep, _rest = bytes(buf).partition(b"\n")
        if not sep:
            raise GatewayProtocolError("the reply line is not terminated")
        return line
