# C — Development Plan: Capability-Manager & confinement (incl. LLM/Goose augmentation)

**Builds the CAPABILITY-MANAGER — the sole-importer enforcement site that mediates every adversarial
capability call — plus the Layer A/B/C confinement wiring for AUGMENTED modeled agents, and the
LLM ("ask the model") + Goose-harness augmentation capabilities (the opt-in adversarial
endowments). This is the AUGMENTED-agent tier of `15-development-metaplan.md`; plain agents bypass
it entirely (`01`). PLANNING ONLY — no framework code is written by this document.**

- **Project:** baseAgent — a POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `development/C-capability-manager-and-confinement.plan.md`
- **Track:** C (heavy; the *augmented*-agent tier) — child of `15-development-metaplan.md`
- **Realizes:** `03-architecture-spec.md` (four-layer confinement A/B/C/D + §4.B.1 Capability-Manager),
  `05-ses-wasm-composition-investigation.md` (§F5 enforcement site, §3 complete-mediation residual),
  `01-agent-model-and-capability-augmentation.md` (§4 LLM augmentation), `14-…` §7 (integration by level)
- **Date:** 2026-08-27
- **Status:** DEVELOPMENT PLAN (planning). **BUILD-GATED** — see the banner. Ready-to-execute, not running.

---

> ## ⚠ BUILD-GATE BANNER (read first — this plan does NOT authorize a build)
> Writing this plan is design work and is permitted. **Writing framework code is GATED.** Track C
> may not start its first build step until BOTH gates below clear (metaplan §1 banner, §3 order item 4):
> 1. **Operator go.** The standing "no premature build of baseAgent" guardrail
>    (`scratchpad/metaplan-coordination/CONSTRAINTS.md` HARD STOP) must be explicitly lifted **for
>    Track C**. Per-track lift is fine.
> 2. **Track-G empirical confinement evidence.** C's confinement layers depend on Track G's
>    proof-of-denial prototypes and the operator-OOB verification runs (`03` §6.4, §9 item 5): the
>    `GOOSE_SANDBOX`-build verification, the Linux policy→seccomp/Landlock-argument translation, and
>    the SES-on-StarlingMonkey / ComponentizeJS-eval prototype results (`05` §4). Until G supplies
>    that evidence, C's Layer-A/B/C wiring rests on UNVERIFIED premises and must NOT be trusted as
>    enforcing.
> Step 0 is the gate check. If either gate is open, STOP at step 0, mark the plan
> `BLOCKED-BY-GATE`, and report to `main`. No code is written before step 0 passes.

---

## 1. Scope — what Track C builds (and what it does not)

Track C realizes the **augmented-agent tier**. Per `01`, an agent is a plain OOP object by default
(`01` §2); it becomes *augmented* — and pulled into the confined, assumed-adversarial tier — the
moment it is endowed with the **"ask the model" (LLM)** and/or **Goose-harness** capability (`01` §4,
`03` §1.1). Everything Track C builds engages **only for those augmented agents**. A model with a
million plain agents and a handful of augmented ones pays this cost only for the handful (`03` §1.1).

**In scope (Track C builds):**

1. **The Capability-Manager component** — the WIT-resource EXPORTER that is the *sole importer* of
   each adversarial backend (the model/LLM), implements every method of the exported capability
   `resource`, and is the **language-neutral site** where attenuation, budgeting, and revocation are
   applied uniformly for any importing component (C, Rust, JS) — `03` §4.B.1, `05` §F5, `14` §7.2/§7.3.
2. **Layer A/B/C confinement wiring** for augmented agents:
   - **Layer A (Endo/SES, JS anchor)** — agent as a SES `Compartment`, no ambient authority, model
     reachable only as an attenuated hardened facet (`03` §4.A). Optional inner reinforcement via the
     SES no-eval precompiled path (`05` §F3).
   - **Layer B (WASM/WASI substrate)** — agent-/LLM-authored code as a WASM component: no ambient
     authority, unforgeable handles, preopen-only filesystem, import-only syscalls (`03` §4.B).
   - **Layer C (OS sandbox)** — the Goose/native process confined outside-in: macOS Seatbelt
     (`sandbox-exec` + `sandbox.sb`, or the agentteams-emitted profile, Layer D) / Linux
     container+seccomp+Landlock+egress filter (`03` §4.C).
