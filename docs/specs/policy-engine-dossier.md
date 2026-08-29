# Policy-Engine Design-Readiness Dossier (Plan-C2)

**The portable Biscuit/Datalog caveat-policy engine + the G2 termination proof — a design-readiness
assessment. This is DESIGN ANALYSIS ONLY. It authors no engine, no policy language, no parser, no
Datalog evaluator, and no reference implementation. It reads what already ships, states what is
missing, frames the G2 termination question as an *approach*, names the risks, and HALTS at the
operator-sanction boundary.**

- **Project:** baseAgent — a POLA-enforcing agent-based-modeling framework
- **Artifact:** `docs/specs/policy-engine-dossier.md` (Plan-C2 producer output)
- **Branch:** `production-metaplan-impl`
- **Date:** 2026-08-28
- **Status:** DESIGN-READINESS DOSSIER. Not a build, not a commitment, not a gate-lift.
- **Companions (source-of-truth, read to author this):**
  `Projects/CapabilityArchitecture/06-policy-expression-layer-design.md` (the direction),
  `07-caveat-policy-layer-spec.md` (the proposal + G1–G7 gate),
  `13-caveat-datalog-termination.md` (the pinned fragment + G2 discharge path),
  `15-development-metaplan.md` (the BUILD-GATE + the `serve/` gate-lift precedent),
  `augment/caveat.py` (the SHIPPED finite enforcement),
  `development/G-validation-evidence.md` (Track-G evidence ledger).

---

> ## ⛔ HARD STOP HONORED — THIS DOSSIER AUTHORS NO ENGINE
> Docs `04`/`06`/`07`/`13` carry an explicit **HARD STOP before building a policy language/engine.**
> This dossier respects that fence completely. **Nothing here is a policy language, a Datalog
> evaluator, a Biscuit token codec, a parser, a compiler, a runtime, or a reference implementation.**
> It is a design-readiness assessment and a pointer to the separate operator-sanction request
> (`policy-engine-sanction-request.md`). The moment design analysis would turn into engine code, it
> stops — that is the guardrail. No build proceeds until a recorded operator gate-lift exists.

---

## 1. What the portable engine *is* (macaroon / Biscuit lineage)

The "third axis" (`04` §3.5, `06`) asks how baseAgent expresses attenuation/revocation **policy as
portable DATA**, so the Capability-Manager enforcement site (`05` §F5, `03` §4.B.1) applies the
*same* policy across the C / Rust / Endo.js anchors — instead of policy being bespoke imperative code
in each language.

The recommended answer (`06` §2 Candidate 1, RECOMMENDED) is a **portable authority token in the
macaroon / Biscuit lineage**:

- **Attenuation-as-data.** The capability handle carries (or references) a token whose **caveats**
  express the policy as data in a small logic language (Datalog). Narrowing a capability means
  **appending** a caveat block; you can never remove one without invalidating the signature chain, so
  delegation can only narrow — **monotonic attenuation by construction** (`Biscuit`, VERIFIED
  2026-08-27; macaroon caveat lineage `Birgisson2014`, VERIFIED).
- **Evaluated at the Capability-Manager site.** On each call the manager acts as the Biscuit
  *authorizer*: it loads the token's blocks (facts / rules / checks), injects its own context facts
  (`operation("ask")`, `call_count(n)`, `time(...)`), runs the checks and allow/deny policies, checks
  the revocation set, and invokes the underlying capability **only if** the authorizer allowed
  (`07` §3). The site is the same one `05` §F5 already identifies; only the *policy representation*
  changes from imperative code to portable data.
- **Portable across the anchors.** Biscuit ships verifiers "in Rust, Haskell, Go, Java, WebAssembly
  and C" (`Biscuit`, VERIFIED), so a Rust manager and a JS/Endo.js manager can evaluate the *same*
  token. Revocation is call-time, via a `revocation_id` the authorizer matches against a revocation
  set (`07` §2, VERIFIED).

