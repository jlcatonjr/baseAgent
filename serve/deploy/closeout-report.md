# Work-session closeout — remaining open items + per-item remediation plans (2026-08-29, audited + revised)

*Closeout of the modeling→production workflow. Enumerates every remaining open item **of the serve/deploy
operational plane** (GV1-governance items such as manager revocation/budget persistence, B6.4, are
tracked separately in `docs/open-items-*.md` and out of scope here), a remediation plan for each, and
what is implemented now vs what stays operator-OOB. Legend: **🛠 in-repo** (implementable in this
session) · **⛔ operator-OOB** (needs the Linux target + root and/or custody key + a recorded C-5
clearance; this session's sandbox blocks SSH + VBox IPC) · **♾ permanent residual** · **🚫 HARD STOP**
(guarded).*

## 1. Session outcome (what closed)

- Handbook (4 editions, skeleton-projected) + benchmarks + `augment/` logic tier — done, tested.
- `serve/` app-tier host (store/egress/limits/tenancy/audit) — done, tested.
- **wasmtime item 1 (component under wasmtime + mediation) and item 2 (fuel/memory resource limits)** —
  exercised this session via cargo+wasmtime (OOB build; `component-host/` is a cargo project **not
  covered by the pytest suite**). **Layer-C OS sandbox 4/4 + end-to-end composition** — captured on the
  real Linux VM, and (2026-08-30) **signed + committed**: the public key is committed and the 11 captured
  transcripts are Ed25519-signed, bound to recorded clearance `2026-08-30T22:37:22Z`. **The signed
  acceptance battery is now 12/13 green, clearance-bound** (TEL captured + signed 2026-08-31; only G4
  record-only stays not-green; a wrong clearance id → 0/13, so the binding is real).
- Operational-plane reference (egress proxy, supervisor, secrets, alert binder, telemetry, acceptance
  battery) + runbooks + on-target scripts — built.
- **Code review + P1 remediation** (findings #1–#8): P1.2–P1.5 and P1.1 verify-side + signing CLI — done,
  tested.

## 2. Remaining open items

| # | Item | Current state | Remaining work | Type |
|---|---|---|---|---|
| O1 | **P1.1 transcript signing** | ✅ **DONE** — verify-side + CLI + public key committed + on-target transcripts signed & bound to clearance `2026-08-30T22:37:22Z` (signed battery 12/13 clearance-bound after TEL, `f53ed27`) | none (a *dedicated* clearance is optional — see note) | ✅ |
| O2 | **TEL — telemetry live-export gate** | ✅ **DONE** — real socket sink (`ledger_sink.py`) + capture driver (`tel_capture.py`); captured on testLinux 2026-08-31, signed + clearance-bound; battery 12/13 (`f53ed27`) | none | ✅ |
| O3 | **Real per-tenant isolation** | `FakeProvisioner` ✅ + seam + **tested argv builders + dry-run `SystemdWasmtimeProvisioner` ✅** (this closeout) | run with `execute=True` on a rooted target (systemd + root) | 🛠 argv/dry-run · ⛔ exec |
| O4 | **Egress plane in force + secrets broker** | reference (`egress_reference`, `egress_proxy`) + `egress-netns-wiring.sh` + `secrets.py` broker | nftables/netns `deny network*` in force + a real secrets provider (Vault/systemd-creds) on target | ⛔ |
| O5 | **Capture remaining signed transcripts** | unsigned transcripts exist (dev-only) | re-capture on target under C-5; sign each with the custody key (via O1's CLI) → signed battery greens | ⛔ |
| O6 | **Deploy to `prod`** | gated | only after all gates green-signed + residuals register intact; never build/test on prod | ⛔ |
| O7 | **G4 key-isolation** | record-only ✅ | address-space exclusion (W8) needs Layer B/C — keep record-only, do not promote | ♾/⛔ |
| O8 | **Biscuit/Datalog policy engine** | design-only | **do not build** (HARD STOP, docs 06/07/13) | 🚫 |
| O9 | **T6 · host-as-TCB** | bounded/acknowledged; CI guard **already wired** (`tests/test_no_closed_residual.py`, 5 tests) | never close — keep the guard green | ♾ (no action) |
| O10 | **Alert-binder RB2** (thresholds + live eval) | reference binder ✅ (out-of-order fixed, P1.3) | replace placeholder thresholds with the operator's real SLOs + live rule evaluation on a real collector | ⛔ (SLO/deploy input; not a value I can invent) |
| — | **component-host** | builds+runs under wasmtime (verified this session) | it is a cargo project **not covered by the pytest suite** — its gate is cargo+wasmtime / OOB | ⛔ (build/run) |

## 3. Per-item remediation plan

- **O1 (✅ CLI · ⛔ key/exec):** `serve/deploy/sign_transcript.py` **IMPLEMENTED** — reads the Ed25519
  private key from a **FILE PATH** (never on argv; env fallback read once, never logged), uses a **CSPRNG
  nonce** (`secrets.token_hex`), requires a **non-empty clearance-id**, is **fail-closed** on any bad
  input (missing/empty/invalid key, missing transcript, empty clearance, existing sidecar without
  `--force`), **never prints the key**, and reuses `transcript_signing.sign_transcript` (no crypto
  reimplemented). Tested (`tests/test_sign_transcript.py`, 8 tests). Remaining ⛔: the operator runs it on
  target with the real custody key and commits the public key.
- **O2 (⛔):** the exporter logic + fail-closed cursor are done and tested; the remaining step is a real
  sink on target + capturing the signed `tel-ledger-export-live.transcript`. No new in-repo code.
- **O3 (🛠 argv/dry-run · ⛔ exec):** shipped pure, unit-tested argv builders (`systemd_wasmtime_argv`,
  `netns_add_argv`, `netns_del_argv`) + a real `SystemdWasmtimeProvisioner` whose default `execute=False`
  is a **dry-run that records the exact argv** it would run — so the commands are now locked + tested
  code, not docstring prose that can drift. The ONLY OOB path is `runner(argv)` under `execute=True`
  (root + systemd on target). Tested (`tests/test_supervisor.py`: argv exactness, dry-run never shells
  out, `execute=True` invokes the runner, and a supervisor end-to-end drive).
- **O4 (⛔):** reference control point + wiring script exist; on-target execution (nftables/netns + real
  secrets provider) is the operator step (`egress-apply-runbook.md`, `gv1-op2-custody-runbook.md`).
- **O5 (⛔):** operator re-captures + signs via O1's CLI; then `battery_with_signed_transcripts` greens on
  real signed evidence. No in-repo code.
- **O6 (⛔):** `deploy-runbook.md` + the C-5 clearance flow; operator only.
- **O7 (♾/⛔):** keep record-only; no change.
- **O8 (🚫):** no action — guarded.
- **O9 (♾, no action):** already wired + tested — `tests/test_no_closed_residual.py` (5 tests) runs
  `scripts/check_no_closed_residual.py` over the corpus + self-test + synthetic closure-claim catches; no
  remaining in-repo work.
- **O10 (⛔):** the alert-binder's out-of-order bug is fixed (P1.3); the remaining work — real threshold
  values (the operator's SLOs, not values I can invent) + live rule evaluation against a running
  collector — is deployment input / OOB. The placeholder thresholds in `default_alert_rules` are already
  marked as such.

## 4. Implemented in this closeout (in-repo)

- **O1 — `serve/deploy/sign_transcript.py`** (hardened operator signing CLI) + `tests/test_sign_transcript.py` (8) — the last in-repo surface of P1.1.
- **O3 — argv builders (`systemd_wasmtime_argv`, `netns_add/del_argv`) + dry-run `SystemdWasmtimeProvisioner`** in `supervisor.py` + `tests/test_supervisor.py` additions — locks the on-target commands as tested code; only `execute=True` shells out (OOB).

**Already complete (no action this closeout):** O9 CI residual-guard (`tests/test_no_closed_residual.py`, 5 tests).

Everything else (O2, O4–O6, O10) is operator-OOB execution/input against artifacts that already exist;
O7/O8 need no build.

## 5. Honest bottom line

The **in-repo workflow is complete**: every capability is implemented + tested in-sandbox or captured on
the real VM, the review findings are remediated, and P1.1's verify-side + signing CLI **provide the last
in-repo surface**, and the evidence root is now **closed for the captured gates**: the public key is
committed and the 12 captured transcripts are signed + bound to a recorded clearance (**signed battery
12/13 clearance-bound**, `f53ed27`; the binding is to the OP1 egress clearance `2026-08-30T22:37:22Z` —
the "one clearance" chosen, since the dedicated-decision step fail-closed without a key in env). O1 and
O2 (TEL) are now **done on target**. What remains (O4–O6, O10) is **on-target execution/input under a
recorded C-5 clearance** — which this session's sandbox cannot perform (SSH + VBox IPC denied) — plus the
permanent residuals (O7/O9) and the HARD STOP (O8). No item is left silently open; each is either done,
an explicit operator step with a ready artifact, or a permanent/guarded non-goal.
