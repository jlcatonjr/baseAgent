# K2: Upfront parameter-conformance table, Experiment 1 (DRAFT rev 2, 2026-09-30)

- **Status:** DRAFT for Jim, revised to the round-4 roster (K6-decisions §5, R11–R15). **Not yet through the
  external-retrieval quality gate** (`@adversarial`, `@conflict-auditor`). No claim below was checked by
  `agentteams.research.verify`, because this project has no chat-completion integration wired to it. Every
  doc-derived value reads as "according to [S#]". A source documents what a provider *says*. It does not prove
  that the served endpoint behaves that way.
- **Standard (K1 §8, provisional):**
  - temperature 1.0;
  - `top_p` 1;
  - frequency and presence penalties 0;
  - `top_k` and `min_p` off;
  - seed rule **R15**, seed = H(run seed, agent id, period, call number), sent where the endpoint accepts `seed`;
  - one `max_tokens`;
  - one reasoning setting (off);
  - fp8 for open weights.
- **Rule R11:** for every standard parameter that is **not sent**, the actual value must be **known**, either
  from a documented default or from a value the response reports. Otherwise the provider is not accepted. "The
  API has no such parameter" does not conform by inference. **R12:** Anthropic gets a policy carve-out, for the
  seed only.
- **Cell codes:**
  - **sent**: the pinned endpoint's `supported_parameters` list the parameter [S30, S19], so it is sent at the
    standard value. Its meaning at that value is cited where relevant.
  - **known = v [S#]**: not sent; the value is documented.
  - **UNVERIFIED**: not sent, and no primary source states the value, nor does the response report it. Under
    R11 this fails.
  - **carve-out**: R12.

## 1. Roster (R11–R15)

| Model @ endpoint | temperature | top_p | freq / pres penalty | top_k | min_p | seed | max_tokens | reasoning | precision | Verdict under R11 |
|---|---|---|---|---|---|---|---|---|---|---|
| `meta-llama/llama-3.1-8b-instruct` @ `deepinfra/fp8` | sent | sent | sent / sent | sent 0 = off [S26, S13] (note d) | sent 0 = disabled [S26] | sent | sent | none: the catalog has `reasoning: null` [S16] and the endpoint lists no `reasoning` param [S19] | fp8 [S19] | **Conforms** (preflight item P1) |
| `mistralai/mistral-nemo` @ `deepinfra/fp8` | sent | sent | sent / sent | sent 0 = off [S26, S13] | sent 0 = disabled [S26] | sent | sent | none [S16, S19] | fp8 [S19] | **Conforms** (P1) |
| `mistralai/mistral-small-3.2-24b-instruct` @ `deepinfra/fp8` | sent (note e) | sent | sent / sent | sent 0 = off [S26] | sent 0 = disabled [S26] | sent | sent (endpoint cap 16,384 [S30]) | none: `reasoning: null` [S16]; no `reasoning` param [S30] | fp8, status 0 [S30] | **Conforms** (P1) |
| `qwen/qwen3-14b` @ `deepinfra/fp8` | sent | sent | sent / sent | sent 0 = off [S26] (note f) | sent 0 = disabled [S26] | sent | sent (cap 16,384 [S30]) | **must send off**; thinking is on by default [S18]; mechanism documented, but its effect on this model is **UNVERIFIED** (note g) | fp8, status 0 [S30, S28] | **Conditional: research caveat (R14)**. Sampling conforms; reasoning-off waits on P2 |
| `openai/gpt-4o-mini` @ `openai` | sent | sent | sent / sent | not accepted ("Not available for OpenAI models" [S24]); value **UNVERIFIED** | not accepted [S30]; value **UNVERIFIED** | sent | sent (`max_tokens` [S30]) | none: `reasoning: null` [S16] | n/a (closed) | **Does not conform as written**: `top_k` and `min_p` are unknown (note h) |
| `anthropic/claude-haiku-4.5` @ `anthropic` | **known = 1.0 when omitted** [S8]; omitted (note a) | sent (1) | not accepted [S19]; value **UNVERIFIED** in the Messages API (note b) | accepted but not sent; default **UNVERIFIED** first-party (note c) | no such param [S8]; value **UNVERIFIED** | **carve-out (R12)**: no seed param [S8, S19] | sent | off: no `thinking` field means off [S10] | n/a (closed) | **Does not conform as written**: `top_k`, penalties and `min_p` are unknown. The seed is carved out |
| `typesafe/jev-1.13` @ `typesafe` | — | — | — | — | — | — | — | — | unknown [S19] | **Outside the standard: its own declared condition.** The endpoint lists **no** supported parameters (`supported_parameters: []` [S19]), so it takes no sampling settings and none is sent. It is a structured-decision model, not a chat sampler [S19]. R11 does not apply. Its condition is recorded as declared, not as conforming |

**Notes.**

- **a. Haiku, temperature and `top_p`.**
  - Setting both returns a 400 on Haiku 4.5 [S9], and Bedrock carries the same warning [S20]. This still holds
    in the current migration guide [S9].
  - The first-party reference documents temperature "Defaults to `1.0`" [S8] and gives **no** `top_p`
    default [S8]. Bedrock documents `top_p` default **0.999** and temperature default 1 [S20]. Bedrock's
    table applies to Bedrock's endpoint; transferring it to the first-party endpoint would be an inference.
  - So the core cells send `top_p: 1` and omit temperature, which takes the documented 1.0. The temperature-0
    extension must send temperature, and then `top_p` is unknown first-party. On Bedrock it would be 0.999,
    not 1.
  - All three sampling parameters are marked **Deprecated** in the current reference. "Models released after
    Claude Opus 4.6" reject `top_k` and any temperature other than 1.0, and accept only `top_p` ≥ 0.99 [S8].
    Haiku 4.5 (snapshot `claude-haiku-4-5-20251001` [S12]) is not named as affected, so this is a risk to
    watch, not a finding against it.
- **b. Haiku penalties.**
  - The Messages API has no penalty parameter [S8], and the Anthropic response object reports no sampling
    value [S8].
  - Anthropic's **OpenAI-compatibility layer** documents `frequency_penalty` and `presence_penalty` as
    **"Ignored"** [S21]. That describes a different surface (`/v1/chat/completions` compat), which Anthropic
    calls "not … production-ready" [S21]. Whether OpenRouter's `anthropic` endpoint uses it is undocumented.
    [S21] is suggestive, not a documented Messages-API value, so the cell stays **UNVERIFIED**.
- **c. Haiku `top_k`.**
  - The first-party reference says only "Only sample from the top K options … Recommended for advanced use
    cases only", `minimum: 0`, with **no default** [S8].
  - Bedrock documents `top_k` as **"Disabled by default"** (range 0–500) [S20].
  - The Vertex "Use Claude" page describes `TOP_K` but states **no default** [S22].
  - So `top_k` is known only on the Bedrock endpoint. Sending `top_k: 0` first-party is not a fix, because
    Anthropic does not document 0 as "off".
  - Option for Jim, not a finding: pin haiku to an `amazon-bedrock/*` endpoint (listed in [S19]). That makes
    `top_k` known [S20], but it does not resolve the penalties or `min_p`.
- **d. `top_k` 0 on OpenRouter.**
  - OpenRouter's Parameters page gives `top_k` "Default: 0 … By default this setting is disabled" [S13].
  - Its API-overview types give the `top_k` range as `[1, Infinity)` [S24], so the two OpenRouter sources
    disagree on whether 0 is valid.
  - DeepInfra documents "0 means off, default: 0" [S26].
  - OpenRouter omits absent parameters upstream rather than injecting defaults [S13]. So if OpenRouter drops or
    rejects `top_k: 0`, the value falls to DeepInfra's documented default of 0, or the call returns a 400. Only
    the preflight can show which.
- **e. mistral-small's catalog default.** The catalog sets `default_parameters.temperature: 0.3` [S16] (so does
  mistral-nemo). Temperature is sent, so this does not bind. It shows why temperature must always be sent.
