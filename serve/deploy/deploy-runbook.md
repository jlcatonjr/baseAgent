# OP7 — deploy + run acceptance-gate battery runbook (operator, on-target)

> **REFERENCE / OPERATOR-RUN, NOT A DEPLOY IN-SESSION.** Every step below is **operator-OOB**: it needs
> a real non-prod target, root, a wasmtime/toolchain host, a secrets provider, and a collector this
> environment does not have. Nothing in this repo deploys anything or runs a gate — it authored this
> procedure and the consolidated battery (`serve/deploy/acceptance_battery.py`). **A clean local run is
> NOT a passed on-target battery.** In-session the battery reports every gate `pending — no transcript`;
> ZERO gates are green here, by design.
>
> **This deployment bounds T6; it never closes it.** Even with every battery gate green on target,
> exfiltration *through* the one sanctioned LLM endpoint is permanent (`docs/specs/t6-bounding.spec.md`;
> `docs/residuals-register.md` R1). **host-as-TCB** (R2) is permanent too: a mis-wired or compromised
> host defeats every layer below. Green gates shrink the channel and raise the adversary's cost; they
> remove neither the channel nor the host trust root. These two residuals are ⛔ **permanent** — never
> describe them as closed, eliminated, or resolved (`scripts/check_no_closed_residual.py` enforces this).

## What you are standing up (and proving)

Deploy the Plan-A service to a **disposable non-prod target**, then run the consolidated acceptance
battery, capturing one on-target transcript per gate. The battery
(`serve/deploy/acceptance_battery.py`) enumerates every production gate — Layer-C OS-sandbox escapes,
wasmtime resource limits, egress G1–G4, per-tenant supervisor isolation, telemetry ledger export, and
supply-chain pin verification — under one honest rule:

> **A gate is `green` ONLY with a non-empty transcript captured on a real target.** An empty transcript,
> an absent transcript, or a transcript from a local dry-run is `not-green`. No probe wired → `pending`.

Deploy to `prod` only once every gate is green on non-prod, via the recorded gate-lift + signed-decision
flow (`serve/deploy/README.md`).

## Preconditions (blocking)

| Precondition | Why | Status |
|---|---|---|
| A disposable non-prod Linux target with root | every gate is an OS/runtime escape test — run on a throwaway, NEVER on prod | operator-supplied |
| Toolchain host (`cargo`, `wasmtime`, `wasm-tools`, `bwrap`, cgroup v2) | wasmtime-limits + Layer-C gates need the real runtime + kernel features | operator-supplied |
| **`signing-active` (GV1)** | go-live clearance cannot be a *signed* decision until decision-signing is active | **BLOCKED on GV1** |
| **C-5 clearance recorded** | deploy / go-live is a privileged, destructive-on-target step; clearance precedes execution | **PROVISIONAL, operator-confirmed, unsigned** |

> **C-5 (mandatory — this is the phase's go-live item).** Record a **PROVISIONAL, UNSIGNED,
> operator-confirmed** `@security` clearance for the deploy **before** Step 2 (the first on-target
> apply). It stays PROVISIONAL until GV1's `signing-active` upgrades it to a signed clearance; the real
> go-live additionally requires that signed clearance. Do not apply without the clearance recorded.

---

## Step 0 — Supply-chain gate first (safe anywhere the artifacts are)

Verify the pinned runtime/toolchain/backend artifacts before you stand anything up.

```bash
python3 scripts/supply_chain_pins.py <pin-manifest.json>   # schema check
# then, on target, verify_pins() against the REAL on-disk artifacts and capture the transcript.
```

Capture the output as the `SC-verify-pins` transcript. A digest mismatch or an unpinned-but-present
dependency is fail-closed — **stop** if it raises. (This detects a *changed pinned artifact*; it is NOT
provenance/attestation — real signing is operator-OOB.)

## Step 1 — Record C-5 clearance (blocking)

Record the PROVISIONAL `@security` clearance for the deploy / go-live. Do not proceed without it. This
is a row in the phase step-CSV **before** any on-target apply.

## Step 2 — Apply egress netns/nftables wiring (root, real Linux) — **OOB**

Follow `serve/deploy/egress-apply-runbook.md` to install the per-tenant netns sole-egress ruleset.
Capture the four egress gate transcripts (`EG-G1`…`EG-G4`) as that runbook directs.

## Step 3 — Provision secrets + stand up per-tenant instances — **OOB**

Provision the real secrets provider (OP2) and stand up the supervisor's real
`SystemdWasmtimeProvisioner` (OP4) — one sandboxed wasmtime process per tenant, each in its own
netns + cgroup. Prove two tenants cannot reach each other's process/memory and capture the
`SV-per-tenant-isolation` transcript. (In-session the `FakeProvisioner` proves the supervisor's LOGIC
only — never isolation.)

## Step 4 — Wire telemetry export + collector — **OOB**

Point `LedgerExporter` (OP5) at the real sink/collector; drive events through the host and confirm
at-least-once, fail-closed shipping (cursor advances only over acknowledged events; an unacked tail
re-ships, never drops). Capture the `TEL-ledger-export-live` transcript. Binding AlertRule defs to live
telemetry so events fire is **RB2** (Phase 4), which rides on OP5 — out of scope here.

## Step 5 — Run the Layer-C + wasmtime-limits gates — **OOB**

```bash
bash serve/deploy/layerc-escape-tests.sh          # inside the disposable target — capture 4 transcripts
cd serve/deploy/wt-limits && CARGO_HOME=$TMPDIR/cargohome cargo run --release   # capture 2 transcripts
```

Capture the four Layer-C transcripts (`LC-T5`, `LC-T1T4`, `LC-DoS`, `LC-no-new-privs`) and the two
wasmtime-limits transcripts (`WT-fuel-runaway-trapped`, `WT-memory-bomb-contained`).

## Step 6 — Run the consolidated battery against the captured transcripts

Wire each captured transcript into its gate's probe (marking `captured_on_target=True`) and run the
battery. A gate goes `green` only if its probe reports the property held **and** its transcript is
non-empty and captured on target.

```bash
python3 -m serve.deploy.acceptance_battery        # in-session: every gate `pending — no transcript`
```

The in-session invocation always reports **0 green** — that is correct. Only the operator run, with real
transcripts wired, can turn gates green.

## Go-live gate (blocking, C-5 + GV1)

Do **not** promote to prod unless **all** of the following hold:

- Every battery gate is `green` on non-prod, each backed by a captured on-target transcript.
- The C-5 clearance is recorded and — for the real go-live — **signed** (requires GV1 `signing-active`).
- The permanent residuals are re-affirmed on the deploy record: **T6** and **host-as-TCB** stay ⛔
  bounded, never closed. A green battery is evidence the controls hold; it is not proof the residuals
  went away, and it does not make baseAgent "production-ready" on its own.

Promote to prod only via the recorded gate-lift + signed-decision flow (`serve/deploy/README.md`).
