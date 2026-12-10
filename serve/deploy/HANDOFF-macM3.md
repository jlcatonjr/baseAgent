# Handoff report — back to the Mac M3 (that provisioned the Linux VM)

> **Who this is for.** The operator on the **Mac M3** (Apple Silicon) that originally built and drove
> the offline Linux VM. This report hands back what the Linux side achieved, then gives two audited,
> revised plans: **(1)** how to *finish the Linux installation* (the security boundary lives here), and
> **(2)** whether and how to *finish the installation natively on the Mac* — with an honest verdict.
>
> **Two permanent ceilings, unchanged by anything below.** **T6** (exfiltration through the one
> sanctioned model endpoint) and **host-as-TCB** are ⛔ **bounded, never closed** — monitored, not
> finished. A gate is "green" only with a **captured on-target transcript**; a clean run is well-formed,
> not proof.

---

## Where things actually stand (evidence, not assumption)

Proven on a **real Linux machine** this session (Ubuntu 25.10, kernel 6.17, not the throwaway VM — a
16-core/61 GB host with an RTX 4050):

| Tier | State |
|---|---|
| Pure-logic framework | **233 tests pass** (with `agentteams`; 228 + 5 skips without) |
| Acceptance battery | **11/13 green** from captured on-target transcripts — the honest ceiling |
| Layer-C OS sandbox | 4/4 (netns-deny, fs-confinement, no-new-privs, cgroup mem-cap) |
| Egress / Wasmtime / SV / SC | egress 3/3, wasmtime 2/2, per-tenant isolation, verify-pins — all green |
| **GV1** signing key | **sealed** in `systemd-creds` (TPM2+host) — governance activation still pending |
| **OP6** backend | **built + tested**: operator's **Goose 1.48 → Ollama (qwen3:8b, RTX 4050 GPU)** harness behind the `ModelBackend` seam; `GooseBackendTransport` + 9 gates (suite **242**); SC1 pins green |

Pending by design (not capability gaps): **TEL** (needs a real OTel/SIEM sink) and **EG-G4** (the W8
address-space exclusion, operator-OOB).

---

## Plan 1 — Finish the Linux installation

**This is where the security boundary is real.** The critical path is
`GV1 → OP4 → OP1/OP2 → OP5 → OP3 → OP7`, with OP6 already built (its *confinement* waits on OP4).

### Audit corrections applied to this plan
1. **No passwordless sudo on the target.** Every root step below (sealing, netns `--apply`, per-tenant
   provisioning) is **interactive-root** — the agent user cannot bootstrap it. The earlier Ubuntu
   handoff assumed passwordless sudo; that is false here.
2. **OP6 is done, not pending.** The backend is the Goose/Ollama harness (superseding the earlier
   Anthropic-direct recommendation). What remains for OP6 is *confinement*, which is OP4's job.
3. **Custody is systemd-creds/TPM2, not "Keychain."** The reference's "Keychain" is Mac framing; on
   Linux the mechanism is `systemd-creds encrypt --with-key=tpm2+host` + `LoadCredentialEncrypted=`
   (see [`gv1-op2-custody-runbook.md`](gv1-op2-custody-runbook.md)).
4. **GPU is load-bearing for backend performance.** The Ollama backend needs the NVIDIA driver
   (`nvidia-driver-595-open`, DKMS-signed, MOK already enrolled). qwen3:8b runs ~29 tok/s at 83% GPU on
   6 GB VRAM; `qwen2.5:7b` fits 100% if full speed is wanted.

### The revised steps
0. **GV1 — activate signed clearances (partly done).** Key is sealed. Remaining: drop
   `signing-governed.marker`, set `enforce_decision_signing: true` in `references/agent-privilege.json`,
   author the operator's signed rows, and apply the hardened constitutional gate
   (`.claude/hooks/` swap + **session restart** — operator-OOB). Until this lands, every clearance below
   is **PROVISIONAL/unsigned**.
1. **OP4 — per-tenant orchestration (the linchpin, and the thing that makes OP6 safe).** Implement the
   real `SystemdWasmtimeProvisioner` behind the `InstanceProvisioner` seam (`serve/deploy/supervisor.py`):
   one sandboxed process per tenant + per-tenant netns + cgroup, generalizing
   [`linux-e2e/run.sh`](linux-e2e/run.sh) to N. **The Goose backend process (OP6) must run inside this
   sandbox** — its `developer`/MCP extensions stripped, `GOOSE_SANDBOX=1`. **Gate:** SV isolation per
   tenant, on-target. **Root; interactive.**
2. **OP1 egress + OP2 secrets (parallel).**
   - **OP1:** apply `egress-netns-wiring.sh --apply` (root) so the proxy is the **sole** egress; route
     Goose's egress (to Ollama's loopback and any OpenRouter call) through it. Capture the gate
     transcripts. **Bounds T6, never closes it.** C-5 before apply.
   - **OP2:** for **local Ollama there is no key to seal** (loopback). Seal `goose-provider-key`
     **only when OpenRouter is added**. C-5 before real-credential go-live.
3. **OP5 — telemetry.** Deploy an OTel collector + SIEM sink; wire `serve/telemetry.py`'s exporter;
   persist the export cursor. **Greens TEL.**
4. **OP3 — gateway + IdP.** Stand up the network server behind `serve/gateway.py`; for service-account
   callers, RS256 JWT + JWKS is sufficient (Authentik only if human SSO). Routing, *not* isolation.