- **f. Qwen3's shipped sampling defaults.** The HF `generation_config.json` sets temperature 0.6, `top_p` 0.95
  and `top_k` 20 [S29], and the card recommends TopK 20 [S18]. All are overridden by sent values. If `top_k: 0`
  were dropped on the way (note d), DeepInfra's API default of 0 [S26] should apply. Whether DeepInfra applies
  its API default or the model's `generation_config` is not documented model-by-model: **UNVERIFIED**.
- **g. Qwen3 reasoning off.**
  - **OpenRouter:** `reasoning: {"effort": "none"}` "Disables reasoning entirely" [S14]. The pinned endpoint
    lists `reasoning` and `include_reasoning` [S30]. The catalog marks reasoning `mandatory: false` [S16] with
    no `supported_efforts`, which by [S14] means "the model does not expose effort selection". So
    `{"enabled": false}` is the better-matched form, which DeepInfra treats as equal to `effort: "none"` [S27].
  - **DeepInfra:** `reasoning_effort: "none"` or `reasoning: {enabled: false}` "disables reasoning entirely if
    the model supports" [S26, S27]. Qwen3-14B is **not** in its example list [S27].
  - **Model:** `enable_thinking=False` is the hard switch. `/no_think` is a soft switch that still emits an
    empty `<think></think>` block [S18]. DeepInfra accepts `chat_template_kwargs` [S26], but the OpenRouter
    endpoint does not list it [S30].
  - **Result:** that DeepInfra maps `enabled: false` to `enable_thinking=False` for this model is
    **UNVERIFIED**. Only the preflight (P2) can settle it.
