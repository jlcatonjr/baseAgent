# D — Caveat-Policy Layer: development plan (PLANNING ONLY — GATED, NOT A BUILD)

**Builds baseAgent's attenuation/revocation *policy-expression* layer — the "third axis" (`04` §3.5)
— as portable caveat DATA evaluated at the Capability-Manager enforcement site (Track C), using
`biscuit-auth` as the EXISTING evaluator (author NO Datalog engine, per `07`/`13`), pinning the
decidable Datalog fragment of `13`, and discharging gate G2 (termination) + the value-invention /
head-binding hinge. This is the LAST and MOST-GATED track.**

- **Component:** Capability Architecture / `development/D-caveat-policy-layer.plan.md`
- **Parent:** `15-development-metaplan.md` (Track D)
- **Design sources:** `06` (policy-as-portable-caveat-DATA direction, Candidate 1), `07` (the spec +
  §8 decision gate G1–G7), `13` (the pinned decidable Datalog fragment + G2 discharge path), the
  concept prototype `prototypes/caveat-policy-composition/`
- **Date:** 2026-08-27
- **Status:** DEVELOPMENT PLAN (planning). Ready-to-execute artifact, **NOT a running build.** See
  the BUILD-GATE banner.

---

> ## ⚠ BUILD-GATE BANNER (read first — this track builds NOTHING on this document alone)
> Writing this plan is design work. **Every implementation step below is GATED and MUST NOT start**
> until step 0's gate check passes. Track D is the last, most-gated track in the metaplan. **Two
> gates, not one (audit fix 2026-08-27 — G2 must not be circular):**
> - **START-gate (to begin D):** (a) the operator "no premature build" guardrail is lifted for D;
>   (b) the `07` §8 decision gates that D does *not itself discharge* hold — **G1** (Track-G empirical
>   evidence), **G3–G7** are addressed by design; (c) the Track-C enforcement site exists; and (d) a
>   **defined path to discharge G2** (the pinned decidable fragment of `13` + the proof/fuzz of D
>   step 5) — **not** G2 already proven, since D step 5 is what proves it.
> - **SHIP-gate (to ship D):** **G2 discharged** (step 5 termination proof/fuzz passes on the pinned
>   fragment, and the head-binding/value-invention flag is resolved) **and** G3 cross-language
>   conformance passes. Until then D is integrated-but-not-shipped.
> Until the START-gate clears, this file is a *ready-to-execute* artifact, not a build.
>
> **HARD STOP carried from `07`/`13`/the prototype:** this track **USES `biscuit-auth` as the
> evaluator and authors NO policy language, NO Datalog engine, and NO caveat evaluator.** If any
> planned artifact were a Datalog interpreter or a check-evaluator, it would be the wrong artifact —
> the point is *composition* of an existing evaluator with the Track-C site, not an engine.

---

## 1. What is being built (grounded in `06`/`07`/`13` + the prototype)

The caveat-policy layer turns the concept prototype (`prototypes/caveat-policy-composition/`) into a
real, per-anchor component: a **Capability-Manager facet that evaluates a portable Biscuit token on
every capability call**, enforcing attenuation and call-time revocation as DATA, with the pinned
decidable Datalog fragment and a discharged termination gate. Concretely:

1. **Pinned fragment** (`13` §5) — positive-only, range-restricted (no value-invention / no
   head-binding of computed values), no function symbols, checks-preferred-over-rules, regex OFF by
   default, RunLimits ON and fail-closed. baseAgent can only *narrow* Biscuit's language.
2. **Evaluator integration at the C site** — the Track-C Capability-Manager (the `05` §F5
   enforcement site) hosts `biscuit-auth` as authorizer: load token blocks, inject authorizer
   context facts (`operation("ask")`, `call_count($n)`, time, caller), run `authorize()`, invoke the
   underlying capability ONLY on allow.
3. **Attenuation** — holder appends a narrowing check block; biscuit guarantees narrow-only
   (cryptographic; cited, not reimplemented).
4. **Call-time revocation + revocation-set** — the manager checks the token's biscuit revocation
   identifiers against a revoked-set; a `revoke(id)` denies *future* calls (call-time, with
   propagation delay — not retroactive).
5. **G2 discharge** — the short termination proof over the pinned fragment (`13` §6.1) + the
   value-invention/head-binding confirmation against the pinned `biscuit-auth` grammar + bounded
   fuzzing of the host evaluator (`13` §6.2), asserting **halts-always** and **limit-hit ⇒ DENY**.
