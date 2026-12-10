# Analysis & Integration — Tier A design implications

**Project:** IntegrationTierA-PersonasAndInformedControls
**Date:** 2026-09-28 · **Author:** baseAgent research team (Claude, Opus 4.8)
**Inputs:** `01-literature-review.md`; `docs/integration-tier-a.plan.md`;
`Projects/LLMAgentStrategies/04-mechanism-validity-protocol.md` (S4);
`Projects/GLOSSARY-market-and-llm-experiments.md`.

This document translates the review into concrete, buildable implications for A-1, A-2, and A-3.
Citations resolve to `references/bibliography.bib`; engineering claims about baseAgent's own code
and gates are baseAgent's reasoning, not cited to the literature.

---

## A-1 — The GD/ZIP control spec, and why α (not efficiency)

**Implication 1 — the metric is fixed by the null.** Because Gode and Sunder (1993) show that the
double-auction *institution* delivers near-complete allocative efficiency even with random,
budget-constrained traders, efficiency has no discriminating headroom *on the schedule A-1 uses*:
on symmetric/linear supply–demand schedules of the CE=105, q\*=10 type, ZI-C already scores ~99%.
This near-ceiling is schedule-dependent, not universal — ZI-C efficiency degrades under asymmetric
schedules (the Cliff and Bruten 1997 critique), which is a further reason to discriminate on the
price path rather than on a schedule-fragile efficiency figure. Any A-1 comparison run on efficiency
would report "no difference" not because cognition is absent but because the metric is saturated on
this schedule. The correct metric is Smith's (1962) coefficient of convergence α — transaction-price
dispersion around the competitive equilibrium, lower-is-better. Concretely, the ZI-model validity
adapter must call `two_control`/`mechanism_report` with `higher_is_better=False`, matching the
per-model binding already recorded in the S4 protocol.

**Implication 2 — the informed control must adapt, and must be faithful.** ZI-C fills the *random*
slot (gate 3a), so it cannot serve as the informed control; that slot needs a non-LLM trader that
learns from public market state. Two literature-faithful options exist: the belief-learning GD rule
(Gjerstad and Dickhaut 1998), which estimates the acceptance probability of a candidate price from
recent order history and posts the expected-surplus-maximizing price; or the ZIP margin-adaptation
rule (Cliff and Bruten 1997), which adjusts a profit margin up or down via a Widrow–Hoff update in
response to observed fills and order outcomes. baseAgent's build recommendation: implement one of
these as `GDTrader`/`ZIPTrader` in `models/zi_traders.py`, reading only public state (best bid/ask,
recent fills) so it carries no privileged information the LLM lacks — a like-for-like informed
benchmark.

**Implication 3 — the hollow-check gate.** An informed control is only meaningful if it is actually
strong. baseAgent requires a pre-registration step: the GD/ZIP trader must be shown to converge
*better than ZI-C on α*, across ≥6 seeds, on the known linear schedule (CE=105, q*=10), *before* it
is registered as `beats_informed`. If it fails this check the control is not yet trustworthy and no
WHY verdict may cite it. This directly implements the S4 doctrine that an unavailable or
unvalidated informed control yields `beats_informed=False`, never a silent upgrade.

**Net A-1 spec.** A plain-tier, zero-spend `GDTrader`/`ZIPTrader`; metric = α (RMSD-from-CE),
`higher_is_better=False`; wired into the existing `beats_informed` slot; gated by a multi-seed
hollow-check against ZI-C. This is the keystone: per the plan and glossary, until it exists *no ZI
cognition claim anywhere in the program can clear WHY*.

---

## A-2 — The inter-persona-variance gate, mapped onto S4-WHY

**Implication 4 — personas are a hypothesis, so the burden is to prove divergence.** Argyle et al.
(2023) make persona conditioning a credible *hypothesis* for population heterogeneity — but their
evidence is for attitudinal/survey response distributions, not economic-action divergence in a
market or firm setting. Treating persona conditioning as a route to *behavioral* heterogeneity in
SCH-W3/SUG-W3/AX-W3 is baseAgent's cross-domain inference, not a granted result; the burden of proof
therefore sits on A-2's variance gate (Implication 5), not on Argyle et al. (2023). March and
Olsen's (1989) logic of appropriateness gives the persona a *structured* form —
situation→identity→appropriate-action — rather than free-text flavor. baseAgent's plumbing follows
the plan: a persona prefix on the described-index prompt plus a `persona_regime` result field that
measures persona vs no-persona *same-path*, mirroring the shipped `prompt_regime` toggle. This part
is near-free. With Apache-2.0 now adopted as the repo license (see the LICENSE file and
`docs/baseagent-license-recommendation.report.md`), the persona *content* may reuse Concordia
prefab persona material directly — licensing-cleared — rather than only porting the design, which is
cheaper and better-grounded; the validity burden of Implication 5 is unchanged either way.

