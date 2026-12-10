# Manifest preflight (2026-10-04, core)

Run seed 20261004; cap $0.250000 (ceiling $0.25); actual spend (usage.cost) $0.00248706; committed this run $0.00403626; ledger $0.00230698 -> $0.00634324. Reserved amounts are estimates.

| model | source | requested tag | snapshot provider_name | reported provider(s) | reported model(s) | finish reasons | reasoning_present | reasoning tokens (reported?) | usage/reply invalid | actual $ vs reserved $ |
|---|---|---|---|---|---|---|---|---|---|---|
| gpt-4o-mini | manifest | openai | OpenAI | OpenAI | openai/gpt-4o-mini | ['stop', 'stop', 'stop', 'stop'] / native ['stop', 'stop', 'stop', 'stop'] | [False, False, False, False] | [0, 0, 0, 0] ([True, True, True, True]) | 0 / 0 | 0.00041940 vs 0.00181125 |
| gemma-3-27b-it | manifest | deepinfra/fp8 | DeepInfra | DeepInfra | google/gemma-3-27b-it | ['stop', 'stop'] / native ['stop', 'stop'] | [False, False] | [0, 0] ([True, True]) | 0 / 0 | 0.00011784 vs 0.00147440 |
| llama-3.3-70b-instruct | manifest | deepinfra/turbo | DeepInfra | DeepInfra | meta-llama/llama-3.3-70b-instruct | ['stop', 'stop', 'stop'] / native ['stop', 'stop', 'stop'] | [False, False, False] | [0, 0, 0] ([True, True, True]) | 0 / 0 | 0.00021912 vs 0.00149360 |
| qwen3-30b-a3b-instruct-2507 | manifest | nebius/fp8 | Nebius | Nebius | qwen/qwen3-30b-a3b-instruct-2507 | ['stop', 'stop', 'stop', 'stop'] / native ['stop', 'stop', 'stop', 'stop'] | [False, False, False, False] | [0, 0, 0, 0] ([True, True, True, True]) | 0 / 0 | 0.00030180 vs 0.00121560 |
| gemini-2.5-flash-lite | manifest | google-ai-studio | Google AI Studio | Google AI Studio | google/gemini-2.5-flash-lite | ['stop', 'stop', 'stop', 'stop'] / native ['STOP', 'STOP', 'STOP', 'STOP'] | [False, False, False, False] | [0, 0, 0, 0] ([True, True, True, True]) | 0 / 0 | 0.00030410 vs 0.00121040 |
| gpt-4.1-mini | manifest | openai | OpenAI | OpenAI | openai/gpt-4.1-mini | ['stop', 'stop', 'stop', 'stop'] / native ['completed', 'completed', 'completed', 'completed'] | [False, False, False, False] | [0, 0, 0, 0] ([True, True, True, True]) | 0 / 0 | 0.00112480 vs 0.00476400 |

## Model checks (reported; they do not halt the run)

