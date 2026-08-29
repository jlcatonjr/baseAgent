# What it actually takes: baseAgent agents safely on Linux

The gap between the reference (`augment/` + `serve/` + the built WASM components + the boundary evidence)
and a real deployment was exactly two things that macOS-in-a-sandbox could not provide: **a real
Component-Model runtime with resource limits (`wasmtime`)** and **a real OS sandbox (`deny network*` +
syscall/filesystem confinement)**. **Linux removes that blocker.** This is the concrete build.

**What Linux does NOT change:** the Biscuit/Datalog policy engine stays **HARD STOP** (docs 06/13); and
two residuals stay **⛔ permanent** — T6 (exfiltration *through* the sanctioned LLM endpoint is bounded,
never closed) and the host-as-TCB (a mis-wired or compromised host defeats everything). Every "confined"
claim below means *authority-confined + resource-bounded + network-default-denied-to-one-endpoint* — not
"cannot exfiltrate."

> **Already verified (2026-08-28), see [`../serve/deploy/`](../serve/deploy/):**
> - **[B] wasmtime 48.0.1 — item 1 enforcing runtime + item 2 resource limits DEMONSTRATED.** The **real
>   augmented-agent C component runs under wasmtime** (`serve/deploy/component-host/`) with model-access
>   **mediated** (revoke → the backend is *not reached*, `backend-calls=0`), the backend a host closure
>   the guest has no WIT path to, under fuel + memory limits — stronger than the `jco`→`node` behaviour
>   gate. Resource limits enforced: a runaway is killed by fuel, a memory-bomb contained by `StoreLimits`
>   (**item 2 / DoS, no longer OOB**). All three components pass **Level-2 world-binding validation**.
>   (OS-agnostic — the runtime, not the OS.)
> - **[C] Layer-C OS sandbox — 4/4 PASS on a real Linux VM** (`testLinux`, kernel 7.0.0-30-generic):
>   network-namespace egress-deny (**T5**), `bwrap` read-only-root fs confinement (**T1/T4**), cgroup v2
>   `MemoryMax` OOM-kills a memory-bomb (**DoS**), and `NoNewPrivs=1`. The Layer-C tier the report marked
>   operator-OOB is now demonstrated on the real kernel.
>
> - **End-to-end composition — ✅ PASS on Linux** (`serve/deploy/linux-e2e/`): the wasmtime
>   component-host (real C component, mediated, fuel/memory-limited) runs **inside** the Layer-C gates
>   (network-namespace egress-deny + cgroup `MemoryMax`) on the `testLinux` kernel — runtime boundary and
>   OS sandbox composed. Every tier is now demonstrated *and composed* on the real target.
>
> Still to build (deployment engineering, not capability): the **operational plane** — egress proxy,
> secrets broker, request gateway, telemetry, multi-tenant orchestration. T6 and host-TCB remain
> ⛔ permanent.

## Target architecture (now buildable on Linux)

```
 client ─▶ [A] request gateway (authN/Z, per-tenant rate)          ── one Linux service
              │
              ▼   PER TENANT / PER AGENT — one sandboxed process:
        ┌──────────────────────────────────────────────────────────────┐
        │ [C] OS sandbox: user-ns + seccomp-bpf + Landlock + net-ns      │
        │     cgroup v2 (cpu.max, memory.max)   no ambient fs / no net   │
        │   ┌────────────────────────────────────────────────────────┐  │
        │   │ [B] wasmtime host (embeds the augmented-agent component) │  │
        │   │     fuel / epoch deadline · StoreLimits (memory)         │  │
        │   │     WASI grant = NONE beyond the 4 caps                  │  │
        │   │     mediation (revoke/budget/caveats, fail-closed)       │  │
        │   │     guest = untrusted agent code, in its own wasm store  │  │
        │   └────────────────────────────────────────────────────────┘  │
        └───────────────┬───────────────────────────────┬───────────────┘
                        ▼ model-access only              ▼ (no other egress)
              [D] egress proxy (only reachable host)   × everything else denied by net-ns/nftables
                  allow ONE LLM endpoint · DLP · rate/size · injection screen · holds the API key
        [E] durable store (revocations/budgets/audit)   [F] secrets broker   [G] telemetry/audit sink
```

