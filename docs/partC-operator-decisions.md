# Part C — operator decisions & recommendations (baseAgent production build-out)

> **What this is.** The decision record the operator's signed `@security` clearances reference when
> standing up Part C of [`../serve/deploy/HANDOFF-ubuntu.md`](../serve/deploy/HANDOFF-ubuntu.md). It
> captures, for each of the five decisions only the operator can make, the recommendation, why it fits
> **this** deployment (a single self-hosted Ubuntu host, one operator), the repo seam it plugs into, and
> the C-5 clearance + acceptance gate it needs.
>
> **What this is NOT.** A build, and not a claim anything is deployed. Every step below still needs its
> recorded C-5 clearance (PROVISIONAL/unsigned until GV1 lands) and a captured on-target transcript before
> its gate is green. **T6 (exfiltration through the one sanctioned model endpoint) and host-as-TCB stay
> ⛔ permanent** — monitored, never closed — no matter what is chosen here.

## Target environment (measured, not assumed)

Ubuntu 25.10, kernel 6.17, systemd 257 with `systemd-creds`, **TPM2 present and usable**
(`systemd-analyze has-tpm2` → yes), cgroup v2 with cpu/memory/pids delegated, rootless userns + bwrap
working. **No passwordless sudo** — so any step that seals credentials or wires a netns is an
*interactive-root* step the agent user cannot bootstrap alone.

## The reference is Mac-authored — translate it

The reference was developed on a **Mac** driving an offline Linux VM (build on Mac → `scp` tarball → run
in VM). On a direct Linux host that relay is superseded by the local path
([`../serve/deploy/ubuntu-setup.sh`](../serve/deploy/ubuntu-setup.sh) + the on-target runners). Read the
reference's Mac terms as their Linux equivalents:

| Reference says (Mac) | On this host (Linux) |
|---|---|
| "Decision-signing keys in **Keychain**" (DEPLOYMENT.md) | **systemd-creds**, TPM2-sealed |
| "**Seatbelt**/kernel-level" deny-network (egress.py) | **netns + nftables** (the egress gate we proved) |
| "macOS **Seatbelt** / Linux …" Layer C (augment) | **bubblewrap + netns + cgroup v2** (Layer-C 4/4, proven) |
| "RUN ON THE **MAC** … scp to the VM" (host-provision-*.sh) | build & run **directly on this host** |

## The five decisions

### GV1 — decision-signing (do first; bootstraps every C-5)
- **Recommendation:** turn on the HMAC signing gate; custody the key in systemd-creds (TPM2+host sealed).
- **Honest scope:** the gate (`agentteams.cli.decision_log`, key from `AGENTTEAMS_DECISION_SIGNING_KEY`)
  is a **symmetric HMAC** — integrity + roster-author binding, **not** public-key non-repudiation. Custody
  *is* the control. True per-approver signing is an upstream `agentteams` change (asymmetric), operator-OOB.
- **Seam / guards:** [`../scripts/enforce_signing_guard.py`](../scripts/enforce_signing_guard.py)
  (git-tracked `signing-governed.marker` → absent switch fails **closed**),
  [`../scripts/constitutional_gate_hardened.py`](../scripts/constitutional_gate_hardened.py) (crash→ask,
  needs the `.claude/hooks/` swap + session restart, operator-OOB).
- **Custody mechanics (corrected for Linux):** the gate wants an **env var**; systemd-creds delivers a
  **file**. Seal root-side, mount with `LoadCredentialEncrypted=`, and bridge file→env for one command
  only — see [`../serve/deploy/gv1-op2-custody-runbook.md`](../serve/deploy/gv1-op2-custody-runbook.md).
- **C-5:** GV1's own activation clearance is necessarily **unsigned** — accept it explicitly.

### OP2 — secrets manager
- **Recommendation:** **systemd-creds (TPM2-sealed)** now; HashiCorp Vault only when you outgrow one host
  (dynamic/leased secrets, rotation, secret-access audit log, multi-host). A cloud secrets manager only if
  already committed to that cloud.
- **Seam:** [`../serve/secrets_providers.py`](../serve/secrets_providers.py) `SystemdCredsProvider` already
  reads `$CREDENTIALS_DIRECTORY/<secret_id>`, fail-closed.
- **Shared with GV1:** one store, one root-side sealing step. GV1 adds the file→env bridge; OP2's broker
  reads the file directly. Solve custody once, wire it twice.
- **C-5:** PROVISIONAL before real-credential go-live. **Ceiling:** cooperative-safe only until OP4's
  per-tenant WASM delivers address-space exclusion (W8).

### OP3 — identity provider
- **Recommendation:** callers here are service accounts, so mint short-lived **RS256 JWTs** signed by a key
  in the OP2 store and verify them at the gateway against a **JWKS** endpoint (`sub` → `Principal`). Stand
  up **Authentik** (or a hosted OIDC) only when a human needs interactive SSO — skip Keycloak's weight.
- **Seam:** [`../serve/gateway.py`](../serve/gateway.py) `Authenticator` → `Principal`, default-deny
  `AuthorizationPolicy`. **Structural routing, not isolation** (isolation is OP4).

### OP5 — telemetry + SIEM
- **Recommendation:** **OpenTelemetry Collector** (contrib) on the host as the OTLP receiver, split by
  shape: observability → self-hosted **Grafana + Loki + Tempo + Prometheus** (or a hosted OTLP backend);
  the **durable audit ledger** + `AlertRule` firing (RB2) → **OpenSearch** for searchable, alertable SIEM.
  Persist the export cursor beside the sink checkpoint (at-least-once).
