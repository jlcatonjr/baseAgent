# Remaining Development Items - baseAgent

*Generated report. The table below is imported from
[`remaining-development-items.csv`](remaining-development-items.csv); both are produced from one
source ([`../scripts/gen_remaining_items.py`](../scripts/gen_remaining_items.py)) so they cannot
drift - edit the row data there and re-run to update both. Full architecture and status context:
[`baseAgentForBeginners/production-readiness-report.md`](baseAgentForBeginners/production-readiness-report.md),
[`residuals-register.md`](residuals-register.md), and
[`../serve/deploy/operational-plane.md`](../serve/deploy/operational-plane.md).*

## Scope & method

This enumerates **everything still outstanding** to take baseAgent from a demonstrated
capability core to a deployed, multi-tenant production service - plus the two limits that are
**permanent by design** and must be *monitored*, not *finished*. Each item is traced to a repo
source (readiness report section, residuals register, a spec, or the metaplan coordination ledger).
It was assembled from: the readiness report section 3 assessment table (rows A-J) and section 6
roadmap; the operational-plane A1-A7 index; the residuals register; the handbook skeleton
(S6.4/S6.5); and the `production-metaplan.state.csv` ledger.

**What is deliberately NOT here (already demonstrated, so not remaining):** the enforcing runtime
boundary's *confinement property* (real C component under wasmtime 48, mediation fail-closed),
resource limits / DoS (wasmtime fuel + `StoreLimits`; cgroup v2 on Linux), the Layer-C OS sandbox
(4/4 on real Linux), world-binding on all three components, the persistence *logic* for
revocations/budgets (`serve/store.py`, tested), and the end-to-end composition (host inside the
Layer-C gates on real Linux). Those are demonstrated and stay off this list.

*Two honesty caveats on that exclusion list.* (a) **Source currency:** the readiness report's section 3
table and section 6.2 still mark the runtime limits, the Layer-C sandbox, and the composition `build`;
they **predate and are superseded** by the 2026-08-28 on-target gate runs (`serve/deploy/README.md`,
`wasm/boundary-evidence.md`), on which these exclusions rest. (b) **App-tier is not production-done:**
only the persistence *logic* is demonstrated - the on-target **durable-volume deploy + restart-survival
gate** still remains, and it lives inside **OP7**'s gate battery, not in this exclusion.

## Status legend

- **build-required** - not in the repo; ordinary deployment engineering, not new capability.
- **operator-OOB** - out-of-band: needs a real backend, a deploy target, a toolchain host, or
  operator credentials this environment cannot provide.
- **pending-evidence** - the mechanism exists; an on-target run must still be captured.
- **design-level** - a design/spec exists; nothing built yet (weaker than a HARD-STOP gate).
- **design-only / HARD STOP** - specified but deliberately un-built behind a recorded gate.
- **completed** - an item finished + evidenced on-target (e.g. GV1 activated, RB1 deny-side shown);
  status carries `done`/`verified`/`active`. Not a residual - those never move here.
- **bounded, never closed** - a permanent residual: held small and watched, never eliminated.

## Summary

- **17 items** across 7 categories.
- By status family (sums to 17): **6 build-required** - **5 operator-OOB**
  - **1 pending-evidence** - **0 design-level** - **1 gated (HARD STOP)** -
  **2 completed** - **2 permanent residuals** (monitor, not develop).
- Priority: **P1** = highest safety per unit effort (do first); **P2** = core service plumbing;
  **P3** = housekeeping / operator-supplied; **Gated** / **Ongoing** as marked.

By category: Operational plane (8), Governance / security (1), Runtime boundary (1), Runtime boundary / ops (1), Policy layer (1), Permanent residual (2), Housekeeping (3).

## The items