## The build, component by component

Each row: the tool, what to do, which roadmap item / threat it closes, and how you **prove** it (an
acceptance gate — mirroring the repo's existing escape-test discipline in
`docs/runbooks/os-enforced-confinement-macos.md`).

### [B] The enforcing runtime — `wasmtime` (roadmap items 1 + 2) — THE core
- **Do:** embed `wasmtime` (Rust host binary via the `wasmtime` crate `component` API, or `wasmtime-py`)
  and instantiate the **already-built** augmented-agent component (`wasm/wasm-artifacts/*`). Provide the
  four WIT imports (`locale/rng/market/model-access`) from the host, porting the mediation semantics that
  already exist in `augment/manager.py` / `wasm/host/host.mjs` (revoke → budget → caveats → backend,
  fail-closed). One `Store` per agent.
- **Resource limits (item 2, closes DoS):** `Config::consume_fuel(true)` + periodic fuel top-up, or
  **epoch interruption** with a deadline thread, to bound CPU/wall-clock; `StoreLimitsBuilder` +
  `Store::limiter` to cap linear memory and table growth. A runaway or memory-bomb guest is now *killed*,
  not merely observed.
- **WASI grant (closes the egress-import gap the audit found):** grant the component **no** WASI beyond
  what it needs. The C component imports only the 4 caps (nothing to deny). Rust imports
  `wasi:filesystem/*`; Endo.js imports `wasi:http/outgoing-handler` — under wasmtime you simply **do not
  add** those to the linker (or wire them to a denying impl), so the imports fail to resolve / are inert
  by *operator policy*, not by hope. Prefer the **C component** for the tightest surface.
- **Prove:** `wasm-tools validate --features component-model` (world-binding, Level-2); a fuel-exhaustion
  test (infinite-loop guest → trap, host survives); a memory-bomb test (guest OOMs its store, host
  survives); a WASI-deny test (Endo.js `outgoing-handler` call → denied); backend-unreachable now holds
  by **world-binding**, not just the host's BFS.

### [C] The OS sandbox (roadmap Layer C) — Linux primitives
- **Do:** run each wasmtime host process inside a sandbox: **user namespaces** (unprivileged), a
  **read-only root** + a tmpfs scratch (no `$HOME`, no site-packages), **seccomp-bpf** to allow only the
  syscalls wasmtime needs, and **Landlock** path rules. Use `bubblewrap` (`bwrap`) for a quick, auditable
  profile, or a container runtime with the equivalent (`--read-only`, `--cap-drop=ALL`,
  `--security-opt seccomp=…`, `--security-opt no-new-privileges`).
- **Network default-deny (closes T5):** a **network namespace with no interfaces** (`unshare -n`), or
  `nftables`/`iptables` egress policy that drops everything **except** the egress proxy's address. This is
  the `deny network*` the report calls mandatory; without it a "confined" agent has open egress — the
  exact false assurance to avoid.
- **OS resource cap (belt-and-suspenders with [B]):** **cgroup v2** `cpu.max` + `memory.max` per
  process/tenant.
- **Prove:** the escape-test battery from the macOS runbook, re-run on Linux: write outside scratch →
  denied; read a sibling/credential dir → denied; open a socket to anything but the proxy → denied;
  fork-bomb / mem-bomb → cgroup-killed, host survives.

### [D] The egress plane (bounds T6) — one proxy, the only route out
- **Do:** a small forward proxy (Rust/Go, or Envoy/nginx) that is the **only** address the net-ns allows.
  It: allow-lists **one** LLM endpoint; runs **outbound DLP** (this is where `serve/egress.py`'s scan
  logic runs *for real*, as a network boundary rather than in-process); enforces **rate/size** limits;
  runs **outbound prompt-injection / DLP screening** (OWASP-LLM). It **holds the API key** (the agent
  never sees it).
- **Prove:** guest can reach the proxy and nothing else; a prompt carrying a planted secret is blocked at
  the proxy; rate/size limits trip. T6 stays ⛔ (a determined agent can still encode data into legitimate
  prompts) — documented, bounded, never "closed."