- **h. gpt-4o-mini `top_k` and `min_p`.**
  - The Chat Completions reference has neither parameter. It describes `top_p` as "nucleus sampling", but it
    documents no top-k or min-p stage, nor the absence of one [S3].
  - The fetched Responses reference has neither parameter either [S23]. The Response object echoes only
    `temperature` and `top_p` [S23].
  - OpenRouter's chat response carries no sampling values (only `system_fingerprint` when the provider
    supports it) [S24]. Its generation-metadata endpoint reports none either [S25].
  - So neither value is documented or reported, and under R11 **the provider is not accepted** unless Jim
    rules. The Responses echo does not help: it covers `temperature` and `top_p`, which are sent anyway.
    OpenRouter does not document relaying the upstream echo.
- **i. Retirement risk (not a conformance failure).** Anthropic lists `claude-haiku-4-5-20251001` as Active,
  with retirement "not sooner than **October 15, 2026**" [S12]. gpt-4o-mini was not on OpenAI's deprecation
  list when read earlier today [S4]; it was not re-read for this revision.

## 2. Answers to the follow-up questions

1. **claude-haiku-4.5 via Anthropic.**
   - **`top_k` when omitted:** undocumented first-party [S8]. Bedrock says "Disabled by default" [S20]; Vertex
     is silent [S22]. The Bedrock value applies to Bedrock only. **UNVERIFIED** for `anthropic`.
   - **Penalties:** no documented Messages-API value. The compat layer says "Ignored" [S21] (note b).
     **UNVERIFIED**.
   - **`min_p`:** no such parameter and no documented value [S8]. **UNVERIFIED**.
   - **Response:** reports no sampling value [S8].
   - **temperature plus `top_p`:** still a 400 on Haiku 4.5 [S9, S20].
   - **`top_p` when omitted:** first-party undocumented [S8]; Bedrock 0.999 [S20]. The core cells send `top_p`
     1 and rely on temperature's documented 1.0 [S8]: sound.
2. **gpt-4o-mini via OpenAI.**
   - **`top_k` and `min_p`:** absent from the API [S3, S23, S24]. No OpenAI document fixes the sampling
     procedure's top-k or min-p stage. **UNVERIFIED**.
   - **Response echo:** the Responses API echoes `temperature` and `top_p` [S23]; Chat Completions does not
     [S3]. OpenRouter's chat response carries neither [S24].
3. **qwen3-14b @ deepinfra/fp8.** Send `reasoning: {"enabled": false}`. DeepInfra documents the mechanism
   generically [S27], not for this model. **UNVERIFIED** until P2.
4. **mistral-small-3.2-24b @ deepinfra/fp8.** The full set is listed, including `top_k`, `min_p` and `seed`.
   The endpoint is fp8, status 0, with no reasoning param [S30], and the catalog has `reasoning: null` [S16].
   **Confirmed from the snapshot.**
5. **`top_k` 0 and `min_p` 0 are off on DeepInfra:** "0 means off" and "Set to 0 to disable this" [S26].
   OpenRouter says `top_k` "Default: 0 … disabled" [S13], but its API overview states a range of `[1, ∞)`
   [S24] (note d). OpenRouter's `min_p` default is 0.0 [S13]. DeepInfra's `repetition_penalty` (outside the
   standard) defaults to 1, i.e. neutral [S26].

