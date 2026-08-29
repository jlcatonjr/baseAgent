# Handoff plan — finishing baseAgent on a local Ubuntu machine

> **You run this**, on your own Ubuntu machine (direct access — no paste-loop, no throwaway VM). It has
> three parts: **A** get the repo + verify the reference, **B** re-prove the security tiers on *your*
> hardware and capture transcripts (this reaches the same 11/13 we hit on the VM, faster and locally),
> **C** the operator production build-out — real services + the decisions only you can make.
>
> **Honest scope.** Parts A/B re-demonstrate what is *built and proven*. Part C is real deployment
> engineering that needs your infrastructure choices; each step is a reference-with-a-runbook, not
> something this plan can finish for you. **T6 (LLM-endpoint exfiltration) and host-as-TCB are ⛔
> permanent** — they are monitored, never "closed." A gate is "green" only with a **captured on-target
> transcript**; a clean local run is well-formed, not proof of production-readiness.

Companion one-command bootstrap for Parts A+B: **`bash serve/deploy/ubuntu-setup.sh`**. This runbook
explains what it does and covers Part C, which is manual + decision-gated.

---

## Prerequisites

- Ubuntu 22.04 or 24.04, a normal user with **sudo**, and **internet** (unlike the test VM).
- The bootstrap installs everything else (`bubblewrap`, `rustup`, `wasmtime`, Python venv).
- Cores/RAM: any modern machine; the wasmtime build wants ~2 GB free and ~3 min.

---

## Part A — get the repo and verify the reference

```bash
# 1. clone (the repo is PRIVATE — use gh auth, a PAT, or your SSH key)
gh repo clone jlcatonjr/baseAgent   # or: git clone git@github.com:jlcatonjr/baseAgent.git
cd baseAgent

# 2. Python: the framework is stdlib-only; just run the suite
python3 -m venv .venv && . .venv/bin/activate
python3 -m pytest tests/ -q          # expect: 233 passed
```

If 233 pass, the whole reference implementation (all phases) is verified on your machine. Nothing here
touches the network or the kernel — it is the pure logic tier.

---

## Part B — re-prove the security tiers on your machine (and capture transcripts)

The bootstrap runs each on-target gate runner directly and captures its transcript into
`serve/deploy/transcripts/`, then prints the acceptance battery. Manually, the sequence is:

```bash
# toolchain the tiers need
sudo apt-get update && sudo apt-get install -y bubblewrap build-essential curl
curl https://sh.rustup.rs -sSf | sh -s -- -y && . "$HOME/.cargo/env"
curl https://wasmtime.dev/install.sh -sSf | bash && export PATH="$HOME/.wasmtime/bin:$PATH"

# capture each gate to the transcript file the battery reads
bash serve/deploy/vm-ontarget-layerc.sh  | tee serve/deploy/transcripts/local-layerc-ontarget.txt
bash serve/deploy/vm-ontarget-egress.sh  | tee serve/deploy/transcripts/local-egress-ontarget.txt
( cd serve/deploy/wt-limits && cargo run --release ) | tee serve/deploy/transcripts/local-wt-ontarget.txt
bash serve/deploy/vm-ontarget-sv.sh      | tee serve/deploy/transcripts/local-sv-ontarget.txt
bash serve/deploy/vm-ontarget-sc.sh      | tee serve/deploy/transcripts/local-sc-ontarget.txt

# see the battery (wire your local transcripts in — the bootstrap does this for you)
python3 -m serve.deploy.acceptance_battery
```

**What you should see** (each is real on *your* kernel): Layer-C 4/4 (netns-deny, fs-confinement,
no-new-privs, cgroup mem-cap), egress 3/3 (deny-default, sole-egress, DLP/rate/size), wasmtime WT 2/2
(fuel + StoreLimits), SV per-tenant isolation, SC verify-pins — **11/13**. The two that stay `pending`
are **not capability gaps**: **TEL** needs a real OTel/SIEM sink, and **EG-G4** is the ⛔ **W8
address-space exclusion (operator-OOB)**. **T6 and host-as-TCB** stay ⛔ permanent.

> To record your machine's transcripts *into the battery* (so `python -m serve.deploy.acceptance_battery`
> shows them green), add their filenames + the runner's green marker to `_RECORDED_ONTARGET` in
> `serve/deploy/acceptance_battery.py` — the bootstrap does this automatically for the files it captures.

