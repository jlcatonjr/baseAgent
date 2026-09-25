# 06 · Battery results — Schelling / Sugarscape / ZI (shadow tier, 50 samples)

**Date:** 2026-09-20 · **Author:** Claude (Opus 4.8, ResearchTeam) · **Run:** `experiments/results/battery/20260920T170332Z`
**Harness:** `experiments/battery/run_battery.py` (v2, 3-metric) · **Spend:** **$0.38 / 3,000 calls / 0 errors**
**Design:** 3 seams × 50 samples × 10 models × {with-tool, no-tool}. Every call's legal set, optimal set,
parsed index, raw answer, tokens and cost are in `calls.jsonl` (reproducible; config + git HEAD in `config.json`).

## Metrics (as recorded per call)
- **reliability** — the chosen action is within the script's **legal/constraint set** (operates within the rules).
- **accuracy** — the chosen action is what the script would **generate** (the rule's optimal action).
- `accuracy ⇒ reliability ⇒ format_ok`. Per-seam: Schelling/Sugarscape list only legal actions, so reliability
  = format-compliance and **accuracy is the discriminating axis**; ZI embeds a no-loss constraint, so
  **reliability is the discriminating axis** (accuracy degenerate with it).

## Headline (mean over 10 models)
| seam | mode | reliability | accuracy |
|---|---|---|---|
| Schelling | tool | 1.00 | **0.95** |
| Schelling | no-tool | 1.00 | **0.86** |
| Sugarscape | tool | 1.00 | 0.83 |
| Sugarscape | no-tool | 1.00 | 0.81 |
| ZI | tool | **0.90** | 0.90 |
| ZI | no-tool | **0.90** | 0.90 |

## Three findings

**1. Reliability ≠ accuracy — the split is real and model-dependent.** On Schelling/Sugarscape every model is
100% reliable (never leaves the action space) but accuracy ranges from perfect to poor — e.g. **llama-3.1-8b on
Sugarscape: reliability 1.00, accuracy 0.44–0.46** (reliable, but picks the wrong cell more than half the time).
On **ZI the weaker models break the constraint**: they return in-range indices but bid *above value* —
reliability **gemma 0.68–0.78, llama 0.62–0.68, mistral 0.72–0.86, qwen-2.5 0.86–0.88** — a failure the old
single "legality" metric would have scored as a pass.

**2. The tool effect is real and concentrated in the models that need it** (math-via-tools, confirmed at n=50).
Tool gain (accuracy with-tool − no-tool) on the arithmetic-lite Schelling decision:

| model | Schelling tool-gain |
|---|---|
| qwen-2.5-7b | **+0.30** |
| mistral-nemo | **+0.18** |
| gemma-2-27b | **+0.16** |
| claude-haiku-4.5 | **+0.12** |
| llama-3.1-8b | +0.06 |
| gpt-5-nano / gpt-5-mini / sonnet-5 / qwen3.8-flash | +0.00 (already at ceiling 1.00) |

The frontier/reasoning models are at the ceiling without the tool, so the tool cannot help them; it recovers
exactly the weaker models. Sugarscape (a pure comparison, no hidden arithmetic) shows ~0 tool effect (the
control), and ZI's tool effect is small/mixed (the constraint is stated either way).

**3. Clear capability ordering.** Perfect-or-near across all three seams: **gpt-5-nano, gpt-5-mini, sonnet-5,
qwen3.8-flash**; strong: **claude-haiku-4.5**; middling: **deepseek-chat, gemma-2-27b, qwen-2.5-7b**; weakest:
**mistral-nemo, llama-3.1-8b** (llama Sugarscape 0.44). Notably the two cheapest OpenAI reasoning models and the
qwen reasoning model are as reliable+accurate as Sonnet here.

## Caveats (honest)
- **Shadow tier**, not in-loop: these are isolated decision contexts (deterministic, seed-reproducible), not
  a running simulation. RQ3 aggregate deviation is a separate, capped in-loop run.
- **Contexts are synthesized** at the rule's real parameters (not harvested from live ABM runs) — a
  faithfulness upgrade for later; the decisions themselves are faithful to each rule.
- **Easy arithmetic:** these seams are arithmetic-lite/comparison; the large tool effect the pilot reported
  (15–40%→recovery) needs the full metabolism-weighted Cobb-Douglas (the DGA seam), still excluded pending the
  breed-config pin. So the tool effect here (up to +0.30 on weak models) is a *lower bound* on the real effect.
- ZI accuracy is degenerate with reliability by construction (stochastic-uniform rule); a distributional test
  of the chosen prices is the accuracy analog and the prices are recorded for it.
