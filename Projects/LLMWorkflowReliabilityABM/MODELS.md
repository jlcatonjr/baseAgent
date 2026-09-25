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
