# Next steps — from the operational-plane code review (2026-08-29, audited + revised)

*Proposed, prioritized next steps derived from the review of the new `serve/deploy` operational code,
then adversarially audited and revised. Status legend: **🛠 in-repo fix** (doable in-session, no target) ·
**⛔ operator-OOB** (needs the Linux target + root + a recorded C-5 clearance) · **🚫 HARD STOP**
(guarded; do not build) · **♾ permanent residual** (design around; never claim closed). Nothing here
proposes closing T6 or the host-as-TCB.*

## 0. Where things stand (recap)

Review verdict: the new operational code is honest and fail-closed throughout; **no overclaim** found;
suite **273 passed / 4 skipped**; the acceptance battery reports **11/13 green backed by real on-target
transcripts** (testLinux + Lima), **0 green in-session by design**, with G4 (key-isolation, record-only)
and telemetry (no transcript yet) honestly *not* green. Findings are hardening + a few correctness
edges — not a red state. Files reviewed: `serve/secrets.py`, `serve/deploy/{egress_proxy,
egress_reference,egress_gate_runner,acceptance_battery,supervisor,alert_binding}.py` — `egress_proxy.py`
and `egress_gate_runner.py` were **clean** (honest headers, fail-closed, runtime-built DLP fixture);
findings came from the other five.

## 1. Priority 1 — remediate the review findings

### P1.1 — Make the acceptance-battery evidence root tamper-evident (finding #1, MEDIUM)
Today "green" trusts a committed plaintext transcript checked by a substring marker — forgeable.
**Design correction (from the audit):** GV1's signing is **HMAC (symmetric)**, so it *cannot* be reused
here — an in-repo verifier would need the custody key, and committing that key re-opens the exact hole.
The honest fix is a **new asymmetric-signature path**: the operator's private key (in custody, on
target) signs each captured transcript; a **committed public key** lets `recorded_probes` verify
in-repo. The signed payload must commit the **transcript hash + the C-5 clearance id + a nonce**, so a
signature binds a specific capture to a specific recorded clearance.
- **Honest limit:** a valid signature proves the transcript is an **authentic, unaltered capture of a
  past on-target run** — it does **NOT** re-verify that the property holds now; re-holding still needs a
  fresh on-target run. Signing ≠ re-verification.
- **Type/effort:** 🛠 (verify side, *only under the asymmetric redesign*) + ⛔ (signing on target with the
  custody key). This is a **design change**, not a cheap reuse — scope it as such.
- **Status (2026-08-29): verify-side IMPLEMENTED.** `serve/deploy/transcript_signing.py` (Ed25519,
  fail-closed) + `acceptance_battery.signed_recorded_probes` / `battery_with_signed_transcripts` +
  `tests/test_transcript_signing.py` (9 tests: valid verifies; altered transcript / tampered sig / wrong
  key / clearance mismatch / missing sidecar all fail; a forged marker without a signature no longer
  greens). **Completed 2026-08-30:** the public key is committed and the 11 transcripts are signed +
  bound to clearance `2026-08-30T22:37:22Z` — with TEL captured + signed on target (2026-08-31) the
  signed path is now **12/13 green, clearance-bound**
  (`249cec8`); `recorded_probes` is retained but relabeled **UNSIGNED / dev-only (forgeable)**. The
  operator committed the public key to `serve/deploy/keys/` and signed the
  captured transcripts on target with the custody private key (see `serve/deploy/keys/README.md`).

### P1.2 — Concurrency-safe credential injection (finding #2, MEDIUM)
`BrokeredBackend.answer()` (`serve/secrets.py`) default path does `inner.set_credential(secret)` then
`inner.answer(prompt)` — a TOCTOU on a *shared* inner backend. Make the per-call
`auth(inner, prompt, secret)` path (stateless, safe) the documented default; deprecate the
`set_credential`→`answer` hook for concurrent use; add a concurrency test.
- **Scope note (audit):** in the target architecture (P3.1 — one wasmtime process per tenant, each with
  its own backend + its own `secret_id`) cross-tenant bleed cannot cross the process boundary, and
  intra-tenant calls share one secret. The real exposure is narrow: a **single shared
  `BrokeredBackend`/inner handling concurrent *different* secrets in one process.** Keep at MEDIUM — a
  latent hazard to fix before any shared-process deployment, not a live multi-tenant breach. Type: 🛠.

### P1.3 — Out-of-order alert window (finding #3, LOW-MED) · 🛠
`AlertBinder` (`serve/deploy/alert_binding.py`) prunes its sliding window assuming in-order `ts`; real
collectors deliver out-of-order and can evict a still-in-window observation. Sort-by-ts (or a
time-indexed structure) before aggregation; add an out-of-order test.

