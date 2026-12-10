# Integration Strategies for LLMs in the Agent Decision Loop — Enumeration and Rigorous Review

**Project:** LLMAgentStrategies (baseAgent) · **Date:** 2026-09-02 · **Author:** Claude (Opus 4.8)
**Purpose:** enumerate *integration strategies* — architectural ways to wire an LLM into ABM agent
decision-making — and review each rigorously so the team can select the set most germane to this model
(Sugarscape + distributed-GA + POLA/confinement harness) and most value-adding to the literature on
**agentic harnesses**.

> **Implementation status (2026-09-02, supersedes the recommendations below where they differ).** The
> selected set is **built and merged**: S4 + S10 (Track A.1), then S3 + S1 (Track A.2), then S2. Two
> reframes the audits forced after this review: **S2 was implemented in-repo as an @security-cleared
> *bounded-DSL evolved linear movement policy* (`PolicyTwoGoodAgent`)** — NOT the "self-editing agents /
> arbitrary code in confinement / spun-out separate project" framing used in the analysis below, which is
> retired; and **S1's informed control is the *elitist* operator** (doc 05), resolving the "cannot build
> the second control" caveat noted for S1. See docs 04 (validity) and 05 (Track A.2/B design of record).

> **Scope vs. the F-family review.** `01-strategy-families-review.md` answers *what capability* an LLM
> supplies (F1 constrained choice … F13 tool-use). This document answers a different question: *how the
> LLM is integrated into the decision loop*, and specifically how integration composes with (a) the
> genetic-algorithm machinery this model now has and (b) the confinement harness that most ABM-LLM work
> lacks. A strategy here may draw on several F-families; the unit of analysis is the wiring, not the
> capability.

> **Anti-fabrication (binding).** Novelty/positioning claims below name research *directions* (e.g.
> "LLM-as-mutation-operator", "generative-agent ABMs", "LLM-as-judge"), not specific papers. Any claim
> that a direction is under-explored, or any citation, must be verified against the corpus / arXiv by
> `@reference-manager` before this doc backs a compiled deliverable. Treat the novelty column as a
> hypothesis to check, not an established fact.
>
> **Verification status (2026-09-02, offline).** What was checkable without network IS checked; what
> needs network is marked, not guessed:
> - **VERIFIED-OFFLINE:** the mechanical citation audit is clean (`citation-audit
>   DistributedGeneticAlgorithms` → 0 defects, WELL-FORMED); the DGA bibliography's entries are
>   corpus-grounded (extraction + sha256); the internal cross-references among docs 03/04/05 are
>   consistent; every *code/repo* claim (the seams, the Stages, the tests) is repo-verifiable.
> - **NEEDS-NETWORK (unresolved):** the external-literature *novelty* positioning — S1 ≈ ELM / FunSearch
>   / LMX; S2 ≈ Darwin-Gödel-Machine / ADAS; S3 ≈ System-1/2 / hierarchical control; S4 ≈ the LLM-ABM
>   validity-critique line — cannot be confirmed offline (CrossRef/arXiv unreachable in this sandbox).
>   These remain hypotheses; `@reference-manager` must resolve them on a networked machine before any
>   novelty claim is made load-bearing. Nothing here is compiled/released on the strength of them.

---

## 1. The seams this model actually offers

Integration strategies are only real if they attach to a seam. This model exposes:

- **`request_choice` (discrete)** — mediated, fail-closed LLM pick over a legal candidate set
  (`SugarAgent._choose` / `LLMSugarAgent`). Movement.
- **`request_value` (bounded scalar)** — mediated LLM/NN scalar (`decide_markup`, the trade reservation
  markup). Valuation.
- **GA operator seams** — `mutate_continuous` (mutation), `apply_crossover` / `_herd` (crossover =
  herding), `make_child` (reproduction), selection = market exit.
- **The confinement harness** — `augment/`, `confine-run.sh`, `augmented_goose_backend`; POLA capability
  grants (budget-bounded, revocable) via `CapabilityManager`.
- **Validity instruments** — `assert_llm_ran` (H4: did the LLM actually decide?), `fallback_rate`,
  `compare_trade_backend_to_rule` (degradation guard), `distribution_distance` (ablation).

Two structural constraints matter: the GA tiers currently require `decisions="rule"` (GA and the LLM
trade-decision harness are **mutually exclusive** today — the first thing several strategies below must
fix), and every augmented call is **fail-closed** to a deterministic default (so an LLM tier can never
crash or silently masquerade as the rule).

---

## 2. Candidate strategies (S1–S9), each reviewed

