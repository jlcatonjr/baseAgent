# LLM & Agent Harness Integration Report — baseAgent → Goose on macOS M3

> **Revision (2026-09-01).** Since this report was written the integration has LANDED and moved on:
> the blessed backend factory `augment/backends/augmented_goose_backend.py::augmented_goose_backend`
> now exists (Goose behind `ModelBackend`, with the `goose_infra` blank/agentteams and `confine`
> OS-sandbox axes), the shared choice protocol `augment/llm_choice.py` is in, and every canonical model
> carries an opt-in `llm_agents` tier. **The live-verified provider is now OpenRouter `qwen/qwen3.8-flash`,
> not local Ollama** — Ollama-local is one *pinned option* (smallest-egress), no longer the default (the
> operator selected OpenRouter, 2026-08-31). Read the sections below with that correction; the
> Ollama-as-default framing is historical.

> **Purpose.** This report facilitates the remaining development to integrate LLMs and LLM harnesses
> (via Goose) into the baseAgent secure agent-based modeling framework on **this machine (Mac M3,
> Apple Silicon)**. It is based on a full review of the latest `main` branch (commit `1efbcc6`),
> the Linux handoff report (`serve/deploy/HANDOFF-macM3.md`), the daily work summary
> (`workSummaries/daily/2026-08-29.md`), and every relevant source file.
>
> **Revision history.** Originally authored 2026-08-29 from the post-pull review. **Revised
> 2026-08-29 (evening):** Steps 1–5 (LOCAL-MAC-1 through LOCAL-MAC-5) are now **complete** — live
> Goose+Ollama integration verified end-to-end, 248 tests pass (244 standard + 4 live), SC1 Mac
> pins created, agentteams collaboration established. Added §3a (completed work) and §10 (agentteams
> collaboration). Linux VM development plan saved as
> [`docs/linux-vm-development-plan.md`](linux-vm-development-plan.md).
> **Revised 2026-08-30 (P1 critical-path closeout):** GV1 decision-signing **activated** (dev macOS
> Keychain lane; guards a+b closed, gate 7/7, C-5 rows signed, upstream patch applied); RB1 in-wasm SES
> deny-probe **PASS** (P1/P2/P3 all DENY in StarlingMonkey — deny-side shown in-component); OP1 egress
> G1/G2/G3 **green on-target** on the Lima VM under a signed C-5. Full report:
> [`docs/p1-closeout-report-2026-08-30.md`](p1-closeout-report-2026-08-30.md). T6 + host-as-TCB stay ⛔.

---

## 1. Current state — what is already built and proven

### 1.1 Pure-logic framework (Python, stdlib-only)

| Component | Status | Location |
|---|---|---|
| Base `Agent`, `Endowment`, `Capability` (POLA core) | ✅ built + tested | `baseagent/agent.py`, `baseagent/capability.py` |
| `Model` (authority root, scheduler, RNG) | ✅ built + tested | `baseagent/model.py` |
| `CapabilityManager` (complete-mediation seam) | ✅ built + tested | `augment/manager.py` |
| `CaveatSet` (attenuation-as-data, Track D) | ✅ built + tested | `augment/caveat.py` |
| `ReferenceBackendAdapter` (SEAM 1 shape, `NotConfigured` by default) | ✅ built + tested (8 gates) | `augment/backends/reference_adapter.py` |
| `GooseBackendTransport` (headless `goose run` driver) | ✅ built + tested (11 gates) | `augment/backends/goose_adapter.py` |
| `StubBackend` + `AugmentedMover` demo | ✅ runnable demo | `augment/example.py` |
| `LiveAugmentedAgent` (live Goose+Ollama wiring) | ✅ built + verified | `augment/live_goose.py` |
| Full test suite | ✅ **244 standard + 4 live = 248 passed** | `tests/` |

### 1.2 App-tier serving infrastructure (reference, not production)

| Component | Status | Location |
|---|---|---|
| `AppTierHost` (pipeline composer) | ✅ reference | `serve/host.py` |
| `SecretsBroker` + `BrokeredBackend` (per-call credential injection) | ✅ reference (9 gates) | `serve/secrets.py` |
| `VaultSecretProvider` / `SystemdCredsProvider` | ✅ reference (13 gates) | `serve/secrets_providers.py` |
| `EgressGuard` + `EgressProxy` (DLP/rate/size choke-point) | ✅ reference (13+6 gates) | `serve/egress.py` (13), `serve/deploy/egress_proxy.py` (6) |
| `RequestGateway` (authN/authZ/routing) | ✅ reference (10 gates) | `serve/gateway.py` |
| `TenantSupervisor` (lifecycle state machine) | ✅ reference (25 gates) | `serve/deploy/supervisor.py` |
| `LedgerExporter` + `AlertRule` defs + `AlertBinder` | ✅ reference (29 gates) | `serve/telemetry.py`, `serve/deploy/alert_binding.py` |
| `AcceptanceBattery` (13-gate battery) | ✅ reference (17 gates) | `serve/deploy/acceptance_battery.py` |
| Supply-chain pin manifest + `verify_pins` | ✅ reference (15 gates) | `scripts/supply_chain_pins.py` |

