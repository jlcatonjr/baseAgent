# Literature Review — Persona Heterogeneity & Informed Controls (Tier A)

**Project:** IntegrationTierA-PersonasAndInformedControls
**Date:** 2026-09-28 · **Author:** baseAgent research team (Claude, Opus 4.8)
**Grounds:** `docs/integration-tier-a.plan.md` (A-1 GD/ZIP informed control; A-2 F2 personas
SCH-W3/SUG-W3/AX-W3; A-3 Axtell effort-grid AX-W1b). Every citation resolves to
`references/bibliography.bib`; claims lacking a listed source are marked as baseAgent's own
reasoning or `[source needed]`.

---

## 0. Orientation

This review is interpretive, not a summary. It reads three literatures *through* the design
decisions the tier plan has already committed to, and asks of each source one question: what does
it require the implementation to do differently? The three research questions partition the work —
informed controls and the convergence metric (RQ-A1), persona heterogeneity and its validity
threat (RQ-A2), firm formation and free-riding (RQ-A3) — and the sections below follow that
partition.

The through-line is baseAgent's S4 mechanism-validity gate (`augment/validity.py`;
`Projects/LLMAgentStrategies/04-mechanism-validity-protocol.md`): a cognition claim survives only
if the augmented tier *ran*, *moved* the outcome beyond seed noise, and moved it *for the modeled
reason* — beating both a random and a strong non-LLM **informed** control. Tier A's literature is,
at bottom, the literature of that second control and of the metric on which it is judged.

---

## 1. RQ-A1 — Informed controls and the discriminating metric

### 1.1 The zero-intelligence null: institution over rationality

Gode and Sunder's (1993) zero-intelligence (ZI) experiment is the load-bearing null for the entire
ZI column. Traders that post *random* prices subject only to a no-loss budget rule (ZI-C) still
drive a continuous double auction to near-complete allocative efficiency; the unconstrained variant
(ZI-U) does not. The interpretation baseAgent takes from this is precise and consequential: the
market *institution* — the double-auction clearing rule plus the budget constraint — is a partial
substitute for individual rationality, so allocative efficiency is largely a property of the
mechanism, not of the agents inside it. Two qualifications matter for A-1. First, the near-complete
ZI-C efficiency is **schedule-dependent, not universal**: on the symmetric/linear supply–demand
schedules of the type A-1 uses (CE=105, q\*=10) ZI-C efficiency runs ~99%, but it degrades under
asymmetric schedules — a point Cliff and Bruten (1997) press in motivating adaptive traders.
Second, that very schedule-dependence is itself a reason to discriminate on price convergence
rather than efficiency: an efficiency figure that shifts with the schedule is a fragile yardstick,
whereas α (below) measures the price path directly. On the A-1 schedule, then, ZI-C already sits at
roughly 99% efficiency, leaving no headroom for a cognitive trader to demonstrate anything on that
metric — efficiency cannot separate understanding from a coin flip when the coin flip already wins.

Gode and Sunder (1993) therefore fill the *random* slot of the S4 WHY gate (gate 3a), not the
informed slot. baseAgent's own reading — consistent with the glossary's "theory-null vs informed
control" distinction — is that ZI-C is definitionally the blind control: it is random-within-budget
by construction. Any claim that an LLM trader "understands" the market must be measured against
something that itself adapts, or the claim is hollow.

### 1.2 The informed controls: GD and ZIP as adaptive, non-LLM traders

Two models supply that adaptive, non-LLM benchmark. Gjerstad and Dickhaut (1998) introduce a
belief-learning trader (GD) that forms a subjective probability that a given bid or ask will be
accepted, estimating it from the recent history of accepted and rejected orders, and then submits
the price that maximizes expected surplus. Cliff and Bruten (1997) introduce Zero-Intelligence-Plus
(ZIP), which augments the ZI budget rule with a Widrow–Hoff-style adaptive profit margin: a trader
raises or lowers its target margin in response to observed transaction prices and whether its orders
are being beaten. Both are "minimal-intelligence" in Cliff and Bruten's (1997) sense — they carry no
LLM, no natural-language reasoning, only a small, transparent update rule over public market state
(best bid/ask, recent fills).

