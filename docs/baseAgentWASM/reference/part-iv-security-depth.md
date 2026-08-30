# Part IV — Security depth

## The WASM sandbox boundary {#W9}
<!-- dial: R=Full -->

The wasm VM **isolates the guest**: deny-by-default, no ambient host access unless imported. It contains
even **memory-unsafe or hostile** guest code, whose **blast radius is its own linear memory**. The C
[`wasm/ccpp/containment-probe.c`](../../../wasm/ccpp/containment-probe.c) is the concrete demonstration:
a deliberately memory-unsafe guest compiles to a component whose **forged-handle and wild-pointer escape
attempts cannot name host memory or un-imported authority** — the escapes stay inside the guest's linear
memory.

On top of raw isolation, **the Component Model + WIT add capability typing**: the guest imports
**exactly** the declared capabilities and cannot name any it wasn't granted, so "no ambient authority"
is a **link-time property** and the host **mints** each scoped handle via an accessor (W3–W4). Isolation
(you can't reach out) and typing (you can only name your endowment) compose into the boundary.

**The sandbox enforces isolation; the harness only trusts it.** In-session that sandbox is **V8
core-wasm**; **in production it is `wasmtime`** (W12). The property that matters — a wasm guest **cannot
run reflection over host objects** the way the Python `serve/` tier can (where
`test_egress_is_bypassable_by_reflection` reaches `handle._manager._backend`) — is a property of the
**guest execution model**, enforced at runtime by the sandbox, not by the BFS check.

## SES / ENDO.js in the WASM architecture, and the "irreducibly necessary?" question {#W10}
<!-- dial: R=Full -->

### Two distinct SES tiers

- **SES in-realm.** `lockdown()` freezes the realm's shared intrinsics (so no code can poison
  `Object.prototype` and reach into another), and `harden(obj)` transitively freezes a capability into a
  **tamper-proof ocap handle** ([`ports/endojs/core/harden.mjs`](../../../ports/endojs/core/harden.mjs)).
  This is a **real boundary inside a single JS realm, no VM required**, at ~1% cost (W14).
- **SES-in-wasm.** The SES-hardened Endo.js guest **compiles to a wasm component** and runs
  `lockdown()` / `harden()` **inside** the sandbox → **VM isolation *and* in-realm hardening stacked**
  (belt-and-suspenders): if the VM ever leaked, the frozen realm is still a boundary, and vice-versa.

### §F3 AFFIRMED — SES-in-wasm works

This **supersedes an earlier "REFUTED" note, which was wrong.** The SES-hardened Endo.js agent
(`wasm/endojs/entry.mjs` → the `ports/endojs/` core, `lockdown()` at pre-init) **componentizes into a
~14 MB StarlingMonkey wasm component**, **world-binding-VALIDATES** (four caps + `step`), and **runs
live** through the Component-Model host (`run-component.mjs` → `step()=true`, caps via the Canonical ABI,
`ask()` mediated, backend unreachable). Crucially, **`lockdown()` ran inside StarlingMonkey's Wizer
pre-init without trapping** — SES's realm-freezing machinery *works there*. The earlier blocker was not a
resource limit; it was **two fixable issues** (W5.3: the versioned import specifier and lazy guest
construction), each isolated with a 2-line repro.

### RB1 — the in-wasm deny-probe PASSED (2026-08-30)

Running `lockdown()` is not the same as showing it **denies**. RB1 closes that: the deny-*side* is now
shown **in-component**, not merely under node/V8. A guest that *attempts* escapes was built and run
**inside** the StarlingMonkey component (macOS, Apple Silicon):

| Probe | Attempt (from in-guest code) | Observed |
|---|---|---|
| **P1** ambient-authority | is `process` / `fetch` reachable? | **DENY** (absent) |
| **P2** frozen-intrinsic | `Object.prototype.__x__ = 1` | **DENY** (throws — lockdown froze the primordials) |
| **P3** backend-reach | BFS the `imports` surface for the model backend | **DENY** (unreachable) |

**Verdict: PASS** (`serve/deploy/denyprobe/denyprobe-verdict.json`). This **closes the B2.1 confinement
*evidence gap*.** Read the ceiling exactly: it is **WELL-FORMED evidence, NOT total-containment proof**;
the run was on an operator-provisioned macOS **build host** (`ran_in_session:false`, **not** the Linux
VM); and it closes **only** B2.1 — **T6 and host-as-TCB stay ⛔ bounded, never closed** (W13). And it is
a **non-exhaustive, cooperatively-authored positive control, run once**: P1/P2/P3 are a hand-chosen
escape set, so a green result *supplies the requested evidence* against those three attacks — it is not
red-team coverage of unenumerated classes (JIT/Cranelift bugs, side-channels, WASI capability confusion)
or of an adaptive adversary who knows the probes. "Closes the gap" means the evidence was supplied, not
that containment is proven.