Each is reviewed on: **Mechanism/seam**, **Value/open question**, **Germaneness** (how much new surface),
**Risk** (contamination, cost, security/POLA, validity), **Falsifiability**, and a **Verdict**.

### S1 — LLM as a *directed mutation* operator in the distributed GA
- **Mechanism/seam.** Replace/augment `mutate_continuous` at reproduction: the model hands the LLM the
  parent's genome + public fitness signals and asks for a *proposed* offspring perturbation (bounded,
  fail-closed to random mutation). The market still does selection; the LLM only proposes variation.
- **Value/open question.** LLM-as-variation-operator is itself an established *method* (the
  ELM / FunSearch / LMX line of LLM-driven evolutionary search — **verify citations**); the novelty here
  is **domain + selection regime**: does *informed* variation beat *blind* variation under *endogenous
  market selection* (not an explicit objective function), and does it change the emergent macro
  trajectory (θ path, TFP)? Honestly: "known method, new domain + endogenous-selection framing," and it
  most advances *evolutionary economics*, not evolutionary computation.
- **Germaneness.** High — the mutation seam is a single pure function; the reproduction phase is
  model-mediated. BUT it inherits S3's germaneness costs (a born child with an LLM-touched genome needs a
  model capability grant; LLM-in-reproduction breaks the byte-identical parity firewall — see S3).
- **Risk.** (a) **Contamination — the deep one:** scrambling the encoding removes *surface* recognition
  but not the LLM's *domain-general optimizer priors*, so a naive control cannot separate "informed
  variation" from "a generic LLM hill-climber," and held-out landscapes test *generalization*, not
  *non-retrieval*. This is Felin et al.'s frame-problem/unprestatability objection in operational form.
  (b) Cost. (c) Determinism (only the fallback is deterministic).
- **Falsifiability.** The valid control is NOT just vs random mutation — it must ALSO be vs a strong
  *non-LLM informed* operator (e.g. a gradient-free/CMA-ES-style step): only if LLM-mutation beats both
  random AND a competent blind optimizer is "informed *by economic understanding*" supported over "just a
  better optimizer." Plus the scrambled-domain arm for surface-retrieval.
- **Verdict.** **Recommend (flagship DGA-economics arm)** — but re-scope the claim to the honest novelty
  and adopt the two-control falsification. Gate on cost amortization (S3) and the S4 validity harness.

