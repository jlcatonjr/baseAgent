# OP1 (egress proxy) + OP2 (secrets broker) — go-live checklist

> **This is a CHECKLIST, not a sequencing authority.** Overall step ordering is owned by
> [`docs/partC-operator-decisions.md`](../../docs/partC-operator-decisions.md)
> (`GV1 → OP4 → OP1/OP2 → OP5 → OP3 → OP7 → OP6`) — note **OP4 precedes OP1/OP2** there. Gate order and
> pass/fail semantics are owned by [`acceptance_battery.py`](acceptance_battery.py),
> [`deploy-runbook.md`](deploy-runbook.md), and [`egress-apply-runbook.md`](egress-apply-runbook.md).
> This file only collects the OP1/OP2-specific readiness gate and links to those sources; it invents no
> new order and no new gate counts.

## What is done (in-repo, verified 2026-08-30)

- OP1 reference: `serve/egress.py`, `serve/deploy/egress_proxy.py`, `egress_reference.py`,
  `egress_gate_runner.py`, `egress-netns-wiring.sh` (inert-by-default; now also `--check`).
- OP2 reference: `serve/secrets.py`, `serve/secrets_providers.py`.
- Reference tests green (OP1+OP2 = 43). A PROVISIONAL reference-build clearance exists at
  [`../../tmp/by-week/2026-W35/production-op1-op2.clearance.md`](../../tmp/by-week/2026-W35/production-op1-op2.clearance.md).
- On-target evidence to date is whatever is captured under [`transcripts/`](transcripts/) — cite that
  captured set (do not assert a battery count here; the authoritative counts live in
  `docs/remaining-development-items.md` OP1 row and `llm-goose-integration-report.md`, which this file
  does not restate to avoid drift).

## Go-live gate (each item must hold, in order)

1. **Sequencing precondition.** OP4 per-tenant orchestration is stood up first (partC order). OP1/OP2
   go-live does not begin before it.
2. **Reference green.** `pytest tests/test_egress_reference.py tests/test_egress_proxy.py
   tests/test_egress_gate_runner.py tests/test_secrets.py tests/test_secrets_providers.py` all pass.
3. **SC1 pins verified** for the deployed artifacts (`scripts/supply_chain_pins.py` green).
4. **Preflight READY.** On the real Linux target: `bash serve/deploy/egress-netns-wiring.sh --check`
   exits 0 (Linux + `nft` + `ip` present). This is readiness, **not** the boundary.
5. **Signed C-5 recorded — the hard gate.** A signed `@security` clearance for `--apply` and for
   real-credential go-live. **This requires operator key custody (Keychain / systemd-creds+TPM2), which
   the in-repo GV1 guard work does NOT deliver** — completing `gv1-governance-activation` closes the
   fail-open guard paths but does not mint a signature. Until the operator seals the key and authors the
   signed row, this stays PROVISIONAL and go-live does not proceed (C-5, HALT authority retained).
6. **Apply OP1.** `sudo serve/deploy/egress-netns-wiring.sh --apply` as root on the Linux target.
7. **Apply OP2.** Wire the real Vault/systemd-creds provider (`serve/secrets_providers.py`) per
   [`gv1-op2-custody-runbook.md`](gv1-op2-custody-runbook.md). No credential is ever exported to an
   agent shell; it is injected per-call and never stored on the transport.
8. **Acceptance gates + transcript.** Run G1 (deny-by-default), G2 (proxy-as-sole-egress), G3
   (DLP/rate/size trips), and the battery per `acceptance_battery.py`; capture the on-target transcript.
   A clean run is **well-formed, not proof** (R2 banner).
9. **Telemetry wired** (OP5/RB2) so the T6 monitors actually fire.

## Ceilings (never removed by this checklist)

- **T6 (R1)** — the egress proxy **bounds** the LLM-endpoint exfiltration channel (DLP/rate/size/
  OWASP-LLM); it **never closes** it.
- **host-as-TCB (R2)** — the applied wiring is only as good as its instantiation; the gates are re-run
  as escape tests before trust. **G4 key-isolation / address-space exclusion of the secret (W8)** is
  operator-OOB and is not closed here.
