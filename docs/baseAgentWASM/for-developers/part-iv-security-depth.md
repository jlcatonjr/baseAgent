# Part IV — Security depth

## The WASM sandbox boundary  ✅ {#W9}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W9 -->
<!-- canonical facts to project:
  1. The wasm VM **isolates the guest**: deny-by-default, no ambient host access unless imported; it
  2. The **Component Model + WIT add capability typing** on top: the guest imports **exactly** the
  3. **The sandbox is what enforces isolation; the harness only trusts it.** In-session that sandbox is
-->

The wasm VM **isolates the guest**: deny-by-default, no ambient host access unless imported. It contains
even **memory-unsafe or hostile** guest code, whose **blast radius is its own linear memory**. The concrete
demonstration is [`../../../wasm/ccpp/containment-probe.c`](../../../wasm/ccpp/containment-probe.c): a
deliberately memory-unsafe guest whose **forged-handle and wild-pointer escapes cannot name host memory or
un-imported authority** — the escapes stay inside the guest's linear memory.

On top of raw isolation, **the Component Model + WIT add capability typing**: the guest imports **exactly**
the declared capabilities and cannot name any it wasn't granted, so "no ambient authority" is a
**link-time property** and the host **mints** each scoped handle via an accessor (W3–W4). Isolation (can't
reach out) and typing (can only name your endowment) compose into the boundary.

**The sandbox enforces isolation; the harness only trusts it.** In-session the sandbox is **V8 core-wasm**;
**in production it is `wasmtime`** (W12). The property that matters — a wasm guest **cannot run reflection
over host objects** the way the Python `serve/` tier can (where `test_egress_is_bypassable_by_reflection`
reaches `handle._manager._backend`) — is a property of the **guest execution model**, enforced at runtime
by the sandbox, not by the BFS check.

## SES / ENDO.js in the WASM architecture, and the "irreducibly necessary?" question  ✅ {#W10}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W10 -->
<!-- canonical facts to project:
  1. **Two distinct SES tiers.** (a) **SES in-realm** — `lockdown()` freezes the realm's shared
  2. **§F3 AFFIRMED — SES-in-wasm works** (supersedes an earlier REFUTED note, which was wrong). The
  3. **RB1 — the in-wasm deny-probe PASSED (2026-08-30).** The deny-*side* is now shown **in-component**,
  4. **Is ENDO.js irreducibly necessary for security via POLA? — No (evidence-led, D4).** POLA in this
-->

**Two distinct SES tiers.** (a) **SES in-realm** — `lockdown()` freezes the realm's shared intrinsics and
`harden(obj)` transitively freezes a capability into a **tamper-proof ocap handle**
([`../../../ports/endojs/core/harden.mjs`](../../../ports/endojs/core/harden.mjs)): a **real boundary
inside a single JS realm, no VM required**, at ~1% cost (W14). (b) **SES-in-wasm** — the SES-hardened
Endo.js guest **compiles to a wasm component** and runs `lockdown()`/`harden()` **inside** the sandbox →
**VM isolation *and* in-realm hardening stacked** (belt-and-suspenders).

**§F3 AFFIRMED — SES-in-wasm works** (supersedes an earlier "REFUTED" note that was wrong). The
SES-hardened Endo.js agent **componentizes into a ~14 MB StarlingMonkey wasm component**,
**world-binding-VALIDATES** (four caps + `step`), and **runs live** through the Component-Model host
(`run-component.mjs` → `step()=true`, caps via the Canonical ABI, `ask()` mediated, backend unreachable).
Crucially, **`lockdown()` ran inside StarlingMonkey's Wizer pre-init without trapping** — SES's
realm-freezing machinery works there. The earlier blocker was **two fixable issues** (W5: versioned
specifier + lazy construction), not a resource limit.

**RB1 — the in-wasm deny-probe PASSED (2026-08-30).** Running `lockdown()` is not the same as showing it
**denies**. RB1 shows the deny-*side* **in-component**, not merely under node/V8 — a guest that *attempts*
escapes, built and run **inside** the StarlingMonkey component:

| Probe | Attempt (from in-guest code) | Observed |
|---|---|---|
| **P1** ambient-authority | is `process` / `fetch` reachable? | **DENY** (absent) |
| **P2** frozen-intrinsic | `Object.prototype.__x__ = 1` | **DENY** (throws — lockdown froze the primordials) |
| **P3** backend-reach | BFS the `imports` surface for the model backend | **DENY** (unreachable) |

