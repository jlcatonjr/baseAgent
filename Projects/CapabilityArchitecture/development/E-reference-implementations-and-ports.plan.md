# E — Reference Implementations & Ports — DEVELOPMENT PLAN

**Track E of the baseAgent development metaplan (`15-development-metaplan.md`). Builds the TWO
REFERENCE IMPLEMENTATIONS the brief names plus the generalized multi-language template: (1) the
**Endo.js / SES managed-ocap baseline** (Route W, via componentize-js / StarlingMonkey); (2) the **C
bare-metal port** (Route C, via C-ABI FFI + Layer-C OS confinement); (3) the **generalized template**
both bind to — the proof that the invariant spine is language-neutral. Realizes `08` (two routes +
feature-preservation matrix), `09` (Julia Route-C-only gap), `10` (handle-equivalence leaks). The two
implementations CONSUME Track B's WIT contract; they do not redefine it. They can proceed IN PARALLEL
once Track A (base agent) and Track B (spine contract) are stable, and are themselves the PROOF that
the spine is truly portable.**

- **Component:** Capability Architecture / `development/E-reference-implementations-and-ports.plan.md`
- **Parent metaplan:** `15-development-metaplan.md` (Track E row; §2 dependency graph `A+B ──▶ E`; §3
  order step 5; §4 parallel-agent allocation)
