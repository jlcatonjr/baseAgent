# 02 · The Informed-Control Catalogue — the WHY gate and the controls each ABM owes

**Project:** `Projects/AgentHarnessExperiments/` (P5) · **Date:** 2026-09-07
**Author:** Claude (Opus 4.8, ResearchTeam primary-producer role) · **Status:** DRAFT (audit-ready)
**Grounding:** `augment/validity.py`, `experiments/harness/metrics.py`, `runner.py` `[INTERNAL]`; controls
from the handoff/TAXONOMY/GLOSSARY `[INTERNAL]`; external anchors verbatim from `references/bibliography.bib`.

---

## 1. The falsification spine (S4)

A within-model harness result counts only after it clears three gates, **in order**
(`augment/validity.py:13–23` `[INTERNAL]`):

1. **RAN (H4).** The augmented tier actually decided; it did not silently fall back to the deterministic
   rule. `assert_tier_ran(decided, configured)` raises if a configured tier produced zero decisions
   (`validity.py:31–39` `[INTERNAL]`) — a green rule-model result must never be mistaken for a working
   augmented run.
2. **MOVED.** The tier shifted the outcome beyond same-config seed-to-seed noise:
   `exceeds_noise(shift, noise_floor)` returns true only when `shift > noise_floor + margin`
   (`validity.py:73–76` `[INTERNAL]`). Necessary, not sufficient — a tier can move an outcome for the
   wrong reason.
3. **WHY (the contamination two-control bar).** The tier beat **both** a *random* control **and** a strong
   non-LLM *informed* control: `two_control(treatment, random_control, informed_control)` returns
   `(beats_random, beats_informed)` (`validity.py:80–92` `[INTERNAL]`). The rationale, stated in the
   module docstring: surface-scrambling removes recognition but not a generic optimizer's priors, so an
   "informed by understanding" claim must out-perform a *competent blind optimizer*, not merely random
   variation (`validity.py:16–19` `[INTERNAL]`).

**The honest ceiling is built in.** Passing all three is "NECESSARY, NOT SUFFICIENT — it drives residual
doubt to human review, it does not prove a mechanism valid" (`validity.py:21–22` `[INTERNAL]`). This is
the same honesty the taxonomy attaches to Invariant I, which *decays with altitude and range*: binding for
a discrete choice, near-vacuous for a continuous price (component 00 §4; handoff `:40–43` `[INTERNAL]`).

## 2. The report is honest about partial completion

`mechanism_report(...)` runs the three gates and returns a `MechanismReport` whose `verdict` is the first
failing gate, or `SUPPORTED-necessary-not-sufficient` if all pass (`validity.py:96–143` `[INTERNAL]`). The
critical design property for this project: gates 2 and 3 are evaluated **only when their inputs are
supplied**, so a partial report — "ran + moved, controls pending" — is representable and is honestly
labelled `INCONCLUSIVE-necessary-gates-pending`, never silently upgraded to SUPPORTED
(`validity.py:113–116`, `:139–141` `[INTERNAL]`).

The runner wires this to the per-cell control hook. `run_spec` computes the treatment metric across seeds,
the P0-baseline metric across the same seeds, the noise floor (a split-half distribution distance on the
baseline), and the shift (treatment vs baseline); it then reaches the WHY gate **only if
`spec.informed_control is not None`** (`runner.py:63–84` `[INTERNAL]`). When the control is absent, the
result carries `why_pending: True` and the note *"INCONCLUSIVE-by-design until a per-cell informed control
is registered (S5)"* (`runner.py:92–95` `[INTERNAL]`). **Every built within-model cell is in exactly this
state today** — the registry ships no `informed_control` callbacks, so every cell reports INCONCLUSIVE by
design.

An `informed_control` unavailable-but-attempted is handled with the same fail-closed discipline: passing
`float('nan')` yields `beats_informed=False` (the claim is NOT met), because `two_control`'s comparator
treats any NaN operand as "not beaten" (`validity.py:88–90` `[INTERNAL]`).

## 3. The per-phenomenon metrics

