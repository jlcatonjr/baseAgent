# Three Risks, Three Answers: A Framework for Choosing WASM, Rust, and Endo.js

> Fifth and synthesizing note in the security series (after
> `01-wasm-sandboxing-and-server-security.md`, `02-wasm-security-benefits.md`,
> `03-wasm-endojs-ses-layered-safety.md`, and `04-wasm-rust-layered-safety.md`). The
> earlier notes compared the stacks pairwise; this one supplies the organizing
> lens that makes the comparison decidable. It is grounded in the `baseAgent`
> repository (`/home/jamescaton/githubrepositories/baseAgent/`), whose docs are
> treated as evidence to weigh, not as authority.

## The anchor: a corrected comparison

A natural but wrong intuition is that Endo.js + WASM is "for agents exposed to
malicious input from the web" and Rust + WASM is "for agents that stay offline."
That mapping fuses three independent risks into one and picks the language on the
wrong axis. The corrected statement this report develops:

> **Rust + WASM** = a compiled agent *you* authored — safe even against hostile
> *data* (including web content), at low cost — but it cannot run foreign *code*.
> **Endo.js + WASM (SES)** = the stack for running untrusted *code* live inside
> the guest, at high cost and with the §F3 caveat; its edge over Rust appears
> only when there is untrusted **code**, or a JS-specific data vector like
> prototype pollution — never merely because inputs come "from the web."

Both stacks navigate the web fine; both treat inputs as untrusted data safely.
The dividing line is whether something *executes code you did not compile.*

## The three risks

Separating these is the whole framework. Each is a different question, contained
by a different mechanism, and answered differently by each stack.

| | **R-data** | **R-code** | **R-egress** |
|---|---|---|---|
| **The question** | Can hostile *bytes* my code *processes* subvert it? | Can hostile *code* running *in my process* subvert it? | Can the agent *reach out* and act/exfiltrate? |
| **Trigger** | a scraped page, an API response, an LLM *reply* | a plugin, third-party JS, LLM-*generated code* you run | a granted network/filesystem handle |
| **Failure mode** | memory corruption; injection; treating data as authority | ambient-authority capture; prototype/​intrinsic tampering; capability theft | data exfiltration; unauthorized side effects |
| **Contained by** | language memory-safety + "data is not authority" | an in-process code sandbox (SES) — or not running it | the host's capability (WASI) grant + mediation |

A fourth concern, **R-resource** (a runaway or memory-bomb guest — an
availability/DoS risk), cuts across all three and is contained only by the
*runtime* (see "Cross-cutting" below), not by any language choice.

## How each stack answers each risk

### R-data — hostile bytes your code processes

