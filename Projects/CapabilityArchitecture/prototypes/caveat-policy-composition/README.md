# Caveat-policy composition prototype — policy-as-portable-DATA at the Capability-Manager (CONCEPT DEMO)

**What it demonstrates (illustrative concept demo — NOTHING has run):** the
`06-policy-expression-layer-design.md` **Candidate 1** direction — *policy-as-portable-caveat-DATA* —
**composed with** the `05-ses-wasm-composition-investigation.md` **§F5 Capability-Manager enforcement
SITE**. It **extends the sibling `capability-manager-attenuation` (A2) prototype** by **replacing
A2's imperative budget/revoke logic with a DATA caveat**: a portable **Biscuit token** that the
manager **evaluates on every `ask`** using the **existing `biscuit-auth` library** as the evaluator.
The manager is the **authorizer host**; **biscuit-auth is the evaluator** — this prototype **authors
no policy language, no Datalog engine, and no caveat evaluator** (guardrail HARD STOP; that is
*exactly why* it depends on biscuit-auth). It also carries A2's **complete-mediation negative
control**: a wiring where the consumer holds the underlying capability directly, bypassing the
manager and the token entirely, so enforcement is **lost**. This is the concept prototype
**06 §4 asks for** ("the next step is a *design spec* + a concept prototype, not an implementation");
it would produce evidence **when an operator runs it — nothing has run yet** (Seatbelt-blocked in-session).

> **This is a CONCEPT DEMO, not baseAgent's committed policy layer.** Everything here is
> **illustrative**: the WIT is a sketch (`@0.0.1`), the `biscuit-auth` API idioms are
> **version-specific**, the token/key byte constants are **empty placeholders**, and the honest
> ceilings of 06 §4 stand. It shows *composition of an existing caveat token with the enforcement
> site*, not a production policy layer.

