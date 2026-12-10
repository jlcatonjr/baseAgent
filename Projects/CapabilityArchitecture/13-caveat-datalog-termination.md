# 13 — Caveat-Policy Datalog: termination & the decidable fragment to PIN (discharging gate G2)

**What decidable/terminating Datalog fragment should baseAgent PIN for the caveat-policy evaluator,
and how is gate G2 ("the chosen Datalog fragment is shown to terminate", `07` §8) DISCHARGED?
This document characterizes the fragment from Biscuit's actual authorization language, states the
general theory of where Datalog termination is threatened, RECOMMENDS a fragment to pin, and gives a
discharge path (proof obligation + bounded fuzzing). It is analysis, not a build.**

- **Project:** baseAgent — a POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `13-caveat-datalog-termination.md`
- **Companion:** `07-caveat-policy-layer-spec.md` §3 (evaluator contract, termination flag) + §8
  (decision gate G2), `06-policy-expression-layer-design.md` §1.5 (must-terminate requirement) + §4
  (residuals), `03-architecture-spec.md` §4.B.1 (Capability-Manager = evaluator host)
- **Date:** 2026-08-27
- **Status:** ANALYSIS. Resolves the standing `07` §3 flag ("Biscuit's docs do **not** document a
  termination guarantee") by locating what *is* documented: a **runtime-limits** safety mechanism,
  not a formal termination proof. Verification flags are load-bearing; nothing is asserted about
  Biscuit that a source fetch did not confirm.

---

> ## ⚠ SCOPE & GUARDRAIL BANNER
> This characterizes a fragment and a discharge path; it commits baseAgent to nothing and authors no
> engine. All Biscuit claims carry a VERIFIED / UNVERIFIED flag from a 2026-08-27 source fetch (URLs
> in §7). The headline honest finding is preserved, not closed by assertion: **Biscuit publishes no
> formal termination/decidability theorem for its Datalog; it ships an operational DoS backstop
> (bounded facts / iterations / time). G2 must be discharged on baseAgent's *pinned* fragment — the
> library's limits are a backstop, not the proof.**

---

## 1. What the gate asks (restated)

`06` §1.5 requires the policy language be "expressive enough for authority policy, bounded enough to
evaluate safely and **terminate** (the confused-deputy/DoS surface must stay small)." `07` §3 turns
that into an evaluator REQUIREMENT ("MUST run a **decidable Datalog fragment** with a bounded
evaluation") and flags that Biscuit's docs document no such guarantee. `07` §8 gate **G2** is the
discharge condition: *"the chosen Datalog fragment is shown to **terminate** (proof or bounded
fuzzing) — not covered by Phase 1."* `07` §8 further notes Phase-1 transcripts **cannot** stand in
for G2, because the concept prototype uses "a single flat `check` with no `rules` — the recursion
that drives the termination question is unexercised." So G2 is a question about the *fragment's*
worst case, not the demo's happy path.

## 2. What Datalog constructs Biscuit actually uses (VERIFIED)

Biscuit's authorization language is a restricted Datalog. From the Eclipse Biscuit specification and
Datalog reference (fetched 2026-08-27):

- **Facts** — VERIFIED. "A _fact_ is a _predicate_ that does not contain any _variable_"
  (e.g. `fact_name(42, "string")`). Facts are ground predicates over a small set of constant types.
- **Rules** — VERIFIED. "A _rule_ has the form:
  `Pr(r0, r1, ..., rk) <- P0(t0_1, ..., t0_m1), ..., Pn(tn_1, ..., tn_mn)`" — Horn clauses that
  "are used to generate new facts from existing ones."
- **Checks** — VERIFIED. "A _check_ is a list of _query_ for which the token validation will fail if
  it cannot produce any fact." Attenuation blocks carry checks.
- **Policies** — VERIFIED. "An _allow policy_ or _deny policy_ is a list of _query_," "tested in a
  sequence until one of them matches."

**Evaluation is naive bottom-up fixpoint** — VERIFIED: "Whenever we generate new facts, we have to
reapply all of the system's rules on the facts … Once rules application does not generate any new
facts, we can stop"; "Rules are repeatedly applied until no new fact is generated." This is exactly
semi-naive Datalog evaluation.

**On the three termination-threatening constructs (theory in §3):**

- **Negation — FORBIDDEN. VERIFIED:** "Checks are written as queries defined in a flavor of Datalog
  that supports expressions on some data types, **without support for negation**." (This removes the
  stratified-negation question entirely — the fragment is *positive* Datalog.)
