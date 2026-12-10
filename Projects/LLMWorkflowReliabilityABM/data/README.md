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
cost, metric, prompt_regime, parser_version`. Older runs lack some fields: `prompt_regime` is absent from the
zi/dga contentless and schelling runs (the regime is given by the run name), and token fields exist only for
runs from 2026-09-28 on. ~10 MB total, all < 100 MB. `MANIFEST.json` lists rows and sizes, marks the runs
that report #16 uses as canonical, and records the source mapping. `<run>.quarantine.jsonl` holds rows
replaced by the 2026-10-01/02 reruns (report #16 v2, Appendix A), kept for audit. Rows are as written,
duplicates included; the analysis keeps one row per (substrate, model, seed).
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
**Provenance:** these patterns come from the captured runs in `captures-gz/`, which are mostly the Python
reference path. They are not drawn from the final node-path cells, which ran without captures (report #16
§4.1).

## Certification evidence (launch gates G2 and G3, `experiments/battery/launch_wave.mjs`)
- `cmd-vs-native/`, `inguest-vs-native/`, `python-askline/` — the G-STD equivalence reports G2 reads (one per
  substrate; `provenance` pins the commit, host files and artifact sha256s), and the deny-probe evidence G3 reads
  (`deny-probe*.txt`; the `#` header names the tested commit).
- `inguest-wasmtime/` — the in-guest models on wasmtime with Layer-4 bounds (not read by G2).
- `recert-artifacts.sha256` — the gitignored build artifacts the latest re-certification ran, with sha256, and
  whether each matches the main checkout's copy.
- `recert-wasmtime-36.0.20/` — the wasmtime 36.0.16 → 36.0.20 re-certification (2026-11-19): the deny probes,
  the cmd and in-guest parity cells and the Layer-4 traps, run on both engines over identical artifacts (the JSON
  reports and probe outputs; its README has the comparison and what it doesn't cover).

## Refresh
The battery is complete; see report #16 (v2, 2026-10-02). After the v2 reruns all 11,000 cells meet the
protocol. The full axis analysis is `battery-significance-analysis.json`, produced by
`experiments/battery/battery_significance.py`. The dashboard data is produced by
`experiments/battery/refresh_dashboard.py` from the same source mapping. `context-bloat-backfill.json` windows are sourced from OpenRouter `/models` (see MODELS.md).