---

## Part C — the operator production build-out (decisions + real services)

This is the ordered path from the proven tiers to a running service. Full architecture:
[`DEPLOYMENT.md`](DEPLOYMENT.md). Each step names what to build, the **decision** only you can make, the
**C-5 clearance** it needs, and the **acceptance gate** that proves it. **Do these in order** — the
critical path is `GV1 → OP4 → OP1/OP2 → OP5 → OP3 → OP7 → OP6`.

### Decisions to make first (these gate everything below)
- **Model backend** (OP6): which real LLM / Goose endpoint, and its credential source.
- **Secrets manager** (OP2): Vault, systemd-creds, or a cloud secrets manager.
- **Identity provider** (OP3): OIDC/JWT issuer for the gateway.
- **Telemetry** (OP5): which OTel collector + SIEM sink.
- **Decision-signing** (GV1): put a signing key in a keystore and turn on signed `@security` clearances
  — until then every clearance below is **PROVISIONAL / unsigned**.

### The steps
0. **GV1 — turn on signed clearances.** Activate decision-signing (key custody + operator-authored
   signed rows) and apply the fail-closed guard references
   (`scripts/enforce_signing_guard.py`, `scripts/constitutional_gate_hardened.py`). Bootstraps the trust
   for every C-5 below.
1. **OP4 — per-tenant orchestration.** Implement the real `SystemdWasmtimeProvisioner` behind the
   `InstanceProvisioner` seam (`serve/deploy/supervisor.py`): one sandboxed wasmtime process per tenant
   + per-tenant netns + cgroup (generalize `serve/deploy/linux-e2e/run.sh` to N). **Gate:** the SV
   isolation test per tenant, on-target.
2. **OP1 egress + OP2 secrets (parallel).**
   - **OP1:** apply the wiring (`serve/deploy/egress-netns-wiring.sh --apply`, as root) so the proxy is
     the *sole* egress; run `serve/deploy/egress_gate_runner.py` capturing transcripts. **Bounds T6,
     never closes it.** C-5 before apply.
   - **OP2:** back `serve/secrets_providers.py` with your real Vault/systemd-creds. **Address-space
     exclusion (W8) comes from OP4's per-tenant WASM, not the broker.** C-5 before real-credential go-live.
3. **OP5 — telemetry.** Deploy your OTel collector + SIEM sink; wire `serve/telemetry.py`'s exporter to
   ship the durable ledger; persist the export cursor. **This greens the TEL gate.**
4. **OP3 — gateway.** Stand up the network server + your IdP behind `serve/gateway.py` (routing, *not*
   isolation — isolation is OP4). Distributed quotas replace the per-process limiter.
5. **OP7 — run the full battery.** Deploy to non-prod, run `serve/deploy/acceptance_battery.py`'s gates
   capturing one on-target transcript per gate; verify the SC pins over the deployed artifacts. C-5
   before go-live.
6. **OP6 — real backend.** Wire your model/Goose behind the `ModelBackend` seam using
   `augment/backends/reference_adapter.py`; the credential arrives per-call via OP2's broker and is never
   stored; pin the backend digest with SC1.

---

## Standing obligations (every release)

- Re-affirm **T6** and **host-as-TCB** as ⛔ permanent on `docs/residuals-register.md`; the lint
  `scripts/check_no_closed_residual.py` fails the build if any document ever calls them finished.
- Re-run the acceptance battery + the wiring-verification tests
  (`docs/specs/host-tcb-hardening.spec.md`) on every change to the host build, sandbox profile, WASI
  grant, mediation wiring, or runtime version — mis-wiring is the named failure mode.
- A gate is green only with a **captured on-target transcript**; a clean local run is well-formed, not proof.

## Honest definition of "done"

There is no "fully done" for a security posture. **Done for the architecture** is already reached: every
security tier is built, tested, and proven on real Linux. **Done for a deployment** is when Part C's steps
are stood up on your infrastructure with captured green transcripts — and even then, **T6 and host-as-TCB
remain bounded, never closed.** Treat a fully-green battery as evidence the boundary holds within its
detection envelope, not as proof exfiltration is impossible.
