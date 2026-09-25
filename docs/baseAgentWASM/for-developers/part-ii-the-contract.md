# Part II — The contract

## The WIT capability contract  ✅ {#W3}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W3 -->
<!-- canonical facts to project:
  1. `wit/baseagent-abm.wit` (`package baseagent:abm@0.1.0`) is the **language-neutral contract** every
  2. Each capability is a **`resource`** — an **unforgeable, host-owned handle** the guest can name only
  3. **Accessors are load-bearing (audit B4).** Each interface exposes a `get-*` accessor
  4. **Attenuation is in the type.** `census` returns `(same, other)` **counts, not neighbour objects**;
  5. **A real toolchain constraint shaped the contract:** `stream` is a **reserved WIT keyword** (WASI 0.3
-->

Everything in the WASM tier binds one file: [`../../../wit/baseagent-abm.wit`](../../../wit/baseagent-abm.wit)
(`package baseagent:abm@0.1.0`). It is the **language-neutral contract** every Route-W guest (Rust, C,
Endo.js) compiles against. Read it before you write anything.

**Five interfaces, three worlds (the WASM tier builds two).** The WIT declares `locale`, `rng`, `market`, `firm`, `model-access` and three worlds (`plain-agent`, `firm-agent`, `augmented-agent`); `firm`/`firm-agent` aren't built for WASM. The augmented world is the plain world **plus one import**:

```wit
world plain-agent {                    world augmented-agent {
    import locale;                         import locale;
    import rng;                            import rng;
    import market;                         import market;
    export step: func() -> bool;          import model-access;   // the one added import
}                                          export step: func() -> bool;
                                       }
```

That single added import — `model-access`, the adversarial "ask the model" capability — is the whole
augmentation, and it is what moves an agent into the confined tier. Both worlds export
`step: func() -> bool` (returns still-alive).

**Every capability is a `resource` — an unforgeable, host-owned handle** you can name only through its
methods; you can never construct or forge one:

| Interface | Resource | Methods (the attenuated surface) |
|---|---|---|
| `locale` | `view` | `here`, `census(tag) -> (same,other)`, `empty-cells`, `resource-at(cell) -> f64`, `move-to(cell)` |
| `rng` | `stream-handle` | `next() -> f64`, `int-below(n) -> u32` |
| `market` | `handle` | `post-bid`, `post-ask`, `best-bid`, `best-ask`, `my-fill` |
| `model-access` | `model` | `ask(prompt) -> result<string, ask-error>` |

**Accessors are load-bearing (audit fix B4).** Each interface exposes a `get-*` accessor —
`get-view`/`get-stream`/`get-handle`/`get-model` — and **the host mints THIS agent's scoped handle through
it**. This is not convenience: without an accessor or constructor, a guest that imports the interface has
**no way to obtain a handle**, so the world is *not instantiable*. The accessor is the seam where **the
host, not the guest, decides scope**.

**Attenuation is in the type.** `census(tag)` returns **counts `(same, other)`, never neighbour objects**;
`market` posts orders and reads best quotes but exposes **neither the order book nor others' private
values**. Over-broad authority is not something the host must remember to withhold — the resource's shape
withholds it.

**A toolchain constraint you will hit:** `stream` is a **reserved WIT keyword** (WASI 0.3 async built-in),
so naming a resource `stream` is a parse error in `wit-parser`/`wasm-tools`/`wit-bindgen`/`jco`. The rng
resource is therefore **`stream-handle`** — the fix that unblocked all three guests at once. (The general
capability/endowment concept is inherited from
[`../../baseAgentForBeginners/`](../../baseAgentForBeginners/) S3; W3 is its WIT realization.)

## How POLA is expressed in the WASM architecture  ✅ {#W4}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W4 -->
<!-- canonical facts to project:
  1. **No ambient authority becomes a link-time property.** A component can import **only** the interfaces
  2. **The host mints and owns every capability.** Authority flows **down** from the host through the
  3. **The `model-access` seam is where POLA meets the LLM.** The augmentation is **one added import**.
  4. **Degrees of realization must stay distinct** (mirrors beginners S6.0): the **capability/mediation
-->

POLA here is not a coding convention — it is a **link-time property** of the WIT world plus the sandbox.
Four facts make that precise.

**1. No ambient authority is a link-time property.** A component may import **only** the interfaces named
in its world and **cannot name** any authority it was not granted — no global, no syscall, no host
reference reachable from inside. When the world binds (checked by `wasm-tools validate`, W7), the guest's
*entire* reachable authority surface is exactly its endowment.

**2. The host mints and owns every capability.** Authority flows **down** from the host through the
accessors (W3). The guest never constructs a capability, never holds the world/grid/backend, and — across
the shared-nothing boundary — **cannot forge a handle**. There is no bit pattern a guest can fabricate
that the host accepts as a capability it did not mint.

**3. The `model-access` seam is where POLA meets the LLM.** The augmentation is one import, and its design
is the crux:

- The **backend lives ONLY behind the host-owned `model` resource** — not in the guest's world at all. The
  guest holds a **mediated `ask(prompt) -> result<string, ask-error>`** and **cannot reach the backend
  directly**.
- The reply is **data, not authority** (output-is-data, C-4). The agent acts on it only through its
  **other** capabilities (`move-to`, `post-bid`). A returned string is never itself permission.
- The host **mediates every `ask`**: revoke → budget → caveats → backend, fail-closed
  ([`../../../augment/manager.py`](../../../augment/manager.py) semantics).

This is **POLA-for-LLM**: the same base agent, plus one adversarial capability, delivered *already
mediated*.

**4. Keep degrees of realization distinct** (mirrors beginners S6.0): the **capability/mediation logic**
is implemented and tested in Python (`augment/`); the **WASM boundary** that makes it *unbypassable* is
built and validated (W9–W13); the **portable policy-token engine** (Biscuit/Datalog) is **⚙ design-only**.
"The logic exists" ≠ "the strongest boundary is fully proven."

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