### [E] Persistence + governance — already logic-complete
- **Do:** deploy `serve/store.py` (SQLite) on a durable volume, or port its schema to Postgres for
  multi-instance. Revocations, budgets, and the append-only audit ledger already survive restart (that
  was the one genuinely-real app-tier guarantee). Add the signed-decision ledger + waiver flow from the
  existing governance runbook, with the signing key in the secrets broker [F], never in a session.
- **Prove:** kill -9 the host mid-run → revocations/budgets intact on restart (the existing
  `test_serve.py::test_revocation_persists_across_restart`, now against the deployed store).

### [F] Secrets broker
- **Do:** inject the LLM API key + the decision-signing key from **systemd credentials**, **HashiCorp
  Vault**, or age-encrypted files unsealed at boot — into the **proxy [D]** and the host, **never** into
  the agent's environment or address space. The OS sandbox [C] denies the agent reading host env.
- **Prove:** the guest process environment + memory contain no key material; only the proxy holds it.

### [A] Request gateway + [G] observability
- **Gateway:** an HTTP front door that authenticates callers, maps caller → tenant, applies per-tenant
  rate limits, and dispatches to that tenant's sandboxed host. **Observability:** ship the audit ledger
  + metrics/tracing (OpenTelemetry) to a log/metrics system; alert on denials, fuel-kills, revocations.

### Multi-tenancy + orchestration (roadmap item 5) — now real isolation
- **Do:** **one sandboxed wasmtime process per tenant/agent** (separate address space + namespaces +
  cgroup), supervised by systemd template units (`agent@.service`) or a container orchestrator. This
  replaces `serve/tenancy.py`'s in-process *structural* separation with real OS isolation.
- **Prove:** tenant A's process cannot read tenant B's memory/fs/socket (separate namespaces) — the
  cross-tenant reflection that `test_serve.py` demonstrates in-process is now impossible.

## Threat-model closure (doc 03 §5) — before vs on Linux

| Threat | Reference (macOS/in-process) | On Linux (this spec) |
|---|---|---|
| T1 fs-write escape | discipline only | ✅ user-ns + Landlock + read-only root |
| T2 confused deputy | ✅ (structural — model object never exposed) | ✅ (unchanged; now behind the runtime) |
| T3 ambient authority | ✅ import surface (C); host stubs (rust/endojs) | ✅ wasmtime linker grants only the 4 caps |
| T4 lateral sibling read | discipline only | ✅ per-process namespaces + Landlock |
| T5 open egress | not enforced | ✅ net-ns / nftables `deny network*` + proxy |
| T6 exfil via LLM endpoint | ⛔ bounded | ⛔ bounded (DLP/rate/injection at the proxy) — never closed |
| DoS (cpu/mem) | ✗ not stopped | ✅ wasmtime fuel/epoch + cgroup v2 |
| host-as-TCB | ⛔ | ⛔ (mis-wiring is the named failure mode) |

## Phased build order (most safety per unit effort)

1. **[B] wasmtime host + resource limits** on the C component — converts confinement from
   behaviour-validated to runtime-enforced, closes DoS. *(The single highest-value step.)*
2. **[C] OS sandbox + net-ns deny-network** — closes T1/T4/T5, the escape surface.
3. **[D] egress proxy + [F] secrets** — bounds T6, removes the key from the agent.
4. **[E] persistence/governance** deploy + **[A] gateway** + **[G] observability**.
5. **Multi-tenant orchestration** — per-tenant sandboxed processes.
6. *(Optional, still HARD STOP unless the operator lifts it)* the portable Biscuit/Datalog policy engine.

## How to build it safely (not on the prod box)

Build and run the **acceptance gates in a disposable Linux environment first** — a local container (start
the Docker daemon) or a dedicated **non-prod** Linux VM — never on the `prod` server as a
build/test target. Only deploy to `prod` once every gate above passes, via the recorded gate-lift +
signed-decision flow the repo's governance already defines. Each numbered acceptance gate is an
escape-test: it must *fail closed* before that layer is trusted.
