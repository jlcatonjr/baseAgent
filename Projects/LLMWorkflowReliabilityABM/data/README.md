# LLMWorkflowReliabilityABM — committed data

Three tiers, smallest/most-useful first. The raw per-cell source (`experiments/results/inloop/*/runs.jsonl`)
is gitignored (capture-heavy — GBs, one file >100 MB); everything needed to review results is here.

## 1. `../dashboard/data/` — aggregates the dashboard reads
- `reliability-two-regime.json` — pooled `format_ok` (+ per-substrate heatmap, cell counts) per
  (seam × regime × model).
- `token-usage.json` — exact input tokens + `context_fraction` per (prompt family × model) + live totals.
- (`context-bloat-backfill.json`, below) — the raw context-bloat backfill.

## 2. `cell-results/` — per-cell RESULTS, one JSONL per run (captures stripped)
One `<run>.jsonl` per battery run; each line is one cell (substrate × model × seed) with every metric:
`format_ok, reliability, accuracy, prompt_tokens_*, completion_tokens_*, total_tokens, context_fraction_*,
cost, metric, prompt_regime, parser_version`. ~5 MB total, all < 100 MB. `MANIFEST.json` lists cells/sizes.
This is the queryable source of truth for the numbers; captures (raw completions) are omitted here.

## 3. `captures-gz/` — full raw captures, gzipped (completed runs)
`<run>.runs.jsonl.gz` — the complete `runs.jsonl` including per-call captures (raw completions; and, for
python runs, prompts). Gzip is ~18× (the text is highly repetitive); each `.gz` is well under 100 MB.
Only **completed** runs are committed; a still-running run is added when it finishes (gzip binaries don't
delta in git, so we snapshot once per completed run, not every refresh).
- Decompress offline: `gunzip -c <file>.gz` or python `gzip.open(...)`.
- Decompress in a browser: native `DecompressionStream('gzip')` (no library).
- NOTE: captures include cap-denied calls as empty `raw` (the sim makes many more decisions than the
  per-cell LLM-call budget); filter empty `raw` for the actual model outputs.

## `completion-distribution.json` — what each model emitted (deduped)
Per (model | seam | regime): the top output PATTERNS (lowercased, digit-runs → `N`) by frequency over the
**non-empty** completions, with `model_calls`, `cap_denied_excluded`, and `distinct_patterns`. ~12 KB —
the fastest way to see *why* a `format_ok` is what it is (e.g., llama zi-informed: ~30% bare number, ~24%
prose, ~5% refusals; gpt: 100% clean number). Lossy w.r.t. per-call order; lossless for "what and how often."

## Refresh
Regenerated on each data update as the queued informed dga/sugarscape + contentless sugarscape runs
complete. `context-bloat-backfill.json` windows are sourced from OpenRouter `/models` (see MODELS.md).
