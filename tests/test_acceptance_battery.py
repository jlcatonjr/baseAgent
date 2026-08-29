"""Acceptance gates for the consolidated OP7 battery (serve/deploy/acceptance_battery.py).

These prove the battery's ONE honest rule — a gate is green ONLY with a non-empty transcript captured
on target — and that in-session, with no real target, EVERY gate is `pending` (zero green, by design).
Nothing here makes a network call, touches a kernel, or stands anything up. Per the serve/ convention
no credential-shaped literal is committed: transcript fixtures are ordinary strings built at runtime.

T6 and host-as-TCB remain bounded, never closed — nothing in this battery changes that.
"""
from serve.deploy.acceptance_battery import (
    GREEN, NOT_GREEN, PENDING,
    AcceptanceBattery, BatteryGate, TranscriptResult,
    EXPECTED_GATE_IDS, battery_gates, insession_battery,
)


def _verdict(battery: AcceptanceBattery, gate_id: str):
    return {v.gate_id: v for v in battery.run()}[gate_id]


def _gate(probe):
    return BatteryGate("GX", "test", "asserts something", "gx.transcript", "ref", probe)


# ---------------------------------------------------------------------------
# Enumeration: the battery covers exactly the expected production gate ids.
# ---------------------------------------------------------------------------
def test_battery_enumerates_expected_gate_ids():
    battery = insession_battery()
    assert battery.gate_ids() == EXPECTED_GATE_IDS


def test_expected_gate_ids_are_unique():
    assert len(EXPECTED_GATE_IDS) == len(set(EXPECTED_GATE_IDS))


def test_every_gate_names_a_required_transcript():
    for gate in battery_gates():
        assert gate.required_transcript.strip(), f"{gate.gate_id} has no required transcript"
        assert gate.component.strip()
        assert gate.proves.strip()


def test_expected_categories_are_all_represented():
    # Layer-C, wasmtime limits, egress G1-G4, supervisor, telemetry, supply-chain all present.
    ids = set(EXPECTED_GATE_IDS)
    assert any(i.startswith("LC-") for i in ids)       # Layer-C escape gates
    assert any(i.startswith("WT-") for i in ids)       # wasmtime resource limits
    assert {"EG-G1-deny-by-default", "EG-G2-only-proxy-reachable",
            "EG-G3-proxy-controls-trip", "EG-G4-key-isolation"} <= ids  # egress G1-G4
    assert "SV-per-tenant-isolation" in ids            # per-tenant supervisor
    assert "TEL-ledger-export-live" in ids             # telemetry export
    assert "SC-verify-pins" in ids                     # supply-chain pins


# ---------------------------------------------------------------------------
# The one honest rule: green needs a non-empty transcript captured on target.
# ---------------------------------------------------------------------------
def test_green_requires_a_nonempty_captured_transcript():
    probe = lambda: TranscriptResult(passed=True, captured_on_target=True,
                                     transcript="on-target: 4 pass, 0 fail\n$ ...")
    v = _verdict(AcceptanceBattery([_gate(probe)]), "GX")
    assert v.verdict == GREEN
    assert v.transcript.strip()


def test_empty_transcript_is_not_green():
    probe = lambda: TranscriptResult(passed=True, captured_on_target=True, transcript="")
    v = _verdict(AcceptanceBattery([_gate(probe)]), "GX")
    assert v.verdict == NOT_GREEN
    assert "transcript" in v.reason.lower()


def test_whitespace_only_transcript_is_not_green():
    probe = lambda: TranscriptResult(passed=True, captured_on_target=True, transcript="   \n  ")
    v = _verdict(AcceptanceBattery([_gate(probe)]), "GX")
    assert v.verdict == NOT_GREEN


def test_absent_probe_is_pending_not_green():
    v = _verdict(AcceptanceBattery([_gate(None)]), "GX")
    assert v.verdict == PENDING
    assert v.verdict != GREEN


def test_local_dry_run_transcript_is_not_green():
    # A transcript that ran clean locally (not marked captured_on_target) must NOT go green.
    probe = lambda: TranscriptResult(passed=True, captured_on_target=False,
                                     transcript="local dry-run: looks fine")
    v = _verdict(AcceptanceBattery([_gate(probe)]), "GX")
    assert v.verdict == NOT_GREEN
    assert "dry-run" in v.reason.lower() or "on-target" in v.reason.lower()