3. **The LLM and Goose augmentation capabilities** — the opt-in adversarial endowments, delivered as
   attenuated, confused-deputy-safe **handles** (never the model object) mediated by the
   Capability-Manager and confined by the layer stack (`01` §4, `03` §4.A/T2, `14` §7.2).
4. **The complete-mediation test suite** — the BUILD REQUIREMENT and its verify-before-trust proof:
   the mediated composition ENFORCES, and the mis-wired composition LOSES enforcement (the negative
   test) — `05` §3, `03` §6.4, `14` §8.

**Out of scope (owned elsewhere):**

- **The spine contract** (WIT capability contracts, `own`/`borrow` semantics, Canonical-ABI binding,
  the endowment mechanism) — **Track B owns and publishes it; Track C CONSUMES it, does not redefine
  it** (metaplan §4: "B publishes the WIT/endowment contract first; A/C/E/D consume it"). Any contract
  need C discovers is raised to Track B, not solved locally.
- **The caveat-policy layer** (attenuation/revocation expressed as portable caveat DATA, the pinned
  Datalog fragment) — **Track D**, which *attenuates through* the Capability-Manager site C builds and
  is itself gated on `07` §8 G2. Track C builds the enforcement **site and its call-time revoked-flag
  hook**; D supplies the policy DATA the site evaluates.
- **The plain-agent path, scheduler, environment** — **Track A** (the native/fast tier); plain agents
  never touch C's machinery (`01` §2, §8).
- **Reference implementations / ports** (Endo.js baseline, C port, multi-language template) — **Track E**.
- **Running the prototypes / toolchain installs** — **Track G** (operator-OOB; the live Seatbelt
  sandbox blocks in-session builds — metaplan §7).

## 2. Dependencies and exports (the coordination contract)

Per the metaplan §4 coordination protocol, Track C posts what it **depends on** and what it **exports**.

### 2.1 Depends on (consume; do not redefine)

| Dependency | From | What C consumes | Coordination |
|---|---|---|---|
| **Spine contract** — WIT `resource` handles, `own`/`borrow`, Canonical ABI, endowment mechanism | **Track B** | The interface C's Capability-Manager EXPORTS a `resource` against, and the `world` an augmented agent IMPORTS its capability from | Bind to B's published contract; SendMessage B before assuming any shape; contract changes announced before they land |
| **Empirical confinement evidence** — proof-of-denial prototype results; `GOOSE_SANDBOX`-build verification; Linux policy→seccomp/Landlock-argument translation; SES-on-StarlingMonkey + ComponentizeJS-eval results | **Track G** | The verify-before-trust evidence that Layers A/B/C actually enforce in the exact runtime/build in use | Gate 2 (step 0); C's layer-wiring steps STOP if G's evidence for that layer is absent |
| **Base `Agent` + construction/endowment call site** | **Track A** | Where an agent is endowed (augmented) at construction — the point C's capability handle is handed in | Augmentation adds one row to the endowment (`01` §3); A owns the constructor |
| **Layer-D emitted macOS boundary** (`goose:sandbox`) | **agentteams** (P1-1, `f932f15`, VERIFIED-LOCAL) | The emitted `sandbox.sb` + `verify_goose_sandbox_wiring` check-wiring analog for the macOS Layer-C path | Optimization, not a blocker; confirm provenance beyond local (`03` §9 item 6) before switching macOS agents onto it |

### 2.2 Exports (consumers bind to these)

