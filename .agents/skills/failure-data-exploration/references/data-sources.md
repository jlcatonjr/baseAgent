# Failure-relevant data sources (as of 2026-10-11)

| Source | Path | Unit | Time | Exposure |
|---|---|---|---|---|
| Battery wave `lean-2026-10` (main 8,000 + R1-min 240 cells) | `experiments/results/inloop/wave-lean-2026-10/<part>/<block>/runs.jsonl` (gitignored, local only) | one row per cell attempt (400 LLM calls per completed cell); `receipts[]` per call | receipts' `generation_id` = `gen-[dec-]<unix s>-…` | open (battery) |
| Battery zi rerun `lean-2026-10-zi-rerun` (120 cells) | `experiments/results/inloop/wave-lean-2026-10-zi-rerun/r1min/zi-informed/runs.jsonl` | as above | as above | open |
| Launch logs | `experiments/results/inloop/wave-lean-2026-10*.launch.log` | pool/cell events, SIGINT, watchdog | partial | open |
| Battery v1 (20–21 Sept) | `experiments/results/battery/<runid>/calls.jsonl` | one row per call, `error` text (HTTP code / curl rc), prompt features (`seam`, `n`, `mode`) | none per call | open |
| Experiment 1 pilots (9–10 Oct, Kevin's key) | `Projects/AgenticCapital/experiment1/results/pilot_20261009/summary.json` on `origin/agentic-capital-experiment1-spec-v3-6` | per model and segment: settled, infrastructure_failures, halts, latencies | segment start/stop | **call accounting only** |
| Item 24 of Part A v3.6 | same branch, `spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md` | narrative of the pilots' failures | times | read item 24 only |
| Screens at harness-a12-v3/v4/v5 | `Projects/AgenticCapital/experiment1/results/screens_*/summary.json`, `*/SCREEN_RESULT*.json` | per model x condition: unusable, infrastructure_failures | as_of | counts only (call logs not committed) |
| gemma/Parasail probe (Jim, 9 Oct) | `experiments/harness/evidence/gemma-parasail-2026-10-09/probe_records.jsonl` | one row per call: endpoint, concurrency, status, latency, time | per call | open (Jim's key) |

Not committed anywhere: the pilots' journals and call logs (Kevin's machine), the screens' call logs.