### P1.4 — Honesty / hygiene batch (findings #4–#8, LOW) · 🛠
Fix the stale `battery_with_recorded_transcripts` docstring (says "3 egress + 4 Layer-C"; actually wires
11 → understates); reconcile the README "run 2026-08-28" vs transcripts "2026-08-29" date drift; add a
public `MultiTenantHost.deregister(tenant)` and drop `supervisor._deregister_from_host`'s `_hosts`
private poke; document or split `EgressGuard.allow()`'s rate-token side-effect; de-duplicate
`recorded_probes`/`lima_recorded_probes` into one parameterized helper.

### P1.5 — Keep the suite green + land the new tests (ADD, from the audit) · 🛠
P1.2/P1.3 add tests and P1.4 rewrites `recorded_probes`/dedup (regression risk against
`tests/test_acceptance_battery.py`). Required by the fail-closed ethos: after the P1 batch, **run the
full suite, confirm still-green, and land the new concurrency + out-of-order tests in CI.**

## 2. Priority 2 — complete the in-repo operational plane

| # | Step | Type | Notes |
|---|---|---|---|
| P2.1 | **Telemetry live-export gate (TEL).** Wire `LedgerExporter` (`serve/telemetry.py`) to a real sink to move `TEL-ledger-export-live` pending → green. | 🛠 (logic; at-least-once/fail-closed already designed) + ⛔ (real sink) | |
| P2.2 | **G4 key-isolation stays record-only** — the true "secret not in the agent's address space" guarantee is OP2/W8 and depends on the WASM/OS boundary. Keep it *not-green* and recorded; do not promote. | ♾/⛔ | correctly excluded today |
| P2.3 | **Residual guard in CI** — ensure `scripts/check_no_closed_residual.py` runs in the suite so no doc flips T6/host-TCB to "closed." | 🛠 | preserves the honesty invariant |
| P2.4 | **`component-host` is OOB, not suite-covered.** It lives at `serve/deploy/component-host/` (real, builds+runs under wasmtime — verified this session), but it is a **cargo project not exercised by the 273-test pytest suite**. Note this so no one assumes the pytest green covers the wasmtime host; its gate is on-target/OOB (cargo + wasmtime). | ⛔ (build/run) | |

## 3. Priority 3 — on-target / operator-OOB (the real deployment)

| # | Step | Type |
|---|---|---|
| P3.1 | Swap `FakeProvisioner` → **`SystemdWasmtimeProvisioner`**: one sandboxed wasmtime process per tenant (netns + cgroup) via the proven `linux-e2e` recipe — where real multi-tenant isolation enters. | ⛔ (root, on target, C-5-gated) |
| P3.2 | Stand up the **egress plane in force**: nftables/netns `deny network*` except the proxy; the proxy as sole egress with DLP/rate/size; **secrets broker** (Vault / systemd-creds) holding the API key. | ⛔ |
| P3.3 | Capture the **remaining on-target transcripts** (TEL, re-runs) under a recorded C-5 clearance, **signed per P1.1**; re-run the battery → target all-green-except-permanent. | ⛔ |
| P3.4 | **Deploy to `prod`** only after every gate is green (signed) and the residuals register is intact. Never build/test on `prod`. | ⛔ |

## 4. Do-not-do (guarded / permanent)

- **🚫 Biscuit/Datalog policy engine** (item 6) — HARD STOP (docs 06/07/13). Do not build unless the operator explicitly lifts the gate.
- **♾ T6** (exfiltration through the sanctioned LLM endpoint) — bounded by DLP/rate/injection screening, **never closed**.
- **♾ host-as-TCB** — a mis-wired/compromised host defeats everything; re-affirmed, never reduced.

## 5. Recommended sequence

**P1.2 + P1.3 + P1.4 + P1.5** (fast, fully in-repo, no target — do now, keep suite green) → **P1.1**
(the asymmetric-signing redesign: verify-side in-repo, sign-side on target) → **P2.1 / P3.\*** on the
Linux target under a recorded C-5 clearance → **prod**. Everything ⛔ waits on the operator's on-target
step; nothing ⛔ is achievable in-session.

---
*Audit trail: drafted from the code review, red-teamed by an adversarial pass (2026-08-29), revised for
its blocking finding (P1.1 HMAC/asymmetric reclassification), the signing≠re-verification caveat, the
added keep-suite-green step (P1.5), the component-host OOB note (P2.4), the per-tenant mitigation scope
on P1.2, and the `serve/secrets.py` path correction.*