For Tier A this is the whole point. The tier plan's A-1 keystone is to build precisely such a
trader (`GDTrader`/`ZIPTrader` in `models/zi_traders.py`) and register it in the informed-control
slot the S4 harness already exposes (`beats_informed`). The literature does two things for that
build. First, it fixes *what counts* as an informed control: an adaptive strategy that learns from
market state, not a fixed heuristic and not the random ZI-C baseline. Second — and this is where
the plan flags real effort — it fixes the *content* of the update rule. A literature-faithful GD
trader must reconstruct the belief function from order history as Gjerstad and Dickhaut (1998)
specify; a faithful ZIP trader must implement the margin-adjustment logic of Cliff and Bruten
(1997). baseAgent's reasoning is that fidelity here is not cosmetic: an informed control that is
secretly weak would let a mediocre LLM "beat both controls" and clear WHY hollowly, defeating the
gate's purpose. Hence the plan's hollow-check — the GD/ZIP control must first be shown to converge
*better* than ZI-C on the convergence metric, across seeds, before it is trusted as the bar.

### 1.3 The metric: Smith's α, not efficiency

The discriminating metric comes from the founding double-auction experiment. Smith (1962) shows
that human subjects in an experimental competitive market converge rapidly toward the
supply–demand equilibrium price, and he introduces the **coefficient of convergence α** — a
normalized measure of the dispersion of transaction prices around the theoretical equilibrium,
where *lower* means tighter convergence. This is the metric with headroom that efficiency lacks.
Because ZI-C is already near-efficient (Gode and Sunder 1993) but converges more raggedly in price
than adaptive traders do, α is precisely the axis on which GD/ZIP out-perform ZI, and therefore the
axis on which an LLM trader must be judged. The tier plan encodes this directly: A-1's critical
metric is Smith's α (or RMSD-from-CE), scored with `higher_is_better=False`. baseAgent reads Smith
(1962), Gode and Sunder (1993), and the two adaptive-trader papers as a single coherent apparatus:
the institution guarantees efficiency, so the *price path* is where cognition can still show up, and
α is the price-path yardstick.

---

## 2. RQ-A2 — Persona heterogeneity and its validity threat

### 2.1 Silicon sampling: personas as a route to population heterogeneity

Argyle et al. (2023) establish the affirmative case for persona conditioning. Conditioning a
language model on rich demographic and attitudinal backstories ("silicon sampling") can reproduce,
in aggregate, the *survey/attitudinal response distributions* of distinct human sub-populations —
their "algorithmic fidelity" result — so the model contains, and can be steered to express, many
latent voices rather than one. Two scope limits must be stated plainly. Argyle et al. (2023)
demonstrate fidelity for **attitudinal/survey responses**, not for economic *action* divergence in
a market or firm setting; and their evidence is for the possibility *in principle*, in that survey
domain. The step from "personas reproduce survey-attitude distributions" to "personas induce
genuinely different economic behavior in SCH-W3/SUG-W3/AX-W3" is therefore **baseAgent's
cross-domain inference, not Argyle's finding**. Accordingly, behavioral divergence is not a granted
premise of A-2 but something the inter-persona-variance gate (§2.3) must *establish* empirically.
Argyle et al. (2023) warrants building the near-free `persona_regime` field (mirrored from the
shipped `prompt_regime` toggle) and taking the hypothesis seriously; it does not license assuming
the effect.

### 2.2 The cognition model: logic of appropriateness

The *content* of a persona needs a theory of how an identity produces an action. March and Olsen
(1989) supply it with the **logic of appropriateness**: actors decide not by calculating
consequences but by matching a *situation* to an *identity* and asking what action is *appropriate*
for someone of that identity in that situation. baseAgent adopts this triad (situation / identity /
appropriate-action) as the persona vocabulary for A-2 — the tier plan sources the persona prefix
from exactly this logic-of-appropriateness scaffolding (a design port, per the plan, not vendored
code). The interpretive payoff is that a persona is not free-text flavor but a structured
identity→situation→action mapping, which is what makes inter-persona *behavioral* divergence a
well-posed thing to measure rather than a prose-style artifact.

### 2.3 The binding validity threat: the "average persona"

The affirmative case has a sharp failure mode, and it is the tier's binding risk. Wu et al. (2025)
argue that LLM-based social simulation requires a *boundary*: persona conditioning can collapse
toward an "average persona," so that nominally distinct agents converge on a single homogenized
voice, and behavioral diversity is lost even when the prompts differ. baseAgent's reading is that
this is *worse* than no personas, because it manufactures the appearance of heterogeneity while
delivering none — a false positive for population structure. The tier plan treats Wu et al. (2025)
as the reason A-2's real cost is validation design, not code: it prescribes measuring inter-persona
behavioral variance as a **pre-registered gate**, so that if personas do not actually diverge the
cell reports a null on homogeneity rather than a spurious persona effect.

