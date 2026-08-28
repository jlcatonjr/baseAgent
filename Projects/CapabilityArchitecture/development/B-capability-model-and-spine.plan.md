# B — Capability model & spine (DEVELOPMENT PLAN)

**Builds the language-neutral SPINE: the WIT capability contracts (unforgeable `resource` handles,
`own`/`borrow`, least-authority `world`s), the endowment mechanism that grants an agent its
capabilities, the Canonical-ABI binding, and the wit-bindgen/componentize toolchain wiring. This is
the SYNCHRONIZATION POINT of the whole program — B publishes a STABLE WIT + endowment contract
FIRST, and Tracks A, C, D, E all bind to it (metaplan `15` §4; doc `08` §2).**

- **Component:** Capability Architecture / `development/B-capability-model-and-spine.plan.md`
- **Realizes:** `04` (§3.2 WIT as interface metalanguage), `05` (§F5 Capability-Manager enforcement
  site), `08` (§2 invariant spine, §3 two routes)
- **Parent:** `15-development-metaplan.md` (Track B)
- **Date:** 2026-08-27
- **Status:** DEVELOPMENT PLAN (planning) — **NOT a build.** See the BUILD-GATE banner. Every step
  below is `pending`; nothing executes until the gate at step 0 clears.

---

> ## ⚠ BUILD-GATE BANNER (read first)
> This is a **planning document**. Writing it is design work; **no framework code, WIT file,
> binding, or toolchain artifact is produced by this plan.** The illustrative
> `wit/ask-the-model.wit` remains "on paper" (`04` §6.2.3) — NOT compiled, NOT run through
> wit-bindgen/jco/componentize. Two gates stand before Track B builds anything:
> 1. **Operator go.** The standing "no premature build of baseAgent" guardrail must be explicitly
>    lifted for Track B (per-track is fine — metaplan `15` BUILD-GATE §1).
> 2. **Track-A seam available.** B endows *agents*; it needs Track A's base `Agent` + a declared
>    **endowment hook** (the seam A exposes — see Dependencies). B may DRAFT/finalize the contract
>    against A's published interface, but the plumbing steps (5+) need A's seam landed.
> Until both hold, this file is a *ready-to-execute* artifact. Step 0 is the gate check and STOPS
> the track if either gate is open.

---

## 1. What Track B builds

The spine is the language-neutral boundary every port inherits POLA from (`08` §2). Track B
realizes five things, in dependency order:

1. **The WIT spine contract** — the committed (no longer "sketch") `world`s + `interface`s that name
   the capability surface: unforgeable `resource` handles, `own`/`borrow` passing (confused-deputy
   safe), least-authority worlds whose import closure IS the agent's total authority (`04` §3.2;
   `08` §2). Promotes the illustrative `wit/ask-the-model.wit` shape into a committed
   `baseagent:capability` package.
2. **The endowment mechanism** — the API by which the model *grants* an agent exactly its
   capabilities: constructs/hands the `resource` handle into the agent's `world` imports (Route W) or
   the attenuated native reference across the C ABI (Route C). This is the seam that meets Track A's
   base `Agent`: endowing = adding one imported `resource` to an agent's world, NOT switching
   languages or routes (`08` §1, §6; `01` §6).
3. **The Canonical-ABI binding** — pinning the shared lowering target (≈ the C ABI) the two routes
   meet at, so the spine is language-agnostic (`08` §2; `WasmCanonicalABI`).
4. **The toolchain wiring** — wit-bindgen / jco / componentize-py / componentize-js invocation for
   generating idiomatic bindings from the committed WIT, for both routes.
5. **The conformance test surface** — tests that turn the honest ceilings into obligations
   (unforgeability = Route-W-only; complete mediation must be verified per composition).

Track B does **NOT** build: the Capability-Manager policy/enforcement logic (Track C), the
caveat-policy attenuation layer (Track D, gated), or any reference implementation port (Track E). B
supplies the *contract and plumbing*; those tracks consume it.

## 2. EXPORTS — the contract A/C/D/E bind to (publish FIRST)

> **B is the synchronization point. These exports are published BEFORE the consuming tracks build,
> and are frozen/versioned once published; changes are announced via SendMessage before they land
> (metaplan `15` §4 coordination protocol).**