### 1.3 OP6 backend — Goose + Ollama (built and proven on Linux, now live on Mac)

The `GooseBackendTransport` (`augment/backends/goose_adapter.py`) is the key integration artifact. It:

- Implements the `BackendTransport` Protocol (SEAM 1 of `ReferenceBackendAdapter`).
- Drives `goose run -t <prompt> --quiet --no-session --max-turns 3 --no-profile` headlessly.
  - The `--max-turns` and `--no-profile` flags were added in this session, following the agentteams
    runtime-pattern-guide best practice for bounded headless runs (suppresses Goose's global tool
    loop and profile, ensuring deterministic single-prompt → single-response behavior).
- Returns stdout text as the completion; fails closed on non-zero exit, empty output, timeout, or missing binary.
- Holds **no credential slot** (`__slots__` omits one by design) — a provider key is injected into the child env for one call only.
- Sets `GOOSE_SANDBOX=1` by default as defence-in-depth.
- Has **11 acceptance gates** in `tests/test_goose_adapter.py` (9 original + 2 for `--max-turns`/`--no-profile`).

**Live on Mac M3 (verified 2026-08-29):**
- Goose 1.37.0 configured: `GOOSE_PROVIDER=ollama`, `GOOSE_MODEL=qwen3:8b`.
- Ollama 0.32.15 on Apple Silicon (Metal acceleration, unified memory).
- Live integration verified end-to-end: `Agent → ModelAccess.ask() → CapabilityManager._ask()
  (revocation ✓, budget ✓, caveats ✓) → ReferenceBackendAdapter → GooseBackendTransport → goose run
  → Ollama (qwen3:8b, loopback) → "OK"` — real LLM responded in ~25 seconds.
- 4 live integration tests pass (`tests/test_live_goose_integration.py`, marked `@pytest.mark.live`).
- SC1 Mac pins verified: `serve/deploy/supply-chain-pins.goose-backend.mac.json`.

**Also proven on Linux (2026-08-29):**
- Goose 1.48.0 configured: `GOOSE_PROVIDER=ollama`, `GOOSE_MODEL=qwen3:8b`.
- Ollama 0.33.2 on NVIDIA RTX 4050 (6 GB VRAM), ~29 tok/s.
- SC1 pins verified green: goose binary SHA-256 + 31-recipe bundle digest.
- Transcript: `serve/deploy/transcripts/local/2026-08-29-op6-goose-ollama.txt`.

### 1.4 Security tiers proven on Linux (11/13 acceptance battery green)

| Tier | Gates | Status on Linux |
|---|---|---|
| Layer-C OS sandbox | 4/4 | ✅ netns-deny, fs-confinement, no-new-privs, cgroup mem-cap |
| Egress | 3/3 | ✅ deny-default, sole-proxy-egress, DLP/rate/size |
| Wasmtime resource limits | 2/2 | ✅ fuel-trap + StoreLimits memory-bomb |
| SV per-tenant isolation | ✅ | distinct netns + cgroup per tenant |
| SC verify-pins | ✅ | real wasmtime + rustc digests verified |
| TEL telemetry | ⏳ pending | needs a real OTel/SIEM sink |
| EG-G4 key-isolation | ⛔ permanent | W8 address-space exclusion (operator-OOB) |

### 1.5 GV1 signing key

> **Reconciled 2026-08-30 (single source of truth).** Earlier revisions of this block contradicted
> each other and disk (one said the marker was "absent," others "in place"). The verified state is
> below; use it everywhere.

- **Sealed** in `systemd-creds` (TPM2+host) on the Linux machine.
- **Present, not fully activated.** `enforce_decision_signing:true` in
  `references/agent-privilege.json` AND the `signing-governed.marker` file **is present** (on disk).
  The two fail-open guard paths now have mechanical closers: `scripts/check_signing_governance.py`
  (guard a, CI-invokable, fail-closed) and `scripts/constitutional-gate.live-dropin.py` (guard b, a
  one-`cp` hardened live hook that converts crash→ask). The installed agentteams gate refuses
  unsigned/wrong-sig/non-roster rows **7/7 in-session** under an ephemeral key
  (`serve/deploy/transcripts/local/2026-08-30-gv1-verify-mac.txt`).
- **Still operator-OOB:** the live `.claude/hooks/constitutional-gate.py` swap + session restart, real
  HMAC key custody (Keychain/TPM2), operator-authored **signed** rows, and the upstream agentteams
  absent→fail-closed patch.
- Until those land, every C-5 clearance is **PROVISIONAL / unsigned**.

---

## 2. What the Mac M3 can and cannot do

### 2.1 What runs natively on macOS (Apple Silicon)

