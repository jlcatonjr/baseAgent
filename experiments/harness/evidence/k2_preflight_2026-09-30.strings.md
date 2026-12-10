# K2 preflight strings table (2026-09-30)

Run seed 20260930; cap $0.033473 (ceiling $0.30); actual spend (usage.cost) $0.00424895; committed $0.00424895. Reserved amounts are estimates.

| model | requested tag | snapshot provider_name | reported provider(s) | provider verdict | reported model(s) | model verdict | missing provider / model (identical calls) | system_fingerprint | reasoning tokens | usage/reply invalid | actual $ vs reserved $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| llama-3.1-8b | deepinfra/fp8 | DeepInfra | DeepInfra | match | meta-llama/llama-3.1-8b-instruct | match | 0 / 0 (0 / 0) | - | [0, 0, 0, 0] | 0 / 0 | 0.00005668 vs 0.00024356 |
| mistral-nemo | deepinfra/fp8 | DeepInfra | DeepInfra | match | mistralai/mistral-nemo | match | 0 / 0 (0 / 0) | - | [0, 0, 0, 0] | 0 / 0 | 0.00005723 vs 0.00023033 |
| mistral-small-3.2-24b-instruct | deepinfra/fp8 | DeepInfra | DeepInfra | match | mistralai/mistral-small-3.2-24b-instruct | match | 0 / 0 (0 / 0) | - | [0, 0, 0, 0] | 0 / 0 | 0.00022973 vs 0.00091720 |
| qwen3-14b | deepinfra/fp8 | DeepInfra | DeepInfra | match | qwen/qwen3-14b | match | 0 / 0 (0 / 0) | - | [8, 8, 9, 8] | 0 / 0 | 0.00036600 vs 0.00146712 |
| gpt-4o-mini | openai | OpenAI | OpenAI | match | openai/gpt-4o-mini | match | 0 / 0 (0 / 0) | fp_0b9898f509, fp_7fd239739d | [0, 0, 0, 0] | 0 / 0 | 0.00041940 vs 0.00181110 |
| claude-haiku-4.5 | amazon-bedrock/global | Amazon Bedrock | Amazon Bedrock | match | anthropic/claude-haiku-4.5 | match | 0 / 0 (0 / 0) | - | [0, 0, 0, 0] | 0 / 0 | 0.00305200 vs 0.01188600 |
| jev-1.13 | typesafe | TypeSafe | TypeSafe | match | typesafe/jev-1.13-20260917 | match | 0 / 0 (0 / 0) | - | [None] | 0 / 0 | 0.00006791 vs 0.00018110 |

## Preflight items

- **P1** llama-3.1-8b: accepted_without_400 = yes; served_by_snapshot_provider = yes
- **P1** mistral-nemo: accepted_without_400 = yes; served_by_snapshot_provider = yes
- **P1** mistral-small-3.2-24b-instruct: accepted_without_400 = yes; served_by_snapshot_provider = yes
- **P1** qwen3-14b: accepted_without_400 = yes; served_by_snapshot_provider = yes
- **P2** qwen3-14b: zero_reasoning_tokens = no; reasoning_tokens_reported_calls = 4; no_reasoning_text_or_think_block = no
- **P4** gpt-4o-mini: accepted_without_400 = yes; system_fingerprint_reported = yes
- **P3** claude-haiku-4.5: accepted_without_400 = yes; no_thinking_output = yes; temperature_default_1_on_bedrock = not observable (no response field reports it); rests on the AWS documented default
- **jev** jev-1.13: reports_both = yes