## 3. What only the K2 live preflight can settle

- **P1.** OpenRouter accepts `top_k: 0` and `min_p: 0` on all four `deepinfra/fp8` pins without a 400, and the
  response names DeepInfra as the provider (note d).
- **P2.** qwen3-14b with `reasoning: {"enabled": false}` returns no reasoning text, no `<think>` block and zero
  reasoning tokens in `usage`.
- **P3.** Haiku accepts `top_p: 1` without temperature, with no 400 and no thinking output.
- **P4.** gpt-4o-mini accepts the full sent set, including `seed` and `max_tokens`, and reports
  `system_fingerprint`.
- **Not settleable by preflight:** the R11 unknowns in §1 (haiku's `top_k`, penalties and `min_p`; gpt-4o-mini's
  `top_k` and `min_p`). No response field reports them [S8, S23, S24, S25]. They need a documented value or a
  ruling by Jim.
- **Possible avenue:** OpenRouter's Logs page lists "Upstream Requests" [S31]. Whether it shows the forwarded
  request body, and so whether a parameter was dropped, is **UNVERIFIED**, and it needs an account.

## 4. Dropped (R13, R4/R14)

| Model @ endpoint | Why dropped | Evidence |
|---|---|---|
| `openai/gpt-5-nano` @ `openai/flex`, `openai` | Fails R1. Including temperature or `top_p` "will raise an error" [S1]; reasoning is mandatory, with `minimal` as the floor and no `none` [S2, S16]; the fixed sampling values are unsourced; reasoning tokens share the `max_tokens` cap [S3, S13]. Replaced by gpt-4o-mini (R13). The R5 two-tag list is withdrawn. Retirement Dec 11, 2026 [S4] | [S1–S4, S6, S13, S16, S19] |
| `qwen/qwen-2.5-7b-instruct` @ `phala` | Fails R2: its only endpoint states no quantization [S19]. Replaced by qwen3-14b (R14) | [S17, S19] |

## 5. Sources (all accessed 2026-09-30)

- **[S1]** OpenAI, "Using GPT-5.2", GPT-5.2 parameter compatibility.
  <https://developers.openai.com/api/docs/guides/latest-model/gpt-5.2>.
- **[S2]** OpenAI, "Using GPT-5". <https://developers.openai.com/api/docs/guides/latest-model/gpt-5>.
- **[S3]** OpenAI API reference, Chat Completions create (parameters and the ChatCompletion object).
  <https://developers.openai.com/api/reference/resources/chat>.
- **[S4]** OpenAI, Deprecations. <https://developers.openai.com/api/docs/deprecations>.
- **[S6]** OpenAI, GPT-5 nano model page. <https://developers.openai.com/api/docs/models/gpt-5-nano>.
- **[S7]** OpenAI, GPT-4o mini model page (default snapshot `gpt-4o-mini-2024-07-18`; Chat Completions and
  Responses supported). <https://developers.openai.com/api/docs/models/gpt-4o-mini>.
- **[S8]** Anthropic, Messages API, Create a Message: `temperature` ("Defaults to `1.0`"), `top_p`, `top_k`
  (no defaults; all marked Deprecated for post-Opus-4.6 models), and the returned Message object.
  <https://platform.claude.com/docs/en/api/messages/create>.
- **[S9]** Anthropic, Migrating to Claude Haiku 4.5 ("Setting both returns a 400 error on Claude Haiku 4.5").
  <https://platform.claude.com/docs/en/models/haiku-4-5/migration-guide>.