| Export | What it is | Consumed by |
|---|---|---|
| **`baseagent:capability` WIT package** | the committed spine: `resource` handles, `own`/`borrow`, the base + confined `world`s (the promoted, versioned form of `wit/ask-the-model.wit`) | **A** (world its agents export `step` into), **C** (the exporter side it implements to become the Capability-Manager), **E** (the single shared world both reference impls bind — the language-neutrality proof), **D** (the handle shape it attenuates) |
| **The endowment API contract** | signature/semantics of "grant agent X capability Y" — how a handle enters an agent's import closure; the seam onto A's base `Agent` | **A** (calls it to endow), **C** (mediates the granted handle), **D** (attenuates at grant time) |
| **The Canonical-ABI binding profile** | the pinned lowering both routes meet at | **C**, **E** (cross-language binding) |
| **The route matrix for the spine** | which capabilities are available on Route W vs Route C, with the unforgeability caveat attached | **E** (per-anchor port stories), **C** (confinement wiring) |

**Publication order:** the WIT world + endowment API contract (steps 1–4) ship as a **stable v0
contract EARLY** — before B's own plumbing (steps 5–8) is finished — so A/C/D/E can start binding
against a frozen interface while B completes the internals behind it. This is doc `08` §2's invariant
spine doing double duty as the coordination interface.

## 3. DEPENDENCIES — what B consumes

| Dependency | From | Needed for |
|---|---|---|
| Base `Agent` object (state + `step()`) | **Track A** (`01`) | the thing being endowed; the world's `export step` binds to it |
| **Endowment hook / seam** on the base `Agent` | **Track A** | where a granted capability handle attaches to an agent's import closure (`08` §1) — B and A must agree this seam's shape |
| Operator build-gate lift for Track B | **operator (Track G / metaplan)** | any code at all |
| Canonical-ABI + WIT semantics (verified) | docs `04`/`08`, `WasmComponentModelWIT`, `WasmCanonicalABI` | ground truth for the contract |

**A→B is a contract chain:** A publishes the base `Agent` + endowment-hook shape; B binds the spine
onto it and republishes the endowment API. If A's seam shape changes, B re-announces. B does not
proceed past step 5 (plumbing) until A's seam is landed; steps 1–4 (contract drafting) can proceed
against A's *published interface* in parallel.

## 4. The two routes (both covered)

Per `08` §3, every consumer reaches the spine by one of two routes; B's contract and plumbing must
serve both:

- **Route W — native WASM component.** Bind via wit-bindgen / jco / componentize-*. The `resource`
  handle is an opaque, runtime-managed index — **unforgeable by construction** (Layer B). This is the
  route that earns the spine's headline guarantee. Available for C/C++, C#, Go, JS, Python, Rust,
  MoonBit (`WasmComponentLanguageSupport`).
- **Route C — native + Canonical/C-ABI FFI.** Bind through the C ABI the Canonical ABI mirrors;
  confine outside-in with Layer C (OS sandbox). For trusted hot loops and languages lacking Route-W
  tooling (Julia). The handle is a raw integer/pointer in a flat address space.

**HONEST CEILING carried into the contract (doc `08` §5, §7):** *Unforgeability is a Route-W
property, not universal.* On Route C the underlying index is forgeable in a flat address space;
unforgeability there rests on **OS mediation + the Capability-Manager being the sole path**, not on
the runtime. Julia is Route-C-only → it never gets Layer-B unforgeability. The endowment API and the
route matrix (step 4) must state this per capability, not paper over it. Likewise **complete
mediation is required, not automatic** (`05` §F5; `08` §7) — a mis-wire drops the floor to zero, so
the conformance tests (step 9) include a per-composition verify-before-trust obligation.

## 5. Build steps (all `pending`; see the CSV for the executable rows)

**Step 0 — BUILD-GATE check (STOP-if-open).** Verify (a) operator has lifted the guardrail for Track
B and (b) Track A's base `Agent` + endowment-hook seam is published. If either is open, STOP and
report; do not proceed.

**Contract definition (the EARLY export — publish before plumbing):**
- **Step 1** — Promote `wit/ask-the-model.wit` into a committed `baseagent:capability` WIT package:
  fix the package namespace/version (drop "sketch"/0.0.1), pin the `resource`/`own`/`borrow` capability
  surface and the base + confined `world`s (`04` §3.2).
- **Step 2** — Define the **endowment API contract**: the "grant agent X capability Y" signature +
  semantics, and how a handle enters an agent's import closure — the seam onto Track A's base `Agent`
  endowment hook (`08` §1, §6; `01` §6). Cover both routes' grant shapes.
