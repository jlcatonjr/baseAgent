# Addendum, 25 November 2026: Experiment 2 production readiness

*Records the operator's rulings of 25 November 2026 (Jim, in session, by picker) for the plans that take Experiment 2
from its built code to its confirmatory runs. The plans themselves (EP1–EP10, a metaplan coordinating them) are working
files under the gitignored `tmp/by-week/2026-W48/exp2-prod-readiness/`. This addendum sits beside the metaplan of
16 November (`METAPLAN.md` in this folder) and changes nothing in it.*

## Why the plans exist

An audit of `dev/main` at `94127ccb` (25 Nov) found the Experiment 2 code built and merged, but no paid confirmatory
run possible yet. `identity.require_paid_exp2` refuses because:
- the configuration is a draft;
- it lists open decisions;
- the harness, wheel, Python, card pins and spend caps are blank.

What remains is decisions, the battery freeze (E2-4), the planning pilot (E2-3), the counts (E2-6), the registration
(E2-10a, E2-10b), the v1.3.0 release and the approval (B10). Three pieces are unbuilt:
- the reworded legal-question test and the `default` setting (E2-11);
- the throughput probe (X27);
- the X9 screens.

## Rulings (Jim, 25 Nov 2026, picker)

| Item | Ruling |
|---|---|
| X11-n | Adopted: buyers' index-misread counts are reported labelled as an upper bound (`decisions.csv`). |
| X9 | Met by a new report-only reliability screen keyed to each frozen card's `template_sha256`, run after the battery freeze and before the planning pilot. Any pass rule or gate is the PI's (X28; X6 precedent) (`decisions.csv`). Built as `experiments/exp2/card_screen.py` (#505); the PI chose report-only (D3-01). |
| Rule 9 cadence for these plans | Per-wave batching: @adversarial and @conflict-auditor review each plan's remaining steps once per wave and at each PR, **and after any step that changes a plan's scope**. This applies to these plans only, as the 16 Nov ruling did for P01–P11. |
| Release-script reviews | The second review of the v1.3.0 release scripts, formerly by the infrastructure coordinator session, is done by a new infrastructureManagement session. Nothing is executed until it has reviewed. |

## Boundaries that bind every plan

- **X28.** "operational decisions for this release are the operator's (Jim): the caps, the ceiling, how the plans are
  split, and how runs are scheduled; the decisions that go into the registration stay the PI's: the cells, the
  contrasts, the settings, and the stopping and breach rules".
- **Paid calls.** No agent makes a paid model call. Every live run needs:
  - an operator at a terminal;
  - the PI's D26;
  - the operator's go;
  - an approval file on `origin/main` that names who runs it.
- **D9.** Nothing from Experiment 1's LLM-arm results enters these plans.
