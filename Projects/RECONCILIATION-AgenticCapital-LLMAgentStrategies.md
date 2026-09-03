# AgenticCapital ⇄ LLMAgentStrategies — Overlap Analysis and Reconciliation

**Date:** 2026-09-03 · **Author:** Claude (Opus 4.8), on operator request
**Scope:** `Projects/AgenticCapital/` and `Projects/LLMAgentStrategies/` on baseAgent, and the harness
code each assumes (`models/zi_traders.py`).
**Purpose:** Determine whether the two projects duplicate work; put them in conversation; recommend how
to reconcile them so no distinct contribution is lost and no effort is duplicated.

---

## 1. Executive summary

The two projects are **not duplicates.** They are two halves of one experiment that were built
independently and — the telling evidence — **never reference each other.** AgenticCapital supplies the
*theory* (machine-checked predictions for an evolutionary market with entry/exit and a hard population
ceiling); LLMAgentStrategies supplies the *method* (how to wire an LLM into a canonical model safely, and
how to falsify the claim that it did anything). They **converge on one shared object** — the
zero-intelligence (ZI) trader used as the strict control against which an LLM agent must prove itself —
and on one shared principle — the capability boundary that keeps a model, not the LLM, the authority on a
legal action.

The overlap is not uniform, and the honest verdict differs by seam: the two projects are **complementary
on mechanism validity** (a theory-derived null and an empirical protocol are different objects that
compose), **contradictory on the ZI-trader institution** (below), and **partly redundant on the POLA
boundary** (the same capability principle is now re-stated in at least three places, with its home thesis
in a fourth project, `Projects/ABMFrameworks`).

The contradiction must be resolved before either project can claim the other's results. It has **two
independent axes that the word "ZI-trader" bundles together**, and separating them is what makes the fix
cheap:

- **Auction microstructure.** The existing harness (`models/zi_traders.py`) is a **continuous double
  auction (CDA)**; AgenticCapital's *concrete* wave-4 results are about a **multi-unit uniform-price call
  auction with capacity `Q`.** Only the efficiency / price-convergence / welfare-vs-volume-clearing
  claims are microstructure-specific.
- **The evolutionary layer.** AgenticCapital's headline population results — carrying capacity, extinction,
  Alchian selection — are proved at an **abstract institution interface** ("any profit vector with a
  realized-surplus cap `Smax` … independently of the entry rule and of agent cognition," `lean/README.md`
  §"Endogenous entry"). They are **not** intrinsically call-auction-bound. The reason they do not transfer
  to `zi_traders.py` is that the CDA has **no entry/exit, rent, or capacity** — it lacks the evolutionary
  layer, not that its auction form is wrong. That means the population ceiling could be tested by adding an
  entry/exit/rent/capacity layer *on top of the existing CDA*, without first building the full call auction.

The recommended reconciliation is **not a merge.** It is (a) a mutual cross-reference and a shared
glossary, (b) a decision on which market institution the LLM-trader experiment will actually run, and
(c) adopting AgenticCapital's population ceiling and calibration drills inside LLMAgentStrategies' S4
protocol **as a theory-derived null and a calibration battery** — *not* as S4's gate-3b "informed
control," which (as §3.3 explains) it is not. Kept apart, they risk publishing incompatible "ZI-trader"
claims; joined at these seams, each supplies what the other lacks.

---

## 2. What each project is

