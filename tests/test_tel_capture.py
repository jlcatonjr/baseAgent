"""O2/TEL capture driver (serve/deploy/tel_capture.py).

The end-to-end capture uses the real TCP `Collector`, so it skips where loopback is blocked (it runs on
the VM / CI). One socket-free test locks the green marker to the acceptance-battery's recorded TEL row so
a captured transcript is actually the thing the battery looks for.
"""
import socket

import pytest

from serve.deploy.tel_capture import GREEN_MARKER, DEFAULT_TRANSCRIPT, capture, main


def _loopback_ok() -> bool:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.listen(1)
        c = socket.create_connection(("127.0.0.1", port), timeout=1); c.close(); s.close()
        return True
    except OSError:
        return False


def test_green_marker_matches_battery_recorded_row():
    """The marker the driver writes MUST be the marker the signed battery greens on — otherwise a passing
    capture would never flip the TEL gate."""
    from serve.deploy.acceptance_battery import _RECORDED_ONTARGET
    tel = [row for row in _RECORDED_ONTARGET if "TEL-ledger-export-live" in row[2]]
    assert len(tel) == 1, "exactly one TEL row expected in the recorded table"
    fname, marker, gate_ids, _detail = tel[0]
    assert marker == GREEN_MARKER
    assert fname in DEFAULT_TRANSCRIPT


@pytest.mark.skipif(not _loopback_ok(), reason="loopback TCP unavailable in this sandbox (runs on VM/CI)")
def test_capture_passes_and_emits_marker():
    passed, text = capture()
    assert passed is True
    assert GREEN_MARKER in text
    assert "[phase 1] PASS=True" in text
    assert "[phase 2] PASS=True" in text
    assert "[phase 3 ] PASS=True" in text


@pytest.mark.skipif(not _loopback_ok(), reason="loopback TCP unavailable in this sandbox (runs on VM/CI)")
def test_main_writes_transcript_with_marker(tmp_path):
    out = tmp_path / "tel.txt"
    rc = main(["--transcript", str(out)])
    assert rc == 0
    assert GREEN_MARKER in out.read_text()
