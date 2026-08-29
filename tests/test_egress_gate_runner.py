"""Acceptance gates for the OP1 on-target gate runner (serve/deploy/egress_gate_runner.py).

These prove the runner's ONE honest rule — a gate is green only with a captured on-target transcript —
and that the G3 DLP control actually trips through EgressProxy. Per the serve/ convention no
credential-shaped literal is committed: the DLP fixture is assembled at runtime inside the probe under
test. Nothing here makes a network call or touches a kernel.

The in-session default runner wires no probes, so every gate is `pending — no transcript`: a clean
local run is NOT a passed on-target gate.
"""
from serve.deploy.egress_gate_runner import (
    GREEN, NOT_GREEN, PENDING, Gate, GateRunner, ProbeResult,
    build_g3_dlp_probe, insession_gate_runner, op1_gates,
)


def _verdict(runner: GateRunner, gate_id: str):
    return {v.gate_id: v for v in runner.run()}[gate_id]


def _gate(probe):
    return Gate("GX", "under-test", "assertion", "gx.transcript", probe)


def test_green_requires_a_nonempty_captured_transcript():
    probe = lambda: ProbeResult(passed=True, transcript="on-target: raw egress denied\n$ ...",
                                captured_on_target=True)
    v = _verdict(GateRunner([_gate(probe)]), "GX")
    assert v.verdict == GREEN
    assert v.transcript.strip()


def test_empty_transcript_is_not_green():
    probe = lambda: ProbeResult(passed=True, transcript="", captured_on_target=True)
    v = _verdict(GateRunner([_gate(probe)]), "GX")
    assert v.verdict == NOT_GREEN
    assert "transcript" in v.reason.lower()


def test_absent_probe_is_pending_not_pass():
    v = _verdict(GateRunner([_gate(None)]), "GX")
    assert v.verdict == PENDING
    assert v.verdict != GREEN


def test_failed_probe_is_not_green_even_with_a_transcript():
    probe = lambda: ProbeResult(passed=False, transcript="on-target: host was reachable!",
                                captured_on_target=True, detail="raw egress was NOT denied")
    v = _verdict(GateRunner([_gate(probe)]), "GX")
    assert v.verdict == NOT_GREEN
    assert "fail" in v.reason.lower()


def test_probe_that_raises_is_not_green():
    def boom():
        raise RuntimeError("target unreachable")
    v = _verdict(GateRunner([_gate(boom)]), "GX")
    assert v.verdict == NOT_GREEN
    assert "error" in v.reason.lower()


def test_local_dryrun_transcript_is_not_an_on_target_gate():
    # passed + non-empty transcript, but NOT captured on target => still refused green.
    probe = lambda: ProbeResult(passed=True, transcript="local dry-run: control tripped",
                                captured_on_target=False)
    v = _verdict(GateRunner([_gate(probe)]), "GX")
    assert v.verdict == NOT_GREEN
    assert "on-target" in v.reason.lower()


def test_insession_runner_reports_every_gate_pending():
    verdicts = insession_gate_runner().run()
    assert {v.gate_id for v in verdicts} == {"G1", "G2", "G3", "G4"}
    assert all(v.verdict == PENDING for v in verdicts)
    assert all("no transcript" in v.reason.lower() for v in verdicts)


def test_g3_dlp_trip_detected_via_egress_proxy():
    # The DLP fixture is built at runtime inside the probe; the probe proves the planted secret is
    # BLOCKED at the proxy and never forwarded.
    result = build_g3_dlp_probe()()
    assert result.passed is True
    assert "BLOCKED" in result.transcript
    assert "denied=1" in result.transcript and "allowed=0" in result.transcript


def test_g3_probe_run_locally_is_not_green():
    # Wired as the real G3 gate but run locally (captured_on_target defaults False): the control trips,
    # yet the runner refuses green because it is a dry-run, not an on-target capture.
    runner = GateRunner(op1_gates(g3=build_g3_dlp_probe()))
    v = _verdict(runner, "G3")
    assert v.verdict == NOT_GREEN
    assert "on-target" in v.reason.lower()


def test_g3_probe_marked_on_target_goes_green():
    # Simulate the operator capturing the trip against the applied netns on a real target.
    runner = GateRunner(op1_gates(g3=build_g3_dlp_probe(captured_on_target=True)))
    v = _verdict(runner, "G3")
    assert v.verdict == GREEN
    assert "BLOCKED" in v.transcript
