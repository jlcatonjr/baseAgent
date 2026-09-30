# K2 preflight strings table (2026-09-30)

Run seed 20260930; cap $0.001941 (ceiling $0.30); actual spend (usage.cost) $0.00018144; committed $0.00068528. Reserved amounts are estimates.

| model | requested tag | snapshot provider_name | reported provider(s) | provider verdict | reported model(s) | model verdict | missing provider / model (identical calls) | system_fingerprint | reasoning tokens | usage/reply invalid | actual $ vs reserved $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gemma-3-27b-it | deepinfra/fp8 | DeepInfra | DeepInfra | match | google/gemma-3-27b-it | match | 0 / 0 (0 / 0) | - | [0, 0, 0] | 0 / 0 | 0.00018144 vs 0.00122248 |

## Preflight items

- **P1** gemma-3-27b-it: accepted_without_400 = no; served_by_snapshot_provider = yes
- error (gemma-3-27b-it): HTTP 429: API error 429: Provider returned error
- error (gemma-3-27b-it): HTTP 429: API error 429: Provider returned error
