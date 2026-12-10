# Part IV — Security depth

## The WASM sandbox boundary  ✅ {#W9}
<!-- dial: E=Light — render per audience-profiles.md; do not add facts not in SKELETON W9 -->
<!-- canonical facts to project:
  1. The wasm VM **isolates the guest**: deny-by-default, no ambient host access unless imported; it
  2. The **Component Model + WIT add capability typing** on top: the guest imports **exactly** the
  3. **The sandbox is what enforces isolation; the harness only trusts it.** In-session that sandbox is
-->

The sealed room is what does the actual holding. Even if a worker inside is badly written, or outright hostile, and tries to punch through the wall or grab at things it was never handed, it simply cannot — the room denies everything by default, and the worst a broken worker can do is make a mess of its own room. We tested exactly this with a deliberately misbehaving worker: its attempts to fake a tool or reach past the wall got nowhere near the rest of the computer.

On top of that plain holding power, the contract adds the labelled slots (from the earlier parts), so a worker can name only the exact tools it was granted and nothing else. It is worth being precise about who does the guarding: the room's walls do the enforcing, and our tests trust those walls to do their job rather than re-proving physics each time. A worker in this kind of room also cannot pull the sneaky tricks that ordinary un-sandboxed code sometimes can — that inability is simply how the room runs the worker.

## SES / ENDO.js in the WASM architecture, and the "irreducibly necessary?" question  ✅ {#W10}
<!-- dial: E=Light — render per audience-profiles.md; do not add facts not in SKELETON W10 -->
<!-- canonical facts to project:
  1. **Two distinct SES tiers.** (a) **SES in-realm** — `lockdown()` freezes the realm's shared
  2. **§F3 AFFIRMED — SES-in-wasm works** (supersedes an earlier REFUTED note, which was wrong). The
  3. **RB1 — the in-wasm deny-probe PASSED (2026-08-30).** The deny-*side* is now shown **in-component**,
  4. **Is ENDO.js irreducibly necessary for security via POLA? — No (evidence-led, D4).** POLA in this
-->

There is one special hardening technology, called ENDO.js/SES, that makes a JavaScript worker extra tamper-proof from the inside — in effect, a smaller locked room built *inside* the sealed room. A common assumption is that this technology is *required* for the whole scheme to be safe. The honest finding is that it is **not required**. The core protection comes from the sealed room and its slots alone, and our plainest worker (the C one) already delivers that protection without any of this special JavaScript hardening. So ENDO.js/SES is a genuinely valuable **extra layer** — a belt on top of the suspenders — not the foundation everything rests on. There is one honest exception: when the worker itself is a JavaScript worker that pulls in *other people's* code, this extra hardening becomes the thing that stops one piece of that borrowed code from quietly tampering with another. So it is not required for the core protection, but it *is* the right tool for that particular situation. (One more caution, so we don't oversell the plain worker: the "C" worker is clean because *we* wrote it to ask for nothing extra — a hostile author could write a worker that asks for more, and then it is the outer operating-system lock, not the worker's good manners, that holds the line.)

That said, the extra layer really does work, and we recently confirmed it the hard way. We built the doubly-locked JavaScript worker into a real sealed-room component, put it in the room, and then, from *inside*, tried to break out — reaching for forbidden powers and trying to tamper with the room's fixtures. Every attempt was blocked. This closed a specific evidence gap we had been tracking. We are careful about the claim, though: it shows the design is well-formed and the break-out attempts we tried were stopped — it is not a blanket proof that nothing could ever get through, and it was run on one particular build machine, not our full production setup.

## The import surface, accurately (per-component egress)  ✅ {#W11}
<!-- dial: E=Light — render per audience-profiles.md; do not add facts not in SKELETON W11 -->
<!-- canonical facts to project:
  1. From `wasm-tools component wit` (not memory), the three components differ in what they import beyond
  2. **"The import surface closes egress" is true for the C component only.** For Rust and Endo.js the
  3. **Practical rule:** use the **C component for a clean boundary claim**; for Rust/Endo.js, state the
-->