6. **Cross-language conformance (G3)** — a shared token suite each shipped host's evaluator must
   agree on (Rust/JS/C — `07` §5.1 "varying implementation completeness"); termination fuzz repeats
   per host (`13` §6.3).

The layer sits ATOP Track C: it does not replace the manager, it supplies the manager's policy
*form* (data caveat) in place of imperative budget/revoke code (the A2 → caveat-policy swap, `07` §4).

## 2. Dependencies (named, per metaplan §4 coordination protocol)

Track D is a pure consumer; it publishes no spine contract of its own beyond its wrapper (§3).

| Depends on | What it provides | Contract / gate |
|---|---|---|
| **Track C — Capability-Manager & confinement** | the ENFORCEMENT SITE (the authorizer/evaluator host); complete mediation (manager is sole path to the underlying capability); the WIT `resource` handle the token attaches to | C must export a stable "manager hosts an authorizer per call" seam. Complete mediation (G4) is enforced/checked in C's compositions; the caveat token binds *only* under it (`07` §7). |
| **Track B — capability model & spine** | the WIT `resource` handle (`04` §3.2) the token is carried with / referenced by | consume B's published WIT/endowment contract; the token is the *policy* attached to B's handle. |
| **Track G — empirical validation (cross-cutting gate)** | Phase-1 evidence that the biscuit token enforces attenuation + call-time revocation across a language boundary at the site (runs the concept prototype OOB); the operator scratch-env transcripts in `tmp/prototypes/` | **G1** evidence (Phase 1). NOTE (`07` §8): Phase-1 transcripts de-risk **G1 only** — the prototype uses a single flat `check` with no `rules`, so the recursion that drives termination is unexercised. **G2 is discharged separately here, on the pinned fragment.** |
| **`07` §8 decision gate G1–G7** | the operator go/no-go | ALL of G1–G7 must hold (see step 0). G2 is this track's headline sub-obligation; `13` is its discharge path. |
| **`biscuit-auth` (existing library)** | the evaluator itself (Datalog authorizer, blocks, revocation-ids, RunLimits) | the `07` §8 2a *candidate*, not a pre-commitment — confirmed against G3 (divergence) + G2 (termination of the pinned fragment) before adoption. HARD STOP: no engine authored. |

## 3. Exports (the coordination interface D publishes)

Per metaplan §4, D posts to the coordination workspace the interfaces it EXPORTS so consumers bind a
stable contract:

- **The caveat-policy capability wrapper** — a per-anchor Capability-Manager facet that wraps an
  underlying capability handle with token evaluation: `mint(token: list<u8>)` / per-call `ask` gated
  by `authorize()` / `revoke(revocation-id)` against a revoked-set (the prototype's
  `wit/caveat-policy.wit` sketch, promoted from `@0.0.1` to a real contract). This is the artifact
  Track C's augmented-agent path attaches to a mediated capability to make it *attenuable and
  revocable via portable data*.
- **The pinned-fragment declaration** (`13` §5 P1–P5) as an enforced configuration of the host
  evaluator (positive-only, range-restricted, checks-preferred, regex-off, RunLimits fail-closed) —
  the TCB narrowing the rest of the framework relies on.
- **The shared conformance token suite** (§ step 6) — the cross-language agreement contract other
  hosts' evaluators are verified against.

## 4. Build steps (execute ONLY after step 0 clears; see the steps CSV)

> Ordering follows the task structure: **build-gate check → pin the fragment → integrate the
> biscuit-auth evaluator at the C site → attenuation + call-time revocation + revocation-set →
> termination proof/fuzz (G2) → cross-language conformance (G3).** All steps are `pending`.

**Step 0 — BUILD-GATE check (STOP if not cleared).** Verify, and record the verification, that ALL
hold: (i) operator go — the "no premature build" guardrail explicitly lifted for Track D; (ii) `07`
§8 G1–G7 all hold — **G1** (Phase-1 cross-language enforcement evidence from Track G), **G2**
(termination — discharged by step 5 of this plan / `13`; the gate must be *dischargeable* on the
pinned fragment before build and *signed off* before ship), **G3** (cross-language divergence
characterized + acceptable), **G4** (complete mediation enforceable/checkable in Track-C
compositions), **G5** (per-call cost measured + acceptable), **G6** (root-key custody/rotation story
defined), **G7** (bearer-replay window bounded); (iii) Track C's enforcement site + Track G's
empirical evidence exist. If ANY fails → **NO-GO or narrow scope** (`07` §8 / Phase-2′ fallbacks);
do not proceed.