| | **AgenticCapital** | **LLMAgentStrategies** |
|---|---|---|
| **Artifact** | Lean 4 / Mathlib formal development (6 `.lean` files — 5 modules + a root import, ~3k lines) + a companion PDF/TeX + `HARNESS_ALIGNMENT.md` | Six markdown research docs + a verified BibTeX bibliography |
| **Kind of claim** | Machine-checked theorems (no `sorry`, no `axiom` *declarations*, no `native_decide`; the accepted proofs sit in the standard axiom envelope `{propext, Classical.choice, Quot.sound}` — not axiom-free); an implementation contract for the harness | arXiv-grounded strategy taxonomy; POLA integration paths; a falsification protocol (code in `augment/validity.py`) |
| **Market institution** | Multi-unit **uniform-price call auction**, order books, breakeven-prefix clearing, capacity `Q` | Assumes the existing **continuous double auction** `models/zi_traders.py` (§2.3) |
| **Evolutionary layer** | **Yes** — endogenous entry/exit, carrying capacity, Alchian selection (central) | **No** — ZI section is efficiency-across-periods; selection lives in the separate DGA project |
| **LLM's role** | An "LLM cell" in a 2×2 — two axes the sources state separately, admissibility (L0/L3) and cognition (ZI/LLM); theory predicts the LLM cell's population must obey the ceiling | The research object: raise the *altitude* of the LLM's decision (memory/reflection/planning) |
| **Validity stance** | Theory-derived predictions + calibration drills (extinction, conservation, ceiling, fidelity tables); "silent-cartel signature" | Empirical three-gate protocol S4: RAN (H4) → MOVED (beyond seed noise) → WHY (two-control contamination bar) |
| **Authorship / audience** | Vallier / Caton / Schuler; prepared for John Schuler (ZITAgda author) | Claude Code in the researchteam role; baseAgent methods contribution |
| **Maturity** | Proofs complete; **no harness code yet** (the alignment doc is a contract for code to be written) | Harness code exists (`augment/validity.py`, `models/zi_traders.py`); integration staged, mostly unbuilt |

---

## 3. Where they intersect (complementarity, redundancy, shared framing)

### 3.1 The ZI-trader as the strict control (strong overlap — same idea, two market definitions)

Both projects put the **zero-intelligence trader at the centre as the baseline an LLM must beat.**

- LLMAgentStrategies §2.3 calls ZI-C "the **strictest control arm** in the repo: a cheap falsification
  instrument," notes ZI-C has been near-efficient since Gode–Sunder (1993), and sets a non-negotiable
  acceptance test: the LLM tier "must **beat ZI-C efficiency across periods** … or it is reverted."
  **(Corrected in R3 F-R3.6:** ZI-C is *already* ~99% allocatively efficient, so efficiency has no
  headroom — the LLM/informed discriminator must be **price convergence** (Smith's α / RMSD-from-CE), not
  efficiency; doc-02 §2.3 and doc-04 inherit this correction.)
- AgenticCapital predicts the ZI cell mechanically: "ZI cells should track the ceiling
  mechanically; if LLM populations sit *systematically below* it while per-capita profits stay high, that
  is the silent-cartel signature … a phenomenon the ZI baseline cannot produce" (`lean/README.md` §"Using
  it to predict the simulations", pt. 1).

Both cite **Gode–Sunder (1993)** as the reason ZI is a hard bar. This is the same scientific move. **But
the institution differs** (§4 below), so the two "ZI controls" are not interchangeable, and the metric
differs too — LLMAgentStrategies measures *allocative efficiency across periods*; AgenticCapital measures
*time-average population against a formal ceiling.* This is the overlap most in need of reconciliation:
one shared idea, two operationalizations that do not yet talk.

### 3.2 The capability / POLA boundary (partly redundant — one principle, restated in ~4 places)

Both projects encode baseAgent's defining thesis — *the model owns legality; the agent only expresses
admissible actions* — but this is the seam where the honest label is **redundancy**, not just parallel
discovery, because the principle is already stated and already implemented elsewhere in the repo:

- **In code:** `models/zi_traders.py`'s docstring — "the market's core invariant" is that "an out-of-range
  answer fails closed to the ZI random price, so the LLM can never bid above its value or ask below its
  cost" — enforced by the **model-owned range passed to `request_value`**.
- **As LLMAgentStrategies "Invariant I":** "the concrete action … is always drawn from a model-enumerated
  legal set, and a bad answer fails closed" (doc 02 §1), which even notes the gate *weakens* on a
  continuous price range.
- **As AgenticCapital §4 "Admissibility as endowments":** `bid ≤ value` / `ask ≥ cost` as "capability
  constraints on the market handle … an agent's endowment simply cannot express an inadmissible order."
- **Home thesis:** doc 02 §1 itself attributes the underlying "adversarial principal" argument to
  `Projects/ABMFrameworks` — a fourth location the two projects don't reconcile against.

Two corrections to an earlier, too-generous reading:

1. **AgenticCapital §4 is not yet implemented — it is a *design*, not an existing seam.** In the current
   code, admissibility is enforced in the **range** (`[1,value]` / `[cost,ceiling]`) handed to
   `request_value` and by the agent's own draw, **not in the capability**: `MarketHandle.post_bid/post_ask`
   forward *any* integer price with no admissibility check. AgenticCapital's design — "the endowment simply
   cannot express an inadmissible order" — requires *moving* the constraint into the handle. That is real,
   un-built work, and AgenticCapital's "one-line difference / cleanest possible experimental control" (L0
   vs L3 as the handle with/without the constraint) is a *proposal*, not a switch already present.
