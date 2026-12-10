# Battery outputs — where results are saved, and the auto-collection fix

**Date:** 2026-09-21 · **Author:** Claude (Opus 4.8, ResearchTeam)
Concerns raised: *is the reliability/accuracy table saved as CSV? where? the program should auto-collect
outputs to a reliable location; let the user choose the filename.* This report answers each and records the
fix.

## 1. Is the table saved as a CSV? Where?
**Yes.** The (seam, tool, model) reliability/accuracy table is saved as CSV in the run's own directory:

- `experiments/results/battery/20260920T222046Z/reliability_accuracy_by_seam_tool_model.csv` (the ad-hoc one
  first produced), **and now the program's own** `…/summary_by_cell.csv` (+ `.json`), richer (adds 95% Wilson
  CIs, per-context nulls, format-compliance, truncations, errors, n, per-cell cost).

Every run lives in a **directory keyed by a UTC run-id** (`experiments/results/battery/<YYYYMMDDThhmmssZ>/`),
which is the reliable, unique, versioned location — co-located with the inputs so a result is always traceable:

| File | What it is |
|---|---|
| `config.json` | **all inputs** (roster+prices, seams, samples, seed, tokens, temperature, cap, concurrency) + `git_head`, `git_dirty`, `script_sha256`, `parse_rule_version` — full provenance |
| `calls.jsonl` | **every call** (prompt-derived fields, parsed answer, legal/optimal sets, per-context null, tokens, cost) — the source of truth |
| `summary_by_cell.csv` / `.json` | **per (seam, model, mode)** reliability + accuracy + CIs + nulls + cost — the durable summary |

The in-loop runner mirrors this: `experiments/results/inloop/<run-id>/{config.json, runs.jsonl, summary.json, summary.csv}`.

## 2. The problem that existed
Before this fix the summary was **print-only** — `run_battery.py` and `analyze.py` streamed the tables to
stdout but persisted **only** `config.json` + `calls.jsonl`. So the actual reliability/accuracy table was
ephemeral (lost when the terminal scrolled), and the CSV you saw first was a **one-off hand-written script**,
not something the program produced. That is exactly the gap you flagged: outputs were not automatically
collected.

## 3. The fix (applied)
- **`analyze.py` now auto-writes** `summary_by_cell.csv` + `.json` on every run, to the run directory by
  default — **and accepts `--csv PATH`** to write to a user-chosen name/location, e.g.
  `python3 experiments/battery/analyze.py <run-dir> --csv reports/my_table.csv`.
- **`run_battery.py` now auto-persists** the same summary at the end of every run (no separate analyze step
  needed) — it prints `SAVED summary -> …`.
- **`run_inloop.py` now auto-writes** `summary.csv` alongside `summary.json`.
- Shared logic lives in `analyze.build_cell()` + `analyze.write_summary()` so the runners and the analyzer
  cannot drift.

Verified: a fresh `run_battery.py` produces `{config.json, calls.jsonl, summary_by_cell.csv, summary_by_cell.json}`
automatically; `--csv $TMPDIR/my_reliability_table.csv` writes to the chosen path (CSV + JSON).

## 4. Reliability of the location — one caveat you should know
`experiments/results/**` is **git-ignored** (`experiments/results/.gitignore` keeps only `SUMMARY.md`), because
run artifacts are high-churn and derived. So the CSVs are **durable on local disk** (persistent across
sessions, unique per run-id) but **not committed or shared** through the repo. Two ways to make a result
durable/shareable:
1. `--csv` to a **tracked** path (e.g. `Projects/…/tables/` or `docs/`), which git will version; or
2. copy the curated numbers into the one git-tracked file, `experiments/results/SUMMARY.md`.

## 5. Recommendations (not yet done)
- **A run index/manifest:** append one line per run (run-id, git_head, spend, headline) to a tracked
  `experiments/results/SUMMARY.md` so runs are discoverable without listing directories.
- **A `latest/` convenience symlink or pointer** per experiment type, so "the newest results" has a stable path.
- **Retention:** `calls.jsonl` is large (1.3 MB for 3k calls); prune or gzip old raw logs, keep the summaries.
- Consider `--out` on `analyze.py` to also emit a rendered table (Markdown/HTML) for reports.
