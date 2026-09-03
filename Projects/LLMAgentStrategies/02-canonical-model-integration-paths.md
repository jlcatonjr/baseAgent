# Integration Paths — bringing LLMs and agent harnesses into baseAgent's canonical models

Prepared by: Claude Code (researchteam primary-producer role, baseAgent)
Date: 2026-09-01
Sources: `references/bibliography.bib`; the current code (`models/{schelling,sugarscape,zi_traders}.py`,
`augment/llm_choice.py`, `augment/backends/augmented_goose_backend.py`).

This document turns the family taxonomy (`01-strategy-families-review.md`) into a build plan. It states
the one invariant that must survive every stage, the per-model seams, a five-stage roadmap, and the
instrumentation that keeps each addition honest.

---

## 1. The two invariants — one holds everywhere, one does not (read before §2)

It is tempting to state a single trust boundary — *the model owns legality; the LLM only picks among
legal options; any bad answer fails closed* — and treat it as invariant across every stage. That is how
the current tier works (`augment/llm_choice.py`, *[INTERNAL]*), and it is baseAgent's thesis: a modeled
agent driven by a jailbroken or prompt-injected LLM is an adversarial principal (Projects/ABMFrameworks,
*[INTERNAL]*). But the single statement conflates two very different guarantees, and only the first
survives at higher agent altitude. Keeping them apart is what lets §2 raise the decision's altitude
honestly rather than by assertion.

- **Invariant I — final-action legality.** The concrete action an agent commits (a cell, a move, a
  posted price) is always drawn from a model-enumerated legal set, and a bad answer fails closed. This
  holds at *every* stage. But its *strength* decays as the legal set grows: for Schelling's discrete
  empty cells the gate is a real, binding constraint; for a ZI-trader's *continuous* no-loss price
  range, "legal" permits almost any price, so the gate stops constraining much — which is exactly why
  §2.3's F8 concedes the Gode–Sunder guarantee "no longer applies for free" once the institution
  changes.
- **Invariant II — behavioral authority (does *not* stay in the model past the single-call families).**
  *Who governs how the agent behaves.* Once an agent carries memory (F4), reflection (F5), or exchanges
  messages (F7–F8), the content of that memory / reflection / dialogue is unvalidated LLM state that
  shapes the trajectory the model never inspects. The model still gates each final action (Invariant I),
  but it no longer governs the behavior, and for a population study (F9) the research object itself — the
  emergent convention — is LLM-authored.

**On the Game-Master analogy — stated carefully, because it is easy to get backwards.** Concordia's Game
Master is *itself an LLM* that reads open-ended natural-language intentions and *infers* what is legal
(Vezhnevets et al. 2023) — which makes it prompt-injectable. baseAgent's model plays the same
*adjudication role* but implements it as **deterministic code that pre-enumerates the legal set**, so the
LLM never proposes anything the model must interpret. This is the **reverse** of Concordia, and the
reversal *is* the security property — not an independent arrival at the same design. The practical
consequence for §2: any family that would have the model accept a *free-form* proposal (a plan, or a
price-with-rationale it must parse rather than a bounded index) reintroduces exactly the
adjudication/injection problem F1 does not have. So where §2 says the harness may "propose a richer
object," read it strictly: *the harness may compute a richer rationale, but what crosses back into the
model stays a bounded, parseable choice.*

The rule for §2 is therefore not "keep legality in the model" full stop. It is: **hold Invariant I (the
final action stays bounded and fail-closed) everywhere; and where Invariant II leaves the model (F4
onward), carry the added authority with the confinement stack** (`serve/deploy/confine-run.sh` + the
stripped-extension Goose backend; memory `baseagent-agnostic-sandbox-from-agentteams`, *[INTERNAL]*)
**and argue safety at the institution level — the degradation guard and mechanism check of §4 — not at
the per-call gate alone.**

---

## 2. Per-model seams

Each model already exposes the two injection points we need: an overridable per-agent choice method, and
an `llm_agent_cls` constructor knob for swapping the agent class. That is enough to stage every family
without disturbing the plain (native, trusted) tier.

