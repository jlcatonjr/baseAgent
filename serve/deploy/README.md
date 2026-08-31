# serve/deploy — production acceptance gates

> **Installing on a fresh Linux machine?** Start with
> **[`../../docs/linux-integration-from-scratch.md`](../../docs/linux-integration-from-scratch.md)** —
> the one-command, config-driven path (`bootstrap-integrate.sh` → `deploy.env` → capture → sign →
> verify), with private-repo clone, wasmtime provisioning, and troubleshooting.

Runnable gates that test the Linux/runtime production properties from
[`../../docs/production-deployment-spec.md`](../../docs/production-deployment-spec.md). Each gate must
**fail closed** before that layer is trusted. This directory records what has been **run and passed**
in-session and what still needs a Linux target.

> **This does not make baseAgent production-ready.** It closes specific gates (resource limits, world
> binding). Production still needs the Layer-C OS sandbox, egress proxy, secrets, orchestration; T6 and
> host-as-TCB are permanent.

## Gate results (2026-08-28 macOS host · 2026-08-29 on-target VM captures)

| Gate | Roadmap item | Status | Evidence |
|---|---|---|---|
| **Resource limits (fuel + memory)** | 2 (DoS) | ✅ **PASS on wasmtime 48.0.1** | below |
| **World-binding validation** (Level-2) | 1 | ✅ **PASS on all 3 components** | below |
| **Component hosted under wasmtime w/ mediation** | 1 | ✅ **PASS** (real C component, wasmtime 48) | `component-host/` |
| **Layer-C OS sandbox** — netns deny (T5), fs confinement (T1/T4), cgroup mem-cap (DoS), no-new-privs | Layer C | ✅ **4/4 PASS on Linux** (`testLinux`, kernel 7.0.0-30) | below |
| **End-to-end composition** — wasmtime host *inside* Layer-C | 1 + C | ✅ **PASS on Linux** (`testLinux`) | `linux-e2e/` |

### ✅ Resource limits — wasmtime *actually stops* a runaway / memory-bomb guest (item 2, was OOB)

`wt-limits/` is a real wasmtime host. Run: `cd wt-limits && CARGO_HOME=$TMPDIR/cargohome cargo run --release`.
Captured output (wasmtime **48.0.1**):

```
fuel:runaway-guest-trapped = true    -> wasm trap: all fuel consumed by WebAssembly
fuel:bounded-call-ok       = true
memory:bomb-contained      = true    -> wasm trap: unreachable (StoreLimits denied grow)
RESULT: wasmtime resource limits ENFORCED — runaway (fuel) + memory-bomb (StoreLimits) both stopped, host survived.
```

This closes the exact "confines authority, not resources" gap the boundary evidence flagged: on a real
runtime, a runaway (infinite loop) guest is killed by **fuel**, and a memory-bomb guest is contained by
**StoreLimits** — the host process survives both. `wasmtime` is no longer "absent"; it builds and
enforces limits here (this is OS-agnostic — the runtime, not the OS).

### ✅ World-binding validation (Level-2)

`wasm-tools validate --features component-model` on the built components:

```
ccpp    world-binding VALID
rust    world-binding VALID
endojs  world-binding VALID
```

### ✅ Layer-C OS sandbox — verified on a real Linux VM (`testLinux`, kernel 7.0.0-30-generic)

`layerc-escape-tests.sh` runs the OS-sandbox gates (Linux-kernel features — they cannot run on macOS).
Executed against the VirtualBox `testLinux` VM (userns=1); captured output:

```
[1] network deny (T5)              PASS  net-ns has no external interface (egress denied by default)
[2] filesystem confinement (T1/T4) PASS  bwrap: write outside scratch denied (read-only root)
[3] cgroup v2 memory cap (DoS)     PASS  memory-bomb OOM-killed under a 64M cgroup cap (rc=137; SIGKILL)
[4] no-new-privileges (bwrap)      PASS  bwrap sandbox sets NoNewPrivs=1 (no privilege escalation)
SUMMARY: 4 pass, 0 fail, 0 n/a
```

So on the **real kernel**, all four Layer-C gates hold: **T5** (open egress) closed by a network
namespace, **T1/T4** (fs escape / sibling read) closed by a `bwrap` read-only root, **DoS** closed by a
cgroup v2 `MemoryMax` (a memory-bomb is OOM-killed under a 64 MiB cap), and privilege escalation blocked
(`NoNewPrivs=1`). This is the Layer-C tier the readiness report marked operator-OOB — now demonstrated.
VM toolchain note: `python3` present; `cargo`/`wasmtime`/`wasm-tools`/`gcc` absent (a wasmtime-on-Linux
build would need `rustup` + `build-essential` first — resource limits are OS-agnostic and already shown
on wasmtime, so this is confirmation, not new evidence).

> Reach the VM per `agentteams/references/virtual-machine-testing.md` (NAT forward `127.0.0.1:2222→22`,
> creds in the gitignored `.env`). This Claude session's own sandbox blocks outbound SSH + VBox IPC, so
> the run was driven from an unsandboxed host terminal; the results above are from the real VM.

```bash
bash serve/deploy/layerc-escape-tests.sh    # inside the VM (or scp'd in) — PASS / FAIL / N/A per gate
```

### ✅ Component hosted under wasmtime with mediation (item 1, enforcing runtime)

`component-host/` runs the real C component on wasmtime 48 with mediated model-access + resource limits:

```
A normal:  step-alive=true  backend-calls=1  (mediated ask reached host backend)
B revoked: step-alive=true  backend-calls=0  (mediation refused -> backend NOT reached)
RESULT: real C component under wasmtime OK — world-binding valid, mediation enforced, ...
```

This is stronger than the node behaviour harness: mediation + backend-unreachable are enforced under a
**real Component-Model runtime**, not a JS shim. Item 1's enforcing runtime is demonstrated.

### ✅ End-to-end composition — the full stack on real Linux (`linux-e2e/`)

The final gate: the wasmtime component-host running **inside** the Layer-C gates on the `testLinux` VM.
Captured (`serve/deploy/linux-e2e/`):

```
[A] baseline — real component under wasmtime (host OS):
  A normal:  step-alive=true  backend-calls=1
  B revoked: step-alive=true  backend-calls=0
[B] INSIDE Layer-C — network-namespace (no egress) + cgroup MemoryMax=512M:
  A normal:  step-alive=true  backend-calls=1
  B revoked: step-alive=true  backend-calls=0
  => the wasmtime agent ran network-isolated AND memory-capped (runtime boundary + OS sandbox composed)
```

The real augmented-agent C component — under a genuine wasmtime runtime (world-binding + mediation +
fuel/memory limits) — runs **confined by the OS sandbox** (netns egress-deny + cgroup mem-cap) on the
**real Linux kernel**. Every tier is composed end-to-end.

## Remaining — the operational plane (engineering, not capability)

Every capability is now demonstrated on its real target and composed. What's left is deployment
engineering, per [`../../docs/production-deployment-spec.md`](../../docs/production-deployment-spec.md):
the **egress proxy** ([D], bounds T6) + **secrets broker** ([F]) + **request gateway** ([A]) +
**telemetry** ([G]) + **multi-tenant orchestration** ([E]). And the permanent residuals **T6**
(bounded, never closed) + **host-as-TCB** stay ⛔ by design.

## The rule (unchanged)

Build and run every gate in a **disposable** Linux environment; deploy to `prod` only once they pass,
via the recorded gate-lift + signed-decision flow. Each gate is an escape test — it must fail closed
before its layer is trusted.
