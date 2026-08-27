# 07 — Caveat-Policy Layer: design specification (PROPOSAL) + forward roadmap

**A specification for baseAgent's attenuation/revocation *policy-expression* layer — the "third
axis" (`04` §3.5) — as portable caveat DATA evaluated at the Capability-Manager enforcement site
(`05` §F5), following doc 06's recommended direction (macaroon/Biscuit lineage). This is a
PROPOSAL and a design, not a commitment to build and not a committed component.**

- **Project:** baseAgent — a POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `07-caveat-policy-layer-spec.md`
- **Companion:** `06-policy-expression-layer-design.md` (the direction), `05` §F5 (enforcement site),
  `03-architecture-spec.md` §4.B.1 (Capability-Manager)
- **Date:** 2026-08-27
- **Status:** DESIGN SPEC / PROPOSAL — not an implementation, not a commitment. HARD STOP before
  building a policy engine (the concept prototype USES an existing library; §6).

---

> ## ⚠ SCOPE & GUARDRAIL BANNER
> This specifies a *proposed* mechanism and roadmaps a *possible* build; it commits baseAgent to
> nothing. Claims carry verification flags (verbatim Biscuit-spec fetch, 2026-08-27; keys in
> `references/bibliography.bib`). Per doc 06's honest ceiling, this **reduces** the cross-language
> policy burden (N bespoke ports → one reusable evaluator per host, verify-per-target); it does
> **not** eliminate it. No policy language/engine is authored here.

---

## 1. Requirement (restated from `06`)

Express attenuation/revocation policy as **portable data** so the Capability-Manager (`05` §F5,
`03` §4.B.1) applies the *same* policy uniformly across anchor languages, instead of policy being
bespoke imperative code per language. Requirements (from `06` §1): **portable**, **monotonically
attenuating**, **revocable (≥ call-time)**, **confinement-friendly** (evaluable by a no-ambient-
authority component), and **not a full programming language** (must evaluate safely and terminate).

## 2. Data model — the caveat token (grounded in Biscuit)

A capability's policy travels as a **token: an append-only sequence of cryptographically chained
blocks** (`Biscuit`, VERIFIED 2026-08-27):

- **Authority block** — the base grant. "The first one, named 'authority block', contains rights
  given to the token holder."
- **Attenuation blocks** — appended restrictions. "The following blocks contain checks that reduce
  the token's scope, in the form of logic queries that must succeed."
- **Contents** — Datalog **facts** (`operation("ask")`, `call_count(2)`), **rules** (derive facts),
  **checks** (must pass), and authorizer **policies** (allow/deny).

**Monotonic attenuation is by construction** — the key property (`Biscuit`, VERIFIED): a holder
"can at any time create a new token by adding a block with more checks, thus restricting the rights
… but they cannot remove existing blocks without invalidating the signature," and "adding a block
can only restrict what a token can do, and never extend it," because "a rule, check or policy only
trusts facts defined: in the authority block; in the authorizer; in the same block." Appended blocks
cannot introduce trusted facts beyond their scope → cumulative checks only narrow. baseAgent gets
one-way narrowing **without inventing it**.

**Revocation identifiers** (`Biscuit`, VERIFIED): "The revocation identifier for a block is its
signature … serialized to a byte array"; the authorizer generates `revocation_id(<index>, <bytes>)`
facts a verifier can match against a revocation set.

## 3. Evaluator contract (at the Capability-Manager site)

On each capability call (e.g. `model.ask`), the Capability-Manager acts as the **authorizer/host**:

1. Load the token's blocks (facts/rules/checks) + **authorizer context facts** it supplies itself:
   the operation (`operation("ask")`), counters/time (`call_count(n)`, `time(...)`), caller identity.
2. Evaluate: "for each check, validate it. If it fails, add an error"; then "for each allow/deny
   policy: run the query … if it is an allow policy, the verification succeeds" (`Biscuit`, VERIFIED).
3. **Check the revocation set** for any of the token's `revocation_id`s → deny if present.
4. Invoke the underlying capability **only if** the authorizer allowed; else return a typed denial.

**Evaluator requirements (REQUIREMENTS, to be verified — not asserted):**
- **Terminating.** The evaluator MUST run a **decidable Datalog fragment** with a bounded evaluation.
  Biscuit's docs do **not** document a termination guarantee (**flag**: this session found no such
  statement); the chosen fragment's termination must be **proven/fuzzed** before adoption (§8).
