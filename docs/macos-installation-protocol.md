# macOS Installation — Agentic Protocol

> **Purpose:** Standardized, step-by-step protocol for installing and validating baseAgent with LLM integration (Goose + Ollama) on a native macOS system (Apple Silicon). Designed for an AI agent or human operator to follow sequentially.
>
> **Scope:** Covers everything achievable on macOS natively — Ollama with Metal acceleration, Goose via Homebrew, baseAgent repository, Python environment, test execution, SC1 supply-chain pin verification, GV1 decision-signing (Keychain custody), agentteams integration, and macOS-specific confinement notes. For Linux-only operations (Layer-C OS sandbox, OP1 egress sole-egress, OP4 per-tenant isolation), cross-references to `docs/lima-vm-agentic-protocol.md` are provided.
>
> **Prerequisites:** macOS 13+ (Ventura or later), Apple Silicon (M1/M2/M3/M4), administrator access, Homebrew installed.
>
> **Last verified:** 2026-08-29 on macOS 26.5.2 (Build 25F84), Apple Silicon arm64.

---

## Table of Contents

1. [Prerequisites and System Verification](#1-prerequisites-and-system-verification)
2. [Ollama Installation and Model Pull](#2-ollama-installation-and-model-pull)
3. [Goose Installation and Provider Configuration](#3-goose-installation-and-provider-configuration)
4. [baseAgent Repository Clone and Python Environment](#4-baseagent-repository-clone-and-python-environment)
5. [Test Execution — Standard and Live](#5-test-execution--standard-and-live)
6. [SC1 Supply-Chain Pin Verification (Mac)](#6-sc1-supply-chain-pin-verification-mac)
7. [GV1 Decision-Signing — Keychain Custody (Mac)](#7-gv1-decision-signing--keychain-custody-mac)
8. [agentteams Integration](#8-agentteams-integration)
9. [macOS Seatbelt Confinement — Partial](#9-macos-seatbelt-confinement--partial)
10. [What Cannot Run Natively on macOS](#10-what-cannot-run-natively-on-macos)
11. [Troubleshooting Catalog](#11-troubleshooting-catalog)
12. [VM Lifecycle and Quick Reference](#12-vm-lifecycle-and-quick-reference)

### Appendices

- [A. Quick Reference Command Card](#appendix-a-quick-reference-command-card)
- [B. Expected Resource Budget](#appendix-b-expected-resource-budget)
- [C. Architecture Diagram — macOS Native](#appendix-c-architecture-diagram--macos-native)

---

## 1. Prerequisites and System Verification

### 1.1 Required Hardware and Software

| Requirement | Minimum | Verified On |
|-------------|---------|-------------|
| Mac hardware | Apple Silicon (M1+) | M3 (arm64) |
| macOS version | 13.0 (Ventura) | 26.5.2 (Build 25F84) |
| Homebrew | 4.0+ | 6.0.20 |
| Python | 3.10+ | 3.12.7 (Anaconda) |
| Disk space | 8 GB (model + repo) | — |
| RAM | 16 GB recommended | — |

### 1.2 Verify macOS Version and Architecture

```bash
sw_vers
```

**Expected output (or equivalent):**
```
ProductName:        macOS
ProductVersion:     26.5.2
BuildVersion:       25F84
```

```bash
uname -m
```

**Expected output:**
```
arm64
```

> **If `uname -m` returns `x86_64`:** This protocol targets Apple Silicon. On Intel Macs, Ollama will run without Metal acceleration (CPU-only) and Goose may require different installation steps. Proceed at your own risk.

### 1.3 Verify Homebrew

```bash
brew --version
```

**Expected output (or equivalent):**
```
Homebrew 6.0.20-54-gb42173b
```

> **If Homebrew is not installed:**
> ```bash
> /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
> ```
> Follow on-screen instructions, then reload your shell.

### 1.4 Verify Python

```bash
python3 --version
```

**Expected output:**
```
Python 3.12.7
```

> **If Python 3.10+ is not available:** Install Anaconda or use `brew install python@3.12`.

```bash
which python3
```

**Expected output (or equivalent):**
```
/opt/anaconda3/bin/python3
```

> The baseAgent repository does not require a virtualenv when using Anaconda. If you prefer a venv, create one with `python3 -m venv .venv && source .venv/bin/activate` before proceeding to §4.

---

## 2. Ollama Installation and Model Pull

### 2.1 Install Ollama

**Option A — Homebrew (recommended):**
```bash
brew install ollama
```

**Option B — Official installer:**
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

### 2.2 Verify Ollama Installation

```bash
ollama --version
```

**Expected output (or equivalent):**
```
ollama version is 0.32.15
```

> Metal acceleration is automatic on Apple Silicon. No separate GPU driver installation is needed.

### 2.3 Start the Ollama Service

```bash
# Start as a background service (recommended)
brew services start ollama

# Or start manually in a terminal
ollama serve
```

Verify the service is reachable:

```bash
curl -s http://localhost:11434/api/version
```

**Expected output:**
```json
{"name":"ollama","version":"0.32.15"}
```

> **If the service is not reachable:** Check `brew services list` for status. Restart with `brew services restart ollama`.

### 2.4 Pull the Integration Test Model

```bash
ollama pull qwen3:8b
```

**Expected output:**
```
pulling manifest...
pulling 8b... 100% ▕████████████████████████▏ ...
verifying sha256 digest
writing manifest
success
```

Verify the model is available:

```bash
ollama list
```

**Expected output (qwen3:8b should appear):**
```
NAME            ID            SIZE     MODIFIED
qwen3:8b        ...           5.2 GB   ...
...
```

> **Note:** The `qwen3:8b` model (~5.2 GB) is the model used by baseAgent's live integration tests via `augment/live_goose.py`. Other models (deepseek-r1:32b, qwen3.6:35b-a3b, etc.) may also be installed but are not required for the test battery.

### 2.5 Quick Model Smoke Test

```bash
ollama run qwen3:8b "Say hello in one sentence."
```

**Expected output:** A coherent one-sentence response. If this times out or produces garbage, resolve before proceeding — the test battery depends on a working model.

> **Performance note:** On M3 with Metal acceleration, expect ~25s per Goose invocation. CPU-only (Intel Mac or Lima VM) is ~107s/call. Adjust timeouts accordingly.

---

## 3. Goose Installation and Provider Configuration

### 3.1 Install Goose via Homebrew

```bash
brew install block-goose-cli
```

### 3.2 Verify Goose Installation

```bash
which goose
```

**Expected output:**
```
/opt/homebrew/bin/goose
```

```bash
goose version
```

**Expected output (or equivalent):**
```
goose version 1.37.0
```

### 3.3 Record Goose Binary SHA-256 (for SC1 verification)

```bash
shasum -a 256 "$(which goose)"
```

**Expected output:**
```
172a82829808953b6a2d1f7a895769370f4797229b6482a194a0c07641ecc1a9  /opt/homebrew/bin/goose
```

> Record this hash. It must match the SC1 pin in `serve/deploy/supply-chain-pins.goose-backend.mac.json` (see §6).

### 3.4 Goose Provider Configuration

Goose reads its configuration from `~/.config/goose/config.yaml`. The baseAgent live integration (`augment/live_goose.py`) **explicitly overrides** provider settings via environment variables in `base_env`, so the config.yaml defaults do not affect baseAgent. However, a minimal working config is recommended:

```bash
# Create config directory if it doesn't exist
mkdir -p ~/.config/goose
```

The key settings that baseAgent relies on:

| Setting | Value | Source |
|---------|-------|--------|
| `GOOSE_PROVIDER` | `ollama` | Set in `live_goose.py` `base_env` |
| `GOOSE_MODEL` | `qwen3:8b` | Set in `live_goose.py` `base_env` |
| `OLLAMA_HOST` | `http://localhost:11434` | Set in `live_goose.py` `base_env` |
| `GOOSE_SANDBOX` | `1` | Set by `GooseBackendTransport` when `sandbox=True` |

> **Important:** baseAgent's `GooseBackendTransport` constructs a clean environment for each Goose subprocess invocation. It does **not** depend on `~/.config/goose/config.yaml` for provider selection. The `base_env` in `live_goose.py` explicitly sets `GOOSE_PROVIDER=ollama` and `GOOSE_MODEL=qwen3:8b`. Any existing Goose config is not read by baseAgent's transport layer.

### 3.5 Verify Goose Can Reach Ollama

```bash
GOOSE_PROVIDER=ollama GOOSE_MODEL=qwen3:8b OLLAMA_HOST=http://localhost:11434 \
  goose run -t "Say hello in one word." --quiet --no-session --max-turns 1 --no-profile
```

**Expected output:** A single-word response (e.g., "Hello!"). If this fails, verify:
1. Ollama service is running (`brew services list | grep ollama`)
2. The model is pulled (`ollama list | grep qwen3:8b`)
3. No firewall is blocking localhost:11434

---

## 4. baseAgent Repository Clone and Python Environment

### 4.1 Clone the Repository

```bash
cd ~/githubrepositories
git clone https://github.com/<org>/baseAgent.git
cd baseAgent
```

> If you already have the repository cloned, pull the latest:
> ```bash
> cd ~/githubrepositories/baseAgent
> git pull --rebase
> ```

### 4.2 Install Python Dependencies

Using Anaconda (no venv needed), from the repository root:

```bash
pip install -e .            # the baseagent and augment packages (stdlib only, no dependencies)
pip install -e ".[dev]"     # or: also pytest, build and jsonschema, for running the tests
```

> If using a virtualenv:
> ```bash
> python3 -m venv .venv
> source .venv/bin/activate
> pip install -e ".[dev]"
> ```

What gets installed (v0.1, `pyproject.toml`): the `baseagent` and `augment` packages (with `augment.backends`),
the JSON Schemas (`baseagent/schemas/`) and the frozen endpoint snapshots (`augment/backends/snapshots/`), and the
check runners (`python -m baseagent.checks.manifest | trace | drift`). `models/`, `experiments/`, `serve/`, `viz/`
and `ports/` are **not installed**: they are used from the checkout, so run the tests and scripts from the
repository root. The package is private and is never published; see `STABILITY.md`.

> **Editable installs and pinned harness clones.** With `pip install -e .`, `augment` and `baseagent` are
> importable from anywhere, resolving to this checkout. Code that must use a pinned harness clone instead
> (e.g. Experiment 1's nested `./baseAgent` at its declared commit) has to put that clone FIRST on
> `sys.path` before importing, as `Projects/AgenticCapital/experiment1/sim/ac_sim.py` does; a path entry
> earlier on `sys.path` wins over the editable install.

> Offline (no index reachable): `pip install -e . --no-build-isolation` works with the `setuptools` already in
> the environment (>= 64); the `[dev]` extra needs an index or pre-downloaded wheels.

Check:

```bash
python3 -c "import baseagent, augment; print(baseagent.__version__)"   # 0.1.0
```

### 4.3 Verify pytest is Available

```bash
pytest --version
```

**Expected output:**
```
pytest 9.0.2
```

> If pytest is missing: `pip install pytest pytest-timeout`

### 4.4 Verify Test Collection

```bash
python3 -m pytest tests/ -q --co | tail -5
```

**Expected output:**
```
248 tests collected in 1.23s
```

> The 248 tests consist of 244 standard tests + 4 live integration tests (marked `@pytest.mark.live`).

---

## 5. Test Execution — Standard and Live

### 5.1 Standard Test Suite (244 tests)

```bash
python3 -m pytest tests/ -q -m "not live"
```

**Expected output:**
```
244 passed in 12.45s
```

> All 244 standard tests should pass. If any fail, resolve before proceeding to live tests.

### 5.2 Live Integration Tests (4 tests)

The live tests require Ollama running with `qwen3:8b` loaded. They exercise the full Goose → Ollama → baseAgent capability path:

1. **Live LLM response** — verifies Goose returns a non-empty response via Ollama
2. **Revocation** — verifies that a revoked capability blocks the `ask()` call (fail-closed)
3. **Budget attenuation** — verifies that budget exhaustion blocks further calls
4. **Caveat attenuation** — verifies that caveats constrain the prompt sent to the model

```bash
python3 -m pytest tests/test_live_goose_integration.py -q --timeout 300
```

**Expected output:**
```
4 passed in 120.50s
```

> **Performance note:** Each live test invokes Goose once (~25s on M3 with Metal). The full live suite takes ~100-120s. On slower Macs or CPU-only, use `--timeout 600`.
>
> **If live tests timeout:** Verify Ollama is running and the model is loaded. Check `ollama ps` to see if the model is currently in memory. A cold model load can add 10-15s to the first call.

### 5.3 Full Test Suite (optional — run everything)

```bash
python3 -m pytest tests/ -q --timeout 300
```

**Expected output:**
```
248 passed in 132.67s
```

---

## 6. SC1 Supply-Chain Pin Verification (Mac)

### 6.1 Overview

SC1 (Supply-Chain Integrity) verifies that the Goose binary, recipe bundle, Ollama runtime, and model reference match pinned SHA-256 digests. The Mac-specific pin manifest is at:

```
serve/deploy/supply-chain-pins.goose-backend.mac.json
```

### 6.2 Pin Manifest Contents

The manifest contains four pinned entries:

| Entry | Description | Pinned Value |
|-------|-------------|-------------|
| `goose` | Goose CLI binary (Homebrew) | SHA-256: `172a82829808953b6a2d1f7a895769370f4797229b6482a194a0c07641ecc1a9` |
| `goose-recipe-bundle` | baseAgent Goose recipe bundle | SHA-256: `475044bd3868cf973593ecb4db95747facdae68806372962882c973a2de62fda` |
| `ollama` | Ollama binary | SHA-256 digest of installed `ollama` binary |
| `model` | qwen3:8b model | SHA-256 digest of model manifest |

### 6.3 Verify Pins Programmatically

**Schema-validate** a (strict-schema) manifest with the module CLI — positional `<manifest>`, no
`verify` subcommand:

```bash
python3 -m scripts.supply_chain_pins serve/deploy/supply-chain-pins.goose-backend.json
```

**Digest verification is programmatic and fail-closed.** The real API is
`verify_pins(manifest, resolver, *, present_keys=None) -> AttestationRecord` — you pass a `resolver`
that maps each pin to the digest actually installed on this host; `verify_pins` **RAISES
`PinVerificationError` on any mismatch, missing, or unpinned-but-present dependency**, and on success
returns a single **UNSIGNED** `AttestationRecord` (a description of what was checked — NOT per-pin
PASS/FAIL objects, and NOT a cryptographic attestation). Sketch:

```python
from scripts.supply_chain_pins import load_manifest, verify_pins, PinVerificationError
manifest = load_manifest('serve/deploy/supply-chain-pins.goose-backend.json')
try:
    record = verify_pins(manifest, my_host_digest_resolver)   # resolver: name -> installed sha256
    print("ALL PINS VERIFIED:", [e["name"] for e in record.verified])
except PinVerificationError as e:
    print("PIN MISMATCH — do not proceed:", e)                # supply-chain tamper / version drift
```

> Note: the hand-maintained `…goose-backend.mac.json` uses a looser schema (its `ollama`/`model`
> entries omit `source`/`sha256`), so `load_manifest` — which enforces the strict schema — will not
> load it directly. For the macOS components, verify the `goose`/`ollama`/`model` digests against the
> pinned values in §6.2 using the manual step in §6.4.

> **If any pin fails:** Do not proceed. Reinstall the failing component and re-verify. A pin mismatch indicates supply-chain tampering or version drift.

### 6.4 Manual Goose Binary Verification

```bash
ACTUAL=$(shasum -a 256 "$(which goose)" | awk '{print $1}')
EXPECTED="172a82829808953b6a2d1f7a895769370f4797229b6482a194a0c07641ecc1a9"
if [ "$ACTUAL" = "$EXPECTED" ]; then
    echo "PASS: Goose binary matches pinned SHA-256"
else
    echo "FAIL: Goose binary mismatch"
    echo "  expected: $EXPECTED"
    echo "  actual:   $ACTUAL"
fi
```

**Expected output:**
```
PASS: Goose binary matches pinned SHA-256
```

---

## 7. GV1 Decision-Signing — Keychain Custody (Mac)

### 7.1 Overview

GV1 (Governance Version 1) enforces decision-signing using an HMAC key. On macOS, the signing key is stored in the **macOS Keychain** (the Mac-native analog of Linux's `systemd-creds` sealing). The key never appears in environment variables, files, or process arguments.

### 7.2 Generate and Store the Signing Key

```bash
# Generate a 32-byte random key and store in Keychain
KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")
security add-generic-password -a "$USER" -s "baseagent-decision-key" -w "$KEY" -U
# Clear the key from shell history
unset KEY
history -d $(history 1)
```

> **Note:** The `-U` flag updates the entry if it already exists. Use this to rotate keys.

### 7.3 Verify the Key is Stored

```bash
security find-generic-password -a "$USER" -s "baseagent-decision-key" -w
```

**Expected output:** A 64-character hex string (the signing key).

> **If prompted for permission:** Allow `security` (or the calling terminal app) access to the Keychain item. Click "Always Allow" for automated use.

### 7.4 Activate GV1 Enforcement

The `signing-governed.marker` file activates fail-closed GV1 enforcement. When present, all `ask()` calls must produce a valid HMAC signature or be rejected.

```bash
echo "governed" > signing-governed.marker
```

Verify activation:

```bash
cat signing-governed.marker
```

**Expected output:**
```
governed
```

### 7.5 Run the GV1 Verification Script

The script REQUIRES `AGENTTEAMS_DECISION_SIGNING_KEY` in the environment (inject it per-command from
Keychain service `baseagent-decision-key`); with no key it prints a notice and exits 2.

```bash
AGENTTEAMS_DECISION_SIGNING_KEY="$(security find-generic-password -s baseagent-decision-key -w)" \
  python3 scripts/verify_decision_signing.py
```

**Expected output** (7 fail-closed checks, each `[ok  ]`):
```
  [ok  ] enforce_decision_signing switch reads TRUE
  [ok  ] a correctly-signed authorizing row CLEARS
  [ok  ] an unsigned row is REFUSED (signing active)
  [ok  ] a wrong-signature row is REFUSED
  [ok  ] a non-roster author is REFUSED (no self-clear)
  [ok  ] switch ON + signing inactive REFUSES an unsigned row
  [ok  ] switch OFF falls back to author-only (switch confirmed to gate)

  ALL CHECKS PASSED (7/7)
```

> **If any check fails:** The verification script provides diagnostic output. Common issues:
> - Key not in Keychain (re-run §7.2)
> - Marker file missing (re-run §7.4)
> - Key retrieval blocked by Keychain permissions (grant "Always Allow" in the Keychain prompt)

### 7.6 Key Custody Model

| Aspect | Linux (Lima VM) | macOS (Native) |
|--------|-----------------|----------------|
| Storage | `systemd-creds --with-key=host` | macOS Keychain |
| Retrieval | `systemd-creds decrypt` | `security find-generic-password -w` |
| Process env exposure | Sealed, decrypted only in service | Retrieved at runtime, not persisted |
| Rotation | Re-seal with new key | `security add-generic-password -U` |

---

## 8. agentteams Integration

### 8.1 Overview

agentteams is a CLI tool that generates coordinated AI agent teams. baseAgent is registered with agentteams and uses Goose recipes (31 YAML files in `.goose/recipes/`) as part of its agent infrastructure.

### 8.2 Install agentteams (Editable)

```bash
cd ~/githubrepositories
git clone https://github.com/<org>/agentteams.git
cd agentteams
pip install -e .
```

> If already cloned, pull latest: `cd ~/githubrepositories/agentteams && git pull && pip install -e .`

### 8.3 Verify Installation

```bash
pip3 show agentteams
```

**Expected output (or equivalent):**
```
Name: agentteams
Version: 1.0.0rc6
Location: /Users/<user>/githubrepositories/agentteams
Editable: True
```

### 8.4 Verify baseAgent Registration

```bash
# List Goose recipes in baseAgent
ls .goose/recipes/*.yaml | wc -l
```

**Expected output:**
```
      31
```

```bash
# Verify agentteams can see baseAgent
agentteams --query-index "baseAgent LLM integration" --query-strategy vector
```

> A top score >= 0.30 indicates a reliable hit. If no results appear, verify that the agentteams editable install points to the correct repository path.

### 8.5 Goose Recipe Structure

The `.goose/recipes/` directory contains 31 YAML files that define agent behaviors, tool usage patterns, and workflow steps. These recipes are consumed by Goose when invoked through the `GooseBackendTransport` with the `--recipe` flag.

To verify a specific recipe is valid:

```bash
# List all recipes
ls .goose/recipes/
```

> Recipes are authored as primary deliverables and are the canonical source — they should not be edited in `output/` or generated artifacts.

---

## 9. macOS Seatbelt Confinement — Partial

### 9.1 Overview

macOS provides a partial confinement mechanism via the **Seatbelt** sandbox (`sandbox-exec`). baseAgent uses this through two mechanisms:

1. **`GOOSE_SANDBOX=1`** — sets the environment variable in Goose subprocess calls, which triggers Goose's internal sandbox mode
2. **`.claude/settings.json` sandbox block** — filesystem write-confinement for AI-assisted development (when using Claude Code)

### 9.2 What Seatbelt Confinement Covers

| Capability | Status | Mechanism |
|------------|--------|-----------|
| Filesystem write-confinement | ✅ Partial | `.claude/settings.json` `denyWrite` rules |
| Network egress restriction | ❌ Not available | Seatbelt cannot restrict network on macOS |
| Process isolation | ❌ Not available | No `unshare`/`namespaces` on macOS |
| Memory limits | ❌ Not available | No `cgroups` on macOS |

### 9.3 Filesystem Write-Confinement

The `.claude/settings.json` file contains a `sandbox` block that denies writes to critical control-plane paths:

```
denyWrite:
  - references/agent-privilege.json
  - .claude/hooks/constitutional-gate.py
  - references/security-approvers.txt
  - references/security-decisions.log.csv
```

> **Critical lesson (2026-08-27 incident):** An unconfined raw terminal ran Seatbelt escape-test probes, which wrote to `agent-privilege.json`, `roster.json`, and `ledger.json`. The operator restored from backup. **Always run escape tests through the confined Claude Code Bash tool, never through a raw terminal.**

### 9.4 Reference

Full details on macOS Seatbelt confinement are in:

```
docs/runbooks/os-enforced-confinement-macos.md
```

---

## 10. What Cannot Run Natively on macOS

### 10.1 Linux-Kernel Primitives Not Available on macOS

The following baseAgent security layers depend on Linux kernel primitives that are **not available on macOS**. They require a Linux VM (see `docs/lima-vm-agentic-protocol.md`).

| Layer | Requirement | Linux Primitive | macOS Equivalent |
|-------|-------------|-----------------|------------------|
| Layer-C: OS sandbox (4 gates) | unshare, netns, cgroup, bwrap | `unshare -rn`, `systemd-run --scope`, `bwrap` | None — Seatbelt is partial only |
| OP1: Egress sole-egress | nftables + netns | `nft add rule`, `ip netns` | None — no nftables/netns on macOS |
| OP4: Per-tenant isolation | systemd scopes + cgroups | `systemd-run --scope`, `MemoryMax` | None — no cgroups on macOS |

### 10.2 Cross-Reference to Lima VM Protocol

For full execution of these layers, follow the Lima VM agentic protocol:

```
docs/lima-vm-agentic-protocol.md
```

| Lima Protocol Section | Covers |
|----------------------|--------|
| §8: Layer-C Escape Gates | unshare/netns/cgroup/bwrap |
| §9: OP1 Egress | nftables + netns sole-egress |
| §10: OP4 Per-Tenant Isolation | systemd scopes, MemoryMax |
| §12: SC1 Pin Verification (Linux) | Linux-side pin verification |
| §13: OP7 Acceptance Battery | Full on-target acceptance testing |

### 10.3 What macOS CAN Do

| Capability | Status | Notes |
|------------|--------|-------|
| LLM integration (Goose + Ollama) | ✅ Full | Metal acceleration, ~25s/call |
| Standard test suite (244 tests) | ✅ Full | All pass |
| Live integration tests (4 tests) | ✅ Full | Goose → Ollama → baseAgent |
| SC1 Mac pin verification | ✅ Full | 4 pins verified |
| GV1 decision-signing | ✅ Full | Keychain custody (Mac-native) |
| agentteams integration | ✅ Full | Editable install, 31 recipes |
| Seatbelt partial confinement | ✅ Partial | Filesystem write-confinement only |
| Layer-A: in-process capabilities | ✅ Full | Pure Python, OS-independent |
| Layer-B: WASM/WASI confinement | ⚠️ Requires wasmtime | Install `wasmtime` via `brew install wasmtime` |

> **Layer-B note:** `wasmtime` is not installed by default on macOS. Install it with `brew install wasmtime` if WASM confinement tests are needed. Without it, Layer-B tests that require the `wasmtime` Python module will skip.

---

## 11. Troubleshooting Catalog

### 11.1 Ollama Not Reachable

**Symptom:** `curl http://localhost:11434/api/version` fails with connection refused.

**Diagnosis:**
```bash
brew services list | grep ollama
```

**Fix:**
```bash
brew services restart ollama
# Wait 5 seconds, then retry
sleep 5
curl -s http://localhost:11434/api/version
```

### 11.2 Model Not Found

**Symptom:** Live tests fail with "model not found" or similar Ollama error.

**Diagnosis:**
```bash
ollama list | grep qwen3:8b
```

**Fix:**
```bash
ollama pull qwen3:8b
```

### 11.3 Goose Binary Not Found

**Symptom:** `which goose` returns empty, or tests report "goose: command not found."

**Fix:**
```bash
brew install block-goose-cli
# If already installed, re-link:
brew unlink block-goose-cli && brew link block-goose-cli
```

### 11.4 Goose SHA-256 Mismatch (SC1 Failure)

**Symptom:** SC1 pin verification reports `goose-binary: FAIL`.

**Diagnosis:**
```bash
shasum -a 256 "$(which goose)"
```

Compare with pinned value: `172a82829808953b6a2d1f7a895769370f4797229b6482a194a0c07641ecc1a9`

**Fix:**
```bash
brew upgrade block-goose-cli
shasum -a 256 "$(which goose)"
```

> If the upgraded binary has a different hash, update the pin manifest at `serve/deploy/supply-chain-pins.goose-backend.mac.json` after verifying the new binary is legitimate.

### 11.5 Live Tests Timeout

**Symptom:** Live tests fail with timeout after 300s.

**Diagnosis:**
```bash
# Check if Ollama is running and model is loaded
ollama ps
```

**Fix:**
```bash
# Increase timeout
python3 -m pytest tests/test_live_goose_integration.py -q --timeout 600

# Or run a single live test first to warm the model
ollama run qwen3:8b "hello"
```

### 11.6 Keychain Access Denied (GV1)

**Symptom:** `security find-generic-password` prompts repeatedly or fails.

**Fix:**
1. Open **Keychain Access** app
2. Search for `baseagent-decision-key`
3. Right-click → "Get Info" → "Access" tab
4. Add your terminal app (e.g., Terminal, iTerm2, or the process running tests) and set to "Always Allow"

Alternatively, re-store the key:
```bash
security add-generic-password -a "$USER" -s "baseagent-decision-key" -w "$KEY" -U
```

### 11.7 Python Import Errors

**Symptom:** `ModuleNotFoundError` when running tests or scripts.

**Diagnosis:**
```bash
python3 -c "import augment; print(augment.__file__)"
```

**Fix:**
```bash
cd ~/githubrepositories/baseAgent
pip install -e .
```

`pip install -e .` makes `baseagent` and `augment` importable from anywhere. A `ModuleNotFoundError` for
`models` or `experiments` is different: those are not installed, so run the script or test from the
repository root.

### 11.8 Goose Returns Empty Output

**Symptom:** Live tests fail with "empty response from Goose."

**Diagnosis:**
```bash
GOOSE_PROVIDER=ollama GOOSE_MODEL=qwen3:8b OLLAMA_HOST=http://localhost:11434 \
  goose run -t "hello" --quiet --no-session --max-turns 1 --no-profile
```

**Fix:** If this returns empty, check:
1. Ollama service is running
2. Model is pulled
3. No conflicting `~/.config/goose/config.yaml` settings (baseAgent overrides via `base_env`, but check for system-level overrides)
4. Goose is not in interactive mode (ensure `--no-session` and `--quiet` are passed)

### 11.9 pytest Not Found

**Symptom:** `pytest: command not found`

**Fix:**
```bash
pip install pytest pytest-timeout
# Or with anaconda:
conda install pytest pytest-timeout
```

### 11.10 Seatbelt Escape Test Corrupts Control-Plane Files

**Symptom:** After running escape tests, `agent-privilege.json`, `roster.json`, or `ledger.json` are modified outside expected test flow.

**Root cause:** Escape tests were run from an unconfined raw terminal instead of the confined Claude Code Bash tool.

**Fix:**
```bash
# Restore from git (if committed)
git checkout -- references/agent-privilege.json references/security-approvers.txt references/security-decisions.log.csv

# Or restore from backup if available
cp backup/agent-privilege.json references/agent-privilege.json
cp backup/security-approvers.txt references/security-approvers.txt
cp backup/security-decisions.log.csv references/security-decisions.log.csv
```

**Prevention:** Always run escape tests through the confined Claude Code Bash tool, never through a raw terminal. See `docs/runbooks/os-enforced-confinement-macos.md`.

### 11.11 wasmtime Not Installed (Layer-B Tests Skip)

**Symptom:** Layer-B (WASM/WASI) tests are skipped with "wasmtime not available."

**Fix:**
```bash
brew install wasmtime
pip install wasmtime
```

> If the tests still skip, verify the `wasmtime` Python module can be imported:
> ```bash
> python3 -c "import wasmtime; print(wasmtime.__version__)"
> ```

---

## 12. VM Lifecycle and Quick Reference

### 12.1 No VM Required — This Is the Native macOS Path

Unlike the Lima VM protocol (`docs/lima-vm-agentic-protocol.md`), this protocol runs entirely on the host macOS system. No VM lifecycle management is needed.

### 12.2 Service Management

| Service | Start | Stop | Restart | Status |
|---------|-------|------|---------|--------|
| Ollama | `brew services start ollama` | `brew services stop ollama` | `brew services restart ollama` | `brew services list \| grep ollama` |
| Goose | N/A (per-invocation) | N/A | N/A | `goose version` |

### 12.3 Daily Workflow Quick Start

```bash
# 1. Ensure Ollama is running
brew services start ollama

# 2. Navigate to baseAgent
cd ~/githubrepositories/baseAgent

# 3. Pull latest
git pull --rebase

# 4. Run standard tests
python3 -m pytest tests/ -q -m "not live"

# 5. Run live tests (if needed)
python3 -m pytest tests/test_live_goose_integration.py -q --timeout 300
```

### 12.4 Cross-Reference: When to Use Lima VM Instead

| Need | Use macOS Native | Use Lima VM |
|------|-----------------|------------|
| LLM integration testing | ✅ | ✅ (slower, CPU-only) |
| Standard test suite | ✅ | ✅ |
| SC1 Mac pin verification | ✅ | N/A |
| GV1 Keychain custody | ✅ | N/A (use systemd-creds) |
| agentteams integration | ✅ | ✅ |
| Layer-C OS sandbox (4 gates) | ❌ | ✅ |
| OP1 egress sole-egress | ❌ | ✅ |
| OP4 per-tenant isolation | ❌ | ✅ |
| OP7 acceptance battery (full) | ❌ | ✅ |

---

## Appendix A: Quick Reference Command Card

### Installation (one-time)
```bash
# Prerequisites
brew install ollama block-goose-cli

# Start Ollama
brew services start ollama

# Pull model
ollama pull qwen3:8b

# Clone baseAgent
cd ~/githubrepositories
git clone https://github.com/<org>/baseAgent.git
cd baseAgent
pip install -e ".[dev]"          # baseagent + augment, plus pytest/build/jsonschema (models/ etc. stay in the checkout)

# Verify
sw_vers                          # macOS version
uname -m                         # arm64
ollama --version                 # 0.32.15
goose version                    # 1.37.0
python3 --version                # 3.12.7
pytest --version                 # 9.0.2
```

### Daily Testing
```bash
cd ~/githubrepositories/baseAgent
git pull --rebase

# Standard tests (fast)
python3 -m pytest tests/ -q -m "not live"

# Live tests (slow, ~2 min)
python3 -m pytest tests/test_live_goose_integration.py -q --timeout 300

# Full suite
python3 -m pytest tests/ -q --timeout 300
```

### SC1 Pin Verification
```bash
# Quick Goose binary check
shasum -a 256 "$(which goose)"
# Expected: 172a82829808953b6a2d1f7a895769370f4797229b6482a194a0c07641ecc1a9

# Full programmatic verification
python3 -c "
from scripts.supply_chain_pins import load_manifest, verify_pins
m = load_manifest('serve/deploy/supply-chain-pins.goose-backend.mac.json')
for r in verify_pins(m):
    print(f'{r.name}: {\"PASS\" if r.verified else \"FAIL\"}')
"
```

### GV1 Signing
```bash
# Store key in Keychain
KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")
security add-generic-password -a "$USER" -s "baseagent-decision-key" -w "$KEY" -U
unset KEY

# Activate enforcement
echo "governed" > signing-governed.marker

# Verify
python3 scripts/verify_decision_signing.py
```

### Goose Smoke Test
```bash
GOOSE_PROVIDER=ollama GOOSE_MODEL=qwen3:8b OLLAMA_HOST=http://localhost:11434 \
  goose run -t "Say hello in one word." --quiet --no-session --max-turns 1 --no-profile
```

---

## Appendix B: Expected Resource Budget

| Resource | macOS Native (M3) | Lima VM (Linux) |
|----------|-------------------|-----------------|
| Goose call latency | ~25s | ~107s (CPU-only) |
| Ollama model memory | ~5.2 GB (unified, Metal) | ~5.2 GB (RAM, CPU) |
| Standard test suite | ~12s | ~15s |
| Live test suite (4 tests) | ~100-120s | ~430s |
| Full test suite (248) | ~132s | ~460s |
| Goose binary size | ~25 MB (Homebrew) | ~50 MB (musl static) |
| Disk (repo + model) | ~6 GB | ~6 GB (VM + repo + model) |
| CPU cores needed | 2+ | 2+ |
| RAM needed | 8 GB (16 GB rec.) | 8 GB allocated to VM |

> Metal acceleration on Apple Silicon gives ~4x speedup over CPU-only Ollama in a Lima VM.

---

## Appendix C: Architecture Diagram — macOS Native

```
┌─────────────────────────────────────────────────────────────┐
│                     macOS Host (arm64)                       │
│                                                              │
│  ┌──────────────────┐     ┌──────────────────────────┐      │
│  │   baseAgent       │     │  agentteams (editable)    │      │
│  │  (Python, anaconda)│     │  ~/githubrepositories/    │      │
│  │                   │     │    agentteams             │      │
│  │  ┌──────────────┐ │     └──────────────────────────┘      │
│  │  │ Capability   │ │                                         │
│  │  │ Manager      │ │     ┌──────────────────────────┐      │
│  │  │ (Layer A)    │ │     │  Goose CLI (Homebrew)     │      │
│  │  └──────┬───────┘ │     │  v1.37.0                  │      │
│  │         │         │     │  /opt/homebrew/bin/goose  │      │
│  │  ┌──────▼───────┐ │     │                           │      │
│  │  │ Reference    │ │     │  --quiet --no-session     │      │
│  │  │ Backend      │◄┼─────┤  --max-turns 3            │      │
│  │  │ Adapter      │ │     │  --no-profile              │      │
│  │  │ (SEAM 1)     │ │     │                           │      │
│  │  └──────┬───────┘ │     │  GOOSE_PROVIDER=ollama    │      │
│  │         │         │     │  GOOSE_MODEL=qwen3:8b     │      │
│  │  ┌──────▼───────┐ │     │  GOOSE_SANDBOX=1          │      │
│  │  │ GooseBackend │ │     └────────────┬─────────────┘      │
│  │  │ Transport    │◄┼──────────────────┘                     │
│  │  └──────────────┘ │                                        │
│  └──────────────────┘                                        │
│                       │                                       │
│              ┌────────▼────────┐                              │
│              │  Ollama          │     ┌──────────────────┐   │
│              │  (Metal accel)   │     │  macOS Keychain   │   │
│              │  localhost:11434 │     │  (GV1 signing key)│   │
│              │  qwen3:8b        │     │                   │   │
│              └─────────────────┘     └──────────────────┘   │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  Seatbelt (partial): filesystem write-confinement     │   │
│  │  .claude/settings.json denyWrite rules                 │   │
│  │  NO: network egress, process isolation, memory limits  │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  NOT available on macOS (requires Lima VM):            │   │
│  │  Layer-C: unshare/netns/cgroup/bwrap                   │   │
│  │  OP1: nftables + netns sole-egress                     │   │
│  │  OP4: systemd scopes + cgroups per-tenant isolation    │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  SC1 Pins: serve/deploy/supply-chain-pins.goose-backend.mac.json │
│  GV1 Marker: signing-governed.marker                            │
│  Recipes: .goose/recipes/ (31 YAML files)                       │
│  Tests: 244 standard + 4 live = 248 total                       │
└─────────────────────────────────────────────────────────────┘
```

---

## Document History

| Date | Version | Author | Changes |
|------|---------|--------|---------|
| 2026-08-29 | 1.0 | Goose agent | Initial draft — macOS native installation protocol |

---

*Cross-reference: For Linux VM development, see `docs/lima-vm-agentic-protocol.md`.*
*Cross-reference: For macOS Seatbelt confinement details, see `docs/runbooks/os-enforced-confinement-macos.md`.*
*Cross-reference: For integration findings and audit, see `docs/llm-goose-integration-report.md`.*
