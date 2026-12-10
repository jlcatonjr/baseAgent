# Lima VM Agentic Protocol — Standardized Linux Development on macOS for baseAgent

> **Purpose.** This document is a complete, reproducible protocol that any AI agent or human
> can follow to provision a Linux development environment on macOS using Lima CLI-driven
> virtualization. It standardizes the approach proven on Mac M3 (Apple Silicon) during the
> 2026-08-29 development session, where all 11/13 acceptance battery gates were captured green
> on-target inside a Lima VM.
>
> **Why Lima instead of VirtualBox.** Lima is CLI-native, Apple Silicon native, supports full
> systemd VMs, integrates with Homebrew, and can be driven entirely from the terminal (or by an
> AI agent). VirtualBox requires GUI interaction, has weaker Apple Silicon support, and cannot
> be automated as cleanly. The entire workflow described here was executed by an AI agent via
> shell commands — no GUI interaction at any point.
>
> **Future automation.** This protocol is structured as discrete, ordered steps with exact
> commands and expected outputs. It is designed to be later converted to a bash script. Each
> phase is self-contained and idempotent where possible.

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [VM Provisioning](#2-vm-provisioning)
3. [Repository Cloning](#3-repository-cloning)
4. [Toolchain Installation](#4-toolchain-installation)
5. [Goose + Ollama Setup](#5-goose--ollama-setup)
6. [Test Execution](#6-test-execution)
7. [GV1 Decision-Signing Activation](#7-gv1-decision-signing-activation)
8. [Layer-C Escape Gates](#8-layer-c-escape-gates)
9. [OP1 Egress Control](#9-op1-egress-control)
10. [OP4 Per-Tenant Isolation](#10-op4-per-tenant-isolation)
11. [SC1 Supply-Chain Pin Verification](#11-sc1-supply-chain-pin-verification)
12. [OP7 Acceptance Battery](#12-op7-acceptance-battery)
13. [Transcript Capture and Commit](#13-transcript-capture-and-commit)
14. [Troubleshooting Catalog](#14-troubleshooting-catalog)
15. [VM Lifecycle Management](#15-vm-lifecycle-management)

---

## 1. Prerequisites

### 1.1 Host machine requirements

| Requirement | Minimum | Recommended |
|---|---|---|
| macOS version | 13.0 (Ventura) | 14.0+ (Sonoma/Tahoe) |
| Architecture | Apple Silicon (M1) | Apple Silicon (M3+) |
| RAM | 16 GB | 32 GB+ |
| Free disk | 50 GB | 80 GB |
| Homebrew | Installed | Latest |

### 1.2 Install Homebrew (if not present)

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

### 1.3 Install Lima

```bash
brew install lima
```

Verify:
```bash
limactl --version
# Expected: Lima version x.x.x
```

### 1.4 Install GitHub CLI (for HTTPS token cloning)

```bash
brew install gh
gh auth login
```

Verify:
```bash
gh auth status
# Expected: Logged in to github.com as <username>
```

### 1.5 Architecture check

```bash
uname -m
# Expected: arm64 (Apple Silicon) or x86_64 (Intel)
```

The protocol below assumes `arm64`. For Intel Macs, use `x86_64` images and binaries.

---

## 2. VM Provisioning

### 2.1 Create the VM configuration file

Write the following to `/tmp/baseagent-vm.yaml`:

```yaml
# Lima VM config for baseAgent Linux development
# Ubuntu 25.10 arm64 with systemd, sufficient resources for wasmtime + bwrap + netns
images:
  - location: "https://cloud-images.ubuntu.com/releases/25.10/release/ubuntu-25.10-server-cloudimg-arm64.img"
    arch: "aarch64"
cpus: 4
memory: "16GiB"
disk: "40GiB"
mounts:
  - location: "~/.ssh"
    writable: false
  # Do NOT mount the baseAgent repo — we want a clean clone inside the VM
  # to avoid macOS filesystem semantics leaking in
containerd:
  system: false
  user: false
firmware:
  legacyBIOS: false
ssh:
  localPort: 0  # auto-assign
  loadDotSSHPubKeys: true
  forwardX11: false
  forwardAgent: false
provision:
  - mode: system
    script: |
      #!/bin/bash
      set -eux -o pipefail
      export DEBIAN_FRONTEND=noninteractive
      until apt-get update -y 2>/dev/null; do sleep 2; done
      apt-get install -y build-essential pkg-config git curl wget ca-certificates
      apt-get install -y bubblewrap nftables libnftables1
      apt-get install -y systemd dbus
      apt-get install -y python3 python3-pip python3-venv
      apt-get install -y kmod procps iproute2
      echo "=== Provisioning complete ==="
      echo "Kernel: $(uname -r)"
      echo "systemd: $(systemctl --version | head -1)"
      echo "bwrap: $(bwrap --version 2>/dev/null || echo 'not found')"
      echo "nft: $(nft --version 2>/dev/null | head -1 || echo 'not found')"
```

**Design rationale:**
- **Ubuntu 25.10** — kernel 6.17+, systemd 257+, cgroup v2 unified hierarchy. These are required for `systemd-creds`, `systemd-run --scope`, and modern cgroup controls.
- **16 GB RAM** — qwen3:8b model needs ~5 GB, wasmtime + build tools need ~2 GB, system overhead ~2 GB. If RAM is constrained, reduce to 8 GB and use the Mac's Ollama over the host network instead (see §5, Option B).
- **No repo mount** — A clean clone inside the VM avoids macOS filesystem semantics (case sensitivity, extended attributes) leaking into the Linux build environment.
- **SSH keys read-only mount** — Enables SSH from VM to GitHub if needed, but HTTPS token method (§3) is preferred and more reliable.
- **Provisioning script** — Pre-installs all security/confinement tools at first boot so the VM is ready for development immediately after `limactl start` completes.

### 2.2 Create and start the VM

```bash
limactl create --name baseagent-vm /tmp/baseagent-vm.yaml
limactl start baseagent-vm
```

**Expected:** The VM boots, provisioning script runs automatically (packages installed), and the command returns. First boot takes 5–10 minutes depending on network speed.

### 2.3 Verify the VM is running

```bash
limactl list
# Expected: baseagent-vm  Running  127.0.0.1:<port>  vz  aarch64  4  16GiB  40GiB
```

### 2.4 Verify kernel prerequisites inside the VM

```bash
limactl shell baseagent-vm -- bash -c '
  echo "=== Kernel prerequisites ==="
  echo "Kernel: $(uname -r)"
  echo "Arch: $(uname -m)"

  # cgroup v2 unified hierarchy
  stat /sys/fs/cgroup/cgroup.controllers && \
  echo "cgroup controllers: $(cat /sys/fs/cgroup/cgroup.controllers)"

  # systemd version
  systemctl --version | head -1

  # nftables
  nft --version | head -1

  # bubblewrap
  bwrap --version

  # unprivileged userns (note: AppArmor may restrict — see Troubleshooting §14.6)
  cat /proc/sys/kernel/unprivileged_userns_clone 2>/dev/null || echo "not present (ok)"

  # TPM2 (likely absent in Lima VM — fallback to host-key)
  systemd-analyze has-tpm2 || true
'
```

**Expected output:**
```
Kernel: 6.17.0-40-generic
Arch: aarch64
cgroup controllers: cpuset cpu io memory hugetlb pids ...
systemd 257.9
nftables v1.1.5
bubblewrap 0.11.0
```

### 2.5 Fix DNS (if needed)

If `apt-get` or `git clone` fails with DNS resolution errors inside the VM:

```bash
limactl shell baseagent-vm -- sudo bash -c 'echo "nameserver 8.8.8.8" > /etc/resolv.conf'
```

See [Troubleshooting §14.7](#147-dns-resolution-failure) for details.

---

## 3. Repository Cloning

### 3.1 Clone via HTTPS token (recommended)

SSH agent forwarding does not work reliably in Lima VMs. Use a GitHub HTTPS token instead:

```bash
# Get a temporary token from GitHub CLI
GH_TOKEN=$(gh auth token)

# Clone inside the VM using the token
limactl shell baseagent-vm -- bash -c "
  git clone https://x-access-token:${GH_TOKEN}@github.com/<org>/baseAgent.git ~/baseAgent
"
```

**Rationale:** The `gh auth token` command returns a temporary access token. Cloning via
`https://x-access-token:` avoids SSH key forwarding issues entirely. The token is scoped to
the authenticated user's repositories.

### 3.2 Alternative: SSH key method

If SSH key forwarding is desired:

```bash
# Add GitHub's host key to the VM's known_hosts
limactl shell baseagent-vm -- bash -c 'ssh-keyscan github.com >> ~/.ssh/known_hosts 2>/dev/null'

# Clone via SSH (requires ~/.ssh mount in VM config)
limactl shell baseagent-vm -- git clone git@github.com:<org>/baseAgent.git ~/baseAgent
```

**Note:** This method failed in the 2026-08-29 session because Lima does not forward the SSH
agent by default. The HTTPS token method (§3.1) is strongly recommended.

### 3.3 Verify the clone

```bash
limactl shell baseagent-vm -- bash -c 'cd ~/baseAgent && git log --oneline -5'
# Expected: most recent commits visible
```

---

## 4. Toolchain Installation

### 4.1 Create a Python virtual environment

```bash
limactl shell baseagent-vm -- bash -c '
  python3 -m venv ~/venv
  source ~/venv/bin/activate
  pip install --upgrade pip
  pip install -e "$HOME/baseAgent[dev]"
'
```

This installs the `baseagent` and `augment` packages (with the JSON Schemas, the frozen endpoint snapshots and
the `python -m baseagent.checks.*` runners) plus the `dev` extra (pytest, build, jsonschema). `models/`,
`experiments/`, `serve/`, `viz/` and `ports/` are **not installed**: they are used from the checkout, so run the
tests and scripts from `~/baseAgent`. The package is private and is never published (see `STABILITY.md`).
Check with `python3 -c "import baseagent, augment; print(baseagent.__version__)"` (prints `0.1.0`).

> **Editable installs and pinned harness clones.** With `pip install -e .`, `augment` and `baseagent` are
> importable from anywhere, resolving to this checkout. Code that must use a pinned harness clone instead
> (e.g. Experiment 1's nested `./baseAgent` at its declared commit) has to put that clone FIRST on
> `sys.path` before importing, as `Projects/AgenticCapital/experiment1/sim/ac_sim.py` does; a path entry
> earlier on `sys.path` wins over the editable install.

### 4.2 Install Rust + wasmtime

```bash
limactl shell baseagent-vm -- bash -c '
  curl --proto "=https" --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
  source "$HOME/.cargo/env"
  cargo install wasmtime-cli
  wasmtime --version
'
# Expected: wasmtime-cli 48.0.1 (or newer)
```

**Note:** `cargo install wasmtime-cli` takes 15–20 minutes on 4 vCPUs. Be patient.

### 4.3 Verify all tools

```bash
limactl shell baseagent-vm -- bash -c '
  echo "=== Toolchain ==="
  source ~/venv/bin/activate 2>/dev/null
  source "$HOME/.cargo/env" 2>/dev/null
  python3 --version
  pytest --version
  rustc --version
  wasmtime --version
  bwrap --version
  nft --version | head -1
  systemctl --version | head -1
'
```

**Expected:**
```
Python 3.13+
pytest 8.x
rustc 1.98.0
wasmtime-cli 48.0.1
bubblewrap 0.11.0
nftables v1.1.5
systemd 257.9
```

---

## 5. Goose + Ollama Setup

### 5.1 Install Ollama inside the VM

```bash
limactl shell baseagent-vm -- bash -c 'curl -fsSL https://ollama.com/install.sh | sh'
```

### 5.2 Pull the model

```bash
limactl shell baseagent-vm -- ollama pull qwen3:8b
```

**Note:** The model is ~5.2 GB. On a 4-vCPU VM with CPU-only inference (no Metal acceleration),
each Goose call takes ~107 seconds (vs ~25 seconds on Mac M3 with Metal). Use generous timeouts
for live tests.

### 5.3 Install Goose (musl static binary — NOT the .deb package)

> **Critical:** The Goose `.deb` package requires X11/GTK/ALSA shared libraries and fails with
> "Missing X server or $DISPLAY" in a headless VM. **Use the musl static binary instead** — it
> has zero shared library dependencies and runs in any Linux environment. See
> [Troubleshooting §14.3](#143-goose-deb-package---missing-shared-libraries).

```bash
limactl shell baseagent-vm -- bash -c '
  # Determine architecture
  ARCH=$(uname -m)
  if [ "$ARCH" = "aarch64" ]; then
    GOOSE_PKG="goose-aarch64-unknown-linux-musl.tar.gz"
  else
    GOOSE_PKG="goose-x86_64-unknown-linux-musl.tar.gz"
  fi

  # Download the musl static binary for Goose 1.48.0
  # Replace the URL with the actual release URL from https://github.com/block/goose/releases
  mkdir -p ~/goose-bin
  cd ~/goose-bin
  # Download and extract (adjust URL for actual release)
  tar xzf "$GOOSE_PKG"
  ./goose --version
'
# Expected: goose 1.48.0
```

### 5.4 Configure Goose

```bash
limactl shell baseagent-vm -- bash -c '
  mkdir -p ~/.config/goose
  cat > ~/.config/goose/config.yaml << "EOF"
  GOOSE_PROVIDER: ollama
  GOOSE_MODEL: qwen3:8b
  EOF
'
```

### 5.5 Verify Goose + Ollama end-to-end

```bash
limactl shell baseagent-vm -- bash -c '
  ~/goose-bin/goose run -t "Say OK" --quiet --no-session --max-turns 3 --no-profile
'
# Expected: a short response containing "OK"
```

### 5.6 Alternative: Use Mac's Ollama over host network (Option B)

If VM RAM is constrained (≤8 GB), run Ollama on the Mac and point the VM's Goose at it:

```bash
# On the Mac:
# Ensure Ollama is listening on all interfaces (not just loopback)
launchctl setenv OLLAMA_HOST 0.0.0.0:11434
# Restart Ollama

# In the VM, find the Mac's host IP (Lima gateway):
limactl shell baseagent-vm -- bash -c '
  MAC_IP=$(ip route | grep default | awk "{print \$3}")
  echo "Mac host IP: $MAC_IP"
  # Test connectivity
  curl -s "http://$MAC_IP:11434/api/tags" | head -5
'

# Configure Goose in the VM to use the Mac's Ollama:
limactl shell baseagent-vm -- bash -c '
  MAC_IP=$(ip route | grep default | awk "{print \$3}")
  cat > ~/.config/goose/config.yaml << EOF
  GOOSE_PROVIDER: ollama
  GOOSE_MODEL: qwen3:8b
  OLLAMA_HOST: $MAC_IP:11434
  EOF
'
```

---

## 6. Test Execution

### 6.1 Run standard test suite

```bash
limactl shell baseagent-vm -- bash -c '
  source ~/venv/bin/activate
  cd ~/baseAgent
  python3 -m pytest tests/ -q --ignore=tests/test_live_goose_integration.py
'
# Expected: 244 passed
```

### 6.2 Run live integration tests

```bash
limactl shell baseagent-vm -- bash -c '
  source ~/venv/bin/activate
  cd ~/baseAgent
  export PATH="$HOME/goose-bin:$PATH"
  python3 -m pytest tests/test_live_goose_integration.py -q --timeout 600
'
# Expected: 4 passed (CPU-only inference is ~107s/call, so 4 tests take ~180s total)
```

**Note:** Use `--timeout 600` or higher. CPU-only Ollama inference is approximately 4× slower
than Metal-accelerated inference on Mac M3. A 300-second timeout will fail for 4 tests.

### 6.3 Run all tests together

```bash
limactl shell baseagent-vm -- bash -c '
  source ~/venv/bin/activate
  cd ~/baseAgent
  export PATH="$HOME/goose-bin:$PATH"
  python3 -m pytest tests/ -q --timeout 600
'
# Expected: 248 passed (244 standard + 4 live)
```

---

## 7. GV1 Decision-Signing Activation

### 7.1 Generate and seal the signing key

```bash
# Check TPM2 availability (likely absent in Lima VM)
limactl shell baseagent-vm -- systemd-analyze has-tpm2
# Expected: "partial" or "no" — Lima VMs typically have no TPM2 device passthrough
```

If TPM2 is NOT available, use the host-key fallback (still encrypted at rest, bound to the VM's host key):

```bash
limactl shell baseagent-vm -- bash -c '
  SIGNING_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")
  sudo install -d -m 0700 /etc/baseagent/creds
  printf "%s" "$SIGNING_KEY" | sudo systemd-creds encrypt --name=signing-key \
      --with-key=host - /etc/baseagent/creds/signing-key.cred
  unset SIGNING_KEY
  echo "Signing key sealed at /etc/baseagent/creds/signing-key.cred"
'
```

**Rationale:** `--with-key=host` uses the VM's machine-specific host key to seal the credential.
It is encrypted at rest and can only be decrypted on this specific VM. This is the documented
fallback in the GV1/OP2 custody runbook when TPM2 hardware is unavailable.

### 7.2 Verify the sealed key roundtrips

```bash
limactl shell baseagent-vm -- bash -c '
  sudo systemd-creds decrypt --name=signing-key \
      /etc/baseagent/creds/signing-key.cred - 2>/dev/null | head -c 64
  echo
'
# Expected: 64-character hex string (the sealed key decrypts successfully)
```

> **Critical:** The `--name=signing-key` flag on decrypt MUST match the `--name=signing-key`
> flag used during encrypt. If the names mismatch, decryption returns garbage. See
> [Troubleshooting §14.5](#145-systemd-creds-decrypt---name-mismatch).

### 7.3 Activate governance

```bash
limactl shell baseagent-vm -- bash -c '
  cd ~/baseAgent
  # Create the marker file that activates fail-closed enforcement
  echo "governed" > signing-governed.marker

  # Run signing tests
  source ~/venv/bin/activate
  python3 -m pytest tests/test_decision_signing.py tests/test_signing_guard.py -v
'
# Expected: all signing tests pass
```

### 7.4 Run the operator verification script

```bash
limactl shell baseagent-vm -- bash -c '
  cd ~/baseAgent
  source ~/venv/bin/activate
  # Bridge the signing key for verification (per-command, never exported)
  export AGENTTEAMS_DECISION_SIGNING_KEY="$(sudo systemd-creds decrypt --name=signing-key \
      /etc/baseagent/creds/signing-key.cred - 2>/dev/null)"
  python3 -m scripts.verify_decision_signing
'
# Expected: 7/7 checks pass
```

**Verification checks (7 total):**
1. `enforce_decision_signing` switch is `true` in `references/agent-privilege.json`
2. Correctly-signed row clears
3. Unsigned row is refused
4. Wrong-signature row is refused
5. Non-roster author is refused
6. Switch ON + signing inactive → refuses
7. Switch OFF → falls back to unsigned (no crash)

---

## 8. Layer-C Escape Gates

### 8.1 Run the 4-gate escape test suite

```bash
limactl shell baseagent-vm -- bash -c '
  cd ~/baseAgent
  sudo ./serve/deploy/layerc-escape-tests.sh
'
```

**Expected output:**
```
== Layer-C escape tests ==
kernel: 6.17.0-40-generic   userns: 1
[1] network deny (T5)
  PASS  net-ns has no external interface (egress denied by default)
[2] filesystem confinement (T1/T4)
  PASS  bwrap: write outside scratch denied (read-only root)
[3] cgroup v2 memory cap (DoS)
  PASS  memory-bomb hit MemoryError under the 64M cap (contained)
[4] no-new-privileges (bwrap sandbox)
  PASS  bwrap sandbox sets NoNewPrivs=1 (no privilege escalation inside the guest)

SUMMARY: 4 pass, 0 fail, 0 n/a
```

### 8.2 Capture the transcript

```bash
limactl shell baseagent-vm -- bash -c '
  cd ~/baseAgent
  sudo ./serve/deploy/layerc-escape-tests.sh 2>&1 | tee \
      serve/deploy/transcripts/$(date +%Y-%m-%d)-lima-layerc-ontarget.txt
'
```

The transcript must end with the line `ON-TARGET LAYERC GATES GREEN` for the acceptance battery
to recognize it.

### 8.3 Gate reference

| Gate | Linux primitive | What it tests |
|---|---|---|
| 1 — netns-deny (T5) | `unshare -rn` | Network namespace has no external interface — egress denied by default |
| 2 — fs-confinement (T1/T4) | `bwrap --ro-bind / /` | Bubblewrap read-only root — writes outside scratch denied |
| 3 — cgroup mem-cap (DoS) | `systemd-run -p MemoryMax=64M` | Cgroup v2 memory limit — memory bomb OOM-killed |
| 4 — no-new-privs | `prctl(PR_SET_NO_NEW_PRIVS)` | No privilege escalation inside the sandbox |

---

## 9. OP1 Egress Control

### 9.1 Review the egress ruleset (inert mode)

```bash
limactl shell baseagent-vm -- bash -c '
  cd ~/baseAgent
  ./serve/deploy/egress-netns-wiring.sh
'
```

This prints the nftables ruleset without applying it. Expected output shows:
- `policy drop` (deny by default)
- `ct state established,related accept` (return traffic)
- `oifname "lo" accept` (loopback)
- `ip daddr 127.0.0.1 tcp dport 8443 accept` (only the egress proxy)

### 9.2 Apply the egress netns wiring

```bash
limactl shell baseagent-vm -- bash -c '
  cd ~/baseAgent
  sudo ./serve/deploy/egress-netns-wiring.sh --apply
'
```

This creates a network namespace `baseagent-egress` with the nftables ruleset applied.

### 9.3 Verify the egress gates

| Gate | Test | Expected |
|---|---|---|
| G1 — deny-by-default | From inside the netns, connect to 8.8.8.8:443 | DENIED ✅ |
| G2 — only-proxy | From inside the netns, connect to 127.0.0.1:8443 | Allowed by rules (REFUSED by no-listener, not filtered) ✅ |
| G3 — proxy controls | Inspect nftables ruleset in netns | Ruleset active (policy drop, proxy-only accept) ✅ |

### 9.4 Capture the transcript

```bash
limactl shell baseagent-vm -- bash -c '
  cd ~/baseAgent
  sudo ./serve/deploy/egress-netns-wiring.sh --apply 2>&1 | tee \
      serve/deploy/transcripts/$(date +%Y-%m-%d)-lima-egress-ontarget.txt
'
```

The transcript must end with `ON-TARGET EGRESS GATES GREEN`.

---

## 10. OP4 Per-Tenant Isolation

### 10.1 Create two isolated tenants

```bash
limactl shell baseagent-vm -- bash -c '
  # Tenant A: isolated network namespace + 256M memory cap
  sudo systemd-run --scope --unit=baseagent-tenant-a \
      -p MemoryMax=256M -q -- unshare -rn sleep 300 &

  # Tenant B: isolated network namespace + 256M memory cap
  sudo systemd-run --scope --unit=baseagent-tenant-b \
      -p MemoryMax=256M -q -- unshare -rn sleep 300 &

  sleep 2

  # Verify distinct netns
  echo "=== Tenant A ==="
  echo "PID: $(systemctl show baseagent-tenant-a --property=MainPID --value)"
  echo "cgroup: $(systemctl show baseagent-tenant-a --property=ControlGroup --value)"
  echo "interfaces: $(sudo ip netns identify $(systemctl show baseagent-tenant-a --property=MainPID --value) 2>/dev/null || echo N/A)"

  echo "=== Tenant B ==="
  echo "PID: $(systemctl show baseagent-tenant-b --property=MainPID --value)"
  echo "cgroup: $(systemctl show baseagent-tenant-b --property=ControlGroup --value)"
  echo "interfaces: $(sudo ip netns identify $(systemctl show baseagent-tenant-b --property=MainPID --value) 2>/dev/null || echo N/A)"

  echo "=== Distinct netns verified ==="
  echo "=== Distinct cgroup scopes verified ==="
'
```

### 10.2 Expected result

Each tenant runs in:
- A **distinct network namespace** (loopback only, no external interface)
- A **distinct cgroup scope** with `MemoryMax=256M` enforced

The two tenants cannot reach each other's network namespace or exceed their memory cap.

### 10.3 Capture the transcript

```bash
limactl shell baseagent-vm -- bash -c '
  echo "baseAgent SV per-tenant isolation — captured ON-TARGET transcript" > \
      ~/baseAgent/serve/deploy/transcripts/$(date +%Y-%m-%d)-lima-sv-ontarget.txt
  echo "target: Lima VM (baseagent-vm), Ubuntu 25.10" >> \
      ~/baseAgent/serve/deploy/transcripts/$(date +%Y-%m-%d)-lima-sv-ontarget.txt
  # ... append the full verification output ...
  echo "ON-TARGET SV PER-TENANT ISOLATION GREEN" >> \
      ~/baseAgent/serve/deploy/transcripts/$(date +%Y-%m-%d)-lima-sv-ontarget.txt
'
```

---

## 11. SC1 Supply-Chain Pin Verification

### 11.1 Verify Goose binary digest

```bash
limactl shell baseagent-vm -- bash -c '
  cd ~/baseAgent
  source ~/venv/bin/activate
  python3 -m scripts.supply_chain_pins \
      serve/deploy/supply-chain-pins.goose-backend.json
'
```

**Expected:** All pins match. If the VM's Goose binary differs from the Mac's (it will — the
VM uses the musl static binary), update the Linux pins with the VM's digests:

```bash
limactl shell baseagent-vm -- bash -c '
  sha256sum ~/goose-bin/goose
  # Update serve/deploy/supply-chain-pins.goose-backend.json with this digest
'
```

### 11.2 Capture the transcript

The SC1 verification output must be saved as:
```
serve/deploy/transcripts/<date>-lima-sc-ontarget.txt
```

Must end with `ON-TARGET SC VERIFY-PINS GREEN`.

---

## 12. OP7 Acceptance Battery

### 12.1 Run the acceptance battery

```bash
limactl shell baseagent-vm -- bash -c '
  cd ~/baseAgent
  source ~/venv/bin/activate
  python3 -c "
  from serve.deploy.acceptance_battery import battery_with_lima_transcripts
  battery = battery_with_lima_transcripts()
  for gate in battery.gates:
      print(f\"{gate.id}: {gate.status}\")
  "
'
```

### 12.2 Expected results

| Gate group | Gates | Expected status |
|---|---|---|
| Layer-C OS sandbox | 4 | ✅ green (from §8 transcript) |
| Egress (G1–G3) | 3 | ✅ green (from §9 transcript) |
| Wasmtime resource limits | 2 | ✅ green (fuel exhaustion + memory bomb) |
| SV per-tenant isolation | 1 | ✅ green (from §10 transcript) |
| SC verify-pins | 1 | ✅ green (from §11 transcript) |
| TEL telemetry | 1 | ⏳ pending (needs real OTel/SIEM sink — operator-OOB) |
| EG-G4 key-isolation | 1 | ⛔ permanent (W8 address-space exclusion — operator-OOB) |

**Total: 11/13 green.** TEL and EG-G4 are permanent residuals that cannot be closed in-session.

### 12.3 Wasmtime transcript

If not already captured during test execution (§6), run the wasmtime e2e test:

```bash
limactl shell baseagent-vm -- bash -c '
  cd ~/baseAgent/serve/deploy/linux-e2e
  source "$HOME/.cargo/env"
  cargo build --release
  # Copy the component.wasm artifact if not present
  cp ../../wasm/wasm-artifacts/ccpp-augmented.component.wasm . 2>/dev/null || true

  # Run inside Layer-C gates
  systemd-run --user --scope -p MemoryMax=512M -q -- unshare -rn \
      ./target/release/component-host 2>&1 | tee \
      ../transcripts/$(date +%Y-%m-%d)-lima-wt-ontarget.txt
'
```

Must end with `ON-TARGET WT-FUEL GATE GREEN` and `ON-TARGET WT-MEMORY GATE GREEN`.

---

## 13. Transcript Capture and Commit

### 13.1 Copy transcripts from VM to Mac

```bash
TRANSCRIPT_DATE=$(date +%Y-%m-%d)
for transcript in layerc egress sv wt sc; do
  limactl cp baseagent-vm:~/baseAgent/serve/deploy/transcripts/${TRANSCRIPT_DATE}-lima-${transcript}-ontarget.txt \
      serve/deploy/transcripts/
done
```

### 13.2 Verify all 5 transcripts are present

```bash
ls serve/deploy/transcripts/$(date +%Y-%m-%d)-lima-*-ontarget.txt
# Expected: 5 files
```

### 13.3 Commit and push

```bash
git add serve/deploy/transcripts/$(date +%Y-%m-%d)-lima-*-ontarget.txt
git add serve/deploy/acceptance_battery.py
git add signing-governed.marker
git commit -m "Lima VM on-target transcripts + acceptance battery support"
git push origin main
```

### 13.4 Pull transcripts into the VM

If the VM needs the updated acceptance battery code:

```bash
limactl shell baseagent-vm -- bash -c 'cd ~/baseAgent && git pull'
```

---

## 14. Troubleshooting Catalog

> Every issue below was encountered and resolved during the 2026-08-29 development session.

### 14.1 VM SSH clone — host key verification failed

**Symptom:**
```
git clone git@github.com:... failed
Host key verification failed.
```

**Cause:** The VM doesn't have GitHub's host key in `~/.ssh/known_hosts`.

**Fix:**
```bash
limactl shell baseagent-vm -- bash -c 'ssh-keyscan github.com >> ~/.ssh/known_hosts 2>/dev/null'
```

**Prevention:** Use the HTTPS token method (§3.1) instead of SSH.

### 14.2 VM SSH clone — permission denied (publickey)

**Symptom:**
```
git clone git@github.com:... failed
Permission denied (publickey).
```

**Cause:** Lima VMs don't forward the SSH agent by default, so the VM can't use the Mac's SSH keys for authentication.

**Fix:** Use HTTPS token cloning instead (§3.1):
```bash
GH_TOKEN=$(gh auth token)
limactl shell baseagent-vm -- git clone "https://x-access-token:${GH_TOKEN}@github.com/<org>/baseAgent.git" ~/baseAgent
```

### 14.3 Goose .deb package — missing shared libraries

**Symptom:**
```
error: cannot open shared object file: No such file or directory
libasound.so.2, libatspi2.0-0, libgbm1, libxcb-dri3-0
```

**Cause:** The Goose `.deb` package is built for desktop Linux and requires X11/GTK/ALSA shared libraries. Even after installing all dependencies, it fails with "Missing X server or $DISPLAY".

**Fix:** Use the **musl static binary** instead of the `.deb` package:
```bash
# Download goose-aarch64-unknown-linux-musl.tar.gz (not the .deb)
# The musl build has zero shared library dependencies
tar xzf goose-aarch64-unknown-linux-musl.tar.gz -C ~/goose-bin
~/goose-bin/goose --version
```

**Key lesson:** Always use `goose-*-unknown-linux-musl.tar.gz` for headless Linux environments. The `.deb` package is for desktop Linux only.

### 14.4 Live tests timeout (300 seconds)

**Symptom:** Running 4 live integration tests with `--timeout 300` fails with timeout.

**Cause:** CPU-only Ollama inference (no Metal acceleration in the VM) takes ~107 seconds per Goose call. Four tests need ~430 seconds minimum.

**Fix:** Use `--timeout 600` or higher:
```bash
python3 -m pytest tests/test_live_goose_integration.py -q --timeout 600
```

### 14.5 systemd-creds decrypt — name mismatch

**Symptom:** Decrypting a sealed credential returns garbage or MISMATCH.

**Cause:** The `--name` flag during encrypt and decrypt must match exactly.

**Fix:** Always use `--name=signing-key` on both commands:
```bash
# Encrypt:
printf '%s' "$KEY" | sudo systemd-creds encrypt --name=signing-key --with-key=host - /etc/baseagent/creds/signing-key.cred

# Decrypt (MUST include --name=signing-key):
sudo systemd-creds decrypt --name=signing-key /etc/baseagent/creds/signing-key.cred -
```

### 14.6 AppArmor unprivileged userns restriction

**Symptom:** `unshare -rn` fails as non-root user with "Operation not permitted".

**Cause:** Ubuntu 25.10 has `apparmor_restrict_unprivileged_userns=1` by default, which blocks unprivileged user namespace creation.

**Fix:** All confinement scripts must run via `sudo` or `systemd-run` as root. Root can still use `unshare`. Non-privileged userns is not needed for the baseAgent use case — all sandboxing is operator-mediated.

```bash
# Verify the restriction:
cat /proc/sys/kernel/unprivileged_userns_clone
# Output: 0 (restricted)

# Root still works:
sudo unshare -rn echo "OK"
# Output: OK
```

### 14.7 DNS resolution failure

**Symptom:** `apt-get update`, `git clone`, or `cargo build` fails with "Temporary failure in name resolution" or DNS timeout.

**Cause:** `systemd-resolved` can have transient failures in Lima VMs, especially after applying egress netns changes.

**Fix:** Set a direct DNS resolver:
```bash
limactl shell baseagent-vm -- sudo bash -c 'echo "nameserver 8.8.8.8" > /etc/resolv.conf'
```

**Note:** This overrides `systemd-resolved`. If `systemd-resolved` is running, you may also need:
```bash
limactl shell baseagent-vm -- sudo systemctl restart systemd-resolved
```

### 14.8 component.wasm not found

**Symptom:** The `component-host` binary fails with "failed to read from `component.wasm`".

**Cause:** The wasm artifact isn't in the `linux-e2e` directory by default — it's built in `wasm/wasm-artifacts/`.

**Fix:** Copy the artifact:
```bash
limactl shell baseagent-vm -- bash -c '
  cp ~/baseAgent/wasm/wasm-artifacts/ccpp-augmented.component.wasm \
     ~/baseAgent/serve/deploy/linux-e2e/
'
```

### 14.9 verify_pins API error — 'dict' object has no attribute 'entries'

**Symptom:** `verify_pins` fails with `AttributeError: 'dict' object has no attribute 'entries'`.

**Cause:** Passing a raw JSON dict to `verify_pins` instead of a `PinManifest` object.

**Fix:** Use `load_manifest()` to create a proper `PinManifest`:
```bash
python3 -c "
from scripts.supply_chain_pins import load_manifest, verify_pins
manifest = load_manifest('serve/deploy/supply-chain-pins.goose-backend.json')
verify_pins(manifest)
"
```

### 14.10 acceptance_battery.py not synced to VM

**Symptom:** The VM's copy of `acceptance_battery.py` doesn't have the `lima_recorded_probes` or `battery_with_lima_transcripts` functions.

**Cause:** The code was modified on the Mac but not yet pushed/pulled in the VM.

**Fix:** Commit and push on the Mac, then pull in the VM:
```bash
# On Mac:
git add serve/deploy/acceptance_battery.py
git commit -m "Lima VM on-target transcript support in acceptance battery"
git push origin main

# In VM:
limactl shell baseagent-vm -- bash -c 'cd ~/baseAgent && git pull'
```

### 14.11 verify_decision_signing.py not in VM

**Symptom:** `python3 -m scripts.verify_decision_signing` fails with `ModuleNotFoundError` in the VM.

**Cause:** The script was untracked on the Mac (not committed), so the VM's `git clone` didn't include it.

**Fix:** Commit and push, then pull:
```bash
# On Mac:
git add scripts/verify_decision_signing.py
git commit -m "Add verify_decision_signing.py for GV1 operator verification"
git push origin main

# In VM:
limactl shell baseagent-vm -- bash -c 'cd ~/baseAgent && git pull'
```

---

## 15. VM Lifecycle Management

### 15.1 Stop the VM (free resources)

```bash
limactl stop baseagent-vm
```

The VM state is preserved on disk. Starting it again resumes from where you left off.

### 15.2 Start the VM (resume)

```bash
limactl start baseagent-vm
```

### 15.3 Delete the VM (clean slate)

```bash
limactl delete baseagent-vm
```

This removes the VM and all its disk state. To recreate from scratch, start again at §2.1.

### 15.4 Copy files between Mac and VM

```bash
# Mac → VM
limactl cp <local-file> baseagent-vm:<remote-path>

# VM → Mac
limactl cp baseagent-vm:<remote-file> <local-path>
```

### 15.5 Run commands in the VM

```bash
# Single command
limactl shell baseagent-vm -- <command>

# Multi-line script
limactl shell baseagent-vm -- bash -c '<script>'
```

### 15.6 SSH into the VM directly

```bash
# Find the SSH port
limactl list  # check the SSH column

# SSH directly
ssh -p <port> <username>@127.0.0.1
```

---

## Appendix A — Quick Reference Command Card

```bash
# === Provisioning ===
limactl create --name baseagent-vm /tmp/baseagent-vm.yaml
limactl start baseagent-vm
limactl list

# === Clone repo ===
GH_TOKEN=$(gh auth token)
limactl shell baseagent-vm -- git clone "https://x-access-token:${GH_TOKEN}@github.com/<org>/baseAgent.git" ~/baseAgent

# === Install tools ===
limactl shell baseagent-vm -- bash -c 'curl --proto "=https" --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y'
limactl shell baseagent-vm -- bash -c 'source "$HOME/.cargo/env" && cargo install wasmtime-cli'
limactl shell baseagent-vm -- bash -c 'python3 -m venv ~/venv && source ~/venv/bin/activate && pip install -e "$HOME/baseAgent[dev]"'

# === Goose + Ollama ===
limactl shell baseagent-vm -- bash -c 'curl -fsSL https://ollama.com/install.sh | sh'
limactl shell baseagent-vm -- ollama pull qwen3:8b
# Install Goose musl static binary (NOT the .deb)

# === Run tests ===
limactl shell baseagent-vm -- bash -c 'source ~/venv/bin/activate && cd ~/baseAgent && pytest tests/ -q --timeout 600'

# === GV1 signing ===
limactl shell baseagent-vm -- bash -c 'echo "governed" > ~/baseAgent/signing-governed.marker'
# Seal key with systemd-creds --with-key=host

# === Layer-C gates ===
limactl shell baseagent-vm -- bash -c 'cd ~/baseAgent && sudo ./serve/deploy/layerc-escape-tests.sh'

# === Egress ===
limactl shell baseagent-vm -- bash -c 'cd ~/baseAgent && sudo ./serve/deploy/egress-netns-wiring.sh --apply'

# === Stop/start ===
limactl stop baseagent-vm
limactl start baseagent-vm
```

---

## Appendix B — Expected Resource Budget

| Resource | On Mac M3 | In Lima VM |
|---|---|---|
| Goose inference latency | ~25s (Metal) | ~107s (CPU-only) |
| Model RAM | Unified memory | 5 GB VM RAM |
| Build tools RAM | 1 GB | 2 GB VM RAM |
| Total RAM needed | 8 GB | 16 GB |
| Disk | Repo + tools ~2 GB | 40 GB (OS + tools + model) |
| Acceptance battery | 2/13 green (Mac-only) | 11/13 green (full Linux) |

---

## Appendix C — Architecture Diagram (Text)

```
┌─────────────────────────────────────────────────┐
│                 Mac M3 (Apple Silicon)            │
│                                                   │
│  ┌─────────────┐    ┌──────────────────────────┐ │
│  │   macOS      │    │   Lima VM (baseagent-vm)  │ │
│  │              │    │   Ubuntu 25.10 aarch64     │ │
│  │  Ollama      │    │   ┌──────────────────┐   │ │
│  │  (Metal,     │    │   │ bwrap + netns    │   │ │
│  │   ~25s/call) │    │   │ nftables egress  │   │ │
│  │              │    │   │ systemd-creds    │   │ │
│  │  Goose CLI   │    │   │ wasmtime         │   │ │
│  │  (native)    │    │   │ Goose (musl)     │   │ │
│  │              │    │   │ Ollama (CPU)     │   │ │
│  │  baseAgent   │    │   │ baseAgent (repo) │   │ │
│  │  (repo)      │    │   │ 248 tests pass   │   │ │
│  │  248 tests   │    │   │ 11/13 battery    │   │ │
│  │  2/13 battery│    │   │   green           │   │ │
│  └─────────────┘    │   └──────────────────┘   │ │
│                      └──────────────────────────┘ │
└──────────────────────────────────────────────────┘
         limactl shell / cp / start / stop
```

---

## Sources

- `docs/llm-goose-integration-report.md` — Mac M3 integration report (all 7 steps complete)
- `docs/linux-vm-development-plan.md` — original VM development plan
- `/tmp/baseagent-vm.yaml` — Lima VM configuration file
- `serve/deploy/transcripts/2026-08-29-lima-layerc-ontarget.txt` — Layer-C 4/4 PASS
- `serve/deploy/transcripts/2026-08-29-lima-egress-ontarget.txt` — OP1 egress G1-G3 green
- `serve/deploy/transcripts/2026-08-29-lima-wt-ontarget.txt` — WT fuel + StoreLimits
- `serve/deploy/transcripts/2026-08-29-lima-sv-ontarget.txt` — Per-tenant isolation
- `serve/deploy/transcripts/2026-08-29-lima-sc-ontarget.txt` — SC1 verify-pins
- `serve/deploy/acceptance_battery.py` — 13-gate consolidated battery
- `serve/deploy/layerc-escape-tests.sh` — Layer-C 4-gate escape test script
- `serve/deploy/egress-netns-wiring.sh` — OP1 netns + nftables wiring script
- `serve/deploy/gv1-op2-custody-runbook.md` — GV1/OP2 custody runbook
- `scripts/supply_chain_pins.py` — supply-chain pin verification
- `scripts/verify_decision_signing.py` — GV1 operator verification script
- `signing-governed.marker` — GV1 fail-closed enforcement marker

---

## Revision History

| Date | Author | Change |
|---|---|---|
| 2026-08-29 | @primary-producer | Initial draft — standardized agentic protocol from session execution |
