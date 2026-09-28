# Tier A Implementation Plan — Quick / Unblocking (baseAgent × Concordia integration)

**Date:** 2026-09-28 · **Author:** baseAgent (Claude, Opus 4.8) · **Status:** Plan for operator review.
**Parent:** `docs/baseagent-concordia-agentteams-model-development.report.md` §5 Tier A.
**Governance:** each cell below opens its own Rule-9 plan + `steps.csv` before implementation.
**Audit:** @technical-validator (seams/cells confirmed vs disk), @adversarial (no HIGH; A-1 tier-exemption
and the A-2 per-model informed-control dependency clarified), @conflict-auditor (parity with parent §5) —
all findings applied.

Tier A = **cheap, unblocking, no new subsystem.** Every item reuses an existing, tested seam
(`llm_agent_cls`, `request_choice`/`request_value`, the battery's `prompt_regime` toggle) and is
prompt/config-level or pure-economics work. Nothing here touches the plain fast path.

---

## Non-negotiable constraint conformance

| Constraint (from parent §5) | How Tier A conforms |
|---|---|
| **Augmented tier only, Python-first** | A-2/A-3 are Python, augmented-tier. A-1 is **exempt** — it is a plain-tier, non-Concordia *validation* class (the GD/ZIP control), not an augmentation; the constraint governs Concordia integrations. A-1 **adds** a new plain class (`GDTrader`/`ZIPTrader`) to `models/zi_traders.py`; it does **not modify** the existing plain fast path or the native ports. |
| **Bounded, parseable choice only into the action gate** | A-2 conditions the *prompt*; A-3 discretizes effort onto a bounded grid; neither feeds a free-form proposal to the gate. Invariant I stays intact (strongest on discrete sets). |
| **Resolve licensing before vendoring** | Tier A vendors *no* Concordia code — it ports persona *designs* only. Safe even pre-license; with Apache-2.0 adopted (see license report), the designs may be reused directly. |
| **S4 validity gate** | A-1 builds the informed control the gate requires; A-2/A-3 report RAN→MOVED→WHY across ≥6 seeds. |
| **Live-LLM spend discipline** | A-1 is zero-spend. A-2/A-3 live runs route through `experiments/live/run-live.sh` with `--budget`. |

---

## Research grounding (updated 2026-09-28)

Grounded by the research project **`Projects/IntegrationTierA-PersonasAndInformedControls/`** (10 verified
sources; audit chain clean — anti-fabrication passed, no HIGH adversarial findings). Findings that refine
this plan:

- **A-1 metric confirmed and sharpened.** Gode and Sunder's (1993) ZI-market efficiency is *schedule-
  dependent* (degrades under asymmetric schedules — Cliff and Bruten 1997), so allocative efficiency is a
  poor discriminator; Smith's (1962) coefficient of convergence **α** (lower-is-better) is the right
  metric. The informed control must be a *literature-faithful* Gjerstad–Dickhaut belief rule / ZIP
  Widrow–Hoff margin rule — fidelity is real effort, gated by a hollow-check, not cosmetic.
- **A-2 carries a newly explicit validity caveat.** Argyle et al.'s (2023) "silicon-sampling" fidelity was
  demonstrated on *survey/attitudinal* response distributions, **not** economic/behavioral action
  divergence. That personas produce genuine *behavioral* heterogeneity in a market/firm setting is
  **baseAgent's inference, not a granted result** — the inter-persona-variance gate must *establish* it,
  and the Wu et al. (2025) "average-persona" collapse (worsened per Larooij and Törnberg 2025) is the
  binding risk. Pre-register the variance gate; a persona set that does not diverge is a null, not an
  effect. This makes A-2's real cost *validation design*, not code.
- **A-3 grounded** in Axtell (1999) free-riding/effort-collapse: the bounded effort grid probes exactly
  the mechanism the literature identifies.
- **Licensing note:** Apache-2.0 is now adopted, so A-2 may reuse Concordia prefab persona content
  directly (not only port the design).

---

## A-1 · Pay off the ZI informed control (GD/ZIP) — the keystone

- **Goal.** Build the non-LLM **informed adaptive trader** (Gjerstad–Dickhaut / ZIP) that the S4 WHY gate
  requires for every ZI cognition claim. Today it is "still OWED" (`04-mechanism-validity-protocol.md`),
  so **no ZI result can clear WHY** — this blocks the entire ZI column.
- **Existing seam.** `models/zi_traders.py` (`Market`, `MarketHandle`, `ZITrader.step`); the S4 harness
  `augment/validity.py` already accepts an informed control slot (`beats_informed`).
- **What to build.** A `GDTrader`/`ZIPTrader` subclass posting an *adaptive* no-loss price from public
  market state (best bid/ask, recent fills), wired as the informed control. No LLM, no spend.
- **Critical metric.** Discriminate on **price convergence — Smith's α (lower is better) / RMSD-from-CE**,
  **not** allocative efficiency. On the symmetric/linear A-1 schedule (CE=105, q*=10) ZI-C efficiency is
  ~99% with no headroom (Gode and Sunder 1993); note that this efficiency is *schedule-dependent* and
  degrades under asymmetric supply/demand (Cliff and Bruten 1997) — which is itself the reason α, not
  efficiency, is the discriminating metric. `higher_is_better=False`.
- **Effort.** Low–medium — wiring is trivial, but a *literature-faithful* Gjerstad–Dickhaut belief-update
  rule is nontrivial (see Risk); budget for getting the rule right, not just the plumbing.
  **Dependencies.** None. **Spend.** Zero.
- **Done when.** The GD/ZIP control runs, is registered as the ZI informed control, and a stub ZI-W1
  run reports a WHY verdict against it across ≥6 seeds.
- **Risk.** Getting the GD/ZIP update rule faithful to the literature; mitigate by citing the source rule
  and unit-testing convergence on the known linear demand/supply schedule (CE=105, q*=10).

## A-2 · F2 persona axis on SCH-W3 / SUG-W3 / AX-W3

- **Goal.** Realize the three `build`-status persona-composition cells: do minority persona compositions
  tip a macro outcome? (SCH-W3 integration-seeking movers → tipping; SUG-W3 hoarding vs satisficing →
  wealth tail; AX-W3 founder/free-rider/cooperator → firm-size regime.) F2 is the parent report's
  **highest-ROI** climb.
- **Existing seam.** The `llm_agent_cls` + `request_choice` per-agent seam (all four models); the battery's
  two-regime toggle in `experiments/battery/paid_cell.mjs` (`prompt_regime`) is the exact pattern to mirror.
- **What to build.** (1) A **persona prefix** on the existing described-index prompt, sourced from
  Concordia's **logic-of-appropriateness** vocabulary (situation/identity/appropriate-action) — a *design*
  port, not vendored code. (2) A new **`persona_regime`** result field so persona vs no-persona is measured
  **same-path** (parallel to `prompt_regime`). (3) Registry rows already exist (SCH-W3/SUG-W3/AX-W3).
- **Effort.** Low–medium for the persona plumbing (prompt + one result field + persona content), **plus a
  per-model informed control** (see the dependency note). **Dependencies.** A hidden one: the S4 WHY gate
  needs a **mechanical composition-matched mover** for *each* of SCH/SUG/AX. A-1 supplies only the *ZI*
  control; unless the SCH/SUG/AX informed controls already exist, they are (like ZI's) plausibly still
  owed and must be built as part of A-2 — confirm on record before scoping. **Spend.** Live-LLM, budgeted
  per tier.
- **Done when.** Each of the three cells runs both regimes across ≥6 seeds and reports an S4 verdict
  against its per-model composition-matched informed control (not just vs random).
- **Risk — the binding one.** The **Wu et al. 2025 "average persona" homogeneity failure**: persona
  variation that collapses to a single voice is *worse* than none. Mitigate by measuring inter-persona
  behavioral variance as a **pre-registered gate** — if personas do not actually diverge, the cell reports
  a null on homogeneity, not a persona effect. **Planning insight:** Tier A's real cost is *validation
  design*, not code.

## A-3 · Axtell AX-W1b — bounded effort grid

- **Goal.** Extend `LLMFirmAgent` (today FIRM-CHOICE-ONLY) so the LLM may also *deviate effort* over a
  **bounded, discretized grid**, enabling the "anticipate free-riding" question, while keeping Invariant I
  via discretization (no continuous-range escape).
- **Existing seam.** `models/axtell_firms.py` `LLMFirmAgent` (class ~:332) via the `AxtellModel`
  `llm_agent_cls` seam (:395/:415/:448) + `request_choice`; the golden-section best-response stays
  available as the informed control.
- **What to build.** An effort grid (e.g. deciles of [0,1]) offered as a `request_choice` option set; the
  committed action remains a host-enumerated `(firm, effort)` pair.
- **Effort.** Low (named deferred variant, `axtell_firms.py:340`). **Dependencies.** None. **Spend.**
  Budgeted live-LLM.
- **Done when.** AX-W1b runs across ≥6 seeds; S4 WHY control = the golden-section best-response effort.
- **Risk.** The continuous→grid discretization must be coarse enough to keep Invariant I meaningful yet
  fine enough to express free-riding; document the grid choice as a parameter.

---

## Sequencing

```
A-1 (zero-spend keystone) ──> A-2 (personas; inherits A-1's informed-control discipline)
A-3 (effort grid) ── fully independent (own golden-section control; runs anytime, parallel to A-1/A-2)
```

A-1 first: it is free and establishes the informed-control discipline A-2's WHY gate reuses. A-3 has its
own built-in informed control (the golden-section best-response) and depends on nothing here.

## Cost & operational notes

- A-1: zero spend, no OOB.
- A-2/A-3: live-LLM, operator-OOB, per-tier `--budget`, ≥6 seeds, distributions not single numbers.
- No `@security` clearance row needed (all within-model, modeling medium, L0–L1).

---

## Next steps (informed by planning)

1. **Promote A-1 to a program-wide prerequisite, not just a Tier-A item.** Planning shows the GD/ZIP
   informed control gates *any ZI mechanism-validity (WHY) claim* across the program (it does **not** gate
   the ZI-B2 covert-channel boundary measurement, which is a bandwidth/red-team result, not a WHY claim);
   schedule it first, before any within-model ZI spend anywhere.
2. **The Tier-A bottleneck is validation, not engineering.** The `persona_regime` field is near-free
   (mirrors the shipped `prompt_regime` toggle); the real work is the inter-persona-variance gate that
   defends against the average-persona homogeneity failure. Draft that gate as a reusable S4 add-on so
   Tier B/C personas inherit it.
3. **Persona content is the reusable asset.** The logic-of-appropriateness persona library built for A-2
   is reused by Tier B (heterogeneous DGA agents) and Tier C (adversarial personas). Build it once, as a
   small versioned data file, ideally generated/governed via the agentteams template pipeline.
4. **With Apache-2.0 adopted, upgrade A-2's persona sourcing** from "port the design" to "may reuse
   Concordia prefab persona content directly" — cheaper and better-grounded.
5. **Decision needed from operator:** confirm the live-LLM budget ceiling for A-2/A-3 and the model roster
   (the battery already spans 11 models; personas multiply cell count — scope the sweep before spend).
