# Part I — Why WASM

## The problem WASM solves for baseAgent {#W1}
<!-- dial: R=Full -->

baseAgent's stated hard problem is to **safely run untrusted, possibly LLM-driven agents** as a
server-side service. When an agent's behaviour can be authored by a compromised, jailbroken, or
prompt-injected language model, the code inside the agent is an **adversary**: it may try to read a
peer's private state, reach credentials, or exfiltrate. That is not a modelling problem — it is exactly
the **object-capability + sandbox** problem, with the classic obligations spelled out in the
architecture spec (doc 03 §2): an *explicit adversary*, an *explicit TCB*, POLA / no ambient authority,
*complete mediation as an obligation* (not assumed), deny-by-default egress, and *output-is-data*.

**WASM is adopted as the portable confinement substrate for that problem.** A WebAssembly virtual
machine is **deny-by-default**: a guest has **no ambient host access** — no syscalls, no filesystem, no
network, no host memory — unless an authority is **explicitly imported**. This is what lets the
framework contain even **memory-unsafe or hostile** guest code: the blast radius of anything the guest
does is **its own linear memory** (W9). The point is not that the guest is trusted to behave; it is
that it *cannot* misbehave outside what it was handed.

**Why WASM as the *portable primary*, rather than an OS sandbox?** OS-specific mechanisms (seccomp /
Landlock on Linux, Seatbelt on macOS, job objects on Windows) are real and are used — but as **Layer C**,
a backstop (W12). WASM is chosen as the primary boundary because **one artifact and one capability
contract run identically across hosts** (doc 04 §5.2): the same `.component.wasm` and the same
`wit/baseagent-abm.wit` world enforce the same least authority whether the host is Linux, macOS, or a
browser. The OS layer then *composes underneath* to add resource and egress enforcement, rather than
being the thing you must re-implement per platform.

**Scope the portability claim honestly.** What is portable is the **artifact and the capability
contract** — *not* the isolation *guarantee* and *not* the deployable secure *system*. The guarantee is
only as portable as the specific `wasmtime` / Cranelift build on each host (Cranelift emits per-host
machine code, so a codegen bug is a per-host escape), and in-session the sandbox is *V8 core-wasm* while
production is *wasmtime* — two different sandboxes, so "runs identically" already bends at the validation
boundary. And the mandatory OS layer is not portable: **Layer C is mandatory-in-prod and Linux-specific**
(`netns` / `bwrap` / cgroup / `NoNewPrivs`), demonstrated only on the Linux VM (W12). The trade is a
small, mature, per-platform OS-sandbox TCB for one large cross-platform runtime TCB — a real trade, not a
pure win. Portable artifact ≠ portable guarantee.

**Who actually pays for this.** This handbook inherits the base-agent / endowment / plain-vs-augmented
split from the companion guide ([`../baseAgentForBeginners/`](../../baseAgentForBeginners/), S1–S3): a
*plain* agent is a cheap native object with a non-adversarial endowment (locale / rng / market); an
*augmented* agent additionally holds the adversarial `model-access` capability — "ask the model" — and
**that one capability pulls it into the confined WASM tier**. So the framework pays the WASM boundary
cost (W14) **only where the LLM makes it necessary**, never for the millions of plain agents. **Two
honest caveats:** the confinement trigger is *holding `model-access`*, which equals "only the adversarial
agents" **only if** adversariality is fully captured by that capability (a plain agent can still be
adversarial for other reasons — malicious market logic, a compromised developer — yet stay unconfined
native) **and** classification is correct at authorship; and the economics assume augmented agents are
the **rare** case — if most agents end up needing the model, the "cheap" argument weakens.

```mermaid
flowchart TB
  subgraph host["Trusted host (the TCB)"]
    M["Model / grid / RNG<br/>authority root"]
    B[("LLM backend<br/>host closure only")]
  end
  subgraph plain["Plain agent — native, cheap"]
    PA["locale · rng · market<br/>(no model-access)"]
  end
  subgraph conf["Augmented agent — CONFINED in WASM"]
    AA["locale · rng · market<br/>+ model-access (adversarial)"]
  end
  M -->|mints scoped caps| PA
  M -->|mints scoped caps| AA
  AA -.->|"ask() — mediated, data only"| B
  classDef t fill:#eef,stroke:#557; classDef d fill:#fee,stroke:#a55;
  class PA t; class AA d;
```

## What WASM is, and is not, for us (metalanguage vs facilitator) {#W2}
<!-- dial: R=Full -->

The word "WASM" hides four **distinct layers**, and the architecture depends on keeping them apart
(doc 04 §2):

- **Core WASM** — a typed stack machine over a linear memory. It has arithmetic, functions, and memory;
  it has **no I/O and no notion of a capability**. It is a compilation target and a behavioural
  substrate, nothing more.
- **WASI** — a standardized set of **host-import interfaces** (filesystem, clocks, sockets, …) that a
  guest *may* import to reach the system. WASI is authority; whether a guest gets any of it is a host
  decision (W11).
- **The Component Model** — a layer above core modules that composes typed **components** across a
  **shared-nothing** boundary using the **Canonical ABI** (flattened params, `cabi_realloc`, linear-
  memory string lifting; W5). Components cannot see each other's memory.
- **WIT** (WebAssembly Interface Types) — the **IDL** that declares a component's imports and exports as
  typed **interfaces**, **resources**, and **worlds** (W3).

With those separated, the design's two claims about "WASM as a metalanguage" become precise:

1. **The strong claim — "WASM *is* baseAgent's metalanguage" — is rejected as stated** (doc 04 §3.1).
   Core WASM is a target, not a language in which the ocap model is *expressed*: it does not natively
   carry `own` / `borrow`, resources, or interface types. You cannot read least authority off a `.wasm`.
2. **Two weaker claims survive and are accepted** (doc 04 §3.2–3.4):
   - **WIT is an *interface* metalanguage.** It *does* express the capability spine: a **resource** is
     an unforgeable handle, **`own` / `borrow`** are move / lend, and a **world** names the *exact* set
     of authorities a component may link to. The POLA structure is legible in the WIT.
   - **WASM is the confinement *facilitator*.** It is the substrate that **enforces** least authority at
     run time — deny-by-default, shared-nothing, no un-imported authority nameable.

   These are two different axes — *expressing* the model versus *enforcing* the behaviour. WASM/WIT wins
   the enforcement axis outright and **half** the expression axis (the interface half).

**Where WASM falls short of the full ocap model is a design boundary, not a defect** (doc 04 §2.5).
Capability **delegation and attenuation *policy*** — caveats, "you may use this but only N times, only
before T" — is **not** expressible in WIT and lives **above** it, in the host. The WIT surface *names*
authority; the host *mints and mediates* it. That division is deliberate: it is why the caveat /
policy layer is a host concern (and why the portable policy-token engine is a separate, still-⚙ piece),
not something the wasm boundary is asked to do.

```mermaid
flowchart TB
  core["core WASM<br/>typed VM, linear memory, no I/O"]
  wasi["+ WASI<br/>host-import interfaces (authority)"]
  cm["+ Component Model<br/>shared-nothing, Canonical ABI"]
  wit["+ WIT<br/>interfaces · resources · own/borrow · worlds"]
  core --> wasi --> cm --> wit
  wit -. "policy / caveats live ABOVE, in the host" .-> host["host: mint + mediate + attenuate"]
  classDef l fill:#eef,stroke:#557; class core,wasi,cm,wit l;
```
