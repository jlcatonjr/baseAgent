# Part VI — Reference matter

## Glossary {#W16}
<!-- dial: R=Full -->

**Core WASM** — a typed stack virtual machine over a linear memory; arithmetic + functions + memory, no
I/O, no capabilities. A compilation target, not a language expressing the ocap model.

**WASI** — WebAssembly System Interface: a standard set of host-import interfaces (filesystem, clocks,
sockets, …) a guest *may* import to reach the system. Authority, granted by the host.

**Component Model** — the layer above core modules that composes typed components across a
**shared-nothing** boundary via the Canonical ABI. Components cannot read each other's memory.

**WIT** — WebAssembly Interface Types: the IDL declaring a component's imports/exports as interfaces,
resources, and worlds. baseAgent's is `wit/baseagent-abm.wit`.

**Canonical ABI** — the lowering of component-level types to core wasm: flattened scalar params,
`cabi_realloc` allocation, linear-memory string lifting. A `wit-bindgen` core module speaks this, not a
plain-JS import shape.

**`cabi_realloc`** — the canonical allocation callback the host uses to pass strings/lists into a
guest's linear memory.

**world** — a WIT declaration of the exact set of imports a component may link to (+ its exports). `
plain-agent` and `augmented-agent` are the two here.

**interface / resource** — an interface is a named group of functions/types; a **resource** is an
opaque, host-owned, unforgeable handle a guest can use only through its methods.

**`own` / `borrow`** — WIT handle modes: `own` = move (the receiver takes it), `borrow` = lend (a
temporary reference). The move/lend discipline expressible in the interface.

**accessor** — a `get-*` function (get-view / get-stream / get-handle / get-model) through which the
**host mints** this agent's scoped handle. Without it, an imported interface yields no handle and the
world is not instantiable (audit B4).

**plain vs augmented agent** — plain imports only non-adversarial caps (locale/rng/market); augmented
adds `model-access` (the adversarial "ask the model"), which pulls it into the confined tier.

**host / guest** — the host is the trusted code (the TCB) that mints capabilities and mediates; the
guest is the (untrusted) component running the agent's `step()`.

**endowment / capability / POLA** — an endowment is the set of capabilities a model grants an agent at
construction; a capability is a scoped, attenuated, unforgeable handle to one sliver of authority; POLA
(Principle of Least Authority) is holding no more than that, with no ambient authority.

**ambient authority** — authority available without being explicitly granted (a global, a syscall). The
wasm world has none: the guest can name only its imports.

**attenuation** — narrowing a capability to the minimum (`census` returns counts, not neighbours). Here,
built into the resource's type.

**mediation / revocation** — the host interposing on every use of a capability (`ask` → revoke → budget
→ caveats → backend, fail-closed); revocation makes a live handle refuse.

**model-access seam** — the one added import of the augmented world; the backend lives only behind a
host-owned `model` resource, reachable only via mediated `ask()`; its reply is data, not authority.

**SES / `lockdown` / `harden`** — Secure ECMAScript: `lockdown()` freezes a realm's shared intrinsics;
`harden()` transitively freezes an object into a tamper-proof ocap handle.

**StarlingMonkey** — the SpiderMonkey-derived JS engine that componentize-js embeds; SES-in-wasm runs
`lockdown()` inside it.

**Wizer pre-init** — the ahead-of-time instantiation componentize-js performs; imported functions may
not be called during it (hence lazy guest construction).

**componentize / `jco` / `wasm-tools`** — `jco componentize` turns JS into a wasm component; `jco
transpile` turns a component into a node-runnable bundle; `wasm-tools validate` checks world-binding.

**deny-probe** — a guest that *attempts* escapes (ambient authority, intrinsic mutation, backend reach)
to show the boundary **denies**. RB1 ran it in-component and it PASSED.

**blast radius** — the maximum reach of a compromised guest: its own linear memory.

**Route-C / Route-W** — Route-W = the WASM-component confinement path (the baseline); Route-C = native
binary + OS sandbox (unblocked only after the Rust + C Route-W baselines).

**Layer A / B / C** — A = SES in-realm; B = the WASM sandbox (+ wasmtime resource limits); C = the OS
sandbox (netns / bwrap / cgroup / NoNewPrivs), mandatory in production.

**fuel / `StoreLimits`** — wasmtime's CPU (fuel) and memory (`StoreLimits`) bounds; the resource
confinement the import surface does not provide.

**T6** — the permanent residual: exfiltration *through* the one sanctioned LLM endpoint; bounded, never
closed.

**host-as-TCB** — the permanent residual: the host is the trust root; mis-wiring is a named failure mode.

## Sources & further reading {#W17}
<!-- dial: R=Full -->

**The contract and the tree.** [`wit/baseagent-abm.wit`](../../../wit/baseagent-abm.wit); the
[`wasm/`](../../../wasm/) tree — [`README.md`](../../../wasm/README.md),
[`boundary-evidence.md`](../../../wasm/boundary-evidence.md), `host/`, `harness/`, `ccpp/`, `rust/`,
`endojs/`, `bench/`, `scripts/`, `wasm-artifacts/`.

**The design spine** (`Projects/CapabilityArchitecture/`): **04** WASM metalanguage investigation
(W1–W2, W4, W9); **05** SES–WASM composition (W10); **08** language-port architecture (W3, W6); **10**
handle equivalence (W6); **12** XS / wasm-SES engine (W10); **16** wasm-baseline metaplan (W7, W15);
**03** architecture spec / threat model (W1, W12, W13).

**Evidence records.**
[`Projects/CapabilityArchitecture/development/G-validation-evidence.md`](../../../Projects/CapabilityArchitecture/development/G-validation-evidence.md)
(Route-W validation; §F3 AFFIRMED; **RB1 PASS**); [`serve/deploy/`](../../../serve/deploy/) —
`component-host/`, `wt-limits/`, `linux-e2e/`, `denyprobe/` (`denyprobe-verdict.json`); the residual
specs [`docs/specs/t6-bounding.spec.md`](../../../docs/specs/t6-bounding.spec.md),
[`docs/specs/host-tcb-hardening.spec.md`](../../../docs/specs/host-tcb-hardening.spec.md);
[`docs/residuals-register.md`](../../../docs/residuals-register.md) +
[`scripts/check_no_closed_residual.py`](../../../scripts/check_no_closed_residual.py).

**The companion handbook.** [`../baseAgentForBeginners/`](../../baseAgentForBeginners/) for the non-WASM
foundations (ABM, the base agent, endowment, the three canonical models, the general security-tier
story). This handbook is the authority for WASM-specific facts; the beginners guide's WASM sections (S5,
S6.3, S6.4, S7, S13–S15) are the compatible summary view.
