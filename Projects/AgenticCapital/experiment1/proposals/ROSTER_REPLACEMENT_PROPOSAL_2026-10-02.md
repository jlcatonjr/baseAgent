# Experiment 1: a proposal to replace the four models the screens excluded

*2 October 2026. From Kevin Vallier, written with his Claude, for James Caton (harness) and John Schuler. For Jim's
review; nothing here changes the registered design until Jim and Kevin agree it and the spec records it.*

## 1. In short

The official reliability screens ran on 2 October at the harness's final tag. Under the registered rule (at most 6
unusable replies in 240, and a model that fails at temperature 1 is excluded), three of the seven models go on:
gpt-4o-mini, gemma-3-27b and Jev. Four are excluded: llama-3.1-8b, mistral-nemo, mistral-small-3.2-24b and
claude-haiku-4.5. That leaves gemma as the only open model, and no inexpensive frontier model.

At Kevin's request we then put 14 candidate models through the same 240 prompts, outside the harness and not as study
calls. Six passed at both temperatures. We propose three of them as replacements, two as reserves, and no change to the
prompts, the reply parser, the pass rule or any other part of the design.

## 2. The official screens (2 October, 16:41 to 17:46 EDT)

Simulation at `bbb598e`, harness `harness-a12-v2` (`c748d41`), analysis frozen at `c3a7c675`. Unusable replies out
of 240; the cutoff is 6.

| Model | Temperature 1 | Temperature 0 | Under the registered rule |
|---|---|---|---|
| gpt-4o-mini | 1 | 1 | enters |
| gemma-3-27b | 1 | 1 | enters |
| jev-1.13 (screened once) | 0 | | enters |
| llama-3.1-8b | 15 | 1 | excluded |
| mistral-nemo | 19 | 6 | excluded |
| mistral-small-3.2-24b | 114 | 154 | excluded |
| claude-haiku-4.5 | 216 | 217 | excluded |

The result files are in `results/screens_20261002/official/`. The call records stay in the production directory with
the rest of the production data.

**Why the four failed.**

- **Haiku and mistral-small** open almost every reply with reasoning ("I need to think strategically about this",
  "To maximize your earnings, you should"), despite "Reply with ONLY the number of your choice". The 8-token limit
  ends the reply before any number appears.
- **Llama-3.1-8b and mistral-nemo** mostly answer correctly. At temperature 1 they sometimes add a sentence after
  the number, answer with prose, or give a number outside the list, sometimes the price itself ("110") rather than
  the option number. At temperature 0 both pass.

**Gemma's provider.** DeepInfra's fp8 endpoint for gemma-3-27b failed about one call in four during the screen. The
screen stops when one prompt fails three times running, and a restart asks only the prompts without a reply, so both
screens were resumed until they finished. Infrastructure failures are never counted against the model. The same
provider instability would slow gemma's pilot and confirmatory runs.

**Cost.** $0.86 for everything on 2 October: the official screens, two diagnostic calls to gemma outside the screens
(to check whether one prompt was at fault; both returned an answer), and the exploratory screens below.

## 3. The exploratory screens (2 October, 17:26 to 17:40 EDT)

Not study calls. The script (`results/screens_20261002/exploratory/explore_screen.py`) uses the registered panel
(`sim/screen.py`, seed 20261002), the simulation's own reply classifier, and the same pass rule. It sends each request
directly to OpenRouter with the uniform standard as far as the pinned endpoint offers it: temperature 1, then 0;
`top_p` 1; penalties 0, `top_k` 0 and `min_p` 0 where offered; at most 8 output tokens; reasoning off; the provider
pinned with fallbacks off. A model stopped as soon as it had 7 unusable replies. Every reply is in
`results/screens_20261002/exploratory/replies/`.