- **Grounding docs:** `08` (invariant spine; two binding routes; per-language port; §5 feature-
  preservation matrix; §5/§7 Route-C forgeability + memory-unsafety ceilings), `09` (Julia Route-C-
  only, confirmed gap; the same route pattern for native no-ocap anchors), `10` (WIT `resource` ≟ SES
  facet ≟ OS fd — the one shared idea + six leaks; Leak 1 route-conditional unforgeability, Leak 4
  attenuation/revocation relocated to the exporter), `01` (the plain base `Agent` both impls
  instantiate; augmentation = one imported `resource` / one attenuated native ref), `05` §F2/F3 (SES-
  on-StarlingMonkey UNVERIFIED residual + the no-eval precompiled path), `05` §F5 (Capability-Manager
  exporter = the enforcement site both impls route mediated authority through), `brief.json`
  deliverable 4 ("Reference implementations (Endo.js baseline, C port) and a generalized multi-
  language template")
- **Date:** 2026-08-27
- **Status:** DEVELOPMENT PLAN (planning). **NOT A BUILD.** Ready-to-execute pending the build-gate
  (Step 0). No framework code is written by this document.

---

> ## ⚠ BUILD-GATE BANNER (read first)
> Writing this plan is design work. **Implementation (writing reference-implementation / port code) is
> GATED** and does NOT start on this document. Three conditions stand before Track E builds (`15`
> §BUILD-GATE, §2, §3):
> 1. **Operator go.** The standing "no premature build of baseAgent" guardrail (set when the WASM
>    investigation was requested) must be explicitly lifted **for Track E** (per-track is fine).
> 2. **Dependency gate — A + B stable.** E is `A+B ──▶ E` (`15` §2): it needs the base `Agent`
>    (Track A) to instantiate and Track B's **published, frozen WIT spine contract** to bind to. E
>    **consumes** that contract; it may not redefine it. If B's WIT world is not yet published/stable,
>    E STOPS — building against a moving contract desynchronizes the two impls.
> 3. **Confinement-evidence gate (operator-OOB).** The Layer-B (Endo.js/StarlingMonkey) and Layer-C
>    (C OS sandbox) confinement steps consume Track G's empirical evidence, and the toolchains
>    (componentize-js, clang/LLVM, Seatbelt/Landlock/Capsicum wiring) **cannot be installed in the
>    live sandbox** (`15` §7). Those steps are **operator-OOB**: ready-to-execute, run outside the
>    session, evidence carried back.
> Until all three hold, this plan is a *ready-to-execute artifact*, not a running build. **Step 0
> STOPS the track if the gate does not hold.**

---

## 1. Scope — what Track E builds

Track E realizes `brief.json` deliverable 4 and `15` §6 bullet 3 ("Two reference implementations
(Endo.js, C) bind the *same* WIT spine, proving language-neutrality"). It builds exactly three things:

1. **The Endo.js / SES managed-ocap baseline (Route W).** The **POLA-maximum** anchor (`08` §4.6). A
   JavaScript reference implementation of the base `Agent` (`01`) that compiles to a **WASM component**
   via **componentize-js / StarlingMonkey** (Route W — `08` §3; `05` §F1), targeting Track B's WIT
   world. Inside the component it uses **SES** (`lockdown()` + `harden()` + membranes/caretakers, Layer
   A — `03` §4.A) as inner reinforcement and as the reference implementation of *rich attenuation*.
   The LLM augmentation arrives as the imported `model-access` / `attenuated-model-access` `resource`
   (`01` §4; the `wit/ask-the-model.wit` sketch B will finalize). This is the **richest-attenuation
   exemplar**, not a hot loop (`08` §4.6).

2. **The C bare-metal port (Route C).** The **low-level-maximum** anchor (`08` §4.2). A C reference
   implementation of the same base `Agent`, compiled **natively** and bound to the spine through the
   **C ABI** that the Canonical ABI mirrors (Route C — `08` §3; `04` §2.3), confined **outside-in** by
   **Layer-C OS sandbox** (Seatbelt on macOS / Landlock+seccomp on Linux / Capsicum on FreeBSD — `03`
   §4.C). C has **no native ocap**: POLA is reconstructed at the boundary + Capability-Manager + OS
   (`08` §4.2, §5). The LLM augmentation arrives as an **attenuated native reference** across the C-ABI
   to the Capability-Manager (`08` §6; `01` §4). This is the **bare-metal / ABI reference point**.

3. **The generalized multi-language template.** The language-neutral **binding recipe** both impls are
   an instance of — extracted *after* both exist, so it is proven, not asserted: "bind the base
   `Agent` (`01`) to Track B's WIT world via **Route W** (native wasm component, where tooling exists)
   **or Route C** (native + C-ABI FFI + Layer-C confinement); route all adversarial-capability
   authority through the Capability-Manager exporter (`05` §F5); confine per the route's layer (`08`
   §5 matrix)." The template records **which cells each route fills** and **where each route's honesty
   ceiling bites** (`08` §5/§7). It notes that **Julia is Route-C-only** (`09`) and that
   **Python/C++/others follow the same route pattern** (`08` §4.3/§4.4) — the C impl *is* the Route-C
   template exemplar those inherit; the Endo.js impl *is* the Route-W exemplar.

### Explicitly NOT in Track E (non-goals)
- **No redefinition of the WIT spine contract.** E **consumes** Track B's published WIT world +
  Canonical-ABI binding + Capability-Manager site. If E finds the contract wanting, it files a
  contract-change request to B (`15` §4) — it does not fork the contract. This is the load-bearing
  coordination rule: **B publishes, E binds** (`15` §4 "B publishes the WIT/endowment contract first").
- **No base `Agent` model, scheduler, or endowment-seam design** — that is Track A. E *instantiates*
  A's base in two languages; it does not reshape it.
- **No Capability-Manager / caveat-policy authoring** — Tracks C/D own the enforcement site and the
  attenuation/revocation policy. E's impls are *consumers* that route mediated authority through the
  Capability-Manager exporter; they author no policy (`05` §F5; `09` §3.3 "Julia authors no policy").
- **No Julia port build.** `09` settles Julia as Route-C-only with a confirmed native-wasm gap; the
  template *documents* the Julia route, and the C impl is its Route-C exemplar, but **no Julia binding,
  wasm compile, or toolchain run** is authored here (`09` §7 guardrail). Same for Python/C++/Rust —
  named as template consumers, not built by Track E (Rust is Track B/C's TCB anchor, not E's).
- **No behavioral metalanguage.** Both impls export `step()` per the WIT world; the *behavior* behind
  `step()` is authored in the still-open behavioral metalanguage (`04` §6.1.1) — **out of scope**
  (`wit/ask-the-model.wit` header; `15` §7).

## 2. Dependencies and exports (the coordination contract)

Per `15` §4, each build agent publishes what it **exports** (consumers bind to it) and what it
**depends on** (announced before contract changes land).

### Depends on
| Dependency | From | What E consumes | Contract note |
|---|---|---|---|
| **`Agent` base + scheduler + endowment hook** | **Track A** | the plain OOP object both impls instantiate; the construction-time endowment seam an LLM `resource`/native-ref plugs into | E instantiates A's base in JS and in C; it does not modify the base (`01` §6; A-plan §2 exports). A→…→E. |
| **The WIT spine contract** | **Track B** | the **published, frozen** WIT world (the `modeled-agent` / `confined-modeled-agent` world of `wit/ask-the-model.wit`, finalized by B), the Canonical-ABI binding target (`08` §2) | **E binds; B owns.** Both impls target the *same* WIT world — that identity is what the conformance run (§4) proves. A contract change is B's to publish; E re-binds. |
| **Capability-Manager exporter interface** | **Track C** | the mediated `ask`/exporter that E's **augmented** conformance routes calls through | **E←C fix (audit 2026-08-27):** the base/plain portability proof needs only A+B, but the *augmented* mediated conformance (steps 6/10, T-E4) needs C's Capability-Manager (`05` §F5) — so E's augmented half is **C-gated (hence G-gated)**; only the plain/base half runs at the A+B gate. |
| **Confinement evidence (Layer B / Layer C)** | **Track G** (operator-OOB) | the empirical validation that componentize-js/StarlingMonkey confines the JS guest (Layer B) and that the OS sandbox denies the C process ambient authority (Layer C) | `15` §3/§7: G runs the prototypes; E's confinement steps consume the evidence. Toolchains are sandbox-blocked in-session. |

### Exports — the deliverables E produces
| Export | Shape | Consumed by | Contract note |
|---|---|---|---|
| **Endo.js/SES baseline** (Route W) | a WASM component instantiating the base `Agent`, targeting B's WIT world; SES inner reinforcement; imports the LLM `resource` | the brief (deliverable 4); the template (§1.3) as the **Route-W exemplar** | POLA-max anchor; carries the `05` §F2/F3 UNVERIFIED residual (§6 T-E1). |
| **C port** (Route C) | a native binary instantiating the base `Agent`, bound via C-ABI FFI, Layer-C-confined | the brief; the template as the **Route-C exemplar** (Julia/Python/C++ inherit the pattern) | Low-level-max anchor; carries the `08` §5/§7 forgeability + memory-unsafety ceilings (§6 T-E2/T-E3). |
| **Generalized multi-language template** | the documented binding recipe + per-route feature/ceiling map (`08` §5) | future ports (Julia `09`, Python, C++, Rust); the program (`15` §6 language-neutrality claim) | Extracted *after* both impls exist (§1.3) — proven, not asserted. Names Julia's Route-C-only gap. |
| **Cross-impl conformance suite** | one test suite both impls run against the **same** WIT world; both pass | the program (the portability *proof*); B (validates its contract binds two ways) | The empirical discharge of `08`'s "boundary" cells across two anchors (`08` §8 "validate the matrix's boundary cells empirically"). |

**Coordination:** the two impls are built by **parallel** agents in **separate git worktrees** (`15`
§4 isolation). Both post exports to `development/COORD.md` (or the status-file pattern). Neither impl
changes B's contract; if either needs a change, it SendMessages B + `main` *before* proceeding, and B
re-publishes for **both** (so they do not desynchronize). The two impls do **not** depend on each
other — only on A + B — which is exactly why they parallelize (`15` §2, §4).

## 3. Success criteria (from `15` §6, the parts Track E owns)
- **Two reference implementations bind the *same* WIT spine, proving language-neutrality** (`15` §6
  bullet 3 — the headline Track-E deliverable). The Endo.js baseline (Route W) and the C port (Route
  C) both target B's identical WIT world and both pass the cross-impl conformance suite (§4).
- **The template is generalized and proven** — extracted from two working impls that fill *different*
  cells of the `08` §5 matrix (Route W fills Layer-B unforgeability by construction; Route C fills it
  only via OS-mediation + sole-path), so the template captures the real route variation, not an
  idealized single case.
- **Every honest ceiling from `08`/`09`/`10`/`05` is discharged by a test or carried as an explicit
  known limit** (`15` §6 bullet 4; §6 here) — specifically Route-C forgeability, C memory-unsafety,
  the SES-on-StarlingMonkey UNVERIFIED residual, and Leak-4 (WIT has no in-language attenuation).
- **Augmentation ports like the spine, not as a special case** (`01` §6; `08` §6). A *plain* agent in
  either impl runs with no LLM/mediation; the *same* agent, once endowed with the LLM `resource`,
  inherits exactly its language row's confinement (`08` §5) — proven in both impls.

## 4. The cross-impl conformance suite (the portability proof)

This is Track E's distinctive contribution: **one WIT world, two anchors, both pass.** It is the
empirical discharge of the `08` §8 next-step ("validate the matrix's boundary cells empirically") and
the operational meaning of `15` §6's language-neutrality claim.

The suite is defined **before** either impl is built (§ Step 2), from B's WIT world + the per-anchor
ceilings, so both impls are built *to* a shared target rather than reconciled after the fact. It
asserts, against the **identical** `modeled-agent` / `confined-modeled-agent` world:

- **Same contract, both bind.** Both impls instantiate the base `Agent`, export `step()`, and import
  the `model-access` `resource` from the *same* WIT world without either impl altering it.
- **Plain path is free in both.** A plain agent (no LLM import) runs native/unmediated in each impl —
  the efficiency path (`01` §5, §8; `11` fast tier). No Capability-Manager call on the plain path.
- **Augmented path is mediated in both.** An LLM-endowed agent's `ask` routes through the Capability-
  Manager exporter (`05` §F5); a **miswired** composition (consumer handed the raw capability) is
  caught as "looks confined, enforces nothing" — the complete-mediation obligation, tested, not
  assumed (`05` §3; `08` §7; `10` Leak 2). The `prototypes/capability-manager-attenuation`
  mediated-vs-miswired pair is the template for this test.
- **The handle-equivalence leaks are honored, not papered over (`10`).** The suite must **not** assert
  that the two impls' handles are the *same kind* of unforgeable (Leak 1): Route-W (Endo.js) handles
  are engine-managed indices, unforgeable by construction; Route-C (C) handles are raw integers/
  pointers, **forgeable** — so the C impl's unforgeability is tested as a property of **OS mediation +
  sole-path**, never of the runtime (§6 T-E2). And neither impl may claim WIT gives attenuation/
  revocation in-language (Leak 4) — both route the third axis through the Capability-Manager exporter.

Per-anchor ceilings (§6) enter the suite as **test obligations**: each is either discharged by a
passing test or recorded as an explicit known limit carried into the template.

## 5. Parallelism and the route pattern (why two impls generalize to six languages)

The two impls are not arbitrary: they are the **two anchors** of `08` §6 (Rust and JS/Endo are named
the dual-axis and POLA anchors; here JS/Endo is the POLA-max Route-W anchor and C is the low-level-max
Route-C anchor). Together they instantiate **both binding routes**, which is why extracting a template
from exactly these two covers the rest of the matrix:

- **Route W (Endo.js exemplar)** — the pattern C/C++/C#/Go/Python/Rust/MoonBit reach when they compile
  to a component (`08` §3; `09` §2.1 language-support list). The Endo.js impl proves the Route-W half.
- **Route C (C exemplar)** — the pattern **Julia (Route-C-only, `09`)**, Python-native, C++-native,
  and any C-FFI language reach (`08` §3, §4.5). The C impl proves the Route-C half; **Julia inherits
  it directly** (`09` §3 designs Julia's binding as exactly this C-ABI/`ccall` → Capability-Manager →
  Layer-C shape), and its §5 forgeability strict-case is the C impl's ceiling seen at its sharpest.

So the template's generality is *earned*: two impls, two routes, and every other target language of
`08` §4 lands on one of the two routes the impls already exercised. The one documented gap the
template must name is **Julia's absence of Route W** (`09` verdict) — Route-C-only, no Layer-B
unforgeability, ever.

## 6. Honest ceilings carried as test obligations

Per `15` §4/§7, honest ceilings become **test obligations or explicit known limits**, not silent
assumptions. Track E owns these (each maps to a conformance-suite obligation, §4):

- **T-E1 — SES-on-StarlingMonkey is UNVERIFIED; the no-eval path is the packaging route (Endo.js).**
  `05` §F2: `lockdown()` taming StarlingMonkey's *added* host builtins (fetch, WASI event loop,
  Streams) is **PARTIAL/UNVERIFIED** — a prototype must confirm. `05` §F3: naïve `Compartment` use
  breaks if the runtime forbids `eval`, but SES ships the **no-eval precompiled path**
  (`__syncModuleFunctor__` instead of evaluating `__syncModuleProgram__`) — so the Endo.js impl **must
  use the precompiled-module path** and **must not** assume runtime `eval`. Test obligation: a
  lockdown-completeness check against the exact StarlingMonkey build's builtins, and a build that runs
  with `eval` disabled. Carried as UNVERIFIED until the operator-OOB prototype settles it (`05`
  residual UNVERIFIED-1, PARTIAL).
