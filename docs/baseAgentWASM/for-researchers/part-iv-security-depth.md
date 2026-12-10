# Part IV — Security depth

## The WASM sandbox boundary  ✅ {#W9}
<!-- dial: S=Core — render per audience-profiles.md; do not add facts not in SKELETON W9 -->
<!-- canonical facts to project:
  1. The wasm VM **isolates the guest**: deny-by-default, no ambient host access unless imported; it
  2. The **Component Model + WIT add capability typing** on top: the guest imports **exactly** the
  3. **The sandbox is what enforces isolation; the harness only trusts it.** In-session that sandbox is
-->

Everything so far described *what the guest is allowed to name*. This section is about the wall
itself. The WASM virtual machine **isolates the guest**: deny-by-default, no reach outside
unless imported, and — crucially — it contains even *memory-unsafe or actively hostile* code.
The blast radius of anything a compromised guest does is its own linear memory, and nothing
else. There is a concrete demonstration in the repo: a deliberately memory-unsafe C guest
(`containment-probe.c`) tries forged handles and wild pointer writes, and none of them can name
host memory or an un-imported power — the escape attempts stay trapped inside the guest's own
memory.

On top of that raw isolation, the Component Model and WIT **add capability typing**: the guest
imports *exactly* the declared capabilities and can name nothing else, so "no ambient
authority" is checked when the world binds (a link-time property, W4), and the host mints each
scoped handle. Two properties compose: *you cannot reach out* (isolation) and *you can only
name your endowment* (typing).

The load-bearing caution for a researcher is this: **the sandbox is what enforces isolation;
the harness of W8 only trusts it.** In-session the sandbox is the V8 engine's core-WASM
support; in production it is `wasmtime` (W12). The property that actually matters — a WASM guest
*cannot run reflection over the host's objects* the way a Python-hosted guest can reach through
a manager to a backend — is a property of the guest execution model, enforced at run time by
the sandbox, not by any structural check.

## SES / ENDO.js in the WASM architecture, and the "irreducibly necessary?" question  ✅ {#W10}
<!-- dial: S=Core — render per audience-profiles.md; do not add facts not in SKELETON W10 -->
<!-- canonical facts to project:
  1. **Two distinct SES tiers.** (a) **SES in-realm** — `lockdown()` freezes the realm's shared
  2. **§F3 AFFIRMED — SES-in-wasm works** (supersedes an earlier REFUTED note, which was wrong). The
  3. **RB1 — the in-wasm deny-probe PASSED (2026-08-30).** The deny-*side* is now shown **in-component**,
  4. **Is ENDO.js irreducibly necessary for security via POLA? — No (evidence-led, D4).** POLA in this
-->

SES (Secure ECMAScript) is a way of hardening JavaScript from the inside. `lockdown()` freezes
the shared built-ins of a JavaScript realm so no code can poison, say, `Object.prototype` and
reach into another piece of code; `harden()` deep-freezes an object into a tamper-proof
capability handle. This gives **two distinct tiers**. *SES in-realm* is a real boundary inside a
single JavaScript world with **no virtual machine at all**, and it is nearly free (~1% cost,
W14). *SES-in-wasm* takes the SES-hardened JavaScript guest and **compiles it into a WASM
component**, so `lockdown()`/`harden()` run *inside* the sandbox — VM isolation and in-realm
hardening stacked, belt and suspenders.

**Does the stacked tier actually work? Yes — §F3 is AFFIRMED** (correcting an earlier note that
said "refuted," which was simply wrong). The SES-hardened JavaScript agent componentizes into a
~14 MB StarlingMonkey WASM component, binds the world (four capabilities + `step`), and runs
live and mediated. Notably, `lockdown()` — SES's realm-freezing machinery — **ran inside the
component's pre-initialization without trapping**. The earlier blocker turned out to be two
fixable toolchain issues (W5), not a fundamental limit.

**And the deny-side is now shown too: the in-wasm deny-probe PASSED (2026-08-30).** A "probe"
guest that *attempts* escapes was built and run *inside* the component: (P1) is ambient
authority like `process`/`fetch` reachable? — DENY, absent; (P2) can it mutate a frozen
built-in? — DENY, it throws; (P3) can it reach the backend by walking its imports? — DENY,
unreachable. Verdict PASS. **Read the ceiling exactly.** This is *well-formed evidence, not
total-containment proof*: the run was on an operator-provisioned macOS build host, not the Linux
VM, and it closes **only** the specific confinement *evidence* gap (B2.1). It does **not** close
the two permanent residuals — T6 and host-as-TCB stay bounded, never closed (W13). Keeping that
distinction is the discipline: an honest ceiling names what a result does *not* prove.

