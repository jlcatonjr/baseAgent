# Manifest preflight (2026-10-02, core, probe)

Run seed 20261002; cap $0.250000 (ceiling $0.25); actual spend (usage.cost) $0.00082218; committed this run $0.00192018; ledger $0.00000000 -> $0.00192018. Reserved amounts are estimates.

| model | source | requested tag | snapshot provider_name | reported provider(s) | reported model(s) | finish reasons | reasoning_present | reasoning tokens (reported?) | usage/reply invalid | actual $ vs reserved $ |
|---|---|---|---|---|---|---|---|---|---|---|
| llama-3.3-70b-instruct | draft | deepinfra/turbo | DeepInfra | DeepInfra | meta-llama/llama-3.3-70b-instruct | ['stop', 'stop'] / native ['stop', 'stop'] | [False, False] | [0, 0] ([True, True]) | 0 / 0 | 0.00013568 vs 0.00058802 |
| qwen3-30b-a3b-instruct-2507 | draft | nebius/fp8 | Nebius | Nebius | qwen/qwen3-30b-a3b-instruct-2507 | ['stop', 'stop'] / native ['stop', 'stop'] | [False, False] | [0, 0] ([True, True]) | 0 / 0 | 0.00014490 vs 0.00058440 |
| gemini-2.5-flash-lite | draft | google-ai-studio | Google AI Studio | - | - | [] / native [] | [] | [] ([]) | 0 / 0 | 0.00000000 vs 0.00058200 |
| gpt-4.1-mini | draft | openai | OpenAI | OpenAI | openai/gpt-4.1-mini | ['stop', 'stop'] / native ['completed', 'completed'] | [False, False] | [0, 0] ([True, True]) | 0 / 0 | 0.00054160 vs 0.00228840 |
| gemini-2.5-flash-lite | control | google-ai-studio | Google AI Studio | - | - | [] / native [] | [] | [] ([]) | 0 / 0 | 0.00000000 vs 0.00051600 |

## Model checks (reported; they do not halt the run)

- **INFO** llama-3.3-70b-instruct `model_reported`: slug = meta-llama/llama-3.3-70b-instruct; snapshot_model_ids = ['meta-llama/llama-3.3-70b-instruct']; reported = ['meta-llama/llama-3.3-70b-instruct']; equals_slug = [True, True]; slug_or_dated_slug = [True, True]
- **PASS** llama-3.3-70b-instruct `provider_exact`: expected = DeepInfra; reported = ['DeepInfra']
- **PASS** llama-3.3-70b-instruct `meta_fields`: reasoning_present = 2; finish_reason = 2; native_finish_reason = 2; reasoning_tokens = 2; calls_ok = 2
- **PASS** qwen3-30b-a3b-instruct-2507 `model_exact`: expected = qwen/qwen3-30b-a3b-instruct-2507; reported = ['qwen/qwen3-30b-a3b-instruct-2507']
- **PASS** qwen3-30b-a3b-instruct-2507 `provider_exact`: expected = Nebius; reported = ['Nebius']
- **PASS** qwen3-30b-a3b-instruct-2507 `meta_fields`: reasoning_present = 2; finish_reason = 2; native_finish_reason = 2; reasoning_tokens = 2; calls_ok = 2
- **INFO** gemini-2.5-flash-lite `model_reported`: slug = google/gemini-2.5-flash-lite; snapshot_model_ids = ['google/gemini-2.5-flash-lite']; reported = []; equals_slug = []; slug_or_dated_slug = []
- **UNDETERMINED** gemini-2.5-flash-lite `provider_exact`: expected = Google AI Studio; reported = []
- **UNDETERMINED** gemini-2.5-flash-lite `meta_fields`: reasoning_present = 0; finish_reason = 0; native_finish_reason = 0; reasoning_tokens = 0; calls_ok = 0
- **UNDETERMINED** gemini-2.5-flash-lite `reasoning_off`: rule = profile sends reasoning off: reasoning_tokens == 0 and reasoning_present false on every call
- error (gemini-2.5-flash-lite): HTTP 400: API error 400: Provider returned error
- error (gemini-2.5-flash-lite): HTTP 400: API error 400: Provider returned error
- **INFO** gpt-4.1-mini `model_reported`: slug = openai/gpt-4.1-mini; snapshot_model_ids = ['openai/gpt-4.1-mini']; reported = ['openai/gpt-4.1-mini']; equals_slug = [True, True]; slug_or_dated_slug = [True, True]
- **PASS** gpt-4.1-mini `provider_exact`: expected = OpenAI; reported = ['OpenAI']
- **PASS** gpt-4.1-mini `meta_fields`: reasoning_present = 2; finish_reason = 2; native_finish_reason = 2; reasoning_tokens = 2; calls_ok = 2
- **INFO** gemini-2.5-flash-lite (CONTROL, reasoning on) `model_reported`: slug = google/gemini-2.5-flash-lite; snapshot_model_ids = ['google/gemini-2.5-flash-lite']; reported = []; equals_slug = []; slug_or_dated_slug = []
- **UNDETERMINED** gemini-2.5-flash-lite (CONTROL, reasoning on) `provider_exact`: expected = Google AI Studio; reported = []
- **UNDETERMINED** gemini-2.5-flash-lite (CONTROL, reasoning on) `meta_fields`: reasoning_present = 0; finish_reason = 0; native_finish_reason = 0; reasoning_tokens = 0; calls_ok = 0
- **UNDETERMINED** gemini-2.5-flash-lite (CONTROL, reasoning on) `positive_control`: rule = reasoning ON: reasoning_present true AND reasoning_tokens > 0 on every call (the predicates fire); reasoning_present_fired = 0; reasoning_tokens_fired = 0
- error (gemini-2.5-flash-lite (CONTROL, reasoning on)): HTTP 400: API error 400: Provider returned error

