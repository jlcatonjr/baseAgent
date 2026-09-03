# The agentteams + baseAgent Combined Stack

Prepared by: Claude Code (ResearchTeam main-analysis-expert / primary-producer roles, baseAgent)
Date: 2026-09-03
Status: **Phase-5 deliverable** (follow-on to 01–04). Extends the comparison from *agentteams alone*
to the *agentteams + baseAgent* stack. agentteams claims cite `01`; baseAgent claims are
`[INTERNAL]` grounded in `brief.json` and `Projects/CapabilityArchitecture/**` (paths given inline).

---

## 0. Why this document exists

The 01–04 comparison established a load-bearing distinction: **agentteams is a governance/generation
layer that emits configuration a host runtime enforces** — most of its security is `ND→host`
(declared/emitted; the host does the enforcing), and gap **G3** is that agentteams enforces almost
nothing at runtime by itself. The sandbox correction (D1.10) sharpened this: agentteams *emits* a
confinement boundary (Layer D) that *something else* enforces.

That "something else," in this repository, is **baseAgent**. baseAgent is not another agentic harness
competing with agentteams — it is the **runtime enforcement substrate** agentteams' emitted and
declared controls were designed to ride on. This document analyses the **stack**: what baseAgent
adds, which agentteams `ND` cells become genuinely enforced when composed with it, and what remains a
gap even for the combination.

## 1. What baseAgent is (grounded)

Per `brief.json` (`project_goal`): baseAgent is a **POLA-enforcing agent-based-modeling (ABM)
framework**, language-neutral across C, Rust, C++, Python, Julia, and hardened JavaScript
(Endo.js/SES). Its defining design choice:

- **Every agent is FIRST a plain object-oriented ABM object** (state + behavior, scheduled by the
  model, like NetLogo/MASON/MESA/Repast/Agents.jl). **LLM access and the Goose agentic harness are
  OPTIONAL, POLA-governed capabilities** an agent may be *endowed* with — "an augmentation of the
  agent class, never the base" (`brief.json`).
- **Confinement engages only for the augmented, assumed-adversarial tier.** "A plain agent runs
  native and fast with no LLM or adversarial-confinement overhead; per-agent confinement of a
  potentially adversarial LLM-augmented agent is a first-class requirement for the augmented case
  only" (`brief.json`). `03-architecture-spec.md` §2: "the confinement engages precisely *because* an
  agent" holds the LLM/harness capability.

So baseAgent is an **ABM host + a per-agent object-capability confinement substrate** for the subset
of agents that are LLM/Goose-augmented. That substrate is where enforcement lives.

## 2. baseAgent's four-layer confinement — the enforcement agentteams lacks

`Projects/CapabilityArchitecture/03-architecture-spec.md` §3 defines a four-layer model (verbatim
structure):