| ID | Item | Category | Status | Prio | Description | Remaining work | Gate / blocker |
|---|---|---|---|---|---|---|---|
| OP1 | Egress proxy (network boundary) | Operational plane | build-required | P1 | The enforcing forward proxy that makes the one LLM endpoint the sole reachable host (OS netns/nftables deny-network), running DLP + rate + size + OWASP-LLM outbound screening. | Reference built + PARTIALLY PROVEN ON-TARGET: EgressGuard controls, choke-point handler, gate runner, apply runbook — and on the testLinux VM (2026-08-29, rootless netns) G1 deny-by-default, G2 proxy-as-sole-egress, G3 allow-list/DLP/size/rate are GREEN (serve/deploy/transcripts/2026-08-29-egress-ontarget.txt; acceptance_battery 3/13 green). RE-PROVEN ON-TARGET 2026-08-30 on the baseagent-vm Lima VM (kernel 6.17.0-40 aarch64) under a SIGNED C-5 (references/security-decisions.log.csv sig 5246347c): G1/G2/G3 GREEN 3/0 (serve/deploy/transcripts/local/2026-08-30-op1-egress-lima.txt) via the one-command driver serve/deploy/op1-op2-golive-lima.sh. A non-applying `--check` readiness preflight (5 tests) + go-live checklist also added. Remaining (production, not dev-VM-closeable): the DEPLOYED forward-proxy service + nftables --apply (op1-op2-golive-lima.sh nft-apply), OP4 per-tenant isolation, a real OP2 credential (operator-supplied), G4 key-isolation (W8, permanent-OOB), and the TEL sink. | @security clearance (C-5) SIGNED 2026-08-30 for the on-target egress run; production go-live still bounds (never closes) residual T6. |
| OP2 | Secrets broker | Operational plane | build-required | P1 | Vault / systemd-creds injection of backend credentials host-side, removing them from the COOPERATIVE agent's scope (a secret resolved into the process is still reflection-reachable; address-space exclusion is W8, OOB). | Reference now exists: serve/secrets.py (SecretsBroker + Env/File providers + BrokeredBackend, 9 gates) + serve/secrets_providers.py (VaultSecretProvider + SystemdCredsProvider, fail-closed, 13 gates incl. a reflection-bypass ceiling test). Remaining: a real Vault/systemd-creds backing service, and address-space exclusion of the secret (W8, needs Layers B/C). | @security clearance (C-5) before go-live. |
| OP3 | Request gateway (authN/Z) | Operational plane | build-required | P2 | An authentication/authorization + per-tenant routing and rate-limit tier in front of the trusted host. | Reference now exists: a fail-closed RequestGateway (authN/authZ/per-tenant rate-limit/route over MultiTenantHost, serve/gateway.py, 10 tests). Remaining: the real network server + identity provider + distributed quotas (operator-OOB); routing != isolation. | - |
| OP4 | Multi-tenant orchestration | Operational plane | build-required | P2 | One sandboxed wasmtime process per tenant (systemd template / container) with per-tenant cgroup + netns, plus a scheduler/supervisor. This is also how the demonstrated runtime boundary is stood up as a service. | Reference now exists: a TenantSupervisor lifecycle state machine + InstanceProvisioner seam + FakeProvisioner (serve/deploy/supervisor.py, 25 tests). Remaining: the real SystemdWasmtimeProvisioner (per-tenant wasmtime+netns+cgroup on real Linux) is operator-OOB. | - |
| OP5 | Telemetry + audit export | Operational plane | build-required (app-tier reference done) | P2 | OpenTelemetry metrics/tracing plus shipping the durable audit ledger to a central sink; the single alerting subsystem the residual monitors ride on. | Reference now exists: a cursor-based fail-closed LedgerExporter + pluggable LedgerSink + OTel-shaped hooks + AlertRule defs (serve/telemetry.py, 15 tests). Remaining: a real OTel collector/SIEM sink + the live alert binding (RB2) are operator-OOB. | - |
| OP6 | Real LLM backend | Operational plane | operator-OOB | P3 | A real model / Goose backend wired behind the host-side ModelBackend Protocol (the mediation seam is built and tested; the backend is pluggable). | Reference + LOCAL backend proven: NotConfigured-by-default adapter (augment/backends/reference_adapter.py, 8 tests) tying creds to OP2's broker + SC1 pin hook, AND augment/backends/goose_adapter.py (GooseBackendTransport) live-proven end-to-end with local Ollama qwen3:8b (248 tests incl. 4 live, 2026-08-29). Remaining: a real KEYED provider (e.g. OpenRouter/Anthropic) wired through OP2's SecretsBroker (per-call injection, never stored) + a backend-role recipe stripping developer/MCP extensions + endpoint/credentials operator-supplied. Go-live AFTER OP7 (per partC: OP6 lights the T6 channel). | operator-supplied. |
| OP7 | Deploy + run acceptance gates | Operational plane | operator-OOB | P2 | Deploy to a non-prod target and run the gate battery; a gate is 'green' only with a captured on-target transcript (a clean run is well-formed, not proof). | Reference now exists: a consolidated 13-gate acceptance battery (serve/deploy/acceptance_battery.py; green only with a captured on-target transcript; 0 green in-session by design, 15 tests) + deploy runbook. Remaining: deploy to non-prod + run the battery capturing on-target transcripts. | @security clearance (C-5) before go-live (A7). |
| SC1 | Supply-chain integrity | Operational plane | build-required | P2 | Dependency pinning + attestation for the wasm runtime, the build toolchain, and the model backend. | Reference now exists: a hash-pin manifest + fail-closed verify_pins + an UNSIGNED attestation shape (scripts/supply_chain_pins.py, docs/supply-chain-pins.example.json, 15 tests). Remaining: real signing/attestation (keys, custody, transparency log) stays operator-OOB. | - |
| GV1 | Activate decision-signing + close fail-open guard paths | Governance / security | done (activated 2026-08-30, dev) | P1 | Decision-signing is ACTIVE (dev, macOS Keychain lane). Both fail-open guard paths are closed: guard (a) enforce_decision_signing / references-renamed, and guard (b) the constitutional PreToolUse gate on internal error. | DONE (2026-08-30): guard (a) CI-invokable fail-closed (scripts/check_signing_governance.py, 5 tests); guard (b) hardened live hook INSTALLED (scripts/constitutional-gate.live-dropin.py, crash->ask, 5 tests); operator sealed an HMAC key in Keychain, authored SIGNED C-5 rows (references/security-decisions.log.csv), and applied the upstream agentteams absent-fail-closed patch. Gate verified 7/7. PRODUCTION note (not a reopen): a production deployment re-does custody via the shared Linux systemd-creds/TPM2 seal (the Keychain lane is dev). | ACTIVATED; C-5 rows now signed. Production custody is systemd-creds/TPM2 on a real host. |
| RB1 | In-wasm SES deny-probe | Runtime boundary | evidence-recorded (PASS 2026-08-30) | P1 | Confirm the SES boundary actually DENIES from inside the wasm component. lockdown() running inside StarlingMonkey is affirmed; the deny-side is now SHOWN in-component (was node/V8 only). | DONE (2026-08-30): built + ran the deny-probe inside the StarlingMonkey wasm component on macOS — VERDICT PASS, all three escapes (ambient-authority, frozen-intrinsic, backend-reach) DENIED in-component. Artifacts: wasm/endojs/probe-entry.mjs, serve/deploy/denyprobe/{run-denyprobe.sh,deny_probe.mjs,denyprobe-verdict.json}, transcript serve/deploy/transcripts/local/2026-08-30-rb1-denyprobe-inwasm-mac.txt; recorded in G-validation-evidence.md + SKELETON S6.4. WELL-FORMED evidence, not total-containment proof; closes ONLY the B2.1 gap (T6/host-as-TCB stay bounded). | - |
| RB2 | Alert-rules live binding | Runtime boundary / ops | pending | P2 | Bind the in-session residual alert rules to live telemetry so DLP/rate/injection/anomaly events actually fire. | Reference now exists: an AlertBinder binding OP5's AlertRule defs onto an injected source+sink (serve/deploy/alert_binding.py, 14 tests). Remaining: the LIVE binding onto a deployed OP5 collector (operator-OOB). | rides on OP5 telemetry. |
| PE1 | Portable policy-token engine | Policy layer | design-only - HARD STOP (gated) | Gated | A portable Biscuit/Datalog caveat-token engine + a G2 termination proof, for cross-language delegation beyond the shipped finite caveat vocabulary. The enforcement logic that ships (augment/) is NOT part of this hold. | Do NOT build without a recorded gate-lift. The design dossier + UNSIGNED sanction request exist; no engine code was written. | HARD STOP - recorded @security gate-lift required before any build. |
| R1 | T6 - exfiltration via the LLM endpoint | Permanent residual | bounded, never closed (permanent) | Ongoing | The one sanctioned egress is a bidirectional channel: an adversarial agent can encode data into the prompts/tool-args it sends and read it back from responses. The four layers cannot remove this channel. | Not a build-to-finish item: keep the channel bounded (DLP/rate/size/OWASP-LLM) and monitored, and re-affirm the permanent status each release. It is never marked finished. | register invariant: never downgraded off the register. |
| R2 | host-as-TCB - the trusted host is the trust root | Permanent residual | bounded, never closed (permanent) | Ongoing | Every layer is instantiated and wired by the host; a mis-wired or compromised host defeats all of them. Confinement is always relative to a trust root. | Not a build-to-finish item: minimize the TCB, verify the wiring, and monitor boundary-config integrity. The trust root is never removed, only made small and watched. | register invariant: never downgraded off the register. |
| HK1 | HTTPS remote / push path | Housekeeping | operator-OOB (minor) | P3 | The 'origin' remote is SSH, which this sandbox blocks; pushes currently succeed only via an explicit HTTPS URL. | Add an origin-https remote so routine pushes need no full URL. The sandbox denies .git/config writes, so this is an operator step. | sandbox denies .git/config write. |
| HK2 | Branch hygiene | Housekeeping | operator-OOB | P3 | About nine local feature branches; stale ones want a per-branch merged-check and archive. | Run a per-branch merged-check and archive/delete only merged branches. | no branch delete without a merged-check. |
| HK3 | gh CLI re-auth | Housekeeping | operator-OOB | P3 | The gh keyring token is invalid, so gh / api.github.com operations fail (git over HTTPS still works). | Operator re-authenticates the gh CLI. | operator action. |