2. Once built, AgenticCapital's L3-vs-L0 *would* be a concrete, theorem-backed instance of Invariant I and
   would answer the "gate stops constraining much on a continuous range" worry — by relocating the
   constraint from the range into the capability. That is a reason to build it, and a reason for the two
   projects to converge on **one** statement of the boundary rather than a fourth restatement.

### 3.3 Mechanism validity (strong overlap — complementary halves of one protocol)

Both projects independently concluded that "the LLM reproduced the stylized fact" is not a trustworthy
result, and both built machinery to guard against it — but from opposite ends.

- LLMAgentStrategies **S4** (`04-mechanism-validity-protocol.md`, code `augment/validity.py`): an
  *empirical* three-gate falsifier — RAN (did the tier decide, H4), MOVED (beyond same-config seed
  noise), WHY (beats **both** a random and a strong non-LLM *informed* control). It explicitly flags "the
  second control is the hard one" and admits that where an informed control "cannot be built the honest
  report is INCONCLUSIVE."
- AgenticCapital: a *theory-derived* null and calibration battery — the carrying-capacity ceiling
  `time-average population ≤ 2·Q·(vMax − cMin)/c` holds "**independently of … agent cognition**," plus
  four free drills (extinction, conservation, ceiling, kernel-checked fidelity tables) any harness must
  pass "before any real run," plus a specific positive discriminator (the silent-cartel signature).

These are **two halves of one validity story — but they fill different slots, and it is important not to
conflate them** (an earlier draft did):

- AgenticCapital's ceiling is a **cognition-independent upper bound** — proved to hold for "any agents,
  however clever." In S4 terms it is **not** a gate-3b *informed control* (which is a competitor the LLM
  must *out-score*); it is a **null/calibration baseline** the LLM population must *not exceed*.
  **(Refined in R3 — `docs/reconciliation/R3-validity-report.md` F-R3.2:** the S4 verdict is computed only
  from `ran/moved/beats_*` and has no slot for "population ≤ bound", so the ceiling is **not** even a
  RAN/MOVED verdict input — it lives *outside* the verdict as an R4 pytest calibration drill whose result is
  reported *beside* the `MechanismReport`, and `augment/validity.py` stays unchanged.) "Beating" it is
  impossible by theorem, so it cannot occupy the "beats_informed" slot regardless.
- The **silent-cartel signature** (LLM population sitting *systematically below* the ceiling while
  per-capita profits stay high) is a **positive mechanism discriminator** — a specific "right for the
  right reason" test S4's generic two-control does not currently supply for this model. This is the more
  novel contribution and belongs in the WHY gate's *qualitative* half, not as a scalar control.