**WASM alone (language-agnostic): partial.** WASM isolates the host from the
guest but does not make guest code memory-safe. A C module fed hostile input
still suffers buffer overflows *inside* its linear memory — contained from the
host, but its own logic and data can be corrupted, and without native hardening
(no ASLR/canaries/guard pages) that corruption can be *more* tractable than in a
hardened native binary (report #1). So WASM alone bounds the blast radius; it
does not stop the compromise.

**Rust + WASM: strongly mitigated — this is Rust's home turf.** Safe Rust (no
`unsafe`) *eliminates* the memory-corruption class hostile input exploits, and JS
prototype-pollution vectors do not exist in Rust at all. An agent parsing a
malicious web response is therefore a *good* fit for Rust, not a poor one.
baseAgent's guest is std-only, zero-dependency, zero `unsafe`
([`wasm/rust/`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/), verified `grep -c unsafe` → 0), which is what
keeps this guarantee intact. *Residuals:* a malformed input can still trigger a
`panic!` (an availability/DoS event → R-resource, not a memory breach), or drive
a wrong-but-valid decision (a logic bug); and a single `unsafe` block or
`unsafe`-using dependency reopens the whole class (Route-C forgeability, report
#4, Bd2).

**Endo.js + WASM: mitigated, with a JS-specific bonus.** JavaScript is already
memory-safe against hostile data, so for plain parsing it is no safer than Rust
and carries more surface. But JS has a *data-triggered* attack Rust lacks —
**prototype pollution** (a crafted `{"__proto__": …}` payload corrupting shared
prototypes via an unsafe merge). SES's `lockdown()` freezes the intrinsics and
closes that vector even when the trigger is data. So SES *does* help with hostile
input — but specifically because JS *has* the vector, not because "web input
needs SES." Rust never had it.

**Cross-cutting for R-data: "content is data" (the C-4 principle).** In both
stacks, an LLM reply of `"delete everything"` is inert: a string with no delete
capability behind it. baseAgent's guests actuate a model reply only through the
*other* capabilities they already hold and parse it as untrusted data
([`wasm/rust/src/lib.rs`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/src/lib.rs) does exactly this, fail-closed). This is
identical across Rust and Endo.js — it is *not* a discriminator.

### R-code — hostile code executing in your process

**WASM alone: contains a whole untrusted *module*, not sub-module objects.** This
is WASM's genuine strength at coarse granularity: a whole compiled binary from an
untrusted producer runs deny-by-default, unable to touch the host beyond its
imports. But within a single module WASM does not isolate objects or functions
from each other. "Untrusted code" at *module* granularity is WASM's job; at
*sub-module* granularity (objects inside one JS heap) it is not.

**Rust + WASM: not addressed — by design.** There is no facility to hand safe
Rust some attacker-authored *source* and run it confined in-process. You compile
ahead of time and trust your compiler and source. If the threat model includes
"execute code we did not write, live," Rust + WASM is simply not the tool.

**Endo.js + WASM: this is the entire point.** SES's `lockdown()` + `Compartment`
run untrusted JS *in the same realm* while denying it ambient globals
(`process`/`fetch` absent), frozen-intrinsic tampering, and any capability not
explicitly handed to it; WASM then wraps the hardened engine so a defeated SES
layer still cannot escape to the host (report #3). This is the only combination
here that safely runs live foreign code. *Its price:* ~176× per step, and the
unresolved **§F3** question — whether `lockdown()`/`harden()` actually hold
*inside* the StarlingMonkey engine in the component (baseAgent's own docs
contradict each other on whether this is proven; report #3 flags it
`CONTRADICTED`).

### R-egress — the agent reaching out to act or exfiltrate

**Orthogonal to the language; a host capability decision.** In the Component
Model a guest can call out only through imports the host grants, so egress is a
Layer-C WASI-policy choice, not a property of Rust vs. Endo
([`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md)).

- **WASM alone: the clean win when nothing is imported.** baseAgent's C component
  imports *nothing* beyond `locale/market/model-access`, so its egress is
  genuinely closed *by the import surface itself* — the strongest form.
- **Rust + WASM:** baseAgent's Rust component imports `wasi:filesystem/io/cli/
  clocks` (no network), so its egress is closed in-session only because the host
  wires inert WASI stubs — closed or open under a real runtime per the operator's
  grant. A Rust agent that *must* navigate the web is simply granted `wasi:http`.
- **Endo.js + WASM:** baseAgent's Endo component imports `wasi:http/outgoing-
  handler` (network) among others — but that is a build artifact, not a reason it
  is "the web stack." Same host-policy contingency applies.

The residual here is **permanent**: once you grant an egress capability, a
*granted* channel can still be misused within its grant. "Data is not authority"
stops a reply from *carrying* authority; it does not stop an agent from using a
network capability it legitimately holds. This is baseAgent's threat **T6
(LLM-endpoint exfiltration)**, contained — never eliminated — by mediation, an
egress proxy, and budgets/revocation.

## The stacks as profiles

### WASM baseline (any language)
- **R-data:** partial — bounds blast radius, does not prevent intra-guest
  compromise.
- **R-code:** contains a whole untrusted *module*; not sub-module objects.
- **R-egress:** strongest when the import surface grants nothing (the C guest).
- **Use it for:** coarse host-from-guest isolation of a compiled module, cheaply
  and portably.

### Rust + WASM
- **R-data:** strong — safe Rust eliminates memory corruption; no prototype
  vector. Residual: panics/DoS, logic bugs, and any `unsafe`/FFI.
- **R-code:** none — does not run foreign code.
- **R-egress:** host-granted; contain with mediation/proxy.
- **Cost:** ~12×; no §F3-style open question.
- **Use it for:** an agent *you* authored and compiled, including one that fetches
  and parses hostile web data. **Not** for running code you did not compile.

### Endo.js + WASM (SES-in-wasm)
- **R-data:** memory-safe like all JS, *plus* SES closes prototype-pollution/
  ambient data vectors specific to JS.
- **R-code:** the unique capability — confines live untrusted JS object-by-object.
- **R-egress:** host-granted; contain with mediation/proxy.
- **Cost:** ~176×; carries the unresolved §F3 caveat.
- **Use it for:** running untrusted *code* live inside the guest (plugins,
  third-party JS, LLM-generated code you execute) that must stay contained even if
  one layer fails.

## The web scenario, decided by the framework

| Scenario | Dominant risk | Right choice | Why |
|---|---|---|---|
| Agent fetches a web page and **parses** it | R-data | **Either; Rust excellent** | Safe Rust eliminates parser memory-corruption; SES adds nothing for plain data |
| Agent fetches JS/plugins and **executes** them | R-code | **Endo.js + SES** | Only SES confines live foreign code; Rust cannot run it |
| LLM returns `"delete everything"` (a string) | R-data | **Either (identical)** | "Data is not authority" — the reply acts only through held capabilities |
| LLM returns JS and the agent **`eval`s** it | R-code | **Endo.js + SES** | The reply is now executing code, not data |
| Agent must make outbound requests | R-egress | **Either + host policy** | Grant `wasi:http`, contain exfiltration (T6) via proxy/mediation — language-independent |

## Anti-patterns the framework rules out

- **"It touches the web, so use Endo.js."** Wrong axis. Web *data* is R-data;
  safe Rust handles it strongly. Endo's edge is R-code.
- **"It's offline, so Rust is safe by default."** Offline says nothing about
  R-data (a malicious file is still hostile bytes) or `unsafe`/FFI (which reopens
  memory corruption regardless of network).
- **"WASM sandboxes it, so the guest is safe."** WASM answers host-from-guest
  containment and (with a closed import surface) R-egress; it does **not** by
  itself answer R-data intra-guest or sub-module R-code.
- **"SES is airtight."** SES's in-component guarantee (§F3) is not settled in the
  source, it costs ~176×, and it does nothing for R-egress or R-resource.

## Cross-cutting risks no stack removes

- **R-resource (DoS):** neither the language nor SES bounds CPU/memory; only the
  *runtime* does — baseAgent demonstrates `wasmtime` fuel + `StoreLimits` killing
  a runaway guest ([`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md)).
- **Host-as-TCB:** every stack trusts the host and runtime; a bug there defeats
  all of it. baseAgent states host-as-TCB is permanent.
- **T6 egress exfiltration:** contained by mediation, never eliminated, whenever
  an egress capability is granted.
- **Side channels:** neither WASM nor SES inherently prevents microarchitectural
  (Spectre-type) leakage; that needs separate process-level isolation.

## Sources

### Primary (baseAgent — read across this series; evidence, not authority)
- [`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md) — import-surface egress table; trusted-vs-tested; wasmtime resource limits; T6/host-as-TCB permanence
- [`wasm/rust/src/lib.rs`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/src/lib.rs) — reply-as-data, fail-closed actuation (R-data / C-4)
- [`ports/rust/src/capability.rs`](/home/jamescaton/githubrepositories/baseAgent/ports/rust/src/capability.rs) — compile-time POLA and its residuals (`unsafe`/FFI, `RefCell`)
- [`wasm/endojs/deny-probe.mjs`](/home/jamescaton/githubrepositories/baseAgent/wasm/endojs/deny-probe.mjs), [`wasm/endojs/BUILD.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/endojs/BUILD.md) — SES escapes (R-code) and the §F3 open question
- [`docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md`](/home/jamescaton/githubrepositories/baseAgent/docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md) — the tier ladder and ~12× / ~176× costs
- Companion notes in this folder: `03-wasm-endojs-ses-layered-safety.md`, `04-wasm-rust-layered-safety.md`

### External (to verify against — not re-fetched this session)
- WebAssembly Component Model + WIT — <https://github.com/WebAssembly/component-model>
- Endo / SES (Hardened JS, Compartments) — <https://github.com/endojs/endo>
- The Rust Book — ownership & borrowing — <https://doc.rust-lang.org/book/ch04-00-understanding-ownership.html>
- Wasmtime resource limits (fuel, `StoreLimits`) — <https://docs.wasmtime.dev/>
- OWASP — prototype pollution — <https://owasp.org/www-community/attacks/Prototype_Pollution> *(verify title/URL)*

## Audit note

Self-audit applied before saving:

- **The report is anchored by the corrected comparison verbatim**, then developed
  through the three-risk lens rather than restating the pairwise reports.
- **The central correction is made explicit and defended** (R-data vs. R-code vs.
  R-egress), and an "Anti-patterns" section names the specific misreadings the
  framework rules out — including the "web ⇒ Endo" error that motivated it.
- **Each risk names its containment mechanism and each stack's residuals**; no
  stack is presented as complete, and the cross-cutting permanent risks
  (R-resource, host-as-TCB, T6, side channels) are stated separately so they are
  not mistaken for language-selectable.
- **Contested and OOB items are carried forward honestly**: the §F3 contradiction
  is labeled as unresolved, the ~176×/~12× figures as baseAgent's own
  measurements, and the one verified fact (`grep -c unsafe` → 0) as verified.
- No external source is presented as verified; the prototype-pollution reference
  is flagged for title/URL confirmation. This note should pass the repository's
  citation/claim audit before feeding any compiled deliverable.
