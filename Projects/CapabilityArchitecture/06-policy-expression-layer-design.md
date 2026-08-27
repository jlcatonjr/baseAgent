# 06 — The Policy-Expression Layer: designing the open "third axis"

**How does baseAgent express attenuation/revocation POLICY *portably*, so the Capability-Manager
enforcement site (`05` §F5) applies the same policy uniformly across anchor languages — without the
policy being imperative code in one language? This is the third axis (`04` §3.5), still open. This
document is a DESIGN investigation of candidate answers, not an implementation.**

- **Project:** baseAgent — a POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `06-policy-expression-layer-design.md`
- **Companion:** `03-architecture-spec.md` §4.B.1 (enforcement SITE), `04-…` §3.5 (the third axis),
  `05-ses-wasm-composition-investigation.md` §F5 (site ≠ metalanguage)
- **Date:** 2026-08-27
- **Status:** DESIGN / OPTIONS — not an implementation. HARD STOP before building a policy language.

---

> ## ⚠ SCOPE & GUARDRAIL BANNER
> This proposes *directions*, it does not build a policy language/compiler/runtime. Claims carry
> verification flags from a 2026-08-27 source fetch; keys in `references/bibliography.bib`. A
> recommended direction is flagged for a future build decision, not committed.

---

## 1. The requirement, made precise

From `05` §F5 and §3: the Capability-Manager is a language-neutral place to *apply* attenuation/
revocation, but the policy there is **imperative code in the exporter's language** — so the *portable
expression* of policy is unsolved. The requirement for a genuine third-axis metalanguage:

1. **Portable** — the same policy is honored by an enforcement site written in C, Rust, or JS.
2. **Attenuating (monotonic)** — a holder can derive a *strictly weaker* capability; never widen.
3. **Revocable** — authority can be withdrawn (at least at call time).
4. **Confined-friendly** — evaluable by a small component with no ambient authority (fits Layer B).
5. **Not a full programming language** — expressive enough for authority policy, bounded enough to
   evaluate safely and terminate (the confused-deputy/DoS surface must stay small).

