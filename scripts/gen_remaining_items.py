#!/usr/bin/env python3
"""Single-source generator: writes remaining-development-items.csv AND the report .md
whose table is rendered from the SAME rows, so the CSV and the imported table cannot drift.
Run from the repo root (paths are relative)."""
import csv, os
from collections import Counter

REPO = os.environ.get("REPO_ROOT", ".")
CSV_PATH = os.path.join(REPO, "docs/remaining-development-items.csv")
MD_PATH = os.path.join(REPO, "docs/remaining-development-items.md")

COLS = ["id", "item", "category", "status", "priority",
        "description", "remaining_work", "gate_or_blocker", "source"]

ROWS = [
    dict(id="OP1", item="Egress proxy (network boundary)", category="Operational plane",
         status="build-required", priority="P1",
         description="The enforcing forward proxy that makes the one LLM endpoint the sole reachable host (OS netns/nftables deny-network), running DLP + rate + size + OWASP-LLM outbound screening.",
         remaining_work="Reference built + PARTIALLY PROVEN ON-TARGET: EgressGuard controls, choke-point handler, gate runner, apply runbook — and on the testLinux VM (2026-08-29, rootless netns) G1 deny-by-default, G2 proxy-as-sole-egress, G3 allow-list/DLP/size/rate are GREEN (serve/deploy/transcripts/2026-08-29-egress-ontarget.txt; acceptance_battery 3/13 green). RE-PROVEN ON-TARGET 2026-08-30 on the baseagent-vm Lima VM (kernel 6.17.0-40 aarch64) under a SIGNED C-5 (references/security-decisions.log.csv sig 5246347c): G1/G2/G3 GREEN 3/0 (serve/deploy/transcripts/local/2026-08-30-op1-egress-lima.txt) via the one-command driver serve/deploy/op1-op2-golive-lima.sh. A non-applying `--check` readiness preflight (5 tests) + go-live checklist also added. Remaining (production, not dev-VM-closeable): the DEPLOYED forward-proxy service + nftables --apply (op1-op2-golive-lima.sh nft-apply), OP4 per-tenant isolation, a real OP2 credential (operator-supplied), G4 key-isolation (W8, permanent-OOB), and the TEL sink.",
         gate_or_blocker="@security clearance (C-5) SIGNED 2026-08-30 for the on-target egress run; production go-live still bounds (never closes) residual T6.",
         source="docs/specs/t6-bounding.spec.md; serve/deploy/egress_reference.py; serve/deploy/egress_proxy.py; readiness section 3E"),
    dict(id="OP2", item="Secrets broker", category="Operational plane",
         status="build-required", priority="P1",
         description="Vault / systemd-creds injection of backend credentials host-side, removing them from the COOPERATIVE agent's scope (a secret resolved into the process is still reflection-reachable; address-space exclusion is W8, OOB).",
         remaining_work="Reference now exists: serve/secrets.py (SecretsBroker + Env/File providers + BrokeredBackend, 9 gates) + serve/secrets_providers.py (VaultSecretProvider + SystemdCredsProvider, fail-closed, 13 gates incl. a reflection-bypass ceiling test). Remaining: a real Vault/systemd-creds backing service, and address-space exclusion of the secret (W8, needs Layers B/C).",
         gate_or_blocker="@security clearance (C-5) before go-live.",
         source="readiness section 3F; serve/secrets.py; docs/specs/host-tcb-hardening.spec.md; serve/deploy/operational-plane.md A2"),
    dict(id="OP3", item="Request gateway (authN/Z)", category="Operational plane",
         status="build-required", priority="P2",
         description="An authentication/authorization + per-tenant routing and rate-limit tier in front of the trusted host.",
         remaining_work="Reference now exists: a fail-closed RequestGateway (authN/authZ/per-tenant rate-limit/route over MultiTenantHost, serve/gateway.py, 10 tests). Remaining: the real network server + identity provider + distributed quotas (operator-OOB); routing != isolation.",
         gate_or_blocker="-",
         source="readiness section 5; serve/deploy/operational-plane.md A3"),
    dict(id="OP4", item="Multi-tenant orchestration", category="Operational plane",
         status="build-required", priority="P2",
         description="One sandboxed wasmtime process per tenant (systemd template / container) with per-tenant cgroup + netns, plus a scheduler/supervisor. This is also how the demonstrated runtime boundary is stood up as a service.",
         remaining_work="Reference now exists: a TenantSupervisor lifecycle state machine + InstanceProvisioner seam + FakeProvisioner (serve/deploy/supervisor.py, 25 tests). Remaining: the real SystemdWasmtimeProvisioner (per-tenant wasmtime+netns+cgroup on real Linux) is operator-OOB.",
         gate_or_blocker="-",
         source="readiness section 3D; serve/deploy/operational-plane.md A4"),
    dict(id="OP5", item="Telemetry + audit export", category="Operational plane",
         status="build-required (app-tier reference done)", priority="P2",
         description="OpenTelemetry metrics/tracing plus shipping the durable audit ledger to a central sink; the single alerting subsystem the residual monitors ride on.",
         remaining_work="Reference now exists: a cursor-based fail-closed LedgerExporter + pluggable LedgerSink + OTel-shaped hooks + AlertRule defs (serve/telemetry.py, 15 tests). Remaining: a real OTel collector/SIEM sink + the live alert binding (RB2) are operator-OOB.",
         gate_or_blocker="-",
         source="readiness section 3G; serve/deploy/operational-plane.md A6; serve/store.py"),
    dict(id="OP6", item="Real LLM backend", category="Operational plane",
         status="operator-OOB", priority="P3",
         description="A real model / Goose backend wired behind the host-side ModelBackend Protocol (the mediation seam is built and tested; the backend is pluggable).",
         remaining_work="Reference + LOCAL backend proven: NotConfigured-by-default adapter (augment/backends/reference_adapter.py, 8 tests) tying creds to OP2's broker + SC1 pin hook, AND augment/backends/goose_adapter.py (GooseBackendTransport) live-proven end-to-end with local Ollama qwen3:8b (248 tests incl. 4 live, 2026-08-29). Remaining: a real KEYED provider (e.g. OpenRouter/Anthropic) wired through OP2's SecretsBroker (per-call injection, never stored) + a backend-role recipe stripping developer/MCP extensions + endpoint/credentials operator-supplied. Go-live AFTER OP7 (per partC: OP6 lights the T6 channel).",
         gate_or_blocker="operator-supplied.",
         source="augment/manager.py (ModelBackend); serve/deploy/operational-plane.md A5"),
    dict(id="OP7", item="Deploy + run acceptance gates", category="Operational plane",
         status="operator-OOB", priority="P2",
         description="Deploy to a non-prod target and run the gate battery; a gate is 'green' only with a captured on-target transcript (a clean run is well-formed, not proof).",
         remaining_work="Reference now exists: a consolidated 13-gate acceptance battery (serve/deploy/acceptance_battery.py; green only with a captured on-target transcript; 0 green in-session by design, 15 tests) + deploy runbook. Remaining: deploy to non-prod + run the battery capturing on-target transcripts.",
         gate_or_blocker="@security clearance (C-5) before go-live (A7).",
         source="serve/deploy/README.md; serve/deploy/operational-plane.md A7"),
    dict(id="SC1", item="Supply-chain integrity", category="Operational plane",
         status="build-required", priority="P2",
         description="Dependency pinning + attestation for the wasm runtime, the build toolchain, and the model backend.",
         remaining_work="Reference now exists: a hash-pin manifest + fail-closed verify_pins + an UNSIGNED attestation shape (scripts/supply_chain_pins.py, docs/supply-chain-pins.example.json, 15 tests). Remaining: real signing/attestation (keys, custody, transparency log) stays operator-OOB.",
         gate_or_blocker="-",
         source="readiness section 3I; scripts/supply_chain_pins.py"),
    dict(id="GV1", item="Activate decision-signing + close fail-open guard paths", category="Governance / security",
         status="done (activated 2026-08-30, dev)", priority="P1",
         description="Decision-signing is ACTIVE (dev, macOS Keychain lane). Both fail-open guard paths are closed: guard (a) enforce_decision_signing / references-renamed, and guard (b) the constitutional PreToolUse gate on internal error.",
         remaining_work="DONE (2026-08-30): guard (a) CI-invokable fail-closed (scripts/check_signing_governance.py, 5 tests); guard (b) hardened live hook INSTALLED (scripts/constitutional-gate.live-dropin.py, crash->ask, 5 tests); operator sealed an HMAC key in Keychain, authored SIGNED C-5 rows (references/security-decisions.log.csv), and applied the upstream agentteams absent-fail-closed patch. Gate verified 7/7. PRODUCTION note (not a reopen): a production deployment re-does custody via the shared Linux systemd-creds/TPM2 seal (the Keychain lane is dev).",
         gate_or_blocker="ACTIVATED; C-5 rows now signed. Production custody is systemd-creds/TPM2 on a real host.",
         source="readiness section 3J + section 4; serve/deploy/operational-plane.md; metaplan ledger A-security-gate"),
    dict(id="RB1", item="In-wasm SES deny-probe", category="Runtime boundary",
         status="evidence-recorded (PASS 2026-08-30)", priority="P1",
         description="Confirm the SES boundary actually DENIES from inside the wasm component. lockdown() running inside StarlingMonkey is affirmed; the deny-side is now SHOWN in-component (was node/V8 only).",
         remaining_work="DONE (2026-08-30): built + ran the deny-probe inside the StarlingMonkey wasm component on macOS — VERDICT PASS, all three escapes (ambient-authority, frozen-intrinsic, backend-reach) DENIED in-component. Artifacts: wasm/endojs/probe-entry.mjs, serve/deploy/denyprobe/{run-denyprobe.sh,deny_probe.mjs,denyprobe-verdict.json}, transcript serve/deploy/transcripts/local/2026-08-30-rb1-denyprobe-inwasm-mac.txt; recorded in G-validation-evidence.md + SKELETON S6.4. WELL-FORMED evidence, not total-containment proof; closes ONLY the B2.1 gap (T6/host-as-TCB stay bounded).",
         gate_or_blocker="-",
         source="handbook SKELETON S6.4; Projects/CapabilityArchitecture/development/G-validation-evidence.md; metaplan ledger C1"),
    dict(id="RB2", item="Alert-rules live binding", category="Runtime boundary / ops",
         status="pending", priority="P2",
         description="Bind the in-session residual alert rules to live telemetry so DLP/rate/injection/anomaly events actually fire.",
         remaining_work="Reference now exists: an AlertBinder binding OP5's AlertRule defs onto an injected source+sink (serve/deploy/alert_binding.py, 14 tests). Remaining: the LIVE binding onto a deployed OP5 collector (operator-OOB).",
         gate_or_blocker="rides on OP5 telemetry.",
         source="metaplan ledger B5"),
    dict(id="PE1", item="Portable policy-token engine", category="Policy layer",
         status="design-only - HARD STOP (gated)", priority="Gated",
         description="A portable Biscuit/Datalog caveat-token engine + a G2 termination proof, for cross-language delegation beyond the shipped finite caveat vocabulary. The enforcement logic that ships (augment/) is NOT part of this hold.",
         remaining_work="Do NOT build without a recorded gate-lift. The design dossier + UNSIGNED sanction request exist; no engine code was written.",
         gate_or_blocker="HARD STOP - recorded @security gate-lift required before any build.",
         source="docs/specs/policy-engine-dossier.md; handbook SKELETON S6.5"),
    dict(id="R1", item="T6 - exfiltration via the LLM endpoint", category="Permanent residual",
         status="bounded, never closed (permanent)", priority="Ongoing",
         description="The one sanctioned egress is a bidirectional channel: an adversarial agent can encode data into the prompts/tool-args it sends and read it back from responses. The four layers cannot remove this channel.",
         remaining_work="Not a build-to-finish item: keep the channel bounded (DLP/rate/size/OWASP-LLM) and monitored, and re-affirm the permanent status each release. It is never marked finished.",
         gate_or_blocker="register invariant: never downgraded off the register.",
         source="docs/residuals-register.md R1; readiness section 4"),
    dict(id="R2", item="host-as-TCB - the trusted host is the trust root", category="Permanent residual",
         status="bounded, never closed (permanent)", priority="Ongoing",
         description="Every layer is instantiated and wired by the host; a mis-wired or compromised host defeats all of them. Confinement is always relative to a trust root.",
         remaining_work="Not a build-to-finish item: minimize the TCB, verify the wiring, and monitor boundary-config integrity. The trust root is never removed, only made small and watched.",
         gate_or_blocker="register invariant: never downgraded off the register.",
         source="docs/residuals-register.md R2; docs/specs/host-tcb-hardening.spec.md; readiness section 4"),
    dict(id="HK1", item="HTTPS remote / push path", category="Housekeeping",
         status="operator-OOB (minor)", priority="P3",
         description="The 'origin' remote is SSH, which this sandbox blocks; pushes currently succeed only via an explicit HTTPS URL.",
         remaining_work="Add an origin-https remote so routine pushes need no full URL. The sandbox denies .git/config writes, so this is an operator step.",
         gate_or_blocker="sandbox denies .git/config write.",
         source="metaplan ledger D1"),
    dict(id="HK2", item="Branch hygiene", category="Housekeeping",
         status="operator-OOB", priority="P3",
         description="About nine local feature branches; stale ones want a per-branch merged-check and archive.",
         remaining_work="Run a per-branch merged-check and archive/delete only merged branches.",
         gate_or_blocker="no branch delete without a merged-check.",
         source="metaplan ledger D2"),
    dict(id="HK3", item="gh CLI re-auth", category="Housekeeping",
         status="operator-OOB", priority="P3",
         description="The gh keyring token is invalid, so gh / api.github.com operations fail (git over HTTPS still works).",
         remaining_work="Operator re-authenticates the gh CLI.",
         gate_or_blocker="operator action.",
         source="metaplan ledger D4-ghauth"),
]