**Verdict: PASS** ([`../../../serve/deploy/denyprobe/`](../../../serve/deploy/denyprobe/),
`denyprobe-verdict.json`). This **closes the B2.1 confinement *evidence gap*.** Read the ceiling exactly:
it is **WELL-FORMED evidence, NOT total-containment proof**; the run was on an operator-provisioned macOS
**build host** (`ran_in_session:false`, **not** the Linux VM); and it closes **only** B2.1 — **T6 and
host-as-TCB stay ⛔ bounded, never closed** (W13).

**Is ENDO.js irreducibly necessary for security via POLA? — No, with a sharpened qualification**
(evidence-led, operator decision D4; adversarial-audit refinement). **Distinguish two POLAs.**
**Component-boundary POLA** (what a guest can *name* across the shared-nothing seam) is realized **without
any JavaScript or SES** by the **C component** — WASI-free, closes egress by its import surface, the
*cleanest* boundary claim in the repo. **Intra-realm POLA** (one piece of guest JS cannot poison shared
intrinsics and reach a sibling module's capability — the P2 property) is **not** provided by wasm+WIT and
**is** what SES adds; for a **JS guest composing untrusted sub-code (npm deps)**, SES *is* necessary for
that property. So **ENDO.js/SES is not a prerequisite for component-boundary POLA**, but **is** the anchor
for intra-realm POLA and for the strongest *stacked* (defense-in-depth) tier — now backed by an
in-component deny-probe PASS no other guest has.

Two more honest points: (1) even "POLA is link-time" is only *half* true — no-ambient-authority is
link-time, but least-authority/attenuation is **runtime host-minting** (W4). (2) The clean C claim is
about the **artifact, not the language**: a component's real imports are a *superset* of its world, so an
adversarial author could write C importing `wasi:sockets` just as Endo.js imports `wasi:http` (W11) —
egress is then closed by **Layer-C host policy**, not the language. Plainly: **you get component-boundary
POLA from WASM+WIT (for a cooperatively-authored or Layer-C-backed guest); you get intra-realm POLA plus a
second, independently-evidenced hardening layer from SES-in-wasm when the guest is JavaScript.**

## The import surface, accurately (per-component egress)  ✅ {#W11}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W11 -->
<!-- canonical facts to project:
  1. From `wasm-tools component wit` (not memory), the three components differ in what they import beyond
  2. **"The import surface closes egress" is true for the C component only.** For Rust and Endo.js the
  3. **Practical rule:** use the **C component for a clean boundary claim**; for Rust/Endo.js, state the
-->

Read the import surface off the artifacts with `wasm-tools component wit` — **never from memory**
([`../../../wasm/boundary-evidence.md`](../../../wasm/boundary-evidence.md)). The three components differ in
what they import **beyond** `locale`/`market`/`model-access`:

| Component | Extra imports | Egress closed by… |
|---|---|---|
| **C / C++** | **none** (no `rng`, no `wasi:*`) | **the import surface** — genuinely closed |
| **Rust** | `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:clocks` | host inert WASI stubs (`wasm/harness/wasi-stub.mjs`) / operator WASI grant (Layer C) |
| **Endo.js** | **`wasi:http/outgoing-handler`** (network!), `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:random`, `wasi:clocks` | host inert stubs / operator WASI grant (Layer C) — the network import is *present* |

So **"the import surface closes egress" is true for the C component only.** For Rust and Endo.js the egress
is closed **in-session only because the host wires inert/throwing WASI stubs**
([`../../../wasm/harness/wasi-stub.mjs`](../../../wasm/harness/wasi-stub.mjs)); under wasmtime it is open or
closed **per the operator's WASI grant** — a **Layer-C policy decision**, not a property of the component.

**Practical rule:** use the **C component for a clean boundary claim**; for Rust/Endo.js always state the
**contingency** ("egress bounded by host WASI policy / Layer C"), never imply the component itself closes
it. This is why the Endo.js tier, despite its deny-probe PASS, does not get a clean *egress* claim — its
network import is real, and only host policy stops it.

## Resource confinement vs authority confinement  ✅ {#W12}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W12 -->
<!-- canonical facts to project:
  1. The import-surface / mediation controls confine **authority**, **not resources**: in the node
  2. **`wasmtime` demonstrates resource confinement:** `wasmtime` **48** enforces **fuel (CPU)** and
  3. **Layer C (OS sandbox) composes underneath** and is **4/4 on a real Linux VM**: netns egress-deny,
-->

**A boundary that confines *authority* does not automatically confine *resources*.** The import-surface
and mediation controls (W8–W11) confine authority — what the guest can *name and reach*. They do **not**
bound CPU, wall-clock, or memory: in the node conformance path, a runaway or memory-bomb guest is **not
stopped**. Resource confinement is the **runtime's** job.

**wasmtime demonstrates resource confinement.** `wasmtime` **48** enforces **fuel (CPU)** and
**`StoreLimits` (memory)**, killing a runaway guest and containing a memory-bomb while the host survives
([`../../../serve/deploy/wt-limits/`](../../../serve/deploy/wt-limits/)). The real **runtime boundary** is
demonstrated too: [`../../../serve/deploy/component-host/`](../../../serve/deploy/component-host/) runs the
real **C component** under wasmtime 48 with model-access **mediated** (revoke → backend-calls = 0), the
backend a host closure with no WIT path, under fuel + memory limits.

**Layer C (the OS sandbox) composes underneath** and is **4/4 on a real Linux VM**: netns egress-deny,
`bwrap` filesystem confinement, cgroup memory-cap OOM-kill, `NoNewPrivs`. The **end-to-end composition is
demonstrated on Linux** ([`../../../serve/deploy/linux-e2e/`](../../../serve/deploy/linux-e2e/)): the
wasmtime component-host runs **inside** the Layer-C gates (netns + cgroup) on the real kernel — runtime
boundary and OS sandbox composed in one run.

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

## Runtime-boundary evidence and honest ceilings  ✅/⛔ {#W13}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W13 -->
<!-- canonical facts to project:
  1. **What `jco`→`node` proves vs what it does not.** The harness proves two *separate* properties:
  2. **The real runtime boundary is now demonstrated** under **wasmtime 48** (W12.2): the property the node
  3. **SES deny-side shown in-component** (RB1, W10.3): the strongest stacked tier's boundary **denies**
  4. **Permanent residuals ⛔ — never closed.** **T6**: exfiltration *through* the one sanctioned LLM
-->

**What `jco`→`node` proves, and what it does not.** The harness proves two *separate* properties, kept
separate ([`../../../wasm/boundary-evidence.md`](../../../wasm/boundary-evidence.md)):

1. **Host import-surface confinement** (structural, sandbox-independent) — the backend is absent from the
   graph reachable via the guest's imports. **Holds even with no sandbox**, so it is host-wiring hygiene,
   not sandbox enforcement.
2. **Fail-closed mediation** — `revoke()` → refused, past budget → rate-limited, a hostile guest's direct
   backend calls = 0. Real, and independent of the sandbox.

So `jco`→`node` is a **behaviour / conformance gate, NOT the runtime boundary itself**: it *trusts* the
sandbox and does not test world-binding.

**The real runtime boundary is now demonstrated** under wasmtime 48 (W12): the property the node harness
could only *trust* is *shown* under a genuine Component-Model runtime, and the Python reflection bypass
`serve/` cannot stop is **closed for a wasm-hosted guest** because a wasm guest cannot execute reflection
over host objects. **And the SES deny-side is shown in-component** (RB1, W10) — the strongest stacked
tier's boundary *denies* from inside StarlingMonkey, closing the last confinement *evidence* gap (B2.1).

**The two permanent residuals — ⛔, never closed.**

- **T6** — exfiltration *through* the one sanctioned LLM endpoint is **bounded** (DLP / rate / size /
  injection screening), **never eliminated**. A "confined" agent means fs-confined +
  sibling-read-excluded + network-default-denied-to-one-endpoint — **not** "cannot exfiltrate."
- **Host-as-TCB** — the host is the trust root; **mis-wiring is a named failure mode** (doc 03 §6.4). No
  amount of guest confinement removes the host from the trusted base.

Both are on a standing register ([`../../../docs/residuals-register.md`](../../../docs/residuals-register.md),
R1/R2) with a **mechanical guard**:
[`../../../scripts/check_no_closed_residual.py`](../../../scripts/check_no_closed_residual.py) **fails the
build** if any prose attaches a closure word to T6 or host-TCB — which stay bounded, never closed. The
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
