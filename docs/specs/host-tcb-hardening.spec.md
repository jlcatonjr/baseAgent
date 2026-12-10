# B2 — host-as-TCB hardening spec + wiring-verification tests

> **Scope and honest ceiling.** This is a spec **handed to Plan A**: the hardening checklist and
> **wiring-verification tests** its deploy must pass to **bound** the host-as-TCB residual. Bounding
> is **never a closure.** The host is the irreducible trust root — a **mis-wired or compromised host
> defeats everything**, and **mis-wiring is the named failure mode** of
> `Projects/CapabilityArchitecture/03-architecture-spec.md` §6.4. host-as-TCB is ⛔ permanent
> (`docs/residuals-register.md` R2; `docs/production-deployment-spec.md` threat table). We minimize
> the TCB and verify its wiring; we do not remove the trust root.

## Why wiring-verification is the crux

A boundary is only as good as its instantiation (`03-architecture-spec.md` §6.4). The host applies
the sandbox profile, grants the WASI capabilities, embeds the runtime, wires the mediation, and
routes egress. If any of those is mis-wired, the *layer looks present but enforces nothing* — the
exact false assurance §6.4 warns against (`GOOSE_SANDBOX` build variance, policy→seccomp/Landlock
translation, `~`-expansion in deny paths). So the controls below pair each hardening item with a
**test that the wiring actually holds in the exact build**, run **before** trust.

## Hardening checklist

### B2.1 — Minimal TCB
- Prefer the **C component** — tightest import surface (only the 4 caps; no `rng`, no `wasi:*`;
  `wasm/boundary-evidence.md`). Rust/Endo.js carry `wasi:*` (Endo.js carries
  `wasi:http/outgoing-handler` — network!) and are confined only by operator WASI grant.
- Smallest host binary + smallest dependency surface embedding wasmtime; no unused linker imports.

### B2.2 — Least-privilege host
- Host process runs unprivileged (user namespaces), read-only root + tmpfs scratch, `cap-drop=ALL`,
  `NoNewPrivs=1`, seccomp-bpf allowing only the syscalls wasmtime needs, Landlock path rules.
- Secrets (LLM API key, decision-signing key) injected into the **proxy**/host only, never into the
  agent's env or address space (`[F]` secrets broker; `docs/production-deployment-spec.md`).

### B2.3 — Integrity monitoring of the boundary configuration
- Continuously monitor and attest the boundary config: **sandbox profile**, **WASI grants**,
  **mediation wiring**, net-ns/nftables egress policy, cgroup limits, proxy allow-list. Alert on any
  drift or tampering; ship to the telemetry/audit sink (`[G]`).

## Wiring-verification / acceptance tests (Plan A's deploy MUST pass these)

Each is an **escape test**: it must **fail closed** before that wiring is trusted (mirrors
`serve/deploy/README.md` and the macOS escape-test discipline).

| # | Wiring verified | Acceptance test |
|---|---|---|
| W1 | Sandbox profile **actually enforces** in the exact build | `GOOSE_SANDBOX`/profile is confirmed active *before* any denial claim; write-outside-scratch → **denied**. |
| W2 | Filesystem confinement (T1/T4) | Read a sibling/credential dir → **denied**; write outside scratch → **denied**. |
| W3 | Network default-deny (T5) + one endpoint | Open a socket to anything but the proxy → **denied**; raw (non-proxied) egress → **denied**. |
| W4 | WASI grant = **none** beyond the 4 caps | An un-imported syscall / `wasi:*` call (e.g. Endo.js `outgoing-handler`) → **denied/inert**. |
| W5 | Mediation wiring is fail-closed | `revoke()` → backend **not reached** (`backend-calls=0`); past budget → rate-limited; hostile guest direct backend calls = **0** (`wasm/boundary-evidence.md`). |
| W6 | World-binding is valid | `wasm-tools validate --features component-model` → VALID (Level-2). |
| W7 | Resource limits enforced | Runaway guest → fuel-trapped; memory-bomb → StoreLimits-contained / cgroup OOM-kill; host survives. |
| W8 | Secrets isolation | Guest process env + memory contain **no** key material; only the proxy/host holds it. |
| W9 | Config-integrity monitoring live | Tamper with the sandbox profile / WASI grant / mediation config → drift alert fires. |

## Honest-status requirement

All documentation and dashboards MUST frame host-as-TCB as **⛔ bounded, never closed**
(`docs/residuals-register.md` R2). A fully green W1–W9 board means *the boundary is instantiated as
specified and its wiring was verified* — **not** that the host is "fully secure" or the residual is
"resolved." The trust root remains; the lint `scripts/check_no_closed_residual.py` fails the build
if any closure-family word attaches to host-TCB. Re-run W1–W9 before every gate-lift, per the
recorded gate-lift + signed-decision flow (`serve/deploy/README.md`).