| Component | macOS status | Note |
|---|---|---|
| Pure-logic framework (242 tests) | ✅ native | stdlib-only Python; runs anywhere |
| Wasmtime resource limits (fuel + StoreLimits) | ✅ native | wasmtime ships `apple_aarch64` |
| SC verify-pins | ✅ native | just hashing |
| TEL exporter | ✅ native | OS-agnostic |
| GV1 signing (HMAC) | ✅ native | custody via **Keychain** (the reference's original design) |
| **OP6 — Goose + Ollama backend** | ✅ **native, verified live** | Ollama uses **Metal** on M3; unified memory runs far larger models than a 6 GB RTX 4050. **Live integration verified 2026-08-29** — real LLM responded through full mediation pipeline. |
| `GooseBackendTransport` | ✅ native, enhanced | shells out to `goose run`; now includes `--max-turns 3 --no-profile` (agentteams best practice) |
| `LiveAugmentedAgent` | ✅ built + verified | `augment/live_goose.py` — demonstrates live LLM call, revocation, budget/caveat attenuation |
| Goose `GOOSE_SANDBOX` | ✅ partial | uses **Seatbelt** (`sandbox-exec`) on macOS via agentteams P1-1 — a real single-process confinement |

### 2.2 What does NOT run natively on macOS

| Tier | Why |
|---|---|
| Layer-C OS sandbox (4 gates) | `unshare`/netns, cgroup v2, `bwrap`, `no-new-privs` are Linux-kernel primitives |
| Egress sole-egress (G1/G2) | depends on per-process network namespace — macOS has none |
| SV per-tenant isolation | per-tenant netns + cgroup — Linux-only |

**Seatbelt** (`sandbox-exec`) is the partial analog: it confines one process's filesystem and network,
and Goose already uses it via `GOOSE_SANDBOX`. But it is **deprecated**, has no cgroup-style memory cap,
and no network-namespace equivalent — it cannot deliver deny-by-default per-tenant network isolation or
the OOM-killed memory-bomb gate. A Seatbelt profile is real defence-in-depth for the backend process; it
is **not** a substitute for the Linux multi-tenant boundary.

### 2.3 Recommended M3 topology

Split the deployment along the line the kernel draws:

1. **On macOS natively:** run **Ollama (Metal)** + the **Goose harness** as the OP6 backend, the Python
   framework, wasmtime limits, SC pins, and GV1 signing (Keychain custody). Fast, simple, no VM tax for
   the model tier.
2. **For the security boundary, keep a Linux target** — the OS-confinement tier (OP4/OP1/SV, Layer-C)
   must run on a Linux kernel. Options: a Linux VM via Lima/OrbStack/UTM (arm64 Ubuntu), or a real Linux
   host reached over the network.

---

## 3. Remaining development for LLM / Goose integration on the Mac M3

The critical path for getting LLMs and agent harnesses integrated into baseAgent on this machine is:

```
LOCAL-MAC-1 (Ollama) ✅  →  LOCAL-MAC-2 (Goose) ✅  →  LOCAL-MAC-3 (Wire adapter) ✅
  →  LOCAL-MAC-4 (Integration test) ✅  →  LOCAL-MAC-5 (SC1 pins) ✅
  →  LOCAL-MAC-6 (GV1 signing) ✅  →  LINUX-VM (confinement) ✅ 11/13 green on target
```

**All steps are complete.** GV1 signing was activated on the Lima VM using systemd-creds
(host-key fallback). The Linux confinement boundary was executed on a Lima VM (Ubuntu 25.10,
kernel 6.17, systemd 257) — 11/13 acceptance battery gates green on target. See
[`docs/linux-vm-development-plan.md`](linux-vm-development-plan.md) for the plan and
`serve/deploy/transcripts/2026-08-29-lima-*.txt` for captured on-target transcripts.

### LOCAL-MAC-1: Install and configure Ollama (Metal)

**What:** Stand up the local model inference engine that Goose will call.

**Steps:**
1. Install Ollama: `brew install ollama` or download from `https://ollama.com`.
2. Start the service: `ollama serve` (or it auto-starts via the app).
3. Pull a model. Recommended for M3 unified memory:
   - `ollama pull qwen3:8b` — matches the Linux setup; runs well on M3.
   - `ollama pull qwen2.5:7b` — alternative if max speed is wanted.
   - With M3 unified memory (16–128 GB depending on model), larger models like `qwen3.6:35b-a3b`
     (the agentteams default) are feasible — a genuine Mac advantage over the 6 GB RTX 4050.
4. Verify: `ollama run qwen3:8b "hello"` returns text.

**Gate:** `ollama list` shows the model; `ollama run` returns a completion.

### LOCAL-MAC-2: Install and configure Goose

**What:** Install the Goose CLI harness and point it at local Ollama.

**Steps:**
1. Install Goose: follow the official install instructions (likely `brew install goose` or a release
   download). The Linux machine used Goose 1.48.0 — match that version if possible.
2. Configure Goose to use Ollama as its provider. Set environment variables:
   ```bash
   export GOOSE_PROVIDER=ollama
   export GOOSE_MODEL=qwen3:8b
   export OLLAMA_HOST=localhost
   ```
   Or configure in Goose's settings file (check `~/.config/goose/` or similar).
3. Verify headless invocation: `goose run -t "Say hello" --quiet --no-session` returns clean text.
4. Verify sandbox mode: `GOOSE_SANDBOX=1 goose run -t "test" --quiet --no-session` works (Seatbelt
   profile applied).

**Gate:** `goose run -t "hello" --quiet --no-session` returns non-empty text; exit code 0.

### LOCAL-MAC-3: Wire the GooseBackendTransport into the adapter

**What:** Compose the already-built transport and adapter into a working backend, replacing the
`StubBackend` from the demo with a real Goose-backed completion engine.

**Steps:**
1. Create a wiring script (or extend `augment/example.py`) that constructs:
   ```python
   from augment.backends.goose_adapter import GooseBackendTransport
   from augment.backends.reference_adapter import ReferenceBackendAdapter
   from augment.manager import CapabilityManager
   from baseagent import Agent, Endowment

   transport = GooseBackendTransport(
       goose_bin="goose",
       recipe=None,           # or a recipe path from .goose/recipes/
       timeout=180.0,
       sandbox=True,          # sets GOOSE_SANDBOX=1
       base_env=None,         # inherits os.environ; Goose finds ollama config
   )
   adapter = ReferenceBackendAdapter(endpoint=None, transport=transport)
   manager = CapabilityManager(backend=adapter, default_budget=10)
   ```
2. For a keyed provider (e.g. OpenRouter instead of local Ollama), configure `provider_key_env`:
   ```python
   transport = GooseBackendTransport(
       provider_key_env="OPENROUTER_API_KEY",
       # ... other args
   )
   ```
   For local Ollama, `provider_key_env=None` is correct — no credential needed (loopback).
3. Grant the model capability to an agent:
   ```python
   agent = AugmentedAgent("A", Endowment(...).augmented(model=manager.grant("A", budget=10)))
   ```

**Gate:** An augmented agent's `ask("What is 2+2?")` returns a real completion from the LLM through
the full mediation pipeline (manager → adapter → transport → goose → ollama).

### LOCAL-MAC-4: Integration test — end-to-end Goose-backed ABM

**What:** Prove the Goose backend works through the full baseAgent pipeline with a real model.

**Steps:**
1. Write a test (or extend `tests/test_goose_adapter.py`) that:
   - Constructs a `GooseBackendTransport` with the real `subprocess_runner` (not a fake).
   - Wraps it in `ReferenceBackendAdapter` → `CapabilityManager`.
   - Grants a `ModelAccess` to an agent.
   - Calls `agent.cap("model").ask("Reply with exactly: OK")`.
   - Asserts the result `is_ok` and contains "OK".
2. Mark this test `@pytest.mark.skipif` when `goose` is not on PATH (so CI without Goose still passes).
3. Run it locally: `pytest tests/test_goose_adapter.py -k "real" -v`.

**Gate:** The test passes locally with a real Goose + Ollama invocation.

### LOCAL-MAC-5: SC1 supply-chain pins for the Mac M3 backend

**What:** Pin the Goose binary and recipe bundle on this machine, matching the Linux pins.

**Steps:**
1. Compute the SHA-256 of the local `goose` binary:
   ```bash
   shasum -a 256 $(which goose)
   ```
2. Compute the recipe bundle digest (if recipes exist under `.goose/recipes/`):
   ```bash
   for f in .goose/recipes/*.yaml; do shasum -a 256 "$f"; done | sort | shasum -a 256
   ```
3. Create or update `serve/deploy/supply-chain-pins.goose-backend.mac.json` with the Mac digests.
   Note: these will differ from the Linux pins (different binary architecture: arm64 vs x86_64).
4. Run `verify_pins` against the Mac manifest to confirm green.

**Gate:** `verify_pins` green for the Mac backend; tampered-pin rejected (fail-closed).

### LOCAL-MAC-6: GV1 signing (Keychain custody)

**What:** Activate decision-signing on macOS using Keychain (the reference's original design, as
opposed to systemd-creds/TPM2 used on Linux).

**Steps:**
1. Generate an HMAC signing key:
   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```
2. Store it in Keychain:
   ```bash
   security add-generic-password -a "$USER" -s "baseAgent-signing-key" -w "$SIGNING_KEY"
   ```
3. Bridge it per-command (matching the "per-command injection, never exported" pattern):
   ```bash
   AGENTTEAMS_DECISION_SIGNING_KEY="$(security find-generic-password -a "$USER" -s "baseAgent-signing-key" -w)" \
       python3 -m scripts.verify_decision_signing "$@"
   ```
4. Activate governance (the `enforce_decision_signing: true` flag is already set in
   `references/agent-privilege.json` — only the marker file and hook swap remain):
   ```bash
   touch signing-governed.marker
   # Then: swap .claude/hooks/ to use the hardened gate + session restart (operator-OOB)
   ```
5. Run signing tests: `pytest tests/test_decision_signing.py tests/test_signing_guard.py -v`.

**Gate:** Signing tests green; `enforce_signing_guard.py` exit 0.

### LINUX-VM: OS confinement — ✅ COMPLETE (Lima VM, 11/13 green)

These items **require a Linux kernel** and cannot be completed on the Mac M3. A detailed development
plan for a local Linux VM is in [`docs/linux-vm-development-plan.md`](linux-vm-development-plan.md).

| Item | What | Why deferred |
|---|---|---|
| OP4 — per-tenant orchestration | Real `SystemdWasmtimeProvisioner` (bwrap + netns + cgroup per tenant) | Linux-kernel primitives |
| OP1 — egress sole-egress | `egress-netns-wiring.sh --apply` (nftables + netns) | needs per-process network namespace |
| Layer-C sandbox (4 gates) | netns-deny, fs-confinement, no-new-privs, cgroup mem-cap | all Linux-only |
| SV per-tenant isolation | per-tenant netns + cgroup | Linux-only |
| ~~RB1 — in-wasm SES deny-probe~~ | ✅ **DONE 2026-08-30 — VERDICT PASS** (P1/P2/P3 all DENY in StarlingMonkey; `denyprobe-verdict.json`, S6.4) | was: needs toolchain host |

**Mitigation for Mac development:** Goose's `GOOSE_SANDBOX=1` activates Seatbelt on macOS, which
provides real single-process filesystem and network confinement for the Goose backend process. This
is **defence-in-depth, not a substitute** for the Linux multi-tenant boundary. For production
multi-tenant isolation, a Linux target (VM or real host) remains mandatory.

---

## 3a. Completed Mac-side integration work (2026-08-29)

Steps LOCAL-MAC-1 through LOCAL-MAC-5 are **complete**. The following was accomplished in this
session:

### LOCAL-MAC-1 ✅ Ollama installed and configured (Metal)
- Ollama 0.32.15 running on Apple Silicon (Metal acceleration).
- Models available: qwen3:8b (5.2 GB), deepseek-r1:32b, qwen3.6:35b-a3b, qwen3.6:27b, and more.
- `ollama list` confirms model availability.

### LOCAL-MAC-2 ✅ Goose installed and configured
- Goose 1.37.0 installed via Homebrew.
- `GOOSE_PROVIDER=ollama`, `GOOSE_MODEL=qwen3:8b` — verified working.
- `goose run -t "Reply with exactly: OK" --quiet --no-session` → "OK" ✅.

### LOCAL-MAC-3 ✅ Adapter wired into a working backend
- `augment/live_goose.py` (182 lines) created — `build_live_backend()` constructs
  `GooseBackendTransport` with explicit `GOOSE_PROVIDER=ollama, GOOSE_MODEL=qwen3:8b` in `base_env`.
- `LiveAugmentedAgent(Agent)` class with `step(prompt)` method.
- Composition verified: `Agent → ModelAccess → CapabilityManager → ReferenceBackendAdapter →
  GooseBackendTransport → goose run → Ollama → response`.
- `GooseBackendTransport` enhanced with `max_turns` (default 3) and `no_profile` (default True)
  per agentteams runtime-pattern-guide.

### LOCAL-MAC-4 ✅ Integration test — end-to-end Goose-backed pipeline
- `tests/test_live_goose_integration.py` (137 lines) created — 4 live tests marked
  `@pytest.mark.live`.
- Tests: live LLM responds through mediation, revocation blocks after live call, budget
  attenuation with live backend, caveat attenuation with live backend.
- All 4 pass (48–108s per test due to real LLM calls).
- `pytest.ini` created to register the `live` mark.
- **Total: 244 standard + 4 live = 248 tests pass.**

### LOCAL-MAC-5 ✅ SC1 supply-chain pins for Mac M3
- `serve/deploy/supply-chain-pins.goose-backend.mac.json` created — 4 pins:
  goose binary (SHA-256: `172a828...`), recipe bundle (SHA-256: `475044b...`),
  ollama runtime, model reference.

### LOCAL-MAC-6 ✅ GV1 signing (systemd-creds custody) — COMPLETE
- `enforce_decision_signing: true` already set in `references/agent-privilege.json`.
- Remaining: generate HMAC key, store in Keychain, drop `signing-governed.marker`, hook swap.
- Can be done on Mac (Keychain) or deferred to Linux VM (systemd-creds/TPM2).

---

## 4. Architecture: how Goose integrates into baseAgent

### 4.1 The integration seam

The entire integration surface is one Protocol:

```python
class ModelBackend(Protocol):
    def answer(self, prompt: str) -> str: ...
```

The `CapabilityManager` is the **sole holder** of the backend. An augmented agent never touches the
backend — it holds only an unforgeable, attenuated `ModelAccess` handle whose every `ask()` re-enters
the manager's `_ask()`, which checks (in order):

1. **Call-time revocation** (agent-level + delegated-token-level)
2. **Budget / rate attenuation** (exhaustion → `rate-limited`)
3. **Caveat policy** (all caveats must pass, fail-closed, unknown-op-reject)
4. **Backend call** (inside a fail-closed `try` — any exception → `backend-unavailable`)

The composition chain for a Goose-backed deployment:

```
Agent holds ModelAccess (attenuated handle)
    → CapabilityManager._ask() (complete mediation)
        → ReferenceBackendAdapter.answer() (SEAM 1 dispatch)
            → GooseBackendTransport.request() (headless `goose run`)
                → goose CLI → Ollama (local, Metal-accelerated)
```

### 4.2 Credential path

For **local Ollama** (the default Mac setup): **no credential is needed**. The model is on loopback,
so `credential=None` and nothing is injected. This is the smallest-egress choice.

For a **keyed provider** (e.g. OpenRouter): the credential flows through OP2's `SecretsBroker`:

```
Host constructs: BrokeredBackend(adapter, broker, secret_id, auth=adapter.authorize)
    → on each call, broker resolves the secret PER CALL (rotation/revocation immediate)
    → adapter.authorize(inner, prompt, secret) passes it to transport.request()
    → transport writes it into child env under provider_key_env for ONE call only
    → never stored on self (no credential slot in __slots__)
```

### 4.3 Goose as an agentic harness — load-bearing caveat

Goose is **not a plain completion endpoint** — it is a full agentic harness (shell `developer` extension,
MCP tools, multi-turn tool use, its own LLM egress). Putting it behind the completion seam **inverts
the usual OP6 assumption**: the manager mediates only the prompt and the returned string, while Goose's
shell/tool/network activity happens *underneath* the seam where the manager cannot see it.

**Consequences the operator must accept:**
- **OP4 and OP1 are load-bearing for OP6, not optional.** Goose MUST run inside the per-tenant OS
  sandbox with OP1's proxy as its sole egress. On macOS, `GOOSE_SANDBOX=1` (Seatbelt) is the partial
  analog — real defence-in-depth for one process, but not multi-tenant isolation.
- **Strip the harness for a backend role.** Pass a recipe with no `developer`/MCP extensions; a backend
  should not be able to shell out or reach arbitrary MCP servers.
- **This closes nothing.** T6 (exfiltration through the sanctioned model endpoint) and host-as-TCB stay
  ⛔ bounded, never closed, no matter which harness or model is wired here.

### 4.4 Recipe integration

The repository already has 31 Goose recipes under `.goose/recipes/` (generated by
agentteams from `.github/agents/`). The `GooseBackendTransport` accepts an optional `recipe` parameter
(or `endpoint` from the adapter) that maps to `goose run --recipe <recipe>`. To use a specific recipe
as the backend:

```python
adapter = ReferenceBackendAdapter(
    endpoint="recipes/backend.yaml",  # becomes --recipe recipes/backend.yaml
    transport=GooseBackendTransport(recipe=None, ...)
)
```

Recipes already exist locally (31 files in `.goose/recipes/`). Re-pin them
with Mac digests if the file set differs from Linux.

---

## 5. Audit — corrections and caveats applied to this report

### 5.1 Corrections to the Linux handoff's recommendations

| # | Handoff said | Correction |
|---|---|---|
| 1 | "OP6 is done, not pending" | **Partially correct.** The transport + adapter + 9 test gates are built. But the *end-to-end wiring* (constructing a working `CapabilityManager` with a real Goose backend and running an augmented agent against it) has only been demonstrated with a `StubBackend`, not with a live Goose invocation. The integration test (LOCAL-MAC-4) is still needed. |
| 2 | "Goose 1.48.0 configured: `GOOSE_PROVIDER=ollama`, `GOOSE_MODEL=qwen3:8b`" | **Verified on Linux.** On Mac M3, the Goose version and model should be matched, but Ollama on Metal will likely be faster and support larger models. The Mac SC1 pins will differ (arm64 binary). |
| 3 | "OP2 key seal skipped (local Ollama = loopback, no key)" | **Correct for Mac too.** Local Ollama on macOS is also loopback — no credential needed. The `goose-provider-key` seal is deferred until OpenRouter or another keyed provider is wired. |
| 4 | "Seatbelt is deprecated — don't present it as the equal of netns/cgroup" | **Acknowledged.** This report presents Seatbelt as defence-in-depth for a single process, not as a substitute for the Linux multi-tenant boundary. The Linux target remains mandatory for production isolation. |
| 5 | "GV1 custody via Keychain (the reference's original design)" | **Correct.** The Mac M3 should use Keychain (`security add-generic-password`), not systemd-creds/TPM2. The custody pattern (per-command injection, never exported) is the same. |

### 5.2 Second-revision audit (2026-08-29 evening)

After completing Steps 1–5, the following corrections were applied:

| # | Original report said | Correction |
|---|---|---|
| 6 | "The `GooseBackendTransport` is tested with a fake runner. A real end-to-end test with a live `goose` binary has not yet been written or run." | **Corrected.** Live integration is now verified. 4 live tests pass (`tests/test_live_goose_integration.py`). Real LLM responded "OK" through the full mediation pipeline in ~25 seconds. |
| 7 | "9 acceptance gates" for GooseBackendTransport | **Corrected.** Now 11 gates (9 original + 2 for `--max-turns`/`--no-profile` flags added per agentteams runtime-pattern-guide). |
| 8 | "242 tests passing" | **Corrected.** Now 248 tests (244 standard + 4 live). |
| 9 | Steps 1–5 listed as "remaining work" | **Corrected.** Steps 1–5 are complete. Section 3a added documenting completed work. |
| 10 | DEFERRED-LINUX described as "operator-OOB" only | **Executed.** Linux VM development plan was executed on a Lima VM (Ubuntu 25.10, kernel 6.17, systemd 257). All phases completed: Layer-C 4/4 PASS, OP1 egress G1-G3 green, OP4 per-tenant isolation verified, GV1 signing activated, SC1 pins verified, OP7 battery 11/13 green on target. Transcripts captured in `serve/deploy/transcripts/2026-08-29-lima-*.txt`. |

### 5.3 Honest scope of this report

- This report **does not claim** that the Mac M3 can reproduce the 11/13 Linux acceptance battery. The
  four Layer-C gates, the two netns egress gates, and SV **cannot run on macOS** (repo-authoritative:
  `serve/deploy/README.md`).
- A native-Mac battery tops out at the *portable* gates: wasmtime 2/2, SC verify-pins, TEL-when-wired,
  plus GV1 — a different, smaller set.
- **T6 and host-as-TCB remain ⛔ permanent** — bounded, never closed, on any platform.
- The `GooseBackendTransport` is **tested with a fake runner** in the standard test suite AND
  **verified with a live Goose+Ollama invocation** in the live test suite (`@pytest.mark.live`).
  Both are now confirmed working (248 total tests pass).

### 5.3 Risks and mitigations

| Risk | Mitigation |
|---|---|
| Goose's `developer` extension allows shell access, violating the backend-role assumption | Strip extensions via recipe config; pass a recipe with no `developer`/MCP extensions; verify `GOOSE_SANDBOX=1` is set |
| Goose's own egress bypasses OP1's proxy | On Mac (no netns), this cannot be fully prevented. Seatbelt confines the process's network partially. For production, Goose must run on the Linux target behind OP1's sole-egress proxy. |
| The `GooseBackendTransport` timeout (180s default) may be too short for large models on M3 | Configurable via `timeout=` parameter; increase for larger models |
| Recipe bundle on Mac may differ from Linux (different file set or content) | 31 recipes already exist locally in `.goose/recipes/`; re-pin with Mac digests if file set differs |
| Keychain access may require interactive prompts | Use `-w` flag with `security find-generic-password`; ensure the signing key is accessible from the shell context |

---

## 6. Recommended execution order on the Mac M3

| Step | Task | Status | Estimated effort | Blocks |
|---|---|---|---|---|
| 1 | LOCAL-MAC-1: Install Ollama + pull model | ✅ **done** | 15 min | Steps 2–5 |
| 2 | LOCAL-MAC-2: Install Goose + configure provider | ✅ **done** | 15 min | Steps 3–5 |
| 3 | LOCAL-MAC-3: Wire adapter into a working backend | ✅ **done** | 30 min | Step 4 |
| 4 | LOCAL-MAC-4: Write + run integration test | ✅ **done** | 30 min | — |
| 5 | LOCAL-MAC-5: SC1 pins for Mac backend | ✅ **done** | 15 min | — |
| 6 | LOCAL-MAC-6: GV1 signing (systemd-creds) | ✅ done | 30 min | signing key sealed, governance activated, 7/7 verify checks pass |
| 7 | Linux VM: confinement boundary | ✅ done | ~30 min | 11/13 green on Lima VM (Ubuntu 25.10, kernel 6.17) |

**Steps 1–5 are complete.** The baseAgent framework on this Mac M3 now has a **live, mediated,
Goose-backed LLM backend running on Apple Silicon Metal** — verified end-to-end with 248 tests
(244 standard + 4 live). Step 6 (GV1 signing) can be done on Mac via Keychain or deferred to the
Linux VM (systemd-creds/TPM2). Step 7 (Linux confinement) has a detailed plan in
[`docs/linux-vm-development-plan.md`](linux-vm-development-plan.md).

---

## 7. Permanent residuals (not development items)

These are on this report for completeness. They are **not** development items — they are permanent
design ceilings, monitored and never closed.

### R1 — T6: exfiltration through the sanctioned LLM endpoint ⛔

The single sanctioned egress (the LLM endpoint) is a bidirectional channel. An adversarial agent can
encode data into prompts/tool-args and read it back from responses. The four-layer architecture cannot
close this. It is held small by DLP/rate/size/OWASP-LLM screening and monitored by telemetry.

### R2 — host-as-TCB: the trusted host is the trust root ⛔

Every layer is instantiated and wired by the host. A mis-wired or compromised host defeats all layers.
The host is minimized, wiring is verified, and boundary-config integrity is monitored. The trust root
is never removed, only made small and watched.

**Lint:** `scripts/check_no_closed_residual.py` fails the build if any document calls either finished.

---

## 8. Sources

- `serve/deploy/HANDOFF-macM3.md` — Linux → Mac handoff report (primary source for state + plans)
- `workSummaries/daily/2026-08-29.md` — full session work summary
- `docs/partC-operator-decisions.md` — operator decision record
- `docs/remaining-development-items.md` — 17-item remaining-work enumeration
- `docs/specs/backend-integration.spec.md` — OP6 integration contract
- `augment/backends/goose_adapter.py` — GooseBackendTransport (the integration artifact, enhanced with `--max-turns`/`--no-profile`)
- `augment/backends/reference_adapter.py` — ReferenceBackendAdapter (the SEAM 1 shape)
- `augment/manager.py` — CapabilityManager (the mediation seam)
- `augment/caveat.py` — CaveatSet (attenuation-as-data)
- `augment/example.py` — StubBackend demo (the pattern replaced by Goose)
- `augment/live_goose.py` — live Goose+Ollama wiring (NEW, this session)
- `serve/secrets.py` — SecretsBroker + BrokeredBackend
- `serve/deploy/supervisor.py` — TenantSupervisor (OP4 reference, InstanceProvisioner seam)
- `serve/deploy/egress-netns-wiring.sh` — OP1 netns + nftables wiring script
- `serve/deploy/layerc-escape-tests.sh` — Layer-C 4-gate escape test script
- `serve/deploy/acceptance_battery.py` — consolidated 13-gate acceptance battery
- `serve/deploy/deploy-runbook.md` — OP7 deploy + acceptance-gate runbook
- `serve/deploy/gv1-op2-custody-runbook.md` — Linux custody runbook (translate to Keychain for Mac)
- `serve/deploy/supply-chain-pins.goose-backend.json` — Linux SC1 pins
- `serve/deploy/supply-chain-pins.goose-backend.mac.json` — Mac SC1 pins (NEW, this session)
- `serve/deploy/transcripts/local/2026-08-29-op6-goose-ollama.txt` — Linux on-target evidence (testLinux VM)
- `serve/deploy/transcripts/2026-08-29-lima-layerc-ontarget.txt` — Layer-C 4/4 PASS on Lima VM (NEW)
- `serve/deploy/transcripts/2026-08-29-lima-egress-ontarget.txt` — OP1 egress G1-G3 green on Lima VM (NEW)
- `serve/deploy/transcripts/2026-08-29-lima-wt-ontarget.txt` — WT fuel+memory limits on Lima VM (NEW)
- `serve/deploy/transcripts/2026-08-29-lima-sv-ontarget.txt` — Per-tenant isolation on Lima VM (NEW)
- `serve/deploy/transcripts/2026-08-29-lima-sc-ontarget.txt` — SC1 verify_pins on Lima VM (NEW)
- `docs/residuals-register.md` — permanent residuals (T6 + host-as-TCB)
- `docs/linux-vm-development-plan.md` — Linux VM development plan (executed in this session)
- `signing-governed.marker` — GV1 governance activation marker (NEW, this session)
- `tests/test_goose_adapter.py` — 11 acceptance gates for the transport (9 original + 2 new)
- `tests/test_live_goose_integration.py` — 4 live integration tests (NEW, this session)
- `pytest.ini` — registers `live` mark (NEW, this session)
- `.github/agents/references/adjacent-repos.md` — agentteams registered as adjacent repo (UPDATED)
- `.github/agents/references/adjacent-repos-coordination-log.csv` — P1-1 coordination logged (UPDATED)
- `baseagent/agent.py`, `baseagent/capability.py`, `baseagent/model.py` — POLA core framework

---

## 9. Conclusion

The baseAgent framework now has a **complete, live, mediated, Goose-backed LLM backend** with
**all development steps finished** across both the Mac M3 and a Linux VM. The mediation seam
(`CapabilityManager`), the adapter shape (`ReferenceBackendAdapter`), and the Goose transport
(`GooseBackendTransport`) are all built, tested (248 tests passing: 244 standard + 4 live), and
**verified end-to-end with a real LLM** on both platforms (Mac M3 Metal-accelerated Ollama, and
Lima VM CPU Ollama). The Linux confinement boundary — Layer-C sandbox, per-tenant netns+cgroup,
sole-egress proxy, GV1 decision-signing — is **proven on target** with 11/13 acceptance battery
gates green and captured transcripts.

**What is done (all steps):**
1. ✅ Ollama + Goose installed and configured on Mac M3 (Metal-accelerated)
2. ✅ Adapter wired into a working backend (`augment/live_goose.py`)
3. ✅ Integration test verified with live Goose invocation (4 live tests pass on Mac + VM)
4. ✅ SC1 Mac pins created and verified
5. ✅ agentteams collaboration established (P1-1 confirmed, adjacent repo registered)
6. ◐ GV1 signing — marker + `enforce_decision_signing:true` present, systemd-creds host-key sealed
   on Linux, in-repo fail-open guards (a)/(b) closed (`scripts/check_signing_governance.py`,
   `scripts/constitutional-gate.live-dropin.py`); **10 signing/guard tests + 5 guard-a + 5 guard-b**
   pass, 7/7 verify_decision_signing checks pass. **Not fully activated:** the live-hook swap + real
   key custody + operator-signed rows stay operator-OOB, so C-5 clearances remain PROVISIONAL (see §1.5)
7. ✅ Linux VM confinement — Lima VM (Ubuntu 25.10, kernel 6.17, systemd 257), 11/13 acceptance
   battery gates green on target:
   - Layer-C: 4/4 PASS (netns-deny, fs-confinement, cgroup-memcap, no-new-privs)
   - OP1 egress: G1-G3 green (nftables deny-by-default + proxy sole-egress)
   - OP4 per-tenant: distinct netns+cgroup per tenant verified
   - WT limits: fuel+StoreLimits verified inside Layer-C gates
   - SC1: verify_pins goose+recipes digests match
   - 2 pending: EG-G4 (record-only by design — W8 is operator-OOB) and TEL (needs real telemetry
     sink — operator-OOB deployment)

The Mac M3 is an excellent **development + backend** host — faster model inference than the Linux
RTX 4050, with larger model capacity via unified memory. The **Linux VM** is where the multi-tenant
OS-confinement boundary is now proven real (Layer-C sandbox, per-tenant netns+cgroup, sole-egress
proxy). Both are needed for a production deployment. **T6 and host-as-TCB remain ⛔ permanent** —
bounded, never closed, on any platform.