- **Step 3** — Pin the **Canonical-ABI binding profile** the two routes meet at (`08` §2).
- **Step 4** — Write the **route matrix** for the spine (per-capability Route-W vs Route-C
  availability) with the unforgeability caveat attached (`08` §5).
- **Step 4a — PUBLISH v0 contract (SendMessage A/C/D/E + main).** Freeze steps 1–4 as the stable v0
  spine contract; announce it as the synchronization point. A/C/D/E may now bind. This is the export
  gate — the whole program's coordination hinges here.

**Binding generation (route-specific plumbing):**
- **Step 5** — Wire the Route-W binding toolchain (wit-bindgen for C/Rust; jco for JS;
  componentize-py/js) against the committed WIT — generate bindings for the two reference anchors
  (Rust, JS/Endo) that Track E will prove against. (Needs A's seam landed.)
- **Step 6** — Wire the Route-C binding (native + Canonical/C-ABI FFI) for a native anchor (C or
  Julia), carrying the Layer-C-confinement-required note into the binding docs.

**Capability plumbing (endowment realized):**
- **Step 7** — Implement the endowment mechanism against Track A's base `Agent`: construct/attach a
  capability handle into an agent's import closure (Route W) and as an attenuated native reference
  (Route C) — endowing = adding one imported `resource`, not a port switch.
- **Step 8** — Wire the exporter-side seam so a capability `resource` is implemented by an *exporter*
  component (the site Track C will fill with Capability-Manager policy — `05` §F5). B provides the
  seam and a trivial pass-through exporter; C provides the policy.

**Tests (ceilings → obligations):**
- **Step 9** — Conformance tests: (a) least-authority — an agent's import closure names no
  capability it wasn't endowed with; (b) `own`/`borrow` confused-deputy behavior; (c) **Route-W
  unforgeability holds / Route-C forgeability is documented, not claimed away**; (d) a
  **complete-mediation verify-before-trust** check that a mis-wired composition is DETECTED (`08` §7).
- **Step 10** — Cross-route conformance: the *same* `baseagent:capability` world binds on both a
  Route-W anchor and a Route-C anchor (feeds Track E's language-neutrality proof).
- **Step 11** — Close-out: run `@adversarial` + `@conflict-auditor` over the remaining steps and the
  published contract; update `status-devB.md`; SendMessage `main`.

## 6. Success criteria (Track B)
- A committed, versioned `baseagent:capability` WIT contract + endowment API is **published early**
  and consumed by A/C/D/E without a contract break (metaplan `15` §6).
- An agent can be endowed with a capability by adding one imported `resource` to its world — same
  base `Agent`, no port switch (`08` §6).
- The same world binds on both routes; the language-neutrality claim is testable (feeds E).
- Every honest ceiling below is a test obligation or an explicitly-carried limit.

## 7. Honest ceilings (carried, not resolved)
- **Unforgeability is Route-W-only** (`08` §5, §7). Route-C rests on OS mediation + sole-path; Julia
  never gets Layer-B unforgeability. Stated per capability in the route matrix, not hidden.
- **Complete mediation is required, not automatic** (`05` §F5; `08` §7). B supplies the enforcement
  *site* (the exporter seam); a mis-wire yields "looks confined, enforces nothing." Verify per
  composition — a test obligation (step 9d), not a construction guarantee.
- **B is a SITE, not a policy metalanguage** (`04` §3.5; `05` §F5). Attenuation/revocation *policy* is
  Track C/D, in the exporter's own language. B names where policy applies; it does not express it.
- **The behavioral metalanguage is out of scope** (`04` §6.1.1). The `world`'s `export step` names a
  behavior surface; its BEHAVIOR is authored elsewhere, not by this track.
- **Gated & operator-OOB pieces.** The live sandbox blocks toolchain installs in-session (metaplan
  `15` §7); steps 5–6 (wit-bindgen/componentize wiring) may need an operator-OOB environment.
- **This is a plan, not a build.** No WIT is committed, no binding generated, no code written by this
  document.

## 8. References
Internal: `01`, `04` (§3.2, §3.5), `05` (§F5), `08` (§2, §3, §5, §7), `15` (metaplan),
`wit/ask-the-model.wit`. Bibliography: `WasmComponentModelWIT`, `WasmCanonicalABI`,
`WasmComponentLanguageSupport` (VERIFIED 2026-08-27), `references/bibliography.bib`.
