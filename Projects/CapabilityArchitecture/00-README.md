# Capability Architecture — document map & synthesis

baseAgent's capability architecture, built up across a sequence of grounded design/investigation
documents. **All of it is design, specification, and *concept* prototypes — no shared language,
policy engine, port, or reference implementation of baseAgent has been built** (standing guardrail).
Every external claim carries a VERIFIED/UNVERIFIED flag; honest ceilings are named, not hidden.

## The architecture in one paragraph

baseAgent's `Agent` is **first a standard OOP agent-based-modeling object** (state + behavior),
like NetLogo/MASON/MESA; an **LLM + agentic harness is an OPTIONAL, POLA-governed capability an
agent may be *endowed* with — an augmentation, not the base** (`01`). This reconciles the three
goals: a **plain agent runs native/fast with no per-agent adversarial-confinement cost (efficient —
given its interactions stay off the mediated boundary; `01` §8)**; confinement engages
**only for agents holding the adversarial LLM capability (secure)**; capabilities are à-la-carte so
any mix of plain and augmented agents works (**flexible**). For the *augmented* case, baseAgent
confines the potentially-adversarial agent by making **object-capability / POLA discipline a
property of a language-neutral BOUNDARY**, so any language port inherits it. The
boundary is: **WIT interface contracts** (unforgeable `resource` handles, `own`/`borrow`) over the
**Canonical ABI** (≈ the C ABI), enforced at a **Capability-Manager** component that mediates every
capability call, with **attenuation/revocation policy** expressed (proposed) as **portable caveat
DATA** (macaroon/Biscuit lineage). Untrusted authored code is confined by **WASM/WASI** (Layer B,
the portable primary) and/or an **OS sandbox** (Layer C); rich in-process ocap for the JS anchor is
**Endo/SES** (Layer A). WASM is the *facilitator + interface metalanguage*, **not** the whole
metalanguage. Each target language (C, Rust, C++, Python, Julia, Endo-JS) binds via one of two
routes — native wasm component (Route W) or native + C-ABI FFI + OS confinement (Route C) —
preserving POLA via the boundary and low-level fidelity where the language is native.

## Document map

| Doc | Subject | One-line result |
|---|---|---|
| `01-agent-model-and-capability-augmentation.md` | **The agent model (foundational)** | **Base `Agent` = plain OOP object; LLM/harness = optional POLA-governed augmentation; augmentation is the efficiency/security tier boundary. Read first.** |
| `03-architecture-spec.md` | Four-layer confinement of the *augmented* agent (A/B/C/D) + §4.B.1 Capability-Manager | The confinement stack; layers are enforcement, D is provenance |
| `04-wasm-metalanguage-investigation.md` | Can WASM *be* the metalanguage? | **Verdict:** facilitator + partial *interface* metalanguage (WIT), not the whole thing; §3.5 names the attenuation/revocation "third axis" |
| `05-ses-wasm-composition-investigation.md` | SES-in-WASM × the Component Model | The **Capability-Manager (WIT-resource exporter) is the language-neutral *enforcement site*** (§F5) — a site, not a policy metalanguage |
| `06-policy-expression-layer-design.md` | How to express the policy portably | **Direction:** policy-as-portable-caveat-DATA; a *reduction* (N ports → 1 evaluator/host), not elimination |
| `07-caveat-policy-layer-spec.md` | Spec + roadmap for the caveat layer | Biscuit-grounded block/attenuation/revocation model; decision gate G1–G7; **proposal, not commitment** |
| `08-language-port-architecture.md` | Multi-language ports + POLA/low-level | The **spine + two routes + feature-preservation matrix**; POLA via the boundary, low-level per language |
| `09-julia-port-investigation.md` | Julia port | **Route-C-only** (VERIFIED-negative); near-native numeric hot-loop anchor, no Layer-B unforgeability |
| `10-handle-equivalence.md` | WIT `resource` ≟ SES facet ≟ OS fd | Equivalent at **one joint, leaks at six**; L4 (attenuation/revocation) is the axis of least equivalence |
| `11-abm-partitioning-analysis.md` | Confined-WASM ↔ fast-native boundary | Decision framework (no fabricated numbers); **D3 per-call caveat cost is orthogonal to the partition and can dominate** |
| `12-xs-wasm-ses-engine-investigation.md` | XS-in-wasm as a SES host | XS-in-wasm is browser/Emscripten only; **StarlingMonkey is the only in-component SES host today** (its SES support still UNVERIFIED) |
| `13-caveat-datalog-termination.md` | Caveat evaluator termination (G2) | Biscuit = positive Datalog with a **RunLimits fuel backstop, no decidability theorem**; pin a smaller fragment + prove/fuzz |
| `14-architecture-graphs-and-integration.md` | Directed graphs + integration report | Four directed graphs (planes, layers, capability flow, ports) + architectural choices across languages + security integration by level |
| `19-per-agent-confinement-for-in-guest-models.md` | Per-agent confinement when the model runs in one guest (D11) | **T0 (untrusted reply) needs attribution only; T1 (untrusted agent code) needs one instance per augmented agent with an instantiation-time decider grant (≈3.5 ms and the toolchain's initial linear memory per instance, node/V8, C/Rust); T2 needs a host-owned schedule** |

## Open questions these investigations CLOSED (back-references)

| Parent flag | Closed by |
|---|---|
| `04` §6.1.5 — three-way handle equivalence "owed" | `10` (one joint, six leaks) |
| `04` §2.5.5 / §6.1.4 — ABM partitioning open | `11` (decision framework; awaits empirical crossover numbers) |
| `05` §F4 — XS-in-wasm UNVERIFIED-2 | `12` (resolved negatively) |
| `07` §3 / §8 G2 — Datalog termination undocumented | `13` (fuel vs fragment; pinned-fragment recommendation) |
| `08` §4.5 / §8 — Julia native-wasm gap | `09` (confirmed Route-C-only) |

## What remains open (honestly)

- **Operator-gated (not agent-doable):** empirical validation — running the four+ concept
  prototypes in an unconfined env (feeds gates `07` §8 G1/G5, `08` §8, `11` crossover numbers);
  push/PR toolchain (git remote + `gh auth`); the go/no-go **decision gates** themselves.
- **Standing residuals (carried, never closed):** complete-mediation-required (a mis-wire enforces
  nothing — `05` §3); the caveat **fact-vocabulary** is per-host imperative code (`07` §5.2);
  cross-language evaluator **divergence** (`07` §5.1); **SES-on-StarlingMonkey UNVERIFIED** (`05`
  §F3, `12`); the **T6 exfiltration** ceiling — bounds authority, not intent (`03` §5.1); the caveat
  Datalog **head-binding/value-invention** hinge (`13`).
- **Genuinely un-started, by design:** the **behavioral** metalanguage (`04` §6.1.1); and the
  **build** of the policy layer / any port (all of the above is design + concept prototypes).

## Reading order
New readers: **`01` (the agent model — read first)** → `03` → `04` → `05` → `08` (the spine + ports), then `06`/`07` (policy), then `14` (graphs), then the
investigations `09`–`13` as needed. `references/bibliography.bib` is the shared source-of-record;
each doc's own References section carries its verbatim-quoted sources.