def write_csv():
    with open(CSV_PATH, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, quoting=csv.QUOTE_ALL)
        w.writeheader()
        for r in ROWS:
            w.writerow(r)


def md_escape(s):
    return str(s).replace("|", "\\|")


def render_table(cols, headers):
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in ROWS:
        lines.append("| " + " | ".join(md_escape(r[c]) for c in cols) + " |")
    return "\n".join(lines)


cat_counts = Counter(r["category"] for r in ROWS)


def bucket(r):
    """Mutually-exclusive status family so the summary sums to len(ROWS)."""
    s, cat, prio = r["status"], r["category"], r["priority"]
    if cat == "Permanent residual":
        return "permanent"
    if prio == "Gated":
        return "gated"
    # A finished item that has been evidenced on-target (e.g. GV1 activated, RB1 deny-side shown).
    # PRECISE match (a status STARTING with done/verified/complete, or carrying evidence-recorded/
    # activated) so a substring like "build-required (app-tier reference done)" is NOT mis-bucketed here.
    if s.startswith(("done", "verified", "complete")) or "evidence-recorded" in s or "activated" in s:
        return "completed"
    if "operator-OOB" in s:
        return "operator-OOB"
    if "build-required" in s:
        return "build-required"
    if "pending" in s:
        return "pending"
    if "design" in s:
        return "design-level"
    return "other"