- **Function symbols — ABSENT (VERIFIED by construction; term "function symbol" not used).** Facts
  and rule terms are variables or constants over six fixed data types — "integer (64-bit signed),
  string (UTF-8), byte array, date (RFC 3339), boolean, set" (VERIFIED). There is no term
  constructor that builds new compound terms; Datalog by definition excludes function symbols, and
  nothing in Biscuit's grammar reintroduces them.
- **Recursion — NOT PROHIBITED by the spec (VERIFIED absence).** The spec's rule form permits a
  predicate to appear in both a rule head and some rule body; the documentation "does not explicitly
  address recursion constraints" (VERIFIED — reference is silent). So recursive rule sets are
  *syntactically expressible*.
- **Expressions / arithmetic — PRESENT, but as body constraints (VERIFIED grammar; head-binding
  claim FLAGGED).** Operators verified: comparison (`<`, `>`, `<=`, `>=`, `==`), `&&`/`||`, unary
  length and boolean-not, arithmetic `+ - * /` (on 64-bit ints), string `starts_with` / `ends_with`
  / `.matches()` (regex), and set `contains` / `intersection` / `union`. In Biscuit's rule form these
  expressions sit in the **body** as boolean constraints that filter candidate bindings; head terms
  `r0..rk` are variables bound by the body predicates. **FLAG (design inference, not verbatim):** I
  could not fetch a sentence stating outright that a *computed* arithmetic value cannot be bound into
  a rule head and fed back through recursion. This is the one theoretical hinge (see §3) and must be
  confirmed against the pinned implementation's grammar before G2 is signed off.

**Biscuit termination guarantee — UNVERIFIED / documented as ABSENT.** Across the specification, the
Datalog reference, the authorization-performance page, and the Python/Haskell binding docs, **no
formal termination or decidability theorem is stated** (VERIFIED absence). Per the standing `07` §3
flag: this session found no such statement, and does **not** assert Biscuit terminates on that basis.