- **Small + memory-safe + no ambient authority** — it is TCB; it runs inside the confined
  Capability-Manager component (Layer B), which itself has only the imports its `world` grants.
- **Deterministic across hosts for the same token** — the cross-language ceiling (§5).

## 4. WIT / architecture composition

- The WIT `resource` handle (`04` §3.2, `wit/ask-the-model.wit`) names the capability; the **token
  is the policy** carried with (or referenced by) the handle and presented to the manager per call.
- The **Capability-Manager component** (`03` §4.B.1) is the authorizer/evaluator host; the
  underlying capability (the real model backend) is imported ONLY by the manager, never by consumers
  — the complete-mediation condition (`05` §3; §8 residual).
- This is the A2 prototype with its **imperative budget replaced by a data caveat**: identical site,
  portable policy. The concept prototype (§6) is designed to demonstrate exactly this swap *when an
  operator runs it* — nothing has run.

## 5. Cross-language story (reduction, not elimination)

The token is portable data; Biscuit ships verifiers "in Rust, Haskell, Go, Java, WebAssembly and C"
(`Biscuit`, VERIFIED) — so a Rust manager and a JS manager can evaluate the *same* token.

**Two ceilings, both load-bearing (adversarial 2026-08-27):**

1. **Evaluator divergence.** The verifiers can **diverge** (the regex-engine risk), and Biscuit notes
   "varying implementation completeness" — so cross-language *identity* is not free; verify per target.
2. **The fact vocabulary is a SECOND per-host imperative surface.** The token's *checks* are portable
   data (`check if call_count($n), $n < 3`), but the **facts those checks read** — that a `call_count`
   dimension exists, how it is computed, when it increments, whether it resets — are **injected by the
   manager** (see the prototype: `manager` adds `operation("ask")` and `call_count(n)` itself). Any
   new policy dimension (rate/hour, per-caller, time-window, count-only-successful) needs the manager
   to inject a **new fact** — per-host imperative code, in every anchor language, that must co-evolve
   with the policies. So the honest floor is **"one reusable evaluator per host *plus* a per-host
   fact-injection vocabulary,"** not "one evaluator" alone. The *authorization logic* is portable
   data; the *context vocabulary it reads* is not — that is the residual `06` §F5's relocation and
   even this candidate do not remove.

Net: still a large reduction (the policy *logic* becomes portable, auditable data), but bounded by
both ceilings. SES is not required (it becomes one possible evaluator host).

## 6. Concept prototype (SOURCE only — `prototypes/caveat-policy-composition/`)

Designed to demonstrate (when run — nothing has) *composition*, not a new engine: a Capability-Manager
that evaluates a **biscuit token** per `ask` (attenuation via an appended check block; call-time
revocation via a `revocation_id` set), cross-language, plus the A2 **mis-wire negative control**.
**It USES `biscuit-auth` as the evaluator and authors no policy engine (HARD STOP).** Running is
operator-OOB (confinement-denied); nothing runs in-session. Note (§5.2): the prototype's `manager`
injects the `call_count` fact itself — so it demonstrates the check-as-data swap, but the *fact
vocabulary* stays manager-side. (Authored under the plan `caveat-policy-spec-and-prototype`.)

## 7. Honest ceilings (must not be closed by assertion)

- **This is a proposal**, not a commitment or a build. Monotonic attenuation + revocation-id are
  Biscuit-grounded; the *fit to baseAgent* is design inference.
- **Evaluator is TCB and must terminate** — Biscuit termination undocumented (§3 flag); pin + prove
  the fragment before adoption.
- **Cross-language divergence** (§5.1) — verify per target; not free.
- **The fact vocabulary is per-host imperative code** (§5.2) — the checks are portable data, but the
  facts they read are manager-injected. The policy *logic* is portable; the *context vocabulary* is
  not. New policy dimensions require new per-host fact injection.
- **Complete mediation still required** — a token binds only if the manager is the sole path to the
  capability (`05` §3 mis-wire residual persists).
- **Per-call cost** — the manager re-verifies the signature chain and rebuilds the authorizer on
  *every* call (unmeasured; see G5).
- **Root-key management** — the authority token is signed by a root keypair; a compromised root key
  forges any token (single point of failure; see G6). Rotation/custody is unspecified here.
- **Bearer-token replay** — a leaked, valid, not-yet-revoked token works until revocation propagates
  (see G7); tokens are bearer credentials.
