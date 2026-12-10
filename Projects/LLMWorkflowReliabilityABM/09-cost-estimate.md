# 09 · Cost estimate for the rigorous 50-simulations-per-setting battery

> **⚠️ DGA figures below are SUPERSEDED (2026-09-21).** This estimate assumed DGA's LLM seam was the
> population operator-controller (~3 calls/sim, "≈ $4 total"). The DGA was **re-integrated to per-agent
> LLM movement** (Config 2, doc 10), which makes **one call per living agent per tick** — measured
> **~5,400–15,000 calls/sim**, moving DGA into the **expensive per-agent tier** (not "essentially free").
> Wherever this doc calls DGA cheap (the table rows, recommendation #2, the "$4" projection), read doc 10.
> The Schelling / Sugarscape / ZI figures are unaffected.

**Date:** 2026-09-21 · **Author:** Claude (Opus 4.8, ResearchTeam) · **Data:** measured (not guessed)
**Per-(seam×model) table:** `experiments/results/estimate_per_seam_model.csv`

Built from **real measurements**: per-call token+cost from the shadow run (`20260920T222046Z`, 3,000 calls),
per-model latency + Luna pricing from a timed micro-run, and **backend-call counts per simulation** measured
directly per seam.

## The decisive driver — API calls per SIMULATION (substrate-independent)
| Seam | calls / simulation | why |
|---|---|---|
| **DGA** (evolve+split) | **3** | population-level operator-controller (cheap tier) |
| **Schelling** (14×14) | **173** | per-agent, few relocations before quiescence |
| **Sugarscape** (n=80) | **1,883** | per-agent, every agent every tick |
| **ZI** (4 periods) | **~8,000** (range 2,000–32,000) | every trader quotes every tick; huge, quiescence-dependent |

*(The LLM query is the same regardless of language, so these counts do not change across the substrate axis —
but the substrate axis multiplies how many simulations run.)*

## Per-(seam × model) $/simulation (excerpt; full table in the CSV)
`$/sim = calls_per_sim × $/call`. Cheapest→dearest per call: mistral-nemo ($0.0000016) … sonnet-5 ($0.0007).
| Seam | cheapest model $/sim | dearest model $/sim |
|---|---|---|
| DGA | ~$0.0000 (mistral) | $0.0010 (sonnet) |
| Schelling | $0.0003 (mistral) | $0.059 (sonnet) |
| Sugarscape | $0.003 (mistral) | **$0.52** (sonnet) |
| ZI | $0.013 (mistral) | **$5.53** (sonnet) |

**Luna** (`openai/gpt-5.6-luna`, $0.20/$1.20, latency ~2.7s) sits mid-pack: ~$0.016/Schelling-sim,
$0.14/Sugarscape-sim, ~$0.94/ZI-sim.

**Latency (for wall-clock):** 0.5–2s (mistral, gemma, qwen-2.5, llama, deepseek), 3–6s (sonnet, haiku,
gpt-5-nano/mini, Luna), **18s (qwen3.8-flash — heavy reasoning)**. At the per-agent call counts, a single ZI
sim on a slow model is *hours*; concurrency is mandatory.

## Projection — the full rigorous cross
Settings = **language(6) × compile: native+WASM(2) × tool(2) × seam(4) × model(11 incl Luna)** × **50 samples**.
Because LLM cost is substrate-independent, language×compile×tool is a **24× multiplier** on the run count.

| Seam | projected cost |
|---|---|
| Schelling | $244 |
| Sugarscape | $2,065 |
| **ZI** | **$18,750** |
| DGA | $4 |
| **FULL CROSS** | **≈ $21,000  ·  ~133 million API calls** |

**This is not feasible** — and note the earlier finding: crossing language×WASM×LLM is *null by construction*
(the WASM host builds the prompt), so most of that $21k would measure noise unless the **native per-binary LLM
path** is built (your choice) — which makes the language axis *real* but keeps the 24× cost.

## Affordable scenarios (same 50 samples)
| Scenario | est. cost |
|---|---|
| **Python-only, no substrate cross**, all 4 seams, 50 | **~$1,755** (still ZI-dominated) |
| Python-only, **DGA + Schelling only**, 50 | **~$21** |
| Full substrate cross, **per-sim cap 40 calls** (partial drive) | ~$198 |
| Full substrate, cap 40, **cheap seams only (Schelling+DGA)** | ~$61 |

## What the estimate tells us (recommendation)
1. **ZI in-loop at full drive is the cost bomb** ($18.7k of the $21k) — thousands of per-agent calls/sim ×
   24× × 50. Either **budget-cap** ZI sims (partial drive) or exclude ZI from the full cross.
2. **DGA is essentially free** in-loop ($4 total) because its LLM seam is the population controller — so the
   Sugarscape-DGA parameter study you care about is cheap and should absolutely be done at 50.
3. **The substrate 24× multiplier** is the other big lever; combined with the null-by-construction WASM caveat,
   the language axis is only worth its cost via the native build, and even then a **per-sim call cap** is
   needed to keep it under a few hundred dollars.
4. **A workable rigorous plan** ≈ **$60–200**: Schelling + DGA at 50 across the substrate cross (cheap seams),
   Sugarscape/ZI budget-capped or Python-only, with the **parameter screen→sample** layered on (the screen is
   ~$3–5). This is where the science is (DGA parameters, workflow-following vs temperature/top_p) without the
   ZI blowout.
