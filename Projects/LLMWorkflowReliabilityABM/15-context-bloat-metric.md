# Context-Bloat Metric — Input Size as a Fraction of Each Model's Context Window

**Project:** LLMWorkflowReliabilityABM · **Date:** 2026-09-28 · **Author:** jlcatonjr@gmail.com (under Claude)
> **Update 2026-10-01 — see report #16 §4.5.** The 0.46% ceiling in §2 came from representative prompts.
> The largest chat prompt actually observed in the battery is 361 tokens (dga · informed on a WASM host),
> 1.1% of qwen's 32,768 window. The conclusion stands: no context pressure.

**Status:** implemented — future tracking wired in; current battery backfilled exactly.
**Written for:** the research team — a new standing measure of how much of each model's context window our
inputs consume.

---

## 1. Definition

Per LLM call:
- **`prompt_tokens`** — input tokens the model received (ground truth = OpenRouter `usage.prompt_tokens`,
  the provider's own tokenizer).
- **`context_window(model)`** — max context length, sourced from OpenRouter `/models` (see MODELS.md).
- **`context_fraction = prompt_tokens / context_window`** — the context-bloat measure.

Per cell we record `prompt_tokens_mean / _max / _p95 / _n`; `context_fraction` is derived per model.
Aggregated over (seam × model × regime × substrate).

**Statelessness.** Battery decisions are independent single-shot calls — no conversation history
accumulates — so per-call `prompt_tokens` is the entire context footprint; there is no cumulative bloat
today. The same fields capture growth if future seams add memory/tool transcripts.

## 2. Backfill results (exact, OpenRouter tokenizer, 2026-09-28)

Representative prompts per (seam × regime) tokenized via `usage.prompt_tokens` (the same tokenizer the
battery uses). Median `prompt_tokens` and `context_fraction`:

| prompt family | gpt-5-nano (400k) | qwen-2.5-7b (32k) | llama-3.1-8b (128k) | mistral-nemo (128k) |
|---|---|---|---|---|
| contentless (all seams) | 25t / 0.006% | 49t / **0.150%** | 30t / 0.023% | 23t / 0.018% |
| schelling informed (rich) | 118t / 0.030% | 150t / **0.458%** | 122t / 0.093% | 134t / 0.102% |
| zi informed (role-frame) | 47t / 0.012% | 76t / **0.232%** | 51t / 0.039% | 51t / 0.039% |
| dga informed (described) | 71t / 0.018% | 94t / **0.287%** | 76t / 0.058% | 72t / 0.055% |

**Reading.**
- **Inputs are negligible** — the largest is schelling-rich on qwen at **0.46%** of the window; every
  other cell is well under. No context pressure anywhere in the battery.
- **Informed ≈ 2–5× contentless** — the described option lists and role frames cost real tokens
  (schelling-rich is the heaviest because it lists ~9 options with fractions).
- **qwen (32k) is the canary** — with the smallest window it shows the highest fractions (~3–4× the 128k
  models, ~75× gpt-5-nano's 400k). Any future input-size regression will surface there first.

(Artifact: `context_bloat_backfill.json`, the per-model token counts, is reproducible from
`experiments/battery/openrouter_backend.mjs` windows + representative prompts.)

## 3. Future tracking (implemented, automatic, zero extra API cost)

`usage.prompt_tokens` AND `usage.completion_tokens` are already returned on every call (they drive cost).
We now also persist **full token accounting per model** (input + output), which was previously *not*
recorded — only the combined `cost` was stored, so per-model token counts were not recoverable:
- collect both per cell in the ledger (`openrouter_backend.mjs`: `ledger.ptoks` / `ledger.ctoks`,
  `note(cost, ptok, ctok)`); same for the python path (`run_inloop.py` backend `ptoks`/`ctoks`),
- stamp on every result row (both `paid_cell.mjs` and the python rec):
  `prompt_tokens_mean/_max/_p95/_n`, `prompt_tokens_sum`, `completion_tokens_sum/_mean/_max`,
  `total_tokens`, `context_window`, `context_fraction_mean/_max`,
- derive `context_fraction` and per-model totals downstream (sum `total_tokens` over a model's cells).

Regime-agnostic, every future cell, no extra API calls. Verified live: llama-native zi cell → prompt
1,395t / completion 156t / total 1,551t over 25 calls; completion_max=8 (instruct cap), context_fraction
mean 0.043%. gpt-5-nano (reasoning, max_tokens 2000) will dominate *output* tokens per model; instruct
models stay tiny (≤8 completion tokens/call).

**Backfill of output tokens for past cells** is derivable where needed: `completion_tokens ≈
(cost·1e6 − prompt_tokens·ppM) / cpM` from the stored `cost` and backfilled `prompt_tokens` — but going
forward it is recorded natively, so this is only for pre-2026-09-28 rows.

## 4. Integration into the evaluation framework

- `context_fraction` (mean + max) is a first-class column alongside `format_ok` / `accuracy` per
  (seam × model × regime) — see report #14 §5 (prompt-content axis). Informed vs contentless input size
  is now a reported quantity, not just an implicit cost difference.
- A battery-viz panel shows `context_fraction` by regime with qwen flagged.
- `prompt_tokens` also explains the prompt-side cost gap between regimes.

## 5. Provenance & guardrails

- Context windows are **sourced from OpenRouter**, not hand-guessed; refresh from
  `/api/v1/models/{slug}/endpoints` `context_length` and update MODELS.md + BATTERY_MODELS together.
- jev-1.13 is a structured decisions endpoint with no chat window → `contextWindow: null`,
  `context_fraction` N/A (still records `prompt_tokens` for reference).
- New fields are additive; existing rows/metrics are unchanged. Rows written before this change lack the
  fields (recover via the §2 backfill); rows from 2026-09-28 onward carry them natively.