- **Revocation is call-time + has propagation delay** — a token used before its `revocation_id`
  reaches the revocation set still worked; no mid-hold reclamation.
- **Bounds authority, not intent** — a legitimately-held, in-policy capability can still exfiltrate
  via its sanctioned channel (`03` T6, unchanged).

## 8. Roadmap — next steps from here (the forward plan)

**Phase 0 — spec + concept (this doc + `prototypes/caveat-policy-composition/`).** DONE when both
land and pass audit. No commitment implied.

**Phase 1 — OPERATOR empirical validation (out-of-band, unconfined).** Run, in a scratch env:
`caveat-policy-composition` (biscuit token enforced at the site: attenuation + revocation +
mis-wire), plus the queued `ses-lockdown-component`, `capability-manager-attenuation`, and
`wasi-preopen-denial`. Capture transcripts to `tmp/prototypes/`. **This is the evidence Phase 0's
"would demonstrate" claims currently lack.**

Note (adversarial 2026-08-27): **Phase 1 de-risks G1 only.** The concept prototype uses a single flat
`check` with no `rules` — the recursion that drives the termination question (§2) is unexercised — so
Phase-1 transcripts must **not** be read as evidence for G2. G2 is discharged separately, on the
*pinned fragment*, by proof/fuzzing.

**DECISION GATE (operator).** Commit to building the caveat-policy layer only if ALL hold:
- (G1) the biscuit token, evaluated at the Capability-Manager site, actually enforces attenuation +
  call-time revocation across a language boundary (Phase 1 evidence);
- (G2) the chosen Datalog fragment is shown to **terminate** (proof or bounded fuzzing) — *not*
  covered by Phase 1;
- (G3) cross-language evaluator divergence is characterized and acceptable for baseAgent's policies;
- (G4) complete mediation is enforceable/checkable in the intended compositions;
- (G5) **per-call cost** (signature-chain verify + authorizer rebuild per call, §7) is measured and
  acceptable at the model's agent/call scale (the partitioning question, `04` §2.5.5);
- (G6) **root-key management** — custody, rotation, and blast-radius of a root-key compromise (§7)
  have a defined story;
- (G7) **bearer-replay exposure** — the leaked-token-before-revocation window (§7) is bounded to an
  acceptable level.
If any fails → NO-GO or narrow the scope.

**Phase 2 — build path (only if GO; each sub-phase gated + audited; still under the "no premature
shared-language build" guardrail — this is the *policy* layer, distinct from the behavioral
metalanguage, which stays separately open).**
- 2a **Evaluator selection + fragment pinning** — `biscuit-auth` is the *candidate*, not a
  pre-commitment: confirm it against G3 (cross-language divergence) and G2 (termination of the pinned
  fragment) before adopting. Pin the decidable fragment.
- 2b **TCB hardening** — memory-safety, resource bounds, denial-of-service surface; fuzz the evaluator.
- 2c **Capability-Manager integration** — the real component (not a demo) exporting WIT resources,
  evaluating tokens, enforcing complete mediation; per-anchor (C/Rust/JS) manager builds.
- 2d **Cross-language verification** — conformance-test each host's evaluator against a shared token
  suite (discharge G3/§5 divergence).
- 2e **Revocation infrastructure** — revocation-set representation + distribution; propagation-delay
  policy.
- 2f **Threat-model pass** — fold into `03` §5 (T-series); the T6 exfiltration residual stays named,
  not closed.

**Phase 2′ — NO-GO fallbacks.** Per-language imperative policy at the `05` §F5 site (the relocation
baseline), or a narrower non-Datalog caveat scheme (e.g. first-party-only macaroon caveats).

**Out of scope throughout:** the behavioral metalanguage (`04` §6.1.1) — a separate open question;
and the operator's standing decision on whether to build any metalanguage at all.

## 9. References
`Biscuit` (VERIFIED 2026-08-27 — blocks, monotonic attenuation, revocation-id, check/policy
evaluation; termination NOT documented → flagged), `Birgisson2014` (macaroon caveats, VERIFIED),
`Miller2006` (caretaker/revocation, READ-VERBATIM), `WasmComponentModelWIT`, and docs `03`/`05`/`06`.

---

*End of specification proposal. Specifies a candidate caveat-policy layer and roadmaps a possible
build behind an explicit decision gate. Authors no policy language, engine, compiler, or runtime
(guardrail HARD STOP); the concept prototype uses an existing library. Sits beside `03`–`06`.*
