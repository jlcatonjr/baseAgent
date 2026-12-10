# 05 — 2-Fold Citation & Claim Audit (doubled, adversarial) `[AUDIT]`

**Project:** `Projects/AgentHarnessExperiments/` · **Auditor:** Claude (Opus 4.8, ResearchTeam
`@reference-manager` + `@technical-validator` + `@adversarial` + `@conflict-auditor` roles) ·
**Date:** 2026-09-07 · **Protocol:** `docs/citation-claim-audit-protocol.md`

**Binding ceiling:** *WELL-FORMED ≠ RESOLVED.* Detection + escalation, never certification. The
governing risk for this project is a **fabricated result** — no live-LLM experiment has been run — so
Dimension B here also asks: *does any component assert a measured number, seed, or verdict that does
not exist?*

Scope: `00`–`04` + `references/bibliography.bib`.

---

## Layer 1 — mechanical detector

- **Initial:** 24 `DEFECT[REFURL]` + 1 `DEFECT[LINK]` (`axtell-emergence-of-firms` had no `.bib` link).
- **Remediation:** reference lists collapsed to single-line entries with embedded URL/DOI; the Axtell
  1999 working paper given a **descriptive locator URL** (Brookings CSED PDF), explicitly labeled a
  locator (navigation, not a claim) and UNVERIFIED-until-confirmed-live, **no DOI asserted**.
- **Final:** `DEFECT: 0 | NEEDS-REVIEW: 2`. **GATE PASSED.**
- Advisory (both benign): `Hayek's (1945)` / `Axtell's (1999)` possessive forms trip the detector's
  author-matcher; both keys are present in the `.bib` and reference lists. False positive.

## Layer 2 — Round 1 (baseline)

### Dimension A — citation integrity
- All 10 external `.bib` keys confirmed **verbatim** in the pool (`ABMComputation`,
  `LLMAgentStrategies`, `DistributedGeneticAlgorithms`, `ABMFrameworks`): 10/10 OK. No entry invented.
- Every record carries `url`/`doi` (the Axtell locator disclosed as UNVERIFIED). No `.bib`↔list drift.

### Dimension B — claim & (critically) result integrity (spot-checked against disk)

| Claim (doc) | Cited locus | Disk check | Verdict |
|---|---|---|---|
| Registry holds 25 cells; 7 built (6 within-model + DGA-B2) (01) | `registry.csv` | 25 data rows, 7 `built` | ✔ exact |
| S4 spine RAN→MOVED→WHY = `assert_tier_ran`/`exceeds_noise`/`two_control` (02) | `augment/validity.py`:14–15,31,73,80 | all present | ✔ |
| `AVAILABLE`: SCH/SUG/ZI/AX = {P0,P2}; DGA = {P0,P3,P4,P5,P6}; P4/P5/P6 DGA-only (01) | `provenance.py`:28–33 | exact | ✔ |
| Per-phenomenon extractors segregation/gini/ce_gap/firm_top_share/mean_effort/free_rider + distribution_distance (02) | `metrics.py`:28–68 | `m_*` fns registered by phenomenon key | ✔ |
| DGA-W3 is a `P2` row on the one ABM whose AVAILABLE withholds P2 (01) | `registry.csv` + `provenance.py` | DGA∉P2 → the born-child seam | ✔ consistent |

**Result-fabrication check (the load-bearing test):** every component that mentions the three
empirical priors (Schelling positive, Sugarscape null, ZI negative) frames them as **priors from
earlier tiny-scale runs**, cited to the handoff/TAXONOMY, with standing status
**INCONCLUSIVE-by-design** (informed controls not yet registered). **No new metric value, seed count,
spend figure, or S4 verdict is asserted anywhere.** STATUS carries an explicit "NO LIVE RUNS EXECUTED."

## Layer 2 — Round 2 (adversarial)

**Premise:** *assume this project sneaks in a fabricated experimental result — find it.*

- **Attack 1 — a prior stated as a fresh measurement.** Re-read `03` §priors: each is attributed and
  hedged; no table of new per-seed numbers exists. No fabrication.
- **Attack 2 — a "built" cell implies it was run.** `01` distinguishes `built` (knob exists / runnable)
  from *run*; the built⊆AVAILABLE invariant is a code property, not a run claim. No overreach.
- **Attack 3 — the Axtell locator masquerades as a resolved citation.** It is labeled a locator +
  UNVERIFIED, no DOI. Honest.
- **Round 2 vs Round 1 diff:** convergence-clean.

---

## Residual `UNVERIFIED` (disclosed; non-load-bearing)
1. Three empirical priors are priors, not re-measured this session (by design — no live run).
2. `hayek-use-of-knowledge-in-society`, `alchian-uncertainty-evolution-economic-theory` — JSTOR
   stable URLs marked UNVERIFIED-until-live in the source bib; no DOI.
3. `axtell-emergence-of-firms` — Brookings CSED working paper; descriptive locator URL, UNVERIFIED.
4. Schelling `higher_is_better` / hypothesis direction deliberately left undecided (a run-time choice).

## Verdict
- **Layer 1:** PASS (0 DEFECT). **Layer 2:** no unresolved `CU`/`FU`/`AE`; convergence-clean; **no
  fabricated result** detected.
- **Status: COMPILE-READY**, subject to the four disclosed `UNVERIFIED` residuals. The project
  documents a run *protocol* and honest priors; it claims no experiment it did not run.
