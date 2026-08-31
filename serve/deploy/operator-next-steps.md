# Operator next steps — on-target execution plan (with runnable scripts)

Your remaining work is all **on-target / operator-OOB** (needs the Linux target + root and/or the
custody key + a recorded **C-5 clearance**; the assistant's sandbox can't run these). Each step below
names the exact command(s): **new signing scripts** (built + smoke-tested this session) and the
**existing** on-target drivers. Golden rules, unchanged: **build/test on a disposable VM, never on
`prod`; `--apply`/`execute=True` are hard-gated on a signed C-5 row; T6 + host-as-TCB stay bounded,
never closed; do not build the Biscuit/Datalog engine (HARD STOP).**

Verify progress any time (safe, read-only): `bash serve/deploy/verify-signed-battery.sh`.

> **WHERE these run — read this first.** The `vm-ontarget-*.sh` gate scripts run **inside the Linux VM**
> (`ssh -p 2222 jim@127.0.0.1`, then run them there), **not on the macOS host** — on the Mac they
> correctly report `PENDING` (no Linux namespaces/cgroups, no wasmtime at the VM path). Only the *signing*
> and *verify* scripts run on the Mac (they touch the committed repo).
>
> **Current gate status (2026-08-31): 12/13 green + signed + clearance-bound.** Already done —
> LC×4, WT×2, EG-G1/2/3, SV, SC, **and TEL** (captured on testLinux 2026-08-31, signed). So **do NOT
> re-run those** unless you want fresh evidence; if you do, run them *in the VM* and sign with the
> concrete id `CLEARANCE_ID="2026-08-30T22:37:22Z"` (never a `<placeholder>` — the CLI fail-closes on
> those). No acceptance gate remains; **G4** stays record-only by design (not a failure).

---

## Step 1 — O1: sign the captured transcripts (mostly tooling; do this first)

This converts the already-captured gate transcripts from *forgeable/dev-only* into *cryptographically
verified green*. Smoke-tested: signing the 11 captured transcripts → signed battery **11/13 green**
(G4 record-only + TEL pending stay not-green).

```bash
# 1a. ONCE, in custody, on a trusted host — generate the keypair (private stays in custody, public commits)
bash serve/deploy/gen-signing-key.sh                 # writes the private key (0600) + the committed public key
git add serve/deploy/keys/transcript-signing.ed25519.pub && git commit -m "chore: transcript-signing public key (P1.1)"

# 1b. Sign every captured transcript under a recorded C-5 clearance (key stays off argv)
CLEARANCE_ID="2026-08-30T22:37:22Z" bash serve/deploy/sign-all-transcripts.sh   # concrete id; use a NEW recorded id only if you record one for a fresh capture
git add serve/deploy/transcripts/*.sig.json && git commit -m "chore: signed on-target transcripts (P1.1/O1)"

# 1c. Verify
bash serve/deploy/verify-signed-battery.sh           # expect: signed green 11/13
```

Keep the private key in custody — for example the macOS Keychain, an HSM, or a systemd credential store
— and delete the on-disk copy when you can.

## Step 2 — O3: real per-tenant isolation on a rooted target

The provisioner argv is locked + tested; execution needs root + systemd. Run per-tenant instances and
capture the SV transcript, then sign it (re-run Step 1b to pick up new transcripts).
```bash
sudo bash serve/deploy/vm-ontarget-sv.sh             # two tenants in distinct netns + cgroup; captures the sv transcript
CLEARANCE_ID="2026-08-30T22:37:22Z" bash serve/deploy/sign-all-transcripts.sh   # or a NEW recorded C-5 id for this fresh capture
```
*(In code, this is `SystemdWasmtimeProvisioner(execute=True)`; the dry-run default records the exact argv.)*

## Step 3 — O4 + O2: egress plane in force + credential custody

Bring the egress boundary into force and seal the backend credential. `op1-op2-golive.sh` is DRY-RUN by
default and `--apply` is hard-gated on a signed C-5 row.
```bash
bash serve/deploy/op1-op2-golive.sh preflight        # safe: egress --check READY + reference gates + SC pins
# seal the backend credential (root custody) per the runbook: serve/deploy/gv1-op2-custody-runbook.md
sudo bash serve/deploy/op1-op2-golive.sh apply --apply   # REQUIRES a signed C-5 row present in the ledger
sudo bash serve/deploy/op1-op2-golive.sh gates       # G1-G3 from inside the netns; captures a transcript
CLEARANCE_ID="2026-08-30T22:37:22Z" bash serve/deploy/sign-all-transcripts.sh   # or a NEW recorded C-5 id for this fresh capture
```

