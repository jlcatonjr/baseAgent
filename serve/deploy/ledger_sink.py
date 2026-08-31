"""Real out-of-process `LedgerSink` for O2/TEL — ships audit rows over a socket to a SEPARATE collector
process, so the events genuinely leave the exporter's address space (unlike `InMemoryLedgerSink`, which
never does). This is the "real sink" `serve/telemetry.py::LedgerExporter` needs to exercise the live
export path on target.

Fail-closed by construction: `SocketLedgerSink.emit()` raises on any socket, framing, or acknowledgement
error, so `LedgerExporter` advances its cursor only over events the collector actually acknowledged
(at-least-once, no silent drop).

Wire protocol (newline-delimited JSON, one batch per connection):
  client -> `{"events":[...]}\n`
  server -> `<accepted_count>\n`
An accepted count outside `0..len(events)` is a protocol violation and is rejected fail-closed.

**Production:** point `SocketLedgerSink(host, port)` at your central SIEM / OpenTelemetry collector
(TLS + auth terminated in front of it, retention its own concern). The bundled `Collector` is a
REFERENCE / local collector (appends each event as a JSON line to a file, ACKs the count) — for
on-target acceptance capture and tests only. It is NOT a production log system: no auth, no retention
policy, no central aggregation. The same bypass ceiling (T6, host-as-TCB) still applies; shipping audit
rows off-box does not close it.
"""
from __future__ import annotations

import json
import socket
import threading
from pathlib import Path
from typing import Callable, Optional

__all__ = ["LedgerShipError", "frame", "ship", "handle_conn", "SocketLedgerSink", "Collector"]

_MAX_LINE = 8 * 1024 * 1024  # 8 MiB request/response ceiling — refuse unbounded reads (fail-closed)


class LedgerShipError(RuntimeError):
    """A batch could not be shipped/acknowledged over the socket. Raising (not returning a short count)
    keeps `LedgerExporter` fail-closed: the cursor never advances past an unconfirmed event."""


def frame(events: list[dict]) -> bytes:
    """Serialize one batch to a single newline-terminated JSON line (JSON escapes any embedded newline,
    so exactly one `\\n` delimits the frame)."""
    return (json.dumps({"events": events}, separators=(",", ":")) + "\n").encode("utf-8")


def _recv_line(sock: socket.socket) -> bytes:
    """Read up to (and excluding) the first newline. Fail-closed: raises on EOF-before-newline or on an
    over-long line, rather than returning a truncated/partial frame."""
    buf = bytearray()
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            raise LedgerShipError("peer closed before a full line was received")
        buf.extend(chunk)
        nl = buf.find(b"\n")
        if nl != -1:
            return bytes(buf[:nl])
        if len(buf) > _MAX_LINE:
            raise LedgerShipError("line exceeded the size ceiling before a newline")


def ship(sock: socket.socket, events: list[dict]) -> int:
    """Client side: send one batch, read back the accepted count. Raises `LedgerShipError` on any socket
    error, a non-integer reply, or a count outside `0..len(events)` (over-ack is a protocol violation)."""
    try:
        sock.sendall(frame(events))
        reply = _recv_line(sock)
    except (OSError, LedgerShipError) as e:
        raise LedgerShipError(f"ship failed: {e}") from e
    try:
        accepted = int(reply.decode("ascii").strip())
    except (ValueError, UnicodeDecodeError) as e:
        raise LedgerShipError(f"non-integer acknowledgement: {reply!r}") from e
    if not 0 <= accepted <= len(events):
        raise LedgerShipError(f"acknowledged {accepted} outside 0..{len(events)} (protocol violation)")
    return accepted


def handle_conn(conn: socket.socket, sink_file: str | Path) -> int:
    """Server side (reference collector): read one batch, append each event as a JSON line to `sink_file`,
    acknowledge the count. Returns the number written. Raises on a malformed request — the caller closes
    the connection, which surfaces to the client as a fail-closed ship error (no false ACK)."""
    line = _recv_line(conn)
    try:
        payload = json.loads(line.decode("utf-8"))
        events = payload["events"]
        if not isinstance(events, list):
            raise ValueError("`events` is not a list")
    except (ValueError, KeyError, UnicodeDecodeError) as e:
        raise LedgerShipError(f"malformed request: {e}") from e
    with open(sink_file, "a", encoding="utf-8") as fh:
        for ev in events:
            fh.write(json.dumps(ev, separators=(",", ":")) + "\n")
        fh.flush()
    conn.sendall(f"{len(events)}\n".encode("ascii"))
    return len(events)


class SocketLedgerSink:
    """A `LedgerSink` (`emit(events) -> int`) that ships each batch to a collector over a fresh TCP
    connection. `connect` is injectable so the wire protocol can be tested over an AF_UNIX `socketpair`
    without binding a TCP port; production/on-target uses the default `socket.create_connection`."""

    def __init__(self, host: str, port: int, *, timeout: float = 5.0,
                 connect: Optional[Callable[[], socket.socket]] = None) -> None:
        self._host = host
        self._port = port
        self._timeout = timeout
        self._connect = connect or (lambda: socket.create_connection((host, port), timeout))

    def emit(self, events: list[dict]) -> int:
        if not events:
            return 0
        try:
            sock = self._connect()
        except OSError as e:
            raise LedgerShipError(f"connect to {self._host}:{self._port} failed: {e}") from e
        try:
            try:
                sock.settimeout(self._timeout)
            except OSError:
                pass
            return ship(sock, events)
        finally:
            try:
                sock.close()
            except OSError:
                pass


class Collector:
    """Reference / local collector — a real, separate-socket TCP listener that appends acknowledged events
    to `sink_file`. Real TCP (binds a port); used for on-target acceptance capture and CI where loopback
    is available. NOT a production log system. Start it, read `.port`, ship to it, then `.stop()`."""

    def __init__(self, sink_file: str | Path, *, host: str = "127.0.0.1", port: int = 0) -> None:
        self.sink_file = str(sink_file)
        self._host = host
        self._srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._srv.bind((host, port))
        self._srv.listen(8)
        self._srv.settimeout(0.25)
        self.port = self._srv.getsockname()[1]
        self.received = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)

    def start(self) -> "Collector":
        self._thread.start()
        return self

    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = self._srv.accept()
            except (socket.timeout, OSError):
                continue
            with conn:
                try:
                    self.received += handle_conn(conn, self.sink_file)
                except (LedgerShipError, OSError):
                    pass  # drop the malformed/broken connection; client sees a fail-closed ship error

    def stop(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=3)
        try:
            self._srv.close()
        except OSError:
            pass

    def __enter__(self) -> "Collector":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()