- **[S10]** Anthropic, Thinking overview. <https://platform.claude.com/docs/en/build-with-claude/thinking>.
- **[S12]** Anthropic, Model deprecations. <https://platform.claude.com/docs/en/about-claude/model-deprecations>.
- **[S13]** OpenRouter, API Parameters. It covers absent parameters ("omits it upstream … the provider applies
  its own default"), `top_k` ("Default: 0 … disabled"), `min_p` (Default 0.0) and `repetition_penalty`
  (Default 1.0). <https://openrouter.ai/docs/api_reference/parameters>.
- **[S14]** OpenRouter, Reasoning Tokens (`effort: "none"`, per-model `reasoning` object semantics).
  <https://openrouter.ai/docs/guides/best-practices/reasoning-tokens>.
- **[S16]** OpenRouter models catalog, public and unauthenticated (`reasoning`, `default_parameters`,
  `supported_parameters`). <https://openrouter.ai/api/v1/models>.
- **[S17]** OpenRouter per-model endpoints, public and unauthenticated.
  `https://openrouter.ai/api/v1/models/<slug>/endpoints`.
- **[S18]** Qwen, Qwen3-14B model card (`enable_thinking` "Default is True"; hard and soft switches).
  <https://huggingface.co/Qwen/Qwen3-14B>.
- **[S19]** Frozen snapshots in `augment/backends/snapshots/*.endpoints.json`. llama and Jev were fetched
  2026-09-29; mistral-nemo and haiku 2026-09-30.
- **[S20]** AWS, Amazon Bedrock User Guide, "Anthropic Claude Messages API", request parameters. It gives
  temperature default 1, `top_p` default 0.999, `top_k` "Disabled by default", and warns that Haiku 4.5 takes
  temperature or `top_p`, not both.
  <https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-anthropic-claude-messages-request-response.html>.
- **[S21]** Anthropic, OpenAI SDK compatibility (`frequency_penalty`, `presence_penalty` and `seed`:
  "Ignored"). <https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk>.
- **[S22]** Google Cloud, Vertex AI, "Use Claude" (`TOP_K` described, no default).
  <https://cloud.google.com/vertex-ai/generative-ai/docs/partner-models/claude/use-claude>.
- **[S23]** OpenAI API reference, Responses (the Response object includes `temperature` and `top_p`; no `top_k`
  or `min_p` appears in the first 2 M characters fetched). <https://developers.openai.com/api/reference/resources/responses>.
- **[S24]** OpenRouter, API Reference overview (request types: `top_k` "Range: [1, Infinity) Not available for
  OpenAI models"; response fields). <https://openrouter.ai/docs/api_reference/overview>.
- **[S25]** OpenRouter, "Get request & usage metadata for a generation" (no sampling fields).
  <https://openrouter.ai/docs/api/api-reference/generations/get-request-&-usage-metadata-for-a-generation>.
- **[S26]** DeepInfra, OpenAI Chat Completions API reference. `top_k` "0 means off, default: 0"; `min_p` "Set
  to 0 to disable this, default: 0"; `repetition_penalty` default 1; `reasoning_effort` "Setting to none
  disables reasoning entirely if the model supports"; `chat_template_kwargs`.
  <https://docs.deepinfra.com/api-reference/chat-completions/openai-chat-completions>.
- **[S27]** DeepInfra, Reasoning Models ("`reasoning_effort: "none"` is equivalent to
  `reasoning: { enabled: false }`"). <https://docs.deepinfra.com/chat/reasoning>.
- **[S28]** DeepInfra, Qwen3-14B model API page (fp8, 40,960 context). <https://deepinfra.com/Qwen/Qwen3-14B/api>.
- **[S29]** Qwen, Qwen3-14B `generation_config.json`.
  <https://huggingface.co/Qwen/Qwen3-14B/raw/main/generation_config.json>.
- **[S30]** New frozen snapshots, fetched 2026-09-30T14:08:28Z:
  `augment/backends/snapshots/openai__gpt-4o-mini.endpoints.json`,
  `mistralai__mistral-small-3.2-24b-instruct.endpoints.json` and `qwen__qwen3-14b.endpoints.json`.
- **[S31]** OpenRouter, Logs ("Upstream Requests: individual routing attempts to upstream providers").
  <https://openrouter.ai/docs/guides/features/logs>.

**Method.**
- `python -m agentteams.research fetch` (agentteams 1.0.0rc7, active interpreter) was used with raised
  `--max-chars` and `--max-bytes`.
- Where `fetch` returned empty text (the Anthropic compat page, Vertex, DeepInfra docs), plain HTTPS GETs of the
  public pages or their `.md` twins were used.
- `python -m agentteams.research search` was challenged by the search backend for the Anthropic and Vertex
  queries. Its forum hits were not used (not primary).
- No API key was used, no `.env` was read, and no paid call was made.
- [S5], [S11] and [S15] from rev 1 are no longer cited and were removed.