- **T-E2 — Route-C handles are forgeable; unforgeability rests on OS + sole-path (C).** `08` §5/§7;
  `10` Leak 1: on Route C the handle is a raw integer/pointer in a flat address space — a native
  consumer can rebuild/forge the underlying index. Test obligation: the C impl's unforgeability is
  asserted **only** as a property of (a) Layer-C keeping the process from reaching un-handed authority
  and (b) the Capability-Manager being the sole path — **never** as a runtime guarantee. A test that
  *demonstrates* a raw-pointer forge attempt is contained by the OS boundary (not by the runtime) is
  the honest form. (This is Julia's strict case too — `09` §5 — inherited by the template.)
- **T-E3 — C is memory-unsafe; the boundary holds, internal integrity is the guest's (C).** `08`
  §4.2/§7: the confinement boundary holds even though the guest's internal integrity does not (`04`
  §2.5.4). Test/known-limit: a documented case showing a memory-corrupt C agent is still bounded by
  Layer-C (the boundary), while its *internal* corruption is explicitly **not** the framework's to
  catch — an explicit known limit, not a defect to fix in Track E.
- **T-E4 — Complete mediation is required, not automatic (both impls).** `05` §3; `08` §7; `10` Leak
  2: every "boundary" cell binds only if the composition denies each consumer a direct path to the
  underlying capability; a mis-wire drops the floor to **zero**. Test obligation: the mediated-vs-
  miswired pair (§4) runs in **both** impls — the miswired case must be *caught*, proving the claim is
  verify-before-trust, not by construction. Sharper for the C impl (no Layer-B backstop — `09` §4).
