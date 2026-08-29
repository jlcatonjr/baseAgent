"""Guard (b) gates (GV1): the hardened wrapper converts a crashing gate into ask (never allow), and
passes a clean decision through unchanged."""
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from constitutional_gate_hardened import emit, guarded_main  # noqa: E402


def _decision(out: io.StringIO) -> str:
    return json.loads(out.getvalue())["hookSpecificOutput"]["permissionDecision"]


def test_crash_fails_closed_to_ask_never_allow():
    out = io.StringIO()

    def boom(_event):
        raise RuntimeError("forced agentteams.scan import error")

    rc = guarded_main(boom, {}, out=out)
    assert rc == 0
    assert _decision(out) == "ask"          # crash -> ask, the fail-closed floor
    assert _decision(out) != "allow"        # and never allow


def test_clean_decision_passes_through():
    out = io.StringIO()

    def ok(_event):
        emit("allow", "clean content", out=out)
        return 0

    rc = guarded_main(ok, {}, out=out)
    assert rc == 0
    assert _decision(out) == "allow"         # the wrapper does not interfere on the normal path
