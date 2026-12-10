# Part II — The contract

## The WIT capability contract {#W3}
<!-- dial: R=Full -->

Everything in the WASM tier binds one file: [`wit/baseagent-abm.wit`](../../../wit/baseagent-abm.wit)
(`package baseagent:abm@0.1.0`). It is the **language-neutral contract** every Route-W guest — Rust, C,
Endo.js — compiles against, and it is the single place the agent's authority surface is declared.

**Five capability interfaces, three worlds — the WASM tier builds two of them.** The WIT declares
`locale`, `rng`, `market`, `firm`, and `model-access`, composed into three **worlds** (`plain-agent`,
`firm-agent`, `augmented-agent`). The `firm`/`firm-agent` pair (Axtell firm formation) is declared but
not built for the WASM tier; the two WASM-relevant worlds are the four-interface `plain-agent` and its
`model-access`-augmented sibling:

```wit
world plain-agent {                    world augmented-agent {
    import locale;                         import locale;
    import rng;                            import rng;
    import market;                         import market;
    export step: func() -> bool;          import model-access;   // the one added import
}                                          export step: func() -> bool;
                                       }
```

The augmented world is **the same base plus one import**. That single added import — `model-access`, the
adversarial "ask the model" capability — is the whole of the augmentation, and it is what moves an agent
from the cheap native tier into the confined WASM tier. Both worlds export `step: func() -> bool`
(returns still-alive).

**Every capability is a `resource` — an unforgeable, host-owned handle.** A guest can name a capability
only through the interface's methods; it can never construct or forge one:

| Interface | Resource | Methods (the attenuated surface) |
|---|---|---|
| `locale` | `view` | `here`, `census(tag) -> (same,other)`, `empty-cells`, `resource-at(cell) -> f64`, `move-to(cell)` |
| `rng` | `stream-handle` | `next() -> f64`, `int-below(n) -> u32` |
| `market` | `handle` | `post-bid`, `post-ask`, `best-bid`, `best-ask`, `my-fill` |
| `model-access` | `model` | `ask(prompt) -> result<string, ask-error>` |

**Accessors are load-bearing (audit fix B4).** Each interface exposes a `get-*` accessor —
`get-view` / `get-stream` / `get-handle` / `get-model` — and **the host mints THIS agent's scoped handle
through it**. This is not a convenience: without an accessor or constructor, a guest that imports the
interface has **no way to obtain a handle at all**, so the world is *not instantiable*. The accessor is
the exact seam where **the host, not the guest, decides scope** — it hands back a `view` bound to *this*
agent's cell, *this* agent's private RNG stream, and so on.

**Attenuation is in the type, by construction.** The contract hands back the minimum sliver of
authority:

- `census(tag)` returns **counts `(same, other)`, never neighbour objects** — the Schelling census
  pattern: neighbour *objects* never cross the boundary to the agent.
- `market` lets a trader **post orders and read best quotes**, but exposes **neither the order book nor
  other traders' private values** — the zero-intelligence-traders pattern.

So over-broad authority is not something the host must remember to withhold; the *shape of the resource*
withholds it.

**A real toolchain constraint shaped the contract.** `stream` is a **reserved WIT keyword** (a WASI 0.3
async built-in), so naming a resource `stream` is a parse error in `wit-parser` / `wasm-tools` /
`wit-bindgen` / `jco`. The rng resource is therefore **`stream-handle`** — a fix caught when the real
toolchain first parsed the WIT, and one that unblocked all three guests at once. (The general
capability / endowment concept is inherited from
[`../baseAgentForBeginners/`](../../baseAgentForBeginners/) S3; W3 states its WIT realization.)

## How POLA is expressed in the WASM architecture {#W4}
<!-- dial: R=Full -->

The Principle of Least Authority is not a coding convention in this tier — it is a **link-time property**
of the WIT world plus the sandbox. Four facts make that precise.

**1. No ambient authority becomes a link-time property.** A component may import **only** the interfaces
named in its world, and it **cannot name** any authority it was not granted. There is no global object,
no syscall, no host reference reachable from inside. When the world binds (checked by `wasm-tools
validate`, W7), the guest's *entire* reachable authority surface is exactly its endowment. "No ambient
authority" is thus enforced by *what the component is allowed to link to* — not by discipline, and not
by hoping the guest is polite. **But this is only *half* of POLA.** No-ambient-authority (which
interfaces are *nameable*) is the link-time half; the **least-authority / attenuation** half — the
*scoped* handle minted per-agent by `get-view` (fact 2 below, the "minimum sliver" of W3) — is a
**runtime host-minting** property, and it presupposes the runtime honours the link-time check (no
confused-deputy accessor returning a broader handle). **POLA is the conjunction: link-time *plus*
runtime-mediated, not link-time alone.**

**2. The host mints and owns every capability.** Authority flows **down** from the host through the
accessors (W3). The guest never constructs a capability, never holds the world / grid / backend, and —
across the shared-nothing Component-Model boundary — **cannot forge a handle**. There is no bit pattern
the guest can fabricate that the host will accept as a capability it did not mint.

**3. The `model-access` seam is where POLA meets the LLM.** The augmentation is one added import, and
its design is the crux of the whole architecture:

- The **backend lives ONLY behind the host-owned `model` resource**. It is not in the guest's world at
  all. The guest holds a **mediated `ask(prompt) -> result<string, ask-error>`** and **cannot reach the
  backend directly**.
- The model's reply is **data, not authority** (the "output-is-data" rule, C-4). The agent can *act* on
  it only through its **other** capabilities — `move-to`, `post-bid`, and so on. A returned string is
  never itself permission to do anything.
- The host **mediates every `ask`**: revoke → budget → caveats → backend, fail-closed (the
  `CapabilityManager` semantics of [`augment/manager.py`](../../../augment/manager.py)).

This is **POLA-for-LLM**: the same base agent, plus exactly one adversarial capability, pulled into the
confined tier — and the adversarial capability is delivered *already mediated*, never as a raw backend.

**4. Keep the degrees of realization distinct.** Mirroring the companion guide's S6.0, three things are
true to different degrees and must not be blurred:

- the **capability / mediation logic** is implemented and tested in Python (`augment/`);
- the **WASM boundary** that makes the mediation *unbypassable* is **built and validated** (W9–W13);
- the **portable policy-token engine** (Biscuit / Datalog) is **⚙ design-only**.

"The logic exists" is not the same claim as "the strongest boundary is fully proven." This handbook
states each at its own status.

```mermaid
flowchart LR
  subgraph guest["Guest component (untrusted)"]
    step["step()"]
  end
  subgraph host["Host (trusted / TCB)"]
    acc["accessors<br/>get-view/get-stream/<br/>get-handle/get-model"]
    mgr["CapabilityManager<br/>revoke → budget → caveats"]
    be[("LLM backend<br/>host closure — no WIT path")]
  end
  step -->|"get-model()"| acc
  acc -->|"mints mediated handle"| step
  step -->|"ask(prompt)"| mgr
  mgr -->|"if allowed"| be
  be -->|"reply = DATA only"| mgr --> step
  step -.->|"actuate via move/bid<br/>(other caps)"| acc
  classDef g fill:#fee,stroke:#a55; classDef h fill:#eef,stroke:#557;
  class step g; class acc,mgr,be h;
```