**The honest framing of the payoff (from `06`/`07`, not softened here):** this is a **reduction, not
elimination**, of the cross-language burden. It replaces N bespoke per-language policy ports with
*one reusable evaluator per host interpreting the same data*. It does **not** buy cross-language
identity for free — evaluators can diverge (the regex-engine risk; Biscuit's own "varying
implementation completeness"), and the **fact vocabulary** the checks read is still manager-injected
per-host imperative code (`07` §5.2). The policy *logic* becomes portable data; the *context
vocabulary it reads* does not.

## 2. What already ships vs. what is missing

### 2.1 SHIPPED ✅ — `augment/caveat.py` (Track-D finite enforcement)

`augment/caveat.py` is BUILT and validated in-session (`pytest tests/test_caveat.py` → 10 passed;
full suite → 38 — `development/G-validation-evidence.md`, `15` §Track-D). It realizes the
enforcement **contract**, not the portable engine:

- **Caveats are data, not code.** A `Caveat` is `(op, args)`; a `CaveatSet` is an immutable
  conjunction. Evaluation is a fixed dispatch over a **pinned, finite vocabulary** (`_CHECKS`:
  `max_prompt_len`, `prompt_prefix`, `deny_substring`, `expires_after_tick`, `max_calls`).
- **Monotonic attenuation.** `CaveatSet.attenuate(*more)` returns a strictly larger set (⇒ strictly
  narrower authority); there is no removal operation.
- **Fail-closed, unknown-op-reject.** All caveats must pass; any failure or malformed arg denies. An
  op outside the pinned vocabulary is **denied on sight** — that rejection is the decidability guard
  (nothing outside the fragment is ever evaluated).
- **Call-time revocation** by token id, read on every call.

This is the site-side enforcement of caveats-as-data — real and tested — exactly analogous to how
`manager.py` is the site-side enforcement of mediation.

### 2.2 MISSING ⚙ — the portable Biscuit engine + G2 (the gated Track-D build)

`augment/caveat.py`'s own docstring is explicit that it is **NOT** the portable engine. What is
missing and remains operator-OOB / gated:

- **The portable Biscuit token format** — the cryptographically-chained append-only block structure
  (authority block + attenuation blocks + `revocation_id`s), serialized and portable across hosts.
  `augment/caveat.py` uses an in-process Python `CaveatSet`, not a signed portable token.
- **The Datalog fragment** — Biscuit's restricted Datalog (facts / rules / checks / policies over six
  data types, positive, no negation) with **rules and recursion**. The shipped finite vocabulary is
  **rule-free**; the portable engine's fragment is not.
- **The G2 termination proof** — a proof over the *pinned decidable fragment with rules/recursion*
  (`13` §6.1). This is the actual open obligation and is **NOT discharged** by the shipped code: a
  finite rule-free check-set terminates trivially, which is **not** the same as a termination proof
  over the fragment *with rules*.

> **The conflation to avoid (the crux of this task):** the SHIPPED `augment/caveat.py` (a finite
> pinned-vocabulary check that already exists and is tested) is **not** the portable *token engine*.
> The finite set terminates trivially *because* it is finite and rule-free. The portable Biscuit
> Datalog fragment — with rules — is where G2 actually lives. Do not read the passing `test_caveat.py`
> as evidence for G2. It is not (`07` §8 note; `13` §8).

### 2.3 Readiness ledger

| Piece | State | Evidence / source |
|---|---|---|
| Enforcement contract (caveats-as-data, monotonic, fail-closed, revocation) | **SHIPPED ✅** | `augment/caveat.py`; `test_caveat.py` 10/10; `15` §Track-D |
| Portable Biscuit token format (signed chained blocks) | **MISSING ⚙** | `07` §2; not built (HARD STOP) |
| Datalog fragment *with rules/recursion* | **MISSING ⚙** | `13` §2, §5; not built |
| **G2 termination proof** over the pinned fragment | **OPEN ⚙** | `07` §8 G2; `13` §6; not discharged in-session |
| Cross-language evaluator conformance (C / Rust / Endo.js) | **OPEN ⚙** | `07` §5.1, §8 G3; per-host, verify-not-assume |
| Evaluator selection (`biscuit-auth` = candidate, not commitment) | **OPEN ⚙** | `07` §8 2a; `13` §6.2 |