Not every room is built with exactly the same set of openings, and it pays to be precise about this rather than wave it away. Our C worker's room has the tightest possible design: only the four tool slots, and no other opening at all — so that room, by its very shape, has no way to send anything out to the wider world. The Rust and JavaScript workers, because of the languages they are built with, come with a few extra doorways pre-installed, and the JavaScript one even includes a potential doorway to the network.

Those extra doorways are not left open. For the Rust and JavaScript rooms we, on the outside, keep the doorways plugged — either by fitting blank plates over them or by an operating-system-level policy. The honest way to describe it: the C room closes itself off on its own, while the other two are closed off *because we deliberately close them*. So when we make the strongest, simplest safety claim, we point to the C worker; for the others we always add the caveat that their tightness depends on us keeping those doorways plugged.

## Resource confinement vs authority confinement  ✅ {#W12}
<!-- dial: E=Light — render per audience-profiles.md; do not add facts not in SKELETON W12 -->
<!-- canonical facts to project:
  1. The import-surface / mediation controls confine **authority**, **not resources**: in the node
  2. **`wasmtime` demonstrates resource confinement:** `wasmtime` **48** enforces **fuel (CPU)** and
  3. **Layer C (OS sandbox) composes underneath** and is **4/4 on a real Linux VM**: netns egress-deny,
-->

There are two different things we mean by "keeping a worker in check." One is limiting *what it may touch* — the slots-and-tools story from the earlier parts. The other is limiting *how much it may consume* — its share of the computer's time and memory. The slots do nothing about the second kind: a worker that decides to run forever or gobble memory is not stopped by the contract alone. That job belongs to the machinery that actually runs the room.

The good news is that this machinery does the job. In our production setup, the room-runner puts a hard cap on how much computing time and memory a worker may use, and shuts down a runaway before it can starve everything else — the rest of the system keeps running. Beneath all of that, the operating system adds one more outer perimeter, and we have confirmed on a real Linux machine that these layers stack together as intended, room-inside-a-perimeter. Think of it as a **ladder of protections**, each rung adding another kind of safety on top of the one below.

```mermaid
graph BT
    L1["Good habits (weakest rung)"] --> L2["In-room hardening"]
    L2 --> L3["The sealed room + slots"]
    L3 --> L4["Double-locked JS room"]
    L4 --> L5["Operating-system outer perimeter<br/>+ time/memory caps (strongest)"]
```

## Runtime-boundary evidence and honest ceilings  ✅/⛔ {#W13}
<!-- dial: E=Light — render per audience-profiles.md; do not add facts not in SKELETON W13 -->
<!-- canonical facts to project:
  1. **What `jco`→`node` proves vs what it does not.** The harness proves two *separate* properties:
  2. **The real runtime boundary is now demonstrated** under **wasmtime 48** (W12.2): the property the node
  3. **SES deny-side shown in-component** (RB1, W10.3): the strongest stacked tier's boundary **denies**
  4. **Permanent residuals ⛔ — never closed.** **T6**: exfiltration *through* the one sanctioned LLM
-->

It is worth stepping back and saying plainly what we have shown and what we have not. Our everyday checks confirm two things: that the tools are wired up correctly, and that the AI slot behaves — it can be shut off, it obeys its budget, and a hostile worker still cannot reach the AI directly. Beyond those checks, we have now demonstrated the real room boundary using the genuine production room-runner, and shown the double-locked JavaScript room blocking break-out attempts from the inside. That is a strong body of evidence.

But two limits are **permanent**, and we will never call them "solved." First, the one allowed message slot to the AI can still leak information out through the words themselves. We limit it, screen it, and cap it, but a channel that is allowed to carry any message at all can never be made perfectly leak-proof. Second, we — the people who build and wire up the room — are ourselves part of what has to be trusted; if we wire it wrong, the protection suffers. So "a confined worker" means one that is walled off, kept from reading its neighbours, and denied the network except for that one screened slot. It does **not** mean "can never leak anything." Being honest about those two ceilings is part of the design.

```mermaid
graph LR
    A[Adversary] --> G[Worker in sealed room]
    G -->|blocked| C[The rest of the computer]
    G -->|"one screened slot"| M[AI message channel]
    M -.->|"can still leak — never fully closed"| OUT[Outside]
    H[We who build the room<br/>must be trusted] --> G
```