- S4's genuinely hard, still-**unbuilt** piece — a strong non-LLM *informed* trader for gate 3b — is **not
  supplied by AgenticCapital.** ZI-C is random-within-budget (Gode–Sunder's whole point), so it is S4's
  *random* control (gate 3a), which the code already fails closed to; the informed control still needs a
  hand-coded smart trader (e.g. a Gjerstad–Dickhaut / ZIP-style adaptive strategy). Naming this honestly
  is part of the reconciliation: AgenticCapital closes the *null/calibration* gap for the ZI model, not the
  *informed-control* gap.

---

## 4. The latent contradiction: one name, two *independent* axes of difference

This is the reconciliation item that cannot be deferred, because if left implicit each project could
publish a "ZI-trader" result the other's readers would (wrongly) assume transfers. The crucial point —
missed in an earlier draft that blamed everything on "CDA vs call auction" — is that **two independent
axes** are bundled under the one term, and only one of them is about the auction form:

**Axis 1 — auction microstructure (CDA vs call auction).** This governs the *microstructure-specific*
results only: allocative efficiency, price convergence, and the welfare-max-vs-volume-max clearing finding.

| | AgenticCapital wave-4 | `models/zi_traders.py` |
|---|---|---|
| Auction form | Multi-unit **uniform-price call auction** (one clearing price/round) | **Continuous double auction** (single outstanding bid/ask, sequential fills) |
| Clearing | Breakeven-prefix, capacity `Q` per round | Order-book crossing, integer prices, per-period reset |
| Price rule | `p* = k·bid + (1−k)·ask` on the marginal cleared pair | best-bid/best-ask crossing |

**Axis 2 — the evolutionary layer (present vs absent).** This governs the population results, and it is
where the two projects actually diverge in substance:

| | AgenticCapital | `models/zi_traders.py` |
|---|---|---|
| Entry / exit | **Endogenous** (spawn on `σ < bankroll`; bankruptcy exit); population evolves | **None** — fixed traders, `reset_period()` each period |
| Rent / capacity | rent `c` per round; capacity `Q` | neither |
| Carrying capacity | `carrying_capacity`, `extinction`, Alchian — proved at the **abstract** interface | Not applicable (no population dynamics) |

Consequences (corrected):
1. **The carrying-capacity and Alchian theorems are abstract over institution, not call-auction-bound.**
   `lean/README.md` proves them for "any profit vector with a realized-surplus cap `Smax` … independently
   of the entry rule and of agent cognition." They fail to apply to `zi_traders.py` because the CDA lacks
   **Axis 2** (entry/exit/rent/capacity) — *not* because its auction form is wrong. So the population
   ceiling can be obtained by adding an evolutionary layer **on top of the existing CDA**, without the
   microstructure swap. Only AgenticCapital's *concrete* wave-4 claims (`round_cap`, the fidelity tables,
   welfare-vs-volume clearing) require Axis 1. (There is a genuine internal tension to respect:
   `HARNESS_ALIGNMENT.md` §1 says the harness "must match exactly" the call auction — that demand is about
   the concrete wave-4 predictions, and should not be read as a precondition for the abstract population
   ceiling.)
2. **LLMAgentStrategies' "beat ZI-C efficiency" test is an Axis-1 (CDA) bar** (it says so: "ZI-C efficiency
   is specific to the continuous double auction"). AgenticCapital's "track the ceiling" test is an Axis-2
   bar. **They are not the same experiment**, though both are called the ZI-trader experiment.
3. AgenticCapital flags an Axis-2 blocker — the **attribution fence**: its concrete profit vector "is
   *aggregate-faithful but not individually-faithful*" and "an identity-preserving profit map is required
   before selection-grain results are built." Since selection/entry is what an LLM trader would be judged
   on, this fence must be discharged before an LLM cell is well-posed on any *selection-grain* result —
   whether the evolutionary layer sits on the call auction or on the CDA.

## 5. Relationship to the third project (context, not scope)

AgenticCapital's evolutionary layer (entry/exit, Alchian selection, "selection can do the work of
rationality") is conceptually the **same market-as-evolution idea** as
`Projects/DistributedGeneticAlgorithms/` (market process as a distributed genetic algorithm:
selection = exit, reproduction = spawning). AgenticCapital is the *formal, verified* treatment of a
selection-with-entry market; DGA is the *simulated, sugarscape-based* treatment. They do **not** duplicate
(different institution — call auction vs two-good bilateral exchange — and different epistemology —
proof vs simulation), but any reconciliation glossary should name all three so the repo has one coherent
story: **DGA** (evolutionary market, simulated) · **AgenticCapital** (evolutionary market, proved) ·
**LLMAgentStrategies** (how an LLM plugs into any of these, and how to falsify that it helped).

