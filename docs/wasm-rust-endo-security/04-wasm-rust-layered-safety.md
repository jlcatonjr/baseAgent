# Rust Compiled to WASM: Compile-Time Least Authority Meets an OS-Grade Sandbox

> Fourth in the security series (after `01-wasm-sandboxing-and-server-security.md`,
> `02-wasm-security-benefits.md`, and `03-wasm-endojs-ses-layered-safety.md`). It is
> the Rust counterpart to the Endo.js report: when a Rust agent is compiled to a
> WebAssembly component, how does that augment safety, and where does it stop?
> The analysis is grounded in the `baseAgent` repository
> (`/home/jamescaton/githubrepositories/baseAgent/`), which builds and researches
> this stack alongside the Endo.js one. baseAgent's own docs are treated as
> evidence to weigh, not as authority.

## The one-sentence difference from the Endo.js case

Endo.js closes WASM's intra-guest gap by **stacking a second runtime layer**
(SES `lockdown()`/`harden()`) *inside* the sandbox, at ~176× cost and with an
unresolved question about whether that layer even holds inside the component's JS
engine. **Rust closes the same gap at compile time, for free** — the ownership
and borrow system makes "an agent acts only on what it was handed" a property the
compiler checks, so no in-guest runtime confinement is needed. baseAgent calls
Rust the **"dual-axis maximum": the one target where POLA fidelity and low-level
performance coincide, because Rust's ownership model maps directly onto the WIT
capability model** ([`ports/rust/README.md`](/home/jamescaton/githubrepositories/baseAgent/ports/rust/README.md), citing its doc 08 §4.1).

## Recalling the gap this addresses

Report #1 established WASM's central limit: the sandbox isolates the **host from
the guest** but does not make the code *inside* the guest memory- or
authority-safe — a C module compiled to WASM keeps its buffer overflows, only now
without native hardening. Two languages answer this very differently:

- **Endo.js / SES** — a *runtime* object-capability boundary bolted on inside the
  guest (report #3).
- **Rust** — the guarantee is *in the compiled artifact itself*: safe Rust has no
  buffer overflows, no use-after-free, no reflection escape hatch, and no
  ambient globals to reach. The intra-guest gap is largely gone before the module
  is ever sandboxed.

baseAgent's tier ladder places them accordingly
([`part-iii-security-the-heart.md`](/home/jamescaton/githubrepositories/baseAgent/docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md), §S6):

| Tier | Boundary | Measured cost / agent-step |
|---|---|---|
| plain native — **Rust** (`own`=move, `borrow`=`&mut`) | **POLA checked by the compiler** | ~0 |
| WASM component (C / **Rust** / Endo.js) | OS-grade VM | ~12× |
| SES-in-wasm (Endo.js) | both stacked | ~176× |

Rust appears in the *plain native* row as "POLA checked by the compiler" — the
only native language whose row is not "discipline" or "forgeable" — and again in
the WASM row. It never needs the ~176× stacked tier, because it has no untrusted
*in-guest runtime* to confine.

## What the two layers are, for Rust

### The Rust layer — compile-time object capabilities

baseAgent maps the WIT capability vocabulary directly onto Rust's type system
([`ports/rust/src/capability.rs`](/home/jamescaton/githubrepositories/baseAgent/ports/rust/src/capability.rs)):

| WIT | Rust | POLA meaning |
|---|---|---|
| `own<T>` | move / by-value `T` | authority is *held*; granting it is a visible transfer |
| `borrow<T>` | `&T` / `&mut T` | authority is *lent* for a bounded scope, then returns |
| resource | struct with private fields | the handle, never the underlying world object |
| no ambient auth | no globals; owned fields only | unreachable **by construction**, checked by the compiler |

Concretely: an agent's endowment *is its owned fields*. There is no `model`
back-reference and no global, so "an agent cannot name anything outside its own
fields" is enforced by the compiler, not asked for by convention. Granting is a
`move` (authority flows strictly down and is no longer aliased); world-mutating
use goes through `&mut`, so the borrow checker serializes it. This is the exact
leak baseAgent flags for the Python and C anchors — "discipline + trust, not a
runtime boundary" — closed statically: in safe Rust "there is no
`gc.get_referents`, no `__closure__`, no module-globals escape hatch."

### The WASM layer — the same OS-grade boundary as any component

The Route-W Rust guest binds `world augmented-agent` and compiles (operator-side)
to a component ([`wasm/rust/src/lib.rs`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/src/lib.rs), [`wasm/rust/BUILD.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/BUILD.md)). The guest
`Component` struct **holds no fields at all** — "an augmented agent's endowment is
the world's imports, not any captured state — the strongest possible statement of
'authority = imports, nothing ambient'." `cargo component` generates a `bindings`
module containing exactly `locale`, `rng`, `market`, `model_access` and nothing
else, so the guest "cannot even *name*" the backend, the grid, or another
trader's private value.

baseAgent is emphatic that these are **two distinct guarantees that must not be
conflated** ([`wasm/rust/lib.rs`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/src/lib.rs) header, [`wasm/rust/BUILD.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/BUILD.md) §0):

| Axis | Guarantee | Proven by |
|---|---|---|
| Ownership | compile-time POLA (guest can't *name* un-imported authority) | **source review** + a clean `cargo component build` |
| WASM sandbox | run-time isolation (backend unreachable; `ask` mediated) | **the conformance harness** on the operator's `.wasm` |

"A green build proves the world binds; only the harness proves the binary cannot
escape. Do not let a passing build stand in for confinement."

## The benefits, explicitly

**B1 — The intra-guest gap is closed by the compiler, at zero runtime cost.** The
weakness report #1 identified — WASM does not make guest code memory-safe — is
mostly *moot* for safe Rust, because Rust prevents (not merely mitigates) the
memory-corruption classes that plague C-to-WASM. There is no need for ASLR, stack
canaries, or guard pages inside linear memory when the language forbids the bugs
that would exploit their absence. This is the "dual-axis maximum": strong
intra-guest safety *and* near-native performance.

**B2 — Security model = language model.** Ownership *is* the capability model:
`own`→move, `borrow`→`&mut`, resource→private-field struct, no-ambient-authority→
no-globals. There is no impedance mismatch between "what keeps it safe" and "how
you write it," so POLA is the path of least resistance rather than an overlay.
This is why baseAgent anchors its capability architecture on Rust.

**B3 — Endowment = imports; the backend is unnameable.** The guest struct holds no
state and the generated bindings expose only the four granted capabilities, so
the confinement claim is structural: no line of code — honest or hostile — can
reference authority it was not linked to.

**B4 — The full WASM/Component boundary still applies.** On top of the compile-time
guarantees, the guest gets deny-by-default VM isolation (no syscalls/FS/network/
host memory unless imported; blast radius = its own linear memory) and WIT
link-time least authority (host mints each scoped handle; guest imports exactly
what was declared).

**B5 — A mediated, non-authoritative LLM seam.** `model_access::get_model()`
returns a handle whose `ask()` is mediated host-side; the backend is not nameable
in the world; the reply is treated as untrusted **data, not authority** (the
constitutional "content is data" principle — a `"delete everything"` reply is a
string with no delete capability behind it); and the actuator is fail-closed (a
refused `ask` → the agent stays put) ([`wasm/rust/lib.rs`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/src/lib.rs)).

**B6 — No second runtime layer, so no ~176× tax and no "does the layer hold
inside the engine?" question.** Unlike SES-in-wasm, Rust needs nothing running
*inside* the component to enforce intra-guest safety, so it avoids both the
stacked cost (~12× vs ~176×) and the unresolved StarlingMonkey/§F3 question that
hangs over the Endo.js stack. The guarantee is baked into the artifact at
compile time.

**B7 — Dependency-free, offline, language-neutral contract.** The port is
std-only with zero external crates (trace JSON hand-rolled, no `serde`), so it
builds fully offline; and it binds the same WIT world and emits the same trace
schema as every other guest, so one host, harness, and viewer serve it
unchanged.

## The boundaries, explicitly

**Bd1 — Compile-time POLA is proven by source review, NOT by the WASM boundary —
and vice versa.** This is baseAgent's most-repeated warning. A clean
`cargo component build` proves only the *link-time* half (the world binds; the
guest imports exactly four capabilities). It does **not** prove the compiled
binary cannot escape at run time — that is the sandbox's job, shown only by the
harness on a real `.wasm`. Reading the source cannot substitute for the runtime
proof, and a passing build must not be read as confinement.

**Bd2 — The guarantee collapses at any `unsafe` / FFI / raw-pointer boundary
(Route-C forgeability).** "The moment a capability is represented as (or reachable
through) a raw pointer across an FFI boundary — `unsafe`, `*mut T`, `transmute` —
a handle becomes **forgeable**, exactly as in the C anchor: nothing stops
fabricating a pointer to a `Market` you were never endowed with." The baseAgent
Rust guest uses **zero `unsafe`** (verified: `grep -c unsafe wasm/rust/src/` →
0), so it sits on the memory-safe Route-W side — but any future FFI/raw-pointer
path reopens Route-C forgeability and must be treated as untrusted. The safety is
a property of *staying in safe Rust*, not of "being Rust."

**Bd3 — Interior sharing is runtime-checked, not fully static.** The model-owned
world (grid / market / sugar field) is shared with per-agent handles via
`Rc<RefCell<_>>`, which moves the aliasing-XOR-mutation check from compile time to
run time (a wrong access *panics* rather than being rejected by the compiler). It
is still memory-safe and data-race-free, and the agent still only ever holds the
attenuated handle — but the "no aliasing" half of the guarantee is a runtime
invariant here. The fully-static form needs a pure component-model port with lent
`&mut` world access per activation, which is operator-OOB.

**Bd4 — The import surface does not close egress for the Rust component.** Per
`wasm-tools component wit` (not memory), the Rust component imports
`wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, and `wasi:clocks`
([`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md)). Its egress is closed in-session only
because the host wires inert/throwing WASI stubs; under a real runtime it is
closed or open per the operator's WASI grant — a **Layer-C policy decision, not a
property of the component.** (Rust's list has no network import, unlike Endo.js's
`wasi:http/outgoing-handler`; but only the C component, which imports *nothing*
beyond `locale/market/model-access`, is genuinely closed by its import surface.)
For a clean boundary claim, prefer the C guest; for Rust, state the WASI
contingency.