**Step 1 — Pin the decidable Datalog fragment (`13` §5).** Encode P1–P5 as the enforced evaluator
configuration and a written pin: P1 positive Datalog only (pin it so a future Biscuit that adds
negation cannot silently widen the fragment); P2 no function symbols / range-restricted / no
value-invention (arithmetic/regex/set operators body-constraints ONLY); P3 checks-preferred,
attenuation blocks carry checks not rules; P4 RunLimits ON (`max_facts`/`max_iterations`/`max_time`)
and every limit hit maps to **DENY** (fail-closed — a design commitment, not a Biscuit default,
`13` §8); P5 regex `.matches()` OFF by default. **Blocking sub-obligation (feeds step 5):** read the
pinned `biscuit-auth` rule grammar and CONFIRM the `13` §2/§4 flag — that no `+ - * /`-computed value
can bind into a rule head and recurse. If false for some operator, exclude that operator from the pin
or fall back to fuel-only termination and say so.

**Step 2 — Integrate the `biscuit-auth` evaluator at the C site.** In the Track-C Capability-Manager
(per anchor, starting Rust — the most complete port), host `biscuit-auth` as the authorizer: verify
the token's signature chain against the root public key, inject authorizer context facts
(`operation("ask")`, `call_count($n)`, time, caller identity), run `authorizer.authorize()`, and
invoke the underlying capability ONLY on allow; else return a typed denial. **No imperative policy**
— every allow/deny is a `biscuit-auth` call (the A2 → caveat swap, `07` §4). Confirm `biscuit-auth`
compiles for the manager's target (`wasm32-wasip2`) and behaves identically to native (the prototype
README's residual — pure-Rust + ed25519 is *expected* to, but verify).

**Step 3 — Attenuation (monotonic, by construction).** Support a holder appending a narrowing check
block (`check if call_count($n), $n < N`) to derive a strictly weaker token; rely on biscuit's
cryptographic narrow-only guarantee (appended blocks trust only authority/authorizer/same-block
facts → cumulative checks only narrow). Cited, NOT reimplemented. Assert the attenuated token denies
where the base token would allow.

**Step 4 — Call-time revocation + revocation-set.** The manager generates/reads the token's biscuit
revocation identifiers and checks them against a revoked-set; `revoke(id)` denies *future* calls.
Build the revocation-set representation + a distribution/propagation-delay policy (`07` §8 Phase-2e).
Carry the honest limit: a token used before its id propagated already worked (call-time, no mid-hold
reclamation).

**Step 5 — Termination proof + fuzz (DISCHARGE G2, `13` §6).** Do both, layered: **(a) proof
obligation** — write the one-paragraph termination argument for the pinned P1–P2 fragment (positive +
range-restricted + no function symbols ⇒ finite Herbrand base ⇒ monotone fixpoint over a finite
lattice terminates), gated on step 1's value-invention confirmation; this converts "terminates by
fuel" into "terminates by fragment." **(b) bounded fuzzing** — fuzz the chosen host evaluator with
adversarial tokens (deeply-chained attenuation blocks, fact sets near `max_facts`, rule sets near
`max_iterations`, pathological regexes if P5 ever relaxed, malformed/oversized blocks); assert on
every input **(i) evaluation always halts** (limit-hit counts as halt) and **(ii) a limit hit yields
DENY, never ALLOW** (fail-closed, P4). Property-based / structure-aware fuzzing (cargo-fuzz /
libFuzzer for the Rust host). Report G2 precisely: "baseAgent's pinned fragment terminates by theory;
the host evaluator is additionally fuel-bounded" — NOT "Biscuit terminates" (`13` §8).

**Step 6 — Cross-language conformance (discharge G3, `07` §5.1 / `13` §6.3).** Build a shared token
suite and conformance-test EACH shipped host's evaluator (Rust/JS/C) for agreement on the same
tokens; characterize any divergence and confirm it is acceptable for baseAgent's policies. Repeat the
step-5 termination fuzzing **per host** (a fragment proof is portable; a buggy implementation is not).
This is `07` §8 Phase-2d.

