"""O2 / TEL-ledger-export-live — on-target capture driver.

Drives `serve.telemetry.LedgerExporter` against a REAL out-of-process socket sink
(`serve.deploy.ledger_sink.Collector` + `SocketLedgerSink`) and proves, on a real kernel:

  Phase 1 — FAIL-CLOSED:   collector down  -> export() raises, cursor stays None, nothing shipped.
  Phase 2 — AT-LEAST-ONCE: collector up    -> all pending events ship once, cursor advances,
                                              the collector file holds exactly them.
  Phase 3 — NO-DROP / NO-DUP: append a tail, take the collector down mid-flight -> export() raises and
                                              the cursor HOLDS at the acked prefix; bring it back ->
                                              only the tail re-ships (cursor-based, no duplicate), and a
                                              final export() ships 0.

The transcript's green marker is written ONLY if every phase passes (fail-closed); on any failure it
writes a FAIL transcript WITHOUT the marker and exits non-zero, so the acceptance battery never greens a
failed run. Runs inside the Linux VM (or any host with loopback + the repo); localhost-only, so it needs
no off-box egress and runs under the egress lockdown.

Honest scope: the collector is a real SEPARATE process over a real socket — enough to exercise the live
export path. It is NOT a central SIEM; production points `SocketLedgerSink` at your real collector. T6 +
host-as-TCB stay bounded, never closed.
"""
from __future__ import annotations

import argparse
import os
import platform
import sys
import tempfile
from pathlib import Path

from serve.deploy.ledger_sink import Collector, LedgerShipError, SocketLedgerSink
from serve.store import PersistentPolicyStore
from serve.telemetry import LedgerExporter

GREEN_MARKER = "ON-TARGET TEL LEDGER-EXPORT LIVE GREEN"
DEFAULT_TRANSCRIPT = "serve/deploy/transcripts/2026-08-31-tel-ontarget.txt"

_TENANT = "tenant-A"
_AGENT = "agent-Z"


