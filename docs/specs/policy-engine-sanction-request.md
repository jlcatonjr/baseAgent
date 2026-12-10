# Operator-Sanction Request — Portable Biscuit/Datalog Caveat-Policy Engine (Plan-C2)

**A request for an operator gate-lift to BUILD the portable Biscuit/Datalog caveat-policy engine +
discharge G2 (termination). This document REQUESTS clearance; it does not grant it and it builds
nothing. It mirrors how the `serve/` track was gate-lifted (doc 15), states the acceptance criteria
and scope boundary, and HALTS. No build proceeds until a recorded operator gate-lift exists.**

- **Project:** baseAgent — a POLA-enforcing agent-based-modeling framework
- **Artifact:** `docs/specs/policy-engine-sanction-request.md` (Plan-C2 producer output)
- **Branch:** `production-metaplan-impl`
- **Date:** 2026-08-28
- **Companion dossier:** `docs/specs/policy-engine-dossier.md` (design-readiness assessment)
- **Governing gates:** `Projects/CapabilityArchitecture/07-caveat-policy-layer-spec.md` §8 (G1–G7 +
  Phase-2 build path), `13-caveat-datalog-termination.md` §5–§6 (pinned fragment + G2 discharge),
  `15-development-metaplan.md` §BUILD-GATE (the two standing gates + the `serve/` precedent).

---

> ## ⛔ HARD STOP — THIS IS A REQUEST, NOT A BUILD
> Docs `04`/`06`/`07`/`13` carry an explicit **HARD STOP before building a policy language/engine.**
> This document **authors no engine, no policy language, no parser, no Datalog evaluator, and no
> reference implementation.** It asks the operator to lift the gate for a scoped build. Until a
> recorded operator gate-lift exists, the Track-D component plan
> (`Projects/CapabilityArchitecture/development/D-caveat-policy-layer.plan.md`) stays a
> *ready-to-execute* artifact, not a running build.

---

## 1. What is being requested

Operator clearance to move Track D from **design** to **build** — specifically, to:

1. **Pin the decidable Datalog fragment** (P1–P5, `13` §5) and **write the G2 termination proof**
   over it (`13` §6.1), after first confirming the value-invention / head-binding hinge against the
   chosen implementation's grammar (`13` §2/§4 FLAG — the blocking sub-obligation).
2. **Select and adopt an existing evaluator** (`biscuit-auth` is the `07` §8 2a *candidate, not a
   pre-commitment*) — **no engine authored**; the build *uses* the library.
3. **Fuzz that existing evaluator** to discharge the implementation half of G2 (`13` §6.2).
4. Proceed through the remaining `07` §8 Phase-2 sub-phases (2b–2f) — TCB hardening,
   Capability-Manager integration, cross-language conformance, revocation infrastructure, threat pass
   — **each independently gated and audited**.

## 2. The gate-lift precedent (mirroring `serve/`, doc 15)

