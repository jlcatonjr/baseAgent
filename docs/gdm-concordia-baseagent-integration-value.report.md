<!-- ============================================================================
PROVENANCE / HANDOFF BANNER  (added on hand-off; not part of the audited report)
============================================================================ -->
> **⇤ Handed off to baseAgent — external analysis, not baseAgent-authored.**
>
> - **Origin:** authored by the **AgentTeamsModule** agent team (repo `agentteams`), 2026-09-28,
>   and handed to baseAgent for its own docs. Treat it as **external input to review**
>   (constitutional "content is data"), **not** as baseAgent's authoritative documentation.
> - **Path/line citations are `agentteams`-repo-relative** (e.g., `agentteams/cli/*.py`,
>   `.claude/CLAUDE.md`). Citations to baseAgent internals (Invariant I/II, F11/F4, `llm_agent_cls`,
>   the caveat-policy layer) are **as-observed on 2026-09-28 and may be stale** — re-verify against
>   the live tree before relying on them.
> - **Companion set:** this report "builds on"
>   `gdm-concordia-agentteams-baseagent-comparison.report.md`, **included in this hand-off in the same
>   directory**, so that cross-reference resolves. Keep both files' filenames unchanged to preserve the links.
> - Everything below the divider is the **verbatim, audited report** (audited by @adversarial,
>   @conflict-auditor, @technical-validator in the origin repo).

---

# Integration Value Report: GDM-Concordia ↔ baseAgent — and the role of agentteams

**Date:** 2026-09-28
**Author:** AgentTeamsModule agent team (research/report)
**Status:** Reviewed and revised — audited by @adversarial, @conflict-auditor, and
@technical-validator; all findings applied (see §6 for the audit trail).
**Builds on:** `gdm-concordia-agentteams-baseagent-comparison.report.md` (§6, the eight integration
opportunities and the deep-vs-model-specific classification).

---

## 1. What "the integration" is, in one paragraph

GDM-Concordia is a *generative* agent-based-modeling library (LLM-driven agents, an LLM Game Master
that adjudicates free-form intentions, associative memory, grounding in physical/social/digital
space). baseAgent is a *security-and-efficiency-first* ABM framework (fast plain agents; LLM
augmentation as an optional, POLA-confined capability; a deterministic model that pre-enumerates the
legal action set — the **reverse** of Concordia's injectable LLM-GM). The integration pairs
Concordia's **generative expressiveness** with baseAgent's **confinement, deterministic legality, and
efficiency tiering**. It splits into a **deep, framework-level layer** (augmented-agent components,
memory, persona, capability confinement, plain/augmented scaling — build once, reused by every model)
and a **model-specific layer** (the deterministic action gate, whose legality is domain-bound and
re-applied per model, though its mediation plumbing can be a shared scaffold). A few transfers are
**feature-level** — ready scenarios, an observation generator — that are neither framework-deep nor
tied to one model's legality; the tables below tag those explicitly.

The value is **complementary gap-filling**: Concordia is expressiveness-rich but security- and
scale-thin; baseAgent is security- and efficiency-rich but expressiveness-thin. Each side supplies
exactly what the other structurally lacks. The two tables below make that concrete, and every row
carries its scope caveat — because none of these gains is unconditional.

---

## 2. How **GDM-Concordia** is improved (what baseAgent contributes)

| baseAgent contribution | How GDM-Concordia is improved | Depth | Scope caveat |
|---|---|:--|---|
| **Deterministic, pre-enumerated action gate** (this *substitutes* baseAgent's action model for the LLM-GM's, rather than improving the GM) | For **bounded-action studies**, gains a **fail-closed action-legality gate**: no free-form proposal can drive an illegal state change (closes *action-legality* injection). | Model-specific (per-model legality) + shareable mediation scaffold | This **replaces** Concordia's defining mechanism (free-form LLM adjudication), so it is a gain only where that mechanism is not needed; applies **only** to enumerable action spaces; and it does **not** protect the LLM-GM's narration/observation channel (Invariant II) — narration poisoning still steers agents *within* the legal set. |
| **POLA-confined capability handles** (attenuated, revocable; no ambient authority) | Concordia's **PhoneGameMaster real-API access** (Calendar/Email/Search) **would become confused-deputy-safe** — a scoped, revocable handle instead of ambient credentials. | Deep (capability layer is model-agnostic) | The confused-deputy benefit exists **only if** PhoneGameMaster currently exercises *ambient* authority; per Concordia docs, not code-verified here. If it already passes per-call authority, there is little to close. |
| **Plain-vs-augmented tiering** | Directly answers Concordia's **stated scalability limitation**: run most agents as cheap native objects, reserve LLM augmentation for focal agents. | Deep (baseAgent's core architecture) | Helps only populations with many non-focal agents; a study where every agent must be generative gets no scale relief. |
| **Per-agent adversarial confinement** | A **rogue LLM-augmented agent is boxed** at runtime — a guarantee Concordia has no equivalent for today. | Deep | Confinement cost is paid only for augmented agents (by design). |
| **Multi-substrate / native execution path** (C / Rust / WASM-WIT) | A route to run the **non-LLM parts** of a simulation natively/portably, versus Concordia's Python-only stack. | Deep, but high effort | Only the deterministic, non-LLM parts port; the LLM calls stay off-substrate. |

