# Rust + WASM vs. Endo.js + WASM: Which Is Safer, and What Neither Can Do

> Sixth note in the security series, building on
> `05-wasm-three-risks-framework.md`. It answers three direct questions — which
> stack is safer, what Rust cannot protect against, and what Endo.js cannot
> protect against — and draws the overlap and distinctions as Venn diagrams.
> Grounded in the `baseAgent` repository
> (`/home/jamescaton/githubrepositories/baseAgent/`); its docs are treated as
> evidence, not authority.

## The verdict: "safer" depends on what you are containing

There is no single winner, because the two stacks are strongest against
*different* risks (using the R-data / R-code / R-egress framework from note 05).
But the question does have a decidable answer once you fix the scenario:

- **Where both stacks apply — an agent whose source you wrote and compiled —
  Rust + WASM is the safer choice, and cheaper.** It *eliminates* the
  memory-corruption class at compile time rather than mitigating it, its guarantee
  does not depend on an unverified in-engine property (Endo.js carries the open
  **§F3** question), and it costs ~12× versus ~176×. On certainty, cost, and
  intra-guest data safety, Rust wins.

- **Where only one stack applies — running untrusted *code* live inside the
  guest — Endo.js + WASM is "safer" only because Rust cannot do the job at all.**
  Rust has no facility to run and confine foreign code; SES (`lockdown()` +
  `Compartment`) is the sole mechanism here. So Endo.js is not *more robust* than
  Rust; it is *necessary* where Rust is inapplicable.

**One-line answer:** Rust + WASM is safer wherever both can be used; Endo.js +
WASM is required (and therefore the safer available option) only when the threat
includes untrusted code executing inside the guest. Neither is "safer" in the
abstract — they cover overlapping-but-different ground, and they share a set of
blind spots that *neither* closes.

## What Rust + WASM cannot protect against

1. **Untrusted *code* run live in-guest.** By design there is no way to hand safe
   Rust attacker-authored source and confine it at runtime; you compile ahead of
   time and trust your source and toolchain. This is the one thing Endo.js does
   that Rust structurally cannot.
2. **Anything reached through `unsafe` / FFI / raw pointers.** The moment a
   capability is a `*mut T` across an FFI boundary, handles become *forgeable* and
   the memory-corruption class returns — baseAgent's "Route-C" ceiling
   ([`ports/rust/src/capability.rs`](/home/jamescaton/githubrepositories/baseAgent/ports/rust/src/capability.rs)). The guarantee is a property of
   *staying in safe Rust* (the guest uses zero `unsafe`, verified), not of "being
   Rust."
3. **Logic bugs and panics.** Safe Rust prevents memory corruption, not
   wrong-but-valid decisions, and a hostile input can still trigger a `panic!`
   (an availability/DoS event).
4. **The shared blind spots below** — which it holds in common with Endo.js.

Note the framing correction from note 05: Rust *can* protect against hostile
*data* (including web content) — very well, in fact. "Cannot protect against the
web" is a misconception; what it cannot do is run foreign *code*.

## What Endo.js + WASM cannot protect against

1. **Its own in-engine guarantee is unverified here (§F3).** Whether
   `lockdown()`/`harden()` actually hold *inside* the StarlingMonkey engine in the
   component is the load-bearing open question, and baseAgent's docs contradict
   each other on it (note 03 flags it `CONTRADICTED`). SES-in-wasm adds a trust
   dependency Rust does not have: the component's JS engine must correctly honor
   the freezing primitives.
2. **Its own cost as a DoS surface.** ~176× per step is not just expensive; it is
   an availability consideration in its own right.
3. **Non-JS code.** SES confines JavaScript in one realm; it does nothing for a
   native module linked into the same component.
4. **Logic / application bugs**, exactly as Rust cannot.
5. **The shared blind spots below.**

Note: prototype pollution *is* something Endo.js closes that Rust never had to
(JS-specific), so it appears as an Endo.js strength, not a gap.

## What NEITHER can protect against (the shared blind spots)

These sit outside both circles. No language choice closes them; they need the
*runtime*, the *host*, and *process*:

- **Egress misuse of a granted capability (T6).** Once you grant `wasi:http`,
  "data is not authority" stops a reply from *carrying* authority but not an agent
  from *using* a network channel it legitimately holds. Contained by mediation /
  an egress proxy, never eliminated.