### 2.1 Schelling — lead with F2 (persona heterogeneity), then F9 (emergent conventions)

- **Seam:** `LLMSchellingAgent._choose_move(empties)` and the `NeighbourCensus.candidate_social_counts()`
  data already added last night; agent class injected via `llm_agent_cls`.
- **Why here:** Schelling is the one model where *availability* already holds (informed input took the
  oracle from 0.37→0.97 happy@3t), so it is where richer decisions have real headroom — but a cheap live
  model failed to *utilize* it (fallback 0.24→0.52; baseAgent 2026, *[INTERNAL]*). The lesson is not
  "more prompt" but "different decision."
- **F2 path (lowest *security* risk; among the highest *validity* risk):** give each agent a *persona*
  (a tolerance disposition described in language) instead of a scalar threshold θ, injected as prompt
  DATA. The agent still returns a legal cell index, so **Invariant I is untouched** — that is the sense
  in which F2 is cheap. But the *scientific* risk is high and must not be waved through: the mechanism
  F2 depends on (persona conditioning producing genuine behavioral variance; Argyle et al. 2022 propose
  it, but it is *contested*) is the very one Wu et al. (2025) report can collapse to an "average persona"
  and even *degrade* alignment — applied here to the one model whose entire thesis is heterogeneity. A
  homogeneous population that merely *looks* heterogeneous would be a false positive contaminating the
  "Schelling positive" headline. Two consequences: (a) a **homogeneity check** — measured behavioral
  variance above an average-persona floor, on the real model, not the oracle — is a *blocking
  precondition* for trusting any downstream F9 result, not a co-equal gate; and (b) because personas are
  *longer, richer* prompts than the informed census that already doubled qwen-flash's fallback rate,
  Stage 1 must first fix *utilization* (constrained/structured output and an adequately capable model),
  since our own findings flag "cheap model + rich input" as the worst combination (baseAgent 2026
  #4b/#4d, *[INTERNAL]*).
- **F9 path (the research payoff):** once F2 heterogeneity is *verified* (not merely configured),
  Schelling becomes an emergent-convention study — does language-reasoned tolerance produce segregation,
  and are there committed-minority tipping points of the kind Ashery et al. (2025) demonstrate in a
  naming game? This is a genuinely new experiment our threshold model cannot pose — but it is only
  readable if the homogeneity precondition above has passed.

### 2.2 Sugarscape — the decision must change: F6 (planning), then F10 (commons)

- **Seam:** `LLMSugarAgent._choose(candidates)`; agent class via `llm_agent_cls`.
- **Why here:** Sugarscape's null result is structural — harvest is distance-independent, so no F1
  re-encoding helps (baseAgent 2026, *[INTERNAL]*). The fix is to introduce a decision whose quality
  *depends on foresight or history*, which is exactly where the harness (memory + planning) earns its
  keep rather than a single call.
- **F6 path:** add a migration/consumption decision under metabolism risk — move toward a richer but
  distant region, or spend vs. conserve — where value depends on simulating several ticks ahead. GovSim's
  finding that LLM agents fail by not *mentally simulating* long-horizon effects (Piatti et al. 2024) is
  both the motivation and the built-in hypothesis to test. This decision needs F4 memory (remember
  depleted regions) to be meaningful — i.e. the Goose-backed harness, not the single-call seam.
- **F10 path:** treat the sugar field as a commons and add a share-surplus / restraint action. This makes
  Sugarscape baseAgent's cooperate-or-collapse testbed (Piatti et al. 2024) — with the crucial difference
  that our rule-M agents provide the non-cooperative control arm for free.

### 2.3 ZI-traders — keep ZI as the control; earn the win with F4+F5 (memory + reflection)

- **Seam:** `LLMTrader._choose_price(lo, hi, market)` over the no-loss range; agent class via
  `llm_agent_cls`.
- **Why here — without rationalizing a disappointing result.** What our testing actually showed is the
  textbook Gode–Sunder (1993) fact that two *hand-coded* greedy strategies lose to ZI-C in a continuous
  double auction — *not* that an LLM loses (that is untested; the findings doc explicitly caveats a
  better-designed strategy might not hurt; baseAgent 2026, *[INTERNAL]*). The honest value of ZI-traders
  is therefore as the **strictest control arm** in the repo: a cheap falsification instrument. ZI-C has
  been near-efficient since 1993, so beating it is a high bar most LLM-market work never clears —
  Lopez-Lira (2025) builds an LLM-trader market simulator but reports no zero-intelligence control, which
  is precisely the gap our repo closes. The base-rate expectation is that an LLM tier will *not* beat it;
  if so, that is a fourth honest result, not a vindication. (Scope: ZI-C efficiency is specific to the
  continuous double auction under these supply/demand schedules — sensitive to institution and
  elasticity — so the control is strict *here*, not a universal law.)
- **F4+F5 path:** give the trader episodic memory of its fills and losses across periods and a reflection
  step that revises its bidding policy in language (Shinn et al. 2023; the EconAgent memory-plus-reflection
  pattern, Li et al. 2023). The acceptance test is strict and non-negotiable — **but on the right metric.**
  ZI-C is *already* ~99% allocatively efficient (Gode–Sunder), so "beat ZI-C efficiency" has essentially no
  headroom and is near-unsatisfiable by construction (reconciliation R3 F-R3.6). The discriminating metric
  is **price convergence / volatility — Smith's convergence coefficient α (lower is better) / RMSD from the
  competitive-equilibrium price** — not efficiency: the LLM tier (and its non-LLM *informed* control, a
  Gjerstad–Dickhaut / ZIP adaptive trader) must **converge better than ZI-C** across periods, verified by
  the degradation guard (§4) and the S4 protocol, or it is reverted. No cited result demonstrates an LLM
  beating a zero-intelligence double-auction control on convergence, so this is an *open* question we are
  equipped to answer cheaply — not a win we are predicting.
- **F8 path (institution change, later):** relax the sealed-bid auction to bilateral bargaining (Li et
  al. 2023, CAMEL role-play as a substrate). This is a *different market*, and Gode–Sunder no longer
  applies for free — so it is staged last and studied as a new institution, not a drop-in.

---

## 3. Two seams, one boundary: single-call vs. harness

The families split cleanly across the two seams baseAgent already has, and the split maps to the security
posture.

- **Single-call seam (`request_choice` / `request_value`).** F2 (persona is prompt DATA) and F3 fit here
  with no new authority — the LLM still returns one bounded integer. This is the safe, immediate lane.
- **Harness seam (`augmented_goose_backend`).** F4/F5/F6 need state *across* ticks (memory, reflection,
  planning) and F7/F8/F10 need multi-turn interaction. These require the Goose harness behind
  `ModelBackend.answer()` (memory `baseagent-op6-backend-goose-ollama`, *[INTERNAL]*), and therefore they
  activate the full confinement stack: per-tenant sandbox (OP4) and sole-egress proxy (OP1) become
  load-bearing, and Goose's shell/MCP extensions must be stripped for a backend role. **A harness family
  must not ship until its confinement is enforcement-verified** (the Linux deny test is green; macOS
  stays enforcement-unverified — memory `baseagent-agnostic-sandbox-from-agentteams`, *[INTERNAL]*).

---

## 4. Instrumentation: the degradation guard (turn "underwhelming" into a number)

Our tier already tallies `decided_by` per tick into `llm_decisions` / `fallback_decisions` and exposes
`fallback_rate()` + `assert_llm_ran()`. Last night's findings called for one more instrument, and it is
the linchpin of honest integration:

- **LLM-vs-default performance delta.** Periodically run the deterministic default policy on the same
  legal set the LLM faced and compare the realized model-level metric (Schelling happy-fraction,
  Sugarscape survival, ZI efficiency). Surface — or, in a guarded mode, *revert to default* — whenever the
  LLM tier is *degrading* the metric, not merely erroring. This makes the control arm a first-class,
  always-on comparison rather than a one-off experiment.

This guard is **necessary but not sufficient.** It catches *performance* regressions on a chosen scalar
(happy-fraction, survival, efficiency) — but it cannot see the failures the field's reviews actually warn
about: a homogeneous persona population that posts a fine happy-fraction while being scientifically
invalid (§2.1), or an LLM that reproduces the target metric through a non-explanatory mechanism when an
ABM's whole value is the mechanism, not outcome-matching (Larooij and Törnberg 2025). So the guard is
paired with a standing **mechanism-validity check** — the Stage-1 homogeneity check generalized: does the
LLM tier reproduce the metric *for the modeled reason*, with heterogeneity/variance where the model
requires it? The guard answers "is the LLM tier degrading the number"; the mechanism check answers "is it
right for the right reason." Neither alone answers the validity question. Together they are what let us
*measure*, rather than assert, that an integration works — and fail closed when it does not.

---

## 5. Staged roadmap

| Stage | Family | Model(s) | Seam | Gate |
|-------|--------|----------|------|------|
| 0 (have) | F1 index choice | all | single-call | fail-closed default |
| 1 | F2 persona heterogeneity | **Schelling** | single-call | constrained output + capable model *first*; homogeneity/mechanism check is a **blocking precondition**, degradation guard on |
| 2 | F4 memory | Sugarscape, ZI | harness | Linux confinement verified; guard |
| 3 | F5 reflection / verbal RL | **ZI-traders** | harness | must beat ZI-C on **price convergence (Smith's α), not efficiency** (R3 F-R3.6), and beat a non-LLM informed control (GD/ZIP); base-rate expectation: non-improvement |
| 4 | F6 planning; F7+F10 comms + commons | **Sugarscape** | harness | guard; long-horizon metric (F7 messaging is what GovSim shows the commons needs) |
| 5 | F9 emergent conventions; F8 negotiation | Schelling; ZI | harness / multi-agent | new-institution study, not drop-in; F9 readable only after Stage-1 mechanism check passes |

Ordering rationale: Stage 1 is the highest ROI at the lowest risk (single-call, attacks Schelling's core
heterogeneity, no new confinement surface). Stages 2–4 are gated on confinement because they cross into
the harness seam. Stage 5 changes what is being modeled (conventions; a bargaining institution) and is
studied as new science with its own controls.

---

## 6. What to do first (concrete next actions)

1. **Ship the degradation guard (§4)** across all three models — it is pure instrumentation, no new LLM
   authority, and it is the prerequisite for trusting any later stage. Hook: extend `tally_decisions`
   consumers with a periodic default-vs-LLM metric delta.
2. **Prototype F2 persona-Schelling** on the single-call seam — but fix utilization *before* judging it:
   use constrained/structured output and an adequately capable model (not the cheap model that our own
   testing flagged as the worst pairing with rich input), run the deterministic oracle alongside, and
   report the **homogeneity/mechanism check** as a gate, not a footnote. This directly retires the
   availability↔utilization gap last night's testing left open.
3. **Do not** add a harness family until the confinement for the target platform is enforcement-verified;
   on macOS that remains open (memory `baseagent-agnostic-sandbox-from-agentteams`, *[INTERNAL]*).

The through-line: our LLM usage looked underwhelming because the LLM was asked to pick an index over a
pre-solved decision. The remedy is to raise the decision's *altitude* — persona, memory, reflection,
planning, cooperation — paired with the two conditions our own testing shows a raised decision needs
(constrained output and an adequately capable model), while the model holds **Invariant I** (the final
action stays bounded and fail-closed) as a deterministic adjudicator and the default runs as an
always-on control. That combination — raised altitude under a deterministic adjudicator, with a standing
control arm and a mechanism check — is rare in the literature (Larooij and Törnberg 2025), and it is
exactly what baseAgent's architecture already makes cheap to do honestly.