**Now the key intellectual point for this audience: is SES *irreducibly necessary* for POLA?
No — but the honest answer needs one distinction.** It is tempting to think that securing an
LLM-driven agent requires the elaborate JavaScript-hardening machinery, but the evidence says
otherwise once you separate **two kinds of POLA.** The first is **component-boundary POLA** — which
authority a guest can *name* across the sealed boundary — and it is realized with **no JavaScript and
no SES at all** by the **C component** (WASI-free, closes egress by its import surface; the cleanest
boundary claim in the repo). The second is **intra-realm POLA** — the guarantee that one piece of guest
JavaScript cannot quietly corrupt the shared language machinery and reach a *sibling* module's
capability (the very thing the deny-probe's P2 test exercises). That property is **not** provided by
WASM+WIT, and it **is** exactly what SES adds; for a JavaScript guest that pulls in untrusted sub-code
(npm dependencies), SES *is* necessary for it. So SES is **not a prerequisite for component-boundary
POLA**, but it **is** the anchor for intra-realm POLA and the strongest *stacked*, defense-in-depth
tier — now with an in-component deny-probe PASS no other guest has. Two footnotes worth keeping honest:
even "POLA is link-time" is only half the story (the *attenuation* half is enforced by the host at
runtime, not at link time); and the C component's clean egress is a property of *that cooperative,
WASI-free artifact*, not of the C language — an adversarial author could widen a C guest's imports just
as the JavaScript guest imports networking, at which point only the OS layer (Layer C) closes it.

## The import surface, accurately (per-component egress)  ✅ {#W11}
<!-- dial: S=Core — render per audience-profiles.md; do not add facts not in SKELETON W11 -->
<!-- canonical facts to project:
  1. From `wasm-tools component wit` (not memory), the three components differ in what they import beyond
  2. **"The import surface closes egress" is true for the C component only.** For Rust and Endo.js the
  3. **Practical rule:** use the **C component for a clean boundary claim**; for Rust/Endo.js, state the
-->

"Egress" means a guest's ability to send data *out* — to the network, the filesystem, or the
world. A guest's egress is bounded by its **import surface**: the list of powers it imports. And
here the three guests differ sharply, read directly off the compiled artifacts (never from
memory):

| Component | Extra imports beyond the shared caps | Egress closed by… |
|---|---|---|
| **C / C++** | **none** (no `rng`, no WASI) | **the import surface** — genuinely closed |
| **Rust** | `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:clocks` | host inert stubs / operator WASI grant (Layer C) |
| **Endo.js** | **`wasi:http/outgoing-handler` (network!)**, plus filesystem/io/cli/random/clocks | host inert stubs / operator WASI grant (Layer C) |

The honest reading: **"the import surface closes egress" is literally true only for the C
component.** For Rust and Endo.js the egress is closed *in-session only because the host wires
inert, throwing stubs* in place of those WASI imports; under a real runtime it is open or closed
according to the operator's WASI grant — a Layer-C policy decision, **not** a property of the
component itself. The practical rule for anyone citing this work: use the **C component for a
clean boundary claim**; for Rust or Endo.js, always state the contingency ("egress bounded by
host WASI policy / Layer C") and never imply the component closes it. This is also why the
Endo.js tier, despite its deny-probe PASS, does not get a clean *egress* claim — its network
import is real, and only host policy stops it.

## Resource confinement vs authority confinement  ✅ {#W12}
<!-- dial: S=Core — render per audience-profiles.md; do not add facts not in SKELETON W12 -->
<!-- canonical facts to project:
  1. The import-surface / mediation controls confine **authority**, **not resources**: in the node
  2. **`wasmtime` demonstrates resource confinement:** `wasmtime` **48** enforces **fuel (CPU)** and
  3. **Layer C (OS sandbox) composes underneath** and is **4/4 on a real Linux VM**: netns egress-deny,
-->

There are two different things a boundary can confine, and mixing them up is a classic error.
**Authority** confinement is about what the guest can *name and reach* — the subject of every
prior section. **Resource** confinement is about how much *CPU, wall-clock, and memory* the
guest can burn. The import-surface and mediation controls confine authority; they do **not**
bound resources at all. In the in-session Node path there is no CPU or memory limit — a runaway
loop or a memory-bomb guest simply is *not stopped* there. Resource confinement is the
**runtime's** job.

The production runtime, `wasmtime` (version 48), demonstrates it: it enforces **fuel** (a CPU
budget) and **memory limits**, killing a runaway guest and containing a memory-bomb while the
host survives. And the real *authority* boundary is demonstrated on the same runtime — the real
C component runs under wasmtime with `model-access` mediated (revoke → zero backend calls) under
those limits. Beneath all of that, **Layer C — the operating-system sandbox — composes
underneath**, and is 4/4 on a real Linux VM: network-namespace egress-deny, filesystem
confinement, a memory cgroup that OOM-kills, and a no-new-privileges flag. The end-to-end
composition is shown on Linux: the wasmtime host runs *inside* the Layer-C gates on a real
kernel — runtime boundary and OS sandbox stacked in one run.

The picture to carry away is a stack of independent layers, each catching what the one above
does not:

```mermaid
flowchart TB
  subgraph A["Layer A — SES in-realm (optional, JS guests)"]
    ses["lockdown() + harden()<br/>(hardening, ~free)"]
  end
  subgraph B["Layer B — WASM boundary (primary)"]
    vm["wasm sandbox + WIT world<br/>authority confinement"]
    rt["wasmtime: fuel + memory<br/>resource confinement"]
  end
  subgraph C["Layer C — OS sandbox (mandatory in prod)"]
    os["netns · fs confine · cgroup mem · NoNewPrivs"]
  end
  ses --> vm --> rt --> os
  classDef a fill:#eef,stroke:#557; classDef b fill:#efe,stroke:#5a5; classDef c fill:#ffd,stroke:#aa5;
  class ses a; class vm,rt b; class os c;
```

## Runtime-boundary evidence and honest ceilings  ✅/⛔ {#W13}
<!-- dial: S=Core — render per audience-profiles.md; do not add facts not in SKELETON W13 -->
<!-- canonical facts to project:
  1. **What `jco`→`node` proves vs what it does not.** The harness proves two *separate* properties:
  2. **The real runtime boundary is now demonstrated** under **wasmtime 48** (W12.2): the property the node
  3. **SES deny-side shown in-component** (RB1, W10.3): the strongest stacked tier's boundary **denies**
  4. **Permanent residuals ⛔ — never closed.** **T6**: exfiltration *through* the one sanctioned LLM
-->

This is the section where the handbook practices its own discipline: naming exactly what the
evidence proves, and what it does *not*. The in-session harness proves two *separate* things —
(a) that the host's import surface is wired so the backend is absent from anything the guest can
reach (structural, and it holds even with no sandbox at all), and (b) that mediation fails
closed (`revoke()` refuses, past-budget rate-limits, a hostile guest's direct backend calls
number zero). But it is a **behaviour/conformance gate, not the runtime boundary itself**: it
*trusts* the sandbox and does not test world-binding.

The real runtime boundary is now *demonstrated* under wasmtime (W12): the property the Node
harness could only trust is *shown* under a genuine Component-Model runtime, and the reflection
bypass a Python host cannot stop is closed for a WASM-hosted guest, because a WASM guest cannot
run reflection over host objects. The SES deny-side is shown in-component too (RB1, W10),
closing the last confinement *evidence* gap.

**And then the permanent residuals — which must never be called closed.** There are two, and a
CI check (`scripts/check_no_closed_residual.py`) *fails the build* if any prose attaches
"closed," "eliminated," or "resolved" to either:

- **T6** — exfiltration *through* the one sanctioned LLM endpoint is **bounded** (data-loss
  screening, rate limits, size caps, injection screening) but **never eliminated**. A
  "confined" agent means filesystem-confined, sibling-read-excluded, and
  network-default-denied-to-one-endpoint — it does **not** mean "cannot exfiltrate."
- **Host-as-TCB** — the host is the trust root, and mis-wiring the host is a named, permanent
  failure mode. No amount of guest confinement removes the host from the trusted base.

These are architectural residuals: not gaps waiting to be filled but ceilings the design
acknowledges. For a researcher, this is the model of honest reporting the whole handbook aims
at — a "PASS" that also states what it does not cover.

```mermaid
flowchart LR
  adv["Adversary<br/>(jailbroken LLM writes the guest code)"] --> guest
  subgraph confined["Confined by Layers A / B / C"]
    guest["Guest component"]
  end
  guest -->|"only via mediated ask()"| ep["one LLM endpoint"]
  ep -. "T6: exfil through the reply — BOUNDED, never closed ⛔" .-> out(("outside"))
  guest -.->|"blocked: files, sibling-read, open network"| x["✗ denied"]
  host["Host = TCB — mis-wiring is the residual ⛔"] --- confined
  classDef r fill:#fdd,stroke:#a33; class ep,out,host r;
```