### S2 — LLM-authored, GA-evolved decision *programs* (self-editing agents in confinement)
- **Mechanism/seam.** The heritable genome is not scalars but a *small decision program* the LLM writes;
  the GA reproduces/mutates the programs (LLM edits), selection prunes them. Runs behind
  `confine-run.sh` with the fail-safes the operator specified earlier (edits can't crash the run; model
  constraints out of the agent's control).
- **Value/open question.** Self-modifying LLM agents under selection already exist as a *direction*
  (the Darwin-Gödel-Machine / ADAS line — **verify citations**); the novelty this model adds is the
  **principled POLA/confinement boundary + objective market selection + a falsification layer** around
  them — most self-editing-agent work lacks that confinement-and-validity story. It answers a
  *security/harness* question (can evolving self-modifying agents be run safely and shown to discover
  something real?), which is a **different lane** from S1's economics question — keep the two analytically
  separate (market-selection-without-a-designer ≠ AI-safety sandboxing).
- **Germaneness.** Medium — needs a program-genome type + an execution sandbox seam; the confinement
  harness and the operator's prior self-edit design exist, but this is the largest new surface.
- **Risk.** **Highest** — security is the whole point (arbitrary LLM-authored code); also cost, and a
  hard validity problem (is a discovered rule explanatory or a quirk?). Must be gated by S4.
- **Falsifiability.** Held-out landscapes; the discovered program must generalize, not overfit one seed.
- **Verdict.** **Recommend, but sequence last and gate on S4 + a security clearance.** Highest ceiling,
  highest risk; it is where "agentic harness" is a *security* question, not only a modeling one.

### S3 — Amortized / tiered LLM meta-controller (slow LLM sets policy; fast rule executes)
- **Mechanism/seam.** The LLM is called *rarely* — once per agent per reproduction, or every N ticks —
  to set the agent's rule parameters (θ, γ, δ, markup band); the deterministic rule policy runs every
  tick in between. Generalizes the existing once-per-tick `decide_markup`.
- **Value/open question.** The *architecture* is a known pattern (hierarchical / System-1–2 /
  manager-worker control; Simon bounded rationality — **verify anchor**), so the contribution is NOT the
  design but the **measurement**: a cost/fidelity frontier (LLM calls per unit simulated time vs
  behavioral fidelity) that the ABM-LLM literature lacks. Frame it as tooling/feasibility + a
  measurement result, not a novel mechanism.
- **Germaneness.** High, but it does NOT dissolve the GA↔harness exclusion *for free*: the constructor
  refuses `decisions!="rule"` under reproduction because a **born child needs a model capability grant**
  (scoped-endowment POLA) — letting the LLM set heritable params still requires wiring that grant into
  `make_child` (the named deferred seam), plus accepting that any LLM-in-reproduction **breaks the
  byte-identical parity firewall** (only the deterministic *fallback* is reproducible, not the LLM path).
  So S3 is enabling but carries real, specific plumbing.
- **Risk.** Low — bounded call volume, fail-closed; determinism only on the fallback path.
- **Falsifiability.** Fidelity vs a full-per-tick LLM arm and vs the rule; cost measured in calls.
- **Verdict.** **Recommend (enabling)** — it makes S1 affordable and opens the reproduction seam to the
  LLM; value is the frontier measurement, and the plumbing above must be scoped honestly.

### S4 — A standard mechanism-validity harness (generalize H4 + degradation guard)
- **Mechanism/seam.** Promote `assert_llm_ran`, `fallback_rate`, `compare_trade_backend_to_rule`, and
  `distribution_distance` into a documented **falsification protocol**: for any LLM tier, prove (i) the
  LLM actually decided (not silent fallback), (ii) it changed the outcome beyond seed noise, and (iii)
  it did so *for the modeled reason* (a mechanism check: right metric AND right heterogeneity/variance,
  not a non-explanatory shortcut).
- **Value/open question.** The single highest *methodological* value: the ABM-LLM literature has no
  standard test that an "LLM reproduced the stylized fact" result is not an artifact (the review's
  binding validity caution). This model already has the primitives; nobody has packaged them.
- **Germaneness.** Very high — the instruments exist; this is consolidation + doctrine, minimal new code.
- **Risk.** Very low.
- **Falsifiability.** It *is* the falsifiability layer — self-justifying.
- **Verdict.** **Strong recommend, do first.** It is a prerequisite for trusting S1/S2/S5 and is itself
  a publishable contribution to how the field validates agentic-harness claims.

### S5 — LLM as Hayekian expectation-former over public price signals
- **Mechanism/seam.** Via `request_value`: the LLM forms a next-period price/scarcity expectation from
  the PUBLIC prior-period gmean (already the `decide_markup` feature) + own state; the rule acts on it.
  No access to partner state (Invariant C1).
- **Value/open question.** Intended to operationalize the DGA paper's "herding as rudimentary
  expectation formation" and Hayek's price-as-information thesis.
- **Germaneness — fatal redundancy.** The mechanism ALREADY EXISTS: `decide_markup` is a `request_value`
  call over the PUBLIC prior-period gmean + own state. S5 is a **relabel of the built markup tier**, and
  once amortized (S3) it is simply "S3 applied to one parameter." It adds no new seam.
- **Risk.** Contamination is **near-fatal for the *discovery* claim**: you cannot scramble "forecast the
  next price" without destroying the task, and finance priors (mean-reversion, equilibrium anchoring)
  leak directly — so S5 can only ever be a *fidelity* experiment, not a discovery one. Also the
  "Hayekian" label invites a referee objection: an LLM anchoring on a global "equilibrium" is
  anti-Hayekian centralization (Invariant C1 — no partner state — must be foregrounded).
- **Verdict.** **Drop / merge into S3.** It is the existing markup tier relabelled; its distinctive
  claim (LLM as *discovery* expectation-former) is not falsifiable here. If pursued at all, run it as a
  one-parameter fidelity case of S3, not as a standalone strategy.

### S6 — LLM-mediated herding / crossover (which partner and which traits to imitate)
- **Mechanism/seam.** In `_herd`, instead of copying each trait at fixed rate k, the LLM chooses the
  imitation target + trait subset from own-state fitness signals (model-mediated; still a snapshot copy).
- **Value/open question.** Turns crossover into *social learning*: does LLM-guided imitation spread good
  strategies faster / avoid herding pathologies vs blind copying?
- **Germaneness.** High — the herding seam and snapshot mechanism exist.
- **Risk.** Moderate — cost per herding event; contamination.
- **Verdict.** **Conditional** — genuinely interesting but overlaps S1 (both are "LLM guides a GA
  operator"); pursue only if S1 shows LLM-guided operators pay off, to avoid two experiments answering
  one question.

### S7 — Evolving LLM *personas* as a heritable gene (F2 × GA)
- **Mechanism/seam.** Persona text is a heritable/mutable trait; selection acts on personas; the LLM
  conditions on the inherited persona.
- **Value/open question.** "Which personas survive market selection?" — evolutionary pressure on
  LLM heterogeneity.
- **Germaneness.** Medium — needs a text-genome + mutation-of-text seam (awkward in a scalar GA).
- **Risk.** High — persona conditioning is exactly where the F2 review found *survey-alignment
  degradation*; heritable text mutation is ill-defined; contamination-prone.
- **Verdict.** **Deprioritize** — high risk, weak fit to a scalar-genome GA, and the scientific payoff is
  murky. Revisit only if S1/S3 succeed and a text-genome is independently justified.

### S8 — LLM-as-judge endogenous fitness / selection bias
- **Mechanism/seam.** An LLM scores strategy "quality" and biases reproduction beyond wealth.
- **Value/open question.** Endogenous, richer fitness than wealth-per-capital.
- **Risk.** **High and structural** — this replaces the model's *objective* selection criterion (market
  survival) with LLM judgment, dissolving the very thing that makes the DGA a falsifiable model
  (selection becomes whatever the judge rewards → reward-hacking, non-explanatory). Contradicts the
  project's validity spine.
- **Verdict.** **Reject (as a selection operator).** Keep LLM judgment strictly OUT of the fitness
  criterion; if used at all, only as an *observer* metric (S9), never as selection.

### S9 — LLM as scientist-in-the-loop (counterfactuals / explanation), not as an agent
- **Mechanism/seam.** The LLM proposes ablations, generates hypotheses about emergent outcomes, and
  explains runs — outside the agent decision loop.
- **Value/open question.** Accelerates analysis; complements S4.
- **Germaneness.** N/A to *agent* integration — it is tooling, not agent decision-making.
- **Verdict.** **Out of scope here** (it is not "integration of LLMs with agent decision-making"); note
  it as useful auxiliary tooling, not a strategy for this question.

### S10 — LLM as an adaptive *operator-rate / schedule* controller (added on review)
- **Mechanism/seam.** Once per *population* per N ticks, the LLM reads ABSTRACT population signals
  (diversity, convergence, capital trend, fallback rate) and sets the GA's *control* parameters — the
  mutation rate `r` / step size, or the crossover rate `k` — for the next window. It steers the search;
  it never touches an individual agent's action.
- **Value/open question.** Directly tests the DGA paper's RQ3 (does the mutation rate self-regulate — rise
  to search, fall at convergence?) by letting an LLM *do* that regulation and comparing to the emergent
  self-regulation and to fixed/scheduled rates. It is the **best value/risk ratio** of any strategy here.
