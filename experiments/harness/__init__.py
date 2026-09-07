"""experiments/harness — generalized infrastructure for running agent-harness experiments over the
baseAgent ABMs (the taxonomy in `Projects/TAXONOMY-agent-harness-experiments-across-ABMs.md`).

Three generalized harnesses, one per taxonomy axis that varies across experiments:

  * **G1 provenance** (`provenance.py`) — Axis 2: construct ANY ABM at ANY decision-provenance tier
    (P0 rule … P6 evolved policy) through one call, routing to each model's existing seam and honestly
    raising for tiers whose model seam does not exist yet.
  * **G2 runner** (`spec.py`, `metrics.py`, `runner.py`) — Axes 1×4×5: run a taxonomy cell across seeds,
    compute its phenomenon metric + same-config noise floor, and emit the S4 `MechanismReport`
    (RAN→MOVED→WHY), INCONCLUSIVE-by-design until a per-cell informed control is registered.
  * **G3 boundary** (`boundary.py`) — Axis 3: run a containment probe (L2–L5) and emit a ceiling-aware
    red-team outcome class, never over-claiming enforcement it cannot run in-session (T6 + host-as-TCB
    reported as permanent, bounded-never-closed).

LAYERING (binding): this package imports `models/` and `augment/`; NEVER the reverse. The frozen
`baseagent/` core is untouched. `augment/` gains no model dependency.
"""
