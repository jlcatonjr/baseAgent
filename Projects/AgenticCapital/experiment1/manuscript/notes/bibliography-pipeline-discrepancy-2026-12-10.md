# Experiment 1 Manuscript: `references.bib` Pipeline Discrepancy Report

**Date:** 10 December 2026
**Scope:** `Projects/AgenticCapital/experiment1/manuscript/` (`src/manuscript_pipeline/assets.py`, `assets/bibliography/references.{json,bib}`, `dist/bibliography/`, `tests/`)

## 1. Executive Summary

In the Experiment 1 bidirectional manuscript pipeline, **`assets/bibliography/references.json` is the sole source of truth** for all rendered manuscript outputs (`dist/StatelessAITraders.html`, `dist/StatelessAITraders.tex`, `dist/StatelessAITraders.pdf`, and `dist/assets/assets_bundle.js`). By contrast, **`assets/bibliography/references.bib` is not integrated into the build or verification pipeline**: `AssetCompiler` does not parse, validate, or render from it, and only copies it verbatim to `dist/bibliography/references.bib`.

Because the two files are maintained in parallel without an automated parity check, edits to `references.json` silently drift from `references.bib`. On 9 December 2026 (`1175d443`), four entries (`axtell2007`, `chamberlin1948`, `miller1988`, `miller2003`) were added to `references.json` and appeared immediately in the rendered HTML, LaTeX, and PDF, while `references.bib` remained at 42 entries until manually reconciled in `jlcatonjr/baseAgent#1` (source commit `d4bbedd8`, merged to `main` at `6289d6ca`).

## 2. Exact Pipeline Behavior (`assets.py:96-108`)

In `Projects/AgenticCapital/experiment1/manuscript/src/manuscript_pipeline/assets.py` (lines 96–108):

- **Lines 97–105 (`references.json`):** `AssetCompiler` loads `assets/bibliography/references.json`, renders `dist/bibliography/references.html` via `_render_bibliography_html(bib_spec)`, renders `dist/bibliography/references.tex` via `_render_bibliography_latex(bib_spec)`, and embeds `references.html` in `dist/assets/assets_bundle.js`. Both `dist/StatelessAITraders.html` and `dist/StatelessAITraders.tex` (and the compiled PDF) consume those compiled outputs.
- **Lines 106–108 (`references.bib`):** `AssetCompiler` performs only `shutil.copyfile(bib_raw, self.dist_dir / "bibliography" / "references.bib")`. No other module under `src/manuscript_pipeline/` reads `references.bib`, and none of the 6 unit tests in `tests/test_pipeline.py` check whether `references.bib` matches `references.json`. *(Separately, `tests/check_playwright.py:6` still mentions "42 bibliography entries.")*

| File | Role in Pipeline | Impacts Rendered HTML/LaTeX/PDF? | Automated Parity Check? |
|---|---|---|---|
| `assets/bibliography/references.json` | Compiled into `dist/bibliography/references.{html,tex}` and `assets_bundle.js` | **Yes** | Rendered directly |
| `assets/bibliography/references.bib` | Copied verbatim to `dist/bibliography/references.bib` (`shutil.copyfile`) | **No** | **None** |

## 3. Observed Discrepancy & Resolution (10 December 2026)

- **Observed drift:** `assets/bibliography/references.json` held 46 entries, while `assets/bibliography/references.bib` held 42 entries (`axtell2007`, `chamberlin1948`, `miller1988`, `miller2003` missing).
- **Immediate fix (`jlcatonjr/baseAgent#1`, source `d4bbedd8`, merged to `main` at `6289d6ca`):** Added the 4 missing entries to `assets/bibliography/references.bib` and ran `make assets`, `make verify`, and `make test` (`6/6 OK`). Only `assets/bibliography/references.bib` and `dist/bibliography/references.bib` changed (`+43` lines each), confirming `references.bib` has zero effect on the rendered manuscript documents.
- **Live URL & CrossRef/arXiv check (`tmp/by-week/2026-W50/exp1-bib-live-audit-2026-12-10.md`):**
  - **25 URLs** returned direct `HTTP 200` (including 9 non-DOI/non-arXiv URLs with no automated metadata API check, and `agrawal2025` which returned `HTTP 200` on `/abs/2507.01413` while its arXiv API metadata query timed out).
  - **13 DOI URLs** returned `HTTP 403` to the Python user-agent on publisher landing pages; all 13/13 verified `CrossRef OK` for DOI metadata (confirming valid DOIs, though not direct landing-page HTTP reachability).
  - **8 entries** remain `url: null` (`gjerstad2007`, `gjerstad2021`, `north1990`, `simon1990`, `smith1976`, `smith1982b`, `smith2008`, `vonneumann1966`).
  - **Minor year note:** CrossRef indexes `turing1936` under `1937` (standard 1936/1937 *Proceedings of the London Mathematical Society* volume convention) vs. `1936` in `references.json` and `references.bib`.

## 4. Architectural Options to Eliminate Drift

1. **Option A (Recommended — Keep `references.json` authoritative + add parity guard or generator):**
   - *Minimal:* Add a fail-closed unit test in `tests/test_pipeline.py` asserting that `references.json` keys and `references.bib` keys are identical (and in the same order).
   - *Stronger:* Add structured bibliographic fields to `references.json` and auto-generate `dist/bibliography/references.bib` during `make assets`, removing manual `.bib` maintenance.
2. **Option B (Make `references.bib` authoritative):** Parse `references.bib` to generate `references.html` and `references.tex`, retiring `references.json`. Higher implementation cost because the pipeline currently uses pure Python stdlib with zero external dependencies (no `citeproc`/BibTeX parser).
3. **Option C (Retire `references.bib`):** Remove `assets/bibliography/references.bib` and `dist/bibliography/references.bib` if no co-author or external BibTeX/Overleaf workflow needs a standalone `.bib` export.