## 3. The G2 termination question — as an APPROACH only

G2 (`07` §8): *"the chosen Datalog fragment is shown to **terminate** (proof or bounded fuzzing)."*
`13` characterizes the discharge path; this dossier restates it as an **approach**, not a build.

**3.1 The honest starting point (`13` §2, VERIFIED).** Biscuit publishes **no formal
termination/decidability theorem** for its Datalog. It ships an **operational runtime-limits
backstop** instead — `max_facts` / `max_iterations` / `max_time` (defaults 1000 / 100 / 1 ms), a
limit-hit throwing `TooManyFacts` / `TooManyIterations`. That is termination **by fuel/resource
cutoff**, not termination **by fragment decidability**. G2 must be discharged on baseAgent's *pinned*
fragment; the library's limits are a defense-in-depth backstop, not the proof.

**3.2 The proof approach — over a PINNED decidable grammar (not a novel metatheory).** `13` §3, §5
recommends pinning the **most restrictive fragment that still expresses baseAgent's policies**:

- **P1** Positive Datalog only (no negation — Biscuit already forbids it; pin so a future Biscuit
  cannot silently widen the fragment).
- **P2** No function symbols / no value-invention: every rule **range-restricted** (each head
  variable also occurs in a positive body predicate); arithmetic/regex/set operators as **body
  constraints only**, never binding a computed value into a head.
- **P3** Prefer checks over rules; attenuation blocks carry checks, not rules (recursion off by
  default in attenuation blocks).
- **P4** Runtime limits ON as a backstop; a limit hit is a **hard DENY** (fail-closed), never a
  silent allow.
- **P5** Regex (`.matches()`) OFF by default (the documented DoS vector).

The **proof** is then a citation of a standard theorem applied to a pinned grammar: positive +
range-restricted + no function symbols ⇒ **finite Herbrand base** ⇒ monotone fixpoint over a finite
lattice ⇒ terminates (`13` §3, §6.1). This is cheap to write and converts "terminates by fuel" into
"terminates by fragment." **It is not authored here** — this dossier only frames it.

**3.3 The blocking sub-obligation (the one open hinge — `13` §2/§4 FLAG).** No fetched Biscuit source
states verbatim whether a *computed* arithmetic value (`+ - * /`) can be bound into a rule **head**
and recursed (`n(X+1) <- n(X)` is the value-invention hazard that makes the Herbrand universe
infinite). This is the load-bearing point separating "terminates by theory" from "terminates by
fuel." Before G2 can be signed off, the pinned implementation's rule grammar must be **read and
confirmed** to forbid head-binding of computed values; if some operator allows it, either exclude
that operator from the pinned fragment or fall back to fuel-only termination and say so.

**3.4 The fuzzing approach — against an EXISTING library, NOT a new one.** `13` §6.2: fuzz the
*chosen host evaluator* (`biscuit-auth` is the `07` §8 2a **candidate, not a commitment**) with
adversarial tokens — deeply-chained attenuation blocks, fact sets near `max_facts`, rule sets near
`max_iterations`, pathological regexes (if P5 relaxed), malformed/oversized blocks. Assert two
invariants on every input: **(a)** evaluation always halts (limit-hit counts as halt); **(b)** a
limit hit yields **DENY, never ALLOW** (fail-closed). Property-based / structure-aware fuzzing
(cargo-fuzz / libFuzzer for the Rust host). **This fuzzes an existing library — it does not build a
Datalog evaluator.**