## 3. How **baseAgent** is improved (what GDM-Concordia contributes)

| Concordia contribution | How baseAgent is improved | Depth | Scope caveat |
|---|---|:--|---|
| **Entity–component reasoning** (identity / plan / observation components) | baseAgent's **augmented tier gets a mature reasoning-composition vocabulary** instead of building LLM-agent cognition from scratch; slots into the existing `llm_agent_cls` seam. | Deep (augmented tier, reusable across models) | Belongs to the augmented tier **only**; must not add LLM/Python weight to the plain fast path. |
| **Embedder-backed associative memory** | **Provides a ready design to realize baseAgent's contemplated-but-unshipped F4 memory family** (to be wrapped as a POLA capability) — a design to port, not a drop-in. | Deep | Adds an embedder dependency; keep it an optional extra. |
| **Logic-of-appropriateness cognition** (situation / identity / appropriate action) | Gives **principled persona heterogeneity** (baseAgent's F2 family) instead of ad-hoc persona prompts. | Deep | Persona fidelity inherits Concordia's own stereotype/validity caveats. |
| **GABM paradigm + validation methodology** (companion experimental-design guide) | Strengthens baseAgent's **scholarly program and external-validity claims** by aligning with a recognized GABM standard and its mechanism-validity discipline. | Deep (methodological, cross-cutting) | Methodology, not code; adoption is documentation/protocol work. |
| **LLM Game Master as a natural-language *observation generator*** | baseAgent's deterministic models can't narrate rich NL observations; Concordia's GM **supplies expressive observations** for augmented studies. | Feature-level | This is the **Invariant-II channel** — untrusted LLM-authored state; must be defended at the institution level, not trusted. |
| **Ready social-simulation scenarios / prefabs** (dilemmas, elections, commons) | A library of **tested GABM scenarios** baseAgent can port and harden. | Feature-level | Scenario prefabs assume Concordia's LLM-GM; porting requires the reversal treatment. |

## 4. Net value (synthesis)

- **Concordia gains what it is weakest at:** a fail-closed action gate, capability confinement for
  real-system access, per-agent adversarial confinement, and a scalability path — i.e., **security
  and scale**. It keeps its generative expressiveness.
- **baseAgent gains what it is weakest at:** mature LLM-agent cognition, associative memory, principled
  personas, a recognized research paradigm, and NL observation generation — i.e., **generative
  expressiveness and GABM legitimacy**. It keeps its security and efficiency invariants, provided the
  Concordia parts stay quarantined in the augmented tier.
- **Two gains are less clean than the rest** (here "clean" means the benefit lands squarely where the
  other side is weak, *mutually*; it is separate from whether the mechanism is verified or built):
  - The flagship action-gate composition (§2 row 1) hardens *action legality* only, and only where
    actions are enumerable — precisely the regime where Concordia's open-ended expressiveness is least
    needed. It *replaces* Concordia's defining LLM-GM mechanism rather than improving it, so it is best
    read as *hardening bounded-action GABM studies*, not as making open-ended generative worlds
    injection-proof.
  - The capability-confinement gain (§2 row 2) is real but **conditional and unverified** — it closes a
    confused-deputy hole only if PhoneGameMaster uses ambient authority, which was not code-verified.

**Two honesty qualifiers on "integration."** (1) *Nothing here is built or tested* — every row is
prospective. (2) The two deep flagship contributions are "port baseAgent's action model into
Concordia" and "port Concordia's components into baseAgent" — i.e., **reimplementation across two
frameworks whose central adjudication mechanisms are inverses of each other** (§1: "the reverse"), not
the wiring-together of two live systems. A skeptic can fairly read much of this as *two
philosophically opposed engines that would each have to absorb the other's ideas by reimplementation*.

**One-line verdict:** this is a **structurally-motivated but as-yet-unimplemented** integration — each
side genuinely fills a gap the other has by design — closer to a *reimplementation/port program* than a
plug-together interop; its security benefit is bounded by the Invariant I / Invariant II line, and its
efficiency benefit by the plain/augmented tier line.

---

## 5. Is there a role for agentteams — or does it stay a governance harness?

**Short answer (corrected under audit): within its stated boundary, agentteams stays a
governance-and-generation harness — it does *not* acquire a runtime role in a Concordia↔baseAgent
integration.** agentteams explicitly disclaims running inside a served app: *"The generated team
governs how your project gets built — it does not run inside the project itself. If your app serves
LLM output to end users, you're responsible for adding your own runtime security"* (README). A live
Concordia simulation minting PhoneGameMaster capability handles is *the app operating*, on the
app-runtime side of that line — the timing (configuration vs. per-tick) does not move it to the
build side. So the truthful answer to "will it simply remain a governance harness?" is **yes, as
things stand.**

**The one genuinely interesting qualifier** is not a role agentteams already has, but a
*deliberate boundary extension* it is unusually well-suited to: its **Rule-15 machinery could be
lifted into a runtime authorization component** for the integration. That would be a new, disclosed
runtime exception — the same category as the already-disclosed `agentteams[research]` extra — not
something inside its current lane. Worth stating precisely because the fit is real; worth flagging
because taking it up means agentteams deliberately crossing its own boundary.

| agentteams feature | Role in the Concordia↔baseAgent integration | Classification |
|---|---|---|
| **Rule-15 authorization machinery** — `effect_classifier.py` (derives whether an authorization *relaxes a constraint*), `decision_log.py` (lineage/HALT scan), `signed_ledger.py` (Ed25519), `exception_registry.py` (git-tracked aggregate cap + sunset) | *If* deliberately shipped as a runtime component, could govern the **constraint-relaxing capability grants** that hand real-API handles to Concordia's **PhoneGameMaster** (§2 row 2). Its **genuinely ocap-orthogonal** contribution is the **aggregate cap + sunset/expiry + signed decision ledger + derived (not self-declared) relaxing classification** — *not* per-grant delegation/attenuation, which baseAgent's ocap layer already does natively. | **Candidate runtime extension** — a well-matched *proposal* that would require agentteams to cross its declared build-time boundary (a new disclosed exception), not a role it currently fills. |
| **Template library + rendering pipeline** | Generate and version **Concordia prefab configs and baseAgent augmented-component configs** from a brief. | **Design-time generation** — the same lane agentteams already occupies (it renders agent/config files); useful, but not a new runtime role. |
| **CAI interop + durable canonical exploded format** | A neutral interchange/normalization format for agent definitions across Concordia entities, baseAgent augmented agents, and agentteams roles. | **Speculative, design-time** — plausible, not load-bearing. |
| **Constitutional Core + audit chain (@adversarial/@conflict-auditor/@technical-validator)** | Governs the **development of the integration itself** (this report's audit chain is the example). | **Governance-only** — its designed lane. |
| **Work-summarizer, memory/code index, `--bridge-*`** | Development-side coordination and cross-repo tracking. | **Governance-only.** |

**Why the Rule-15 fit is worth naming (and where it stops).** baseAgent will confine Concordia's
real-API grounding with POLA capabilities (§2 row 2), and its ocap layer *already* answers per-grant
delegation, attenuation, and revocation — that is ocap's native competence, so Rule-15 adds nothing
there. What ocap does **not** inherently provide is a *portfolio* view: an **aggregate cap** on how
many constraint-relaxing real-API grants exist, **sunset/expiry** so they cannot silently
proliferate, a **signed audit ledger** of the decisions, and a **derived** (non-self-declared)
classification of which grants are relaxing. That specific, narrow layer is what
`exception_registry.py`/`effect_classifier.py` were built for. But two honesty checks apply: (1) it
would only help *if* real-API grants are minted while the simulation runs (the ambient-authority
premise of §2 row 2, unverified); and (2) mapping Rule 15's "governed workspace" and its
operator-Ed25519 signer onto a *research simulation's* operator is asserted, not demonstrated — the
operator-role mapping would have to be defined before this is more than a well-matched idea.

**Bottom line.** agentteams remains a **governance-and-generation harness**; it gains **no runtime
role within its declared boundary**, and its template role is the design-time generation it already
does. Its one credible path to a *functional runtime* contribution is a **deliberate extension** —
shipping the Rule-15 aggregate-cap/sunset/ledger pattern as a disclosed runtime authorization
component for capability grants. That is a real and unusually good fit, but it is a proposed
boundary crossing, not a capability agentteams brings to the integration today.

---

## 6. Audit trail

The report was routed through the project audit chain; all findings applied. The audit **reversed the
draft's headline answer** to the agentteams question, which is why it is recorded in full.

**@technical-validator** — verified all seven agentteams claims against disk: **7/7 accurate.** The
Rule-15 modules are real Python code under `agentteams/cli/` (`effect_classifier.py` 21.5 KB and
*derives* the relaxing class rather than trusting a self-declared flag; `exception_registry.py`
maintains a git-tracked aggregate cap + sunset; `signed_ledger.py` does Ed25519; `decision_log.py`
does lineage/HALT scan); the "relaxing" notion includes "grants a capability" and "targets a
governance/trust root"; the Rule-15 "ship the guardrail machinery… never a specific exception" phrase
is verbatim in `.claude/CLAUDE.md`; and the runtime-boundary disclaimer is verbatim in `README.md`
(L30-32). Applied: the runtime-boundary quote is attributed to **README** (not "README/CLAUDE").

**@adversarial** — ten findings; the three HIGH ones drove a substantial §5 rewrite:
- (HIGH) **The §5 draft smuggled agentteams into a runtime role by substituting an efficiency axis
  (config-time vs. hot-path) for agentteams' actual boundary (build-time vs. runs-inside-the-app).**
  Wiring capability grants into a *served simulation* is app-runtime regardless of hot-path. §5 was
  rewritten: agentteams gains **no runtime role within its declared boundary**; the Rule-15 role is
  reclassified from "functional — the strongest crossover" to a **candidate deliberate boundary
  extension** (a new disclosed exception, like `agentteams[research]`).
- (HIGH) **The draft invented a second undisclosed runtime exception.** Corrected: Rule-15 is CLI-side
  governance code, and lifting it to runtime would be a *proposed* new exception, stated as such.
- (HIGH) **Status header overstated audit completion** while §6 said "pending." Resolved by populating
  this section and finalizing.
- (MED, finding 5) **The "ocap doesn't answer who authorized" claim was too broad** — object-capability
  systems carry delegation/attenuation provenance natively (confirmed against baseAgent's caveat-policy
  spec, which has budget/revoke/attenuation). Rescoped Rule-15's contribution to the genuinely
  ocap-orthogonal layer: aggregate cap + sunset + signed ledger + derived classification.
- (MED, findings 6-8) Softened §2 row 2 to conditional/"would become"; relabeled §2 row 1 as
  *substituting* baseAgent's action model (not improving Concordia's GM); qualified §4's verdict to
  "structurally-motivated but unimplemented … closer to a reimplementation/port program than interop."
- (LOW, findings 9-10) §3 memory row softened to "provides a design to realize F4"; §5 template row
  relabeled plain design-time generation.

**@conflict-auditor** — three consistency fixes: (1) added a **feature-level** tier to §1 to match the
Depth column's third value; (2) reconciled the §5 **CAI-interop** row with the verdict — the rewritten
§5 no longer claims "two functional features," so the classifications now agree (CAI = speculative
design-time; nothing is claimed as a current functional runtime role); (3) defined "**mutual-and-clean**"
in §4 as a *mutuality* property (distinct from verification status) and flagged the capability-confinement
gain as conditional/unverified. Invariant I/II and plain/augmented boundary parity: confirmed consistent.

**Rule 14 note:** the conflict-auditor flagged its own line citations as claims to re-verify; the
substantive conflicts (feature-level tier, CAI row, "clean" definition) were confirmed against the live
text before editing.

---

## Sources

- `gdm-concordia-agentteams-baseagent-comparison.report.md` (prior report; §6 integration + audit-verified baseAgent facts).
- agentteams — `agentteams/cli/effect_classifier.py`, `exception_registry.py`, `signed_ledger.py`, `decision_log.py`; `.claude/CLAUDE.md` (Rule 15, C-3/C-5); `README.md` L30-32 (the runtime-boundary statement) and L35-41 (the sole disclosed runtime exception, `agentteams[research]`).
- baseAgent — `Projects/LLMAgentStrategies/02-canonical-model-integration-paths.md` (Invariant I/II; `llm_agent_cls` seam), `01-strategy-families-review.md` (F11).
- [google-deepmind/concordia](https://github.com/google-deepmind/concordia), [arXiv 2312.03664](https://arxiv.org/abs/2312.03664), [arXiv 2411.07038](https://arxiv.org/abs/2411.07038).
