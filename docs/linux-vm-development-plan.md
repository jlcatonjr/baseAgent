# Linux VM Development Plan — baseAgent Confinement Boundary on Local Virtual Machine

> **Purpose.** This plan specifies how to stand up the Linux-kernel-specific security boundary
> (Layer-C OS sandbox, per-tenant isolation, sole-egress proxy, GV1 signing) in a **local virtual
> machine** on the Mac M3, complementing the live Goose+Ollama backend already running natively on
> macOS. It is the direct continuation of the work in
> [`llm-goose-integration-report.md`](llm-goose-integration-report.md) §3 (DEFERRED-LINUX).
>
> **Status of Mac-side work (as of 2026-08-29).** Live Goose→Ollama integration is verified
> end-to-end (248 tests pass: 244 standard + 4 live). SC1 Mac pins created.
> `GooseBackendTransport` enhanced with `--max-turns` and `--no-profile` (agentteams runtime
> pattern guide best practices). agentteams registered as adjacent repo; P1-1 (Goose macOS
> Seatbelt) confirmed merged. The Mac is an excellent **development + backend** host. What it
> **cannot** do is the multi-tenant OS-confinement boundary — that requires a Linux kernel.

---

## 1. Why a Linux VM is needed

The baseAgent security architecture has four layers. Layers A (in-process object capabilities) and
B (WASM/WASI confinement) are portable. **Layer C (OS sandbox)** and **Layer D (egress control)**
depend on Linux-kernel primitives with no macOS equivalent:

| Gate | Linux primitive | macOS equivalent | Verdict |
|---|---|---|---|
| netns-deny (T5) | `unshare -rn` / network namespace | none | ❌ Linux-only |
| fs-confinement (T1/T4) | `bwrap --ro-bind` / mount namespace | Seatbelt (partial, deprecated) | ❌ not equivalent |
| cgroup mem-cap (DoS) | `systemd-run -p MemoryMax` / cgroup v2 | none | ❌ Linux-only |
| no-new-privs | `prctl(PR_SET_NO_NEW_PRIVS)` | none | ❌ Linux-only |
| sole-egress (G1/G2) | per-process netns + nftables | none | ❌ Linux-only |
| per-tenant isolation (SV) | per-tenant netns + cgroup | none | ❌ Linux-only |

