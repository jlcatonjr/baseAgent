# B2 · 02 · Reader needs, and what already exists (2026-10-28)

Plan: `tmp/by-week/2026-W44/exp1-analytics-presentation-research.plan.md` (Plan B2, steps 4, 5 and 7). Draft; a
provisional recommendation is in 04, and the final one follows the scoring in 03.

**Exposure.** Every input was screened for Experiment 1 outcomes before use (step 4); all were clear except
`experiment1/results/t51_index_price_misreads/T51_INDEX_PRICE_MISREADS.json`, which is refused until John and Kevin
release the results. Nothing here states or implies an outcome. Paths are relative to `Projects/AgenticCapital/`.

## 1. Reader needs

Source keys: BAP = `experiment1/plan/bayesian_analysis_plan_v1.md`; PHA = `integration/proposal-hierarchical-analysis-2026-10-08.md`;
NTJ = `integration/failure-explorer-2026-10-11/note-to-john.md`; CPR = `paper/companion-cross-port-reproduction/REPORT-draft.md`;
CON = `integration/consolidated-report-2026-10-13/REPORT-draft.md`; CFP and BRP = `CONFORMITY_PLAN.md` and `BRANCH_PLAN.md` in
`integration/zi-template-conformity-2026-10-27/`; `int/` = `integration/`.

### A. Confirmatory and secondary verdicts

| # | Who | Question | Informs | Level | Honesty constraints | Source |
|---|---|---|---|---|---|---|
| 1 | Kevin, reviewer | Per model, each C1–C8 verdict under the primary analysis | v1.0 paper claims | model, per contrast | never pooled; Bonferroni primary; coverage "a design target, not a finite-sample guarantee" | PHA:17-27; BAP:40, 527-535 |
| 2 | John, reviewer | Per model × contrast × prior: posterior summaries and the joint equivalence probability | the secondary report | model | Priors A and B always both shown; in-between labelled unresolved; prior disagreement reported as a data-sparsity finding | BAP:87-91, 236-260, 542-544 |
| 3 | External reader | Where the two analyses disagree, what each says | how to read the results | model | both shown; neither overrides | BAP:32-33, 452-454, 534-535 |
| 4 | Kevin | How C5, C6 and C8 are decided | their verdict wording | model | C5 one-sided; C6 bounds vs 10% and ZI-U; C8 all five controls | BAP:561-569 |
| 5 | Kevin, reviewer | Which price contrasts were assessable; share of runs with no trades | whether to read C2, C4, C5 | cell | different denominators for efficiency and price error; below 80% trading: BAP's "not assessed", printed by the prototypes' label map as "unassessable: fewer than 80% of runs traded" | BAP:102-113, 546-551 |
| 6 | Kevin, reviewer | Does a result hold at temperature zero? | robustness statement | cell → model | the three T=0 labels; the screen count; jev "no T=0 variant" | `int/message-to-kevin-2026-10-01-v2-9.md`:15-28 |
| 7 | Kevin | How jev-1.13 is reported under its departure | departure vs descriptive-only | model | departure label and counts; never pooled with the chat models | `int/message-to-kevin-2026-10-24-…`:14, 18-27; BAP:553-559 |

### B. Unusable replies, failures, sensitivity

| # | Who | Question | Informs | Level | Honesty constraints | Source |
|---|---|---|---|---|---|---|
| 8 | John | Unusable-reply rate per cell, and its spread | whether failures confound cells | cell | produced before outcomes; Beta(1,1) intervals; descriptive | BAP:314-332, 464-465 |
| 9 | John, reviewer | Unweighted vs reweighted results | failure-heterogeneity statement | model | side by side; reweighting widens, does not move means | BAP:352-357, 571-582 |
| 10 | Reviewer | Distance of each cell's rate from the rate that would flip its verdict | the unusable-reply qualifier | cell × contrast | a descriptive bound, not a posterior | BAP:386-419 |
| 11 | Kevin, reviewer | Could an unseen collapse mode reverse an equivalence claim? | collapse qualifier | model | the rare-failure limitation stated | PHA:23-27; BAP:254-255, 444-448 |
| 12 | John | Are retries independent and runs exchangeable over time? | John's i.i.d. condition | run → model | open; latency deciles; request bytes, never prompt text | NTJ:37-45; `int/reply-to-kevin-2026-10-12-three-points.md`:47-64 |
| 13 | John | Do infrastructure failures come from model, provider or network? | reading the record | across models, descriptive | model and provider confounded | NTJ:19-33 |
| 14 | Kevin | Runs set aside for reasoning, and their triggers | amendment's sensitivity section | run | listed explicitly | `int/message-to-kevin-2026-10-24-…`:8 |
| 15 | Reviewer | Which cells are not completed, and how that changes the estimand | claim scope | cell | labelled "not completed" | BAP:99-100; NTJ:37 |
| 16 | John, Jim | In the battery, share of decisions made by the default rule | LLM vs rule | cell | shown per cell | NTJ:15 |

### C–F. Diagnostics, reproducibility, other studies, exposure

