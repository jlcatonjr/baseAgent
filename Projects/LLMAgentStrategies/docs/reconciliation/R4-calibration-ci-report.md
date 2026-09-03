# R4 — Calibration drills as CI tests report

**Item:** R4 of `Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md`.
**Date:** 2026-09-03 · **Author:** Claude (Opus 4.8). **Status:** report → (audit) → plan.

## 1. Domain reviewed
- `Projects/AgenticCapital/HARNESS_ALIGNMENT.md` §5 — the four calibration drills: **extinction**
  (`c > Q·(vMax−cMin)` ⇒ population zero within `W₀/(c − Smax) + 1` rounds), **conservation** (paid profits
  = cleared `value − cost`; total wealth changes by exactly realized surplus − `n·c`, up to one rent tick
  per exiting agent), **ceiling** (long-run average population ≤ `2·Q·(vMax−cMin)/c`), **fidelity tables**
  (kernel-checked wave-1 trade counts `10/16, 0/16, 10/16, 3/16` at `n=3`, reproduced at fixed seeds).
- Existing test conventions: `tests/test_zi_traders.py`, `tests/test_zi_traders_llm.py`,
  `tests/test_sugarscape_functional.py` (functional "does it behave as intended" style), pytest, seeded
  determinism, per-file focused suites.

## 2. Findings
- **F-R4.1 — Three of four drills require the Axis-2 evolutionary layer (R2), which is unbuilt.** Extinction,
  conservation-with-exit, and ceiling all reference entry/exit, rent `c`, and capacity `Q`. On today's
  fixed-population CDA there is nothing to extinguish and no ceiling to hit. So these three drills are
  **gated on R2's Axis-2 build** — writing them now would be testing code that does not exist (they would be
  `skip`/`xfail` placeholders at best).
- **F-R4.2 — A *conservation* drill is partly available now.** The CDA already conserves within a period
  (each `_execute` transfers a matched surplus). A no-entry/exit conservation test (sum of realized
  buyer+seller surplus = sum of cleared `value − cost`) can be written against the current `Market`
  **today**, as the Axis-1 half of the conservation drill; the rent/exit terms are added with Axis-2.
- **F-R4.3 — The fidelity tables are *wave-1 single-pair* grids, not wave-4 call-auction (corrected, per
  adversarial).** `HARNESS_ALIGNMENT.md:70-72` labels `10/16, 0/16, 10/16, 3/16` (at `n=3`, two canonical
  environments) the "**wave-1** grids and trade counts"; wave-1 is `ZITSinglePair`, the single-pair matching
  core, not wave-4 `ZITCallAuction`. So the fidelity drill checks a ZI **matching** result, and its
  dependency is on whichever matching the harness implements against those canonical environments — it is
  tied to reproducing AgenticCapital's single-pair clearing on fixed seeds, which in the CDA-on-baseAgent
  path means the **call-auction pole** (R2's "Later" build), since the CDA's sequential crossing is a
  different matching than the breakeven-prefix the counts were computed under. Provenance: wave-1 grids
  (single-pair), realized in the concrete institution — gate on R2's "Later" (call-auction) build.
- **F-R4.4 — "CI" here means the repo's pytest suite.** There is no separate CI system to wire; a drill
  becomes a `tests/test_*_calibration.py` file that runs under the same `python -m pytest` the rest of the
  suite uses. "Enforceable in CI" = a failing drill fails the suite. Numeric drills must assert against the
  theorem's closed-form bound (e.g. compute `2·Q·(vMax−cMin)/c` and assert `mean_pop ≤ bound + margin`),
  not against a hand-copied magic number, so the test tracks the theory rather than a snapshot.
- **F-R4.5 — Determinism/seeding.** Drills must fix seeds and use the model's RNG substreams (the repo's
  determinism convention) so a green drill is reproducible; the ceiling drill is a *long-run average* and
  needs enough rounds/seeds to be stable (report the distribution, avoid a single-seed assertion).

## 3. Recommended remediation (feeds the R4 plan)
1. **Now (Axis-1/CDA only):** add a `tests/test_zi_traders_calibration.py` with the **within-period
   conservation** assertion on the current `Market` (realized surplus = cleared value−cost), and a
   scaffold using `pytest.mark.skip`/`xfail` for the Axis-2 drills that names each theorem it will check.
2. **After R2 Axis-2 (the CDA + evolutionary-layer build):** implement extinction, full conservation (with
   rent/exit write-offs), and the (aggregate) ceiling drills, each asserting against the *computed*
   closed-form bound with a stated margin and multi-seed averaging. These drills ARE the single home for the
   ceiling/conservation checks that R3 keeps out of the S4 verdict (R3 F-R3.2) — R3's validity adapter reads
   their results to report alongside the `MechanismReport`, it does not re-implement them.
3. **After R2's "Later" (call-auction) build (if pursued):** the wave-1 fidelity-table drill reproducing the
   kernel-checked single-pair counts at fixed seeds (F-R4.3).
4. All drills live beside the existing ZI tests, run under `python -m pytest`, and are wired into the
   validate flow so the theory↔code correspondence is enforced on every change.