## Reading the list

- **Operational plane (OP1-OP7, SC1).** This is the bulk of the remaining *build*: egress proxy,
  secrets broker, gateway, orchestration, telemetry export, supply-chain pinning, plus the
  operator-supplied backend and the deploy/gate runs. None of it is new security *capability* - the
  capability tiers are demonstrated - it is the service scaffolding around them. **P1 first:** the
  egress proxy (OP1) and secrets broker (OP2), both `@security`-gated, because they bound residual
  T6 and remove credentials from the agent's reach.
- **Governance / security (GV1).** Distinct from the plumbing: **decision-signing is not active**, so
  every C-5 clearance today is UNSIGNED / operator-confirmed, and two guard paths **fail open** (readiness
  section 3-J / section 4). Obtaining the C-5 clearance is itself a standing *action* gating OP1/OP2/OP7,
  not merely a precondition annotation. (Ledger note: `D-security-gate` shows `pending` while the
  `D4-junk-remove` step it gated is already `done` - a stale ledger row, not outstanding work.)
- **Runtime boundary (RB1-RB2).** One genuine evidence gap remains: the in-wasm SES **deny-probe**
  (RB1) - `lockdown()` is affirmed to *run* inside the component, but its *deny* side has only been
  shown under node/V8. It needs a toolchain host, not the composition VM.
