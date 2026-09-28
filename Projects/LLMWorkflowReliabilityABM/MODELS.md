# LLM roster — LLM × substrate battery (confirmed 2026-09-19)

All routed via **OpenRouter** (one cost meter) except `qwen3:8b`, which is **local Ollama** (free). Tiers match
the original low/mid capability screen. The six "reused" models are a **best-effort reconstruction** of that
screen (the original slugs were never committed) and were **operator-confirmed** on 2026-09-19.

| Tier | Slug | Provider route | Role |
|---|---|---|---|
| low | `qwen3:8b` | ollama (local, free) | pinned baseline |
| low | `qwen/qwen-2.5-7b-instruct` | openrouter | reused (reconstructed) |
| low | `meta-llama/llama-3.1-8b-instruct` | openrouter | reused (reconstructed) |
| low | `mistralai/mistral-nemo` | openrouter | reused (subs delisted `mistral-7b-instruct`, verified 2026-09-20) |
| low | `google/gemma-2-27b-it` | openrouter | reused (subs delisted `gemma-2-9b-it`; note: 27B is mid-size) |
| low | `microsoft/phi-3.5-mini-128k-instruct` | openrouter | reused (reconstructed) |
| low | `deepseek/deepseek-r1-distill-qwen-7b` | openrouter | reused (reconstructed) |
| low | `anthropic/claude-haiku-4.5` | openrouter | added (Claude low) |
| low | `openai/gpt-5-nano` | openrouter | added (OpenAI low) — **slug to verify vs live list** |
| mid | `qwen/qwen3.8-flash` | openrouter | pinned (prior live S-tier) |
| mid | `anthropic/claude-sonnet-5` | openrouter | added (Claude mid) |
| mid | `openai/gpt-5-mini` | openrouter | added (OpenAI mid) — **slug to verify vs live list** |

**Before any spend:** verify the two OpenAI slugs against OpenRouter's `/api/v1/models` (as was done for
`qwen/qwen3.8-flash`); substitute the nearest served tier if a slug is not live. Keys are injected per-call from
operator custody (`OPENROUTER_API_KEY`), never stored.

## Context windows (for the context-bloat metric)

Sourced from OpenRouter `/api/v1/models/{slug}/endpoints` `context_length` on 2026-09-28 (do not hardcode
guesses; refresh from the endpoint). Used for `context_fraction = prompt_tokens / contextWindow`
(experiments/battery/openrouter_backend.mjs::BATTERY_MODELS; report #15).

| Battery model | context window (tokens) |
|---|---:|
| `openai/gpt-5-nano` | 400,000 |
| `qwen/qwen-2.5-7b-instruct` | 32,768 |
| `meta-llama/llama-3.1-8b-instruct` | 131,072 |
| `mistralai/mistral-nemo` | 131,072 |
| `typesafe/jev-1.13` | n/a (structured decisions endpoint — no chat window) |

qwen (32k) is the tightest window and the natural canary for input-size regressions.
