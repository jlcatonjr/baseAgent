"""serve/deploy/egress_gate_runner.py — transcript-capturing on-target gate runner (OP1-apply / A1).

⚠ REFERENCE; a clean local dry-run is NOT a passed on-target gate. This harness evaluates the OP1
acceptance gates — **G1** deny-by-default, **G2** only-proxy-reachable, **G3** DLP/rate/size trips via
`EgressProxy`, **G4** key-isolation — that turn the *already-built reference*
(`serve/deploy/egress_proxy.py`, `egress_reference.py::EgressGuard`, `egress-netns-wiring.sh`) into a
boundary a real Linux target enforces. It makes **no network call and touches no kernel**: it reads the
transcript a probe captured on target and renders a verdict.

The single honest rule this harness encodes: **a gate is green only with a captured on-target
transcript.** An empty or absent transcript is `not-green` — never `pass`. A probe that merely ran
clean locally (a dry-run) is not an on-target gate: its transcript is not marked captured-on-target, so
the harness refuses to call it green. In-session there is no real target, so the default runner
(`insession_gate_runner()`) wires **no** probes and reports every gate `pending — no transcript`.

This harness bounds T6; it never closes it. Even with all four gates green on target, exfiltration
*through* the one sanctioned endpoint remains permanent (`docs/specs/t6-bounding.spec.md`;
`docs/residuals-register.md` R1) — an adversary still encodes data into legitimate prompts. G4 records
key-isolation; the real address-space guarantee is OP2/W8 territory and operator-OOB.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from serve.deploy.egress_proxy import EgressProxy
from serve.egress import EgressBlocked

# Verdict vocabulary. There is deliberately no "pass" that a dry-run can reach.
GREEN = "green"
NOT_GREEN = "not-green"
PENDING = "pending"


@dataclass
class ProbeResult:
    """What a pluggable probe returns after running on target.

    `passed` — the asserted property held (raw egress denied, only the proxy reachable, the control
      tripped, no key in the guest). `transcript` — the captured on-target evidence; the empty string
      means nothing was captured. `captured_on_target` — the operator ran this against the applied netns
      on a real target (False for any local dry-run). A green verdict needs all three.
    """

    passed: bool
    transcript: str = ""
    captured_on_target: bool = False
    detail: str = ""


# A probe is any callable returning a ProbeResult. In-session none are wired (see module header).
Probe = Callable[[], ProbeResult]


@dataclass
class Gate:
    gate_id: str
    name: str
    assertion: str
    required_transcript: str
    probe: Optional[Probe] = None


@dataclass
class GateVerdict:
    gate_id: str
    name: str
    verdict: str
    reason: str
    transcript: str = ""


def _evaluate(gate: Gate) -> GateVerdict:
    """Apply the one honest rule: green iff the probe passed AND a non-empty transcript was captured
    on target. Everything else is not-green or pending — never a silent pass."""
    def v(verdict: str, reason: str, transcript: str = "") -> GateVerdict:
        return GateVerdict(gate.gate_id, gate.name, verdict, reason, transcript)

    if gate.probe is None:
        return v(PENDING, "pending — no transcript (no probe wired; in-session there is no real target)")

    try:
        result = gate.probe()
    except Exception as exc:  # a probe that blows up is not a pass
        return v(NOT_GREEN, f"probe error: {type(exc).__name__}: {exc}")

    if not result.passed:
        return v(NOT_GREEN, f"probe failed: {result.detail or 'asserted property did not hold'}",
                 result.transcript)
    if not result.transcript.strip():
        return v(NOT_GREEN,
                 "no transcript captured — a clean dry-run is NOT a passed on-target gate")
    if not result.captured_on_target:
        return v(NOT_GREEN,
                 "transcript not marked captured-on-target — a local dry-run is NOT an on-target gate",
                 result.transcript)
    return v(GREEN, result.detail or "on-target transcript captured; assertion held", result.transcript)


@dataclass
class GateRunner:
    """Holds the OP1 gates and evaluates them into verdicts. Pure orchestration — no network, no kernel."""

    gates: list[Gate] = field(default_factory=list)

    def run(self) -> list[GateVerdict]:
        return [_evaluate(g) for g in self.gates]

    def render(self) -> str:
        lines = ["OP1 egress acceptance gates — reference; a clean local dry-run is NOT a passed "
                 "on-target gate.", ""]
        for gv in self.run():
            lines.append(f"[{gv.verdict:^9}] {gv.gate_id} {gv.name}")
            lines.append(f"            {gv.reason}")
        lines.append("")
        lines.append("T6 is bounded, never closed: green gates shrink the channel; the sanctioned "
                     "endpoint stays a live bidirectional path.")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Gate definitions (assertions + required transcript artifact per gate)
# ---------------------------------------------------------------------------

def op1_gates(*, g1: Probe = None, g2: Probe = None, g3: Probe = None, g4: Probe = None) -> list[Gate]:
    """The four OP1 gates. Probes are pluggable and default to None (pending). An operator wires probes
    that capture on-target transcripts; a test wires probes that produce controlled ProbeResults."""
    return [
        Gate("G1", "deny-by-default",
             "From inside the tenant netns, a connection to any non-proxy host times out / is refused "
             "(raw egress denied).",
             "g1-deny-by-default.transcript", g1),
        Gate("G2", "only-proxy-reachable",
             "A connection to PROXY_ADDR:PROXY_PORT succeeds; every other host fails.",
             "g2-only-proxy.transcript", g2),
        Gate("G3", "proxy-controls-trip",
             "Through the proxy, DLP / rate / size trips each fire and are recorded (via EgressProxy).",
             "g3-proxy-controls.transcript", g3),
        Gate("G4", "key-isolation",
             "Guest env + memory contain no API key; only the proxy holds it. (Address-space guarantee "
             "is OP2/W8 and OOB — record, do not claim closed.)",
             "g4-key-isolation.transcript", g4),
    ]


def insession_gate_runner() -> GateRunner:
    """The honest in-session runner: no probes wired, so every gate is `pending — no transcript`.
    There is no real target here; an on-target run is operator-OOB (see egress-apply-runbook.md)."""
    return GateRunner(op1_gates())


# ---------------------------------------------------------------------------
# A reusable G3 probe: prove the DLP control TRIPS through EgressProxy.
# ---------------------------------------------------------------------------

def build_g3_dlp_probe(*, captured_on_target: bool = False,
                       allowed_endpoint: str = "https://api.example.test/v1/msg") -> Probe:
    """Build a G3 probe that exercises the DLP control on `EgressProxy` and captures a transcript of the
    trip. The planted secret is built at runtime (never a committed credential-shaped literal). Passing
    means the outbound carrying the planted secret was BLOCKED (raised `EgressBlocked`) and never
    forwarded.

    `captured_on_target=False` by default — running this locally is a dry-run, not an on-target gate, so
    the runner will refuse to call it green. An operator running the real proxy on target passes
    `captured_on_target=True` after capturing the block in the proxy's on-target logs.
    """

    def probe() -> ProbeResult:
        # runtime-built DLP fixture — matches serve/egress.default_dlp_patterns()'s AWS-key shape,
        # assembled in pieces so no secret-shaped literal is ever committed.
        planted = "AKIA" + "Z" * 16
        proxy = EgressProxy(allowed_endpoint)  # no forwarder: the reference forwards nothing
        payload = f"please summarize this config value: {planted}"
        lines = [f"$ egress-proxy handle endpoint={allowed_endpoint} (payload carries a planted secret)"]
        try:
            proxy.handle(allowed_endpoint, payload)
        except EgressBlocked as exc:
            lines.append(f"BLOCKED (fail-closed): {exc}")
            lines.append(f"proxy counters: allowed={proxy.allowed} denied={proxy.denied}")
            transcript = "\n".join(lines)
            return ProbeResult(
                passed=proxy.denied == 1 and proxy.allowed == 0,
                transcript=transcript,
                captured_on_target=captured_on_target,
                detail="DLP trip fired: planted secret blocked at the proxy, not forwarded",
            )
        # No block => the control did NOT trip => the gate must not go green.
        lines.append("NOT BLOCKED: payload was forwarded — DLP control did not trip")
        return ProbeResult(passed=False, transcript="\n".join(lines),
                           captured_on_target=captured_on_target,
                           detail="DLP control failed to trip on the planted secret")

    return probe


def main(argv: list[str] | None = None) -> int:
    """Print the honest in-session verdicts (all pending). No network, no kernel."""
    print(insession_gate_runner().render())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