- **Resource exhaustion / DoS (R-resource).** Only the runtime bounds CPU and
  memory — baseAgent demonstrates `wasmtime` fuel + `StoreLimits`
  ([`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md)).
- **Host-as-TCB / runtime bugs.** Both stacks trust the host and the WASM runtime;
  a bug there defeats everything. baseAgent calls host-as-TCB permanent.
- **Side channels.** Neither WASM nor SES inherently stops microarchitectural
  (Spectre-type) leakage.
- **Logic / application bugs and supply-chain risk** in the code you *chose* to
  run.

## Venn diagram 1 — what each protects against

![Venn diagram: protections of Rust+WASM vs Endo.js+WASM, with shared blind spots outside both circles](06-venn-protections.svg)

The overlap is substantial — most of WASM's value (host↔guest isolation,
link-time least authority, data-is-not-authority, memory-safety against hostile
data, mediated LLM access) is shared. The distinctions are narrow but decisive:
Rust's exclusive region is *certainty and cost* (no memory-corruption class, no
§F3 doubt, ~12×); Endo.js's exclusive region is *the one capability Rust lacks*
(confining untrusted live code, plus closing JS-specific data vectors). The field
*outside* both circles is the shared blind spots.

## Venn diagram 2 — what each cannot protect against

![Venn diagram: what Rust+WASM cannot protect against vs what Endo.js+WASM cannot, with the shared blind spots in the overlap](06-venn-cannot.svg)

This is the inverse view. Rust's exclusive *cannot* is "run untrusted live code"
and "survive `unsafe`/FFI"; Endo.js's exclusive *cannot* is "prove SES holds
in-engine (§F3)" and "avoid its ~176× cost." Their overlap — the things *neither*
stops — is exactly the shared-blind-spots field from diagram 1: egress misuse,
DoS, host-as-TCB, side channels, logic bugs, and supply chain.

## How to read the two diagrams together

- **The circles are mostly the same.** Both stacks deliver WASM's core isolation;
  the exclusive regions are small.
- **Rust's edge is certainty and cost; Endo.js's edge is a capability.** That is
  why "which is safer" is scenario-dependent: if you never need to run foreign
  code, Rust's smaller-but-more-certain guarantee at 1/15th the cost is the safer
  buy; if you must run foreign code, only Endo.js can, so its guarantee — §F3
  caveat and all — is the safer *available* option.
- **The shared blind spots dominate real deployments.** The largest security
  wins (bounding resources, controlling egress, hardening the host, patching the
  runtime) live *outside* the language choice entirely. Choosing Rust vs. Endo.js
  optimizes a genuine but bounded part of the picture.

## Sources

### Primary (baseAgent — read across this series; evidence, not authority)
- [`ports/rust/src/capability.rs`](/home/jamescaton/githubrepositories/baseAgent/ports/rust/src/capability.rs) — Route-C forgeability, `RefCell` residual
- [`wasm/endojs/deny-probe.mjs`](/home/jamescaton/githubrepositories/baseAgent/wasm/endojs/deny-probe.mjs), [`wasm/endojs/BUILD.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/endojs/BUILD.md) — the SES escapes and §F3
- [`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md) — egress table, resource limits, T6 / host-as-TCB permanence
- [`docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md`](/home/jamescaton/githubrepositories/baseAgent/docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md) — the ~12× / ~176× costs
- Companion notes: `03-wasm-endojs-ses-layered-safety.md`, `04-wasm-rust-layered-safety.md`, `05-wasm-three-risks-framework.md`

### External (to verify against — not re-fetched this session)
- Endo / SES — <https://github.com/endojs/endo>
- The Rust Book — ownership & borrowing — <https://doc.rust-lang.org/book/ch04-00-understanding-ownership.html>
- WebAssembly Component Model + WIT — <https://github.com/WebAssembly/component-model>
- Wasmtime resource limits — <https://docs.wasmtime.dev/>

## Audit note

Self-audit applied before saving:

- **The verdict is stated plainly, not hedged into non-answer**: Rust is safer
  where both apply; Endo.js is required (hence safer) only for untrusted live
  code. The scenario-dependence is explained, not used to dodge.
- **Both diagrams and the prose agree**: diagram 1's "outside both" field is
  literally diagram 2's overlap, and the text says so, so a reader cannot draw
  opposite conclusions from the two figures.
- **The §F3 item is labeled as unresolved in this repo**, not asserted as a
  settled Endo.js defect, and the ~176× / ~12× figures are attributed to
  baseAgent's measurements.
- **The note 05 correction is preserved**: Rust *can* handle hostile web *data*;
  its only code-related gap is running foreign *code*.
- SVG figures use an explicit white background so they remain legible under both
  light and dark rendering themes; no external source is presented as verified.