def _free_port() -> int:
    """A port that (transiently) nothing listens on — bound then released, so a connect refuses."""
    import socket as _s
    s = _s.socket(_s.AF_INET, _s.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _seed(store: PersistentPolicyStore, tenant: str, start: int, n: int) -> None:
    for i in range(start, start + n):
        store.append_audit(tenant, _AGENT, "ask", {"seq": i, "ok": True}, ts=float(i + 1))


def _revive(sink_file: str, host: str, port: int, *, attempts: int = 20, delay: float = 0.1) -> Collector:
    """Restart a collector bound to a SPECIFIC port (the one the exporter's sink still targets). Retries
    briefly so a just-freed port in TIME_WAIT does not spuriously fail the run."""
    import time
    last: OSError | None = None
    for _ in range(attempts):
        try:
            return Collector(sink_file, host=host, port=port).start()
        except OSError as e:  # address still in use — wait for the kernel to release it
            last = e
            time.sleep(delay)
    raise LedgerShipError(f"could not rebind collector on port {port} after {attempts} tries: {last}")


def capture(host: str = "127.0.0.1") -> tuple[bool, str]:
    """Run the three phases. Returns (passed, transcript_text). Never partially trusts: a phase that does
    not behave exactly as required makes the whole run fail (no green marker)."""
    log: list[str] = []
    def w(line: str = "") -> None:
        log.append(line)

    w("=== TEL-ledger-export-live — on-target live-export capture ===")
    w(f"host: {platform.platform()}  python: {platform.python_version()}")
    w("sink: serve.deploy.ledger_sink.SocketLedgerSink -> Collector (real separate-process socket sink)")
    w("")

    ok = True
    tmp = tempfile.mkdtemp(prefix="tel-capture-")
    store = PersistentPolicyStore(":memory:")
    _seed(store, _TENANT, 0, 5)

    try:
        # ---- Phase 1: fail-closed (collector down) ----------------------------------------------
        dead_port = _free_port()
        exporter = LedgerExporter(store, SocketLedgerSink(host, dead_port, timeout=2.0), tenant=_TENANT)
        raised = False
        try:
            exporter.export()
        except (LedgerShipError, OSError) as e:
            raised = True
            w(f"[phase 1] fail-closed: export() raised ({type(e).__name__}); "
              f"cursor={exporter.cursor!r} shipped={exporter.shipped}")
        p1 = raised and exporter.cursor is None and exporter.shipped == 0
        ok &= p1
        w(f"[phase 1] PASS={p1}  (collector down => nothing shipped, cursor held at None)")
        w("")

        # ---- Phase 2: at-least-once (collector up) ----------------------------------------------
        sink_file = os.path.join(tmp, "collected.jsonl")
        col = Collector(sink_file, host=host).start()
        try:
            exporter = LedgerExporter(store, SocketLedgerSink(host, col.port), tenant=_TENANT)
            shipped = exporter.export()
            written = sum(1 for _ in open(sink_file)) if os.path.exists(sink_file) else 0
            p2 = shipped == 5 and written == 5 and exporter.cursor == 5.0
            ok &= p2
            w(f"[phase 2] shipped={shipped} collector_file_lines={written} cursor={exporter.cursor!r}")
            w(f"[phase 2] PASS={p2}  (all 5 events shipped exactly once; cursor advanced)")
            w("")

            # ---- Phase 3: no-drop / no-dup across a mid-flight failure ---------------------------
            _seed(store, _TENANT, 5, 3)  # append a 3-event tail (ts 6,7,8)
        finally:
            col.stop()  # take the collector DOWN before the tail ships

        tail_raised = False
        try:
            exporter.export()
        except (LedgerShipError, OSError) as e:
            tail_raised = True
            w(f"[phase 3a] collector down mid-flight: export() raised ({type(e).__name__}); "
              f"cursor held at {exporter.cursor!r} (acked prefix, no drop)")
        p3a = tail_raised and exporter.cursor == 5.0

        # Bring the collector back ON THE SAME PORT — the exporter's sink still targets col.port, so a
        # fresh random-port collector would leave it connecting to the dead port. SO_REUSEADDR lets us
        # rebind immediately; retry briefly in case the port is momentarily in TIME_WAIT.
        col2 = _revive(sink_file, host, col.port)
        try:
            reshipped = exporter.export()
            final = exporter.export()
        finally:
            col2.stop()
        p3b = reshipped == 3 and final == 0 and exporter.cursor == 8.0
        ok &= p3a and p3b
        w(f"[phase 3b] re-shipped={reshipped} final_export={final} cursor={exporter.cursor!r}")
        w(f"[phase 3 ] PASS={p3a and p3b}  (only the 3-event tail re-shipped; no duplicate; then 0 left)")
        w("")
    except Exception as e:  # any unexpected error is a fail-closed FAIL, never a green
        ok = False
        w(f"[error] capture aborted: {type(e).__name__}: {e}")

    w(f"captured_on_target: {platform.system() == 'Linux'}  ({platform.platform()})")
    if ok:
        w("")
        w(GREEN_MARKER)
    else:
        w("")
        w("TEL CAPTURE FAILED — no green marker written (fail-closed)")
    return ok, "\n".join(log) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Capture the TEL-ledger-export-live gate on target (O2).")
    ap.add_argument("--transcript", default=DEFAULT_TRANSCRIPT,
                    help=f"where to write the transcript (default: {DEFAULT_TRANSCRIPT})")
    ap.add_argument("--host", default="127.0.0.1", help="collector bind/connect host (default loopback)")
    a = ap.parse_args(argv)

    passed, text = capture(a.host)
    out = Path(a.transcript)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"=> wrote {out}")
    if passed:
        if platform.system() != "Linux":
            print("NOTE: not running on Linux — the run passed but 'captured_on_target' is False; "
                  "capture on the Linux target for on-target evidence.", file=sys.stderr)
        print(f"next: sign it under a recorded C-5 clearance, e.g.\n"
              f"  CLEARANCE_ID=\"<recorded C-5 id>\" python3 -m serve.deploy.sign_transcript "
              f"--transcript {out} --key-file <custody-key.pem>")
        return 0
    print("FAIL-CLOSED: capture did not pass; the transcript has no green marker.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