## Step 4 — O2: telemetry live-export gate (TEL) — **now a one-script capture**

The real sink is **now in-repo**: `serve/deploy/ledger_sink.py::SocketLedgerSink` (a real separate-process
socket sink) + `serve/deploy/tel_capture.py` (drives `LedgerExporter` through fail-closed + at-least-once
+ no-dup) + `vm-ontarget-tel.sh`. It's **localhost-only** (no root, no wasmtime, no off-box egress), so it
runs in the VM even under the egress lockdown. The flow spans **two hosts** — the VM *captures*, the Mac
*signs* (the custody private key never leaves the Mac). Code moves to the VM over **git** (no shared
folder), so the Mac must publish first.

**① Mac — publish the code so the VM can pull it:**
```bash
git push origin main
```

**② VM — get the code (clone or pull), then capture:**
```bash
ssh -p 2222 vboxuser@127.0.0.1          # password: testLinux_PASSWORD from .env
# bootstrap: pull if the repo is already there, else clone it (needs read access to the remote)
cd ~/baseAgent 2>/dev/null && git pull --rebase \
  || git clone git@github.com:jlcatonjr/baseAgent.git ~/baseAgent
cd ~/baseAgent
bash serve/deploy/vm-ontarget-tel.sh    # writes transcripts/2026-08-31-tel-ontarget.txt; green marker ONLY on a full pass
exit
```

**③ Mac — copy the transcript back, then SIGN with the custody key (stays here):**
```bash
# pull the transcript off the VM (no VM push creds needed)
scp -P 2222 vboxuser@127.0.0.1:~/baseAgent/serve/deploy/transcripts/2026-08-31-tel-ontarget.txt \
    serve/deploy/transcripts/
CLEARANCE_ID="2026-08-30T22:37:22Z" bash serve/deploy/sign-all-transcripts.sh    # signs only the new TEL transcript
CLEARANCE_ID="2026-08-30T22:37:22Z" bash serve/deploy/verify-signed-battery.sh   # expect 12/13
git add serve/deploy/transcripts/2026-08-31-tel-ontarget.txt serve/deploy/transcripts/2026-08-31-tel-ontarget.txt.sig.json
git commit -m "evidence: signed TEL on-target transcript (O2) — battery 12/13" && git push origin main
```

The gate row is already wired in the acceptance battery (inert until this real transcript lands — no
transcript ⇒ no green). **Production note:** the bundled collector is a real separate process, not a
central SIEM; for production point `SocketLedgerSink` at your real OTel collector / SIEM endpoint. T6 +
host-as-TCB stay bounded.

## Step 5 — O10: alert thresholds + live evaluation

Replace the **placeholder** thresholds in `serve/telemetry.py::default_alert_rules` with your real SLOs
(a deployment decision), and run `AlertBinder` against the live collector stream. The out-of-order bug
is already fixed (P1.3).

## Step 6 — O5: capture any remaining gate transcripts

For gates re-run on target, use the existing capture drivers, then sign (Step 1b):
```bash
sudo bash serve/deploy/vm-ontarget-layerc.sh         # LC gates
sudo bash serve/deploy/vm-ontarget-egress.sh         # EG gates
     bash serve/deploy/vm-ontarget-wasmtime.sh       # WT gates
     bash serve/deploy/vm-ontarget-sc.sh             # SC pins
CLEARANCE_ID="2026-08-30T22:37:22Z" bash serve/deploy/sign-all-transcripts.sh   # or a NEW recorded C-5 id for this fresh capture
```

## Step 7 — O6: deploy to prod (last, gated)

Only after `verify-signed-battery.sh` shows every non-permanent gate green-signed and the residuals
register is intact, follow `serve/deploy/deploy-runbook.md` under a recorded C-5 clearance. **Never
build or test on `prod`.**

---

## Reference

| Concern | Command / doc |
|---|---|
| Sign transcripts (O1) | `gen-signing-key.sh` · `sign-all-transcripts.sh` · `verify-signed-battery.sh` (new) |
| Egress / credential go-live (O4/O2) | `op1-op2-golive.sh` + `op1-op2-golive-checklist.md` + `gv1-op2-custody-runbook.md` |
| On-target gate capture (O5) | `vm-ontarget-{layerc,egress,wasmtime,sc,sv}.sh` |
| Per-tenant isolation (O3) | `SystemdWasmtimeProvisioner(execute=True)` · `vm-ontarget-sv.sh` |
| Deploy (O6) | `deploy-runbook.md` |
| Full item list + status | `serve/deploy/closeout-report.md` (O1-O10) |
| Permanent / guarded | T6, host-as-TCB (bounded, CI-guarded); Biscuit/Datalog engine (HARD STOP) |