| Export | What it is | Consumers |
|---|---|---|
| **`CapabilityManager` component** | The WIT-resource exporter / sole-importer enforcement site; implements every method of the exported capability `resource`; holds the call-time revoked-flag + budget hook | Track D (attenuates through it), Track E (reference impls wire the same site), every augmented agent (calls through it) |
| **`ask-the-model` (LLM) capability** | An attenuated, confused-deputy-safe WIT `resource` handle to "send a prompt, get a completion" — never the model object (`01` §4, `03` T2) | Any augmented agent's `world`; Track E ports |
| **`goose-harness` capability** | The agentic tool-use endowment, its native process confined outside-in by Layer C | Any augmented agent's `world`; Track E ports |
| **Layer A/B/C wiring recipes + the complete-mediation test suite** | The verified compositions (mediated enforces / mis-wire loses) and the layer instantiation wiring | Track E (binds the same spine, must pass the same tests), Track G (folds in prototype results) |

## 3. Build sequence (executes ONLY after step 0 clears both gates)

Order follows the task structure: gate → Capability-Manager → layer wiring (A→B→C) → augmentation
capability → complete-mediation tests → residual carry.

### Step 0 — BUILD-GATE check (blocks everything)
Verify **operator go for Track C** (guardrail lifted) **AND** Track-G empirical confinement evidence
present (per-layer). Also confirm Track B has published the spine contract C binds to. If any is
missing → STOP, mark `BLOCKED-BY-GATE`, report to `main`. No build proceeds past a failed gate.

### Steps 1–3 — The Capability-Manager (the enforcement site)
1. **Bind the exported capability `resource` to Track B's spine contract.** Define the
   `CapabilityManager` component as the EXPORTER of the model capability `resource` against B's
   published WIT interface — do not redefine the contract; consume it. Name the exported `ask` method
   and the `own`/`borrow` disposition of the handle.
2. **Implement the sole-importer mediation body.** The manager is the *only* component that imports
   the real backend; every consumer reaches the model only through the exported methods (opaque
   handle, all access through methods — `03` §4.B.1, `14` §7.2). Implement per-call mediation: a hook
   point for the caveat evaluation (Track D plugs in here) + the **call-time revoked-flag check**
   (revocation = refuse *future* calls, not mid-hold reclamation — `05` §3, `14` §7.3).
3. **Wire the budget/attenuation hook (site only, policy DATA deferred to D).** Provide the attenuation
   application point (bounded/weaker authority, budget decrement) as an interface Track D's caveat
   policy binds to; C builds the *site*, D supplies the *policy* (`03` §4.B.1: naming the site ≠
   supplying the metalanguage).

### Steps 4–6 — Layer A/B/C confinement wiring (augmented agents)
4. **Layer A (Endo/SES, JS anchor).** Wire each augmented JS agent as a SES `Compartment` with no
   ambient authority; expose the model **only** as an attenuated hardened facet (never the object —
   `03` §4.A, T2). Optional inner reinforcement via the SES no-eval precompiled path
   (`__syncModuleFunctor__`) — **conditioned on Track-G confirming SES-on-StarlingMonkey**, which is
   UNVERIFIED (`05` §F3); if G has not confirmed it, wire Layer A without the reinforcement and record
   the gap. Layer A is inner reinforcement, NOT the sole home of attenuation (relocated to the
   Capability-Manager — `03` §4.B.1).
5. **Layer B (WASM/WASI substrate).** Wire agent-/LLM-authored code as a WASM component: no ambient
   authority, unforgeable host-granted handles, filesystem via **preopens only**, syscalls
   **import-only** (`03` §4.B). This is the portable primary (does not rest on deprecated Seatbelt —
   `03` §6.3). Bind the manager's exported capability into the guest's `world` as an import.