**Implication 5 — the binding gate is homogeneity, not effect size.** Wu et al. (2025) identify the
"average persona" collapse: distinct prompts can yield one homogenized voice, which is *worse* than
no personas because it fakes structure. Larooij and Törnberg (2025) generalize this to a standing
caution that LLM agents can worsen ABM validity. baseAgent therefore inserts an **inter-persona
behavioral-variance gate** *upstream* of any composition-effect claim: measure the dispersion of
per-persona action distributions; if personas do not diverge beyond same-persona seed noise, the
cell reports a **null on homogeneity**, and the SCH-W3/SUG-W3/AX-W3 composition question is not even
asked.

**Mapping onto S4.** The variance gate is not a fourth gate bolted on; it is the *precondition of
the WHY gate's second control*. S4-WHY requires beating a strong informed control — for A-2 a
mechanical, **composition-matched mover** for each of SCH/SUG/AX (the plan flags these as plausibly
still owed, like ZI's, and requiring a build). But that comparison is ill-posed if the "persona
population" is secretly one persona: there is nothing whose composition to match. So the pipeline is
ordered:

1. **RAN** — the persona tier actually decided (no silent fallback).
2. **Homogeneity pre-gate** (baseAgent add-on grounded in Wu et al. 2025 / Larooij and Törnberg
   2025) — inter-persona variance exceeds same-persona seed noise, else null.
3. **MOVED** — the persona composition shifts the macro outcome beyond seed noise.
4. **WHY** — the persona regime beats both a random control and the composition-matched informed
   mover.

The homogeneity pre-gate defends WHY from a specific false positive: a composition "effect" that is
really the average persona reasserting itself. baseAgent recommends building this gate as a reusable
S4 add-on so Tier B/C personas inherit it (the plan's next-step 2).

---

## A-3 — The effort-grid implied by the free-riding mechanism

**Implication 6 — the grid exists because free-riding is an effort phenomenon.** Axtell (1999)
locates firm-size dynamics — local increasing returns, effort collapse, power-law sizes, unstable
Nash — in agents' *effort* responses to the free-riding that group size induces. An LLM firm agent
restricted to firm choice cannot express this; it can join or leave but not shade effort, which is
the decision the model is about. A-3 (AX-W1b) must therefore let `LLMFirmAgent` deviate effort.

**Implication 7 — discretize to preserve Invariant I, resolve fine enough to express free-riding.**
baseAgent's boundary requires the committed action to be drawn from a model-enumerated legal set
(Invariant I), so effort is offered as a bounded, discretized grid (e.g. deciles of [0,1]) via
`request_choice`, and the committed action stays a host-enumerated `(firm, effort)` pair — no
continuous-range escape. The grid is a modeling parameter with two-sided pressure: coarse enough
that the legal set stays small and the invariant meaningful; fine enough that an agent can express
the marginal effort-shading that free-riding (Axtell 1999) turns on. baseAgent recommends
documenting the grid granularity as an explicit, reported parameter.

**Implication 8 — A-3 carries its own informed control.** Unlike A-1 (which must build GD/ZIP) and
A-2 (which owes composition-matched movers), A-3's informed control already exists: the
golden-section best-response effort. The S4-WHY comparison for AX-W1b is the LLM's effort choices
vs this competent non-LLM optimizer, across ≥6 seeds. This is why the plan can run A-3 fully
parallel to A-1/A-2.

---

## Cross-cutting: the generative stance and the two-control discipline

Epstein and Axtell (1996) fix the epistemic frame the whole tier assumes — macro regularities are
*grown* from heterogeneous local behavior — which is exactly why persona heterogeneity (A-2) and
effort heterogeneity (A-3) are the levers worth pulling, and why their *genuineness* must be gated.
The single discipline uniting A-1, A-2, and A-3 is baseAgent's own two-control rule: recognizability
is never validity (Larooij and Törnberg 2025), so every cell owes a random control it must beat and
a strong informed control — GD/ZIP for the market (Gjerstad and Dickhaut 1998; Cliff and Bruten
1997), a composition-matched mover for personas, a golden-section best-response for effort — it must
out-score on the *right* metric (α for the market, per Smith 1962 and Gode and Sunder 1993) before
any cognition claim is made. Tier A's real cost, accordingly, is validation design, not code.
