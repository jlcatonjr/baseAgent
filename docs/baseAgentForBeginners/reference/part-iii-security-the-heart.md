# Part III — Security (the heart)

## The tiers — the spine {#S6.0}

Everything so far — the endowment, the attenuated capabilities, the authority root — describes *how
authority is named*. This part describes *how strongly that naming is enforced*. The key idea:

> **The same WIT capability contract expresses every tier.** Whether a capability is a hardened SES
> closure, an owned Rust field, an opaque C handle, or a wasm resource across the ABI, it is the same
> `locale` / `rng` / `market` / `model-access` surface. What changes between tiers is only the
> *enforcement*.

So you **choose a tier by how much you trust the code, not by what the model needs.** Each tier adds a
**boundary**, confines **something specific**, and has an **honest ceiling**:

```mermaid
flowchart TB
  subgraph Cheap["cheaper ⟶ stronger"]
    N["S6.1 Plain native<br/>discipline / compiler"]
    S["S6.2 SES in-realm<br/>lockdown + harden"]
    W["S6.3 WASM component<br/>VM sandbox + WIT"]
    B["S6.4 Endo.js/SES in wasm<br/>both boundaries stacked"]
  end
  N -->|"~0"| S -->|"~1%"| W -->|"~12×"| B -->|"~176×"| B
  classDef t fill:#eef,stroke:#557;
  class N,S,W,B t;
```

**A distinction the rest of this part depends on — three things are realized to different degrees:**

1. **The logic tier is implemented & tested.** The capability model, complete mediation, and the caveat
   enforcement rules live as runnable, tested Python in [`augment/`](../../../augment/) (S6.5, S6.6).
2. **The runtime boundary that enforces it is built** — **SES in-realm** (S6.2, ✅) and the **WASM
   components** (S6.3, ✅ via "Route-W") — with one honest gap: the SES *deny-probe from inside wasm*
   is still pending (S6.4).
3. **The portable policy-token engine is design-only** — the Biscuit/Datalog token + termination proof
   (S6.5) is a documented direction with an explicit "do not build yet" guardrail.

Do not blur "the logic exists" with "the strongest boundary is fully proven." This edition keeps them
separate; so should the others.

## Plain native — discipline / compiler {#S6.1}

The cheapest tier: no runtime boundary at all. Authority is kept least by **language discipline** or
the **compiler**, and the code is assumed **trusted** (you wrote it).

- **Python** — POLA by convention + closure capture. **Honest ceiling: not a runtime boundary** — `gc`
  / `__closure__` / module globals can reach past an endowment. This is why Python is the *reference
  and oracle*, not the security anchor.
- **C** — endowment as **opaque handles**; maximal speed. Raw handles are **forgeable**, so the ceiling
  is backstopped by OS/compiler confinement ("Route-C").
- **Rust** — endowment as **owned fields**: `own` = move, `borrow` = `&mut`. POLA becomes a
  **compile-time** property — the borrow checker refuses a program that reaches un-owned authority.
- **Julia** — discipline + trust; the numeric-hot-loop port (Route-C only, no native wasm component).

**Security it promotes:** cheap least-authority for *trusted* agents; on Rust, a genuine compile-time
guarantee. **Ceiling:** none of these confine *hostile* code at run time (except insofar as Route-C's
OS layer backstops C).

## SES in-realm — Endo.js `lockdown()` + `harden()` {#S6.2}

The first *real runtime boundary*, and it needs no virtual machine. In JavaScript:

- **`lockdown()`** freezes the realm's shared intrinsics (so one piece of code cannot poison
  `Object.prototype` and reach into another).
- **`harden(obj)`** transitively freezes a capability object, turning it into a **tamper-proof ocap
  handle** whose captured private state no reflection can reach
  ([`ports/endojs/core/harden.mjs`](../../../ports/endojs/core/harden.mjs)).

Together they make a capability **unforgeable and untamperable *within a single JS realm*** — the
strongest POLA of any port. And it is **nearly free**: measured cost **~1%** per step (S7), because
frozen objects run at plain-object speed under V8.