- **T-E5 — WIT carries no in-language attenuation/revocation (both impls).** `10` Leak 4: the third
  axis is **relocated to the Capability-Manager exporter**, not supplied by the WIT `resource`. Test
  obligation: neither impl may implement attenuation/revocation as a WIT-type property; both route it
  through the exporter (the Endo.js impl *additionally* demonstrates SES-native membranes as inner
  reinforcement — richer, but JS-internal, not inherited by the C sibling: `05` §F5; `08` §4.6).
- **T-E6 — Native anchors need Layer C, mandatory (C / the Route-C template).** `08` §7; `09` §7: the
  C process carries full ambient OS authority until the Layer-C sandbox denies it — WASM confines the
  guest, not the host. Test obligation: the C impl fails closed if Layer-C (Seatbelt/Landlock/
  Capsicum) is not verified active (`03` §4.C fail-closed pattern) — for the Route-C template this is
  load-bearing, since Route-C languages have no Layer-B backstop.
- **T-E7 — Managed anchors are not hot loops (Endo.js).** `08` §4.6/§7; `05` §F6: the ~8 MB embedded
  StarlingMonkey engine per JS component means the Endo.js baseline is the *rich-attenuation* exemplar,
  **not** a per-agent hot loop. Known limit carried into the template: do not put every ABM agent in
  its own JS component (`05` §F6 partitioning).

