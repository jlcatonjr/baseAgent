# A — Core ABM Engine — DEVELOPMENT PLAN

**Track A of the baseAgent development metaplan (`15-development-metaplan.md`). Builds the CORE ABM
ENGINE: the plain OOP `Agent` base (state + `step()`/behavior), the scheduler (tick/event ordering),
the environment/space, agent lifecycle (create/destroy), and the endowment hook (how an agent
receives its capabilities at construction — the seam Track B fills). This is FOUNDATIONAL: it depends
on nothing and everything else binds to it. Realizes `01` (the base agent model); native/fast tier
per `11`; portable per `08`.**

- **Component:** Capability Architecture / `development/A-core-abm-engine.plan.md`
- **Parent metaplan:** `15-development-metaplan.md` (Track A row; §2 dependency graph; §3 order; §4
  parallel-agent allocation)
- **Grounding docs:** `01` (plain base `Agent`, augmentation relation, honest ceilings), `11`
  (native/fast tier = the plain-agent path; Gate 0 trust discriminator), `08` (portable base object;
  invariant spine binding routes)
- **Date:** 2026-08-27
- **Status:** DEVELOPMENT PLAN (planning). **NOT A BUILD.** Ready-to-execute pending the build-gate
  (Step 0). No framework code is written by this document.

---

