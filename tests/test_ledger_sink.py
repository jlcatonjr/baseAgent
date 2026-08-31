"""O2/TEL real socket sink (serve/deploy/ledger_sink.py).

The wire protocol (frame / ship / handle_conn / SocketLedgerSink) is exercised over an AF_UNIX
`socketpair` so no TCP port is bound — this runs even where loopback TCP is unavailable. The real-TCP
`Collector` path is covered by one test that skips when loopback is blocked (it runs on the VM / CI).
Proves at-least-once + fail-closed: a broken/refused connection or a bad ACK raises rather than silently
advancing the exporter's cursor.
"""
import socket
import threading

import pytest

from serve.deploy.ledger_sink import (
    Collector, LedgerShipError, SocketLedgerSink, handle_conn, ship,
)
from serve.store import PersistentPolicyStore
from serve.telemetry import LedgerExporter

EVENTS = [{"seq": i, "ok": True} for i in range(4)]


def _loopback_ok() -> bool:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.listen(1)
        c = socket.create_connection(("127.0.0.1", port), timeout=1); c.close(); s.close()
        return True
    except OSError:
        return False


def _served_pair(sink_file, *, handler=handle_conn):
    """A connected client socket whose peer is served once by `handler` in a background thread."""
    cli, srv = socket.socketpair()
    t = threading.Thread(target=handler, args=(srv, str(sink_file)), daemon=True)
    t.start()
    return cli, srv, t


def test_ship_and_handle_roundtrip(tmp_path):
    sink = tmp_path / "s.jsonl"
    cli, srv, t = _served_pair(sink)
    try:
        assert ship(cli, EVENTS) == len(EVENTS)
    finally:
        cli.close(); srv.close(); t.join(timeout=2)
    assert sink.read_text().count("\n") == len(EVENTS)


def test_ship_fail_closed_on_broken_peer():
    cli, srv = socket.socketpair()
    srv.close()  # peer gone before any reply -> no false ACK
    with pytest.raises(LedgerShipError):
        ship(cli, EVENTS)
    cli.close()


def test_ship_rejects_over_ack():
    def over_ack(conn, _sink):
        conn.recv(65536)
        conn.sendall(b"999\n")  # claims more than offered -> protocol violation
    cli, srv, t = _served_pair("/dev/null", handler=over_ack)
    try:
        with pytest.raises(LedgerShipError):
            ship(cli, EVENTS)
    finally:
        cli.close(); srv.close(); t.join(timeout=2)


def test_ship_rejects_non_integer_ack():
    def bad_ack(conn, _sink):
        conn.recv(65536)
        conn.sendall(b"not-a-number\n")
    cli, srv, t = _served_pair("/dev/null", handler=bad_ack)
    try:
        with pytest.raises(LedgerShipError):
            ship(cli, EVENTS)
    finally:
        cli.close(); srv.close(); t.join(timeout=2)


def test_socket_sink_emit_ships_over_injected_connect(tmp_path):
    sink = tmp_path / "s.jsonl"
    threads: list[threading.Thread] = []

    def connect():
        cli, srv = socket.socketpair()
        t = threading.Thread(target=handle_conn, args=(srv, str(sink)), daemon=True)
        t.start(); threads.append(t)
        return cli

    exporter = LedgerExporter(_store(3), SocketLedgerSink("x", 0, connect=connect), tenant="t")
    assert exporter.export() == 3
    assert exporter.cursor == 3.0
    for t in threads:
        t.join(timeout=2)
    assert sink.read_text().count("\n") == 3


def test_socket_sink_emit_fail_closed_on_refused_connect():
    def refuse():
        raise ConnectionRefusedError("nothing listening")

    exporter = LedgerExporter(_store(2), SocketLedgerSink("x", 0, connect=refuse), tenant="t")
    with pytest.raises(LedgerShipError):
        exporter.export()
    assert exporter.cursor is None  # fail-closed: cursor did NOT advance


def _store(n: int) -> PersistentPolicyStore:
    store = PersistentPolicyStore(":memory:")
    for i in range(n):
        store.append_audit("t", "a", "ask", {"seq": i}, ts=float(i + 1))
    return store


@pytest.mark.skipif(not _loopback_ok(), reason="loopback TCP unavailable in this sandbox (runs on VM/CI)")
def test_real_tcp_collector_roundtrip(tmp_path):
    sink = tmp_path / "s.jsonl"
    with Collector(sink) as col:
        exporter = LedgerExporter(_store(4), SocketLedgerSink("127.0.0.1", col.port), tenant="t")
        assert exporter.export() == 4
    assert sink.read_text().count("\n") == 4
