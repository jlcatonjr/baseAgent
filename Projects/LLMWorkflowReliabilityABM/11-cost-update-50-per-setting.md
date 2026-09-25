# 11 · Cost update — 50 simulations per setting (DGA corrected to per-agent)

**Date:** 2026-09-21 · **Author:** Claude (Opus 4.8, ResearchTeam) · **Supersedes the DGA figures in doc 09**
**Data:** measured per-call cost + per-seam call counts (`experiments/results/estimate_per_seam_model.csv`, DGA rows now 5,400 calls/sim)

A **setting** = (language, compile-choice, tool, seam, model). Because the LLM query is
substrate-independent (the WASM host builds the prompt), cost per simulation depends only on
**(seam, model)**; language(6) × compile(2: native+WASM) × tool(2) = **24 settings share each
(seam, model)**, so each appears in 24 × 50 = **1,200 simulations** in the full cross.

## $/simulation by seam (across the 11 models)

| Seam | calls / sim | $/sim min (mistral) | median | max (sonnet) |
|---|---:|---:|---:|---:|
| Schelling | 173 | 0.0003 | 0.0095 | 0.0593 |
| Sugarscape | 1,883 | 0.0032 | 0.115 | 0.520 |
| **DGA** (per-agent, 120-tick) | **5,400** | **0.009** | **0.298** | **1.851** |
| ZI | 8,000 | 0.013 | 0.642 | 5.528 |

**DGA is no longer free** — the corrected per-agent integration (1 call per living agent per tick,
growing population) puts it just below ZI, where doc 09 had it at 3 calls/sim.

## Full cross — 50 samples per setting

Settings = language(6) × compile(2) × tool(2) × seam(4) × model(11) × **50 samples** = **52,800 simulations**.

| Seam | projected cost |
|---|---:|
| Schelling | $244 |
| Sugarscape | $2,065 |
| **DGA** | **$7,624** |
| ZI | $18,750 |
| **FULL CROSS** | **≈ $28,700 · ~204 million API calls** |

vs doc 09's stale ≈ $21,000 / ~133M calls — the ~$7,600 DGA increase and ~71M extra calls are the correction.

## DGA depends on run length — measurement vs convergence

The parameter **convergence** you asked for (GA drives the sampling params to the best value) needs many
generations; the stub reached it at ~**400 ticks (~18,000 calls/sim)**, not 120.

| DGA config | calls/sim | $/sim (min–max) | DGA full cross | DGA Python-only, 50 |
|---|---:|---:|---:|---:|
| Measure reliability (120 ticks) | 5,400 | 0.009 – 1.85 | $7,624 | $318 |
| **Observe convergence (400 ticks)** | **18,000** | **0.03 – 6.17** | **$25,415** | **$1,059** |

At the convergence length, DGA alone rivals ZI and the full cross rises to **≈ $46,000**.

## Affordable scenarios (50 samples, corrected)

| Scenario | est. cost |
|---|---:|
| Python-only, no substrate cross, all 4 seams | **$1,195** |
| Python-only, DGA + Schelling only | $328 |
| Full substrate cross, cheap models only (mistral/llama/qwen-2.5), all seams | $409 |
| **DGA-only, Python-only, 50, all 11 models (120-tick)** | **$318** |
| DGA-only, Python-only, 50, all 11 models (400-tick convergence) | $1,059 |
| DGA-only, full substrate cross, 50 (120-tick) | $7,624 |

## Complete per-(seam × model) CSV
`experiments/results/estimate_per_seam_model.csv` — **55 rows** (11 models × 5 seam-configs: schelling,
sugarscape, zi, dga [120-tick measure], dga_converge [400-tick]). Columns: `seam, model, tier,
cost_per_call_usd, calls_per_sim, cost_per_sim_usd, cost_50sims_python_usd, cost_50sims_fullcross_usd`.
**Tiers:** cheap = mistral-nemo, llama-3.1-8b, qwen-2.5-7b · mid = deepseek, gemma-2-27b, qwen3.8-flash,
gpt-5-nano, gpt-5.6-luna · frontier = haiku-4.5, gpt-5-mini, sonnet-5.

## Running with cheaper models — roll-ups (50 samples)

| Model set | Python-only, 4 seams | Full cross (×24), 4 seams |
|---|---:|---:|
| All 11 models | $1,195 | $28,684 |
| Cheap + mid (8 models) | $316 | $7,588 |
| **Cheap only (3 models)** | **$17** | **$409** |
| Cheap only, no ZI (3 seams) | — | $225 |

DGA-only (the parameter-evolution study), cheap models, 50 samples:
- 120-tick (reliability read): **$7 Python-only**
- 400-tick (full convergence): **$22 Python-only** · cheap+mid: $333

## Recommendation
1. The **substrate 24× multiplier is null by construction** for the LLM (the WASM host builds the prompt) unless the native per-binary LLM path is built — so the full-cross $28.7k mostly measures noise on the language×compile axis. The **science is Python-only** unless/until that build lands.
2. Where your interest is the **GA converging the LLM parameters**, run **DGA-only, Python-only, 50 samples, 400-tick ≈ $1,059** (all 11 models) — or ~$318 at 120 ticks if you only need the reliability/accuracy read, not full convergence.
3. ZI stays the cost bomb; budget-cap or exclude it from any full-cross run.