def test_failed_gate_is_not_green_even_with_a_transcript():
    probe = lambda: TranscriptResult(passed=False, captured_on_target=True,
                                     transcript="on-target: host was reachable!",
                                     detail="raw egress was NOT denied")
    v = _verdict(AcceptanceBattery([_gate(probe)]), "GX")
    assert v.verdict == NOT_GREEN
    assert v.verdict != GREEN


def test_probe_that_raises_is_not_green():
    def boom() -> TranscriptResult:
        raise RuntimeError("probe blew up")
    v = _verdict(AcceptanceBattery([_gate(boom)]), "GX")
    assert v.verdict == NOT_GREEN


# ---------------------------------------------------------------------------
# In-session: zero green, everything pending — by design.
# ---------------------------------------------------------------------------
def test_insession_battery_is_all_pending():
    battery = insession_battery()
    statuses = battery.statuses()
    assert set(statuses.values()) == {PENDING}
    assert battery.all_pending()


def test_insession_battery_has_zero_green():
    assert insession_battery().green_count() == 0


def test_a_single_wired_gate_still_leaves_the_rest_pending():
    # Wiring one passing on-target probe greens exactly that gate; the others stay pending.
    probe = lambda: TranscriptResult(passed=True, captured_on_target=True,
                                     transcript="on-target evidence")
    battery = AcceptanceBattery(battery_gates(probes={"SC-verify-pins": probe}))
    statuses = battery.statuses()
    assert statuses["SC-verify-pins"] == GREEN
    others = {k: v for k, v in statuses.items() if k != "SC-verify-pins"}
    assert set(others.values()) == {PENDING}


# ---------------------------------------------------------------------------
# Render output carries the honesty header and reports 0 green in-session.
# ---------------------------------------------------------------------------
def test_render_states_zero_green_in_session():
    out = insession_battery().render()
    assert "NOT a passed on-target battery" in out
    assert "green: 0/" in out
    assert "bounded, never closed" in out


# -- on-target recorded transcripts (2026-08-29 testLinux egress + Layer-C runs) --------------------
def test_recorded_ontarget_transcripts_make_egress_and_layerc_gates_green():
    """The captured testLinux transcripts flip the 3 egress gates AND the 4 Layer-C gates to green;
    egress G4 (record-only) and every un-captured gate stay non-green. Proves the battery records real
    on-target evidence without fabricating a pass."""
    from serve.deploy.acceptance_battery import battery_with_recorded_transcripts
    battery = battery_with_recorded_transcripts()
    verdicts = {v.gate_id: v for v in battery.run()}
    green_ids = ("EG-G1-deny-by-default", "EG-G2-only-proxy-reachable", "EG-G3-proxy-controls-trip",
                 "LC-T5-netns-deny", "LC-T1T4-fs-confinement", "LC-DoS-cgroup-memcap", "LC-no-new-privs",
                 "WT-fuel-runaway-trapped", "WT-memory-bomb-contained", "SV-per-tenant-isolation")
    for gid in green_ids:
        assert verdicts[gid].verdict == "green", (gid, verdicts[gid].verdict)
        assert verdicts[gid].transcript.strip()                      # green carries its transcript
    assert battery.green_count() == 10                               # exactly the captured gates
    assert verdicts["EG-G4-key-isolation"].verdict != "green"        # W8 address-space exclusion is OOB
    assert verdicts["TEL-ledger-export-live"].verdict != "green"     # needs a real sink → pending
    assert verdicts["SC-verify-pins"].verdict != "green"             # needs real pinned artifacts → pending


def test_missing_transcript_yields_no_green_egress_gates(tmp_path):
    """No fabrication: point at an empty dir and the egress gates fall back to pending, not green."""
    from serve.deploy.acceptance_battery import battery_with_recorded_transcripts
    verdicts = {v.gate_id: v for v in battery_with_recorded_transcripts(str(tmp_path)).run()}
    assert verdicts["EG-G1-deny-by-default"].verdict != "green"
