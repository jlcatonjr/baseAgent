# baseAgent P1 Critical-Path Closeout — Progress & Remaining Work (2026-08-30)

**Scope.** This report records the completion of the three P1 critical-path items identified in
[`open-items-2026-08-30.md`](open-items-2026-08-30.md), the verification behind each, and the work that
genuinely remains. It is a status record, not a claim of production-readiness. The two permanent
architectural ceilings — **T6** (exfiltration through the sanctioned LLM endpoint) and **host-as-TCB** —
stay ⛔ *bounded, never closed*, on every host.

**One-line status.** The three P1 **evidence gaps** from `open-items-2026-08-30.md` are closed: **GV1**
decision-signing is activated (dev lane), **RB1** the in-wasm SES deny-probe passed, and **OP1** egress
gates are green on-target. Full test suite **273 passed** (4 live-Ollama deselected; count per
`workSummaries/daily/2026-08-30.md`); the never-closed-residual lint is green. **Note on priority:** the
generated register (`remaining-development-items.csv`) still ranks the **deployed OP1 proxy** and the
**real OP2 credential** as **P1 build-required** — what closed is their *evidence* on a dev VM, not their
production go-live (see §3). The P1 *implementation* is committed and pushed to `main` (`02cb1f6`); this
report and the tracking-doc updates land in a follow-up commit.

---

## 1. What was completed (the three P1 evidence gaps)

*GV1 and RB1 are finished items; OP1 below is the egress **evidence** on a dev VM — the OP1/OP2 items
themselves stay P1 `build-required` in the register until production go-live (§3).*

### GV1 — decision-signing activated + both fail-open guard paths closed
Decision-signing now enforces: an unsigned, wrong-signature, or non-roster authorizing row is refused by
the installed agentteams gate (verified **7/7**). Delivered:

- **Guard (a)** `scripts/check_signing_governance.py` — a CI/preflight check that fails **closed** when a
  governed workspace has stopped enforcing (exit 3 if the switch is absent, 4 if it reads false); 5
  hermetic tests.
- **Guard (b)** `scripts/constitutional-gate.live-dropin.py` — the hardened live PreToolUse hook that
  converts a crash to **ask**, never a silent allow, with the verdict logic otherwise identical to the
  original; 5 tests. The operator installed it over `.claude/hooks/constitutional-gate.py` and restarted.
- `scripts/append_signed_decision.py` (+4 tests) — operator helper that mints a **signed** ledger row via
  agentteams `sign_decision_row`, key injected per-command, fail-closed, never echoing the key.
- `scripts/gv1_activate.sh` — guided operator activator (seal → sign → swap → verify).
- The durable upstream `agentteams` "absent → fail-closed" patch was applied and tested (handoff:
  `tmp/by-week/2026-W35/handoff/apply-agentteams-failclosed-patch.sh`).

**Evidence.** `serve/deploy/transcripts/local/2026-08-30-gv1-verify-mac.txt`; the GV1 activation row plus
the two other signed C-5 rows GV1's active signing enabled — three signed rows total in
`references/security-decisions.log.csv` (Seatbelt, GV1, OP1).

**Honest scope.** This is the **macOS Keychain dev lane**. A production deployment re-does custody via the
shared Linux systemd-creds/TPM2 seal (which seals the GV1 key and the OP2 credential in one pass). This
does not remove the secret from the agent's address space (W8) and does not close host-as-TCB.

### RB1 — in-wasm SES deny-probe: PASS (deny-side shown in-component)
The SES boundary was shown to **deny** a forbidden capability access from *inside* the StarlingMonkey
wasm component, not merely under node/V8 — the one genuine confinement *evidence gap*.

| Probe | Attempt from in-guest code | Observed |
|---|---|---|
| P1 ambient-authority | reach `process` / `fetch` | **DENY** (absent) |
| P2 frozen-intrinsic | pollute `Object.prototype` | **DENY** (throws post-`lockdown()`) |
| P3 backend-reach | BFS the imports surface for the backend | **DENY** (unreachable) |