| Model | Endpoint | Temperature 1 | Temperature 0 |
|---|---|---|---|
| gpt-4.1-nano | openai | 0 | 0 |
| gpt-4.1-mini | openai | 1 | 1 |
| gemini-2.5-flash-lite (reasoning off; 0 reasoning tokens) | google-ai-studio | 1 | 0 |
| llama-3.3-70b-instruct | deepinfra/turbo (fp8) | 1 | 1 |
| gemma-3-12b-it | deepinfra/bf16 | 0 | 2 |
| qwen3-30b-a3b-instruct-2507 | nebius/fp8 | 5 | 4 |
| ministral-8b-2512 | mistral | failed (7 by reply 227) | |
| ministral-14b-2512 | mistral | failed (7 by reply 164) | |
| mistral-medium-3.1 | mistral | failed (7 by reply 92) | |
| nova-lite-v1 | amazon-bedrock | failed (7 by reply 67) | |
| nova-pro-v1 | amazon-bedrock | failed (7 by reply 30) | |
| mistral-small-24b-instruct-2501 | deepinfra/fp8 | failed (7 by reply 20) | |
| llama-4-scout | deepinfra/fp8 | failed (7 by reply 11) | |
| phi-4 | deepinfra/bf16 | failed (7 of the first 7) | |

The failures are mostly the same reasoning-first habit. The few misses among the passing models are mostly a price
given instead of the option number. The first gpt-4.1 attempt sent penalties that its endpoint does not offer and got
only refusals (no replies); it was rerun without them.

## 4. The proposal

**Keep** gpt-4o-mini, gemma-3-27b and Jev.

**Add three models**, so that every category of Part A is filled again:

| Model | Role in the roster | Pinned endpoint | Price per million tokens (in, out) | Standard settings the endpoint does not offer |
|---|---|---|---|---|
| llama-3.3-70b-instruct | open weights, larger | deepinfra/turbo (fp8) | $0.10, $0.32 | none |
| qwen3-30b-a3b-instruct-2507 | open weights, small (3B active) | nebius/fp8 | $0.10, $0.30 | `min_p` |
| gemini-2.5-flash-lite | inexpensive frontier, replacing haiku | google-ai-studio | $0.10, $0.40 | `top_k`, `min_p`, both penalties; reasoning must be switched off |

**Reserves**, only if one of the three fails its official screen: gpt-4.1-mini (openai; $0.40, $1.60; no `top_k`,
`min_p` or penalties) and gemma-3-12b-it (deepinfra/bf16; $0.05, $0.15; every standard setting, at bf16 rather than
fp8).

**Why these three.** Each passed both temperatures with room to spare except qwen, which passed with 5 and 4 and is
the riskiest. With the three kept models they span OpenAI, Google (open and closed), Meta, Alibaba and the decisions-only model, and they are cheap:
by the allocation rule of Part C, each should come to roughly $200, against haiku's $1,550, so the roster's total
allocation falls from $2,300 to roughly $1,100. The builder computes the exact figures from the frozen snapshots.

## 5. What we would ask of the harness

For each added model (and the reserves, if Jim prefers to prepare them now):

1. A frozen endpoint snapshot for the pinned endpoint.
2. Uniformity manifest entries for the core and temperature-zero conditions, with each setting the endpoint does not
   offer recorded as a policy exception with its source, as for gpt-4o-mini and haiku.
3. Reasoning off for gemini-2.5-flash-lite, sealed in its profile and checked in conformance (reported reasoning
   tokens must be 0). Our exploratory run sent `reasoning: {"enabled": false}`; the sealed backend may need its own
   way of saying it.
4. Expected-service names for the new providers (Nebius, Google AI Studio) wherever the configuration needs them.
5. The conformance preflight with a few live calls per model, as on 30 September.
6. A new tag.

## 6. What follows on our side

1. **The switch-over to the new tag.**
   - Configuration v13 with the new roster.
   - The control runs rerun.
   - The analysis frozen again.
   - The final comparator block regenerated.
2. **Official screens for every model.** The models that passed today are rescreened too, because the simulation's
   identity changes with the tag.
3. **Spec v3.2.**
   - The roster and allocations (A5, C3, C4).
   - The excluded models with their counts (A8).
   - The exploratory screens disclosed as what they were (A0).
4. **John's approval, then the pilot.**

## 7. Questions for Jim

1. Do you agree with the three replacements, or would you prefer the reserves or other models?
2. Is deepinfra/turbo acceptable as the pinned fp8 endpoint for llama-3.3-70b? Cloudflare's fp8 endpoint also offers
   every standard setting.
3. Gemma-3-27b's provider failed about a quarter of calls today. Keep it and live with the resumes, or replace it too
   (gemma-3-12b passed cleanly at a different endpoint)?