buckets = Counter(bucket(r) for r in ROWS)
assert sum(buckets.values()) == len(ROWS), (dict(buckets), len(ROWS))
build_required = buckets["build-required"]
oob = buckets["operator-OOB"]
permanent = buckets["permanent"]
gated = buckets["gated"]
pending = buckets["pending"]
design_level = buckets["design-level"]
completed = buckets["completed"]

TABLE_COLS = ["id", "item", "category", "status", "priority", "description", "remaining_work", "gate_or_blocker"]
TABLE_HEADERS = ["ID", "Item", "Category", "Status", "Prio", "Description", "Remaining work", "Gate / blocker"]

REPORT = f"""# Remaining Development Items - baseAgent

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

- **{len(ROWS)} items** across {len(cat_counts)} categories.
- By status family (sums to {len(ROWS)}): **{build_required} build-required** - **{oob} operator-OOB**
  - **{pending} pending-evidence** - **{design_level} design-level** - **{gated} gated (HARD STOP)** -
  **{completed} completed** - **{permanent} permanent residuals** (monitor, not develop).
- Priority: **P1** = highest safety per unit effort (do first); **P2** = core service plumbing;
  **P3** = housekeeping / operator-supplied; **Gated** / **Ongoing** as marked.

By category: {", ".join(f"{k} ({v})" for k, v in cat_counts.items())}.

## The items

{render_table(TABLE_COLS, TABLE_HEADERS)}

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
"""


def write_md():
    with open(MD_PATH, "w") as f:
        f.write(REPORT)


write_csv()
write_md()
print(f"wrote {CSV_PATH}")
print(f"wrote {MD_PATH}")
print(f"rows={len(ROWS)} build_required={build_required} oob={oob} gated={gated} permanent={permanent}")
print("categories:", dict(cat_counts))
