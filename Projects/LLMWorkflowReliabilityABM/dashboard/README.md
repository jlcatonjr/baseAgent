# Battery Reliability Dashboard

`battery-reliability-dashboard.html` — a **self-contained** (no external deps, no server) interactive
dashboard for the LLM × substrate reliability battery. Open it directly in a browser.

## Views
- **Reliability by regime** — per-model `format_ok` under the two prompt regimes (contentless vs
  informed), per seam, with the llama content-sensitivity Δ (report #14).
- **Heatmap** — per-substrate `format_ok`, substrate × model, with a contentless/informed toggle.
- **Token usage** — `context_fraction = prompt_tokens / context_window` per prompt family × model, the
  input-token table, and live cumulative token totals (report #15).

## Data
The HTML embeds its data inline, so it is standalone. The same aggregated data is committed alongside
for reproducibility / re-use:
- `data/reliability-two-regime.json` — pooled `format_ok` (+ per-substrate heatmap, cell counts) per
  (seam × regime × model), same-path node, temp 0, v1-strict.
- `data/token-usage.json` — exact input tokens + `context_fraction` per (prompt family × model), plus
  live cumulative totals.
- `data/../data/context-bloat-backfill.json` (in the project `data/` dir) — the raw backfill.

The underlying per-cell `runs.jsonl` (the source) live under `experiments/results/inloop/` and are
gitignored (local results tree); the dashboard uses the *aggregated* data above, not the raw rows.

## Status / regeneration
As of 2026-09-28: schelling (both regimes) and zi/dga contentless are complete; zi informed is partial;
dga/sugarscape informed and sugarscape contentless are queued (~4 days). The dashboard marks partial and
pending arms explicitly. To refresh when more data lands, re-run the aggregation and re-inject the two
JSONs into the HTML placeholders (see the session scratchpad build script), then copy here.
