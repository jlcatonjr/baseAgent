# 15 — Development Metaplan: building the baseAgent framework

**Coordinates the feature-development plans that turn the design (docs `01`–`14`) into the framework
the brief names: a secure, efficient, flexible POLA-enforcing ABM framework — a base OOP agent with
LLM/harness as optional augmentation — with reference implementations (Endo.js baseline, C port) and
a generalized multi-language template.**

- **Component:** Capability Architecture / `15-development-metaplan.md`
- **Date:** 2026-08-27
- **Status:** DEVELOPMENT METAPLAN. **Build progress (2026-08-27):** operator lifted the gate for
  **A + B + G**; a runnable **Python reference of Tracks A + B** (`../../baseagent/`) is BUILT and
  validated in-session by **Track G** — three canonical POLA-structured models
  (Schelling, Sugarscape, zero-intelligence traders; `../../models/`) all reproduce their textbook
  emergent results (`pytest tests/` → 21 passed). Tracks **C, D** and the WASM/Endo.js/C
  realization of A/B/E remain **gated / operator-OOB** (toolchains blocked in-session). See the
  BUILD-GATE banner for the rest.

---

> ## ⚠ BUILD-GATE BANNER (read first)
> This metaplan and its component plans are **planning documents** — writing them is design work.
> **Actual implementation (writing framework code) is GATED** and does NOT start on this document
> alone. Two gates stand before any track builds:
> 1. **Operator go.** The standing "no premature build of baseAgent" guardrail (set when the WASM
>    investigation was requested) must be explicitly lifted — per track is fine.
> 2. **The design decision gates** the docs already define: caveat-policy build is gated on `07` §8
>    G1–G7 (esp. G2 termination) + empirical validation; the port/reference-impl choices consume the
>    `08`/`09` findings; several steps need the operator-OOB empirical runs (`11`, `14` — the live
>    Seatbelt sandbox blocks toolchain installs in-session).
> Until a track is cleared, its component plan is a *ready-to-execute* artifact, not a running build.

## 1. What is being built (grounded in `01`–`14` + brief)

The framework decomposes into five feature tracks plus a cross-cutting validation gate. The
architecture is already specified; these tracks are its *realization*.

| Track | Feature | Realizes | Build weight |
|---|---|---|---|
| **A** | **Core ABM engine** — plain OOP `Agent`, scheduler, environment, lifecycle | `01` (base agent) | foundational; native/fast; the efficiency path |
| **B** | **Capability model & spine** — WIT capability contracts, endowment mechanism, Canonical-ABI binding | `04`/`05`/`08` | medium; the language-neutral spine |
| **C** | **Capability-Manager & confinement** — enforcement site + Layer A/B/C wiring + LLM/Goose augmentation | `03`/`05`/`01` | heavy; the *augmented*-agent tier |
| **D** | **Caveat-policy layer** — attenuation/revocation via a pinned Datalog fragment | `06`/`07`/`13` | heavy; **gated on G2 + empirical** |
| **E** | **Reference implementations & ports** — Endo.js managed-ocap baseline, C bare-metal port, multi-language template | `08`/`09`/`10` + brief | heavy; per-anchor |
| **G** | **Empirical validation & tooling** (cross-cutting gate) — run the concept prototypes; WASM/biscuit toolchains; discharge the decision gates | `11`/`07` §8/`14` | operator-OOB |

## 2. Dependency graph

```
G (validation) ─ gates ─▶ D, and the confinement bits of C, E
A (core ABM, foundational)
        │ agents to endow
        ▼
B (capability model & spine)
        │ capabilities to mediate
        ▼
C (Capability-Manager & confinement) ──┐
        │                              │ augmented-agent path
        ▼                              ▼
D (caveat-policy, GATED) ◀── attenuates ── C
A + B ──▶ E (base/plain portability: Endo.js ‖ C, parallel once A/B stable)
C ──▶ E (augmented mediated conformance — needs C's Capability-Manager; C-gated, hence G-gated)
```

- **A is foundational** — start first; everything binds to the base `Agent`.
- **B needs A** (agents to endow with capabilities).
- **C needs B** (capabilities to mediate); C carries the LLM/Goose augmentation (the confined tier).
- **D needs C** and is **gated** on `07` §8 G2 (Datalog termination — `13`) + empirical validation (G).
- **E needs A+B**; the two reference implementations (Endo.js, C) can proceed **in parallel** once the
  base + spine are stable; they are also the *proof* that the spine is truly language-neutral.
- **G is cross-cutting** — it runs the prototypes and discharges the gates that D/C/E depend on.

## 3. Recommended execution order (when the build-gate is lifted)

1. **A — Core ABM engine** (foundational; unblocks all). Includes the plain-agent efficiency path.
2. **B — Capability model & spine** (after A). The WIT contracts + endowment mechanism.
3. **G — Empirical validation** (parallel with A/B; operator-OOB). Runs the prototypes, discharges
   G2/`08`/`11` gates — a prerequisite for C's confinement and D.