**Step 7 — Threat-model fold + ceilings ledger.** Fold the layer into `03` §5 (T-series); record
every §5 honest ceiling below as a discharged test OR an explicitly-carried known limit (metaplan §6
success criterion). Route the multi-file change through `@conflict-auditor` (Constitutional Rule 8).

## 5. Known limits / build requirements (the `07` §5 & §7 honest ceilings become obligations)

These are carried as BUILD REQUIREMENTS / KNOWN LIMITS, never closed by assertion:

- **Fact vocabulary is a SECOND per-host imperative surface (`07` §5.2 — load-bearing).** The token's
  *checks* are portable data, but the *facts they read* (`call_count`, time, per-caller…) are
  **injected by the manager** — per-host imperative code in every anchor language that must co-evolve
  with policies. Any new policy dimension needs new per-host fact injection. The honest floor is "one
  reusable evaluator per host **plus** a per-host fact-injection vocabulary," not "one evaluator."
  → BUILD REQ: a documented, per-host fact-injection vocabulary; new dimensions are a per-host change.
- **Cross-language evaluator divergence (`07` §5.1).** Verifiers can diverge ("varying implementation
  completeness"); cross-language *identity* is not free. → discharged by step 6 conformance, per
  target; carried as a verify-per-target obligation, not an assumption.
- **Revocation is call-time + has propagation delay (`07` §7).** No mid-hold reclamation; a leaked,
  valid, not-yet-revoked token works until propagation. → KNOWN LIMIT; step 4 bounds the window.
- **Evaluator is TCB and must terminate (`07` §7, `13`).** → step 5 discharges G2; RunLimits stay ON
  as defense-in-depth; fail-closed is a design commitment (`13` §8).
- **Complete mediation still required (`07` §7).** A token binds only if the manager is the sole path
  to the capability. → Track-C obligation (G4); D asserts it via the mis-wire negative control.
- **Per-call cost (`07` §7, G5).** Manager re-verifies the signature chain + rebuilds the authorizer
  every call (unmeasured). → G5 must be measured at agent/call scale before ship; RunLimit defaults
  (1000/100/1 ms) re-tuned to baseAgent's real policy sizes (`13` §5 P4).
- **Root-key management (`07` §7, G6).** A compromised root key forges any token. → G6 custody /
  rotation / blast-radius story required before ship.
- **Bearer-token replay (`07` §7, G7).** Tokens are bearer credentials. → G7 exposure bounded.
- **Bounds authority, not intent (`07` §7 / `03` T6).** An in-policy capability can still exfiltrate
  via its sanctioned channel. → unchanged residual; carried, not closed.

## 6. Success criteria (metaplan §6)
- A mediated capability can be endowed with a portable caveat token that is **attenuated** and
  **call-time-revocable** as DATA, evaluated by `biscuit-auth` at the Track-C site, without changing
  the base agent — and enforced across at least one language boundary (G1 evidence).
- The pinned fragment (`13` §5) is enforced; G2 is discharged (proof + fuzz; value-invention flag
  confirmed); G3 conformance passes per shipped host; a limit hit is always a DENY.
- Every `07` §5/§7 honest ceiling above is discharged by a test or explicitly carried as a known
  limit. **No policy engine authored** (guardrail HARD STOP preserved).

## 7. Guardrail (carried into build)
- **No code is written now.** This is planning; step 0 gates all implementation.
- **USE `biscuit-auth`; author NO engine** (HARD STOP). Composition, not a language.
- **Fail-closed everywhere** — any evaluator error / limit hit ⇒ DENY.
- **Verify-before-trust** — cross-language identity and `wasm32-wasip2` behavior are verified per
  target, never assumed.

## 8. References
Internal: `06` (Candidate 1 direction), `07` (spec + §8 G1–G7), `13` (pinned fragment + G2 discharge),
`15` (metaplan / Track D), `03` §4.B.1 + §5, `05` §F5, `04` §3.5, the concept prototype
`prototypes/caveat-policy-composition/`. Bibliography (`references/bibliography.bib`): `Biscuit`,
`Birgisson2014`, `Miller2006`, `WasmComponentModelWIT`.

---

*End of development plan. Ready-to-execute planning artifact for Track D; writes no framework code and
commits baseAgent to nothing. Every implementation step is gated behind step 0 (operator go + G1–G7,
esp. G2 + Track-G empirical evidence). Uses an existing evaluator (`biscuit-auth`); authors no engine.*
