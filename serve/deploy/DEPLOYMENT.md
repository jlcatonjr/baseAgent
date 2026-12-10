# baseAgent — operator deployment guide (the ordered playbook)

> **What this is.** The single, ordered operator playbook for standing up baseAgent as a production
> service, tying together every phase's reference, runbook, acceptance gate, and `@security` clearance.
> **What this is NOT.** A claim that anything is deployed. Everything under `serve/` is *reference logic
> + tested contracts*; this guide is the map from those references to the real, **operator-OOB** build.
> Nothing here is run by the repo. Two limits are ⛔ **permanent** and are *monitored, never finished*:
> **T6** (exfiltration through the one sanctioned model endpoint — bounded, never closed) and
> **host-as-TCB** (the trusted host is the irreducible trust root). See
> [`../../docs/residuals-register.md`](../../docs/residuals-register.md).

The tier evidence already captured on real targets (2026-08-28, see [`README.md`](README.md)) — Layer-C
OS sandbox 4/4 on Linux, wasmtime resource limits, the component under wasmtime with mediation, and the
end-to-end composition — is the foundation this build-out sits on. **Recorded in the acceptance battery
so far: 11/13 gates green** with captured on-target transcripts ([`transcripts/`](transcripts/), testLinux
VM 2026-08-29) — the four Layer-C gates, the three egress gates (G1 deny-by-default, G2
proxy-as-sole-egress, G3 controls), both wasmtime resource-limit gates (**WT-fuel** runaway-trap +
**WT-memory** bomb-contained via real StoreLimits, wasmtime 48.0.1), **SV per-tenant isolation** (two
wasmtime tenants in distinct netns+cgroups), and **SC verify-pins** (over the real on-disk wasmtime+rustc
digests, fail-closed). The remaining **two are not capability gaps**: **TEL** telemetry-export-live needs a
real OTel/SIEM sink (the exporter is built + tested, OS-agnostic), and **EG-G4** key-isolation is the
⛔ **W8 address-space exclusion (operator-OOB)**. T6 and host-as-TCB stay ⛔ permanent. Every core security
tier — OS sandbox, egress, runtime CPU+memory limits, per-tenant isolation, and supply-chain integrity —
is now proven on a real Linux kernel; **11/13 is the honest maximum on this VM.** The in-session **composition smoke
test** ([`../../tests/test_composition_e2e.py`](../../tests/test_composition_e2e.py)) shows the reference
modules' contracts line up (gateway → tenant host → broker → backend adapter); the real components below
replace each fake with operator infrastructure.

## Pre-flight — what the operator must provide (all OOB)

| Need | For | Note |
|---|---|---|
| A real Linux host with **root** | Layer-C sandbox, netns/nftables, cgroup v2 | the TCB — R2 applies |
| **wasmtime** + the built components | the runtime boundary (Layer B) | per-tenant instances (OP4) |
| A **secrets manager** (Vault / systemd-creds) | backend credentials (OP2) | never a secret in an agent shell |
| An **OpenTelemetry collector** + SIEM sink | telemetry/audit + alerting (OP5/RB2) | the residual monitors ride on it |
| An **identity provider** (OIDC/JWT) + network server/TLS | the request gateway (OP3) | authN/Z at the edge |
| A **real model / Goose endpoint** + its credential | the backend (OP6) | reaches the guest only via mediation |
| **Decision-signing keys** in Keychain | signed `@security` clearances (GV1) | per-command injection, never exported |
| A **toolchain build host** (NOT the compose VM) | the in-wasm SES deny-probe (RB1) | verdict may PASS or FAIL |

## The ordered sequence (critical path)

Each step names its reference, its runbook, the **C-5 clearance** it needs (PROVISIONAL/unsigned until
GV1 lands — see step 0), and the **acceptance gate** that proves it on-target. **A gate is "green" only
with a captured on-target transcript** — run [`acceptance_battery.py`](acceptance_battery.py) and record
one transcript per gate ([`deploy-runbook.md`](deploy-runbook.md)); a clean local dry-run is *not* a pass.

**0. GV1 — turn on signed clearances (trust foundation).** Activate decision-signing: put the signing
key in Keychain, author the operator's signed authorizing rows, and apply the fail-closed guard
conversions (references: [`../../scripts/enforce_signing_guard.py`](../../scripts/enforce_signing_guard.py),
[`../../scripts/constitutional_gate_hardened.py`](../../scripts/constitutional_gate_hardened.py); the
`.claude/hooks/` swap needs a session restart). Until this lands, **every** clearance below is
PROVISIONAL/operator-confirmed. Bootstrapping note: GV1's own activation clearance is necessarily
unsigned — accept it explicitly.