| # | Who | Question | Level | Constraint | Source |
|---|---|---|---|---|---|
| 17 | Reviewer | Bayesian convergence and geometry | model | every flag reported; failure reverts to Bonferroni alone | BAP:264-294, 487-495 |
| 18 | Reviewer | What the priors imply alone | model | one prior-predictive figure per outcome and prior | BAP:497-501 |
| 19 | Reader, reviewer | Do the seven implementations reproduce the control record? | framework | controls only; streams, not measures; ports are not independent replications | CPR:16-19, 361-407 |
| 20 | Reviewer | Do the LLM arms conform (replay and statistical levels)? | framework | placeholder until release | CPR:147-148, 409-416 |
| 21 | Kevin, reader | What the LLM traders were given; the bound on prices misread as indices | model / framework | prose design kept as registered | CFP:14-15, 23-24, 191-194 |
| 22 | Jim, Kevin, John | How the script-prompt battery compares | across models, descriptive | never pooled with Experiment 1 | CFP:213-214, 234-239, 257-258 |
| 23 | Kevin, John | Would self-hosted runs be comparable with API runs? | across models | not pooled | `int/letter-to-kevin-and-john-2026-10-12-gpu-estimates.html`:79-81 |
| 24 | Kevin, John | How decision accuracy is scored and labelled | cell, across hosts | within-host chance; "rule agreement", "market rationality" | `int/letter-to-kevin-and-john-2026-10-05-combined.md`:148-158 |
| 25 | All | Who may see what, and when | all | nothing from LLM-arm or pilot outcomes before release | CON:293-299; `int/reply-to-kevin-2026-10-10-five-items.md`:92-96; BRP:99-100, 135-136 |

### What the needs imply

- **Interactive** fits the many-slice, per-cell analyses: rows 8, 10, 12, 13 and 16 (the failure explorer is the
  precedent). **Static** fits the registered verdicts, the two-analysis comparison, diagnostics, appendix figures and
  the conformance claims: rows 1–7 and 17–21. For rows 1–7 this means the published form is static; an interactive
  page (prototypes 1 and 2) may serve as the source those figures are generated from, and as a checking tool for
  collaborators, unless the scores (03) say otherwise (04).
- **Conflicts to design for:** John's hierarchical sketch pools across models (PHA:36-40, 62-70) while the registered
  plan never pools (BAP:40), so any cross-model view is descriptive and shows no pooled aggregate; Bonferroni was chosen
  to be checkable by hand (PHA:81-82) while posteriors need the model to be trusted; efficiency and price error rest on
  different run sets (row 5), so one combined display could mislead.

## 2. What exists, and what it would take to reuse

Scope (Jim, D-B6): `viz/` and the docs site's explorer, with the failure explorer as the template. The battery
dashboard and the manuscript are listed for completeness only, as places the chosen presentations might also feed.
The three prototypes (03) are standalone pages in this folder, not yet part of `viz/` or `docs_src/explorer/`; 04's
build plan says where each would live. Prototype 3's use of the battery and in-loop runs is an extension of scope.

| Presentation | Tech | Shows | Models side by side, unpooled | Uncertainty | Accessibility | Tests | Reuse |
|---|---|---|---|---|---|---|---|
| Failure explorer (`integration/failure-explorer-2026-10-11/`) | D3 7.9.0 (CDN, SRI), ES modules, single-file bundle | dot plots, heatmaps, observed vs expected, per-model timelines with a brush, filters, grouping, sortable tables, verdict cards | yes (a facet per model) | Wilson 95% on a log scale | table twins, keyboard between marks, ARIA, 320–1280 px, both themes | Playwright over HTTP + axe, mutation-checked; parity vs frozen scipy | **M**: the allowlisted extractor, index, bundle and tests carry over; `js/metrics.js` and `js/app.js` hard-code battery models and compute cross-model sums (`totFail`, `d3.sum` over models), which must go |
| `viz/` live viewer (`viz/index.html`, `viz/live-server.mjs`) | D3 v7 + SES, vendored; canvas + SVG | grid/heatmap, per-series lines, trade scatter vs the competitive price; play/step/speed; trace download | no (one model at a time) | none | tablist roles only | Node data-path checks; no browser test | **M**: a CDA trace should render through the ZI path; needs a loader, accessibility, a browser test, and a several-seed strip so one run is not an anecdote |
| Docs explorer (`docs_src/explorer/`) | plain JS + hand-written SVG; SES | API browser, Endowments, Models (world grid, inspector, small multiples) | no | none | table twin, keyboard charts, ARIA, live regions | Playwright + axe; browser vs Node run | **M–L** for results; **S** to lift its table twin and keyboard chart |
| `docs_src/models/cda-market.md` | Markdown | no view ("no view in the explorer") | — | — | — | snippet tests | the CDA market has no interactive view anywhere |
| Battery dashboard (`Projects/LLMWorkflowReliabilityABM/dashboard/`) | plain JS, HTML bars | per-model bars, heatmap, toggles | per model, but pools `format_ok` across substrates | n and chance level only | weak ARIA | none | **L** |
| Manuscript (`paper/manuscript.Rmd`) | knitr | no figure chunks yet | — | — | — | — | **S** to start from `results/final/*.json`; nothing to reuse |

**No existing presentation draws the two interval levels** a three-way contrast needs (98.75% for "equivalent",
99.375% for "materially higher/lower"; registered spec, `experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md`:1141-1146);
that is new work in any option.

## 3. Sources

Verified bibliography: `references/bibliography.bib` (19 entries; 18 checked against Crossref on 2026-10-28,
Kornhauser 2009, which has no DOI, against its JASSS page). The literature section (01) was written with the prototypes, citing a source where
a design choice rested on one.
