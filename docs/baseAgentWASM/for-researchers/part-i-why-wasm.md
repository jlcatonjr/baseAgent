# Part I — Why WASM

## The problem WASM solves for baseAgent  ✅ {#W1}
<!-- dial: S=Full — render per audience-profiles.md; do not add facts not in SKELETON W1 -->
<!-- canonical facts to project:
  1. baseAgent's stated hard problem is to **safely run untrusted, possibly LLM-driven agents** as a
  2. WASM is adopted as the **portable confinement substrate** for that problem: a **deny-by-default**
  3. WASM is chosen as the **portable primary** over OS-specific sandboxes (seccomp/Landlock, Seatbelt,
  4. **[inherits](../baseAgentForBeginners/)** the base-agent / endowment / plain-vs-augmented split
-->

Imagine you want to run a piece of code you did not write and do not trust. In an
agent-based model this is not exotic: baseAgent's hard problem is to **safely run
untrusted, possibly LLM-driven agents** as a shared server-side service. When the
behaviour of an agent can be written by a language model that might be jailbroken,
prompt-injected, or simply wrong, the code inside that agent is not a collaborator — it
is an **adversary**. It may try to read another agent's private state, reach a credential,
or smuggle data out. So the question is not "will this agent behave?" but "what can it
*possibly* do, no matter how badly it behaves?"

Three ideas answer that question, and they are worth learning before the jargon lands.

- A **sandbox** is an enclosure that runs code while denying it everything by default. The
  code inside can compute, but it cannot touch the filesystem, the network, or another
  program's memory unless something outside explicitly hands it that access. The value is
  not that the code is trusted; it is that the code *cannot reach past the walls* even if
  it tries.
- **No ambient authority** is the property that nothing is available "just by being here."
  In an ordinary program, any function can open a file or a socket because the operating
  system's powers are ambient — floating in the air, grantable simply by asking. Remove
  ambient authority and a piece of code can do *only* what it was explicitly given, nothing
  more.
- A **capability** is that explicit grant: an unforgeable token that both *names* one
  narrow power and *is* the means of using it. Hold the "read cell 7" capability and you can
  read cell 7; hold nothing and you can read nothing. There is no separate permission check
  to bypass, because possession is permission.

**WASM (WebAssembly) is adopted as the portable substrate that enforces exactly this.** A
WASM virtual machine is deny-by-default: a guest program has no syscalls, no filesystem,
no network, no access to host memory — unless an authority is explicitly imported. That is
what lets the framework run even **memory-unsafe or actively hostile** guest code: the
worst a compromised guest can do is corrupt *its own* linear memory (its "blast radius"),
which reaches nothing outside the box (W9).

**Why WASM as the portable primary, rather than an operating-system sandbox?** OS
mechanisms (seccomp/Landlock on Linux, Seatbelt on macOS, job objects on Windows) are real
and are used — but as a backstop, **Layer C** (W12). WASM is chosen as the primary boundary
because **one compiled artifact and one capability contract behave identically on every
host**: the same component and the same `wit/baseagent-abm.wit` contract enforce the same
least authority whether it runs on Linux, macOS, or in a browser. The OS layer then composes
*underneath* to add resource limits and egress control, instead of being something you must
re-implement per platform.

**Here is the reframe that matters most for a modeler.** A language model is not a mind
bolted onto the system. In this architecture the LLM is **just one more capability an agent
may hold** — and an *adversarial* one. A *plain* agent is a cheap native object holding
only benign endowments (a view of its locale, a random-number stream, a market handle). An
*augmented* agent holds those same endowments **plus one added capability, `model-access`**
— "ask the model." That single adversarial capability is what pulls the agent into the
confined WASM tier. Everything expensive about WASM is paid **only where the LLM makes it
necessary**, never for the millions of plain agents. (The base-agent/endowment/
plain-vs-augmented split itself is inherited from the companion guide
[`../baseAgentForBeginners/`](../../baseAgentForBeginners/), S1–S3; this handbook states the
WASM-specific delta.)

Where does the WASM tier actually sit among baseAgent's parts? Most of the framework is
ordinary native code; the confined WASM box is only the enclosure around the *augmented*
agents that hold `model-access`. The diagram below shows that placement — WASM is a targeted
tier, not a wrapper around the whole system.

```mermaid
flowchart TB
  subgraph repo["baseAgent components"]
    ba["baseagent/<br/>agents & the base model"]
    au["augment/<br/>capability mediation logic"]
    sv["serve/<br/>server-side runtime + deploy"]
    vz["viz/<br/>visualization"]
    subgraph wasmtier["Confined WASM tier (only augmented agents)"]
      pt["ports/<br/>language guests (C · Rust · Endo.js)"]
    end
  end
  ba -->|"plain agents stay native"| sv
  ba -->|"augmented agents run confined"| wasmtier
  au -->|"mediates model-access"| wasmtier
  wasmtier --> sv
  ba --> vz
  classDef n fill:#eef,stroke:#557; classDef w fill:#fee,stroke:#a55;
  class ba,au,sv,vz n; class pt w;
```

## What WASM is, and is not, for us (metalanguage vs facilitator)  ✅ {#W2}
<!-- dial: S=Core — render per audience-profiles.md; do not add facts not in SKELETON W2 -->
<!-- canonical facts to project:
  1. Four distinct layers are kept separate: **core WASM** (a typed stack VM over linear memory; no I/O),
  2. The **"WASM is baseAgent's metalanguage" strong claim is rejected as stated** (doc 04 §3.1): core
  3. **Two surviving, accepted claims** (doc 04 §3.2–3.4): (a) **WIT is an *interface* metalanguage** — it
  4. Where WASM falls short of the full ocap model (doc 04 §2.5) is a **design boundary, not a defect**:
-->

"WASM" is a single word covering four **distinct layers**, and the architecture depends on
never confusing them:

- **Core WASM** — a small typed virtual machine over a block of linear memory. It does
  arithmetic and calls functions; it has **no I/O and no idea what a capability is**. It is a
  compilation target, nothing more.
- **WASI** — a standard set of *host-import* interfaces (files, clocks, sockets, …) a guest
  *may* import to reach the system. WASI **is** authority; whether a guest receives any of it
  is a host decision (W11).
- **The Component Model** — the layer above core modules that lets typed **components** talk
  across a **shared-nothing** boundary (no shared memory) through a fixed calling convention.
- **WIT** — the small interface language that *declares* a component's imports and exports as
  typed **interfaces**, **resources**, and **worlds** (W3).

With the layers separated, a tempting slogan can be judged precisely. The **strong claim
that "WASM *is* baseAgent's metalanguage" is rejected** (doc 04 §3.1): core WASM is a target,
not a language in which the capability model is *written down*. You cannot read least
authority off a raw `.wasm` file, because it carries no notion of move/lend, of a resource,
or of an interface.

Two weaker claims survive and are the ones that matter. First, **WIT is an *interface*
metalanguage**: it genuinely expresses the capability spine — a resource is an unforgeable
handle, `own`/`borrow` mean move/lend, and a *world* names the exact set of authorities a
component may link to, so POLA is legible in the WIT text. Second, **WASM is the confinement
*facilitator***: it is the substrate that *enforces* least authority at run time. These are
two different axes — *expressing* the model versus *enforcing* the behaviour — and WASM/WIT
wins the enforcement axis outright and the interface half of the expression axis.

Where WASM stops short of the full capability model is a **design boundary, not a defect**
(doc 04 §2.5). Fine-grained delegation *policy* — "you may use this, but only N times, only
before time T" (caveats) — is not expressible in WIT; it lives **above** it, in the host. The
WIT surface *names* authority; the host *mints and mediates* it. That division is why the
portable policy-token engine is a separate, still-design-only piece rather than something the
wasm boundary is asked to do.

```mermaid
flowchart TB
  core["core WASM<br/>typed VM · linear memory · no I/O"]
  wasi["+ WASI<br/>host-import interfaces (authority)"]
  cm["+ Component Model<br/>shared-nothing components"]
  wit["+ WIT<br/>interfaces · resources · own/borrow · worlds"]
  core --> wasi --> cm --> wit
  wit -. "policy / caveats live ABOVE, in the host" .-> h["host: mint · mediate · attenuate"]
  classDef l fill:#eef,stroke:#557; class core,wasi,cm,wit l;
```