**3.5 Per-host repeat (ties to G3).** The fragment **proof** is portable; the **fuzzing** evidences
an *implementation* and must repeat per shipped host (C / Rust / Endo.js) — a fragment proof does not
transfer a buggy implementation across the language boundary (`13` §6.3, §8).

**Net:** G2 is **dischargeable without building anything new** — a short proof over a pinned grammar
plus a fuzzing campaign against an existing library. That is the approach; executing it is gated
behind the operator-sanction request.

## 4. Risks & open questions

- **The value-invention / head-binding hinge (§3.3) is UNRESOLVED.** It is named, not closed. It
  gates the fragment proof.
- **Biscuit does not prove termination; it bounds it.** Reporting G2 as "Biscuit terminates" would be
  wrong — report it as "baseAgent's pinned fragment terminates by theory; the host evaluator is
  additionally fuel-bounded" (`13` §8).
- **Cross-language evaluator divergence (G3).** "Varying implementation completeness" across Biscuit
  ports means cross-language identity is not free — verify per target (`07` §5.1).
- **Fail-closed is a design commitment, not a Biscuit default.** The library *throws* on a limit; the
  Capability-Manager must map *any* such error to DENY. A host that swallowed the error would convert
  a DoS into an authorization bypass (`13` §8).
- **The fact vocabulary is a second per-host imperative surface (`07` §5.2).** The checks are portable
  data; the facts they read are manager-injected per host. New policy dimensions need new per-host
  fact injection — the residual neither the relocation nor this candidate removes.
- **Complete mediation still required (G4).** A token binds only if the manager is the sole path to
  the underlying capability (`05` §3 mis-wire residual).
- **Per-call cost (G5), root-key management (G6), bearer-replay (G7)** — all named in `07` §7/§8, all
  unmeasured/unspecified, all part of the decision gate.
- **Termination ≠ policy correctness.** A terminating evaluator can still authorize the wrong thing
  if the fact vocabulary is wrong (`13` §8).

## 5. C1 — deferred to operator (toolchain host) [operator-OOB note, not acted on]

The in-wasm SES **deny-probe** (C1) is recorded here for completeness and is **not built or run** in
this session:

- **What it is:** a guest that *attempts* ambient-authority / mutable-intrinsic escapes **from inside
  the StarlingMonkey wasm component**, to confirm SES `lockdown()` **denies** there — distinct from
  the already-**AFFIRMED** "`lockdown()` runs inside StarlingMonkey without trapping" (`§F3 VERDICT —
  AFFIRMED`, `development/G-validation-evidence.md`). Running is one thing; *denying* is the property
  C1 tests. `G-validation-evidence.md` §F3 explicitly lists this in-wasm deny-probe as the remaining
  (non-blocking) refinement.
- **Why deferred:** C1 needs a **toolchain-provisioned build host** (npm / jco / componentize-js /
  wasm-tools), **not** the `testLinux` composition VM. That provisioning is an operator action.
- **Disposition:** deferred to the operator. This dossier neither builds nor runs it; it only names
  it so the readiness picture is honest.

## 6. Design-readiness verdict

The portable Biscuit/Datalog engine is **design-ready but build-gated.** The direction is grounded
(`06`), specified as a proposal (`07`), and the termination question has a concrete, cheap discharge
*approach* (`13`, §3 above) that builds nothing new. What stands between "ready" and "built" is
**operator sanction** (the standing HARD STOP + the `07` §8 G1–G7 decision gate). The sanction
request is authored separately at `docs/specs/policy-engine-sanction-request.md`.

**No engine was authored. HARD STOP honored. No build proceeds until a recorded operator gate-lift
exists.**

---

*End of dossier. Design-readiness analysis + a pointer to the operator-sanction request. Authors no
policy language, engine, parser, Datalog evaluator, or reference implementation (guardrail HARD STOP).
Sits beside `Projects/CapabilityArchitecture/06`/`07`/`13`/`15` and `augment/caveat.py`.*
