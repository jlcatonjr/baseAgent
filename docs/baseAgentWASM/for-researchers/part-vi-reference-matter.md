# Part VI — Reference matter

## Glossary  ✅ {#W16}
<!-- dial: S=Full — render per audience-profiles.md; do not add facts not in SKELETON W16 -->
<!-- canonical facts to project:

-->

Defined for a reader new to systems security and the Component Model. Terms build on each other;
read top to bottom the first time.

**Sandbox** — an enclosure that runs code while denying it everything by default; the code can
compute but cannot touch anything outside unless explicitly granted access.

**Ambient authority** — power available "just by being there" (a global, a syscall). Removing it
means code can do only what it was explicitly handed. The WASM world has none.

**Capability** — an unforgeable token that both names one narrow power and is the means of using
it; possession *is* permission, so there is no separate check to bypass.

**POLA (Principle of Least Authority)** — hold no more power than the job needs, with no ambient
authority. Here it is enforced structurally, not by convention.

**Endowment** — the specific set of capabilities a model grants an agent when it is created.

**Attenuation** — narrowing a capability to the minimum (a census returns *counts*, not the
neighbours themselves). Built into the resource's type.

**Mediation / revocation** — the host interposing on *every* use of a capability (`ask` → revoke
→ budget → caveats → backend, failing closed); revocation makes a live handle refuse.

**Core WASM** — a small typed virtual machine over linear memory: arithmetic and functions, no
I/O, no capabilities. A compilation target, not a language expressing the ocap model.

**WASI** — WebAssembly System Interface: standard host-import interfaces (files, clocks, sockets)
a guest *may* import. WASI *is* authority; granting it is a host decision.

**Component Model** — the layer above core modules that composes typed components across a
**shared-nothing** boundary; components cannot read each other's memory.

**WIT** — the interface language declaring a component's imports/exports as interfaces,
resources, and worlds. baseAgent's is `wit/baseagent-abm.wit`.

**Canonical ABI / `cabi_realloc`** — the low-level calling convention a compiled component
speaks (flattened arguments, a fixed allocation callback `cabi_realloc`, strings copied out of
linear memory) — not a plain function-call shape.

**world** — a WIT declaration of the exact set of imports a component may link to (plus its
exports). The two here are `plain-agent` and `augmented-agent`.

**interface / resource** — an interface is a named group of functions/types; a **resource** is an
opaque, host-owned, unforgeable handle usable only through its methods.

**`own` / `borrow`** — WIT handle modes: `own` = move (the receiver takes it), `borrow` = lend (a
temporary reference).

**accessor** — a `get-*` function through which the **host mints** this agent's scoped handle.
Without it, an imported interface yields no handle and the world is not instantiable.

**plain vs augmented agent** — plain holds only benign caps (locale/rng/market); augmented adds
`model-access`, the adversarial "ask the model," which pulls it into the confined tier.

**host / guest** — the host is the trusted code (the TCB) that mints capabilities and mediates;
the guest is the untrusted component running the agent's `step()`.

**model-access seam** — the one added import of the augmented world; the backend lives only
behind a host-owned `model` resource, reachable only via mediated `ask()`, and its reply is data,
not authority.

**SES / `lockdown` / `harden`** — Secure ECMAScript: `lockdown()` freezes a JavaScript realm's
shared built-ins; `harden()` deep-freezes an object into a tamper-proof capability handle.

**StarlingMonkey** — the JavaScript engine embedded when JS is compiled to a WASM component;
SES-in-wasm runs `lockdown()` inside it.

**Wizer pre-init** — the ahead-of-time instantiation step; imported functions may not be called
during it (hence lazy guest construction).

**componentize / `jco` / `wasm-tools`** — `jco componentize` turns JS into a WASM component; `jco
transpile` turns a component into a Node-runnable bundle; `wasm-tools validate` checks
world-binding.

**deny-probe** — a guest that *attempts* escapes (ambient authority, intrinsic mutation, backend
reach) to show the boundary **denies**. RB1 ran it in-component and it PASSED.

**blast radius** — the maximum reach of a compromised guest: its own linear memory.

**Route-C / Route-W** — Route-W is the WASM-component confinement path (the baseline); Route-C is
native binary + OS sandbox (unblocked only after the Rust and C Route-W baselines).

**Layer A / B / C** — A = SES in-realm; B = the WASM sandbox (+ wasmtime resource limits); C =
the OS sandbox (netns / fs confine / cgroup / NoNewPrivs), mandatory in production.

**fuel / `StoreLimits`** — wasmtime's CPU (fuel) and memory bounds; the resource confinement the
import surface does not provide.

**T6** — the permanent residual: exfiltration *through* the one sanctioned LLM endpoint; bounded,
never closed.

**host-as-TCB** — the permanent residual: the host is the trust root; mis-wiring it is a named
failure mode.

## Sources & further reading  ✅ {#W17}
<!-- dial: S=Light — render per audience-profiles.md; do not add facts not in SKELETON W17 -->
<!-- canonical facts to project:

-->

**Gist.** For the complete, precise treatment of everything summarized here — every canonical
fact with its mechanism, all six graphs, and honest ceilings on every claim — read
[the reference edition](../reference/). The primary evidence lives in the repository: the
contract [`wit/baseagent-abm.wit`](../../../wit/baseagent-abm.wit) and the
[`wasm/`](../../../wasm/) tree (`README.md`, `boundary-evidence.md`, the guests under
`ccpp/`, `rust/`, `endojs/`, and the benchmarks under `bench/`). The design reasoning is in
`Projects/CapabilityArchitecture/` (doc 04 on WASM-as-metalanguage, doc 05 on SES–WASM, doc 08
on the language ports); the freshest validation records — §F3 AFFIRMED and the RB1 deny-probe
PASS — are in
[`Projects/CapabilityArchitecture/development/G-validation-evidence.md`](../../../Projects/CapabilityArchitecture/development/G-validation-evidence.md)
and [`serve/deploy/denyprobe/`](../../../serve/deploy/denyprobe/); the two permanent residuals
are tracked in [`docs/residuals-register.md`](../../../docs/residuals-register.md). For the
non-WASM foundations (the agent model, endowment, the canonical models), see the companion
handbook [`../baseAgentForBeginners/`](../../baseAgentForBeginners/).