The test that separates *substantial reduction* from mere *relocation*: **is the policy PORTABLE
DATA interpreted by a small reusable per-host evaluator, or is it bespoke code in one language?**
(Compare: a regular expression is portable data; each language ships an engine. **But the regex
analogy cuts both ways** — PCRE, POSIX, and RE2 engines *diverge* on backreferences, Unicode, and
backtracking, so "portable data" does **not** guarantee identical evaluation. It buys a *smaller,
reusable* consistency surface — one evaluator per host instead of N bespoke policy ports — not
cross-language identity. That reduced-but-not-eliminated shape is exactly what to expect for
authority policy, and Biscuit's own "varying implementation completeness" confirms it.)

## 2. Candidate approaches

### Candidate 1 — Policy-as-DATA: a portable caveat/attenuation token (macaroon / Biscuit lineage) **[RECOMMENDED DIRECTION]**
The capability handle carries (or references) a **portable authority token** whose caveats express
the policy as **data in a small logic language**; the Capability-Manager evaluates the caveats on
each call. Attenuation appends narrowing caveats. **What this buys (stated honestly): a REDUCTION,
not elimination, of the cross-language burden** — it replaces N bespoke per-language policy
implementations with *one reusable evaluator per host* interpreting the *same* data. The evaluators
can still diverge (the regex-engine risk, §1), so cross-language consistency must be *verified per
target*, not assumed. That is a real, large reduction — and it is the honest ceiling.

- **Grounding.** Biscuit provides "offline attenuation where, from each token, a new one with
  narrower rights can be generated," "strong security policy enforcement based on a logic language,"
  with implementations "in Rust, Haskell, Go, Java, WebAssembly and C" (`Biscuit`, VERIFIED — though
  the homepage notes *varying* feature completeness across implementations, so uniform verification
  is not automatic). Macaroons are the caveat lineage (`Birgisson2014`, VERIFIED); the caretaker
  supplies revocation (`Miller2006`, READ-VERBATIM).
- **Why it is a large reduction (not elimination) of the relocation.** The *policy is data* (a
  caveat set in a small logic language); each host ships *one small reusable evaluator* of that same
  data, instead of N bespoke per-language policy implementations. The Capability-Manager becomes the
  *evaluator host* at the WIT boundary; SES/C/Rust exporters evaluate the *same* token. This does
  **not** achieve cross-language identity for free — evaluators can diverge (regex-engine risk, §1;
  Biscuit's "varying completeness") — so it collapses the consistency burden to *one artifact per
  host, verified per target*, rather than removing it. That reduction is the value; the §4 residuals
  are the price.
- **Maps onto the architecture.** The WIT `resource` handle names the capability; the attached
  caveat token is the *policy*; `05` §F5's exporter is the *evaluator/enforcer*. Attenuation is
  handled without new WIT machinery (append a caveat, hand on a narrower token). Revocation:
  call-time, via a revocation identifier the evaluator checks against a revocation set (**Biscuit
  revocation-id mechanism UNVERIFIED this session — flag**; the caretaker revoked-flag (`Miller2006`)
  is the grounded fallback).
- **Datalog is grounded.** Biscuit's authorizer is Datalog-based per the project specification
  (`Biscuit`, VERIFIED — title "…Offline Attenuation and Datalog Checks", read verbatim in the Phase 1
  review); this session's homepage/GitHub fetch corroborated offline attenuation, a logic language,
  and multi-language implementations. Datalog's decidability is exactly the "expressive but
  terminating" property §1.5 wants.
- **Costs / residuals.** Needs a small, trusted, terminating evaluator per host language (the TCB
  grows by one interpreter — but one *reusable* interpreter, not per-policy code). "Varying
  implementation completeness" across Biscuit's language ports (this session's fetch) means
  **uniform cross-language verification must be checked, not assumed** — the same verify-before-trust
  caveat as `05` §3. The revocation-identifier mechanism was **not confirmed this session** (flag).

### Candidate 2 — Policy-as-WIT-interface (a `policy` component)
Express the policy as a WIT `interface`/`resource` the Capability-Manager imports (a policy
component decides allow/deny per call).

- **Assessment — weaker.** WIT has no subtyping and cannot *type* attenuation semantics (`04` §3.5),
  so the policy's *logic* is again imperative code inside the policy component. This **relocates**
  the imperative policy one more hop; it standardizes the *call interface* to a policy engine, not
  the *policy expression*. Useful as plumbing *around* Candidate 1 (the evaluator can be a policy
  component), not as the metalanguage itself.

### Candidate 3 — A bespoke host policy DSL
A small declarative DSL the Capability-Manager interprets.

- **Assessment — weakest unless it reuses a standard.** This is Candidate 1 reinvented without the
  grounding, ecosystem, or cross-language verifiers of macaroons/Biscuit. Only justified if an
  existing caveat language cannot express baseAgent's authority policy — which §1's requirements do
  not yet show.

## 3. Recommendation (a direction, not a committed design)

**Pursue Candidate 1: policy as a portable caveat/attenuation token (macaroon/Biscuit lineage),
evaluated at the Capability-Manager site by a small per-host interpreter.** It is the candidate that
most reduces the cross-language burden — policy as *data* + one reusable evaluator per host, rather
than N bespoke ports — it has grounded offline monotonic attenuation, it composes with the `05` §F5
enforcement site and the WIT `resource` handle, and it does **not** depend on SES (SES becomes one
possible evaluator host, not the policy home). Candidate 2 is its plumbing; Candidate 3 is a fallback.

This would **substantially advance** the third axis — collapsing "policy code in N languages" to
"one caveat language + one reusable evaluator per host, verified per target." It **reduces** the
gap `05` §F5 only relocated; it does **not** fully close it (evaluators can diverge — §1; the
residuals below stand). Calling it "closed" would repeat the §F5 overclaim one level up.

> **Specced (2026-08-27):** `07-caveat-policy-layer-spec.md` takes this direction to a design
> specification (Biscuit-grounded block/attenuation/revocation model, an evaluator contract at the
> Capability-Manager site, and a forward roadmap with a go/no-go decision gate) plus a concept
> prototype that composes an existing `biscuit-auth` evaluator with the site — a proposal, not a
> build commitment.

## 4. Honest residuals (must not be closed by assertion)

- **This is a direction, not a design.** No caveat language, evaluator, or token format is specified
  or built here (guardrail HARD STOP). The next step is a *design spec* + a concept prototype, not an
  implementation.
- **Evaluator is TCB.** A portable caveat evaluator must be small, memory-safe, and **guaranteed to
  terminate** (a Turing-complete policy language reintroduces DoS/confused-deputy surface). Datalog's
  decidability (`Biscuit`) is the appeal; confirm the chosen fragment terminates before adopting.
- **Uniform cross-language verification is not free** (Biscuit's varying per-language completeness) —
  verify per target, per `05` §3.
- **Complete mediation still required.** A caveat token only binds if the Capability-Manager is the
  sole path to the underlying capability (the `05` §3 mis-wire residual persists — the policy layer
  does not remove it).
- **Revocation** is call-time; mid-hold reclamation remains out of scope (`05` §3 SCOPE). Biscuit's
  revocation-identifier mechanism was not confirmed this session (flag).

## 5. Relationship to Track A (verification prototypes)
Track A's `capability-manager-attenuation` prototype exercises the *enforcement site* with imperative
budget/revoke logic. A future Candidate-1 prototype would swap that imperative logic for a **caveat
token evaluated at the site** — the same site, a portable policy. Track A therefore de-risks the
site; this document points at what replaces the imperative policy with a metalanguage.

## 6. References
`Biscuit` (VERIFIED — offline narrow-only attenuation, logic language, multi-language; Datalog +
revocation-id UNVERIFIED this session), `Birgisson2014` (macaroons/caveats, VERIFIED), `Miller2006`
(caretaker/revocation, READ-VERBATIM), `WasmComponentModelWIT` (resource handles, VERIFIED),
`05-ses-wasm-composition-investigation.md` (F5 site, §3 residuals).

---

*End of design investigation. Proposes a direction for the policy-expression metalanguage (the third
axis). Authors no policy language, compiler, runtime, or reference implementation (guardrail HARD
STOP); sits beside `03`/`04`/`05`.*