- **Policy layer (PE1).** The portable Biscuit/Datalog engine is **design-only behind a HARD STOP**:
  the dossier and an UNSIGNED sanction request exist, and no engine code may be written without a
  recorded gate-lift. The caveat *enforcement* logic that ships (`augment/`) is not part of this hold.
- **Permanent residuals (R1, R2).** These are on the list for completeness and to keep them visible -
  **they are not development items.** T6 (exfiltration through the sanctioned LLM endpoint) and
  host-as-TCB (the trusted host is the trust root) are held small by controls and watched by
  monitoring; the never-closed lint (`scripts/check_no_closed_residual.py`) fails the build if any
  document calls them finished.
- **Housekeeping (HK1-HK3).** Repo-level operator actions: an HTTPS remote, branch hygiene, and a
  gh re-auth. None blocks development.

## Sources

Per-row provenance is the `source` column of
[`remaining-development-items.csv`](remaining-development-items.csv). Primary references:
`docs/baseAgentForBeginners/production-readiness-report.md` (section 3 table, section 6 roadmap),
`docs/residuals-register.md`, `docs/specs/*.spec.md`, `serve/deploy/operational-plane.md`, and
`tmp/by-week/2026-W35/production-metaplan.state.csv`.

## Audit trail

This report and table were independently audited (adversarial review, cross-checked against the
sources above) and revised. The audit returned **REVISE**; the applied fixes: **(1)** added the
missing governance item **GV1** (decision-signing not active + fail-open guard paths, readiness
section 3-J / section 4); **(2)** corrected the summary status tally to sum to every row (it had
dropped RB2 and SC1); **(3)** qualified the persistence exclusion (app-tier *logic* is done; the
on-target durable-volume deploy + restart-survival gate remains, under OP7); **(4)** flagged that the
exclusion list overrides its own cited source (readiness section 3/6.2 predate the 2026-08-28 gate
runs); **(5)** surfaced the C-5 clearance as a standing action and flagged the stale `D-security-gate`
ledger row; **(6)** added `design-level` to the legend. Confirmed-correct and unchanged: R1/R2 never
call the residuals finished; OP1 egress framing; the resource-limits/DoS and runtime-boundary
exclusions; CSV-to-table fidelity.