- **Seam:** [`../serve/telemetry.py`](../serve/telemetry.py) `LedgerExporter` → pluggable `LedgerSink`.
- **Greens:** the **TEL** gate. **Honesty:** absence of alerts ≠ no exfiltration; it monitors T6, never
  closes it.

### OP6 — model backend  ✅ provider + transport built on-target 2026-08-29
- **Decision (supersedes the earlier Anthropic-direct recommendation):** the backend is the operator's
  **agentteams→Goose recipe harness**, run headless via `goose run --recipe`. This reuses the real
  investment in `.goose/recipes/` (31 recipes generated from `.github/agents/`).
- **Provider:** **local Ollama is the default** (`GOOSE_PROVIDER=ollama`, `GOOSE_MODEL=qwen3:8b`),
  GPU-accelerated on the RTX 4050 (driver 595.71.05) — LLM egress stays on loopback, shrinking T6's
  surface. **OpenRouter** is the secondary provider (its key sealed as `goose-provider-key` when added).
- **Transport (built + tested):** [`../augment/backends/goose_adapter.py`](../augment/backends/goose_adapter.py)
  `GooseBackendTransport` implements the `BackendTransport` SEAM-1 of `ReferenceBackendAdapter`
  (`goose run -t <prompt> --quiet --no-session [--recipe]` → final text → return; non-zero / empty /
  timeout → `GooseBackendError`, propagates → manager fails closed). No credential slot; a keyed
  provider's secret is injected into the child env per call, never stored. 9 acceptance gates,
  [`../tests/test_goose_adapter.py`](../tests/test_goose_adapter.py).
- **Confinement is LOAD-BEARING, not optional.** Goose is a full agentic harness (shell `developer`
  extension, MCP, its own egress), so putting it behind the completion seam **inverts the usual OP6 leaf
  assumption**: **OP4** (per-tenant bwrap+netns+cgroup) and **OP1** (sole-egress proxy) must wrap the
  Goose process, the `developer`/MCP extensions are stripped for a backend role, and `GOOSE_SANDBOX=1`
  is set as defence-in-depth. The transport constructs the command/env; the OS boundary is OP4/OP1.
- **OP2 credential:** **none for local Ollama** (loopback) — the `goose-provider-key` seal is deferred
  until OpenRouter is wired.
- **SC1 pin:** [`../serve/deploy/supply-chain-pins.goose-backend.json`](../serve/deploy/supply-chain-pins.goose-backend.json)
  pins the `goose` binary (v1.48.0) + the recipe bundle (31 files); `verify_pins` GREEN, tampered pin
  rejected (on-target transcript `serve/deploy/transcripts/local/2026-08-29-op6-goose-ollama.txt`).

## Sequencing

Critical path unchanged: `GV1 → OP4 → OP1/OP2 → OP5 → OP3 → OP7 → OP6`. **First move:** the
interactive-root custody step (seal the signing + backend keys, `--with-key=tpm2+host`) — it unblocks GV1
and OP2 together and is the smallest step that turns downstream clearances from PROVISIONAL to signed.
Because this host has no passwordless sudo, it is an operator action; the agent user cannot perform it.

## Clearance ledger (to be signed once GV1 is active)

| Step | Action requiring C-5 | Status |
|---|---|---|
| GV1 | activate signing (self-clearing, **unsigned** by necessity) | ✅ **ACTIVATED** 2026-08-30 (operator, macOS Keychain dev lane) — signing live, gate 7/7, hardened hook installed, upstream fail-closed patch applied; rows now SIGNED |
| OP1 | egress on-target acceptance run (G1/G2/G3) on baseagent-vm | ✅ **SIGNED + GREEN** 2026-08-30 (ledger sig `5246347c`; transcript `serve/deploy/transcripts/local/2026-08-30-op1-egress-lima.txt`, 3/0 on kernel 6.17) |
| OP2 | real-credential go-live through the broker | pending (PROVISIONAL) — needs an operator-supplied backend credential sealed via the shared systemd-creds/TPM2 custody on a real host |
| OP4 | interactive-root per-tenant netns + cgroup wiring + FakeProvisioner→real swap (host mutation) | pending (SIGNABLE — GV1 active) — the linchpin; C-5 precedes host mutation; needs `security-clearance-op4` before `op4-orchestration` steps 7–8 |
| OP1-prod | deployed forward-proxy service + `egress-netns-wiring.sh --apply` (real nftables) + OP4 | pending — dev-VM increment available via `op1-op2-golive-lima.sh nft-apply`; full production needs OP4 + a real host; `security-clearance-op1prod` |
| OP7 | run the full battery on the deployment; go-live | pending (PROVISIONAL) |
| OP6 | real backend go-live + SC1 pin | pending (PROVISIONAL) |

> **GV1 status (2026-08-30): ✅ ACTIVATED (dev).** The operator sealed an HMAC key in macOS Keychain,
> installed the hardened live hook (`scripts/constitutional-gate.live-dropin.py`, crash→ask), and the
> installed agentteams gate refuses unsigned/wrong-sig/non-roster rows **7/7**. Guard (a)
> `scripts/check_signing_governance.py` is CI-invokable and fail-closed; the durable upstream
> absent→fail-closed patch was applied to `agentteams`. C-5 rows are now **SIGNED** (three in the
> ledger: Seatbelt, GV1 activation, OP1 on-target egress). **Production note:** this is the macOS
> Keychain *dev* lane; a production deployment re-does custody via the shared Linux systemd-creds/TPM2
> seal. T6 and host-as-TCB stay ⛔ bounded regardless.
