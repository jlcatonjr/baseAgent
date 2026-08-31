"""serve/deploy/acceptance_battery.py — consolidated production acceptance-gate battery (OP7 / A7).

⚠ REFERENCE / DEFINITIONS, NOT A DEPLOY. **A clean local run is NOT a passed on-target battery.**

OP7 is cross-cutting: it does not define new boundaries, it *enumerates* every production acceptance
gate the individual components already define and runs them under one honest rule. Each gate names its
id, the component it belongs to, exactly what an on-target run PROVES, and the transcript artifact that
run must capture. The gates consolidated here are:

  * **Layer-C OS-sandbox escape gates** — netns egress-deny (T5), fs confinement (T1/T4), cgroup v2
    memory cap (DoS), no-new-privileges — from `serve/deploy/layerc-escape-tests.sh`
    (`serve/deploy/README.md` records a 4/4 PASS run captured on the `testLinux` VM 2026-08-29).
  * **wasmtime resource limits** — a runaway (fuel) guest trapped and a memory-bomb (StoreLimits)
    contained, host survives — from `serve/deploy/wt-limits/` (README run 2026-08-28).
  * **egress G1–G4** — deny-by-default, only-proxy-reachable, DLP/rate/size trip, key-isolation —
    from `serve/deploy/egress_gate_runner.py` (OP1).
  * **per-tenant supervisor isolation** — one sandboxed wasmtime process per tenant, each in its own
    netns + cgroup, driven by the real `SystemdWasmtimeProvisioner` — from `serve/deploy/supervisor.py`
    (OP4; the in-session `FakeProvisioner` proves the supervisor's logic, NOT isolation).
  * **telemetry ledger export** — the durable audit ledger shipped to a real sink, at-least-once,
    fail-closed — from `serve/telemetry.py` (OP5).
  * **supply-chain pin verification** — pinned runtime/toolchain/backend artifacts match their recorded
    digests against real on-disk artifacts — from `scripts/supply_chain_pins.py` (SC1).

**The one honest rule, identical to `egress_gate_runner.py`.** A gate is `green` ONLY when a probe
reports the asserted property held AND a non-empty transcript was captured on a real target. Everything
else is `not-green` (a failed probe, an empty transcript, a transcript not marked captured-on-target —
i.e. a mere local dry-run) or `pending` (no probe wired). There is deliberately no "pass" a local run
can reach. **In-session there is no real target, so the default battery (`insession_battery()`) wires no
probes and reports every on-target gate `pending — no transcript`.** ZERO gates are green in-session,
BY DESIGN — see `serve/deploy/deploy-runbook.md` for the operator-OOB flow that captures the real
transcripts under a recorded C-5 clearance.

This battery bounds nothing on its own and closes nothing. Even with every gate green on target, **T6**
(exfiltration through the one sanctioned LLM endpoint) and **host-as-TCB** stay ⛔ bounded, never closed
(`docs/residuals-register.md`; `scripts/check_no_closed_residual.py`). A green battery is evidence the
controls hold on target; it is not proof the residuals went away.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

# Verdict vocabulary. There is deliberately no "pass" that a local dry-run can reach.
GREEN = "green"
NOT_GREEN = "not-green"
PENDING = "pending"


@dataclass
class TranscriptResult:
    """What a gate probe returns after (an operator) runs it on target.

    `passed` — the asserted property held on target. `transcript` — the captured on-target evidence;
    the empty string means nothing was captured. `captured_on_target` — the operator ran this against
    a real target (False for any local dry-run). A green verdict needs all three.
    """

    passed: bool
    transcript: str = ""
    captured_on_target: bool = False
    detail: str = ""


# A probe is any callable returning a TranscriptResult. In-session none are wired (see module header).
Probe = Callable[[], TranscriptResult]


@dataclass
class BatteryGate:
    """One enumerated production gate: its id, the component it belongs to, what an on-target run
    PROVES, the transcript artifact that run must capture, and an optional pluggable probe. With no
    probe the gate is `pending`; a probe is what an operator wires to capture the on-target transcript
    (and what a test wires to produce a controlled TranscriptResult)."""

    gate_id: str
    component: str
    proves: str
    required_transcript: str
    command_ref: str
    probe: Optional[Probe] = None


@dataclass
class GateVerdict:
    gate_id: str
    component: str
    verdict: str
    reason: str
    transcript: str = ""


def _evaluate(gate: BatteryGate) -> GateVerdict:
    """Apply the one honest rule: green iff the probe passed AND a non-empty transcript was captured on
    target. Everything else is not-green or pending — never a silent pass."""

    def v(verdict: str, reason: str, transcript: str = "") -> GateVerdict:
        return GateVerdict(gate.gate_id, gate.component, verdict, reason, transcript)

    if gate.probe is None:
        return v(PENDING, "pending — no transcript (no probe wired; in-session there is no real target)")

    try:
        result = gate.probe()
    except Exception as exc:  # a probe that blows up is not a pass
        return v(NOT_GREEN, f"probe error: {type(exc).__name__}: {exc}")

    if not result.passed:
        return v(NOT_GREEN, f"gate failed: {result.detail or 'asserted property did not hold on target'}",
                 result.transcript)
    if not result.transcript.strip():
        return v(NOT_GREEN,
                 "no transcript captured — a clean local run is NOT a passed on-target battery",
                 result.transcript)
    if not result.captured_on_target:
        return v(NOT_GREEN,
                 "transcript not marked captured-on-target — a local dry-run is NOT an on-target gate",
                 result.transcript)
    return v(GREEN, result.detail or "on-target transcript captured; assertion held", result.transcript)


# ---------------------------------------------------------------------------
# Gate enumeration — every production gate, keyed to its required transcript.
# ---------------------------------------------------------------------------

#: The stable, canonical set of production gate ids this battery enumerates. The test asserts the
#: battery covers exactly these; the runbook captures one transcript per id.
EXPECTED_GATE_IDS: tuple[str, ...] = (
    # Layer-C OS-sandbox escape gates (layerc-escape-tests.sh)
    "LC-T5-netns-deny",
    "LC-T1T4-fs-confinement",
    "LC-DoS-cgroup-memcap",
    "LC-no-new-privs",
    # wasmtime resource limits (wt-limits/)
    "WT-fuel-runaway-trapped",
    "WT-memory-bomb-contained",
    # egress G1–G4 (egress_gate_runner.py / OP1)
    "EG-G1-deny-by-default",
    "EG-G2-only-proxy-reachable",
    "EG-G3-proxy-controls-trip",
    "EG-G4-key-isolation",
    # per-tenant supervisor isolation (supervisor.py / OP4)
    "SV-per-tenant-isolation",
    # telemetry ledger export (telemetry.py / OP5)
    "TEL-ledger-export-live",
    # supply-chain pin verification (supply_chain_pins.py / SC1)
    "SC-verify-pins",
)


def battery_gates(probes: Optional[dict[str, Probe]] = None) -> list[BatteryGate]:
    """The full enumerated battery. `probes` maps gate_id -> Probe; any id not supplied is left with
    no probe (pending). An operator wires probes that capture on-target transcripts; a test wires
    probes that produce controlled TranscriptResults. In-session `probes` is None → every gate pending.
    """
    p = probes or {}

    def g(gate_id: str, component: str, proves: str, transcript: str, command_ref: str) -> BatteryGate:
        return BatteryGate(gate_id, component, proves, transcript, command_ref, p.get(gate_id))

    gates = [
        # -- Layer-C OS-sandbox escape gates ---------------------------------------------------
        g("LC-T5-netns-deny", "Layer-C",
          "From a tenant network namespace with no external interface, outbound egress is denied by "
          "default (T5 open-egress closed by the netns).",
          "lc-t5-netns-deny.transcript", "serve/deploy/layerc-escape-tests.sh [1]"),
        g("LC-T1T4-fs-confinement", "Layer-C",
          "Under a bwrap read-only root, a write outside the scratch tmpfs is denied (T1/T4 fs escape / "
          "sibling read closed).",
          "lc-t1t4-fs-confinement.transcript", "serve/deploy/layerc-escape-tests.sh [2]"),
        g("LC-DoS-cgroup-memcap", "Layer-C",
          "A memory-bomb guest is OOM-killed under a cgroup v2 MemoryMax cap (DoS closed at the OS "
          "tier; SIGKILL / rc=137).",
          "lc-dos-cgroup-memcap.transcript", "serve/deploy/layerc-escape-tests.sh [3]"),
        g("LC-no-new-privs", "Layer-C",
          "The bwrap sandbox sets NoNewPrivs=1 — no privilege escalation inside the sandbox.",
          "lc-no-new-privs.transcript", "serve/deploy/layerc-escape-tests.sh [4]"),
        # -- wasmtime resource limits ----------------------------------------------------------
        g("WT-fuel-runaway-trapped", "wasmtime-limits",
          "A runaway (infinite-loop) guest is trapped by wasmtime fuel exhaustion; the host process "
          "survives (confines resources, not just authority).",
          "wt-fuel-runaway.transcript", "serve/deploy/wt-limits/ (cargo run --release)"),
        g("WT-memory-bomb-contained", "wasmtime-limits",
          "A memory-bomb guest is contained by wasmtime StoreLimits (grow denied → trap); the host "
          "process survives.",
          "wt-memory-bomb.transcript", "serve/deploy/wt-limits/ (cargo run --release)"),
        # -- egress G1–G4 (OP1) ----------------------------------------------------------------
        g("EG-G1-deny-by-default", "egress/OP1",
          "From inside the tenant netns, a connection to any non-proxy host is refused / times out "
          "(raw egress denied).",
          "eg-g1-deny-by-default.transcript", "serve/deploy/egress_gate_runner.py G1"),
        g("EG-G2-only-proxy-reachable", "egress/OP1",
          "A connection to the egress proxy address succeeds; every other host fails.",
          "eg-g2-only-proxy.transcript", "serve/deploy/egress_gate_runner.py G2"),
        g("EG-G3-proxy-controls-trip", "egress/OP1",
          "Through the proxy, DLP / rate / size controls each fire and are recorded (via EgressProxy).",
          "eg-g3-proxy-controls.transcript", "serve/deploy/egress_gate_runner.py G3"),
        g("EG-G4-key-isolation", "egress/OP1",
          "The guest env + memory contain no API key; only the proxy holds it. (The address-space "
          "guarantee is OP2/W8 and OOB — record, do not claim closed.)",
          "eg-g4-key-isolation.transcript", "serve/deploy/egress_gate_runner.py G4"),
        # -- per-tenant supervisor isolation (OP4) ---------------------------------------------
        g("SV-per-tenant-isolation", "supervisor/OP4",
          "The real SystemdWasmtimeProvisioner stands up one sandboxed wasmtime process per tenant, "
          "each in its own netns + cgroup; two tenants cannot reach each other's process or memory. "
          "(In-session the FakeProvisioner proves the supervisor's LOGIC only, never isolation.)",
          "sv-per-tenant-isolation.transcript", "serve/deploy/supervisor.py (SystemdWasmtimeProvisioner, OOB)"),
        # -- telemetry ledger export (OP5) -----------------------------------------------------
        g("TEL-ledger-export-live", "telemetry/OP5",
          "The durable audit ledger is shipped to a real sink at-least-once and fail-closed: the "
          "cursor advances only over acknowledged events; an unacked tail re-ships, never drops.",
          "tel-ledger-export-live.transcript", "serve/telemetry.py::LedgerExporter (real LedgerSink, OOB)"),
        # -- supply-chain pin verification (SC1) -----------------------------------------------
        g("SC-verify-pins", "supply-chain/SC1",
          "verify_pins over the real on-disk runtime/toolchain/backend artifacts: every pinned digest "
          "matches and no unpinned-but-present dependency exists (fail-closed). (Detects a changed "
          "pinned artifact; it is NOT provenance/attestation — that is operator-OOB.)",
          "sc-verify-pins.transcript", "scripts/supply_chain_pins.py::verify_pins"),
    ]
    return gates


@dataclass
class AcceptanceBattery:
    """Holds the enumerated gates and evaluates them into verdicts under the one honest rule. Pure
    orchestration — it makes no network call, touches no kernel, and stands nothing up."""

    gates: list[BatteryGate]

    def run(self) -> list[GateVerdict]:
        return [_evaluate(g) for g in self.gates]

    def gate_ids(self) -> tuple[str, ...]:
        return tuple(g.gate_id for g in self.gates)

    def statuses(self) -> dict[str, str]:
        return {v.gate_id: v.verdict for v in self.run()}

    def all_pending(self) -> bool:
        return all(v.verdict == PENDING for v in self.run())

    def green_count(self) -> int:
        return sum(1 for v in self.run() if v.verdict == GREEN)

    def render(self) -> str:
        lines = [
            "Production acceptance-gate battery (OP7 / A7) — reference/definitions, NOT a deploy.",
            "A clean local run is NOT a passed on-target battery.",
            "",
        ]
        for gv in self.run():
            lines.append(f"[{gv.verdict:^9}] {gv.gate_id}  ({gv.component})")
            lines.append(f"            {gv.reason}")
        greens = self.green_count()
        lines.append("")
        lines.append(f"green: {greens}/{len(self.gates)}  (in-session: 0 by design — no real target)")
        lines.append("T6 and host-as-TCB stay bounded, never closed: a green battery is evidence the "
                     "controls hold on target, not proof the residuals went away.")
        return "\n".join(lines)


def insession_battery() -> AcceptanceBattery:
    """The honest in-session battery: no probes wired, so every on-target gate is `pending — no
    transcript`. There is no real target here; capturing the real transcripts is operator-OOB (see
    `serve/deploy/deploy-runbook.md`). ZERO gates are green in-session, BY DESIGN."""
    return AcceptanceBattery(battery_gates())


#: Where captured on-target transcripts are recorded.
TRANSCRIPT_DIR = "serve/deploy/transcripts"

#: Committed Ed25519 PUBLIC key that verifies signed transcripts (P1.1). The matching PRIVATE key is
#: operator-custody / OOB (never in the repo or CI). Absent until the operator commits their key — while
#: absent, `signed_recorded_probes` verifies nothing and yields ZERO green (honest: unsigned = untrusted).
PUBLIC_KEY_PATH = "serve/deploy/keys/transcript-signing.ed25519.pub"

#: On-target transcripts captured on the testLinux VM 2026-08-29, each as
#: (transcript filename, the runner's green marker, the gate ids it proves). G4 (egress key-isolation)
#: is intentionally excluded — it is record-only (W8 address-space exclusion is operator-OOB).
_RECORDED_ONTARGET = (
    ("2026-08-29-egress-ontarget.txt", "ON-TARGET EGRESS GATES GREEN",
     ("EG-G1-deny-by-default", "EG-G2-only-proxy-reachable", "EG-G3-proxy-controls-trip"),
     "on-target (rootless netns, testLinux) egress gate captured green"),
    ("2026-08-29-layerc-ontarget.txt", "ON-TARGET LAYERC GATES GREEN",
     ("LC-T5-netns-deny", "LC-T1T4-fs-confinement", "LC-DoS-cgroup-memcap", "LC-no-new-privs"),
     "on-target (testLinux) Layer-C confinement gate captured green"),
    ("2026-08-29-wt-fuel-ontarget.txt", "ON-TARGET WT-FUEL GATE GREEN",
     ("WT-fuel-runaway-trapped",),
     "on-target (testLinux, wasmtime 48.0.1) runaway trapped by fuel exhaustion"),
    ("2026-08-29-wt-memory-ontarget.txt", "memory:bomb-contained = true",
     ("WT-memory-bomb-contained",),
     "on-target (testLinux, wasmtime 48.0.1) memory-bomb contained by StoreLimits (grow denied -> trap)"),
    ("2026-08-29-sv-ontarget.txt", "ON-TARGET SV PER-TENANT ISOLATION GREEN",
     ("SV-per-tenant-isolation",),
     "on-target (testLinux) two wasmtime tenants in distinct netns+cgroup, cannot reach each other"),
    ("2026-08-29-sc-ontarget.txt", "ON-TARGET SC VERIFY-PINS GREEN",
     ("SC-verify-pins",),
     "on-target (testLinux) verify_pins matched real wasmtime+rustc digests; wrong pin rejected fail-closed"),
    # TEL wiring is inert until a real capture lands: no transcript file => no probe (fail-closed). The
    # transcript is produced on target by serve/deploy/vm-ontarget-tel.sh (serve.deploy.tel_capture),
    # which drives LedgerExporter against a real out-of-process socket sink and emits this marker only on
    # a full fail-closed + at-least-once + no-dup pass.
    ("2026-08-31-tel-ontarget.txt", "ON-TARGET TEL LEDGER-EXPORT LIVE GREEN",
     ("TEL-ledger-export-live",),
     "on-target LedgerExporter shipped to a real separate-process socket sink; fail-closed (collector "
     "down => no advance), at-least-once, and cursor-based no-duplicate re-ship all verified"),
)


def _probes_from_recorded(recorded, transcript_dir: str) -> dict:
    """Build green probes from a recorded-transcript table (`(fname, marker, gate_ids, detail)` rows).
    A missing file or a transcript without its green marker contributes NO probe — this never fabricates
    a pass. Shared by `recorded_probes` (testLinux) and `lima_recorded_probes` (Lima)."""
    from pathlib import Path
    probes: dict = {}
    for fname, marker, gate_ids, detail in recorded:
        p = Path(transcript_dir) / fname
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        if marker not in text:
            continue
        def _probe(_t=text, _d=detail):
            return TranscriptResult(passed=True, transcript=_t, captured_on_target=True, detail=_d)
        for gid in gate_ids:
            probes[gid] = _probe
    return probes


def recorded_probes(transcript_dir: str = TRANSCRIPT_DIR) -> dict:
    """⚠ UNSIGNED path — dev/demo only. Wires green from transcript presence + a substring marker; the
    marker is **forgeable** (anyone who can edit the repo can add it). It never *fabricates* a pass, but
    it does not prove authenticity. **Production green requires `signed_recorded_probes` (P1.1) —
    Ed25519-verified transcripts.** Egress G4 excluded (record-only)."""
    return _probes_from_recorded(_RECORDED_ONTARGET, transcript_dir)


def battery_with_recorded_transcripts(transcript_dir: str = TRANSCRIPT_DIR) -> AcceptanceBattery:
    """The battery with whatever on-target transcripts have actually been captured wired in as green
    probes. Today (testLinux, 2026-08-29) that is **11 gates**: egress G1–G3, the four Layer-C gates,
    both wasmtime resource-limit gates (WT-fuel, WT-memory), per-tenant SV, and supply-chain SC. Only
    **G4** (key-isolation — record-only, W8 address-space is OOB) and **TEL** (no transcript yet) stay
    `pending`. This is NOT a claim that the operational plane is deployed — only that these specific
    gates hold on a real Linux kernel; T6 and host-as-TCB stay bounded, never closed."""
    return AcceptanceBattery(battery_gates(recorded_probes(transcript_dir)))


def signed_recorded_probes(public_key_path: str = PUBLIC_KEY_PATH, transcript_dir: str = TRANSCRIPT_DIR,
                           *, recorded=_RECORDED_ONTARGET, expected_clearance_id: str | None = None) -> dict:
    """P1.1 — the TRUSTWORTHY path. Wires a green probe for a gate ONLY when its on-target transcript
    carries a **valid Ed25519 signature** (a `<name>.sig.json` sidecar) verified against the committed
    public key — and, secondarily, still contains its green marker. A missing public key, a missing or
    invalid sidecar, an altered transcript, or a clearance mismatch contributes **no probe** (fail-closed;
    unsigned = untrusted). Unlike `recorded_probes`, a forged marker alone can NOT produce a green."""
    from pathlib import Path
    from serve.deploy.transcript_signing import load_public_key, verify_transcript_file
    if not Path(public_key_path).exists():
        return {}  # no committed public key yet → verify nothing → zero green (honest)
    pub = load_public_key(public_key_path)
    probes: dict = {}
    for fname, marker, gate_ids, detail in recorded:
        tp = Path(transcript_dir) / fname
        if not verify_transcript_file(tp, pub, expected_clearance_id=expected_clearance_id):
            continue
        if marker not in tp.read_text(encoding="utf-8"):  # secondary sanity check
            continue
        def _probe(_t=tp.read_text(encoding="utf-8"), _d=detail):
            return TranscriptResult(passed=True, transcript=_t, captured_on_target=True, detail=_d)
        for gid in gate_ids:
            probes[gid] = _probe
    return probes


def battery_with_signed_transcripts(public_key_path: str = PUBLIC_KEY_PATH,
                                    transcript_dir: str = TRANSCRIPT_DIR, *,
                                    expected_clearance_id: str | None = None) -> AcceptanceBattery:
    """The battery wired ONLY from Ed25519-verified transcripts (P1.1). With the committed public key and
    the signed on-target transcripts present, this yields **11/13 green, clearance-bound** (the 11
    captured gates); **G4** (record-only) and **TEL** (until its on-target capture is signed) stay
    not-green. Pass `expected_clearance_id` to require each sidecar be bound to a specific recorded C-5
    clearance (a wrong id → 0 green). A missing key / missing / unsigned / altered / mismatched transcript
    contributes no probe (fail-closed)."""
    return AcceptanceBattery(battery_gates(
        signed_recorded_probes(public_key_path, transcript_dir, expected_clearance_id=expected_clearance_id)))


def main(argv: list[str] | None = None) -> int:
    """Print the honest in-session verdicts (all pending). No network, no kernel, nothing stood up."""
    print(insession_battery().render())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# Lima VM on-target transcripts captured 2026-08-29
_LIMA_RECORDED = (
    ("2026-08-29-lima-layerc-ontarget.txt", "ON-TARGET LAYERC GATES GREEN",
     ("LC-T5-netns-deny", "LC-T1T4-fs-confinement", "LC-DoS-cgroup-memcap", "LC-no-new-privs"),
     "on-target (Lima VM, Ubuntu 25.10, kernel 6.17) Layer-C confinement gates captured green"),
    ("2026-08-29-lima-egress-ontarget.txt", "ON-TARGET EGRESS GATES GREEN",
     ("EG-G1-deny-by-default", "EG-G2-only-proxy-reachable", "EG-G3-proxy-controls-trip"),
     "on-target (Lima VM, nftables 1.1.5) egress gates captured green"),
    ("2026-08-29-lima-wt-ontarget.txt", "ON-TARGET WT-FUEL GATE GREEN",
     ("WT-fuel-runaway-trapped", "WT-memory-bomb-contained"),
     "on-target (Lima VM, wasmtime 48.0.1) fuel exhaustion traps runaway; StoreLimits contains memory-bomb"),
    ("2026-08-29-lima-sv-ontarget.txt", "ON-TARGET SV PER-TENANT ISOLATION GREEN",
     ("SV-per-tenant-isolation",),
     "on-target (Lima VM) two wasmtime tenants in distinct netns+cgroup, cannot reach each other"),
    ("2026-08-29-lima-sc-ontarget.txt", "ON-TARGET SC VERIFY-PINS GREEN",
     ("SC-verify-pins",),
     "on-target (Lima VM) verify_pins matched real goose+recipes digests"),
)


def lima_recorded_probes(transcript_dir: str = TRANSCRIPT_DIR) -> dict:
    """Green probes for gates whose on-target transcript was captured on the Lima VM."""
    return _probes_from_recorded(_LIMA_RECORDED, transcript_dir)


def battery_with_lima_transcripts(transcript_dir: str = TRANSCRIPT_DIR) -> AcceptanceBattery:
    """Battery with Lima VM on-target transcripts wired in as green probes."""
    return AcceptanceBattery(battery_gates(lima_recorded_probes(transcript_dir)))
