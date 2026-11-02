# B2 · 00 · Scoping: which interactive-analytics presentations fit our aims (2026-10-28)

Plan: `tmp/by-week/2026-W44/exp1-analytics-presentation-research.plan.md` (Plan B2). Sibling: Plan B1,
`exp1-results-guide.plan.md`. The report has five parts: 00 scoping (this file), 01 sources, 02 needs and inventory,
03 prototypes and scoring, 04 recommendation. Paths are relative to `Projects/AgenticCapital/` unless they start at the
repository root.

## Question

Which presentations of interactive analytics best suit the needs and research aims of Experiment 1 and of the related
LLM-in-the-loop ABM analyses (the reliability battery, the in-loop runs and the DGA experiments)? "Best" means: each
reader can answer their own question (02, section 1) without the presentation changing what the registered analysis
says, and at a maintenance cost the project can carry.

## Scope

- **In scope (Jim, D-B6, 2026-10-28):** the `viz/` live viewer and `viz/live-server.mjs`, and the docs site's explorer
  (`docs_src/explorer/`), with its `cda-market` model page. The failure explorer
  (`integration/failure-explorer-2026-10-11/`) is the required template: its allowlisted extractor, hash-checked index,
  single-file bundle, Playwright-over-HTTP and axe tests and mutation checks carry over to every new page. The three
  prototypes (03) are standalone pages in this folder, built on that template; none is yet inside `viz/` or
  `docs_src/explorer/`. Where each would live is set in 04's build plan.
- **Extension of scope:** prototype 3 runs on Jim's reliability battery and in-loop runs, not on Experiment 1 data.
  It serves Experiment 1's unusable-reply questions by analogy and the next battery directly.
- **Listed for completeness only:** the battery reliability dashboard and the manuscript's R figures, as places the
  chosen presentations might also feed.
- **Out of scope:** the visualknowledge `vk-api-*` repositories (D-B6).
- **Location (D-B3):** this folder. It moves to its own `Projects/` folder only if the literature review grows past a
  short section.

## Constraints

1. **Exposure (D9).** Nothing derived from Experiment 1 outcomes is used, shown or implied before John and Kevin release
   them (G-REL). Every input was screened before use (02); one file was refused. The prototypes run only on Plan B1's
   synthetic `ANALYSIS.json` fixtures and Jim's own battery and in-loop runs (D-B4), each bannered "not Experiment 1
   results". (Plan B1's worked example also uses the zero-cost controls; no prototype here does.) After G-REL the chosen presentations are filled with real values under Plan B1's checks.
2. **The registered analysis governs the display**, not the reverse:
   - **No pooling.** Every number is per model; no view sorts, averages, sums or brushes across models (E-OUT-07,
     E-VAL-03). John's hierarchical sketch pools across models; the registered plan does not, so any cross-model view is
     descriptive and carries no pooled aggregate.
   - **Two interval levels.** A three-way contrast is decided by two intervals: 98.75% for "equivalent" and 99.375% for
     "materially higher/lower" (registered spec, `experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md`:1141-1146).
     Drawing one symmetric interval would misstate the rule.
   - **Tiers.** Confirmatory results, the temperature-zero qualification, diagnostics, side runs and descriptive results
     are kept apart; only the confirmatory tier holds registered claims.
   - **Labels.** Every verdict string ("equivalent", "unresolved", "unassessable", "not completed", the T=0 and departure
     labels) is printed verbatim from the file and persists in every view state and export.
3. **Governance.** Publication of any page requires Playwright over HTTP to PASS with 0 failures (harness
   mutation-checked), a UX audit and `@security`. Pages stay collaborators-only until Kevin's paper (D-B5). Kevin's and
   John's scores count when Jim states them in session, with date and channel.

## Method

1. **Needs matrix** (02, section 1): who asks, what question, what decision it informs, at what level, under which
   honesty constraints, drawn from an allowlist of project documents and messages screened for outcome values.
2. **Inventory** (02, section 2): each existing presentation rated for models-side-by-side, uncertainty, accessibility,
   tests and reuse cost.
3. **Literature** (01): a short, verified set of peer-reviewed or primary sources on graphical perception, uncertainty
   display, coordinated views, multiverse analysis and pre-registration, graphical inference, ABM output analysis and
   design validation. Every key is in `references/bibliography.bib`.
4. **Three prototypes** chosen from the needs matrix (03): a per-model contrast panel, a tiered results view and an
   unusable-replies view, each tested and UX-audited.
5. **Rubric scoring** (03) by Jim, Kevin and John, of the three prototypes and a static-figure baseline, with weights
   set by Jim (the needs matrix carries no weights).
6. **Recommendation** (04), made after scoring; until then 04 states a provisional hypothesis and a build plan for
   after G-REL.