---

## 6. Duplication verdict

**No duplicated *artifacts* — but the verdict must be given per seam, not as one blanket "complementary."**
One project produced Lean proofs + an implementation contract; the other, a strategy taxonomy + a Python
falsification harness. Those are not the same deliverable. But the three shared topics reconcile
differently:

- **Mechanism validity — complementary.** A theory-derived null/calibration battery and an empirical
  three-gate protocol are genuinely different objects that compose (§3.3). Caveat: AgenticCapital supplies
  the ZI model's *null and calibration* pieces, **not** S4's still-missing gate-3b *informed* control.
- **ZI-trader institution — contradictory.** One term, two markets, along two independent axes (§4). This
  is the item that, left implicit, yields incompatible published "ZI-trader" claims.
- **POLA / capability boundary — partly redundant.** The same principle is now stated in ~4 places (§3.2),
  and AgenticCapital's L0/L3-as-capability is a *design*, not existing code. The remedy is convergence on
  one statement, not a fourth restatement.

So the risk the operator sensed is real and is best named **coordination risk with a pocket of
redundancy** — two independent treatments of one experiment that never cite each other, split a single
term across two markets, and re-state a shared boundary. Reconciled at the seams of §3–§4, each supplies
what the other lacks; the one thing neither supplies (a strong non-LLM informed trader) is called out so
it is not mistaken for solved.

---

## 7. Recommended next steps (staged, non-destructive)

**R1 — Mutual cross-reference + shared glossary (cheap, do first).**
Add a short "Related projects" section to `LLMAgentStrategies/00-README.md` and
`AgenticCapital/lean/README.md` (or `HARNESS_ALIGNMENT.md`) pointing at each other and at DGA, and a
one-page glossary (this report can seed it) that fixes terms: *ZI-trader*, *auction microstructure (CDA vs
call auction)*, *evolutionary layer (entry/exit/rent/capacity)*, *admissibility / L0 / L3*, *carrying
capacity*, and — kept explicitly distinct — *theory-null* vs *informed control*. This alone removes the
"never reference each other" defect and the "informed null" equivocation. No code, no risk.

