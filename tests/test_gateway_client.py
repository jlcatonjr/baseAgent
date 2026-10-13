"""T2-8: the gateway client protocol v1 (docs/specs/gateway-client-protocol.md; `augment.gateway_client`).

The gateway itself is T4-9. These tests run the client against a FAKE in-process server on a Unix-domain socket in a
temporary directory: a thread that reads one request line, validates it with the protocol's own closed-shape check and
answers through a CapabilityManager over the scripted backend. No network, no key.
"""
import json
import os
import socket
import tempfile
import threading

import pytest

from augment import Ask, AskError, CapabilityManager
from augment import gateway_client as G
from augment.sealed import ScriptedBackend


class FakeGateway:
    """One session handle -> one CapabilityManager; one ModelAccess per aid; replies per the v1 protocol."""

    def __init__(self, handler=None, budget=10):
        self.dir = tempfile.mkdtemp(prefix="gw")
        os.chmod(self.dir, 0o700)
        self.path = os.path.join(self.dir, "g.sock")
        self.backend = ScriptedBackend(lambda p: "1")
        self.manager = CapabilityManager(self.backend)
        self.caps, self.budget, self.seen, self.handler = {}, budget, [], handler
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(self.path)
        os.chmod(self.path, 0o600)
        self.sock.listen(4)
        self.sock.settimeout(10)
        self.stop = False
        self.t = threading.Thread(target=self._serve, daemon=True)
        self.t.start()

    def _serve(self):
        while not self.stop:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            try:
                with conn:
                    self._handle(conn)
            except OSError:
                pass                     # the client went away (e.g. an oversized reply it refused)

    def _handle(self, conn):
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = conn.recv(65536)
            if not chunk:
                break
            buf += chunk
        if self.handler is not None:
            conn.sendall(self.handler(buf))
            return
        try:
            req = G.validate_request(json.loads(buf))
        except (G.GatewayProtocolError, ValueError) as exc:
            conn.sendall(G.encode_reply(Ask.err(AskError(AskError.REFUSED, type(exc).__name__))))
            return
        self.seen.append(req)
        if req["session"] != "s-good":
            conn.sendall(G.encode_reply(Ask.err(AskError(AskError.REFUSED, "unknown session"))))
            return
        cap = self.caps.get(req["aid"]) or self.caps.setdefault(
            req["aid"], self.manager.grant(req["aid"], budget=self.budget))
        conn.sendall(G.encode_reply(cap.ask(req["prompt"])))

    def close(self):
        self.stop = True
        self.sock.close()
        try:
            os.unlink(self.path)
            os.rmdir(self.dir)
        except OSError:
            pass


@pytest.fixture
def gw():
    g = FakeGateway()
    yield g
    g.close()


def _ask(client, aid=1, oid=7, prompt="Reply with 0 or 1"):
    return client.ask(aid, oid, G.prompt_sha256(prompt), prompt)


def test_round_trip_through_the_mediated_session(gw):
    c = G.GatewayClient(gw.path, "s-good", timeout=5)
    r = _ask(c)
    assert isinstance(r, Ask) and r.is_ok and r.value == "1"
    assert gw.seen[-1] == {"session": "s-good", "aid": 1, "oid": 7, "ps": G.prompt_sha256("Reply with 0 or 1"),
                           "prompt": "Reply with 0 or 1"}
    assert gw.backend.prompts == ["Reply with 0 or 1"]


def test_budget_exhaustion_is_rate_limited(tmp_path):
    g = FakeGateway(budget=1)
    try:
        c = G.GatewayClient(g.path, "s-good", timeout=5)
        assert _ask(c).is_ok
        r = _ask(c, oid=8)
        assert not r.is_ok and r.error.kind == "rate-limited"
    finally:
        g.close()


def test_unknown_session_is_refused(gw):
    r = _ask(G.GatewayClient(gw.path, "s-stolen", timeout=5))
    assert not r.is_ok and r.error.kind == "refused"


def test_the_request_shape_is_closed():
    good = {"session": "s", "aid": 1, "oid": "o-1", "ps": G.prompt_sha256("p"), "prompt": "p"}
    assert G.validate_request(dict(good)) == good
    for extra in ("model", "backend", "endpoint", "key", "temperature", "sampling"):
        with pytest.raises(G.GatewayProtocolError, match="exactly the keys"):
            G.validate_request(dict(good, **{extra: "x"}))
    for k in G.REQUEST_KEYS:
        with pytest.raises(G.GatewayProtocolError):
            G.validate_request({x: v for x, v in good.items() if x != k})
    for k, bad in [("ps", G.prompt_sha256("other")), ("ps", "ABC"), ("aid", -1), ("aid", True), ("oid", ""),
                   ("oid", "x" * 129), ("session", ""), ("prompt", 3)]:
        with pytest.raises(G.GatewayProtocolError):
            G.validate_request(dict(good, **{k: bad}))
    line = G.encode_request("s", 1, "o-1", good["ps"], "p")
    assert line.endswith(b"\n") and line.count(b"\n") == 1 and json.loads(line) == good