The WHY control must out-score the treatment *on the cell's metric*. The metrics are the scalar-per-model
extractors in `experiments/harness/metrics.py`, each reading only public model observables — never
agent-private θ (`metrics.py:4–6` `[INTERNAL]`):

| Metric key | Extractor | Reads | Direction note |
|------------|-----------|-------|----------------|
| `segregation` | `mean_same_kind_fraction()` | Schelling grid | higher = more segregated (hypothesis-dependent; see §5) |
| `gini` | `gini(_wealth_values(model))` | Sugarscape/DGA wealth (sugar + spice) | higher = more unequal |
| `ce_gap` | `\|mean realised trade price − CE price\|` | ZI market transactions | **lower = better** convergence (`metrics.py:37–42`) |
| `firm_top_share` | `largest_firm_size()/n_max` | Axtell firms | higher = more concentration |
| `mean_effort` | `mean_effort()` | Axtell firms | higher = less effort collapse |
| `free_rider` | `free_rider_share()` | Axtell firms | (declared; no built row uses it) |

`ce_gap` returns `NaN` when there are no transactions (`metrics.py:41–42` `[INTERNAL]`), and the runner's
JSON encoder maps NaN to null (`runner.py:107–108` `[INTERNAL]`) — the honest representation of "no
datum," not a fabricated zero. The MOVED gate and the noise floor both use the injected two-sample
`distribution_distance`, hard-imported from `models.sugarscape_genetics` (`metrics.py:68–72`;
`validity.py:66–70` `[INTERNAL]`) — the one place the generic metric layer couples to a model module, kept
as an injection so `augment` never imports a model.

## 4. The owed informed controls, per ABM

The handoff and taxonomy name the specific non-LLM strategy each ABM must register before its WHY gate can
resolve. **None of these is built** — each is the "make-or-break" step for its cell (handoff §4 step 2
`[INTERNAL]`).

| ABM · cell | Informed control the LLM must out-score | Metric · direction | Source `[INTERNAL]` |
|------------|------------------------------------------|--------------------|----------------------|
| **SCH-W1** | a **best-response utility-maximizing mover** — relocate to the empty cell maximizing same-kind fraction — vs the random (ZI-style random legal move) control | `segregation`; direction decided per hypothesis | handoff `:130–132`; TAXONOMY §3.1 |
| **SUG-W1** | a **greedy / optimal forager** (best-response movement over the vision candidate set) | `gini` | handoff `:151–153`; TAXONOMY §3.2 |
| **AX-W1** | the **golden-section best-response** mobility itself — does an LLM *migration* choice beat mechanical best-response mobility? | `firm_top_share` | handoff `:153–154`; TAXONOMY §3.4 |
| **ZI-W1** | a **GD/ZIP adaptive trader** (Gjerstad–Dickhaut / ZIP) — the informed control still *owed* because ZI-C is *already* the random arm | `ce_gap`; lower is better | handoff `:157–158`; GLOSSARY §"informed control"; TAXONOMY §3.3 |
| **DGA-W2** | an **elitist informed nudge on θ** (beat random mutation AND the elitist nudge) | `gini` | TAXONOMY §4 (DGA-W2); live README `:60–66` |

**The ZI case is the load-bearing subtlety.** In the ZI market, the built zero-intelligence baseline
(ZI-C) posts a *random* price subject only to a no-loss budget rule (Gode and Sunder 1993) — so ZI-C *is*
the random control (gate 3a), not the informed control (gate 3b). The LLM therefore "has almost nothing to
beat," and the owed informed control is a Gjerstad–Dickhaut / ZIP adaptive trader (GLOSSARY
§"Theory-null vs informed control" `[INTERNAL]`). This is why the taxonomy calls ZI-W1's *first
deliverable* "building that informed control," not running the cell (TAXONOMY §3.3 `[INTERNAL]`).