### 2.4 The cross-cutting caution

Larooij and Törnberg (2025) generalize the concern. Their critical review of whether LLM agents
solve ABM's problems concludes that LLM agents can just as easily *worsen* validity and homogeneity
pathologies as remedy them — the recognizability of a stylized outcome is not evidence that it was
produced by the modeled mechanism. This is the same doctrine that motivates S4 in the first place,
now arriving from the ABM-methodology side rather than the market-microstructure side. baseAgent
reads Larooij and Törnberg (2025) as the warrant for refusing to accept any A-2 persona effect on
recognizability alone: the homogeneity gate and the informed-control comparison are both required,
and the review is why the plan insists a persona cell prove divergence *before* it may claim a
composition effect.

---

## 3. RQ-A3 — Firm formation and free-riding

Axtell (1999) is the substrate for A-3. In a population of agents who choose effort levels and sort
themselves into firms, *local increasing returns* make joining a productive group individually
attractive, but the same group structure creates a **free-riding** incentive: as a firm grows, an
individual's marginal contribution is diluted, effort collapses, the firm's output falls, and
agents defect — producing endogenous firm turnover and, in aggregate, a **power-law distribution of
firm sizes** and unstable Nash equilibria. The mechanism that matters for Tier A is the
effort/free-riding coupling: firm-size dynamics are driven by agents *anticipating and responding
to* the free-riding that group size induces.

The tier plan's A-3 (AX-W1b) probes exactly this by extending `LLMFirmAgent` from firm-choice-only
to *effort deviation* over a bounded, discretized grid. Axtell (1999) is what makes the effort grid
the right instrument: free-riding is an effort phenomenon, so an agent that can only choose *which*
firm to join, but not *how hard to work*, cannot express the behavior the model is about. baseAgent's
design reasoning — extending, not contradicting, Axtell (1999) — is that the grid must be coarse
enough to keep baseAgent's Invariant I (final actions drawn from a model-enumerated legal set)
meaningful, yet fine enough to express the effort-shading that free-riding requires; the plan names
the golden-section best-response as A-3's built-in informed control, so the LLM's effort choices are
judged against a competent non-LLM optimizer just as GD/ZIP judge the ZI market.

Epstein and Axtell (1996) supply the shared modeling frame. Sugarscape — a spatial, resource-flow
agent-based model built "from the bottom up" — is the SUG-W3 substrate for the hoarding-vs-
satisficing persona cell in A-2 and, more broadly, the paradigm of generative, emergent-macro-from-
local-rules modeling that the whole tier inherits. baseAgent reads Epstein and Axtell (1996) as
fixing the epistemic stance for A-2 and A-3 alike: macro regularities (a wealth tail, a firm-size
distribution, a tipping cascade) are to be *grown* from heterogeneous local behavior, which is
precisely why persona heterogeneity (A-2) and effort heterogeneity (A-3) are the levers worth
pulling — and why their genuineness must be gated rather than assumed.

---

## 4. Synthesis: one apparatus, two controls

Read together, the ten sources describe a single validation apparatus. Gode and Sunder (1993) and
Smith (1962) fix the market null and its metric (efficiency saturates on the A-1 schedule; α
discriminates). Gjerstad and Dickhaut (1998) and Cliff and Bruten (1997) supply the informed
control that the S4 WHY gate demands and that the glossary records as "still owed." Argyle et al.
(2023) make persona heterogeneity a credible *hypothesis* (in a survey setting) and March and Olsen
(1989) give it structure; Wu et al. (2025) and Larooij and Törnberg (2025) bound it, converting
A-2's headline deliverable from "personas produce an effect" into "personas
demonstrably diverge, *then* produce an effect." Axtell (1999) and Epstein and Axtell (1996) ground
the free-riding effort-grid and the generative stance the tier assumes. The recurring lesson across
all three RQs is baseAgent's own: recognizability is never validity, so every Tier A cell owes both
a random control it must beat and a strong informed control — a GD/ZIP trader, a golden-section
best-response, a composition-matched mover — it must out-score before any cognition claim is made.