**Bd5 — The confinement evidence is host-wiring hygiene, and the sandbox is
trusted, not tested.** The harness BFS-searches the guest's import graph and
asserts the backend is absent — a property that "holds even in plain node with no
sandbox at all," so it shows the host was wired correctly, not that the VM
enforces isolation. `node` validates *behaviour*, never world-binding;
`wasm-tools validate` is the world-binding check; the VM (V8 in-session,
`wasmtime` in production) is *trusted* by the harness.

**Bd6 — Authority is confined; resources are not, except under a real runtime.**
Neither the compiler nor the node harness bounds CPU, wall-clock, or memory; a
runaway or memory-bomb guest is stopped only by the runtime (baseAgent
demonstrates `wasmtime` fuel + `StoreLimits`, [`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md)).

**Bd7 — Host-as-TCB and LLM-endpoint exfiltration (T6) are permanent.** Mediation
makes the model capability unbypassable, but a *granted* capability can still be
misused within its grant, and any bug in the host or runtime defeats the stack.
baseAgent states "T6 and host-as-TCB are permanent."

**Bd8 — Not built/run in-session; version-fragile toolchain.** In the authoring
sessions `cargo`/`rustc`/`cargo-component`/`wasm-tools`/`jco` were all
operator-OOB, so the Rust guest's "compiles / is confined" claims were
established by static review against a mock — not by executing a real `.wasm`
([`wasm/rust/README.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/README.md), [`wasm/rust/BUILD.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/BUILD.md)). The build is also
version-fragile: cargo-component, wit-bindgen, wasm-tools, and jco co-evolve and
**must be pinned as a set** — a mismatch is the usual cause of "accessor does not
bind" or "validate rejects the component." Reproduce against the pinned versions
in `BUILD.md`, and treat an accessor that fails to bind as a contract-exerciser
finding to report upstream, never a reason to fork the WIT.

**Bd9 — Side channels are out of scope.** As in the prior reports, neither Rust
nor WASM inherently prevents microarchitectural (Spectre-type) leakage across the
boundary.

## Rust-in-wasm vs. SES-in-wasm — when each is the right tool

The two stacks contain *different* things, and the distinction is the crux:

- **Rust-in-wasm** contains an untrusted *compiled binary* (via the WASM VM) whose
  *source you wrote and compiled yourself* (safety via ownership). It assumes you
  trust your own toolchain and compile ahead of time. There is no story for
  running attacker-supplied logic *dynamically inside* the guest.
- **SES-in-wasm** exists precisely for that missing case: untrusted code that runs
  *at runtime within* the guest realm (e.g. LLM-authored or third-party JS
  evaluated live), confined object-by-object by SES while WASM confines the whole
  engine.

So the choice is not "which is more secure" but "what are you containing":

- **Compiled agent, you own the source, performance matters, no dynamic untrusted
  code:** **Rust-in-wasm** — strongest safety-per-cost, compile-time POLA, ~12×,
  no §F3 caveat. This is baseAgent's reference spoke.
- **Dynamic untrusted in-guest code that must be confined even if one layer
  fails:** **SES-in-wasm** — pay the ~176× and accept the open §F3 question,
  because Rust's compile-time model cannot confine code it never compiled.

## A note on the audit

Unlike the Endo.js report — where the source contradicted itself on whether the
in-wasm SES boundary (§F3) is proven — the Rust material is **internally
consistent**: every document states the same honest ceiling (operator-OOB build,
static review only, two axes kept distinct, version-fragility). No `CONTRADICTED`
finding arose for the Rust guest. The single most important caveat to carry
forward is Bd1/Bd2: the compile-time guarantee is real but is a property of
*safe-Rust source you reviewed and a build you ran*, not something the WASM
boundary proves — and it ends at the first `unsafe`.

## Sources

### Primary (baseAgent — read this session; treated as evidence, not authority)

- [`ports/rust/README.md`](/home/jamescaton/githubrepositories/baseAgent/ports/rust/README.md) — the dual-axis anchor, WIT↔Rust map, honest ceilings
- [`ports/rust/src/capability.rs`](/home/jamescaton/githubrepositories/baseAgent/ports/rust/src/capability.rs) — endowment-as-ownership; Route-C and `RefCell` residuals
- [`wasm/rust/README.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/README.md), [`wasm/rust/BUILD.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/BUILD.md) — the Route-W component, two-axis proof model, pinned toolchain
- [`wasm/rust/src/lib.rs`](/home/jamescaton/githubrepositories/baseAgent/wasm/rust/src/lib.rs) — the guest binding (endowment = imports; fail-closed; reply-as-data)
- [`wasm/boundary-evidence.md`](/home/jamescaton/githubrepositories/baseAgent/wasm/boundary-evidence.md) — the import-surface egress table and the trusted-vs-tested distinction
- [`docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md`](/home/jamescaton/githubrepositories/baseAgent/docs/baseAgentForBeginners/for-developers/part-iii-security-the-heart.md) — the tier ladder and cost figures

### External (to verify against — not re-fetched this session)

- The Rust Programming Language — ownership & borrowing — <https://doc.rust-lang.org/book/ch04-00-understanding-ownership.html>
- Rust and WebAssembly — <https://rustwasm.github.io/docs/book/>
- `cargo-component` / `wit-bindgen` (Bytecode Alliance) — <https://github.com/bytecodealliance/cargo-component>
- WebAssembly Component Model + WIT — <https://github.com/WebAssembly/component-model>
- `jco` transpiler — <https://github.com/bytecodealliance/jco>
- Wasmtime resource limits (fuel, `StoreLimits`) — <https://docs.wasmtime.dev/>
- Object-capability model / POLA — background for the ocap claims

## Audit note

Self-audit applied before saving:

- **Benefits and boundaries are both enumerated explicitly**, and each benefit is
  paired with the boundary that limits it (e.g. B1 memory safety ↔ Bd2 `unsafe`/
  Route-C forgeability; B2 compile-time POLA ↔ Bd1 source-review-is-not-runtime-
  proof).
- **The sharpest correction is stated prominently** (Bd1/Bd2): Rust's guarantee
  is a property of *safe-Rust source you reviewed and a build you ran*, ending at
  the first `unsafe` — not something the WASM boundary confers, and not "Rust is
  safe" unconditionally.
- **The Rust-vs-Endo.js framing is by *what is contained*** (compiled binary you
  own vs. dynamic untrusted in-guest code), which is the accurate axis, rather
  than a misleading "which is more secure."
- **The audit result is reported honestly**: no internal contradiction was found
  for the Rust guest (contrast the Endo.js §F3 case), and the operator-OOB build
  status is stated rather than glossed.
- **A verified fact is labeled as verified** (`grep -c unsafe wasm/rust/src/` →
  0, run this session); every other claim is cited to a baseAgent file read this
  session, and external specs are listed as verify-against. This note should pass
  the repository's citation/claim audit before feeding any compiled deliverable.
