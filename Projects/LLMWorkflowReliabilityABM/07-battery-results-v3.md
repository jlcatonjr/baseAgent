# 07 · Battery results v3 (audited harness) — Schelling / Sugarscape / ZI

**Date:** 2026-09-20 · **Author:** Claude (Opus 4.8, ResearchTeam) · **Run:** `experiments/results/battery/20260920T222046Z`
**Harness:** `run_battery.py` v3 (`parse_rule_version=v3-decimal-safe-cue`) · **Spend:** **$0.38 / 3,000 calls / 0 truncations / 2 transient errors**
**Supersedes:** `06-battery-results-2026-09-20.md` (v1 harness had a decimal-parse bug + uncalibrated rates; numbers here replace it).

## What changed from 06 (both audits applied)
- **Decimal-safe parse** — v1 mis-read `0.571` as index `0`, corrupting the Schelling no-tool arm; fixed. (Schelling
  no-tool mean accuracy moved 0.86 → **0.90** once fraction restatements stopped being mis-scored.)
- **Non-trivial contexts** — v1 had 7.3% of ZI contexts unanswerable (no safe price) and some all-safe; now every
  context has `1 ≤ |optimal| ≤ |legal| < n`.
- **Calibration** — every rate is now reported **against its per-context null (chance)** with a **95% Wilson CI**
  and the **lift** over null.
- **Truncation** flagged/retried/excluded; **honest per-seam labels** (below).

## How to read each seam (live metric)
- **Schelling** — accuracy of the STAY/RELOCATE satisfaction decision; null 0.50. **The only seam with a genuine
  arithmetic tool contrast** (tool pre-computes the same-fraction; no-tool makes the model compute it).
- **Sugarscape** — accuracy of the Rule-M argmax; null ≈0.25. **Comparison control** (no arithmetic to offload →
  expect ≈0 tool effect).
- **ZI** — **reliability** (bid within the no-loss set); null ≈0.52. **Constraint-following** (accuracy is
  degenerate with reliability; not a tool test).
- (Reliability is tautological = format-compliance for Schelling/Sugarscape, so accuracy is their live axis.)

## Headline (mean over 10 models; live metric, lift over null)
| seam | mode | live metric | null | lift |
|---|---|---|---|---|
| Schelling | tool / no-tool | 0.96 / 0.90 | 0.50 | **+0.46 / +0.40** |
| Sugarscape | tool / no-tool | 0.85 / 0.84 | 0.25 | **+0.60 / +0.59** |
| ZI | tool / no-tool | 0.88 / 0.88 | 0.52 | **+0.36 / +0.36** |

Every seam sits **well above chance** in both modes — the workflows are learnable — but the tool-vs-no-tool gap
is small at the mean.

## Findings (calibrated, with CIs)

**1. Reliability ≠ accuracy, confirmed.** All models are ~100% *reliable* on Schelling/Sugarscape (never leave
the action set — this is by construction), but *accuracy* varies from ceiling to near-null: **mistral-nemo
Schelling no-tool 0.56 [0.42,0.69]** (barely above the 0.50 null), **llama/qwen-2.5/gemma Sugarscape ~0.70–0.76**.
On **ZI** the weak models genuinely break the no-loss constraint — **reliability gemma 0.64–0.74, llama 0.56–0.64,
mistral 0.68** vs the 0.52 null — a real constraint-violation signal.

**2. The tool effect is mostly within noise at n=50 — only ONE cell is statistically clear.** Of 30 model×seam
tool contrasts, exactly one has disjoint 95% CIs: **qwen-2.5-7b on Schelling, tool 1.00 vs no-tool 0.70 (Δ+0.30,
CIs disjoint).** Others trend positive on Schelling (gemma +0.12, mistral +0.16) but their CIs overlap, so they
are not distinguishable from zero here. Sugarscape (the control) shows ≈0 as designed; ZI ≈0 (constraint stated
either way). **This is the corrected picture** — v1 reported several +0.12…+0.18 gains as if real; with CIs they
are noise. The large tool effect the pilot found needs the harder **Cobb-Douglas/DGA** arithmetic (deferred).

**3. Capability order (unchanged, now with CIs).** Perfect-or-near across all three seams: **gpt-5-nano,
gpt-5-mini, sonnet-5, qwen3.8-flash**; strong: **claude-haiku-4.5, deepseek-chat**; middling: **gemma-2-27b,
qwen-2.5-7b**; weakest: **llama-3.1-8b, mistral-nemo** (mistral Sugarscape 0.48 — at the null). The two cheapest
OpenAI reasoning models match Sonnet here.

## Reproducibility & honesty
- `config.json` records the roster+prices, seams, samples, seed, tokens, temperature, cap, concurrency,
  `git_head`, **`git_dirty=true`** (the harness edits are uncommitted — flagged, not hidden), and a
  `script_sha256`. `calls.jsonl` records every call's legal set, optimal set, per-context null, parsed index,
  compliance flag, raw answer, tokens and cost. `analyze.py` regenerates every table.
- **Deferred debt (needs new runs, documented):** the C1′ format control (so the tool effect isn't confounded
  with prompt reformatting); contexts **harvested** from live ABM runs rather than synthesized; **distributional
  KS/χ²** tests for the stochastic seams (Schelling relocation target, ZI price distribution — prices are
  recorded); and the real metabolism-weighted **Cobb-Douglas/DGA** seam where the tool effect should be largest.
- **Shadow tier**, not in-loop; **compiler axis empty** (Axis A bit-identical); **WASM substrate a placebo** for
  the LLM decision; **DGA excluded** pending the breed-config pin.
