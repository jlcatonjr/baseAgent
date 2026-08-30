# Part III — Security (the heart)

## The tiers — the spine {#S6.0}

**One contract, several enforcement strengths.** The `locale`/`rng`/`market`/`model-access` surface is
identical across tiers; what changes is how hard the boundary is (and what it costs). **You pick a tier
by how much you trust the code, not by what the model needs.**

Keep three things separate (developers trip on this):

1. **Logic tier — ✅ built & tested** (Python `augment/`): the capability model, complete mediation, and
   caveat enforcement rules.
2. **Runtime boundary — ✅ built**: SES in-realm (S6.2) and the WASM components (S6.3), with the SES
   *in-wasm deny-probe* now ✅ shown in-component (PASS, 2026-08-30, S6.4).
3. **Portable policy-token engine — ⚙ design-only** (S6.5): don't code against it yet.

### Tier-choice guide

| If your agent code is… | Use | Boundary | Cost (per agent-step) | Build path |
|---|---|---|---|---|
| trusted, you wrote it, speed matters | **plain native** (Py/C/Rust) | discipline/compiler | ~0 | just run it |
| trusted JS, want tamper-proof caps | **SES in-realm** (Endo.js + `lockdown`) | in-realm ocap | **~1%** | `ports/endojs/` |
| **untrusted / native / third-party** guest | **WASM component** (C/Rust/Endo.js) | OS-grade VM | **~12×** | `wasm/scripts/build-*.sh` |
| untrusted guest *and* untrusted in-guest code | **SES-in-wasm** | both stacked | **~176×** | `wasm/endojs/` |
| driving an agent with an **LLM** | any confined tier **+ `model-access` mediation** | + complete mediation | + the tier | `augment/manager.py` |

Numbers are from S7 (measured). Rule of thumb: **in-realm confinement is nearly free; the wasm boundary
is the thing you pay ~12× for — buy it only when you need to contain code you don't trust.**

## Plain native — discipline / compiler {#S6.1}

No runtime boundary; code is trusted. **Python** = discipline (ceiling: not a boundary — `gc` pierces
it). **C** = opaque handles (forgeable → OS backstop, "Route-C"). **Rust** = owned fields, `own`=move /
`borrow`=`&mut` → **POLA checked by the compiler**. **Julia** = discipline (Route-C only). Use for the
agents you authored and trust.

## SES in-realm — Endo.js `lockdown()` + `harden()` {#S6.2}

The first real boundary, no VM. `lockdown()` freezes shared intrinsics; `harden(cap)` transitively
freezes a capability into a tamper-proof ocap handle
([`ports/endojs/core/harden.mjs`](../../../ports/endojs/core/harden.mjs)). Cost **~1%** — effectively
free. Reach for this to confine **JavaScript you author** without a wasm build. Ceiling: confines JS in
one realm, not native code.

## The WASM sandbox + Component Model + WIT {#S6.3}

Two mechanisms:

- **The wasm VM** — deny-by-default: no syscalls/FS/network/host memory unless imported; contains even
  memory-unsafe guests (blast radius = the guest's own linear memory).
- **Component Model + WIT** — the guest imports *exactly* the declared capabilities and **cannot name**
  any it wasn't granted; the host **mints** each scoped handle via an accessor (`get-view`,
  `get-model`). "No ambient authority" becomes a link-time fact.

Build a component: `wasm/scripts/build-rust.sh` / `build-ccpp.sh` / `build-endojs.sh` → `jco transpile`
→ run under the host in `wasm/demo/`. Cost **~12×** (the boundary tax; C ≈ Rust because a thin actuator
step is all boundary — S7). Use for **untrusted or native** guest code.

## Endo.js/SES *inside* wasm — both boundaries stacked {#S6.4}

Endo.js compiles to a wasm component that runs `lockdown()` *inside* the sandbox → VM isolation **and**
in-realm hardening. **Status:** §F3 affirmed via operator runs — `lockdown()` runs in StarlingMonkey and
the component validates/runs live; the **in-wasm deny-probe is now shown in-component — PASS,
2026-08-30** (all three escapes DENIED from inside the component; well-formed evidence, not
total-containment proof). Cost **~176×**. Use only when you must contain a hostile guest *and* hostile
in-guest code. Detail: [Reference S6.4](../reference/part-iii-security-the-heart.md#S6.4).

## The policy / caveat layer {#S6.5}

Attenuation/revocation as **caveats** — typed predicates carried as *data* with a capability, checked on
every call (macaroon/Biscuit lineage).

- **✅ Built & tested:** the enforcement logic in [`augment/caveat.py`](../../../augment/caveat.py) — a
  `Caveat` is `(op, args)`; a `CaveatSet` is an immutable conjunction over a **pinned finite vocabulary**;
  `attenuate()` is **monotonic**; `evaluate()` is **fail-closed / unknown-op-reject**. Tests:
  `test_caveat.py` (10), `test_augment_edge.py` (8). You can use this today.
- **⚙ Design-only:** the portable **Biscuit/Datalog** token engine + termination proof (docs 06/07/13,
  "hard stop"). Don't build against it — the design is captured in
  [`docs/specs/policy-engine-dossier.md`](../../specs/policy-engine-dossier.md) with an UNSIGNED sanction
  request; the hard stop was honored, so **no engine code exists.**

## The model-access seam — confining the LLM {#S6.6}

The `model` capability is the only adversarial one, and it's confined by construction:

- The **backend lives host-side**; the guest holds only `ask(prompt) -> result<string>` and **cannot
  reach the backend**.
- The **reply is data, not authority (C-4):** the agent actuates it only through its *other*
  capabilities. `"delete everything"` is just a string with no delete capability behind it.
- Every `ask` is **mediated**: the `CapabilityManager`
  ([`augment/manager.py`](../../../augment/manager.py)) is the **sole importer** of the backend (a
  pluggable `ModelBackend` Protocol) and routes every call through `_ask()` (verify-before-trust: caveat
  + budget + revocation). Tests: `test_augment.py` (7).

To wire a real LLM: implement `ModelBackend`, hand it to the `CapabilityManager`, endow the agent with
the minted `ModelAccess`. Only augmented agents pay this cost. Detail:
[Reference S6.6](../reference/part-iii-security-the-heart.md#S6.6).
