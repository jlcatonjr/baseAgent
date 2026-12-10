# Part I — Why WASM

## The problem WASM solves for baseAgent  ✅ {#W1}
<!-- dial: D=Core — render per audience-profiles.md; do not add facts not in SKELETON W1 -->
<!-- canonical facts to project:
  1. baseAgent's stated hard problem is to **safely run untrusted, possibly LLM-driven agents** as a
  2. WASM is adopted as the **portable confinement substrate** for that problem: a **deny-by-default**
  3. WASM is chosen as the **portable primary** over OS-specific sandboxes (seccomp/Landlock, Seatbelt,
  4. **[inherits](../baseAgentForBeginners/)** the base-agent / endowment / plain-vs-augmented split
-->

baseAgent's hard problem: **run untrusted, possibly LLM-driven agent code as a server-side service.**
When a jailbroken or prompt-injected model authors an agent's behaviour, that code is an **adversary** —
it may try to read a peer's private state, reach credentials, or exfiltrate. That is the textbook
**object-capability + sandbox** problem (doc 03 §2): explicit adversary, explicit TCB, POLA / no ambient
authority, complete mediation, deny-by-default egress.

**WASM is the portable confinement substrate.** A WebAssembly VM is deny-by-default: a guest has **no
ambient host access** — no syscalls, no filesystem, no network, no host memory — unless an authority is
**explicitly imported**. That is what contains even memory-unsafe or hostile guest code: its blast radius
is its own linear memory (W9). WASM is chosen as the **portable primary** over OS sandboxes
(seccomp/Landlock, Seatbelt, job objects) because one `.component.wasm` + one `wit/baseagent-abm.wit`
contract enforce the same least authority on Linux, macOS, or a browser; OS sandboxing (Layer C, W12)
then *backstops* it.

**Who pays.** This handbook inherits the plain-vs-augmented split from
[`../baseAgentForBeginners/`](../../baseAgentForBeginners/) (S1–S3): a *plain* agent is a cheap native
object (locale/rng/market); an *augmented* agent additionally holds the adversarial `model-access`
capability, and **that one capability pulls it into the confined WASM tier**. You pay the boundary cost
(W14) only where the LLM makes it necessary — never for the millions of plain agents.

```mermaid
flowchart LR
  subgraph baseAgent["baseAgent components"]
    core["baseagent/<br/>agents · grid · market"]
    ports["ports/<br/>endowment ports"]
    augment["augment/<br/>model-access mediation"]
    serve["serve/<br/>runtime + Layer-C deploy"]
    viz["viz/"]
  end
  wasm["WASM tier<br/>(confined augmented agents)"]
  augment --> wasm
  serve --> wasm
  ports --> wasm
  core -. plain agents stay native .-> core
  classDef w fill:#efe,stroke:#5a5; class wasm w;
```

## What WASM is, and is not, for us (metalanguage vs facilitator)  ✅ {#W2}
<!-- dial: D=Core — render per audience-profiles.md; do not add facts not in SKELETON W2 -->
<!-- canonical facts to project:
  1. Four distinct layers are kept separate: **core WASM** (a typed stack VM over linear memory; no I/O),
  2. The **"WASM is baseAgent's metalanguage" strong claim is rejected as stated** (doc 04 §3.1): core
  3. **Two surviving, accepted claims** (doc 04 §3.2–3.4): (a) **WIT is an *interface* metalanguage** — it
  4. Where WASM falls short of the full ocap model (doc 04 §2.5) is a **design boundary, not a defect**:
-->

Before you write a guest, keep **four layers** apart (doc 04 §2):

- **Core WASM** — a typed stack VM over linear memory; arithmetic, functions, memory, **no I/O and no
  capability concept**. A compilation target, nothing more.
- **WASI** — a standard set of **host-import** interfaces (filesystem, clocks, sockets…) a guest *may*
  import to reach the system. Authority; whether a guest gets any is a host decision (W11).
- **Component Model** — composes typed **components** across a **shared-nothing** boundary via the
  **Canonical ABI** (W5). Components cannot see each other's memory.
- **WIT** — the IDL that declares imports/exports as **interfaces**, **resources**, and **worlds** (W3).

With those separated, two design claims become precise. The strong claim — **"WASM *is* baseAgent's
metalanguage" — is rejected** (doc 04 §3.1): core WASM does not natively carry `own`/`borrow`, resources,
or interface types, so you cannot read least authority off a `.wasm`. Two weaker claims survive (§3.2–3.4):
**WIT is an *interface* metalanguage** (a `resource` is an unforgeable handle, `own`/`borrow` are
move/lend, a `world` names the exact authority set — the POLA structure is legible in the WIT), and
**WASM is the confinement *facilitator*** (the substrate that *enforces* least authority at run time).
Two axes: WIT wins expression's interface half; WASM wins enforcement outright.

Where WASM falls short of full ocap is a **design boundary, not a defect** (§2.5): delegation/attenuation
*policy* — caveats like "N uses before time T" — is not expressible in WIT and lives **above** it, in the
host. WIT *names* authority; the host *mints and mediates* it (which is why the portable policy-token
engine is a separate, still-⚙ piece).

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