6. **Layer C (OS sandbox, MANDATORY — confines the host the WASM can't).** Wire the Goose/native
   process boundary per platform (`03` §4.C):
   - **macOS:** switch to the **agentteams-emitted** `sandbox.sb` (Layer D, P1-1) — `deny file-write*`
     outside the scratch root; `deny file-read*` of credential stores **AND sibling/model scratch
     roots** (the sibling exclusion is easy to omit and essential — `03` §4.C.1, T4); **`deny
     network*` by default** with the egress proxy re-allowing the one sanctioned LLM endpoint. **First
     verify `GOOSE_SANDBOX` enforces in the exact Goose build** (`verify_goose_sandbox_wiring`) before
     trusting it (`03` §4.C, §6.2).
   - **Linux/Windows:** container + non-priv user + seccomp-bpf + Landlock (write-confine + sibling
     read-exclude) + egress filter; legitimate authority handed in as scoped `SCM_RIGHTS` fd-pass /
     WASI preopen, never regained ambient (`03` §4.C.2). Treat as **mechanism-grounded,
     wiring-unverified** until a Track-G proof-of-denial confirms the policy→argument translation.

### Steps 7–8 — LLM / Goose augmentation capability
7. **Deliver the `ask-the-model` (LLM) capability, confused-deputy-safe.** Endow an augmented agent
   with the attenuated handle (one row added to its endowment — `01` §3); the handle carries no write
   authority, no filesystem handle, no sibling reference (`03` §4.A). Verify structurally that calling
   `ask` cannot leak the model's authority back to the caller (`01` §4.1, `03` T2, `14` §7.2). Route
   every call through the Capability-Manager (step 2) — there is no direct import path (this IS the
   complete-mediation requirement, tested in step 9).
8. **Deliver the `goose-harness` capability under Layer C.** Endow the Goose (agentic tool-use)
   capability with its native process wrapped by the step-6 Layer-C boundary — Goose confines nothing
   itself (`03` §1.3). The harness runs with the layer-stack boundary imposed from outside, deny-network
   default, one sanctioned endpoint.

### Steps 9–10 — Complete-mediation tests (the BUILD REQUIREMENT + verify-before-trust)
9. **Positive: the mediated composition ENFORCES.** Test that under a composition where **no consumer
   holds a direct import of the model**, the manager mediates every call: attenuation/budget applies,
   call-time revocation denies future calls, the confused-deputy path (call model → inherit write
   authority) has no representation (`14` §7.2). Mirrors the three `03` §6.4 proof-of-denial checks:
   (a) SES Compartment reaches model only via facet, direct write unreachable; (b) WASM one-preopen,
   write-outside-preopen + un-imported syscall denied; (c) Goose-macOS: `GOOSE_SANDBOX` verified in
   build, then write-outside-root / sibling-scratch-read / raw-egress all denied.
10. **Negative: the MIS-WIRED composition LOSES enforcement (the mis-wire test).** Deliberately wire a
    composition that hands a consumer a **direct import of the model** and assert enforcement drops to
    zero — "looks confined, enforces nothing" (`05` §3, `03` §6.4/T5, `14` §8). This negative test is
    what makes **complete mediation a verify-per-composition obligation, not a construction guarantee**.
    Every real composition must pass step 9 AND be checked against the step-10 failure mode.

### Step 11 — Residual carry + honest-ceiling closeout
Record every residual as either a discharged test obligation or an explicitly carried known limit
(§4). Post the export contract (§2.2) as final for consumers; SendMessage `main` + Track D/E.

## 4. Residuals carried as test obligations / known limits (do NOT over-claim)

Per the metaplan §4 guardrail ("honest ceilings become test obligations, not assumptions") and
`03` §6 / `05` §3 / `14` §8:

| Residual | Nature | Discharge / carry |
|---|---|---|
| **Complete mediation required** (`05` §3, `14` §8) | BUILD REQUIREMENT + verify-before-trust | Steps 9 (enforces) + 10 (mis-wire loses). Never assumed; checked per composition. |
| **Host runs with OS authority** (`05` §3, `14` §7.4) | Known limit | Layer C MANDATORY (step 6); WASM confines guests, not the host. Documented, not closed. |
| **T6 — exfiltration through the one sanctioned LLM endpoint** (`03` §5.1, `05` §3) | Known limit — **BOUNDED, NOT CLOSED** | Bounded by egress-proxy DLP / rate / size / injection screening; the channel stays **open**. A "confined" claim means fs-confined + read-excluded + network-default-denied-to-one-endpoint — **never** "cannot exfiltrate." |
| **Route-C forgeability** (`01` §2, `14` §8) | Known limit — separate ceiling | Native Route-C handles are raw refs in a flat address space, forgeable; **complete mediation does not cure this**. Augmented Route-C agents rest on OS-mediation + sole-path (Layer C), not runtime unforgeability. Unforgeability is Route-W-only. |
| **Egress-proxy dependency** (`03` §6.2) | Known limit | Never claim egress-denied without verifying proxy on + deny-network default in force; proxy-absent → network-isolated (deny-all), not "one-endpoint-allowed." |
| **SES-on-StarlingMonkey / ComponentizeJS-eval UNVERIFIED** (`05` §F2/F3, §3) | Prototype target (Track G) | Layer-A reinforcement (step 4) conditioned on G's confirmation; wired without it + gap recorded if unconfirmed. |
| **`GOOSE_SANDBOX` build variance + Linux policy→argument translation** (`03` §6.4, §4.C.2) | Verify-before-trust | Step 6 verifies build enforcement first; Linux treated mechanism-grounded / wiring-unverified until a Track-G proof-of-denial confirms. |
| **P1-1 provenance beyond local** (`03` §9 item 6) | Verify-before-trust | Confirm released/tagged agentteams version + `verify_goose_sandbox_wiring` behavior against the actual Goose build before switching macOS agents to the emitted boundary. |
| **Policy-expression metalanguage still open** (`05` §3, `03` §4.B.1) | Known limit — relocated, not closed | C builds the enforcement SITE; the policy stays imperative code / Track-D caveat DATA. Naming the site ≠ supplying the metalanguage. |

## 5. Success criteria (Track C portion of metaplan §6)
- An augmented agent can be endowed with an LLM/Goose capability that is **mediated** (through the
  Capability-Manager), **attenuated + revocable** (via the Track-D site hook), and **confined** per
  Layers A/B/C — **without changing the base plain agent** (`01`, metaplan §6).
- The complete-mediation suite passes: mediated composition enforces (step 9) AND the mis-wire
  negative test demonstrates enforcement loss (step 10) — the verify-before-trust obligation is a
  running test, not an assumption.
- Every residual in §4 is a discharged test obligation or an explicitly carried, documented known limit.
- Plain agents are demonstrably untouched by any Track-C machinery (they never reach the boundary).

## 6. Honest ceilings for THIS plan
- **This is a plan, not a build.** No framework code is written by this document. The first build step
  (step 1) runs only after step 0 clears both gates.
- **Track C is confinement-gated on Track G** (operator-OOB empirical validation); several layer-wiring
  steps are ready-to-execute artifacts, not running builds, until G's evidence lands.
- **C consumes Track B's spine contract and Track D's caveat policy; it does not redefine either.** C
  builds the enforcement site + the confinement wiring + the augmentation capabilities — the *place*
  policy is enforced, not the policy-expression metalanguage (`05` §3).

## 7. References
Internal: `15-development-metaplan.md` (parent), `03-architecture-spec.md` (§3–§8, esp. §4.B.1),
`05-ses-wasm-composition-investigation.md` (§F5, §3), `01-agent-model-and-capability-augmentation.md`
(§4–§8), `14-architecture-graphs-and-integration.md` (§7). Sibling plans (drafted in parallel under
`development/`): `B-capability-model-and-spine.plan.md` (dependency — spine contract),
`D-caveat-policy-layer.plan.md` (consumer — attenuates through C's site),
`A-core-abm-engine.plan.md`, `E-reference-implementations-and-ports.plan.md`. Bibliography:
`references/bibliography.bib`.

---

*End of plan. Track C child of the development metaplan. BUILD-GATED — authors no framework code
(guardrail HARD STOP + BUILD-GATE banner). Ready-to-execute once operator go + Track-G evidence land.*