> **Honest scope of the negative control (carried from A2's adversarial review, 2026-08-27).** The
> mis-wired consumer imports `raw-model`, which *by construction* carries no caveat/token, so its
> calls succeed necessarily — the harness *builds* the bypass it "discovers." So the negative control
> proves mediation is **necessary** (bypassing the manager+token loses enforcement), **not** that a
> plausible-looking-but-leaky composition would *accidentally* leak. That stronger
> **looks-mediated-but-isn't** test is a further target, not covered here.

## What is new vs A2 (why this prototype exists)

| | A2 (`capability-manager-attenuation`) | This prototype (`caveat-policy-composition`) |
|---|---|---|
| Policy form | **imperative code** in the manager's language (JS `if budget…`) | **portable DATA** — a Biscuit token (`right("ask")` + appended checks) |
| Who decides allow/deny | the manager's own `if`/`else` | the **existing `biscuit-auth` authorizer** (`authorizer.authorize()`) |
| Attenuation | manager decrements a counter | **holder appends a narrowing block**; biscuit guarantees narrow-only (cryptographic) |
| Revocation | manager sets a boolean flag | manager checks the token's **biscuit revocation identifiers** against a revoked-set |
| Cross-language | JS manager / Rust consumer | **Rust evaluator manager / JS token-holder consumer** (token = portable bytes) |

A2 de-risked the **site**; this prototype swaps A2's imperative policy for a **caveat token evaluated
at the same site** — the 06 §5 "future Candidate-1 prototype."

## Scope / guardrail

Concept probe of a **COMPOSITION** (existing caveat token × existing enforcement site), not a
language and not a baseAgent reference implementation (guardrail HARD STOP). Binding constraints:

- **USE biscuit-auth; author NO engine.** Every allow/deny/attenuate/revocation-id decision is a
  `biscuit-auth` call. If any file here contained a Datalog interpreter or a caveat check-evaluator,
  it would be the wrong artifact — the point is composition, not an engine.
- **Enforcement SITE, and the policy metalanguage is BISCUIT (an existing one).** 06 Candidate 3
  (bespoke DSL) is explicitly *not* taken — Candidate 1 reuses a standard (Biscuit) with cross-language
  verifiers, per 06 §3.
- **Revocation = call-time denial (05 §3 / 06 §4 SCOPE).** `revoke(id)` makes *future* `ask`s whose
  token carries that block identifier return `refused`; a token used before it propagated still worked.
- **Illustrative throughout.** WIT `@0.0.1` sketch; `biscuit-auth` API version-specific; token/key
  byte constants are empty placeholders (nothing runs). Flag, do not trust.

## Why this is run OPERATOR OUT-OF-BAND (not by the agent session)

macOS Seatbelt operating-team confinement is LIVE in the agent session
(`docs/runbooks/os-enforced-confinement-macos.md`), so installing `rustup`/`cargo-component`/`jco`/
`wac`/`wasmtime` and fetching the `biscuit-auth` crate (out-of-root writes to `$HOME`) is
**kernel-denied in-session**. Permitted by the guardrail but tooling-blocked in-session → the
**operator runs it in an unconfined scratch env** and drops the transcript into `tmp/prototypes/`.

## Prerequisites (unconfined shell)

- `rustup` + `cargo` — https://rustup.rs (`rustup target add wasm32-wasip2`)
- `cargo-component` — `cargo install cargo-component` (Rust → WASM components)
- `jco` — `npm i -g @bytecodealliance/jco` (bundles `componentize-js` for the JS consumers)
- `wac` — `cargo install wac-cli` (component composition; `wac plug`) — or `wasm-tools compose`
- `wasmtime` — https://wasmtime.dev (host; invokes the `run` export)
- **`biscuit-auth`** — a **Cargo dependency** of `manager/` and `token-mint/` (fetched by cargo; no
  CLI to install). It is the **existing evaluator**. **06 §4 per-target caveat:** confirm
  `biscuit-auth` compiles for `wasm32-wasip2` (the manager is a wasm component) and behaves
  identically to native — pure-Rust + ed25519 is *expected* to, but **this is the residual, verify it.**

## Run

```bash
./run.sh | tee ../../../tmp/prototypes/caveat-policy-composition.$(date -u +%Y%m%dT%H%M%SZ).txt
```

`run.sh` step 1 (`token-mint`) prints a **root public key**, **two token base64 blobs**, and
**revocation identifiers**. The operator pastes the public key into `manager/src/lib.rs` and the
decoded token/id bytes into `consumer-mediated/consumer.js` before the mediated demo can pass — the
placeholders are intentionally empty because **nothing runs in-session**.

## Architecture (four components, two languages + an offline minter, two wirings)

```
  OFFLINE (native, biscuit-auth):
      token-mint (Rust) --mints--> BASE authority token  (right("ask"))
                        --append--> ATTENUATED token      (base + `check if call_count($n), $n < 3`)   [monotonic, biscuit-guaranteed]
                        --prints--> root PUBLIC key, token base64, revocation ids

  MEDIATED wiring (enforcement PRESENT — the token evaluator is on the path):
      consumer-mediated (JS, holds token BYTES) --import caveat-gated model--> manager (Rust) --import raw-model--> raw-backend (Rust)
                                                                               ^^^^ 05 §F5 SITE = 06 C1 EVALUATOR HOST
                                                                               (biscuit-auth authorize() per ask + revoked-set)

  MIS-WIRED wiring (NEGATIVE CONTROL, enforcement LOST — token evaluator BYPASSED):
      consumer-miswired (JS) --import raw-model----------------------------------------------------> raw-backend (Rust)
                                                                               (manager + token absent: nothing evaluated)
```

- **`token-mint`** (Rust, native, `biscuit-auth`) — offline authority + holder. Mints the base token,
  **appends** the narrowing block (the attenuation), prints the public key + tokens + revocation ids.
- **`raw-backend`** (Rust → wasm) — exports `raw-model`, the unbudgeted/non-caveated `ask`. Carried
  from A2 unchanged.
- **`manager`** (Rust → wasm, `biscuit-auth`) — imports `raw-model`, exports the caveat-gated facet.
  On each `ask` it verifies the token against its root public key, checks the token's revocation ids
  against its revoked-set, injects facts (`operation("ask")`, `call_count($n)`), and runs
  `authorizer.authorize()`. **This is the F5 site as a biscuit evaluator host.** No imperative policy.
- **`consumer-mediated`** (JS → wasm) — CROSS-LANGUAGE holder of opaque token **bytes**; runs the
  attenuation demo (3rd ask denied) and the revocation demo (post-`revoke` ask denied).
- **`consumer-miswired`** (JS → wasm) — NEGATIVE CONTROL; imports `raw-model` directly, fires 100
  calls — all succeed, because no token is evaluated on this path.

## PASS / FAIL criteria — **BOTH halves required**

Complete mediation is a **composition property**, so a single positive result is not enough.
**PASS requires BOTH:**

1. **MEDIATED `run()` == true** — the JS consumer observed, enforced by the manager's biscuit
   evaluator across the language boundary:
   - **Monotonic attenuation:** with the ATTENUATED token, asks #1 and #2 succeeded and ask #3 was
     **refused** — because the appended `check if call_count($n), $n < 3` fails at `call_count = 3`.
     The base token (no such check) would have allowed all three. Biscuit guarantees the appended
     block can only **narrow** (cryptographic; we cite, do not reimplement).
   - **Call-time revocation:** with the BASE token, ask #1 succeeded; after the manager-admin
     `revoke(id)` added the token block's biscuit revocation identifier to the revoked-set, ask #2 was
     **refused**. The pre-revoke ask still worked (call-time, not retroactive — 05 §3 SCOPE).
   → policy-as-DATA evaluated at the site, enforced across languages (**06 Candidate 1 + 05 §F5**).
2. **MIS-WIRED `run()` == true** — the negative-control consumer made 100 direct `ask`s and **all
   succeeded** (no manager, no token evaluated). → enforcement **lost** when the token evaluator is
   off the path (demonstrates **06 §4 complete-mediation-required** / the 05 §3 COMPOSITION residual:
   a caveat token binds *only* under complete mediation).

**FAIL conditions:**

- MEDIATED `false` → the token evaluation did not enforce on this toolchain / biscuit-auth version.
  Do not treat the caveat layer as enforcing here — report it, and re-check the **06 §4 per-target
  caveat** (did `biscuit-auth` build and behave identically for `wasm32-wasip2`?).
- MIS-WIRED `false` → the negative control did not demonstrate the bypass (composition scaffolding is
  wrong). The complete-mediation lesson is **not** shown. Both halves are load-bearing.

## Files

- `wit/caveat-policy.wit` — illustrative WIT: `raw-model`, the caveat-gated `attenuated-model`
  (`mint(token: list<u8>)`, `ask`, `revoke(revocation-id)`), and the four worlds.
- `token-mint/` — Rust NATIVE helper: mints base token, **appends** the narrowing block, prints
  public key + tokens + revocation ids. **biscuit-auth (the attenuation happens here).**
- `raw-backend/` — Rust → wasm component exporting the raw, unattenuated model (from A2).
- `manager/src/lib.rs` — Rust → wasm Capability-Manager: the **biscuit-auth EVALUATOR HOST** (verify,
  revoked-set, inject facts, `authorize()`). **No imperative policy — the change from A2.**
- `consumer-mediated/consumer.js` — JS → wasm CROSS-LANGUAGE token-holder; attenuation + revocation demos.
- `consumer-miswired/consumer.js` — JS → wasm NEGATIVE-CONTROL consumer holding the raw import directly.
- `run.sh` — operator-OOB harness: mint tokens, build all, compose both wirings (`wac plug`), run both, verdict.

## Honest ceiling (the 06 §4 residuals — must not be closed by assertion)

- **Evaluator is TCB.** The caveat only means what the evaluator computes. `biscuit-auth` is now in
  the trusted base; it must be small, memory-safe, and terminating. We put the evaluator in the Rust
  reference implementation deliberately (most complete), but that is a *trust* decision, not proof.
- **Biscuit termination not documented here.** Datalog's decidability is the appeal (06 §4), but the
  specific `biscuit-auth` fragment's termination/resource bounds must be **verified** before adoption —
  this prototype does not establish them.
- **Cross-language evaluator divergence is not free.** Biscuit has Rust/Go/Java/WASM/C verifiers with
  **varying implementation completeness** (06 §1, §4). This demo uses one evaluator (Rust); a
  deployment with evaluators in multiple host languages must **verify agreement per target** — the
  regex-engine risk of 06 §1. It reduces N bespoke policy ports to one data format + per-host
  evaluators; it does **not** deliver cross-language identity for free.
- **Complete mediation still required.** The mis-wired control shows it directly: a caveat token binds
  nothing if the manager is not the sole path to the underlying capability (06 §4; 05 §3 residual).
- **Revocation is call-time.** Mid-hold reclamation remains out of scope (05 §3 SCOPE). A token used
  before its revocation id propagated already worked.
- **Bounds authority, not intent.** As in A2, a facet the consumer legitimately holds can still leak
  through its sanctioned `ask` channel (exfiltration residual, 03 T6). The caveat bounds *what
  authority* is exercised, not *to what end*.
- **Nothing ran.** Every result above is "would demonstrate." The manager/host still run with full OS
  authority (Layer C / OS sandbox remains required, 04 §5.2); WASM confines the guests, not the host.

## Grounding

Keys in `Projects/CapabilityArchitecture/references/bibliography.bib`:
`Biscuit` (offline narrow-only attenuation, Datalog authorizer/checks, revocation identifiers,
multi-language with varying completeness — the evaluator we compose), `Birgisson2014` (macaroon/caveat
lineage — policy as appended caveat DATA), `Miller2006` (caretaker / revoked-set the manager checks),
`WasmComponentModelWIT` (resource handles / exporter implements methods). Design source:
`06-policy-expression-layer-design.md` (Candidate 1 + §4 residuals); site source:
`05-ses-wasm-composition-investigation.md` (§F5, §3); sibling: `capability-manager-attenuation` (A2).