- **Germaneness.** High — a model-level (not per-agent) hook; no born-child capability grant needed, so
  it side-steps S3's plumbing problem.
- **Risk.** **Lowest of the LLM-in-GA strategies:** one call per population per window (cheapest);
  contamination is minimal because the signals are ABSTRACT (diversity/convergence scalars scramble
  cleanly — no Sugarscape surface to recognize); deterministic fallback to a fixed schedule.
- **Falsifiability.** LLM-controlled `r` vs (i) fixed `r`, (ii) a hand-designed schedule, (iii) the
  emergent self-regulation — on time-to-convergence and final fitness.
- **Verdict.** **Strong recommend** — cheap, low-contamination, directly answers an open RQ the model was
  built for, and composes with S3/S4. (Method lineage: adaptive/self-adaptive operator control in EC —
  novelty = LLM as the controller + the economic RQ. **Verify.**)

---

## 3. Comparative review

*Novelty is stated honestly after review: most strategies are "known method, new domain/measurement";
only S4 is novel as method (a validity doctrine). All novelty claims are hypotheses to verify.*

| Strategy | Honest novelty | Germaneness | Risk | Cost | Falsifiable | Verdict |
|----------|---|:---:|:---:|:---:|:---:|---------|
| S4 validity harness | novel *as method* (packaging of 02 §4 + the LLM-ABM validity-critique line) | Very high | Very low | Low | is the layer | **Do first** |
| S10 adaptive operator-rate controller | known EC method, LLM controller + economic RQ | High | **Lowest** | **Lowest** | Yes | **Do early** |
| S3 amortized meta-controller | known control pattern; novelty = cost/fidelity *measurement* | High (real plumbing) | Low | Low | Yes | **Enabling** |
| S1 LLM directed mutation | ELM/FunSearch/LMX method, new domain + endogenous selection | High | Med (contam) | Med-High | Yes (two-control) | **Flagship (economics)** |
| S2 evolving LLM programs | DGM/ADAS direction + novel confinement+selection framing | Med (new surface) | **High (security)** | High | Hard | **Separate gated track** |
| S5 Hayekian expectations | — (relabel of existing `decide_markup`) | redundant | Med | Med | fidelity only | **Drop / merge into S3** |
| S6 LLM herding/crossover | social-learning on the crossover seam | High | Med | Med | Yes | Conditional (subsumed by S1) |
| S7 evolving personas | F2 × GA | Med | High | High | Weak | Deprioritize |
| S8 LLM-judge selection | — | High | **breaks validity** | Med | No | **Reject** |
| S9 scientist-in-the-loop | — | not agent integration | Low | Low | — | Out of scope |