> ## ⚠ BUILD-GATE BANNER (read first)
> Writing this plan is design work. **Implementation (writing engine code) is GATED** and does NOT
> start on this document. Two gates stand before Track A builds (`15` §BUILD-GATE):
> 1. **Operator go.** The standing "no premature build of baseAgent" guardrail must be explicitly
>    lifted for Track A.
> 2. **Design gate.** Track A carries the **lightest** gate of any track — it is foundational and
>    least-blocked: it consumes no empirical crossover number (those bind `11`/`14`/D), and no
>    confinement-evidence gate (those bind C/D). Its only design prerequisite is that the base
>    `Agent` contract of `01` is stable (it is) and that the **endowment-hook seam** is shaped so
>    Track B can fill it without reworking the base (this plan's central design task, Step 3).
> Until the operator lifts the guardrail for Track A, this plan is a *ready-to-execute artifact*, not
> a running build. **Step 0 STOPS the track if the gate does not hold.**

---

## 1. Scope — what Track A builds

Track A realizes the **plain, OOP, fast** base of `01` §2 and the **native/fast tier** of `11`. It
builds exactly five things and no more:

1. **The base `Agent`** — an object with modeler-defined **state**, a **`step()`** (or event
   handlers) the scheduler invokes each tick, and an **endowment** (references granted at
   construction, nothing more). No LLM, no confinement machinery, no ambient authority.
2. **The scheduler** — tick/event ordering over a population of `step()`-bearing objects. Treats
   plain and (future) augmented agents identically: it sees objects with `step()` and does not care
   which hold a capability (`01` §6 "mixed populations, one scheduler").
3. **The environment / space** — the shared world agents read/act on (grid/patches, network, or
   continuous space) via **direct object references** (fast, unmediated — trusted; `01` §8).
4. **Agent lifecycle** — create/destroy: how the model instantiates an agent (with its endowment)
   and removes it, and how the scheduler's population tracks the change mid-run.
5. **The endowment hook** — the **construction-time seam** by which an agent receives its
   capabilities. For a plain agent the endowment is ordinary references (environment handle, specific
   neighbours, an RNG stream, a scratch cell). The hook is shaped so **Track B plugs the WIT/attenuated
   capability endowment into the SAME seam** without touching the base class. This is the single most
   load-bearing design decision in Track A (§4).

### Explicitly NOT in Track A (non-goals)
- **No capability model, WIT contracts, or Canonical-ABI binding** — that is Track B. Track A defines
  only the *seam shape* B binds to.
- **No Capability-Manager, confinement (Layer A/B/C), or LLM/Goose augmentation** — Track C.
- **No caveat-policy / attenuation / revocation** — Track D.
- **No reference implementation choice or port** — Track E. Track A's design must be *portable* (§5)
  but authors no port.
- **No runtime POLA enforcement for plain agents** — this is a deliberate non-goal, carried as an
  honest ceiling and a test obligation (§6, Step 6). Plain-agent POLA is **language discipline +
  trust, not a runtime boundary** (`01` §2, §8).

## 2. Dependencies and exports (the coordination contract)

Per `15` §4, each build agent publishes what it **exports** (consumers bind to it) and what it
**depends on** (announced before contract changes land).

### Depends on — NOTHING
Track A is **foundational** (`15` §2: "A is foundational — start first; everything binds to the base
`Agent`"). It consumes no other track's interface, no empirical number, and no confinement evidence.
This is why it goes first and is least-gated.

### Exports — the three interfaces B / C / E consume
| Export | Shape | Consumed by | Contract note |
|---|---|---|---|
| **`Agent` base** | state + `step()` + endowment field; no required capability | **B** (endows it), **C** (confines the augmented case), **E** (both reference impls instantiate it) | The base requires **no** capability; plain and augmented agents are constructed the same way, differing only in the endowment list (`01` §6). |
| **Scheduler** | tick/event ordering over `step()`-bearing objects; lifecycle-aware population | **C** (schedules augmented agents alongside plain), **E** (runs the ABM) | Scheduler is capability-blind: it never inspects an agent's endowment. |
| **Endowment hook** | the construction-time seam that hands an agent its references | **B** (plugs WIT `resource` / attenuated-native endowment in), **C**/**D** (mediated/attenuated handles arrive through it), **E** | **B publishes the WIT/endowment contract; A shapes the seam to receive it** (`15` §4 — the spine is the synchronization point). A→B is the first link of the contract chain. |

**Coordination:** on any change to these three exports, Track A's build agent SendMessages `main` +
the B/C/E build agents *before* the change lands (`15` §4 cross-agent messaging). The endowment hook
is co-designed with Track B (A shapes the seam, B publishes the capability contract that flows through
it); they must agree before either finalizes.

## 3. Success criteria (from `15` §6, the parts Track A owns)
- A base OOP `Agent` + scheduler **runs a plain ABM natively** — no LLM, no confinement overhead
  (`15` §6 bullet 1; `01` §2; `11` fast tier). This is the efficiency path, and Track A is where it
  is proven.
- The base `Agent` is shaped so an agent can later be **endowed without changing the base class**
  (`15` §6 bullet 2 sets this up; B/C deliver the endowment content — A delivers the seam).
- The base is **portable** — expressible in every target language of `08` (C/Rust/C++/Python/Julia/
  hardened-JS), i.e. it introduces no construct that a target-language port cannot honor (`08` §1,
  §4; `15` §6 bullet 3 is E's proof, but A must not block it).
- Every honest ceiling Track A touches is **discharged by a test or carried as an explicit known
  limit** (`15` §6 bullet 4; §7 here).

## 4. The endowment-hook seam (the central design task)

This is why Track A must be designed carefully rather than coded quickly. From `01` §2/§3/§6 and `08`
§1:

- **A plain agent's endowment is ordinary references** — environment handle, named neighbours, an RNG
  stream, a scratch cell. It is handed these **at construction** and can reach **nothing else** (no
  ambient authority, no global registry — `01` §2).
- **Adding an LLM (or any capability) is adding one row to the endowment** (`01` §3), NOT changing
  what kind of thing the agent is. Therefore the seam must accept, uniformly:
  - a plain object reference (Track A, native/fast, unmediated),
  - a WIT `resource` handle or attenuated native reference (Track B, Route W / Route C — `08` §3),
  - a mediated / attenuated / revocable capability (Tracks C/D) — arriving *through the same seam*.
- **The seam must not bake in the mediation.** A plain agent's endowment references are direct and
  fast (`01` §8: trusted inter-agent messaging and environment access are direct references, not
  Capability-Manager calls). The seam therefore carries *whatever handle it is given* and does not
  itself know about the Capability-Manager — that knowledge lives in Track C, on the handles B/C hand
  in. If A bakes mediation into the seam, the "plain agents pay nothing" efficiency claim breaks
  (`01` §8 honest ceiling; `11` §1 D3 orthogonality).

**Design output of this task:** a documented seam contract — "an agent receives an endowment record
at construction; the base treats each entry as an opaque handle it may invoke per the entry's own
discipline; the base adds no ambient discovery path" — precise enough that Track B can specify the
capability-endowment contract that flows through it. No code; a contract sketch.

## 5. Portability constraint (from `08`)

The base object must port to every target language of `08` (§4: C/Rust/C++/Python/Julia/hardened-JS).
Concretely, Track A's design must **not** introduce a construct that a target port cannot honor:
- No reliance on a language feature absent from a target anchor (e.g. no assumption of GC, nor of its
  absence; no assumption of native closures where the C port would need an explicit struct+fn-ptr).
- The `step()`/scheduler contract must express in the Canonical/C ABI shape the spine meets at (`08`
  §2) so E's Route-C ports (Julia, C) bind it without a managed runtime.
- The endowment seam must be expressible as either a Route-W imported `resource` set OR a Route-C
  attenuated-native reference set (`08` §3) — A designs the seam abstractly; E proves it in two
  languages. Track A does **not** author a port (that is E, and gated); it only avoids blocking one.

## 6. Honest ceilings carried as test obligations

Per `15` §4/§7 and `01` §8, honest ceilings become **test obligations or explicit known limits**, not
silent assumptions. Track A owns these:

- **T-A1 — Plain-agent POLA is discipline-not-boundary (the headline known-limit).** A plain native
  agent's grant-only POLA is **NOT runtime-enforced** — it rests on **language discipline + trust**
  (`01` §2). A native (Route-C) handle is a raw reference a malicious or memory-unsafe (C/C++) agent
  could forge or reach past (`08` §5 Route-C forgeability; `10` L1). The test obligation is **honesty,
  not enforcement**: a test/known-limit that *asserts the boundary is absent* — e.g. a documented
  case showing a buggy/hostile plain agent CAN reach past its endowment, proving the framework does
  **not** claim to catch it. A buggy plain agent is a **correctness** problem, not a caught
  confinement breach. This is an explicit **non-goal**, not a defect to fix in Track A.
- **T-A2 — "Plain agents pay nothing" holds only off the mediated boundary.** Test that plain inter-
  agent messaging and environment access run as **direct references**, not Capability-Manager calls
  (`01` §8). If a future integration routes everything through the boundary for uniformity, the
  efficiency claim weakens — so a test pins the plain path *off* the mediated route.
- **T-A3 — The base requires no capability.** Test that a plain agent constructs and runs with an
  empty/references-only endowment and no confinement machinery present (proves the tier boundary of
  `01` §5: plain → native, augmented → confined).
- **T-A4 — The seam accepts an endowment without base changes.** Test (once B exists) that plugging a
  capability endowment into the seam requires **no edit to the base `Agent` class** — the augmentation
  relation of `01` §6 realized as a regression guard on the base.
- **T-A5 — Portability smoke.** A design-conformance check that the base introduces no construct
  outside the `08` §2 spine shape (guards E from a late portability surprise).

Standard ABM correctness tests (deterministic scheduling under a fixed RNG seed, create/destroy
mid-run consistency, tick ordering) accompany these but are ordinary, not honesty ceilings.

## 7. Guardrail

**No framework code is written now.** This plan is ready-to-execute pending Step 0's gate. When the
gate lifts, Track A's build agent works in a git worktree (`15` §4 isolation), posts its exports to
`development/COORD.md` (or the status-file pattern), co-designs the endowment seam with Track B before
finalizing, and merges on green. Every honest ceiling above is carried as a test obligation or an
explicit known limit — not assumed away.

## 8. Step outline (see `A-core-abm-engine.steps.csv` for the executable rows)

0. **BUILD-GATE check** — operator go lifted for Track A? design gate holds? If not, **STOP**.
1. **Design: base `Agent` model** — state/`step()`/endowment field shape; portability-constrained.
2. **Design + contract: scheduler & environment** — tick/event ordering, space, capability-blindness.
3. **Design: the endowment-hook seam** — the B-facing seam contract (co-design with Track B).
4. **Define + publish exports** — `Agent` base + scheduler + endowment hook contracts to `COORD.md`;
   SendMessage B/C/E.
5. **Build: core engine** — base `Agent`, scheduler, environment, lifecycle (native/fast path).
6. **Build: the endowment seam** — the construction-time hook per the Step-3 contract (opaque-handle).
7. **Tests** — ordinary ABM correctness + the honesty obligations T-A1…T-A5 (esp. T-A1 as an explicit
   non-goal/known-limit).
8. **Close** — `@adversarial` + `@conflict-auditor` on remaining steps after each; work-summary on
   all-done (`15`; Constitutional Rules 9/10).

## 9. References
Internal: `15-development-metaplan.md`, `01-agent-model-and-capability-augmentation.md`,
`11-abm-partitioning-analysis.md`, `08-language-port-architecture.md`, `03`/`05` (the augmented tier
A stays clear of), `10` (Route-C handle forgeability for T-A1). Coordination:
`scratchpad/metaplan-coordination/status-devA.md` (this track's status for siblings). Bibliography:
`references/bibliography.bib`.

---

*End of Track A development plan. Designs and (gate-permitting) builds the plain OOP `Agent` base,
scheduler, environment, lifecycle, and endowment seam — the native/fast foundation everything binds
to. Depends on nothing; exports the base + scheduler + endowment hook that B/C/E consume. Carries the
"plain-agent POLA is discipline-not-boundary" honesty as an explicit non-goal and test obligation.
Writes no framework code — ready-to-execute pending the build-gate.*