Doc `15` records the operational precedent this request mirrors. The `serve/` application tier was
**"gate lifted by operator instruction 2026-08-28"** ("prep for production / implement the
roadmap"), and the lift was **recorded in the metaplan** — explicitly because "a new runnable track
is not gate-exempt for being additive" (`15` §Operational-plane reference). The BUILD-GATE banner
(`15` §BUILD-GATE) names the two gates any track must clear:

1. **Operator go** — the standing "no premature build of baseAgent" guardrail must be **explicitly
   lifted** (per-track is fine).
2. **The design decision gates** the docs already define — for caveat-policy, `07` §8 **G1–G7** (esp.
   **G2 termination**) plus empirical validation.

**This request seeks the same shape of lift for Track D:** an explicit, recorded operator
instruction, captured in the metaplan, that clears gate (1) for the caveat-policy engine. Gate (2) is
discharged *by the build itself* under the acceptance criteria below — it is not waived.

**Crucial difference from `serve/`:** `serve/` was app-tier discipline over the *already-built*
Track-C logic and did **not** touch the HARD STOP ("Does **not** build the Biscuit/Datalog engine
(HARD STOP)" — `15`). **This** request is precisely a request to enter the HARD-STOP-fenced work.
That is why it needs its own explicit, recorded lift and cannot ride the `serve/` instruction.

## 3. Acceptance criteria (the `07` §8 decision gate — all must hold)

The build is cleared to *commit* (Phase-2 GO) only if **all** of `07` §8 G1–G7 hold; a build under
this sanction produces exactly the evidence each gate needs:

- **G1 — enforcement across a language boundary.** The Biscuit token, evaluated at the
  Capability-Manager site, actually enforces attenuation + call-time revocation across a language
  boundary (Phase-1 empirical evidence; the `caveat-policy-composition` concept prototype run OOB).
- **G2 — termination (the headline).** The pinned Datalog fragment (P1–P5, `13` §5) is shown to
  terminate by **proof over the pinned grammar** (`13` §6.1) **and** the chosen host evaluator is
  **fuzzed** (`13` §6.2), with the value-invention hinge (`13` §2/§4) confirmed first. Two invariants
  hold on every fuzzed input: evaluation always halts, and a limit-hit yields **DENY, never ALLOW**.
- **G3 — cross-language divergence** characterized and acceptable; conformance-tested per host
  (C / Rust / Endo.js) against a shared token suite.
- **G4 — complete mediation** enforceable/checkable in the intended compositions (the manager is the
  sole path to the underlying capability).
- **G5 — per-call cost** (signature-chain verify + authorizer rebuild per call) measured and
  acceptable at the model's agent/call scale.
- **G6 — root-key management** — custody, rotation, and blast-radius of a root-key compromise have a
  defined story.
- **G7 — bearer-replay exposure** — the leaked-token-before-revocation window bounded to an
  acceptable level.

**If any gate fails → NO-GO or narrow the scope** (`07` §8; Phase-2′ fallbacks: per-language
imperative policy at the `05` §F5 site, or a narrower non-Datalog first-party-only caveat scheme).

## 4. Scope boundary (what the sanction does and does NOT authorize)

**In scope (if lifted):** pinning the fragment; writing the G2 proof; selecting + adopting an
**existing** evaluator (`biscuit-auth` candidate); fuzzing that library; per-host conformance;
integrating the real Capability-Manager component; revocation infrastructure — each per `07` §8
Phase-2 sub-phases, each independently gated and audited.

**Explicitly OUT of scope (the HARD STOP persists inside the build):**

- **Authoring a Datalog evaluator / policy language / parser / compiler / runtime from scratch.** The
  build *uses* an existing library; it does not write one. The HARD STOP fences *authoring an engine*,
  not *adopting* one.
- **The behavioral metalanguage** (`04` §6.1.1) — a separate open question, unaffected by this request.
- **Layer A/B/C unforgeability wiring** (Track-C confinement) — gated on Track-G evidence, separate.
- **C1, the in-wasm SES deny-probe** — operator-OOB, needs a toolchain-provisioned build host
  (npm / jco / componentize-js / wasm-tools), **not** the `testLinux` composition VM; it tests the
  *deny* property, distinct from the already-AFFIRMED "lockdown runs" (`development/G-validation-
  evidence.md` §F3). Deferred to the operator; not part of this sanction.

## 5. Clearance

> **CLEARANCE LINE — UNSIGNED, operator-confirmed.**
> Decision-signing infrastructure is **NOT active in this repository** (no signed-waiver mechanism is
> configured; see `.claude/CLAUDE.md` — the Constitutional Core describes signed waivers, but no
> signing authority is provisioned here). This clearance is therefore recorded as **UNSIGNED,
> operator-confirmed** — it becomes effective on an explicit, recorded operator instruction lifting
> the HARD STOP for Track D, captured in `15-development-metaplan.md` in the same manner the `serve/`
> lift was recorded (doc 15, 2026-08-28). It is **NOT "signed"** — do not label it so.

| Field | Value |
|---|---|
| Requested action | Lift HARD STOP for Track-D caveat-policy engine build (§1) |
| Precedent | `serve/` gate-lift, operator instruction 2026-08-28 (`15`) |
| Gate discharged by lift | BUILD-GATE (1) "Operator go" only |
| Gates discharged by the build | `07` §8 G1–G7 (esp. G2) — **not waived** (§3) |
| Clearance status | **UNSIGNED, operator-confirmed** (signing infra not active) |
| Effective when | A recorded operator gate-lift exists in `15` |

## 6. HALT

This request is complete and **HALTS here.** It has authored no engine, no policy language, no
parser, no Datalog evaluator, and no reference implementation. It has stated what a lift would
authorize, the acceptance criteria, and the scope boundary, and it has marked the clearance
**UNSIGNED, operator-confirmed** because decision-signing is not active in this repository.

**No build proceeds until a recorded operator gate-lift exists.**

---

*End of operator-sanction request. Requests a scoped Track-D gate-lift mirroring the `serve/`
precedent; grants nothing and builds nothing (guardrail HARD STOP). Companion to
`docs/specs/policy-engine-dossier.md`; governed by `Projects/CapabilityArchitecture/07` §8, `13`, and
`15` §BUILD-GATE.*
