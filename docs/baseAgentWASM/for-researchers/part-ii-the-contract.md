# Part II — The contract

## The WIT capability contract  ✅ {#W3}
<!-- dial: S=Core — render per audience-profiles.md; do not add facts not in SKELETON W3 -->
<!-- canonical facts to project:
  1. `wit/baseagent-abm.wit` (`package baseagent:abm@0.1.0`) is the **language-neutral contract** every
  2. Each capability is a **`resource`** — an **unforgeable, host-owned handle** the guest can name only
  3. **Accessors are load-bearing (audit B4).** Each interface exposes a `get-*` accessor
  4. **Attenuation is in the type.** `census` returns `(same, other)` **counts, not neighbour objects**;
  5. **A real toolchain constraint shaped the contract:** `stream` is a **reserved WIT keyword** (WASI 0.3
-->

If a capability is an unforgeable token that names one narrow power, then somewhere those
tokens must be *declared* — what powers exist, and what each one lets you do. That declaration
is a single file, [`wit/baseagent-abm.wit`](../../../wit/baseagent-abm.wit) (package
`baseagent:abm@0.1.0`). It is the **language-neutral contract** every guest — whether written
in C, Rust, or JavaScript — compiles against. Think of it as the complete list of doors in the
building and, for each door, exactly what lies behind it.

The contract declares **five capability interfaces** — `locale` (where the agent is and what
it can sense/do there), `rng` (a private random stream), `market` (post orders, read best
quotes), `firm` (Axtell firm formation), and `model-access` (ask the language model) — composed into
**three worlds** (`plain-agent`, `firm-agent`, `augmented-agent`). The WASM tier builds two of them:
the four-interface `plain-agent` and its `model-access`-augmented sibling (`firm`/`firm-agent` are
declared but not built for WASM).
A *world* is simply the exact set of powers a component is allowed to hold. The `plain-agent`
world holds `locale` + `rng` + `market`; the `augmented-agent` world is **the same base plus
one added import**, `model-access`. Both export one function, `step() -> bool` (returns "still
alive"). The augmentation is literally one line of difference — which is the W1 reframe made
concrete: the LLM is one added capability, nothing more.

Each capability is a **`resource`**: an opaque, host-owned handle a guest can use only through
its methods, never construct or forge. And two design choices make the "least authority" real:

- **Accessors are load-bearing.** Each interface exposes a `get-*` accessor (`get-view`,
  `get-stream`, `get-handle`, `get-model`) and **the host mints *this* agent's scoped handle
  through it**. This is not a convenience: without an accessor, a guest that imports the
  interface has *no way to get a handle at all*, so the world would not even be instantiable.
  The accessor is the exact seam where the **host, not the guest, decides scope** — it hands
  back a view bound to *this* agent's cell, *this* agent's private random stream.
- **Attenuation is in the type.** The handle gives back the *minimum sliver*. Asking the
  locale for a census returns **counts, `(same, other)`, not the neighbouring agents
  themselves**; the market lets you post orders and see best quotes but **never the order book
  or anyone's private valuation**. Over-broad access is not something the host must remember to
  withhold — the *shape of the resource* withholds it by construction.

One small but telling detail: the random-stream resource is named `stream-handle`, not
`stream`, because `stream` is a **reserved keyword** in WIT (a WASI async built-in). That parse
error, caught the first time the real toolchain read the contract, is a reminder that these are
not paper abstractions — they are checked by machines. (The general capability/endowment idea is
inherited from [`../baseAgentForBeginners/`](../../baseAgentForBeginners/) S3; here it becomes a
concrete WIT contract.)

## How POLA is expressed in the WASM architecture  ✅ {#W4}
<!-- dial: S=Full — render per audience-profiles.md; do not add facts not in SKELETON W4 -->
<!-- canonical facts to project:
  1. **No ambient authority becomes a link-time property.** A component can import **only** the interfaces
  2. **The host mints and owns every capability.** Authority flows **down** from the host through the
  3. **The `model-access` seam is where POLA meets the LLM.** The augmentation is **one added import**.
  4. **Degrees of realization must stay distinct** (mirrors beginners S6.0): the **capability/mediation
-->

The Principle of Least Authority (POLA) says: give each part of a system exactly the powers it
needs to do its job, and no more. In most software this is an aspiration you enforce by
careful coding and hope nobody violates. In this tier it stops being a hope and becomes a
**structural property you cannot code your way around**. Four facts make that precise, and
they are the intellectual core of the whole handbook.

**1. "No ambient authority" becomes a link-time property.** A component may import *only* the
interfaces named in its world, and it **cannot even name** any authority it was not granted.
There is no global object to reach, no syscall to call, no host reference lying around. When
the world is bound — checked mechanically when the component loads — the guest's entire
reachable authority surface *is* its endowment, exactly. This is enforced by what the component
is allowed to link to, not by discipline and not by hoping the guest is polite. A jailbroken
LLM can write any code it likes inside the guest; the code still cannot name a power the world
did not include.

**2. The host mints and owns every capability.** Authority flows *downward*, from the host into
the guest, through the accessors of W3. The guest never constructs a capability, never holds
the world or the grid or the backend, and — because the Component-Model boundary shares no
memory — **cannot forge a handle**. There is no bit pattern the guest can fabricate that the
host will accept as a token it did not mint.

**3. The `model-access` seam is where POLA meets the LLM — and this is the crux.** The backend
that actually talks to the language model lives **only** behind a host-owned `model` resource;
it is not in the guest's world at all. What the guest holds is a **mediated `ask(prompt)`** and
nothing else — it *cannot reach the backend directly*. Two consequences follow. First, the
model's reply is **data, not authority**: a returned string is never itself permission to do
anything; the agent can *act* on it only through its *other* capabilities (move here, post a
bid). Second, the host **mediates every single `ask`** — revoke check, budget, caveats, then
backend, and it fails *closed* (the mediation logic of
[`augment/manager.py`](../../../augment/manager.py)). This is POLA-for-LLM: the same base
agent, plus exactly one adversarial capability, delivered *already mediated* rather than as a
raw wire to the model.

**4. Keep the degrees of realization distinct.** Honesty requires separating three claims that
are true to *different degrees*: the capability/mediation **logic** is implemented and tested in
Python (`augment/`); the **WASM boundary** that makes that mediation *unbypassable* is built and
validated (W9–W13); and the portable **policy-token engine** (Biscuit/Datalog) is design-only.
"The logic exists" is not the same statement as "the strongest boundary is fully proven." This
handbook always states each at its own status.

The diagram traces one `ask()` round-trip. Read it as: the guest asks; the host decides; the
reply comes back as inert data; the agent can only actuate through its other capabilities.

```mermaid
flowchart LR
  subgraph guest["Guest component (untrusted)"]
    step["step()"]
  end
  subgraph host["Host (trusted — the TCB)"]
    acc["accessors<br/>get-view / get-model / …"]
    mgr["mediation<br/>revoke → budget → caveats"]
    be[("LLM backend<br/>host closure — no path from guest")]
  end
  step -->|"get-model()"| acc
  acc -->|"mints a mediated handle"| step
  step -->|"ask(prompt)"| mgr
  mgr -->|"if allowed"| be
  be -->|"reply = DATA only"| mgr --> step
  step -.->|"actuate via move / bid<br/>(its OTHER capabilities)"| acc
  classDef g fill:#fee,stroke:#a55; classDef h fill:#eef,stroke:#557;
  class step g; class acc,mgr,be h;
```
