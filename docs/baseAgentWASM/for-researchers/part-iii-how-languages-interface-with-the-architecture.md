# Part III — How languages interface with the architecture

## The binding model (how a guest speaks the contract)  ✅ {#W5}
<!-- dial: S=Light — render per audience-profiles.md; do not add facts not in SKELETON W5 -->
<!-- canonical facts to project:
  1. A guest **binds `world augmented-agent`** (or `plain-agent`) from the WIT and, in `step()`, acquires
  2. A compiled component does **not** speak a plain-JS import ABI — it speaks the **Canonical ABI**:
  3. **Two componentize-js binding rules the Endo.js guest surfaced (both fixed):** (a) **versioned import
-->

**Gist.** A guest "speaks" the contract by *binding* the `augmented-agent` world and, inside
its `step()`, asking each accessor for its handle before calling the handle's methods — it
never fabricates a handle, because the host mints them. The one detail worth knowing at this
depth is that a compiled component does not talk in ordinary function calls; it talks through a
fixed low-level calling convention (the **Canonical ABI**: flattened arguments, a specific way
to allocate memory, strings copied out of the guest's memory). That is *why* validation later
needs two levels (W7): a host that can satisfy a hand-written stub cannot automatically satisfy
a real compiled component. Two concrete toolchain rules the JavaScript guest surfaced — import
specifiers must carry the package version, and the guest must be built lazily on first `step()`
rather than at load time — are exactly the fixes that turned the SES-in-wasm result from a
(mistaken) "refuted" into "affirmed" (W10). Full mechanism, with the 2-line repros, is in
[the reference edition](../reference/part-iii-how-languages-interface-with-the-architecture.md#W5).

## The language guests (C, Rust, Endo.js/SES; + Julia/Route-C)  ✅ {#W6}
<!-- dial: S=Core — render per audience-profiles.md; do not add facts not in SKELETON W6 -->
<!-- canonical facts to project:
  1. **All three canonical Route-W augmented-agent components are VALIDATED — C, Rust, and Endo.js/SES**
  2. **C** — endowment as **opaque handles**; the guest imports **only the four caps, no `wasi:*` at all**
  3. **Rust** — endowment as **owned fields** (`own`=move, `borrow`=`&mut`); POLA checked at compile time.
  4. **Endo.js/SES** — the **managed-ocap / confined** anchor: a JS guest that runs `lockdown()`/`harden()`
  5. **Julia / Route-C** — Julia is the numeric-hot-loop port (discipline + trust), **Route-C only, no
-->

The contract is language-neutral, and this is not a theoretical claim: **three real guests in
three very different languages — C, Rust, and Endo.js/SES (JavaScript) — are all validated.**
Each compiles to a component that binds the world and passes a live check (`step()` returns a
bool; the four capabilities are called; `ask()` is mediated; the backend is unreachable). For
a modeler the interesting part is *how differently each language realizes "least authority,"
and what that costs in what the guest can reach*:

- **C** realizes each endowment as an **opaque handle** and imports **only the four
  capabilities — no WASI at all** (no files, no clocks, no network). This gives the **cleanest
  possible boundary**: egress is closed by the import surface itself, because the component
  literally cannot name a way out. C is the reference case for a clean claim.
- **Rust** realizes endowments as **owned fields**, using the language's move/borrow rules so
  that POLA is checked by the compiler — a program that reaches un-owned authority *fails to
  compile*. But Rust's standard library pulls in some WASI imports (filesystem, io, clocks), so
  its egress story is not intrinsic to the component; it depends on host policy (W11).
- **Endo.js/SES** is a **JavaScript** guest that runs `lockdown()`/`harden()` — a hardening
  step explained in W10 — *inside* the component. It is the anchor of the strongest layered
  tier, but its import surface even includes a **network interface**, so its egress is the most
  host-contingent of the three (W11).

A fourth language, **Julia**, is the numeric-hot-loop port; it currently runs only on the
native "Route-C" path (native binary + OS sandbox), with no WASM component of its own. Route-C
is now *unblocked as a future option* — but deliberately *earned* only after the Rust and C
WASM baselines were green, not before. The takeaway: the same contract admits many languages,
and the choice among them trades raw speed against how clean the boundary claim is. Full
per-guest detail lives in
[the reference edition](../reference/part-iii-how-languages-interface-with-the-architecture.md#W6).

## The two-level validation model  ✅ {#W7}
<!-- dial: S=Light — render per audience-profiles.md; do not add facts not in SKELETON W7 -->
<!-- canonical facts to project:
  1. `node`/V8 runs **core** wasm modules only and has **no Component-Model support**, so a
  2. **Level 1 — plain-import node gate (in-session, no `.wasm` needed).** For a guest whose imports are
  3. **Level 2 — Canonical-ABI component conformance (the real Rust/C/Endo path).** The operator builds
  4. **`node` validates runtime *behaviour*, never world-binding and never a raw `.component.wasm`.** Read
-->

**Gist.** Node.js runs only *core* WASM and has no Component-Model support, so validation
naturally splits in two. **Level 1** runs in-session with no compiled artifact: a plain
JavaScript stand-in guest is checked for correct confinement *behaviour* against the real host
— this validates the host-and-harness logic and runs today. **Level 2** takes a truly compiled
component and does the real thing: a tool called `wasm-tools` checks that it satisfies the
world (this, *not* Node, is what proves world-binding), then it is transpiled and driven
through the same harness for runtime behaviour. The one sentence to keep: **Node validates
runtime *behaviour*, never world-binding; the guest's actual *isolation* is the sandbox's job,
which the harness trusts rather than tests.** The full pipeline is in
[the reference edition](../reference/part-iii-how-languages-interface-with-the-architecture.md#W7).

## The host and the conformance harness  ✅ {#W8}
<!-- dial: S=Light — render per audience-profiles.md; do not add facts not in SKELETON W8 -->
<!-- canonical facts to project:
  1. `wasm/host/host.mjs` is the **one, main-owned JS host**: it provides **all four imports**
  2. `wasm/harness/conformance.mjs` runs **liveness + mediation + a structural confinement check**: it
  3. `wasm/harness/mock-guest.mjs` + `run.mjs` are JS stand-ins so the **host + harness validate in-session
  4. **Honest ceiling:** the import-surface BFS is **host-wiring hygiene** — it holds even in plain node
-->

**Gist.** There is one host, owned by the trusted main program. It provides all four
capability imports, mediates `model-access` (revoke → budget → caveats → backend), and keeps
the LLM backend **only in a closure the guest has no path to**. A harness then *proves* rather
than *asserts* confinement: it walks the object graph reachable from the guest's imports and
checks the backend is genuinely absent. The **honest ceiling** matters most here — this
graph-walk is *host-wiring hygiene*. It holds even in plain Node with no sandbox at all, so it
is evidence that the host is wired correctly, **not** evidence that a sandbox is enforcing
anything. The sandbox's real enforcement is the subject of W9 and W12–W13. Full detail:
[the reference edition](../reference/part-iii-how-languages-interface-with-the-architecture.md#W8).