| Layer | Mechanism | Role | Whose |
|-------|-----------|------|-------|
| **A** | In-process ocap — Endo.js / SES `Compartment`, `lockdown()`, no ambient authority | **Enforcement** | baseAgent |
| **B** | Untrusted-code substrate — agent/LLM-authored code as a WASM/WASI component, no ambient authority | **Enforcement** | baseAgent |
| **C** | Goose outside-in OS/kernel boundary (**MANDATORY** for the augmented tier) | **Enforcement** | baseAgent (host) |
| **D** | `goose:sandbox` emission (the Seatbelt profile / config that supplies Layer C's boundary) | **Provenance / enabler** | **agentteams** (= D1.10) |

The spec is explicit (§3): **"The three inner layers (A, B, C) are enforcement; Layer D is
*provenance* — who authors the [boundary]."** This is the exact seam the sandbox correction turned on:
**agentteams owns Layer D (it *emits* the boundary); baseAgent owns Layers A/B/C (it *enforces*).**
Crediting agentteams with A/B would be the inverse error (03 §1 scope note).

**Consequence for the comparison.** agentteams' D1d score is `ND→host`. In the stack, the "host" that
turns that emitted Layer-D config into an enforced boundary **is baseAgent's Layer C** — plus Layers
A and B, which confine the *guest* (the LLM-authored code) that even an OS sandbox cannot reach
(§4.A: Layer A "confines *cooperative-language* authority… does not by itself confine native code…
those are Layers B and C"). The stack therefore supplies a *defense-in-depth* enforcement floor that
neither agentteams nor any single external runtime in 01–04 provides.

## 3. Which agentteams `ND` cells become enforced in the stack

Re-reading the 03 matrix through the stack (agentteams' declared/emitted control + baseAgent's
enforcement):

Every "+ baseAgent (designed)" value below is the **designed posture, not a proven running system**
— §4 records that Layers A/B are partly repositioned/BUILD-GATED, the Capability-Manager is unbuilt,
and Layer D is macOS-only and deny-test-UNVERIFIED. Read the column as "what the stack is *designed*
to enforce, pending a verify-before-trust deny test," not as observed behaviour.

| Cell | agentteams alone | + baseAgent (designed posture — see §4) | What baseAgent is designed to contribute |
|------|------------------|-------------|----------------------------|
| D1b/D2b per-agent capability limit | ND→host (`tools:` + P1/P3 profile) | **Enforced (designed; deny-test-pending)** | Layer A ocap + Layer B WASI attenuation are designed to deny un-granted authority at runtime (BUILD-GATED, §4) |
| D1d OS sandbox | ND→host (emits Seatbelt/Goose config, D1.10) | **Enforced by Layer C (designed; macOS-only, UNVERIFIED)** | baseAgent's mandatory Goose outside-in OS boundary is designed to execute the emitted config |
| D1.11 P2 signed/scoped/expiring grants | ND (adjacent-repo; "macaroon without guarantees") | **Partially enforced (design-spec)** | baseAgent `serve/store.py` is documented to persist revocations/budgets across restart (`test_revocation_persists_across_restart`, `docs/production-deployment-spec.md`); a durable revocation substrate — verify on the target build |
| D3e execution-durable state | Ag (coordination ledger only) | **Enforced (design-spec; verify-before-trust)** | baseAgent SQLite persistence + Lima-VM stop/start (per `docs/lima-vm-agentic-protocol.md` §15.1, a runbook: "state preserved… resumes from where you left off") are documented to provide execution-durability; not independently re-tested here |
| D1a content-is-data / injection | ND (declared) | **Reinforced (designed)** | confined augmented agents are designed not to exceed granted authority even if prompt-injected — the ocap floor is what would make the declared stance enforceable |

**Core finding: the stack is *designed* to close gap G3.** The controls agentteams could only
*declare* or *emit* are, in the stack, *intended to be runtime-enforced* by baseAgent's confinement
substrate — the configuration in which agentteams' governance is not merely convention. But per §4
this is a **designed, partly-wired, verify-before-trust posture**, not a deny-tested running system;
"closes G3" means "is architected to close G3," pending platform deny tests.

*(Grounding note: the SQLite/Lima persistence and P-model claims trace to `serve/store.py`,
`docs/production-deployment-spec.md`, `docs/lima-vm-agentic-protocol.md`, and
`03-architecture-spec.md` §8 — baseAgent's own tree. The P2 grant model's source of record is the
adjacent `agentteams` repo, so it carries `[INTERNAL, adjacent-repo]` weaker grounding, per D1.11.)*

## 4. What the stack still does NOT provide (honest residuals)

- **Execution tracing (D4e runtime spans).** Neither layer provides per-request span tracing like the
  OpenAI SDK's default UI; provenance ≠ execution traces.
- **Layer-D enforcement remains UNVERIFIED.** The Goose emission is macOS-only, has no pinnable tag,
  and enforcement is unproven until a platform deny test passes (D1.10). Layers A/B are, per the
  spec, partly repositioned/BUILD-GATED (`03-architecture-spec.md` §4.B.1 — "BUILD-GATED" here is
  shorthand for the spec's own status: its Capability-Manager confinement is "a design inference from
  a verified premise, not a verified fact," i.e. unbuilt/prototype) — so the *enforcement in this
  table is the designed model, not a fully
  deny-tested running system*. This is the same "verify-before-trust" discipline the sandbox fix used.
- **Cross-provider portability is stale (G2).** The framework-watch snapshot was 29 days overdue.
- **Maturity.** agentteams is `1.0.0rc6` with open remediation items (G1).

So the stack is the **strongest designed posture**, not a proven one; every enforcement claim above
is a design-and-wiring claim that a deny test on the target platform must still confirm.

## 5. The stack vs. the external runtimes (D1–D5 recap)

- The **Claude Agent SDK** enforces a strong runtime/OS floor *for the coding-assistant use case*
  (one trusted operator, deny-beats-bypass, OS sandbox). baseAgent enforces a floor *for a different
  use case*: **many simulated agents, a subset LLM/Goose-augmented and assumed adversarial**, each
  needing per-agent object-capability confinement inside an ABM — something no external runtime in
  01–04 targets.
- **LangGraph** owns durable graph *execution*; baseAgent's SQLite/VM persistence covers execution
  durability for its augmented tier, but via a different (ABM/VM) model, not a graph checkpointer.
- The stack's distinctive axis (its own D5) is **per-agent POLA confinement of adversarial agents at
  ABM scale with plain agents paying zero overhead** — the `brief.json` SECURE/EFFICIENT/FLEXIBLE
  claim. No surveyed system offers this; it is baseAgent's reason to exist, with agentteams supplying
  the governance and Layer-D provenance on top.

## 6. Synthesis

**agentteams + baseAgent is a layered whole**: agentteams generates the audited, role-specialized,
source-grounded *governance and infrastructure* (and emits the Layer-D confinement provenance);
baseAgent provides the *runtime object-capability enforcement* (Layers A/B/C), durable
revocation/budget state, and execution persistence that turn agentteams' declared controls into
enforced ones. The pairing is **designed to close** agentteams' central gap (G3, no runtime
enforcement) and its execution-durability gap (D3e) — pending the verify-before-trust deny tests §4
names. It does **not** add runtime execution tracing, and its
enforcement — while designed and partly wired — remains **verify-before-trust**: macOS-only,
untagged, BUILD-GATED in parts, and deny-test-UNVERIFIED. The usage decision — when agentteams alone
suffices and when the full stack is warranted — is developed in `06-usage-decision-guide.md`.