**Theory-null ≠ informed control (a distinction the DGA political-economy cells depend on).** A
theory-null is a bound the treatment must *not exceed / must track* — e.g. AgenticCapital's
carrying-capacity ceiling, proved to hold for *any* agent — and it feeds the RAN/MOVED gates and the
calibration drills; it is **not** something the LLM can "beat," so it is not an informed control (GLOSSARY
`[INTERNAL]`). DGA-B1's silent-cartel reading uses the carrying-capacity ceiling as exactly this
theory-null: the LLM population must sit *systematically below* it with per-capita profits high — a
phenomenon the zero-intelligence baseline cannot produce, and a qualitative WHY-gate check rather than a
scalar control (TAXONOMY §4 DGA-B1; GLOSSARY §"Silent-cartel signature" `[INTERNAL]`).

## 5. `higher_is_better` must be decided and written down

`two_control` and `mechanism_report` both take `higher_is_better` (default `True`), and the comparator
flips accordingly (`validity.py:81`, `:88–91`, `:112` `[INTERNAL]`). For `ce_gap`, lower is better
(`metrics.py:37` `[INTERNAL]`), so a ZI cell must pass `higher_is_better=False`. For `segregation`, the
direction *depends on the hypothesis* — is the claim that cognition *averts* tipping (lower segregation is
"better" for the treatment) or *accelerates* it? The handoff makes this an explicit administrator decision
that must be documented before running, "or the WHY gate is ambiguous" (handoff `:139`, `:174–176`
`[INTERNAL]`). This project records the requirement; it does not decide the direction (that is a run-time
hypothesis choice, and no run is performed here).

## 6. Why every cell is INCONCLUSIVE-by-design today

Chaining §2–§4: the runner can reach RAN (the H4 asserters at construction) and MOVED (treatment vs the P0
baseline), but it *cannot synthesize the WHY control* — that is a per-cell, ABM-specific strategy the
runner has no way to invent (`runner.py:6–10`, `:75–79` `[INTERNAL]`). So until a `spec.informed_control`
is registered, each built cell is honestly stuck at `INCONCLUSIVE-necessary-gates-pending`. The registry
ships none. Therefore:

- **This is a feature, not a gap in the documentation.** The infrastructure refuses to over-claim: a cell
  that "moved the outcome" is reported as INCONCLUSIVE, not SUPPORTED, until it also clears the
  contamination bar. The known refinement the handoff flags — passing the already-computed `t_vals`/`b_vals`
  into the callback so every cell's control is cheap — is a ~10-line `run_spec` change, still to be made
  (handoff `:135–139`, §5 `[INTERNAL]`).
- **Registering the Schelling informed control is the highest-leverage single piece of work** in the whole
  program: "without it every cell is stuck at INCONCLUSIVE — you can say 'the LLM changed the outcome' but
  not 'for the modeled reason'" (handoff `:127–129` `[INTERNAL]`).

## 7. Findings (RQ2)

1. The S4 WHY gate is a two-control contamination bar (`two_control`, `validity.py:80–92` `[INTERNAL]`);
   passing it is necessary, not sufficient (`validity.py:21–22` `[INTERNAL]`).
2. Every built within-model cell reports `INCONCLUSIVE-necessary-gates-pending` today, by design, because
   no `spec.informed_control` is registered (`runner.py:92–95` `[INTERNAL]`).
3. The owed informed controls are named per ABM (§4): SCH best-response mover, SUG greedy forager, AX
   golden-section best-response, ZI GD/ZIP adaptive trader, DGA-W2 elitist θ nudge. The ZI control is
   doubly owed because ZI-C already *is* the random arm (Gode and Sunder 1993; GLOSSARY `[INTERNAL]`).
4. `higher_is_better` / hypothesis direction must be fixed and documented per cell before any run
   (`validity.py:112`; handoff `:139` `[INTERNAL]`).

*No control is implemented and no cell is run in this component; it catalogues the contract and the debt.*

---

## References

Gode, Dhananjay K., and Shyam Sunder. 1993. "Allocative Efficiency of Markets with Zero-Intelligence Traders: Market as a Partial Substitute for Individual Rationality." *Journal of Political Economy* 101 (1): 119–137. https://doi.org/10.1086/261868.

Alchian, Armen A. 1950. "Uncertainty, Evolution, and Economic Theory." *The Journal of Political Economy* 58 (3): 211–221. https://www.jstor.org/stable/1827159.