Delivered: `wasm/endojs/probe-entry.mjs` (eval-free, component-realm, returns the `{P1,P2,P3}` object —
not a bare boolean the harness would misread) + a static shape guard test; the build recipe fixed for the
current toolchain (`jco componentize --bundle`, `jco transpile --map` to `wasm/endojs/probe-host-shims/*`,
`@bytecodealliance/preview2-shim`); the runner and provisioner (`serve/deploy/denyprobe/run-denyprobe.sh`,
`provision-and-run.sh`).

**Evidence.** Verdict `serve/deploy/denyprobe/denyprobe-verdict.json`; transcript
`serve/deploy/transcripts/local/2026-08-30-rb1-denyprobe-inwasm-mac.txt`; recorded in
`Projects/CapabilityArchitecture/development/G-validation-evidence.md` and handbook SKELETON **S6.4**.

**Honest scope.** A clean run is **well-formed evidence**, not total-containment proof. It closes only the
B2.1 evidence gap. A FAIL/UNSUPPORTED would have been a valid finding, not a failure. "In-component" here
means the componentized StarlingMonkey guest run on a Node build host (jco-transpiled) — it is **not** the
production `wasmtime` runtime, which is a separate boundary. T6 and host-as-TCB are unaffected.

### OP1 — egress boundary gates green on-target (Lima VM), under a signed C-5
On the `baseagent-vm` Lima VM (Ubuntu 25.10, kernel 6.17.0-40, aarch64), the egress acceptance gates
passed **3/0** inside a rootless network namespace:

- **G1** deny-by-default — a non-proxy host connection fails.
- **G2** sole-proxy-egress — only the loopback proxy is reachable.
- **G3** egress controls — allowlist + DLP + size + rate all enforce.

Delivered: a non-applying `--check` readiness preflight in `egress-netns-wiring.sh` (+5 tests); the
operator drivers `serve/deploy/op1-op2-golive.sh` and `serve/deploy/op1-op2-golive-lima.sh`; the in-repo
VM config `serve/deploy/lima-baseagent-vm.yaml`. A **signed C-5** authorizing the on-target run is in the
ledger (signature `5246347c`).

**Evidence.** `serve/deploy/transcripts/local/2026-08-30-op1-egress-lima.txt`.

**Honest scope.** This closes the OP1 **egress-boundary evidence** to the achievable dev-VM ceiling. It is
**not** the full production go-live (see §3). T6 stays bounded, never closed.

---

## 2. Verification

- **Tests:** `pytest -m "not live"` → **273 passed** (244 baseline + 29 added this cycle; 4 live-Ollama
  tests deselected as they need a running model). New suites: `test_check_signing_governance`,
  `test_live_dropin_hook`, `test_append_signed_decision`, `test_egress_preflight`, `test_probe_entry_shape`,
  `test_denyprobe_runner`.
- **Residual lint:** `scripts/check_no_closed_residual.py` green — no document attaches a closure-family
  word to T6 or host-as-TCB.
- **Registers regenerate cleanly:** `scripts/gen_remaining_items.py` (GV1 → completed, RB1 → evidence-recorded).
- **Git:** the P1 implementation is committed and pushed to `main` (`02cb1f6`); `origin/main` updated.
  This report + the tracking-doc updates follow in a subsequent commit. `.env` is gitignored
  (`.gitignore:82`); a `git log --all -- .env` check found no occurrence, i.e. it was never committed.

---

## 3. Remaining work

None of the below is new security *capability* — it is production service build-out plus two permanent
ceilings. **Priority caveat:** the generated register keeps the **deployed OP1 proxy** and the **real OP2
credential** at **P1 `build-required`** (they bound residual T6 and exclude the credential from the
agent). What this report closed is their **P1 evidence** on a dev VM; their production go-live stays P1.

### Still P1 in the register (production go-live of the security-bearing controls)
| ID | Item | Why remaining |
|---|---|---|
| OP1 (prod) / OP2 | Deployed forward-proxy *service* + real nftables `--apply`; real OP2 backend credential | Needs a real host + operator-supplied credential sealed via shared systemd-creds/TPM2. A dev-VM increment is available: `op1-op2-golive-lima.sh nft-apply`. |

