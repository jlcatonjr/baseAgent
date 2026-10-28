# B2 · 03 · Three prototypes, and how to score them (2026-10-28)

Plan: `tmp/by-week/2026-W44/exp1-analytics-presentation-research.plan.md` (Plan B2, steps 9–13). For Jim, Kevin and John.

**Review status (2026-10-28):** Jim has not yet reviewed these prototypes in depth. They passed their Playwright,
axe and mutation checks and a UX audit; please treat them as drafts.

**None of these pages shows an Experiment 1 result.** Prototypes 1 and 2 run on invented data (Plan B1's synthetic
fixtures). Prototype 3 runs on Jim's LLM reliability battery, which is a different study. Each page says which, in a banner
that stays on screen.

## The three prototypes

| # | Prototype | Data | Needs rows it serves (02) | What it is for |
|---|---|---|---|---|
| 1 | **Per-model contrast panel** (`prototypes/contrast-panel/`) | synthetic `ANALYSIS.json` | 1, 4, 5, 7 | Each contrast C1–C8 per model, with **both** interval levels drawn against the margin band: the 98.75% interval that decides "equivalent" and the 99.375% interval that decides "materially higher/lower". Every label is printed verbatim from the file, with the spec's rule on focus. No other presentation draws the two-level rule. |
| 2 | **Tiered results view** (`prototypes/tiers/`) | synthetic `ANALYSIS.json` | 6, 7, 14, 15 | Per model, five fixed bands: confirmatory; beside the family (temperature zero); diagnostics; side runs; descriptive. The confirmatory band can't be hidden or reordered, and nothing else may appear in it. This keeps robustness results and diagnostics from reading as equal alternatives to the registered result. |
| 3 | **Unusable replies per cell** (`prototypes/unusable-replies/`) | Jim's battery (`failure-explorer-2026-10-11/data/battery_cells.jsonl`, 9,074 runs) | 8, 12 (in part: a per-model run timeline, no latency deciles), 13, 16 | One facet per model: the unusable-reply rate per cell with Beta(1,1) 95% intervals and n beside every rate, failure kinds, the default-rule share, and a timeline brush that filters within its own facet only. A note says model and provider are confounded. |

Not built: control-run distributions (better as a static figure) and a CDA trace replay (one run reads as an
anecdote; highest cost). See `02-needs-and-inventory.md`.

## Checks they pass (2026-10-28)

| # | Playwright over HTTP (axe light and dark; 320/400/1280 px; keyboard) | Mutation check | Other |
|---|---|---|---|
| 1 | PASS, 49 steps, 0 failures | 12/12 caught | the extractor reads only hash-checked synthetic fixtures |
| 2 | PASS, 24 steps, 0 failures | 16/16 caught | an unmapped key halts the build; every confirmatory cell shows its denominators |
| 3 | PASS, 48 steps, 0 failures | 13/13 caught | Beta quantiles match scipy (worst relative error 3e-9); intervals labelled as too narrow (calls cluster within runs) |

All three test that nothing is computed across models: no aggregation code, no cross-model number in the data file,
and no aggregate wording on the page.

All three were revised after a UX audit (16 findings, including two P1s on prototype 3's interval honesty) and re-tested.

## How to look at them

From each prototype's folder: `python3 -m http.server` and open `http://127.0.0.1:8000/`. They need HTTP, not
`file://`.

## Scoring

Score each prototype 1 (poor) to 5 (excellent) on each criterion, for the readers you have in mind, and add a line on
what you'd change. Criteria come from the plan's rubric. Weights follow the needs matrix: the first five carry double
weight.

| Criterion | P1 | P2 | P3 | Notes |
|---|---|---|---|---|
| **Fidelity**: every on-screen verdict is the file's own string, with its rule | | | | |
| **No pooling**: nothing invites comparing or combining models | | | | |
| **Uncertainty**: intervals drawn honestly (P1: both levels) | | | | |
| **Denominators visible**: n, runs trading, missing seeds, unusable replies | | | | |
| **Tiers separate**: confirmatory never mixed with robustness or diagnostics | | | | |
| Readability for its intended reader | | | | |
| Usefulness for the paper (static figures could be derived from it) | | | | |
| Usefulness for collaborators' own checking | | | | |
| Accessibility (keyboard, screen reader, contrast) | | | | |
| Maintenance cost | | | | |

Jim scores on these data. Under D9, Kevin's and John's scores count when Jim states them in session, with the date and
channel.

## Open points from the build

- **P1:** the C5, C6 and C8 rows show their classification and rule but no chart yet.
- **P2:** collapse sensitivity appears only when a cell label is focused. Identity, denominators and the
  decisions-only block sit in each model's header, outside the five bands.
- **P3:**
  - The default-rule share is an estimate (failed attempts are inferred, as in the failure explorer).
  - The intervals treat calls as independent although calls cluster within runs, so they are too narrow; the page
    says so.
  - About 80 rows per model, and no CSV export yet.