**Security it promotes:** a genuine object-capability boundary for JS you author, at almost no cost.
**Ceiling:** it confines JavaScript in one realm — not native code, and not a hostile *host*
environment; the shared realm is still shared. That is what the next tier adds.

## The WASM sandbox + Component Model + WIT {#S6.3}

This is the tier most people mean by "sandbox," and it is two mechanisms, not one.

**(A) The WASM virtual machine — runtime isolation.** A wasm module runs with its own linear memory and
**deny-by-default** access to the host: no syscalls, no filesystem, no network, no host memory —
nothing unless the host explicitly provides an import. It **contains even memory-unsafe or hostile
guest code**: a buggy C guest can corrupt its *own* linear memory but cannot reach out of the box
(blast radius = the guest's own memory).

**(B) The Component Model + WIT — capability *typing* on top.** The sandbox alone gives "no ambient
authority"; WIT says *which* authority. The guest imports **exactly** the capabilities the world
declares and **cannot even name** one it was not granted, so "no ambient authority" becomes a
**link-time property**. The host **mints** each scoped handle through an accessor (`get-view`,
`get-model`, …); the guest cannot fabricate one.

```mermaid
flowchart LR
  subgraph Host["trusted host"]
    G["grid / market / RNG"]
    Bk["model backend (LLM)"]
  end
  subgraph VM["WASM sandbox (deny-by-default)"]
    Guest["guest agent<br/>imports ONLY: locale, rng, market, model-access"]
  end
  Host -->|mints scoped handles| Guest
  Guest -.cannot name / reach.-> Bk
```

**Security it promotes:** OS-grade isolation of *untrusted or native* guest code, plus typed least
authority. **Ceiling:** the boundary crossing costs — measured **~12×** vs in-realm (S7); it is the
Component-Model tax (handle acquire/borrow/drop + the `ask` round-trip) paid per agent per tick. Because
a thin actuator step is *all* boundary, **C ≈ Rust** at this tier.

## Endo.js/SES *inside* wasm — both boundaries stacked {#S6.4}

Endo.js **compiles to a wasm component** that itself runs `lockdown()`/`harden()` **inside** the
sandbox — so you get **VM isolation *and* in-realm hardening at once** (belt and suspenders): the wasm
boundary isolates the component from the host, and SES stops code *within* the guest from tampering with
its own capabilities.

**Status — read precisely (now a fuller ✅):** §F3 is **affirmed via operator runs** — `lockdown()`
*runs* inside StarlingMonkey and the SES-in-wasm component **validates and runs live**. The in-wasm
**deny-probe** — the test that confirms the SES boundary actually *denies* from inside wasm — is now
**shown in-component (PASS, 2026-08-30):** all three escapes (ambient-authority, frozen-intrinsic,
backend-reach) were **DENIED from inside the component**, not merely under node/V8. So the VM isolation
is proven *and* the in-wasm SES hardening's deny-side is independently shown — **WELL-FORMED evidence,
not total-containment proof** (T6 / host-TCB stay ⛔).
[`development/G-validation-evidence.md`](../../../Projects/CapabilityArchitecture/development/G-validation-evidence.md);
verdict [`serve/deploy/denyprobe/denyprobe-verdict.json`](../../../serve/deploy/denyprobe/denyprobe-verdict.json).

**Security it promotes:** the maximal stack — a hostile guest *and* hostile in-guest code both
contained, with the deny-side now shown in-component. **Ceiling:** the highest cost (**~176×**, S7 — a
whole hardened JS engine per step inside the VM); and this is well-formed evidence, not total-containment
proof (T6 + host-TCB permanent).

## The policy / caveat layer {#S6.5}

*(✅ enforcement logic implemented & tested · ⚙ portable token engine design-only — keep these apart.)*

The tiers above answer "can the agent reach un-granted authority?" This layer answers a finer question:
"the agent holds a capability — but under **what conditions**, and for **how long**?" Authority is
narrowed by **caveats**: small typed predicates carried as **data** alongside a capability (the
**macaroon / Biscuit** lineage), which the Capability-Manager evaluates on every call.

**Built ✅ (tested in-session) — the caveat *enforcement* logic** in
[`augment/caveat.py`](../../../augment/caveat.py) + [`augment/manager.py`](../../../augment/manager.py):

- A `Caveat` is `(op, args)`; a `CaveatSet` is an **immutable conjunction** over a **pinned, finite
  vocabulary** — deliberately the *decidable* fragment.
- **Attenuation is monotonic:** `attenuate(*more)` returns a strictly larger set (⇒ strictly narrower
  authority); there is no operation that *removes* a caveat, so delegation can only narrow.
- **Evaluation is fail-closed / unknown-op-reject:** every caveat must pass; an op outside the
  vocabulary denies. Covered by `tests/test_caveat.py` (10) + `tests/test_augment_edge.py` (8).

**Not built ⚙ (design-only) — the portable token engine.** The **Biscuit/Datalog** token format and the
**G2 termination proof** are a documented *direction* (docs 06/07/13), which carry an explicit "hard
stop before building a policy language/engine." That guardrail is scoped to *that engine* — **not** to
the enforcement logic above, which ships. Present the token engine as a direction; present the
enforcement as real. The direction is now captured in a formal **design dossier**
([`docs/specs/policy-engine-dossier.md`](../../specs/policy-engine-dossier.md)) paired with an **UNSIGNED,
operator-confirmed sanction request** ([`docs/specs/policy-engine-sanction-request.md`](../../specs/policy-engine-sanction-request.md)):
the hard stop was **honored** — the design is written down and the build gated, and **no engine code was
written.**

**Security it promotes:** attenuation and revocation of *delegated* authority (least authority over
time, not just at grant). **Ceiling:** the pinned vocabulary is intentionally limited; the portable,
cross-language token engine is not yet built.

## The model-access seam — confining the LLM {#S6.6}

This is where "secure LLM agent" becomes concrete. The augmentation capability `model-access` is the
*only* adversarial capability, and it is confined by construction:

1. **The LLM backend lives host-side**, behind a **host-owned `model` resource**. The guest holds only
   a **mediated `ask(prompt) -> result<string>`** handle and **cannot reach the backend at all** — it
   cannot even name it (S6.3's link-time property).
2. **The model's reply is data, not authority (constitutional rule C-4).** The agent **actuates** a
   reply only through its *other* capabilities (move / bid / …). An LLM that returns `"delete
   everything"` has said a *string*; it holds no capability to delete anything.
3. **The host mediates every `ask`** — revocation, budget, and the caveat checks of S6.5.

```mermaid
flowchart LR
  Guest["augmented agent<br/>holds: model handle + locale/market"]
  Guest -->|"ask(prompt)"| CM["CapabilityManager<br/>(sole importer of the backend)"]
  CM -->|"verify-before-trust:<br/>caveats · budget · revocation"| Bk["LLM backend<br/>(ModelBackend Protocol)"]
  CM -->|"reply = DATA (a string)"| Guest
  Guest -->|"actuates via OTHER caps only"| World["move / bid / …"]
```

The runnable enforcement site is the **`CapabilityManager`**
([`augment/manager.py`](../../../augment/manager.py), the Track-C logic tier): the **sole importer** of
the model backend (a `ModelBackend` Protocol — a real LLM is pluggable here), with **complete
mediation** — every `ask()` routes through `_ask()` (verify-before-trust). Validated by
`tests/test_augment.py` (7). Only augmented agents pay this cost; a plain agent never holds a
`ModelAccess`.

**Security it promotes:** an untrusted LLM can *influence* an agent but cannot *reach* anything its
endowment doesn't already grant, and every request is mediated. **Ceiling:** the host policy is the
trust root (it must be correct), and the *strongest runtime boundary* around all this (SES-in-wasm) now
has its in-wasm deny-probe shown in-component (PASS, 2026-08-30; S6.4) — well-formed evidence, not
total-containment proof.

**Sources for Part III.** `ports/README.md`; docs 03, 04, 05, 08; `ports/endojs/core/harden.mjs`;
`wasm/`; `wasm/bench/README.md`; `augment/caveat.py`, `augment/manager.py`;
`tests/test_caveat.py`, `test_augment_edge.py`, `test_augment.py`;
`development/G-validation-evidence.md`; `wit/baseagent-abm.wit`; doc 01 §4.
