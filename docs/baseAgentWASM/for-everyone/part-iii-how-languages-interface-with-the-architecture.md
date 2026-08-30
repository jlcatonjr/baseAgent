# Part III — How languages interface with the architecture

## The language guests (C, Rust, Endo.js/SES; + Julia/Route-C)  ✅ {#W6}
<!-- dial: E=Light — render per audience-profiles.md; do not add facts not in SKELETON W6 -->
<!-- canonical facts to project:
  1. **All three canonical Route-W augmented-agent components are VALIDATED — C, Rust, and Endo.js/SES**
  2. **C** — endowment as **opaque handles**; the guest imports **only the four caps, no `wasi:*` at all**
  3. **Rust** — endowment as **owned fields** (`own`=move, `borrow`=`&mut`); POLA checked at compile time.
  4. **Endo.js/SES** — the **managed-ocap / confined** anchor: a JS guest that runs `lockdown()`/`harden()`
  5. **Julia / Route-C** — Julia is the numeric-hot-loop port (discipline + trust), **Route-C only, no
-->

Programmers write in different languages, and a natural worry is that each language would need its own kind of room. It does not. The sealed room and its keyhole slots work the same regardless of what language the worker was written in — the language just has to speak to the same contract. We have actually built and checked three different workers, each written in a different well-known language: one in C, one in Rust, and one in a JavaScript-based design. All three sit in the same kind of room, reach out only through the same four slots, and passed the same live tests — the AI slot stayed a mediated message-only slot, and none of them could reach the AI directly.

The three differ only in small, sensible ways. The C worker asks for the fewest openings of all — just the four tool slots and nothing else — which makes it the cleanest, tightest room we have. The Rust worker's language checks the "only use what you're handed" rule while the program is being built. The JavaScript worker adds an extra hardening step *inside* its own room, which we return to later. (A fourth language, Julia, is reserved for heavy number-crunching by a different, more trusting route and does not use a sealed-room worker of its own.)

```mermaid
graph TB
    C[C worker] --> R[The same sealed room<br/>+ four keyhole slots]
    Ru[Rust worker] --> R
    J[JavaScript worker] --> R
    R --> V[All three checked:<br/>same slots, AI kept outside]
```
