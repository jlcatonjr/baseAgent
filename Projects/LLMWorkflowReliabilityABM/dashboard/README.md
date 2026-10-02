# Battery Reliability Dashboard

`battery-reliability-dashboard.html` — a **self-contained** (no external deps, no server) interactive
dashboard for the LLM × substrate reliability battery. Open it directly in a browser.

## Views
- **Reliability by regime** (per-seam) — per-model `format_ok` under the two prompt regimes (contentless
  vs informed·sub-type), with the llama content-sensitivity Δ (report #14).
- **Prompt taxonomy** (cross-seam) — how the two regimes subdivide: contentless (one uniform form) and
  the three informed sub-types (directive / neutral described-index; role-framed open value), each with
  its example prompt, framing × answer × features attributes, the seams that use it, and the llama Δ.
- **Heatmap** (per-seam) — per-substrate `format_ok`, substrate × model, with a contentless/informed toggle.
  Any per-substrate average across models mixes different sets of models where coverage is unequal
  (schelling · informed), so it is not a substrate test; see report #16 §4.4 for per-model tests.
- **Token usage** (cross-seam) — `context_fraction = prompt_tokens / context_window` per prompt family ×
  model, the input-token table, and live cumulative token totals (report #15).

The seam selector applies to the per-seam views (Reliability, Heatmap) and is hidden on the cross-seam
views (Prompt taxonomy, Token usage). Seam badges: "both arms" (both regimes ≥1000 cells), "partial"
(some cells), "contentless only", "pending".

## Data
The HTML embeds its data inline, so it is standalone. The same aggregated data is committed alongside
for reproducibility / re-use:
- `data/reliability-two-regime.json` — pooled `format_ok` (+ per-substrate heatmap, cell counts) per
  (seam × regime × model), node path, temperature 0, v1-strict parser, 1,375 cells per block. The zi and dga
  contentless data come from earlier port versions (report #16 §2.3). The defects found in report #16 v1 were
  rerun and fixed in v2 (Appendix A): the julia-wasm contentless prompt, and the old parser, temperature 0.7 and
  coverage gaps in the non-llama schelling runs.
- `data/token-usage.json` — exact input tokens + `context_fraction` per (prompt family × model), plus
  live cumulative totals.
- `data/../data/context-bloat-backfill.json` (in the project `data/` dir) — the raw backfill.

The underlying per-cell `runs.jsonl` (the source) live under `experiments/results/inloop/` and are
gitignored (local results tree); the dashboard uses the *aggregated* data above, not the raw rows.

## Status / regeneration
As of 2026-10-02 every block is complete at 1,375 cells (report #16 v2). To refresh, run
`python3 experiments/battery/refresh_dashboard.py`. It aggregates the per-cell results, rewrites the two JSON
files and injects them into the HTML. Its source mapping is shared with `battery_significance.py`.
