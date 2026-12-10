# Part II — The contract

## The WIT capability contract  ✅ {#W3}
<!-- dial: E=Light — render per audience-profiles.md; do not add facts not in SKELETON W3 -->
<!-- canonical facts to project:
  1. `wit/baseagent-abm.wit` (`package baseagent:abm@0.1.0`) is the **language-neutral contract** every
  2. Each capability is a **`resource`** — an **unforgeable, host-owned handle** the guest can name only
  3. **Accessors are load-bearing (audit B4).** Each interface exposes a `get-*` accessor
  4. **Attenuation is in the type.** `census` returns `(same, other)` **counts, not neighbour objects**;
  5. **A real toolchain constraint shaped the contract:** `stream` is a **reserved WIT keyword** (WASI 0.3
-->

Every sealed room is built to the same short, written **contract**. The contract simply lists the openings a room can have — think of them as labelled keyhole slots in the wall. In our case there are four: one for seeing the local surroundings, one for a source of randomness, one for taking part in a simple market, and one special slot for talking to an AI. Two standard room designs use this contract: a plain worker gets the first three slots, and an "augmented" worker gets those same three plus the one AI slot. That is the only difference between them — one extra slot.

Each tool handed through a slot is a **single-use pass, not a master key**. The worker can use the exact tool it was given but cannot copy it, cannot forge a new one, and cannot use it to reach anything the tool was not built to touch. The tools are also deliberately narrow: the "surroundings" tool, for example, tells the worker only *how many* neighbours are nearby, never who they are or what they hold; the market tool lets it post an offer and see the best price, never peek at everyone else's private books. Each slot hands back the smallest useful sliver of information, on purpose.

## How POLA is expressed in the WASM architecture  ✅ {#W4}
<!-- dial: E=Light — render per audience-profiles.md; do not add facts not in SKELETON W4 -->
<!-- canonical facts to project:
  1. **No ambient authority becomes a link-time property.** A component can import **only** the interfaces
  2. **The host mints and owns every capability.** Authority flows **down** from the host through the
  3. **The `model-access` seam is where POLA meets the LLM.** The augmentation is **one added import**.
  4. **Degrees of realization must stay distinct** (mirrors beginners S6.0): the **capability/mediation
-->

The whole security idea has a plain name: **least privilege** — give the worker only what it needs, nothing more. In the sealed room this is not a rule we ask the worker to obey; it is simply the shape of the room. The worker can only ever use tools that were physically handed in through a labelled slot. There is no master key lying around, no back door, no way to "reach out" — because the room was built with no reach at all except through those slots. We, running the host outside the room, decide what to hand in and keep every original tool in our own hands.

The AI slot is the interesting one. When we augment a worker with AI, all we do is add that one extra slot. Through it the worker can pass out a question and hear back an answer — but the answer is only **words** (data), like a spoken message passed through the slot. Hearing an answer gives the worker no new powers. If it wants to *act* on what the AI said, it can only do so using the other, ordinary tools it already holds. That is the point where AI meets least privilege, and it stays firmly on the safe side of the wall. (One honest note: the logic that mediates that AI slot is already built and tested, and the sealed-room boundary that makes it unbypassable is built and validated too — while one further, portable rules-engine remains a design on paper.)

```mermaid
graph LR
    H[Host — holds all the tools] -->|hands in a narrow tool| S1[Slot: surroundings]
    H -->|hands in a narrow tool| S2[Slot: randomness]
    H -->|hands in a narrow tool| S3[Slot: market]
    H -->|hands in a message tool| S4[Slot: ask the AI]
    S1 --> W[Worker in the sealed room]
    S2 --> W
    S3 --> W
    S4 --> W
    W -.->|"question out, words back — no key"| AI[AI, kept outside]
```
