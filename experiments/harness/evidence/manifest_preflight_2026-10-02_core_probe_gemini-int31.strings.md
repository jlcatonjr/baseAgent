# Manifest preflight (2026-10-02, core, probe, label gemini-int31)

Run seed 20261002; cap $0.250000 (ceiling $0.25); actual spend (usage.cost) $0.00038680; committed this run $0.00038680; ledger $0.00192018 -> $0.00230698. Reserved amounts are estimates.

| model | source | requested tag | snapshot provider_name | reported provider(s) | reported model(s) | finish reasons | reasoning_present | reasoning tokens (reported?) | usage/reply invalid | actual $ vs reserved $ |
|---|---|---|---|---|---|---|---|---|---|---|
| gemini-2.5-flash-lite | draft | google-ai-studio | Google AI Studio | Google AI Studio | google/gemini-2.5-flash-lite | ['stop', 'stop'] / native ['STOP', 'STOP'] | [False, False] | [0, 0] ([True, True]) | 0 / 0 | 0.00014630 vs 0.00058200 |
| gemini-2.5-flash-lite | control | google-ai-studio | Google AI Studio | Google AI Studio | google/gemini-2.5-flash-lite | ['stop'] / native ['STOP'] | [True] | [406] ([True]) | 0 / 0 | 0.00024050 vs 0.00051600 |

## Model checks (reported; they do not halt the run)

- **INFO** gemini-2.5-flash-lite `model_reported`: slug = google/gemini-2.5-flash-lite; snapshot_model_ids = ['google/gemini-2.5-flash-lite']; reported = ['google/gemini-2.5-flash-lite']; equals_slug = [True, True]; slug_or_dated_slug = [True, True]
- **PASS** gemini-2.5-flash-lite `provider_exact`: expected = Google AI Studio; reported = ['Google AI Studio']
- **PASS** gemini-2.5-flash-lite `meta_fields`: reasoning_present = 2; finish_reason = 2; native_finish_reason = 2; reasoning_tokens = 2; calls_ok = 2
- **PASS** gemini-2.5-flash-lite `reasoning_off`: rule = profile sends reasoning off: reasoning_tokens == 0 and reasoning_present false on every call
- **INFO** gemini-2.5-flash-lite (CONTROL, reasoning on) `model_reported`: slug = google/gemini-2.5-flash-lite; snapshot_model_ids = ['google/gemini-2.5-flash-lite']; reported = ['google/gemini-2.5-flash-lite']; equals_slug = [True]; slug_or_dated_slug = [True]
- **PASS** gemini-2.5-flash-lite (CONTROL, reasoning on) `provider_exact`: expected = Google AI Studio; reported = ['Google AI Studio']
- **PASS** gemini-2.5-flash-lite (CONTROL, reasoning on) `meta_fields`: reasoning_present = 1; finish_reason = 1; native_finish_reason = 1; reasoning_tokens = 1; calls_ok = 1
- **PASS** gemini-2.5-flash-lite (CONTROL, reasoning on) `positive_control`: rule = reasoning ON: reasoning_present true AND reasoning_tokens > 0 on every call (the predicates fire); reasoning_present_fired = 1; reasoning_tokens_fired = 1

## Informational (every profile): the v3 halt's view, and OpenRouter's generation stats

- gemini-2.5-flash-lite: would_breach 0 of 2 (-); generation stats 0 of 2; native_tokens_reasoning [None, None]; native_tokens_completion [None, None]; native provider(s) -
- gemini-2.5-flash-lite (CONTROL): would_breach 1 of 1 (reasoning_present true, reasoning_tokens > 0); generation stats 0 of 1; native_tokens_reasoning [None]; native_tokens_completion [None]; native provider(s) -

## Draft parameter check (reported, not blocking)

- gemini-2.5-flash-lite/core: would pass: False; not sent and uncovered: ['frequency_penalty', 'presence_penalty', 'top_k', 'min_p']; params_digest 9c73c892a6a6f383f253f5779ce6facd682b8ce05bc25a5d00c4f98b09198a0f; context_digest 8755f83ba830ad71f88bfb61643fe6381ced3ba8dc4cb2246e219531fd9e3913

## Control parameter check (reported, not blocking)

- gemini-2.5-flash-lite/core: would pass: False; not sent and uncovered: ['frequency_penalty', 'presence_penalty', 'top_k', 'min_p']; other: ['(gemini-2.5-flash-lite/core): max_tokens is sent as 512, the standard is 8', "(gemini-2.5-flash-lite/core): reasoning is sent as {'effort': 'low'}, the standard is 'none'"]; params_digest 3169752a12f4e9bdc424c9b14d5a077060b18da2028b88eef1dd4d6a7c39c737; context_digest 8755f83ba830ad71f88bfb61643fe6381ced3ba8dc4cb2246e219531fd9e3913

Probe evidence: the .json.gz also keeps each call's raw `reasoning`, `reasoning_details`, reply text and `usage` block (`raw`); this table does not.