**What Biscuit ships INSTEAD of a proof — an operational runtime-limits backstop (VERIFIED).** The
biscuit-haskell `Limits`/`defaultLimits` type documents, verbatim: `maxFacts` = "maximum number of
facts that can be produced before throwing `TooManyFacts`"; `maxIterations` = "maximum number of
iterations before throwing `TooManyIterations`"; `maxTime` = "maximum duration the verification can
take (in μs)"; `allowRegexes` gates `.matches()`. Defaults (VERIFIED): **1000 facts, 100 iterations,
1000 μs (1 ms), regexes allowed.** The biscuit-rust/-go executors expose the same three knobs
(`max_facts` 1000, `max_iterations` 100, `max_time_micro` 1000 — VERIFIED via cross-source search).
The design intent is explicit (GitHub issue #53, VERIFIED): "We can get a token with some degenerate
cases that would produce a lot of facts or apply on a large number of iterations, so there should be
a hard limit there." The Haskell docs also name the regex-DoS risk and its mitigation (VERIFIED):
"untrusted regex computation can enable DoS attacks," "mitigated by the `maxTime` setting."

> **Read precisely:** Biscuit's answer to "does it terminate?" is *"we bound it so it always halts,
> and reject the token if it hits the bound."* That is termination **by fuel/resource cutoff**, not
> termination **by fragment decidability**. The two are different guarantees and G2 needs the reader
> to know which one is on offer (see §4–§5).

## 3. The general theory: where pure Datalog is safe, and what breaks it

**Pure Datalog (positive, no function symbols, finite EDB) is decidable and terminates.** The
argument is standard and worth stating so the fragment choice is principled, not cargo-culted:

1. **No function symbols ⇒ finite Herbrand universe.** With no term constructors, the only terms are
   the finitely many constants appearing in the program + EDB. The set of derivable ground atoms
   (the Herbrand base) is therefore **finite**.
2. **Bottom-up fixpoint is monotone over a finite lattice.** Each iteration only adds facts drawn
   from that finite base and never removes any (positive rules ⇒ monotone). A monotone sequence
   bounded above by a finite set reaches a fixpoint in finitely many steps ⇒ **guaranteed
   termination**; query answering (does a fact hold?) is **decidable** (data complexity is in
   PTIME/`P`; combined complexity EXPTIME, but always finite).

**Where recursion / negation / arithmetic threaten this:**

- **Recursion alone — SAFE.** Recursive rules (e.g. transitive closure) still range over the finite
  Herbrand base, so the fixpoint still terminates. Recursion is *not* the hazard in pure Datalog;
  it is only a hazard once combined with value-generating terms (next bullet).
- **Function symbols / value-invention — THE decidability-breaker.** Adding function symbols (or any
  operation whose *result* can be bound into a head and re-consumed) makes the Herbrand universe
  **infinite**: a rule like `succ(f(X)) <- succ(X)` never reaches a fixpoint. This is the boundary
  between Datalog (decidable) and full logic programming / Prolog (Turing-complete, undecidable).
  **Arithmetic in rule heads is the practical form of this hazard**: `n(X+1) <- n(X)` generates
  1, 2, 3, … forever. This is precisely why §2's flag on "can a computed value bind into a head?"
  is the load-bearing question for Biscuit.
- **Negation — decidability/semantics hazard, but Biscuit forbids it.** Unrestricted negation breaks
  monotonicity and can make the least fixpoint ill-defined; the standard fix is **stratified**
  negation (no predicate depends negatively on itself). Because Biscuit's fragment has **no negation
  at all** (§2, VERIFIED), stratification is moot here — a strictly simpler and safer position than
  "stratified negation," and one baseAgent should keep.
- **Arithmetic/comparison as body-only constraints — SAFE.** When arithmetic and comparisons appear
  *only* in rule bodies as filters over already-bound variables (range-restricted rules: every head
  variable also appears positively in a body predicate), they cannot invent new domain values. The
  Herbrand universe stays finite and termination is preserved. This is the regime Biscuit's grammar
  *appears* to occupy (§2) — the fragment is "Datalog with (body) constraints," a well-studied
  decidable extension.

**Net theory:** the fragment baseAgent wants is **positive, range-restricted, function-symbol-free
Datalog whose arithmetic/regex operators are body constraints only.** That fragment terminates by
the finite-Herbrand-base argument above — independently of any runtime fuel limit. The runtime
limits then serve as a *defense-in-depth backstop* against implementation bugs and the one residual
value-invention risk, not as the primary guarantee.

## 4. Does Biscuit's language sit inside the safe fragment?

Mapping §2 (what Biscuit uses) onto §3 (what is safe):

| Property | Safe-fragment requirement | Biscuit (VERIFIED unless noted) | Verdict |
|---|---|---|---|
| Negation | none, or stratified | **none** ("without support for negation") | ✅ stronger than required |
| Function symbols | none | none (six flat data types, no constructors) | ✅ |
| Recursion | allowed if universe finite | not prohibited; universe finite *iff* no value-invention | ✅ conditional on next row |
| Arithmetic/regex | body constraints only (range-restricted) | operators present; head-binding of computed values **not confirmed** | ⚠️ **FLAG** — the one open hinge |
| EDB finiteness | finite | authorizer + token facts are finite | ✅ |
| Runtime backstop | optional | facts/iterations/time limits (1000/100/1ms) | ✅ backstop present |

**Conclusion:** Biscuit's language is *plausibly* inside the safe fragment — but this must not be
stated more strongly than the evidence, because the single unverified point — whether a
`+/-/*//`-computed value can be bound into a rule head and recursed —
is exactly the point that separates "terminates by theory" from "terminates only by fuel." Until
that is confirmed against the pinned implementation's grammar, baseAgent should treat termination as
**guaranteed operationally (by the limits) and probably-but-unproven theoretically (by fragment)**.

## 5. RECOMMENDATION — the fragment to PIN

Pin the **most restrictive fragment that still expresses baseAgent's authority policies** (`07`
policies are shape `check if operation("ask"), call_count($n), $n < N`, plus revocation-id set
membership — all trivially inside it). Pin, explicitly:

- **P1 — Positive Datalog only.** No negation. (Biscuit already forbids it; pin it so a future
  Biscuit that adds negation does not silently widen baseAgent's fragment.)
- **P2 — No function symbols / no value-invention.** Every rule is **range-restricted**: each head
  variable must also occur in a positive body predicate. Arithmetic/regex/set operators may appear
  **only as body constraints**, never producing a term bound into a head. This is the property that
  makes the Herbrand base finite and gives termination *by theory* (§3), not merely by fuel.
- **P3 — Prefer checks over rules; bound recursion depth to what policy needs.** baseAgent's policies
  need **no recursive rules** (they are flat checks over authorizer-injected facts). Pin
  "attenuation blocks carry checks, not rules" as the default authority-policy shape (this is also
  the structural option raised in Biscuit issue #53: "forbid facts and rules in blocks other than
  authority"). Recursion stays available in the authority block if ever needed, but is off by default
  in attenuation blocks — shrinking the fragment actually exercised to a flat, obviously-terminating
  one.
- **P4 — Keep the runtime limits ON, as a backstop, and tune them.** Retain `max_facts` /
  `max_iterations` / `max_time` (or the host-language equivalent). Treat a limit hit as a **hard
  deny** (fail-closed), never a silent allow. Re-evaluate the 1000/100/1 ms defaults against
  baseAgent's real policy sizes; they were chosen for generic tokens, not measured for baseAgent
  (ties into `07` G5 per-call cost).
- **P5 — Regex (`.matches()`) OFF by default.** It is the documented DoS vector (§2, VERIFIED) and
  baseAgent's `07` policies do not need it. Enable per-policy only with justification; if enabled,
  `max_time` is the only backstop, so keep it tight. (Mirrors biscuit-haskell's `allowRegexes`
  switch.)

This pinned fragment is **strictly smaller** than what Biscuit permits, which is the right direction
for a TCB: baseAgent can only *narrow* the library's language, and narrowing removes proof
obligations rather than adding them.

## 6. How to DISCHARGE G2

G2 wants "proof **or** bounded fuzzing." Do both, layered — the proof discharges the fragment, the
fuzzing discharges the implementation:

1. **Proof obligation (the fragment, ~small).** Write the one-paragraph termination argument for the
   pinned P1–P2 fragment: positive + range-restricted + no function symbols ⇒ finite Herbrand base ⇒
   monotone fixpoint over a finite lattice terminates (§3). This is a *citation of a standard
   theorem applied to a pinned grammar*, not novel metatheory — cheap to write, and it is what
   converts "terminates by fuel" into "terminates by fragment." **Blocking sub-obligation:** first
   *confirm* the §2/§4 flag — read the pinned implementation's rule grammar and verify no computed
   expression value can be bound into a rule head. If that turns out false for some operator, either
   exclude that operator from the pinned fragment or fall back to fuel-only termination and say so.
2. **Bounded fuzzing (the implementation, backstop).** Fuzz the *chosen host evaluator*
   (`biscuit-auth` is the `07` §8 2a candidate, not a commitment) with adversarial tokens:
   deeply-chained attenuation blocks, large fact sets approaching `max_facts`, rule sets near
   `max_iterations`, pathological regexes (if P5 ever relaxed), and malformed/oversized blocks.
   Assert two invariants on every input: **(a) evaluation always halts** (limit-hit counts as halt),
   and **(b) a limit hit yields DENY, never ALLOW** (fail-closed, P4). Property-based / structure-aware
   fuzzing (cargo-fuzz / libFuzzer for the Rust host) is the fit. This is `07` §8 Phase-2b
   ("fuzz the evaluator") pulled forward to gate the GO decision.
3. **Per-host repeat (ties to G3).** Termination is per-evaluator: the proof (fragment) is portable,
   but the fuzzing (implementation) must run **per host** baseAgent actually ships (Rust/JS/C —
   `07` §5.1 divergence, "varying implementation completeness"). A fragment proof does not transfer a
   *buggy implementation* across the language boundary.

**G2 is dischargeable** on this plan without building anything new: it is a short proof over a pinned
grammar plus a fuzzing campaign against an existing library — no policy engine authored (guardrail
HARD STOP preserved).

## 7. Verification ledger + sources

Cite the existing bib key `Biscuit` (already in `Projects/CapabilityArchitecture/references/
bibliography.bib` → `doc.biscuitsec.org/reference/specifications.html`) for spec-level claims. **No
bib edit made** (per task). Sources fetched 2026-08-27:

| # | Source (URL) | Used for | Status |
|---|---|---|---|
| S1 | `doc.biscuitsec.org/reference/specifications.html` / `github.com/eclipse-biscuit/biscuit` `SPECIFICATIONS.md` | facts/rules/checks/policies definitions; fixpoint ("rules repeatedly applied until no new fact"); **negation forbidden** | VERIFIED |
| S2 | `doc.biscuitsec.org/reference/datalog(.html)` | operators, six data types, expressions; fixpoint restated; recursion **not addressed** (silence) | VERIFIED |
| S3 | `hackage.haskell.org/package/biscuit-haskell/docs/Auth-Biscuit-Datalog-Executor.html` | `Limits` fields `maxFacts`/`maxIterations`/`maxTime`/`allowRegexes`; defaults 1000/100/1000 μs; regex-DoS + `maxTime` mitigation (verbatim) | VERIFIED |
| S4 | `github.com/biscuit-auth/biscuit/issues/53` | runtime-limits motivation ("degenerate cases … produce a lot of facts or … large number of iterations, so there should be a hard limit"); structural option (forbid facts/rules in non-authority blocks) | VERIFIED |
| S5 | biscuit-rust / biscuit-go executor limits (`max_facts`/`max_iterations`/`max_time_micro`) via cross-source search | same three knobs + defaults in the Rust/Go hosts | VERIFIED (search-corroborated; not fetched verbatim) |
| — | Biscuit **formal termination / decidability theorem** | claimed by no fetched source | **UNVERIFIED (documented ABSENT)** |
| — | Whether a computed arithmetic value can bind into a rule **head** (value-invention path) | not stated verbatim in any fetched source | **FLAG — design inference; confirm vs pinned grammar (§6.1)** |
| S6 | `doc.biscuitsec.org/` (home), `doc.biscuitsec.org/recipes/authorization-performance` | multi-language ports; fixpoint description; performance framing (no limits doc'd here) | VERIFIED (as context) |

General-theory claims in §3 (finite Herbrand base ⇒ terminating fixpoint; function symbols /
value-invention as the decidability boundary; stratification for negation; PTIME data complexity)
are **standard Datalog metatheory**, stated from established results, not attributed to a Biscuit
source.

## 8. Honest ceilings (must not be closed by assertion)

- **Biscuit does not prove termination; it bounds it (§2).** baseAgent's *theoretical* termination
  comes from the **pinned fragment** (§5), not from the library. Do not report G2 as "Biscuit
  terminates" — report it as "baseAgent's pinned fragment terminates by theory; the host evaluator is
  additionally fuel-bounded."
- **The value-invention flag (§2/§4) is unresolved here** and is the gating sub-obligation of §6.1.
  This document does **not** assert it is safe; it names it as the thing to verify.
- **Runtime limits are per-implementation and tuned for generic tokens**, not baseAgent's policies or
  scale (defaults 1000/100/1 ms) — links to G5 (per-call cost) and G3 (cross-language divergence).
- **Fuzzing evidences an implementation, not a fragment** (§6.3); it must repeat per shipped host.
- **Fail-closed is a design commitment, not a Biscuit default** — the spec throws `TooManyFacts` /
  `TooManyIterations`; baseAgent must ensure the Capability-Manager maps *any* such error to DENY
  (P4). A host that swallowed the error would convert a DoS into an authorization bypass.
- **Scope:** G2 only. G1 (enforcement), G3 (divergence), G4 (mediation), G5–G7 (cost/keys/replay)
  are discharged elsewhere (`07` §8). Termination ≠ correctness of the *policy* — a terminating
  evaluator can still authorize the wrong thing if the fact vocabulary (`07` §5.2) is wrong.

---

*End of analysis. Characterizes Biscuit's Datalog fragment from a 2026-08-27 source fetch, states the
general termination theory, recommends the fragment baseAgent should PIN, and gives a proof+fuzzing
discharge path for gate G2. Authors no engine, edits no bibliography, commits nothing. Sits beside
`03`–`08`; feeds `07` §8 G2 and Phase-2a fragment pinning.*