## 7. Guardrail

**No framework code, no port, no binding, no engine, and no toolchain run is authored now.** This plan
is ready-to-execute pending Step 0's three-part gate. When the gate lifts, the two impls' build agents
work in **separate git worktrees** (`15` §4 isolation), **consume B's published WIT contract without
redefining it**, post exports to `development/COORD.md`, and merge on green. The confinement steps are
**operator-OOB** (sandbox blocks the toolchains — `15` §7). Every honest ceiling above is carried as a
test obligation or an explicit known limit — not assumed away. Bibliography is not edited by this plan.

## 8. Step outline (see `E-reference-implementations-and-ports.steps.csv` for the executable rows)

0. **BUILD-GATE check** — operator go for Track E? A + B stable (B's WIT world published/frozen)?
   confinement toolchains available or routed operator-OOB? If not, **STOP**.
1. **Bind to B's spine contract** — consume B's published WIT world + Canonical-ABI target +
   Capability-Manager interface; confirm E binds, does not redefine; publish E's dependency posture.
2. **Define the cross-impl conformance suite** — the shared target (same WIT world + per-anchor
   ceilings T-E1…T-E7) both impls will pass; defined *before* either impl is built.
3–6. **Endo.js/SES baseline (Route W)** — [parallel branch] scaffold componentize-js/StarlingMonkey to
   B's world; instantiate the base `Agent` + `step()`; SES inner reinforcement via the **no-eval
   precompiled path** (T-E1); import the LLM `resource`; Endo.js test obligations (T-E1, T-E4, T-E5,
   T-E7).
7–10. **C port (Route C)** — [parallel branch] scaffold clang/LLVM + C-ABI shim to the Capability-
   Manager; instantiate the base `Agent` + `step()` (native/fast); Layer-C OS confinement wiring
   (Seatbelt/Landlock/Capsicum, fail-closed); attenuated native LLM reference; C test obligations
   (T-E2, T-E3, T-E4, T-E5, T-E6).
11. **Extract the generalized template** — factor the language-neutral binding recipe from the two
   working impls; map each route to `08` §5 cells; name the Julia Route-C-only gap (`09`) + the
   Python/C++/others same-route pattern.
12. **Cross-impl conformance run** — both impls against the *same* WIT world; both pass; per-anchor
   ceilings discharged or recorded as known limits (operator-OOB where toolchain-blocked).
13. **Close** — `@adversarial` + `@conflict-auditor` on remaining steps after each; work-summary on
   all-done (`15`; Constitutional Rules 9/10).

## 9. References
Internal: `15-development-metaplan.md`, `08-language-port-architecture.md` (routes, §5 matrix, §5/§7
ceilings), `09-julia-port-investigation.md` (Route-C-only gap; the Route-C binding template Julia
inherits), `10-handle-equivalence.md` (Leak 1 route-conditional unforgeability, Leak 2 mis-wire
surface, Leak 4 attenuation relocated to exporter), `01-agent-model-and-capability-augmentation.md`
(the base `Agent` both impls instantiate; augmentation = one imported `resource`/native ref), `05`
§F2/F3 (SES-on-StarlingMonkey UNVERIFIED + no-eval precompiled path), `05` §F5 (Capability-Manager
exporter enforcement site), `04` §2.3 (Canonical ABI = C-ABI analogue), `03` §4.A/§4.C (Layer A
SES / Layer C OS sandbox), `A-core-abm-engine.plan.md` (the base E instantiates),
`wit/ask-the-model.wit` (the illustrative WIT world B finalizes),
`prototypes/capability-manager-attenuation` (the mediated-vs-miswired conformance template). Sibling
depends: Track B (the WIT contract), Track A (the base), Track G (confinement evidence, operator-OOB).
Coordination: `scratchpad/metaplan-coordination/status-devE.md`. Bibliography:
`references/bibliography.bib` (not edited by this plan).

---

*End of Track E development plan. Designs and (gate-permitting) builds the two reference
implementations the brief names — the Endo.js/SES managed-ocap baseline (Route W) and the C bare-metal
port (Route C) — plus the generalized multi-language template both bind to, proving the spine is
language-neutral. Depends on Track A (base agent) and Track B (WIT spine contract, consumed not
redefined); the two impls parallelize once A+B are stable; exports the two impls + the template + the
cross-impl conformance suite. Carries the SES-on-StarlingMonkey UNVERIFIED residual, the no-eval
precompiled path, Route-C handle forgeability, and C memory-unsafety as test obligations. Writes no
framework code, port, or toolchain run — ready-to-execute pending the build-gate.*