---

## 4. Recommended selection and sequence (hardened after review)

Two reviews (adversarial + methodological-genealogy) converged: the recommended set must (a) state its
novelty honestly, (b) **pick a lane** — the DGA *economics* question vs the *agentic-harness/security*
question — rather than serve both, and (c) front-load the cheapest, least-contaminated, most-falsifiable
work, not the most-redundant. The result:

**Track A — the DGA economics question (core, do now):**
1. **S4 — validity harness (do first).** Honestly a *packaging* of `02` §4 + the field's validity-critique
   line, but a prerequisite and a genuine methodological contribution: a standard falsification protocol
   for LLM-in-ABM claims. Nothing downstream is trustworthy without it.
2. **S10 — adaptive operator-rate controller (do early).** Best value/risk: cheapest, lowest
   contamination (abstract signals), and it directly answers the model's own RQ3 (mutation-rate
   self-regulation). The ideal first *substantive* LLM-in-GA experiment.
3. **S3 — amortized meta-controller (enabling).** Opens the reproduction seam to the LLM and yields the
   cost/fidelity frontier — scoped with its real plumbing (child-capability grant; parity-firewall break).
4. **S1 — LLM directed mutation (flagship economics arm).** Re-scoped to its honest novelty and run with
   the **two-control** falsification (vs random AND vs a strong non-LLM informed optimizer) so a positive
   result means "informed by economic understanding," not "a generic optimizer."

**Track B — the agentic-harness/security question (separate, gated):**
5. **S2 — evolving LLM programs in confinement.** Spun out as its own project (different lane, different
   audience), gated on S4 + a `@security` clearance. This is the model's distinctive contribution to the
   AI-safety/agentic-harness literature (POLA-confined, objectively-selected, falsifiable self-modifying
   agents) — but it must not be conflated with Track A's economics.

**Dropped / rejected, with reasons:** **S5** (a relabel of the built `decide_markup` markup tier; its
"discovery expectation-former" claim is not falsifiable — finance priors leak); **S6** (subsumed by S1 —
pursue only if S1 shows LLM-guided operators pay off); **S7** (weak fit to a scalar genome + F2's known
survey-alignment degradation); **S8** (**rejected** — an LLM in the *fitness* criterion destroys the
objective market selection that makes the model falsifiable); **S9** (auxiliary tooling, not agent
integration).

## 5. Cross-cutting cautions (binding)
- **Contamination is the field-wide threat, and harder to control than it looks.** Two distinct leaks:
  (i) *surface retrieval* (the LLM recognizes "Sugarscape" and recalls good parameters) — addressed by a
  scrambled-domain arm; and (ii) *general optimizer priors* (the LLM is simply a competent hill-climber),
  which scrambling does NOT remove. A discovery claim therefore needs the **two-control** test: beat both
  random variation AND a strong non-LLM informed optimizer. Held-out landscapes test generalization, not
  non-retrieval. This is Felin et al.'s unprestatability/frame-problem objection operationalized — treat
  it as the binding validity bar (part of S4), not a footnote. S10's abstract signals are the cleanest on
  this axis; S5's price-forecast task is the dirtiest (cannot be scrambled) — which is why S5 is dropped.
- **Keep LLM judgment out of selection** (S8) — selection must stay the objective market criterion.
- **Cost and determinism** are managed by S3 (amortization) + the fail-closed mediated seam.
- **Positioning claims are hypotheses** until `@reference-manager` verifies them against the literature.

## 6. Next step
Select from §4; for the chosen set, `@reference-manager` verifies the novelty/positioning against the
corpus, then each becomes a Rule-9 plan (mechanism spec → adversarial/hygiene audit → implementation →
focused experiments under the S4 validity harness).