- **INFO** gpt-4o-mini `model_reported`: slug = openai/gpt-4o-mini; snapshot_model_ids = ['openai/gpt-4o-mini']; reported = ['openai/gpt-4o-mini']; equals_slug = [True, True, True, True]; slug_or_dated_slug = [True, True, True, True]
- **PASS** gpt-4o-mini `provider_exact`: expected = OpenAI; reported = ['OpenAI']
- **PASS** gpt-4o-mini `meta_fields`: reasoning_present = 4; finish_reason = 4; native_finish_reason = 4; reasoning_tokens = 4; calls_ok = 4
- **INFO** gemma-3-27b-it `model_reported`: slug = google/gemma-3-27b-it; snapshot_model_ids = ['google/gemma-3-27b-it']; reported = ['google/gemma-3-27b-it']; equals_slug = [True, True]; slug_or_dated_slug = [True, True]
- **PASS** gemma-3-27b-it `provider_exact`: expected = DeepInfra; reported = ['DeepInfra']
- **PASS** gemma-3-27b-it `meta_fields`: reasoning_present = 2; finish_reason = 2; native_finish_reason = 2; reasoning_tokens = 2; calls_ok = 2
- error (gemma-3-27b-it): HTTP 429: API error 429: Provider returned error
- error (gemma-3-27b-it): HTTP 429: API error 429: Provider returned error
- error (gemma-3-27b-it): HTTP 429: API error 429: Provider returned error
- error (gemma-3-27b-it): HTTP 429: API error 429: Provider returned error
- **INFO** llama-3.3-70b-instruct `model_reported`: slug = meta-llama/llama-3.3-70b-instruct; snapshot_model_ids = ['meta-llama/llama-3.3-70b-instruct']; reported = ['meta-llama/llama-3.3-70b-instruct']; equals_slug = [True, True, True]; slug_or_dated_slug = [True, True, True]
- **PASS** llama-3.3-70b-instruct `provider_exact`: expected = DeepInfra; reported = ['DeepInfra']
- **PASS** llama-3.3-70b-instruct `meta_fields`: reasoning_present = 3; finish_reason = 3; native_finish_reason = 3; reasoning_tokens = 3; calls_ok = 3
- error (llama-3.3-70b-instruct): HTTP 429: API error 429: Provider returned error
- error (llama-3.3-70b-instruct): HTTP 429: API error 429: Provider returned error
- **PASS** qwen3-30b-a3b-instruct-2507 `model_exact`: expected = qwen/qwen3-30b-a3b-instruct-2507; reported = ['qwen/qwen3-30b-a3b-instruct-2507']
- **PASS** qwen3-30b-a3b-instruct-2507 `provider_exact`: expected = Nebius; reported = ['Nebius']
- **PASS** qwen3-30b-a3b-instruct-2507 `meta_fields`: reasoning_present = 4; finish_reason = 4; native_finish_reason = 4; reasoning_tokens = 4; calls_ok = 4
- **INFO** gemini-2.5-flash-lite `model_reported`: slug = google/gemini-2.5-flash-lite; snapshot_model_ids = ['google/gemini-2.5-flash-lite']; reported = ['google/gemini-2.5-flash-lite']; equals_slug = [True, True, True, True]; slug_or_dated_slug = [True, True, True, True]
- **PASS** gemini-2.5-flash-lite `provider_exact`: expected = Google AI Studio; reported = ['Google AI Studio']
- **PASS** gemini-2.5-flash-lite `meta_fields`: reasoning_present = 4; finish_reason = 4; native_finish_reason = 4; reasoning_tokens = 4; calls_ok = 4
- **PASS** gemini-2.5-flash-lite `reasoning_off`: rule = profile sends reasoning off: reasoning_tokens == 0 and reasoning_present false on every call
- **INFO** gpt-4.1-mini `model_reported`: slug = openai/gpt-4.1-mini; snapshot_model_ids = ['openai/gpt-4.1-mini']; reported = ['openai/gpt-4.1-mini']; equals_slug = [True, True, True, True]; slug_or_dated_slug = [True, True, True, True]
- **PASS** gpt-4.1-mini `provider_exact`: expected = OpenAI; reported = ['OpenAI']
- **PASS** gpt-4.1-mini `meta_fields`: reasoning_present = 4; finish_reason = 4; native_finish_reason = 4; reasoning_tokens = 4; calls_ok = 4

## Informational (every profile): the v3 halt's view, and OpenRouter's generation stats

- gpt-4o-mini: would_breach 0 of 4 (-); generation stats 4 of 4; native_tokens_reasoning [0, 0, 0, 0]; native_tokens_completion [1, 1, 1, 1]; native provider(s) OpenAI
- gemma-3-27b-it: would_breach 0 of 2 (-); generation stats 2 of 2; native_tokens_reasoning [0, 0]; native_tokens_completion [3, 2]; native provider(s) DeepInfra
- llama-3.3-70b-instruct: would_breach 0 of 3 (-); generation stats 3 of 3; native_tokens_reasoning [0, 0, 0]; native_tokens_completion [2, 2, 2]; native provider(s) DeepInfra
- qwen3-30b-a3b-instruct-2507: would_breach 0 of 4 (-); generation stats 4 of 4; native_tokens_reasoning [0, 0, 0, 0]; native_tokens_completion [3, 3, 3, 3]; native provider(s) Nebius
- gemini-2.5-flash-lite: would_breach 0 of 4 (-); generation stats 4 of 4; native_tokens_reasoning [0, 0, 0, 0]; native_tokens_completion [2, 2, 2, 2]; native provider(s) Google AI Studio
- gpt-4.1-mini: would_breach 0 of 4 (-); generation stats 4 of 4; native_tokens_reasoning [0, 0, 0, 0]; native_tokens_completion [2, 2, 2, 2]; native provider(s) OpenAI
