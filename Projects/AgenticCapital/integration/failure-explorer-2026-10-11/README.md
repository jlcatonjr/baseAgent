# Failure explorer, 11 October 2026

**For:** John Schuler (statistics), with Kevin Vallier and Jim Caton. **Asked by:** Jim, after John's email of
11 October ("are the failed runs automatically retried?"). The findings are in `reports/` and are rendered on the page.
This file says how the explorer is built, opened, regenerated and tested.

## Open it

The page imports its data, scripts and reports from the files next to it, so serve the folder:

```bash
cd Projects/AgenticCapital/integration/failure-explorer-2026-10-11
python3 -m http.server 8000 --bind 127.0.0.1      # then open http://127.0.0.1:8000/failure-explorer.html
```

VS Code Live Server works too. Opened directly from disk, `failure-explorer.html` explains how to open it.
For offline use or e-mail, `scripts/bundle.py` builds `failure-explorer.bundle.html`: one derived file with everything
inlined, D3 included, which opens from `file://`. The published copy is the private Artifact
https://claude.ai/artifact/N7TKdrLr7o8BVdUK8JxvqE.

## Layout

| Path | What | Written by |
|---|---|---|
| `index.json`, `INDEX.md` | catalogue of every dataset, report and script: owner, sources, sha256, rows, exposure, regeneration commands | `scripts/build_index.py` (generated) |
| `data/` | one row-preserving, whitelisted projection per source; `data/_provenance.json` records each source's path, commit and sha256 | `scripts/extract_sources.py` (generated) |
| `js/` | `load` → `stats` → `estimate` → `analysis` → `metrics` → {`charts`, `report`} → `app`; plus `format` | authored |
| `reports/` | all prose: `common.md`, `part-a.md`, `part-b.md`, `answers.md`, `panels.json` (verdict cards with asserts; the parity matrix) | authored |
| `css/explorer.css`, `failure-explorer.html` | styles; the page shell | authored |
| `scripts/` | `extract_sources.py` (needs the sources, on Jim's machine), `build_index.py`, `bundle.py` | authored (UTILITY) |
| `tests/` | `analysis_parity.mjs`, `explorer_e2e.mjs`, `fixtures/scipy_expected.json.gz` | authored |
| `note-to-john.md` | the email to John Schuler answering his questions, with references (audited 11 October) | authored |
| `failure-explorer.bundle.html`, `tests/e2e-report*.json` | derived; gitignored | `bundle.py`; the e2e harness |

The page computes every number in the browser, with `js/analysis.js` and `js/metrics.js`, from `data/`. Reports
reference numbers only through `{{metric|format}}` placeholders. Each key must be on the fixed list in `js/metrics.js`;
an unknown key renders a visible error. Each verdict card in `reports/panels.json` carries `asserts`. If regenerated data
no longer support a verdict, the card shows a stale banner. The sha256 values in the index are a staleness check, not a
security control.

## Regenerate and test

```bash
python3 scripts/extract_sources.py     # Jim's machine only: reads the sources, applies the whitelists, writes data/, runs build_index
python3 scripts/build_index.py         # anywhere: after editing reports/, js/ or css/
python3 scripts/bundle.py              # the offline bundle; checks every sha256 and verifies D3 against the pinned SRI
node tests/analysis_parity.mjs         # js/analysis.js against the frozen scipy reference: 0 mismatches required
AXE_PATH=…/axe-core/axe.min.js node tests/explorer_e2e.mjs                                      # the page, over HTTP
AXE_PATH=…/axe-core/axe.min.js node tests/explorer_e2e.mjs --page failure-explorer.bundle.html --report tests/e2e-report.bundle.json  # the bundle
```

The Python scripts need Python 3.9+ and the standard library only. The tests need Node and Playwright; set
`PLAYWRIGHT_MODULE` if Node cannot find it. The e2e harness serves the folder as a plain local server does, with no
charset, drives every control, and fails on:
- console, page or network errors, including a `/favicon.ico` 404;
- an indexed file that is missing or differs from its sha256;
- report errors, stale verdicts, unrendered placeholders and empty report slots;
- dead controls, broken tab behaviour, and accessibility faults (axe-core; 320, 400 and 1280 px; light and dark);
- the bundle not rendering from `file://`.

Mutation checks must make it FAIL, not crash: a missing data file, a stale index, an unknown placeholder and a failing
assert all did on 11 October. The method is in `.claude/skills/d3-explorer/references/playwright-e2e.md`.

**The scipy reference.** A Python build (scipy 1.13.1) first computed the statistics. Its outputs were frozen in
`tests/fixtures/scipy_expected.json.gz` before the JS port. `analysis_parity.mjs` holds the port to them: counts exact,
χ² to the reference's rounding, p to 1e-6 relative (or in log10 below 1e-15). The build was retired on 11 October and
was never committed, so its source and sha256 are kept inside the fixture (`oracle_source`).

## Who ran what

| Owner | Executions | Key |
|---|---|---|
| **jlcatonjr** (Part A) | battery wave `lean-2026-10` (4–6 Oct) and its R1-min zi rerun (10–11 Oct); battery v1 (20–21 Sept); one-off test: the gemma-3-27b endpoint probe (9 Oct, commit `f2439d0`) | Jim's OpenRouter key |
| **Kevin Vallier / selfreferencing** (Part B) | Experiment 1 ZI-vs-LLM simulations: the screens at harness-a12-v3/v4/v5 (5–6 Oct) and the planning pilots (9–10 Oct) | Kevin's OpenRouter key |

The battery's **zi block** is a prompt type in Jim's battery, not Kevin's ZI simulations.

## Exposure

From Kevin's Experiment 1 files, only call accounting is extracted. `extract_sources.py` copies the whitelisted keys of
the pilot summary and the screens. It stops on any other key, before reading values, and stops if free text pairs an
outcome term with a number. No reply, price, trade, efficiency figure or per-cell market result is read. Battery v1 keeps
no reply text (`answer`) and no prompt description (`desc`), and the battery's `metric` is never read. The page
renders report Markdown with `textContent` only and allows links only to in-page anchors or `https:`.

`data/` is committed although `experiments/results/**` (the battery sources) is gitignored. This is a deliberate
exception (`@security`, 2026-10-11): the extracts are whitelisted projections with no secrets, so the explorer can be
rebuilt and checked without Jim's machine. Kevin's extracts are committed with the rest (Jim's decision).

## Definitions

- **Infrastructure failure, battery:** the battery does not retry a failed call. `mediate()` books the call's
  reservation as `unsettled`, and the rule decides that opportunity. One reservation is
  `((body_bytes+64)·ppM + maxTokens·cpM)/1e6`. Body bytes are not recorded, so failed attempts per cell are estimated as
  `unsettled ÷ fitted reservation`. The fit is a per-model line of one call's reservation on the cell's mean prompt
  tokens. It is calibrated on cells whose `unsettled` is 1 to 3 clean multiples of the smallest value for that model and
  block. The shortest-call unit is shown as a sensitivity check.
- **Unusable reply, battery:** `llm_calls × (1 − reliability)` per cell, labelled in `failure_label_counts`. jev-1.13 on
  zi is left out: its draws are not zi options.
- **Truncated:** `finish_reason = length` in a receipt, at the call level, with the served provider.
- **Infrastructure failure, Experiment 1:** a failed attempt, settled at its reservation. Three at one opportunity halt
  the run; the driver resumes it by replaying the journal and asks the same opportunity again.

## Limits

- The battery records no time and no HTTP status for a failed call. Failures are placed at their cell's time, and their
  cause is inferred from co-occurrence, not observed.
- The battery's jev zi cells ran up to three times across resumes, with identical results. Every run's calls count
  toward the per-attempt rates. The reason for the reruns is not in the records.
- The pilots' journals are not committed. Whether failed attempts in Experiment 1 cluster by period or prompt length
  within a run cannot be tested here.
- With millions of calls, every test is "significant"; χ²/df and Cramér's V are the effect sizes to read. Calls cluster
  within cells and bins, so the p-values are anti-conservative, and the test families were chosen while exploring. The
  tests are descriptive.

## History

All on 11 October. The details are in the plans under `tmp/by-week/2026-W41/` and in `workSummaries/daily/2026-10-11.md`.

1. The first explorer (`failure-explorer-2026-10-11.plan.md`): a Python build that embedded one data blob in the page.
   `@technical-validator`, `@adversarial` and `@security` audited it.
2. A UI/UX audit by `@ux-designer`, with instrumented checks (`failure-explorer-ux-audit.plan.md`).
3. Parity between Part A and Part B (`failure-explorer-parity.plan.md`).
4. Playwright end-to-end testing over HTTP (`failure-explorer-playwright.plan.md`).
5. Tabs between the parts (`failure-explorer-tabs.plan.md`).
6. External data, JS processing, external reports and the index; the Python build and the static page retired
   (`failure-explorer-externalize.plan.md`).
