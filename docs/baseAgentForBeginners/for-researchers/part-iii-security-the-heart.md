# Part III — Security (the heart)

## The layers — the idea {#S6.0}

The same narrow channels (capabilities) that make a model's couplings explicit also make it *secure* —
but only as strongly as something *enforces* them. baseAgent offers a spectrum of enforcement, from a
gentleman's agreement to a hardware-grade sandbox. The organizing insight:

> The capability *contract* is the same everywhere; what changes between layers is **how hard it is to
> cheat**. You choose a layer by **how much you trust the agent's code** — not by what the model wants
> to do.

A distinction worth keeping straight (it recurs below): the **rules** (the capability model, the
mediation of an LLM, the caveat checks) are implemented and tested; the strongest **runtime boundaries**
are built with one honest gap noted at S6.4; and a *portable policy language* is still only a design.

## Plain native — an honour system {#S6.1}

The cheapest layer: nothing stops a determined agent from cheating; the code is simply *trusted* because
you wrote it. In some languages the compiler helps — in **Rust**, the ownership system makes reaching
un-granted authority a *compile error*. In Python it is discipline only (a reflective trick could cheat),
which is why Python is the framework's readable *reference*, not its security anchor. Use this layer for
the ordinary, modeler-authored agents that make up most models.

## SES in-realm — a tamper-proof handle, nearly free {#S6.2}

For agents written in JavaScript, a technique called **SES** ("hardened" JavaScript) freezes the
language's shared machinery and turns each capability into a **tamper-proof** object: code holding it can
*use* it but cannot pry it open or forge a new one. Remarkably, this real security boundary costs about
**1%** in speed (S7) — essentially free. It confines JavaScript you author; it does not, by itself,
contain compiled native code.

## The WASM sandbox — a sealed room {#S6.3}

The strongest routinely-used layer runs the agent inside a **WebAssembly virtual machine**: a sealed
room with no access to files, network, or the host's memory unless explicitly handed in. It contains
even **buggy or hostile** code — the damage cannot escape the room. On top of the VM, an interface layer
(WIT) ensures the agent can only *name* the exact capabilities it was granted. This is what you use for
**untrusted or externally-supplied** agent code. Its cost is real — about **12×** per agent-step (S7),
the price of the boundary crossing — which is why you buy it only when you need it.

## Both boundaries at once {#S6.4}

For the most sensitive case you can run hardened JavaScript *inside* the WASM sandbox — a sealed room
containing code that is also internally tamper-proof. This is built and runs; one confirmation (that the
inner hardening *denies* from inside the sandbox) is still pending, and it is the most expensive option.
Detail: [Reference S6.4](../reference/part-iii-security-the-heart.md#S6.4).

## Conditions and expiry on a grant {#S6.5}

Beyond "can the agent reach this channel at all," a finer control lets a grant carry **conditions** —
small rules attached to a capability as *data* and checked every time it is used, and which can only ever
be *narrowed* when passed along. The rule-checking machinery for this is built and tested; a *portable,
cross-language policy language* for expressing richer conditions is still a design proposal. Detail:
[Reference S6.5](../reference/part-iii-security-the-heart.md#S6.5).

## Confining an LLM agent {#S6.6}

This is the layer a researcher using LLM-driven agents most needs to understand. When an agent's
decisions come from a language model, the model is treated as **untrusted**, and it is boxed in three
ways:

1. The **model runs on the trusted side**, reachable by the agent only through a single "ask" channel;
   the agent cannot reach the model's machinery.
2. **The model's answer is treated as data, not a command.** If the model replies "move to cell (3,4)"
   or even "delete everything," that text has no power of its own — the agent can only *act* through its
   *other* granted channels (move, post an order). A model cannot do anything the agent wasn't already
   permitted to do.
3. **Every request is mediated** by a trusted checkpoint that checks it before trusting it (and can
   budget or revoke access).

```mermaid
flowchart LR
  A["LLM-driven agent"] -->|asks| CM["trusted checkpoint<br/>(mediates every request)"]
  CM --> LLM["the language model"]
  CM -->|answer = DATA| A
  A -->|acts only via granted channels| W["move / trade / …"]
```

So an untrusted model can *influence* an agent's choices but cannot *reach past* the agent's endowment.
This checkpoint and mediation are implemented and tested. Detail:
[Reference S6.6](../reference/part-iii-security-the-heart.md#S6.6).