def test_a_malformed_request_raises_before_anything_is_sent(gw):
    c = G.GatewayClient(gw.path, "s-good", timeout=5)
    with pytest.raises(G.GatewayProtocolError):
        c.ask(1, 7, G.prompt_sha256("a different prompt"), "the prompt")
    with pytest.raises(G.GatewayProtocolError):
        c.ask(1, 7, G.prompt_sha256("x" * G.MAX_REQUEST_BYTES), "x" * G.MAX_REQUEST_BYTES)
    assert gw.seen == []


@pytest.mark.parametrize("reply", [
    b"not json\n", b'{"ok":true,"value":"1"}\n', b'{"ok":true,"value":1,"meta":null}\n',
    b'{"ok":true,"value":"1","meta":null,"key":"sk-x"}\n', b'{"ok":false,"error":{"kind":"exploded","reason":""}}\n',
    b'{"ok":false,"error":{"kind":"refused"}}\n', b'{"ok":true,"value":"1","meta":null}',   # unterminated
    b""])
def test_a_malformed_reply_is_backend_unavailable(reply):
    g = FakeGateway(handler=lambda _req: reply)
    try:
        r = _ask(G.GatewayClient(g.path, "s-good", timeout=5))
        assert not r.is_ok and r.error.kind == "backend-unavailable" and r.error.reason.startswith("gateway: ")
    finally:
        g.close()


def test_an_oversized_reply_is_refused():
    g = FakeGateway(handler=lambda _req: b"x" * (G.MAX_REPLY_BYTES + 10))
    try:
        r = _ask(G.GatewayClient(g.path, "s-good", timeout=5))
        assert not r.is_ok and r.error.kind == "backend-unavailable"
    finally:
        g.close()


def test_no_gateway_is_backend_unavailable(tmp_path):
    r = _ask(G.GatewayClient(str(tmp_path / "absent.sock"), "s-good", timeout=1))
    assert not r.is_ok and r.error.kind == "backend-unavailable"


def test_reply_codec_round_trip_and_error_kinds():
    ok = G.decode_reply(G.encode_reply(Ask.ok("7", meta={"tokens": 3})).rstrip(b"\n"))
    assert ok.is_ok and ok.value == "7" and ok.meta == {"tokens": 3}
    for kind in G.ERROR_KINDS:
        e = G.decode_reply(G.encode_reply(Ask.err(AskError(kind, "why"))).rstrip(b"\n"))
        assert not e.is_ok and (e.error.kind, e.error.reason) == (kind, "why")


def test_the_session_handle_never_appears_in_repr():
    c = G.GatewayClient("/nonexistent/g.sock", "s-secret-handle")
    assert "s-secret-handle" not in repr(c) and "s-secret-handle" not in str(c)
    with pytest.raises(G.GatewayProtocolError):
        G.GatewayClient("/x", "")
    with pytest.raises(ValueError):
        G.GatewayClient("/x", "s", timeout=0)


@pytest.mark.parametrize("mode", [0o755, 0o750, 0o701, 0o770])
def test_an_unsafe_socket_directory_is_refused_before_connecting(mode):
    g = FakeGateway()
    try:
        os.chmod(g.dir, mode)
        r = _ask(G.GatewayClient(g.path, "s-good", timeout=5))
        assert not r.is_ok and r.error.kind == "backend-unavailable" and r.error.reason == "gateway: UnsafeSocketDirectory"
        assert g.seen == [] and g.backend.prompts == []          # nothing was sent
        os.chmod(g.dir, 0o700)
        assert _ask(G.GatewayClient(g.path, "s-good", timeout=5)).is_ok
    finally:
        os.chmod(g.dir, 0o700)
        g.close()


def test_check_socket_directory(tmp_path):
    d = tmp_path / "gw"
    d.mkdir(mode=0o700)
    os.chmod(d, 0o700)
    G.check_socket_directory(str(d / "g.sock"))                 # owned by us, 0700: accepted
    with pytest.raises(G.UnsafeSocketDirectory):
        G.check_socket_directory(str(tmp_path / "absent" / "g.sock"))
    link = tmp_path / "link"
    link.symlink_to(d)
    with pytest.raises(G.UnsafeSocketDirectory, match="symbolic link"):
        G.check_socket_directory(str(link / "g.sock"))
    os.chmod(d, 0o711)
    with pytest.raises(G.UnsafeSocketDirectory, match="mode 711"):
        G.check_socket_directory(str(d / "g.sock"))
