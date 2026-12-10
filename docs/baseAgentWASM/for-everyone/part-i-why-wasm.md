# Part I — Why WASM

## The problem WASM solves for baseAgent  ✅ {#W1}
<!-- dial: E=Light — render per audience-profiles.md; do not add facts not in SKELETON W1 -->
<!-- canonical facts to project:
  1. baseAgent's stated hard problem is to **safely run untrusted, possibly LLM-driven agents** as a
  2. WASM is adopted as the **portable confinement substrate** for that problem: a **deny-by-default**
  3. WASM is chosen as the **portable primary** over OS-specific sandboxes (seccomp/Landlock, Seatbelt,
  4. **[inherits](../baseAgentForBeginners/)** the base-agent / endowment / plain-vs-augmented split
-->

baseAgent needs to run little programs — "agents" — that we did not write and cannot fully trust, especially when an AI helped write them. The hard question is simple to state: how do you let a stranger's code run on your computer without letting it roam free? The answer we chose is a **sealed room**. Each untrusted agent is placed inside a room with no doors and no windows of its own. On its own it can touch nothing outside — no files, no network, no other programs. It can only use a tool if we deliberately hand that tool in. Nothing is available "by default."

The technology that builds this room is called WASM. We picked it because the very same sealed room works the same way on any computer — a laptop, a server, someone else's cloud — so we build the protection once and it travels everywhere. The operating system can add a second, outer lock later, but the room itself is our main line of defense. And we only put an agent in the room when it needs the strong protection; plain, ordinary agents stay light and fast outside it.

```mermaid
graph LR
    A[Untrusted agent] --> B[Sealed room]
    B -->|"can touch nothing on its own"| C[The computer]
    D[We hand in tools<br/>only when we choose] --> B
```

## What WASM is, and is not, for us (metalanguage vs facilitator)  ✅ {#W2}
<!-- dial: E=Light — render per audience-profiles.md; do not add facts not in SKELETON W2 -->
<!-- canonical facts to project:
  1. Four distinct layers are kept separate: **core WASM** (a typed stack VM over linear memory; no I/O),
  2. The **"WASM is baseAgent's metalanguage" strong claim is rejected as stated** (doc 04 §3.1): core
  3. **Two surviving, accepted claims** (doc 04 §3.2–3.4): (a) **WIT is an *interface* metalanguage** — it
  4. Where WASM falls short of the full ocap model (doc 04 §2.5) is a **design boundary, not a defect**:
-->

It helps to be honest about what WASM is and is not. WASM is the builder of the sealed room — it is very good at holding a program inside and enforcing that the program can only reach out through the openings we allow. It is a **facilitator**: the thing that makes "least privilege" actually stick at run time, not just as a good intention.

What WASM is *not* is a full description of the security rules themselves. Think of it in layers, each with a plain job: the room itself (holds the worker), a standard set of doorways for reaching the outside world, a way to fit rooms together, and a small written **contract** that lists exactly which openings a given room has. That written contract is where the trust rules are actually named. So we are careful not to overclaim: WASM builds and guards the room, the contract names the openings, and the deeper decisions about who gets what — the judgment calls — live with us, the people running the host, not inside WASM. That division of labor is a deliberate design choice, not a shortcoming.

```mermaid
graph TB
    A[The room<br/>holds the worker] --> B[Standard doorways<br/>to the outside]
    B --> C[Fitting rooms together<br/>+ the written contract<br/>listing each opening]
```