**1. OP4 — per-tenant orchestration (the linchpin).** Build the real `SystemdWasmtimeProvisioner`
implementing the `InstanceProvisioner` seam ([`supervisor.py`](supervisor.py)): one sandboxed wasmtime
process per tenant + per-tenant netns + cgroup, generalizing the [`linux-e2e/`](linux-e2e/) recipe to N.
This is what makes OP1/OP2 *actually enforce*. Gate: per-tenant isolation escape tests
([`layerc-escape-tests.sh`](layerc-escape-tests.sh)) pass per tenant, on-target.

**2. OP1 + OP2 — attach the P1 security controls (parallel).**
- **OP1 egress:** apply the wiring — [`egress-netns-wiring.sh --apply`](egress-netns-wiring.sh) as root —
  so the proxy is the *sole* egress, then run the gate runner ([`egress_gate_runner.py`](egress_gate_runner.py),
  G1–G4) capturing transcripts ([`egress-apply-runbook.md`](egress-apply-runbook.md)). **Bounds T6,
  never closes it.** Clearance: C-5 before apply.
- **OP2 secrets:** back the broker with a real provider (swap the reference
  [`../secrets_providers.py`](../secrets_providers.py) `VaultSecretProvider`/`SystemdCredsProvider` onto a
  real Vault/systemd-creds). Address-space exclusion of the secret (W8) is delivered by OP4's per-tenant
  WASM, not the broker. Clearance: C-5 before real-credential go-live.

**3. OP5 — telemetry + audit export.** Deploy a real OTel collector + SIEM sink; wire the reference
exporter ([`../telemetry.py`](../telemetry.py)) to ship the durable ledger; persist the export cursor
beside the sink checkpoint. Load the `AlertRule` definitions.

**4. OP3 — request gateway.** Stand up the network server + identity provider behind the reference
`RequestGateway` ([`../gateway.py`](../gateway.py)); it routes (authN/Z + per-tenant quota) — **routing,
not isolation** (isolation is OP4). Distributed quotas replace the per-process limiter.

**5. RB2 — live alerting.** Bind the reference `AlertBinder` ([`alert_binding.py`](alert_binding.py)) onto
the deployed OP5 collector so DLP/rate/injection/anomaly events fire. Absence of alerts is *not* proof of
no exfiltration — only that the bound stayed within its detection envelope.

**6. OP6 — the real backend.** Wire a real model/Goose behind the `ModelBackend` mediation seam using the
reference adapter shape ([`../../augment/backends/reference_adapter.py`](../../augment/backends/reference_adapter.py)):
inject the endpoint + a `BackendTransport`; the credential arrives per-call via OP2's broker and is never
stored; pin the backend digest with SC1 ([`../../scripts/supply_chain_pins.py`](../../scripts/supply_chain_pins.py)).

**7. OP7 — run the full battery + SC1 pins.** Deploy to non-prod, run the consolidated 13-gate battery
([`acceptance_battery.py`](acceptance_battery.py)) capturing one on-target transcript per gate, and verify
the supply-chain pins on the deployed artifacts. Clearance: C-5 before go-live. Only when every gate has a
captured green transcript is the tier proven on *this* deployment.

**Parallel / independent.** RB1 (the in-wasm SES **deny-probe**,
[`denyprobe/`](denyprobe/)) runs on a toolchain host any time and records its verdict to handbook S6.4.

**Gated — do NOT build without a recorded, signed gate-lift.** PE1 (the portable Biscuit/Datalog policy
engine) is under a **HARD STOP** — the design dossier exists; no engine code. The shipped caveat
enforcement logic (`augment/`) is separate and already real.

## Standing obligations (every release)

- Re-affirm **T6** and **host-as-TCB** as ⛔ permanent on the residuals register; the lint
  [`../../scripts/check_no_closed_residual.py`](../../scripts/check_no_closed_residual.py) fails the build
  if any document ever describes either as finished.
- Re-run the acceptance battery and the wiring-verification tests
  ([`../../docs/specs/host-tcb-hardening.spec.md`](../../docs/specs/host-tcb-hardening.spec.md)) on every
  change to the host build, sandbox profile, WASI grant, mediation wiring, or runtime version — mis-wiring
  is the named failure mode.
- A clean run is **well-formed, not proof**; a gate is green only with a captured on-target transcript.

Full per-item status: [`../../docs/remaining-development-items.md`](../../docs/remaining-development-items.md).
Spec index: [`operational-plane.md`](operational-plane.md).