## Informational (every profile): the v3 halt's view, and OpenRouter's generation stats

- llama-3.3-70b-instruct: would_breach 0 of 2 (-); generation stats 0 of 2; native_tokens_reasoning [None, None]; native_tokens_completion [None, None]; native provider(s) -
- qwen3-30b-a3b-instruct-2507: would_breach 0 of 2 (-); generation stats 0 of 2; native_tokens_reasoning [None, None]; native_tokens_completion [None, None]; native provider(s) -
- gemini-2.5-flash-lite: would_breach 0 of 0 (-); generation stats 0 of 0; native_tokens_reasoning []; native_tokens_completion []; native provider(s) -
- gpt-4.1-mini: would_breach 0 of 2 (-); generation stats 0 of 2; native_tokens_reasoning [None, None]; native_tokens_completion [None, None]; native provider(s) -
- gemini-2.5-flash-lite (CONTROL): would_breach 0 of 0 (-); generation stats 0 of 0; native_tokens_reasoning []; native_tokens_completion []; native provider(s) -

## Draft parameter check (reported, not blocking)

- llama-3.3-70b-instruct/core: would pass: False; not sent and uncovered: ['reasoning']; params_digest 89b1b62136453edc76a139d3fbd1f5eb7b3aedd67f9be1f7b728459b7fd67662; context_digest 6bf7d6b65e6baf4e5c08257ad89ca169933674815cb19b983795653437c933a8
- qwen3-30b-a3b-instruct-2507/core: would pass: False; not sent and uncovered: ['min_p', 'reasoning']; params_digest d00af1dc6de5538d49873caaa0a70d7d3bbb9041b49fd508e0e48487923517f0; context_digest 4ddad66cb1a68f9c7fa09cdd971702ff80e9b09e500fa48f31cb9b3f66755730
- gemini-2.5-flash-lite/core: would pass: False; not sent and uncovered: ['frequency_penalty', 'presence_penalty', 'top_k', 'min_p']; params_digest 144ad770913c1325977a451b7a3385ff271f06788edbb12c1390d7a1540a84a8; context_digest c2b9d055d9b85b03c28eb0b42a96fd02e7e18bd9809fba6490115f8ee07aa61b
- gpt-4.1-mini/core: would pass: False; not sent and uncovered: ['frequency_penalty', 'presence_penalty', 'top_k', 'min_p', 'reasoning']; params_digest ee781ace9d3addf4c8e09d97e74ce65d1b389de3f75e33ffc1dcc08c0b480b67; context_digest b24e0c014faa4363f4645d60537bf4246119ec6c3c8fc0d7cfb4376fb100115c

## Control parameter check (reported, not blocking)

- gemini-2.5-flash-lite/core: would pass: False; not sent and uncovered: ['frequency_penalty', 'presence_penalty', 'top_k', 'min_p']; other: ['(gemini-2.5-flash-lite/core): max_tokens is sent as 512, the standard is 8', "(gemini-2.5-flash-lite/core): reasoning is sent as {'effort': 'low'}, the standard is 'none'"]; params_digest 07fdd3b876a2a27dad96205ace1260e220fe9951c0a6d429cc34d278aecaf4b5; context_digest c2b9d055d9b85b03c28eb0b42a96fd02e7e18bd9809fba6490115f8ee07aa61b

Probe evidence: the .json.gz also keeps each call's raw `reasoning`, `reasoning_details`, reply text and `usage` block (`raw`); this table does not.
