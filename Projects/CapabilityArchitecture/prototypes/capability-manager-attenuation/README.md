# Cross-language attenuated-resource prototype (Capability-Manager + negative control)

**What it demonstrates:** the `05-ses-wasm-composition-investigation.md` **§F5 enforcement SITE** —
a **Capability-Manager** component that *exports* an **attenuated `model` resource** (a call budget
+ a call-time `revoke`), consumed by a **separate, NON-JS (Rust) component**, with the attenuation
and revocation enforced **at the WIT boundary, across languages** (Rust caller, JS enforcer). It
also builds the **complete-mediation negative control**: a second wiring where the consumer is
handed a **direct import of the underlying model**, bypassing the manager — so enforcement is
**lost**. This is **05 §4 prototype target 2**, designed to produce evidence for **F5** and the
**05 §3 COMPOSITION residual** ("complete mediation depends on composition — verify-before-trust")
**when an operator runs it — nothing has run yet** (both are operator-OOB, tooling-blocked).

> **Honest scope of the negative control (adversarial review, 2026-08-27).** The mis-wired consumer
> imports `raw-model`, which *by construction* has no `revoke`/`remaining-budget`, so its calls
> succeed necessarily — the harness *builds* the bypass it "discovers." So the negative control
> proves mediation is **necessary** (bypassing the manager loses enforcement), **not** that a
> plausible-looking-but-leaky composition would *accidentally* leak. That stronger test —
> **looks-mediated-but-isn't** — is a further target, not covered here.

## Scope / guardrail

Concept probe of a **MECHANISM**, not a language and not a baseAgent reference implementation
(guardrail HARD STOP). The WIT (`capability-manager.wit`, `@0.0.1`) is an **illustrative sketch**
adapting `../../wit/ask-the-model.wit`, not a committed contract. Two honest scopes carried from
05 §F5:

- **Enforcement SITE, not a policy metalanguage (05 §3 DESIGN-GAP).** The budget/revoke policy is
  imperative code in the manager's own language (JS). Naming the site does not supply a portable
  policy-*expression* metalanguage; §3.5 is sharpened, not solved.
- **Revocation = call-time denial (05 §3 SCOPE).** `revoke()` makes *future* `ask` calls return
  `refused`; it does not reclaim a handle borrowed for a call already in flight.

## Why this is run OPERATOR OUT-OF-BAND (not by the agent session)

macOS Seatbelt operating-team confinement is LIVE in the agent session
(`docs/runbooks/os-enforced-confinement-macos.md`), so installing `rustup`/`cargo-component`/`jco`/
`wac`/`wasmtime` (out-of-root writes to `$HOME`) is **kernel-denied in-session**. Permitted by the
guardrail but tooling-blocked in-session → the **operator runs it in an unconfined scratch env** and
drops the transcript into `tmp/prototypes/`.

## Prerequisites (unconfined shell)

- `rustup` + `cargo` — https://rustup.rs (`rustup target add wasm32-wasip2`)
- `cargo-component` — `cargo install cargo-component` (Rust → WASM components)
- `jco` — `npm i -g @bytecodealliance/jco` (bundles `componentize-js` for the JS manager)
- `wac` — `cargo install wac-cli` (component composition; `wac plug`) — or `wasm-tools compose`
- `wasmtime` — https://wasmtime.dev (host; invokes the `run` export)

## Run

```bash
./run.sh | tee ../../../tmp/prototypes/capability-manager-attenuation.$(date -u +%Y%m%dT%H%M%SZ).txt
```

## Architecture (three components, two languages, two wirings)

```
  MEDIATED wiring (enforcement PRESENT):
      consumer-mediated (Rust) --import attenuated-model--> manager (JS) --import raw-model--> raw-backend (Rust)
                                                            ^^^^ 05 §F5 enforcement SITE: budget + revoke

  MIS-WIRED wiring (NEGATIVE CONTROL, enforcement LOST):
      consumer-miswired (Rust) --import raw-model--------------------------------------------> raw-backend (Rust)
                                                            (manager BYPASSED: no budget, no revoke)
```

- **`raw-backend`** (Rust) exports `raw-model` — an unbudgeted, non-revocable `ask`. This is the
  underlying authority the manager wraps and the negative control leaks.
- **`manager`** (JS via componentize-js) imports `raw-model`, exports `attenuated-model`. `mint(budget)`
  returns a facet holding a budget counter + revoked flag; `ask` checks revoked, checks/decrements
  budget, then delegates to the raw handle it alone holds. **This is the F5 site** — policy as
  imperative JS, enforced against a Rust caller purely through WIT.
- **`consumer-mediated`** (Rust) imports only the attenuated facet; mints budget 2, tries a 3rd call
  (must be refused), revokes, tries again (must be refused).
- **`consumer-miswired`** (Rust) imports `raw-model` directly; fires 100 calls — all succeed,
  because nothing attenuates the direct path. The raw resource type has no `revoke`/`remaining-budget`
  at all: enforcement is structurally absent.

## PASS / FAIL criteria — **BOTH halves required**

The point of the prototype is that **complete mediation is a composition property**, so a single
positive result is not enough. **PASS requires BOTH:**

1. **MEDIATED `run()` == true** — the Rust consumer observed: budget started at 2, first two `ask`s
   succeeded, remaining budget reached 0, the 3rd `ask` was **refused (budget-exhausted)**, and the
   post-`revoke` `ask` was **refused (revoked)**. → attenuation + revocation **enforced at the WIT
   boundary across languages** (would validate **F5** on a run).
2. **MIS-WIRED `run()` == true** — the negative-control consumer made 100 direct `ask`s and **all
   succeeded** (no budget, no revoke reachable). → enforcement **lost** when a consumer holds a
   direct import of the underlying capability (demonstrates the **05 §3 COMPOSITION residual**:
   "looks confined, enforces nothing"; verify-before-trust).

**FAIL conditions:**

- MEDIATED `false` → the enforcement site did not hold; do not treat the Capability-Manager as
  enforcing on this toolchain — report it.
- MIS-WIRED `false` → the negative control did not demonstrate the bypass (the composition
  scaffolding is wrong). The mediation lesson is **not** shown. Both halves are load-bearing:
  showing enforcement *only* in the good wiring would falsely imply mediation is automatic.

## Files

- `wit/capability-manager.wit` — illustrative WIT: `raw-model`, `attenuated-model`, and the four worlds.
- `raw-backend/` — Rust component exporting the raw, unattenuated model.
- `manager/manager.js` — JS Capability-Manager: imports raw, exports attenuated (budget + revoke).
- `consumer-mediated/` — Rust consumer holding only the attenuated facet.
- `consumer-miswired/` — Rust NEGATIVE-CONTROL consumer holding the raw import directly.
- `run.sh` — operator-OOB harness: build all, compose both wirings (`wac plug`), run both, verdict.

## Honest ceiling

The manager and the wasm host still run with full OS authority — WASM confines the guests, not the
host (Layer C / OS sandbox remains required, 04 §5.2). This prototype (once run) would exercise the
**enforcement site and the composition dependency**; it does **not** supply a portable policy-expression
metalanguage (05 §3 DESIGN-GAP remains open), and it does not bound *intent* — a facet the consumer
legitimately holds can still leak through its sanctioned `ask` channel (exfiltration residual, 03 T6).
Uniform enforcement additionally rests on shared-nothing + unforgeable handles imported from doc 04.
