# K2: Upfront parameter-conformance table, Experiment 1 (DRAFT, 2026-09-30)

- **Status:** DRAFT for Jim. **Not yet through the external-retrieval quality gate** (`@adversarial`,
  `@conflict-auditor`). No claim below was checked by `agentteams.research.verify`, because this project has no
  chat-completion integration wired to it. Every doc-derived value reads as "according to [S#]".
- **Standard (K1 §8, provisional):**
  - temperature 1.0;
  - `top_p` 1;
  - frequency and presence penalties 0;
  - `top_k` and `min_p` off;
  - seed rule R9 (sent where the endpoint accepts `seed`);
  - one `max_tokens`;
  - one reasoning setting;
  - fp8 for open weights.
- **Rule (Jim):** where an endpoint cannot set a parameter, the provider-fixed value must be sourced and must
  equal the standard. Otherwise the model does not conform and needs a substitute.
- **Status codes:** **sent**, meaning the pinned endpoint's `supported_parameters` include it, so it is sent at
  the standard value. **fixed = v [S#]**, meaning the provider fixes it at v, per source S#. **n/p**, meaning the
  provider's API has no such parameter. **UNVERIFIED**, meaning no primary source was found.

## 1. Pinned models

| Model @ endpoint | temperature | top_p | freq / pres penalty | top_k | min_p | seed | max_tokens | reasoning | precision | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| llama-3.1-8b @ `deepinfra/fp8` | sent | sent | sent / sent | sent (0 = off [S13]) | sent (0 = off [S13]) | sent | sent | none: no `reasoning` param on the endpoint [S19] | fp8 [S19] | **Conforms** |
| mistral-nemo @ `deepinfra/fp8` | sent | sent | sent / sent | sent (0 = off [S13]) | sent (0 = off [S13]) | sent | sent | none: no `reasoning` param [S19] | fp8 [S19] | **Conforms** |
| qwen-2.5-7b @ `phala` (only endpoint) | sent | sent | sent / sent | sent | sent | sent | sent | none | **unknown** [S19; re-checked live [S17]] | **Does not conform** (precision) |
| gpt-5-nano @ `openai/flex`, `openai` | not accepted: including it "will raise an error" [S1]; fixed value **UNVERIFIED** | as temperature: **UNVERIFIED** | not accepted [S19]; OpenAI's reference gives no default [S3]: **UNVERIFIED** | n/p [S3]; value **UNVERIFIED** | n/p [S3]; value **UNVERIFIED** | sent | sent; the cap counts reasoning + visible tokens [S3, S13] | **mandatory**, lowest `minimal`, no `none` [S2, S16] | n/a (closed) | **Does not conform** |
| claude-haiku-4.5 @ `anthropic` | **fixed = 1.0 when omitted** [S8] (send `top_p` only, see note a) | sent (1) | n/p [S8]; "effectively 0" is an inference, not a documented value | accepted; default undocumented [S8]: **UNVERIFIED** (not sent) | n/p [S8]; inference only | n/p [S8, S19]: unseeded (R9 sends a seed only where accepted) | sent | **off**: no `thinking` field means thinking off [S10] | n/a (closed) | **Conditional**: needs Jim's ruling on n/p penalties, `top_k`, `min_p` (note b) |

**Notes.**

- **a. Haiku.** Anthropic returns a 400 if both `temperature` and `top_p` are set [S9]. Anthropic documents the
  temperature default as 1.0 [S8] and states no `top_p` default. So the one conforming form for the core cells is
  to send `top_p: 1` and omit temperature, which then takes the documented 1.0. The temperature-0 extension must
  send temperature, which leaves `top_p` at an UNVERIFIED default.
- **b. Haiku's absent parameters.** The Messages API has no penalty, `min_p` or seed parameter [S8]. OpenRouter
  omits absent parameters upstream rather than injecting defaults [S13]. Treating a nonexistent penalty as 0 is
  reasonable, but no Anthropic source states it. `top_k` does exist, yet its default is undocumented.
- **c. Retirement risk (not a conformance failure).**
  - OpenAI lists `gpt-5-nano-2025-08-07` for shutdown on **Dec 11, 2026**, with `gpt-5.6-luna` as the replacement
    [S4].
  - Anthropic lists `claude-haiku-4-5-20251001` as Active, with retirement "not sooner than **October 15, 2026**"
    [S12].
  - Both dates may fall inside the experiment's run window.

## 2. Answers to the questions

1. **gpt-5-nano via OpenAI.**
   - **Sampling:** OpenAI states that requests to older GPT-5 models, gpt-5-nano included, "that include
     [temperature, top_p, logprobs] will raise an error" [S1]. I found no OpenAI statement of the value the model
     samples at, so "effectively 1.0" is **UNVERIFIED**.
   - **Penalties:** not accepted by the pinned endpoints [S19]. The current Chat Completions reference no longer
     states defaults [S3], so the fixed value is **UNVERIFIED**.
   - **Reasoning:** `minimal` is the floor. Effort supports minimal, low, medium and high [S2]. The catalog marks
     reasoning `mandatory: true` [S16], and `mandatory` means `none` is rejected [S14].
   - **Tokens:** `max_completion_tokens` is "an upper bound … including visible output tokens and reasoning
     tokens" [S3]. OpenRouter says `max_tokens` shares those semantics, and that a small cap "can be consumed
     entirely by reasoning", which returns empty content [S13].
   - **Mapping:** the pinned `openai` endpoints list `max_tokens`, not `max_completion_tokens` [S19]. OpenRouter
     does not document that it forwards `max_tokens` upstream as `max_completion_tokens`: **UNVERIFIED**.
2. **claude-haiku-4.5 via Anthropic.**
   - **temperature:** default 1.0 [S8].
   - **top_p:** no documented default [S8].
   - **Penalties:** no such parameter [S8].
   - **Seed:** none [S8], so calls are unseeded.
   - **Extended thinking:** off by default [S10].
   - **Matching gpt-5-nano's reasoning:** not possible.
     - Haiku's only thinking mode is `enabled` with `budget_tokens` ≥ 1,024 [S8]. It has no effort parameter [S11].
     - OpenRouter turns `effort: minimal` into `budget_tokens = max(0.1 × max_tokens, 1024)` [S14]. That is a
       ≥ 1,024-token budget, not OpenAI's `minimal`.
3. **One common reasoning setting and `max_tokens`?** **Not with gpt-5-nano.**
   - **Reasoning:** gpt-5-nano cannot switch reasoning off [S2, S16]. llama and mistral-nemo cannot reason at all
     [S19]. Haiku's closest "on" setting is a ≥ 1,024-token budget [S8, S14].
   - **max_tokens:** reasoning tokens share the cap [S3, S13]. At Kevin's 8-token cap, gpt-5-nano would return
     empty or truncated output; the spec's measured 169–645 billed output tokens bear this out. A larger common cap
     is numerically uniform but leaves gpt-5-nano a variable visible budget. **gpt-5-nano is the only pinned model
     that breaks the standard, on reasoning and on `max_tokens`**. Its temperature, `top_p` and penalties are also
     unsourced.
   - **Without gpt-5-nano:** every other pinned endpoint (llama, mistral-nemo, haiku, and the substitutes below)
     supports **reasoning off plus one `max_tokens`**, e.g. 8. The value is Jim and Kevin's choice. Answer
     reliability at 8 tokens is unmeasured for haiku and the substitutes; the screen measures it.

## 3. Substitution proposals (Jim decides; Kevin approves or edits)

I screened 129 catalog models with a Hugging Face id, excluding named sizes above 32B, for an fp8 status-0
endpoint carrying all six of `temperature`, `top_p`, `frequency_penalty`, `presence_penalty`, `seed` and
`max_tokens` [S16, S17]. **No model of 8B or less qualifies.**
- Gemma-3-4b and 12b, Ministral-8b and 14b, Qwen3-8b, Qwen3-VL-8b and Granite-4.2-8b have only bf16 or
  unknown-precision endpoints.
- Qwen3.5-9b's fp8 endpoints lack `seed`.

| Slot | Proposal @ endpoint | Evidence | Price $/M in/out [S17] | Open issue |
|---|---|---|---|---|
| qwen-2.5-7b (open weights, fp8) | **1. `qwen/qwen3-14b` @ `deepinfra/fp8`** | All six parameters plus `top_k` and `min_p`, status 0, fp8 [S17]; same vendor, closest size; same provider as the other two open-weights pins | 0.12 / 0.24 | Hybrid thinking is **on by default** [S18]. It must send reasoning off, and whether DeepInfra honours that is **UNVERIFIED**; the preflight must check it |
| | 2. `google/gemma-3-27b-it` @ `deepinfra/fp8` | All six plus `top_k` and `min_p`, status 0, fp8, **no reasoning mode** [S17] (same shape as llama and nemo) | 0.08 / 0.16 | 27B: larger than the slot |
| | 3. `mistralai/mistral-small-3.2-24b-instruct` @ `deepinfra/fp8` | All six plus `top_k` and `min_p`, status 0, fp8, no reasoning mode [S17] | 0.075 / 0.20 | A second Mistral model |
| gpt-5-nano (small closed) | **`openai/gpt-4o-mini` @ `openai`** | Non-reasoning; `temperature`, `top_p`, both penalties, `seed` and `max_tokens` all accepted [S17]; default snapshot `gpt-4o-mini-2024-07-18` [S7]; not on OpenAI's deprecation list [S4] | 0.15 / 0.60 | `top_k` and `min_p` are n/p [S3] (same ruling as haiku); an older generation |
| | *Rejected:* `gpt-4.1-nano` | Shutdown Oct 23, 2026 [S4]; no penalties on OpenRouter [S17] | | |
| | *Rejected:* `gpt-5.6-luna`, `gpt-6-luna` | No endpoint lists `temperature` or `top_p` [S17]. OpenAI permits them on GPT-6 Luna only at effort `none` [S5], so the OpenRouter and OpenAI docs disagree, which leaves it **UNVERIFIED** | | |
| | *Rejected:* `gpt-5-mini` | Reasoning mandatory [S16] | | |
| Frontier (only if Jim rules haiku's n/p parameters non-conforming) | **`deepseek/deepseek-v4.1-flash` @ `deepinfra/fp8`** (Kevin's candidate; open weights `deepseek-ai/DeepSeek-V4.1-Flash` [S16], fp8) | All six plus `top_k` and `min_p` [S17]; reasoning `mandatory: false` [S16] | 0.14 / 0.42 | Reasoning is on by default and `none` is not among its listed efforts [S16]. It must send reasoning disabled; that this works is **UNVERIFIED** until preflight |
| | *Rejected:* `gemini-3.8-flash` | Reasoning mandatory, lowest `low`; no penalties [S16, S17] | | |

## 4. Sources (all accessed 2026-09-30)

- **[S1]** OpenAI, "Using GPT-5.2", GPT-5.2 parameter compatibility.
  <https://developers.openai.com/api/docs/guides/latest-model/gpt-5.2>. The same statement appears in "Using GPT-5.4":
  <https://developers.openai.com/api/docs/guides/latest-model/gpt-5.4>.
- **[S2]** OpenAI, "Using GPT-5". <https://developers.openai.com/api/docs/guides/latest-model/gpt-5>.
- **[S3]** OpenAI API reference, Chat Completions create: `max_completion_tokens`, `seed`, `temperature`, `top_p`
  and penalties. <https://developers.openai.com/api/reference/resources/chat>.
- **[S4]** OpenAI, Deprecations. <https://developers.openai.com/api/docs/deprecations>.
- **[S5]** OpenAI, "Using GPT-6", Limitations and unsupported parameters.
  <https://developers.openai.com/api/docs/guides/latest-model>. Also the GPT-6 Luna model page
  <https://developers.openai.com/api/docs/models/gpt-6-luna>.
- **[S6]** OpenAI, GPT-5 nano model page (snapshot `gpt-5-nano-2025-08-07`, reasoning-token support).
  <https://developers.openai.com/api/docs/models/gpt-5-nano>.
- **[S7]** OpenAI, GPT-4o mini model page. <https://developers.openai.com/api/docs/models/gpt-4o-mini>.
- **[S8]** Anthropic, Messages API, Create a Message: `temperature`, `top_p`, `top_k`, `thinking`, `max_tokens`.
  <https://platform.claude.com/docs/en/api/messages/create>.
- **[S9]** Anthropic, Migrating to Claude Haiku 4.5. <https://platform.claude.com/docs/en/models/haiku-4-5/migration-guide>.
- **[S10]** Anthropic, Thinking overview, the per-model `thinking` table.
  <https://platform.claude.com/docs/en/build-with-claude/thinking>.
- **[S11]** Anthropic, Claude Haiku 4.5 overview. <https://platform.claude.com/docs/en/models/haiku-4-5/overview>.
- **[S12]** Anthropic, Model deprecations. <https://platform.claude.com/docs/en/about-claude/model-deprecations>.
- **[S13]** OpenRouter, API Parameters. <https://openrouter.ai/docs/api_reference/parameters>.
- **[S14]** OpenRouter, Reasoning Tokens. <https://openrouter.ai/docs/guides/best-practices/reasoning-tokens>.
- **[S15]** OpenRouter, Provider Routing (`require_parameters`, `quantizations`).
  <https://openrouter.ai/docs/guides/routing/provider-selection>.
- **[S16]** OpenRouter models catalog, public and unauthenticated (the `reasoning`, `supported_parameters` and
  `hugging_face_id` fields). <https://openrouter.ai/api/v1/models>.
- **[S17]** OpenRouter per-model endpoints, public and unauthenticated. `https://openrouter.ai/api/v1/models/<slug>/endpoints`,
  fetched live for the rows above.
- **[S18]** Qwen, Qwen3-14B model card ("enable_thinking … Default is True").
  <https://huggingface.co/Qwen/Qwen3-14B>.
- **[S19]** Frozen snapshots in `augment/backends/snapshots/*.endpoints.json`. The llama snapshot was fetched
  2026-09-29; the others 2026-09-30.

**Method.**
- The research used `python -m agentteams.research fetch` and `browser` (agentteams 1.0.0rc7 in the active
  interpreter).
- `fetch` returned empty text for platform.openai.com. The providers' published Markdown twins (`<page>.md`) and
  the public OpenRouter JSON were therefore retrieved with plain HTTPS GETs.
- No API key was used, no `.env` was read, and no paid call was made.