**Seatbelt** (`sandbox-exec`, used by Goose's `GOOSE_SANDBOX=1` via agentteams P1-1) provides real
single-process filesystem and network confinement on macOS — valuable defence-in-depth — but it is
deprecated, has no cgroup-style memory cap, and cannot deliver per-tenant network isolation.

A Linux VM on the Mac M3 is the path to making these gates real without requiring a separate
physical Linux host.

---

## 2. VM provisioning

### 2.1 Recommended hypervisor

| Option | Pros | Cons | Recommendation |
|---|---|---|---|
| **UTM** (Apple Virtualization Framework) | Native arm64, fast, GUI, free | Manual setup | ✅ **Recommended** — best balance |
| **Lima** | CLI-native, file sharing, automated | Less GUI, Docker-oriented | Good for automation |
| **OrbStack** | Fastest, best file sharing | Commercial, Docker-oriented | If already licensed |
| **Colima** | Lightweight Lima wrapper | Docker-focused | Less suitable for full systemd |

### 2.2 VM specification

- **Architecture:** arm64 (aarch64) — matches Mac M3, best performance
- **OS:** Ubuntu 25.10 (kernel 6.x, systemd 257+, cgroup v2 unified hierarchy)
- **CPU:** 4–8 cores (Mac M3 has 8+4 or 12+4 depending on model)
- **RAM:** 8–16 GB (enough for wasmtime + Ollama if running locally)
- **Disk:** 40 GB (build tools, wasmtime cache, model storage)
- **Network:** Bridged or host-only (VM must reach Mac's Ollama if not running its own)

### 2.3 Provisioning steps (UTM example)

```bash
# 1. Download Ubuntu 25.10 arm64 server ISO
# 2. Create UTM VM: arm64, Apple Virtualization, 4 CPU, 8 GB RAM, 40 GB disk
# 3. Install Ubuntu Server (minimal, no GUI)
# 4. After first boot, install guest tools if needed

# Inside the VM:
sudo apt update && sudo apt upgrade -y
sudo apt install -y build-essential curl git nftables bwrap systemd-container
```

### 2.4 Verify kernel prerequisites

```bash
# cgroup v2 unified hierarchy
stat /sys/fs/cgroup/cgroup.controllers   # must exist
cat /sys/fs/cgroup/cgroup.controllers     # should list memory, cpu, etc.

# user namespaces
cat /proc/sys/kernel/unprivileged_userns_clone  # should be 1

# systemd version
systemctl --version | head -1              # expect 257+

# nftables
nft --version                              # expect nftables 1.x

# bwrap
bwrap --version                            # expect bubblewrap 0.x

# TPM2 (if available in VM — may not be)
systemd-analyze has-tpm2                   # yes/no
```

---

## 3. Toolchain installation

### 3.1 Rust + wasmtime

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
source "$HOME/.cargo/env"
cargo install wasmtime-cli
wasmtime --version    # expect wasmtime 48.x or newer
```

### 3.2 Goose + Ollama

Two options:

**Option A — Native in VM (preferred if RAM permits):**
```bash
# Ollama
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen3:8b

# Goose (match Mac version or upgrade)
# Install per official Goose instructions for Linux arm64
```

**Option B — Reach Mac's Ollama over host network:**
```bash
# In the VM, point Ollama client at the Mac's IP
export OLLAMA_HOST=192.168.x.x:11434   # Mac's host-only IP
# Goose still needs to be installed in the VM
```

**Recommendation:** Option A if the VM has ≥8 GB RAM. The qwen3:8b model needs ~5 GB; wasmtime
and build tools need ~2 GB. If RAM is tight, use Option B and keep the model on the Mac.

### 3.3 Clone baseAgent

```bash
git clone <repo-url> ~/baseAgent
cd ~/baseAgent
git checkout main
python3 -m pytest tests/ -q --ignore=tests/test_live_goose_integration.py
# Expect: 244 passed
```

---

## 4. GV1 — Decision-signing activation

### 4.1 Seal the signing key

The Linux handoff already sealed a key on a real Linux host. In the VM, repeat the process:

```bash
# If TPM2 is available in the VM:
systemd-analyze has-tpm2    # must say: yes

# Generate and seal the key
SIGNING_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")
sudo install -d -m 0700 /etc/baseagent/creds
printf '%s' "$SIGNING_KEY" | sudo systemd-creds encrypt --name=signing-key \
    --with-key=tpm2+host - /etc/baseagent/creds/signing-key.cred
unset SIGNING_KEY
```

**If TPM2 is NOT available** (common in VMs):
```bash
# Fallback: host-key sealing (still encrypted at rest, bound to this VM's host key)
printf '%s' "$SIGNING_KEY" | sudo systemd-creds encrypt --name=signing-key \
    --with-key=host - /etc/baseagent/creds/signing-key.cred
```

### 4.2 Activate governance

```bash
# The flag is already true in references/agent-privilege.json
# Add the marker file
touch signing-governed.marker

# Bridge the signing key for verification (per-command, never exported)
AGENTTEAMS_DECISION_SIGNING_KEY="$(cat /etc/baseagent/creds/signing-key)" \
    python3 -m scripts.verify_decision_signing

# Run signing tests
pytest tests/test_decision_signing.py tests/test_signing_guard.py -v
```

**Note:** The `.claude/hooks/` swap and session restart are operator-OOB. Until that lands,
clearances are PROVISIONAL/unsigned — but the signing gate itself is fail-closed.

### 4.3 Gate

- `signing-governed.marker` exists
- `enforce_decision_signing: true` in `references/agent-privilege.json` (already set)
- Signing tests green
- `enforce_signing_guard.py` exit 0

---

## 5. OP4 — Per-tenant orchestration (the linchpin)

### 5.1 What needs to be built

The `InstanceProvisioner` Protocol in `serve/deploy/supervisor.py` has a `FakeProvisioner` that
records calls but performs no OS effect. The real implementation — `SystemdWasmtimeProvisioner` —
must:

1. **`provision(tenant, grant)`**: Create a per-tenant network namespace (`ip netns add <tenant>`),
   create a cgroup slice, stage the wasmtime component, and apply the netns sole-egress nftables
   ruleset (parameterized by tenant).
2. **`spawn(tenant) -> handle`**: Run `systemd-run --scope -p MemoryMax=<grant> -- unshare -rn
   ./component-host` bound to the tenant's WIT world; return a cross-process transport handle.
3. **`drain(tenant)`**: Stop admitting new work; let in-flight requests finish.
4. **`teardown(tenant)`**: Kill the wasmtime process, delete the cgroup slice and netns, release
   the resource grant.

### 5.2 Implementation approach

The proven `serve/deploy/linux-e2e/run.sh` script already demonstrates the composition:
`systemd-run --user --scope -p MemoryMax=512M -q -- unshare -rn ./$BIN`. The provisioner
generalizes this to N tenants with per-tenant netns.

```python
# Sketch (NOT complete — operator-OOB implementation)
class SystemdWasmtimeProvisioner:
    def provision(self, tenant: str, grant: ResourceGrant) -> None:
        subprocess.run(["ip", "netns", "add", f"baseagent-{tenant}"], check=True)
        # Apply per-tenant nftables deny-by-default + proxy-only ruleset
        # Stage component.wasm + WIT world

    def spawn(self, tenant: str) -> object:
        cmd = [
            "systemd-run", "--user", "--scope",
            f"-p MemoryMax={grant.memory_max}",
            "-q", "--",
            "unshare", "-rn",
            "./component-host",
        ]
        proc = subprocess.Popen(cmd, ...)
        return ProcessHandle(proc)
```

### 5.3 Goose backend confinement

The Goose backend process (OP6) **must run inside this sandbox** — its `developer`/MCP extensions
stripped, `GOOSE_SANDBOX=1` set. The provisioner's per-tenant netns ensures Goose's egress flows
only through OP1's proxy.

### 5.4 Gate

- SV isolation per tenant: each tenant's wasmtime process is in a distinct netns + cgroup
- A process in tenant A's netns cannot reach tenant B's netns
- Memory cap enforced (cgroup OOM-kills a memory bomb)

---

## 6. OP1 — Egress sole-egress proxy

### 6.1 Apply the netns wiring

```bash
# Review the ruleset first (inert mode)
./serve/deploy/egress-netns-wiring.sh

# Apply (root, real Linux only)
sudo ./serve/deploy/egress-netns-wiring.sh --apply
```

This creates a network namespace with:
- `deny network*` by default (nftables policy drop)
- `ct state established,related accept` (return traffic)
- `oifname "lo" accept` (loopback)
- `ip daddr <proxy_addr> tcp dport <proxy_port> accept` (ONLY the egress proxy)

### 6.2 Route Goose's egress through the proxy

Goose's egress (to Ollama's loopback and any OpenRouter call) must flow through the proxy. On
Linux, this is enforced by the netns: Goose runs inside the netns, which denies all outbound
except to the proxy address.

### 6.3 Gates (capture transcripts)

- **G1 deny-by-default**: From inside the netns, a connection to any non-proxy host times out / refused
- **G2 only-proxy**: A connection to the proxy address succeeds; all others do not
- **G3 proxy controls**: Through the proxy, DLP/rate/size trips still fire

### 6.4 C-5 clearance

A recorded PROVISIONAL C-5 clearance is required before applying. This bounds T6; it never closes it.

---

## 7. Layer-C escape gates

Run `serve/deploy/layerc-escape-tests.sh` in the VM with root:

```bash
sudo ./serve/deploy/layerc-escape-tests.sh
```

Expected results (matching the prior Linux on-target run):

| Gate | Test | Expected |
|---|---|---|
| 1 | netns-deny (T5) | PASS — net-ns has no external interface |
| 2 | fs-confinement (T1/T4) | PASS — bwrap write outside scratch denied |
| 3 | cgroup mem-cap (DoS) | PASS — memory bomb OOM-killed under 64M cap |
| 4 | no-new-privs | PASS — prctl prevents privilege escalation |

**Capture the transcript** — a gate is green ONLY with a captured on-target transcript.

---

## 8. OP7 — Full acceptance battery

Run the consolidated 13-gate battery:

```bash
# The battery is reference/definitions — it enumerates gates and their transcript requirements
python3 -c "from serve.deploy.acceptance_battery import insession_battery; insession_battery()"
```

For a real on-target run, each gate probe must be executed on the VM and the transcript captured.
Target: **13/13 green** (the prior Linux run achieved 11/13; TEL and EG-G4 were pending).

| Gate group | Count | Prior Linux status | VM target |
|---|---|---|---|
| Layer-C OS sandbox | 4 | ✅ 4/4 | 4/4 green |
| Egress (G1-G3) | 3 | ✅ 3/3 | 3/3 green |
| Wasmtime limits | 2 | ✅ 2/2 | 2/2 green |
| SV per-tenant isolation | 1 | ✅ green | green |
| SC verify-pins | 1 | ✅ green | green |
| TEL telemetry | 1 | ⏳ pending | green (if OTel collector deployed) |
| EG-G4 key-isolation | 1 | ⛔ permanent | ⛔ permanent (operator-OOB) |

**Note:** EG-G4 (W8 address-space exclusion) is a permanent residual — it stays ⛔ bounded, never
closed. The VM run should achieve 12/13 green (everything except EG-G4), or 13/13 if TEL is wired.

---

## 9. SC1 — Supply-chain pin verification

The Linux pin manifest already exists (`serve/deploy/supply-chain-pins.goose-backend.json`). In the
VM, verify the pins against the VM's installed artifacts:

```bash
python3 -m scripts.supply_chain_pins verify serve/deploy/supply-chain-pins.goose-backend.json
```

If the VM has different binary versions (e.g., Goose 1.48 vs Mac's 1.37), update the Linux pins with
the VM's digests.

---

## 10. Execution order

| Step | Task | Agent | Estimated effort | Blocks |
|---|---|---|---|---|
| 1 | Provision arm64 Linux VM | @orchestrator | 30 min | Steps 2–13 |
| 2 | Install toolchain in VM | @primary-producer | 30 min | Steps 3–13 |
| 3 | Clone baseAgent + run tests | @technical-validator | 15 min | Steps 5–13 |
| 4 | Install Goose + Ollama in VM | @primary-producer | 15 min | Steps 7–9 |
| 5 | GV1: Seal signing key | @primary-producer | 15 min | Step 6 |
| 6 | GV1: Activate governance | @primary-producer | 30 min | Steps 8–12 |
| 7 | OP4: Implement SystemdWasmtimeProvisioner | @primary-producer | 2–3 hours | Steps 8–10 |
| 8 | OP1: Apply egress netns wiring | @primary-producer | 30 min | Step 9 |
| 9 | Layer-C: Run 4 escape gates | @technical-validator | 15 min | Step 10 |
| 10 | SV: Verify per-tenant isolation | @technical-validator | 15 min | Step 11 |
| 11 | OP7: Run full acceptance battery | @technical-validator | 30 min | Step 12 |
| 12 | SC1: Verify Linux supply-chain pins | @technical-validator | 15 min | — |
| 13 | Audit + conflict-audit | @conflict-auditor | 30 min | — |

**Total estimated effort:** ~6–7 hours of focused work in the VM.

---

## 11. Relationship to Mac-side work

The Mac M3 and the Linux VM form a **split deployment**:

| Tier | Where | Why |
|---|---|---|
| App framework (Python, 244 tests) | Both | Portable; runs anywhere |
| Wasmtime resource limits | Both | Portable (aarch64 binary) |
| SC verify-pins | Both | Just hashing |
| **Goose + Ollama backend (OP6)** | **Mac (primary), VM (secondary)** | Mac is faster (Metal, unified memory); VM has it for self-contained testing |
| GV1 signing | VM (primary: systemd-creds/TPM2) | Mac can do Keychain; VM does systemd-creds |
| Layer-C OS sandbox (4 gates) | **VM only** | Linux kernel primitives |
| Egress sole-egress (G1-G3) | **VM only** | Per-process netns + nftables |
| Per-tenant isolation (SV) | **VM only** | Per-tenant netns + cgroup |

The Goose backend on macOS is reached by confined tenants in the VM through OP1's egress path
(when the VM is the deployment target). For development, both run independently.

---

## 12. Permanent residuals (unchanged by VM work)

These are **not development items** — they are permanent design ceilings, monitored and never closed.

- **R1 — T6:** Exfiltration through the sanctioned LLM endpoint. The bidirectional channel cannot
  be closed. Held small by DLP/rate/size screening and monitored by telemetry.
- **R2 — host-as-TCB:** The trusted host is the trust root. A mis-wired or compromised host defeats
  all layers. The VM host is the TCB; minimize it, verify wiring, monitor integrity.

**Lint:** `scripts/check_no_closed_residual.py` fails the build if either is called finished.

---

## 13. Success criteria

1. ✅ 12/13 acceptance battery gates green with captured on-target transcripts (13/13 if TEL wired)
2. ✅ GV1 signing active (sealed key, marker file, signing tests green)
3. ✅ OP4 per-tenant isolation proven (distinct netns + cgroup per tenant, on-target transcript)
4. ✅ OP1 sole-egress proxy enforced (G1-G3 green, captured transcripts)
5. ✅ SC1 Linux pins verified against VM artifacts
6. ✅ `check_no_closed_residual.py` passes (T6 + host-as-TCB remain ⛔ permanent)
7. ✅ Standard test suite: 244 passed in VM

---

## Sources

- `serve/deploy/HANDOFF-macM3.md` — Linux → Mac handoff report (11/13 gates proven on real Linux)
- `serve/deploy/supervisor.py` — `InstanceProvisioner` Protocol + `FakeProvisioner`
- `serve/deploy/egress-netns-wiring.sh` — OP1 netns + nftables wiring script
- `serve/deploy/layerc-escape-tests.sh` — Layer-C 4-gate escape test script
- `serve/deploy/acceptance_battery.py` — consolidated 13-gate acceptance battery
- `serve/deploy/linux-e2e/run.sh` — proven end-to-end composition (systemd-run + unshare)
- `serve/deploy/gv1-op2-custody-runbook.md` — GV1/OP2 custody runbook (systemd-creds + TPM2)
- `serve/deploy/deploy-runbook.md` — OP7 deploy + acceptance-gate runbook
- `docs/llm-goose-integration-report.md` — Mac M3 integration report (this session)
- `docs/remaining-development-items.md` — 17-item remaining-work enumeration
- `docs/residuals-register.md` — permanent residuals (T6 + host-as-TCB)
- `serve/deploy/supply-chain-pins.goose-backend.json` — Linux SC1 pins
- `serve/deploy/supply-chain-pins.goose-backend.mac.json` — Mac SC1 pins (this session)
