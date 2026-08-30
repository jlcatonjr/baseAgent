# Part VI — Reference matter

## Glossary  ✅ {#W16}
<!-- dial: E=Light — render per audience-profiles.md; do not add facts not in SKELETON W16 -->
<!-- canonical facts to project:

-->

A few plain-language terms used in this edition, each tied to the sealed-room picture:

- **WASM** — the technology that builds the sealed room: a safe enclosure for running code we don't fully trust, which works the same on any computer.
- **Sealed room (sandbox)** — the enclosure a worker sits in; it can touch nothing outside unless a tool is handed in.
- **Worker (guest)** — an untrusted little program placed inside the room.
- **Host** — us, on the outside, who build the room, hold every tool, and decide what to hand in.
- **Contract** — the short written list of which keyhole slots a room has.
- **Capability / tool** — a single-use pass handed through a slot; it works only for its one purpose and can't be copied or forged.
- **Slot (import)** — a labelled opening in the wall through which the host passes exactly one kind of tool.
- **Least privilege (POLA)** — the core idea: a worker gets only the exact tools it needs and can reach nothing else.
- **Plain vs. augmented worker** — plain workers get the ordinary tools; augmented ones get one extra slot for talking to an AI.
- **AI slot (model-access)** — the special opening through which the worker passes a question out and hears words back; the answer is only information, never a new power.
- **ENDO.js / SES** — an optional extra hardening: a smaller locked room built inside the sealed room. Valuable, but not required.
- **The AI leak / trusting the builders** — the two permanent limits: the AI message slot can still leak information, and the people who build the room must themselves be trusted.