4. **C — Capability-Manager & confinement** (after B; needs G's confinement evidence).
5. **E — Reference implementations** (after A+B; Endo.js ‖ C in parallel; validates the spine).
6. **D — Caveat-policy layer** (after C **and** G2 discharged; the last, gated piece).

## 4. Parallel-agent implementation allocation (the execution model)

When a track is build-cleared, allocate it to a dedicated implementation agent (or a small team),
running in parallel where dependencies allow, coordinating so they do not desynchronize:

- **Isolation:** each build agent works in a **git worktree** (isolation: worktree) so parallel code
  edits do not collide; merge on green.
- **Coordination protocol — the seam is CO-DESIGNED, not "B-first" (audit fix 2026-08-27).** The
  earlier "B publishes first" framing was incoherent (A also claims to publish the endowment seam,
  and A's plan is upstream). Resolution: **A and B jointly design and FREEZE the endowment
  seam + WIT contract in one contract-first milestone, before either builds.** Division of ownership:
  **A owns the seam *mechanism*** (how an agent receives its endowment at construction); **B owns the
  contract *content*** (the WIT resources / endowment API that flow through the seam). The frozen
  seam is the synchronization point; A/C/D/E all bind to it (doc-08 §2 spine as the coordination
  interface). **The seam MUST abstract over two binding times** (audit — else A and B denote
  different things): **Route-W** endowment = the component `world`'s *imports*, wired at **link time**
  before the guest constructor runs; **Route-C/native** endowment = **constructor arguments** at
  runtime. `T-A4` ("endow without base changes") is discharged at *this joint A+B integration
  milestone*, not deferred into A's close.
- **Cross-agent messaging:** implementation agents SendMessage each other + `main` on contract
  changes and completed milestones. Chain: **A+B co-freeze the seam → C mediates it → D attenuates
  through C**; **E consumes A+B for the base/plain portability proof and C for the *augmented*
  mediated conformance**; **G (validation) feeds C, D, and E** (its confinement evidence gates all
  three).
- **Per-track gates:** each build agent's plan starts with its decision-gate check (does the operator
  go + the design gate hold?) and STOPS if not cleared.
- **Guardrail carried into build:** POLA at the boundary; augmented agents confined, plain agents
  native; honest ceilings (complete-mediation verify-before-trust, Route-C forgeability, etc.) become
  test obligations, not assumptions.

## 5. Component plans (this metaplan's children)

Each track has a component plan under `development/` (drafted next; audited with this metaplan):

- `development/A-core-abm-engine.plan.md`
- `development/B-capability-model-and-spine.plan.md`
- `development/C-capability-manager-and-confinement.plan.md`
- `development/D-caveat-policy-layer.plan.md`
- `development/E-reference-implementations-and-ports.plan.md`
- **Track G is not a code track but it IS a declared producer (audit fix).** Since C/D/E gate on
  "Track-G evidence present," G's deliverable is defined so "present" is not a subjective call. **G's
  artifact = a `development/G-validation-evidence.md` record** the operator produces out-of-band,
  containing, per gated claim: (i) which concept prototype was run (`prototypes/{wasi-preopen-denial,
  ses-lockdown-component,capability-manager-attenuation,caveat-policy-composition}/`), (ii) the
  captured transcript path (`tmp/prototypes/…`), and (iii) which gate it discharges — **G1**
  (cross-language enforcement, feeds C+D), the **Layer-B/Layer-C confinement evidence** (feeds C's
  wiring and E's confinement steps), and the **`11` crossover measurements** (feed the partitioning
  choices). A consumer track's step-0 gate is satisfied only when G's record marks the specific
  evidence it needs as captured. (Toolchain installs are sandbox-blocked in-session, so G runs
  operator-OOB — `07` §8 / `11` / `14`.)

## 6. Program-level success criteria
- A base OOP `Agent` + scheduler runs a plain ABM natively (no LLM, no confinement overhead).
- An agent can be *endowed* with an LLM/Goose capability (augmentation) that is mediated, attenuated,
  and revocable — and confined per the layer stack — without changing the base agent.
- Two reference implementations (Endo.js, C) bind the *same* WIT spine, proving language-neutrality.
- Every honest ceiling from `01`–`14` is discharged by a test or explicitly carried as a known limit.

## 7. Honest ceilings
- **This is a plan, not a build.** No framework code is written by this document or its children.
- **Gated tracks (D, confinement of C, E-confinement) depend on empirical validation** that is
  operator-OOB (the live sandbox blocks the toolchains in-session).
- **The behavioral metalanguage remains out of scope** (`04` §6.1.1) — the framework realizes the
  agent model + capability spine + confinement + (proposed) policy; a shared *behavioral* language is
  a separate, un-started question.

## 8. References
Internal: `00`–`14`, `brief.json`, the foundations metaplan
(`tmp/by-week/2026-W35/baseagent-hardening-and-foundations.metaplan.md`). Bibliography:
`references/bibliography.bib`.