**R2 — Resolve the institution question along BOTH axes (a decision, then a scoped build).**
Decide, and state in both projects, (i) which *auction microstructure* the ZI-trader experiment uses and
(ii) whether it carries the *evolutionary layer* — these are independent choices (§4). Options, cheapest
first:
 - *Option A — CDA, no evolutionary layer (already built):* the LLM-trader work stays on `zi_traders.py`;
   AgenticCapital's population theorems are marked "target model (entry/exit) not yet built," its wave-4
   claims "target microstructure (call auction) not yet built." LLMAgentStrategies §2.3 proceeds unchanged.
 - *Option B — CDA + evolutionary layer (Axis 2 only):* add entry/exit/rent/capacity **on top of the
   existing CDA** to obtain the abstract carrying-capacity/Alchian *population* results without the
   microstructure swap. This is the *cheaper* route to AgenticCapital's headline predictions than a full
   call auction, and the earlier draft's "build the whole call auction" was over-scoped for that payoff.
 - *Option C — full call auction + evolutionary layer (both axes):* the only route to the *concrete*
   wave-4 claims (`round_cap`, fidelity tables, welfare-vs-volume clearing). Highest effort.
 - Any option that judges an LLM on *selection-grain* outcomes (B or C with an LLM cell) is **gated on
   discharging the attribution fence** first (identity-preserving profit map, `HARNESS_ALIGNMENT.md` §2).
 - *Recommendation:* **A now; B as the next scoped increment; C only if the wave-4 predictions are the
   research target.**

 **What "A now" does and does not authorize (a distinction the earlier draft blurred):** shipping the
 **ZI-C control** is free — `models/zi_traders.py`'s `main()` already runs it. *Running the LLM arm against
 it is a separate, gated step:* per LLMAgentStrategies doc 02 §5 the acceptance bar ("beat ZI-C") lives at
 **Stage 3** (F5 reflection, the *harness* seam) and presupposes Stage 2 (F4 memory) before it, so it sits
 behind Stage 1 (Schelling, the doc's stated highest-ROI/lowest-risk start),
 behind **confinement verification that is enforcement-unverified on macOS**, and carries an explicit
 base-rate expectation of **non-improvement** (a negative is "a fourth honest result," not a failure). R2
 therefore authorizes stating the institution decision and keeping the ZI control on, **not** jumping the
 LLM-trader run ahead of its staging and confinement gates.

**R3 — Adopt AgenticCapital's ceiling as S4's theory-null/calibration for the ZI model — NOT as its
gate-3b informed control (a distinction that matters).**
The ceiling is a cognition-independent *upper bound* proved to hold for any agent; S4's gate-3b informed
control is a competitor the LLM must *out-score*. They are opposite roles, so the ceiling **cannot** be
wired into `two_control`'s `informed` slot (it would be always-fail/metric-mismatched). Instead:
 - use the ceiling as a **calibration check reported beside S4** (an R4 pytest drill: does the LLM
   population sit at/below the theorem's bound; does wealth conserve round-to-round) — **not** a verdict
   input, since `mechanism_report` has no slot for it and the harness core stays unchanged (R3 F-R3.2);
 - add the **silent-cartel signature** (population systematically *below* the ceiling with high per-capita
   profit) as a **qualitative WHY-gate discriminator** specific to this model;
 - keep S4's gate-3b **informed control still open and owed** — it needs a hand-coded smart trader
   (Gjerstad–Dickhaut / ZIP-style), which AgenticCapital does **not** provide (ZI-C is the *random* control,
   gate 3a, which the code already fails closed to). Naming this prevents mistaking the null for the
   informed control (the trap doc 05's elitist-control design avoided for S1).

**R4 — Adopt AgenticCapital's calibration drills as harness tests.**
Turn the four drills (extinction, conservation, ceiling, fidelity tables in `HARNESS_ALIGNMENT.md` §5)
into `tests/` for whichever market model is chosen in R2 — they are "free sanity checks" that any ZI
implementation must pass, and they make the theory↔code correspondence enforceable in CI. (The
extinction/conservation/ceiling drills apply once the evolutionary layer exists, i.e. Option B or C; the
fidelity tables apply once the call-auction microstructure exists, i.e. Option C.)

**R5 — Governance.**
Run the citation/claim audit before either project is compiled; keep AgenticCapital's proofs as the
artifact of record (do not paraphrase theorems into prose that could drift from the Lean). Record the R2
institution decision where both projects can see it (the shared glossary from R1).

**Sequencing:** R1 (immediate, no risk) → R2 decision (state institution = Option A for now, both axes
named) → R3 (ceiling as null/calibration, informed control logged as open) on the CDA → R4 drills as they
become applicable → R2 Option B (evolutionary layer on the CDA) as a separate, fence-gated increment → R5
throughout. The LLM-trader *run* itself stays behind its doc-02 §5 staging/confinement gates regardless.

---

## 8. Sources (repository evidence)

- `Projects/AgenticCapital/HARNESS_ALIGNMENT.md`; `Projects/AgenticCapital/lean/README.md`; the Lean
  sources and `*_MANIFEST.md` (artifact of record for every theorem named above).
- `Projects/LLMAgentStrategies/{00-README,01-strategy-families-review,02-canonical-model-integration-paths,03-harness-integration-strategies,04-mechanism-validity-protocol,05-track-a2-and-track-b-plan}.md`.
- `models/zi_traders.py` (continuous double auction; `MarketHandle` capability; no entry/exit);
  `augment/validity.py` (S4 harness).
- Gode, Dhananjay K., and Shyam Sunder. 1993. "Allocative Efficiency of Markets with Zero-Intelligence
  Traders." *Journal of Political Economy* 101 (1) (cited by both projects;
  `LLMAgentStrategies/references/bibliography.bib`, XREF-VERIFIED).
- Context: `Projects/DistributedGeneticAlgorithms/` (market-as-GA, simulated).