5. **OP7 — full battery + SC1.** Deploy to non-prod, run the 13-gate battery capturing one on-target
   transcript per gate; verify the SC pins (including the **goose binary + recipe-bundle** pins in
   [`supply-chain-pins.goose-backend.json`](supply-chain-pins.goose-backend.json)) over the deployed
   artifacts. C-5 before go-live.

---

## Plan 2 — Finish the installation on the Mac (if possible)

**Honest verdict: partially, and it matters which part.** The Mac M3 can host the *application and
backend* tiers natively — and runs the Ollama backend better than the Linux laptop did — but it
**cannot reproduce the multi-tenant OS-confinement boundary that is baseAgent's whole security thesis.**
That boundary is Linux-kernel-specific. This is not an opinion: the repo states it directly —
[`serve/deploy/README.md`](README.md) says the OS-sandbox gates are "*Linux-kernel features — they
cannot run on macOS.*"

### What ports natively to macOS (Apple Silicon) — and runs well
| Component | macOS status | Note |
|---|---|---|
| Pure-logic framework (233 tests) | ✅ native | stdlib-only Python; runs anywhere |
| Wasmtime resource limits (fuel + StoreLimits) | ✅ native | wasmtime ships `apple_aarch64`; both WT gates portable |
| SC verify-pins | ✅ native | just hashing |
| TEL exporter | ✅ native | OS-agnostic |
| GV1 signing (HMAC) | ✅ native | custody via **Keychain** (the reference's original design) instead of systemd-creds |
| **OP6 — Goose + Ollama backend** | ✅ **native, and faster** | Ollama uses **Metal** on M3; unified memory runs far larger models than a 6 GB RTX 4050 (e.g. the `qwen3.6:35b-a3b` agentteams default). Goose's `GOOSE_SANDBOX` uses **Seatbelt** on macOS — a *real* single-process confinement |

### What does NOT port to macOS (the security boundary)
| Tier | Why it can't run natively on macOS |
|---|---|
| Layer-C OS sandbox (4 gates) | `unshare`/**netns**, **cgroup v2** mem-cap, `bwrap`, `no-new-privs` are Linux-kernel primitives with no macOS equivalent |
| Egress sole-egress (G1/G2) | depends on a per-process **network namespace** — macOS has none |
| SV per-tenant isolation | per-tenant **netns + cgroup** — Linux-only |

macOS **Seatbelt** (`sandbox-exec`) is the partial analog — it can confine *one* process's filesystem
and network, and Goose already uses it via `GOOSE_SANDBOX`. But it is **deprecated**, has **no
cgroup-style memory cap** and **no network-namespace** equivalent, so it cannot deliver deny-by-default
per-tenant network isolation or the OOM-killed memory-bomb gate. A Seatbelt profile is a real
defence-in-depth for the backend process; it is **not** a substitute for the Linux multi-tenant boundary.

### Audit corrections applied to this plan
1. **Do not claim 11/13 is reproducible on macOS.** Corrected: the four Layer-C gates, the two netns
   egress gates, and SV **cannot run on macOS** (repo-authoritative). A native-Mac battery tops out at
   the *portable* gates (wasmtime 2/2, SC, TEL-when-wired, plus GV1) — it is a different, smaller set.
2. **Seatbelt is deprecated — don't present it as the equal of netns/cgroup.** It confines one process;
   it is not per-tenant network isolation.
3. **Name the genuine Mac advantage.** Ollama on M3 (Metal + unified memory) is *better* for the backend
   tier than the RTX 4050 was — larger models, no 6 GB VRAM ceiling. This is the part worth moving to
   the Mac.

### Recommended M3 topology (the revised plan)
Split the deployment along the line the kernel draws:

1. **On macOS natively:** run **Ollama (Metal)** + the **Goose harness** as the OP6 backend, the Python
   framework, wasmtime limits, SC pins, and GV1 signing (Keychain custody). Fast, simple, no VM tax for
   the model tier. Point Goose at local Ollama (`GOOSE_PROVIDER=ollama`), exactly as configured on Linux.
2. **For the security boundary, keep a Linux target** — the OS-confinement tier (OP4/OP1/SV, Layer-C)
   must run on a Linux kernel. Two options on an M3:
   - a **Linux VM** via **Lima**, **OrbStack**, or **UTM** (arm64 Ubuntu) — the original Mac→Linux-VM
     topology, now informed; or
   - a **real Linux host** (like the one used this session) reached over the network.
   The Goose backend on macOS is then reached by the confined tenants through OP1's egress path.
3. **Net:** the Mac becomes an excellent **development + backend** host; the **Linux target remains the
   only place the confinement gates are real.** "Finishing on the Mac" means finishing the app + backend
   tiers there — not retiring the Linux boundary.

---

## Standing obligations (either platform)
- Re-affirm **T6** and **host-as-TCB** as ⛔ permanent on [`../../docs/residuals-register.md`](../../docs/residuals-register.md);
  `scripts/check_no_closed_residual.py` fails the build if either is ever called finished.
- A gate is green only with a **captured on-target transcript**. Seatbelt evidence on macOS is evidence
  for the *macOS* posture, never for the Linux gates.
- Re-run the acceptance battery on any change to the host build, sandbox profile, WASI grant, mediation
  wiring, or runtime version — mis-wiring is the named failure mode.

## Honest definition of "done"
**Done for the architecture** is already reached on Linux: every security tier is built, tested, and
proven on a real kernel, and the OP6 Goose/Ollama backend is wired and pinned. **Done for a deployment**
is Plan 1's remaining steps stood up on a Linux target with captured green transcripts. **On the Mac,**
"done" is the app + backend tiers running natively; the confinement boundary is explicitly *delegated to
Linux* — and even fully green, **T6 and host-as-TCB remain bounded, never closed.**
