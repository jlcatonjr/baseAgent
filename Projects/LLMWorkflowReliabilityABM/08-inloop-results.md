# 08 · In-loop LLM-driven simulation results (RQ3) — the actual simulations

**Date:** 2026-09-20 · **Author:** Claude (Opus 4.8, ResearchTeam) · **Run:** `experiments/results/inloop/20260921T004522Z`
**Harness:** `experiments/battery/run_inloop.py` · **Spend:** **$1.41 / 5,565 LLM calls / 240 cells / 0 errors** (hard cap $50)

## What this is (vs. the shadow battery)
The shadow battery (07) asked models isolated decision questions. **This runs the actual ABM simulations**: for
each (model, seam, seed) the real model runs twice at the same seed — a **rule baseline** and an **LLM-driven**
run (agents/controller decide through a mediated, budget-capped OpenRouter backend, fail-closed to the rule) —
and we compare the **emergent outcome** (RQ3 aggregate deviation).

- **Scope:** 10 models × {Schelling, Sugarscape, ZI, **DGA**} × 6 seeds = 240 cells.
- **DGA** per operator directive: **`breeds="evolve"` (GA-determined breed)** + **split landscape (separate
  sugar/spice sources, no mixed patches)**, smaller map. DGA's per-agent trade must stay `decisions="rule"`, so
  its LLM seam is the **population-level operator-controller** (the cheap tier).
- **Safety:** a hard **$50 global cap enforced inside the backend** (once reached, every agent falls back to the
  rule → spend cannot exceed it). Per-run call cap = 30 (the models' `llm_budget` is *per-agent*, not per-run).
- **Honest caveat — partial drive:** at 30 LLM calls/run on small maps, only a fraction of each sim's decisions
  are LLM-made (Schelling ~15%, ZI more); the rest use the rule. So these are *partially* LLM-driven sims; the
  deviations are what that partial drive produces (a lower bound on a fully-driven effect).

## Headline — mean |deviation| (LLM-driven − rule baseline), averaged over models & seeds
| seam | metric | baseline | mean \|deviation\| | relative |
|---|---|---|---|---|
| **ZI** | mean trade price | 103.8 (CE 105) | **~3.3** | ~3% — largest absolute drift |
| **DGA** (evolve+split) | average price | 1.250 | **~0.12** | **~10%** — largest relative shift |
| **Sugarscape** | population | 74.2 | ~1.1 | ~1.5% |
| **Schelling** | segregation | 0.923 | ~0.017 | ~2% |

## Findings

**1. ZI and DGA are where LLM-driving materially moves the emergent outcome.**
- **ZI:** LLM traders push the mean price *above* the ZI-C baseline's competitive convergence — deviation
  2.0–4.7 across models (qwen3.8-flash +4.67, deepseek +3.93, qwen-2.5 +3.90, gpt-5-mini +3.39, sonnet +3.27).
  The rule (zero-intelligence random within no-loss) converges tightly to CE≈105; LLM traders bid/ask
  systematically differently, drifting price to ~104–108. This is a clean RQ3 signal: the reasoner changes the
  market outcome.
- **DGA:** the LLM **operator-controller** lowers the emergent price (baseline 1.250 → 1.01–1.09 for
  mistral/haiku/deepseek/gpt-5-mini/sonnet; deviation up to 0.236). `gpt-5-nano`'s controller chose *no
  adjustment* every time (deviation 0.000) — a legitimate, conservative control policy.

**2. Schelling and Sugarscape are robust to (partial) LLM-driving.** Segregation deviates only 0.005–0.025 and
population only 0.7–1.8 — both models have strong attractors (segregation → ~0.92; carrying capacity → ~74), so
even LLM-made moves land near the rule's outcome. (Also partly the partial-drive caveat.)

**3. Engagement varies by model.** Per-agent seams hit the 30-call/run budget (≈180 LLM decisions over 6 seeds)
for most models; `qwen3.8-flash` Schelling engaged only twice (a reasoning model that mostly truncated at
`max_tokens=1200` → fell back to the rule), and `gpt-5-nano` ZI engaged 67 (more fallbacks). Fallback is
fail-closed (the rule), so low engagement = a more rule-like run, not a crash.

## Reproducibility & honesty
- `config.json` records the roster, seams, seeds, per-run budget, cap, git HEAD + dirty flag + script hash and
  the DGA config; `runs.jsonl` records every cell's baseline, LLM run, deviation and LLM-decision count.
- **Caveats:** partial LLM-drive (budget 30, small maps); DGA's LLM seam is the population controller, not the
  per-agent Cobb-Douglas trade (which is `decisions="rule"`-only — the instrument gap from `02` §2); the
  tool-vs-no-tool contrast is a shadow-tier result (07), not re-crossed in-loop; contexts here are the real
  running sim (not synthesized) — the in-loop faithfulness the shadow tier lacked.
- **We have now run the actual LLM-driven simulations** — the piece that was missing. Combined with Axis A
  (deterministic base sims), the shadow reliability battery (07), and this in-loop RQ3 run, the requested
  battery is executed end-to-end (compiler axis empty by proof; WASM-substrate a placebo for the LLM; Axtell
  and a fully per-agent-LLM DGA remain optional extensions).