### P2/P3 — operational plumbing
| ID | Item | Why remaining |
|---|---|---|
| OP6 | Real LLM backend go-live (provider + transport built; endpoint + credentials pending) | Operator-supplied (P3). |
| OP4 | Multi-tenant orchestration (`SystemdWasmtimeProvisioner`) | The linchpin for true per-tenant isolation; partC orders it before OP1/OP2 production go-live. |
| OP3 | Request gateway — real network server + IdP + distributed quotas | Reference built; operator infra. |
| OP5 / RB2 | Telemetry export to a real OTel/SIEM sink + live alert binding | Reference built; needs a deployed collector. |
| SC1 | Supply-chain signing/attestation (keys, custody, transparency log) | Hash-pin manifest + verify done; real signing operator-OOB. |
| OP7 | Deploy + run the full acceptance battery to 12–13/13 on a non-prod target | Needs the deployment; TEL + EG-G4 cap the reachable score. |
| B4.2 | Replace placeholder alert thresholds; evaluate rules live | Rides on OP5. |

### Gated (HARD STOP)
- **PE1 / B2.2** — the portable Biscuit/Datalog policy-token engine + G2 termination proof. No engine
  code may be written without a recorded `@security` gate-lift.

### Permanent residuals (monitor, never finish)
- **R1 / T6** — the one sanctioned LLM endpoint is a bidirectional channel; bounded by DLP/rate/size/
  OWASP-LLM screening and telemetry, never closed.
- **R2 / host-as-TCB** — every layer is instantiated by the host; the trust root is minimized and its
  wiring verified, never removed.

### Housekeeping
- HK1 HTTPS push remote (the SSH remote is sandbox-blocked; pushes use an explicit HTTPS URL).
- HK2 branch hygiene (stale feature branches); HK3 `gh` CLI re-auth.
- The ResearchTeam-infrastructure branches (retrieval surfaces, citation audit, agentteams sync, handbook)
  carry their own lower-priority backlogs — see `open-items-2026-08-30.md` Group II.

---

## 4. Bottom line

The three P1 **evidence gaps** — the ones that actually gated a defensible security posture — are closed
and evidenced: governance signing is live, the confinement deny-side is shown in-component, and the egress
boundary is green on a real Linux kernel under a signed clearance. What remains is production-deployment
engineering — including the **P1 production go-live of OP1/OP2** (a real multi-tenant host, real
credentials, the deployed proxy) that the register still tracks — plus the P2/P3 operational plane and the
two ceilings designed to be monitored rather than eliminated. baseAgent's *modeling medium* remains
finished and safe; its *secure-production medium* has the three P1 evidence gaps closed, with the
operational plane (and OP1/OP2's production go-live) as the remaining build-out.

---

## Audit trail

This report was audited by `@adversarial` (overclaim check) and `@conflict-auditor` (cross-document
consistency) on 2026-08-30, and revised:
- **P1 wording** — "the P1 critical path is closed" was scoped to "the three P1 *evidence gaps*"; the
  report no longer implies OP1/OP2 are done, and states plainly that the deployed OP1 proxy + real OP2
  credential stay **P1 `build-required`** in the generated register.
- **Register bug fixed** — the generator mis-bucketed OP5 ("…reference done") into the completed family;
  `scripts/gen_remaining_items.py` `bucket()` now matches completed statuses precisely, so the summary
  tally (6 build-required / 2 completed) matches the row statuses.
- **GV1 evidence** — clarified that of the three signed ledger rows, one is the GV1 activation row; all
  three are products of GV1 signing being active.
- **RB1 scope** — added that "in-component" means the StarlingMonkey guest on a Node build host, **not**
  the production `wasmtime` runtime.
- **OP6** added to the remaining-work set; git claim softened to what is checkable.
Both audits confirmed the report attaches no closure-family wording to a residual, and the T6 /
host-as-TCB ⛔ "bounded, never closed" framing holds throughout.