### Is ENDO.js irreducibly necessary for security via POLA? — No, with a sharpened qualification.

This is the question the handbook was asked to settle, and the evidence settles it (operator decision
D4: follow the sources) — but an adversarial review sharpened *which* POLA, and under *which* threat
model, the answer holds. **Distinguish two POLAs:**

- **Component-boundary POLA** — which authority a guest can *name* across the shared-nothing seam — is
  realized **without any JavaScript or SES at all** by the **C component**, and this is the *cleanest*
  boundary claim in the repo. But note: only the **no-ambient-authority** half of POLA is the link-time
  property; the **least-authority / attenuation** half is a **runtime host-minting** property (W4). POLA
  is the conjunction — link-time-*plus*-runtime-mediated.
- **Intra-realm POLA** — one piece of guest JavaScript cannot poison shared intrinsics and reach a
  sibling module's capability (the **P2** property the deny-probe exercises) — is **not** provided by
  wasm + WIT, and **is** exactly what SES adds. For a **JavaScript guest that composes untrusted
  sub-code** (npm dependencies — SES's actual threat model), **SES *is* necessary** for that property.
  The C component does not refute this; it simply has no intra-guest multi-principal problem to solve.

So: **ENDO.js/SES is *not* a prerequisite for component-boundary POLA** (the C component gives that
alone), but it **is** the anchor for **intra-realm POLA** and for the strongest *stacked*
(defense-in-depth) tier — a value now backed by an **in-component deny-probe PASS** no other guest has.
It is an **additive** layer for the component boundary, and a **necessary** one for JS-guest intra-realm
confinement.

**One more honesty point the review surfaced — the C claim is about the *artifact*, not the language.**
The *reference* C guest is WASI-free, so its egress is closed by the import surface. But a component's
real imports are a **superset** of its world, so under the hostile-*code* model (W1, W9) an adversarial
author could write C importing `wasi:sockets` exactly as the Endo.js guest imports `wasi:http` (W11).
For any adversarially-authored guest, egress is closed by **Layer-C host policy**, not by the language.
So "C is the cleanest boundary" is true **of the trusted-authored WASI-free artifact**, not a guarantee
about C guests in general.

Put plainly: **you get component-boundary POLA from WASM+WIT (for a cooperatively-authored or
Layer-C-backed guest); you get intra-realm POLA — and a second, independently-evidenced hardening layer
— from SES-in-wasm when the guest is JavaScript.** Conflating the two would overstate SES's necessity
for the boundary and understate its necessity for JS intra-realm confinement.

## The import surface, accurately (per-component egress) {#W11}
<!-- dial: R=Full -->

From `wasm-tools component wit` (read off the artifacts, **not** from memory —
`wasm/boundary-evidence.md`), the three components differ in what they import **beyond**
`locale` / `market` / `model-access`:

| Component | Extra imports | Egress closed by… |
|---|---|---|
| **C / C++** | **none** (no `rng`, no `wasi:*`) | **the import surface** — genuinely closed |
| **Rust** | `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:clocks` | host inert WASI stubs (`wasm/harness/wasi-stub.mjs`) / operator WASI grant (Layer C) |
| **Endo.js** | **`wasi:http/outgoing-handler`** (network!), `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:random`, `wasi:clocks` | host inert stubs / operator WASI grant (Layer C) — the network import is *present* |

So **"the import surface closes egress" is true for the C component only.** For Rust and Endo.js the
egress is closed **in-session only because the host wires inert / throwing WASI stubs**; under wasmtime
it is open or closed **per the operator's WASI grant** — a **Layer-C policy decision**, not a property of
the component. The practical rule: **use the C component for a clean boundary claim**; for Rust / Endo.js,
always state the **contingency** ("egress bounded by host WASI policy / Layer C"), never imply the
component itself closes it. This is also why the Endo.js tier, despite its deny-probe PASS, does not get a
clean *egress* claim — its network import is real, and only host policy stops it.

**And even the C claim is about the *artifact*, not the language.** A component's real imports are a
**superset** of its world, so under the hostile-*code* model (W1, W9) an adversarial author could write C
importing `wasi:sockets` exactly as the Endo.js guest imports `wasi:http`. "C closes egress by its import
surface alone" therefore holds for the **WASI-free *reference* C artifact** (trusted-authored); for any
adversarially-authored guest in **any** language, egress is closed by **Layer-C host policy**, not by the
language (see the W10 conclusion). State the C boundary as clean *for that artifact*, never as a C-language
guarantee.

## Resource confinement vs authority confinement {#W12}
<!-- dial: R=Full -->

**A boundary that confines *authority* does not automatically confine *resources*.** The import-surface
and mediation controls (W8–W11) confine authority — what the guest can *name and reach*. They do **not**
bound CPU, wall-clock, or memory: in the node conformance path, a runaway or memory-bomb guest is **not
stopped**. Resource confinement is the **runtime's** job.

**wasmtime demonstrates resource confinement.** `wasmtime` **48** enforces **fuel (CPU)** and
**`StoreLimits` (memory)**, killing a runaway guest and containing a memory-bomb while the host survives
(`serve/deploy/wt-limits/`). And the real **runtime boundary** is demonstrated too:
`serve/deploy/component-host/` runs the real **C component** under wasmtime 48 with model-access
**mediated** (revoke → backend-calls = 0, backend not reached), the backend a host closure with no WIT
path, under fuel + memory limits.

**Layer C (the OS sandbox) composes underneath**, and is **4/4 on a real Linux VM**: netns egress-deny,
`bwrap` filesystem confinement, cgroup memory-cap OOM-kill, `NoNewPrivs`. The **end-to-end composition is
demonstrated on Linux** (`serve/deploy/linux-e2e/`): the wasmtime component-host runs **inside** the
Layer-C gates (netns + cgroup) on the real kernel — runtime boundary and OS sandbox composed in one run.

```mermaid
flowchart TB
  subgraph A["Layer A — SES in-realm (optional, JS guests)"]
    ses["lockdown() + harden()"]
  end
  subgraph B["Layer B — WASM boundary (primary)"]
    vm["wasm sandbox + WIT world<br/>authority confinement"]
    rt["wasmtime: fuel + StoreLimits<br/>resource confinement"]
  end
  subgraph C["Layer C — OS sandbox (mandatory in prod)"]
    os["netns deny-network · bwrap fs · cgroup mem · NoNewPrivs"]
  end
  ses --> vm --> rt --> os
  classDef a fill:#eef,stroke:#557; classDef b fill:#efe,stroke:#5a5; classDef c fill:#ffd,stroke:#aa5;
  class ses a; class vm,rt b; class os c;
```

## Runtime-boundary evidence and honest ceilings {#W13}
<!-- dial: R=Full -->

**What `jco`→`node` proves, and what it does not.** The harness proves two *separate* properties, kept
separate (`wasm/boundary-evidence.md`):

1. **Host import-surface confinement** (structural, sandbox-independent) — the backend is absent from the
   graph reachable via the guest's imports. **Holds even with no sandbox**, so it is host-wiring hygiene,
   not sandbox enforcement.
2. **Fail-closed mediation** — `revoke()` → refused, past budget → rate-limited, a hostile guest's direct
   backend calls = 0. Real, and independent of the sandbox.

So `jco`→`node` is a **behaviour / conformance gate, NOT the runtime boundary itself**: it *trusts* the
sandbox and does not test world-binding.

**The real runtime boundary is now demonstrated** under wasmtime 48 (W12): the property the node harness
could only *trust* is *shown* under a genuine Component-Model runtime, and the Python reflection bypass
that `serve/` cannot stop is **closed for a wasm-hosted guest** because a wasm guest cannot execute
reflection over host objects. **And the SES deny-side is shown in-component** (RB1, W10) — the strongest
stacked tier's boundary *denies* from inside StarlingMonkey, closing the last confinement *evidence* gap
(B2.1).

**The two permanent residuals — ⛔, never closed.**

- **T6** — exfiltration *through* the one sanctioned LLM endpoint is **bounded** (DLP / rate / size /
  injection screening), **never eliminated**. A "confined" agent means fs-confined +
  sibling-read-excluded + network-default-denied-to-one-endpoint — **not** "cannot exfiltrate."
- **Host-as-TCB** — the host is the trust root; **mis-wiring is a named failure mode** (doc 03 §6.4). No
  amount of guest confinement removes the host from the trusted base.

These are on a standing register (`docs/residuals-register.md`, R1/R2) with a **mechanical guard**:
`scripts/check_no_closed_residual.py` **fails the build** if any prose attaches a closure word to T6 or host-TCB — which stay bounded, never closed. The
discipline is enforced, not merely intended.

```mermaid
flowchart LR
  adv["Adversary<br/>(jailbroken LLM authors guest code)"] --> guest
  subgraph confined["Confined by Layers A/B/C"]
    guest["Guest component"]
  end
  guest -->|"only via mediated ask()"| ep["one LLM endpoint"]
  ep -. "T6: exfil through the reply — BOUNDED (DLP/rate/size), never closed ⛔" .-> out(("outside"))
  guest -.->|"blocked: fs, sibling-read, open network"| x["✗ denied"]
  host["Host = TCB — mis-wiring is the residual ⛔"] --- confined
  classDef r fill:#fdd,stroke:#a33; class ep,out,host r;
```
