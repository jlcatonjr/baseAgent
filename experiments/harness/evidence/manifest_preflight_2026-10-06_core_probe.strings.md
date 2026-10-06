# Manifest preflight (2026-10-06, core, probe)

Run seed 20261006; cap $0.250000 (ceiling $0.25); actual spend (usage.cost) $0.00039467; committed this run $0.00039467; ledger $0.00000000 -> $0.00039467. Reserved amounts are estimates.

| model | source | requested tag | snapshot provider_name | reported provider(s) | reported model(s) | finish reasons | reasoning_present | reasoning tokens (reported?) | usage/reply invalid | actual $ vs reserved $ |
|---|---|---|---|---|---|---|---|---|---|---|
| gemma-3-27b-it | manifest | parasail/fp8 | Parasail | Parasail | google/gemma-3-27b-it | ['stop', 'stop'] / native ['stop', 'stop'] | [False, False] | [0, 0] ([True, True]) | 0 / 0 | 0.00012019 vs 0.00046952 |
| llama-3.3-70b-instruct | manifest | akashml/fp8 | AkashML | AkashML | meta-llama/llama-3.3-70b-instruct | ['stop', 'stop'] / native ['stop', 'stop'] | [False, False] | [0, 0] ([True, True]) | 0 / 0 | 0.00027448 vs 0.00116872 |

## Model checks (reported; they do not halt the run)

- **INFO** gemma-3-27b-it `model_reported`: slug = google/gemma-3-27b-it; snapshot_model_ids = ['google/gemma-3-27b-it']; reported = ['google/gemma-3-27b-it']; equals_slug = [True, True]; slug_or_dated_slug = [True, True]
- **PASS** gemma-3-27b-it `provider_exact`: expected = Parasail; reported = ['Parasail']
- **PASS** gemma-3-27b-it `meta_fields`: reasoning_present = 2; finish_reason = 2; native_finish_reason = 2; reasoning_tokens = 2; calls_ok = 2
- **INFO** llama-3.3-70b-instruct `model_reported`: slug = meta-llama/llama-3.3-70b-instruct; snapshot_model_ids = ['meta-llama/llama-3.3-70b-instruct']; reported = ['meta-llama/llama-3.3-70b-instruct']; equals_slug = [True, True]; slug_or_dated_slug = [True, True]
- **PASS** llama-3.3-70b-instruct `provider_exact`: expected = AkashML; reported = ['AkashML']
- **PASS** llama-3.3-70b-instruct `meta_fields`: reasoning_present = 2; finish_reason = 2; native_finish_reason = 2; reasoning_tokens = 2; calls_ok = 2

## Informational (every profile): the v3 halt's view, and OpenRouter's generation stats

- gemma-3-27b-it: would_breach 0 of 2 (-); generation stats 0 of 2; native_tokens_reasoning [None, None]; native_tokens_completion [None, None]; native provider(s) -
- llama-3.3-70b-instruct: would_breach 0 of 2 (-); generation stats 0 of 2; native_tokens_reasoning [None, None]; native_tokens_completion [None, None]; native provider(s) -

Probe evidence: the .json.gz also keeps each call's raw `reasoning`, `reasoning_details`, reply text and `usage` block (`raw`); this table does not.
