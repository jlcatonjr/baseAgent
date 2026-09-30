# K2: Upfront parameter-conformance table, Experiment 1 (DRAFT rev 3, 2026-09-30)

- **Status:** DRAFT for Jim, revised to the round-4 decisions and the live preflight (K6-decisions §5, R11–R20).
  **Not yet through the external-retrieval quality gate** (`@adversarial`, `@conflict-auditor`). No claim below
  was checked by `agentteams.research.verify`, because this project has no chat-completion integration wired to
  it. Every doc-derived value reads as "according to [S#]". A source documents what a provider *says*. It does
  not prove that the served endpoint behaves that way. Rev 3 adds no external source; its new facts come from the
  preflight evidence on disk ([E1]; the haiku t0 check [E2], added after K10) and the manifest (`experiments/harness/llm_uniformity.json`).
- **Standard (K1 §8, provisional; manifest `standard.conditions`):**
  - temperature 1.0 in condition `core`, 0.0 in condition `t0`;
  - `top_p` 1;
  - frequency and presence penalties 0;
  - `top_k` 0 and `min_p` 0 (off);
  - seed rule **R15**, seed = H(run seed, agent id, period, call number), sent where the endpoint accepts `seed`;
  - one `max_tokens` (8 in the manifest);
  - one reasoning setting (`none`);
  - fp8 for open weights.
- **Rule R11:** for every standard parameter that is **not sent**, the actual value must be **known**, either
  from a documented default or from a value the response reports. Otherwise the provider is not accepted. "The
  API has no such parameter" does not conform by inference.
- **Policy exceptions: three groups** (Jim, 2026-09-30; not deviations). The variants' `policy_exceptions`
  record five entries, and the manifest's operator-approved `allowed_exceptions` block (moved there from code in
  `1992027`; an independent sha256 pin in a code-reviewed file is in progress) holds seven rules. Both express
  these three groups:
  - **R12, narrowed by R17:** Claude `seed` and `min_p` (the two values documented nowhere). Used on the roster
    for haiku @ `amazon-bedrock/global`. **Scope:** the `allowed_exceptions` rules admit this pair for any
    `anthropic/` slug with `provider_name` "Amazon Bedrock" **or "Anthropic"** (first-party), because R12 ("We
    need to be able to use Anthropic") applies to Anthropic models generally. The first-party endpoint is still
    not usable today: it would fail R11 on `top_k` (no documented default, note c);
  - **R18:** gpt-4o-mini @ `openai`, `top_k` and `min_p` (no OpenAI-hosted model accepts either);
  - **R20:** haiku @ `amazon-bedrock/global`, condition `t0` only, `top_p` at Bedrock's documented 0.999 [S20].
- **Cell codes:**
  - **sent**: the pinned endpoint's `supported_parameters` list the parameter [S30, S19], so it is sent at the
    standard value. Its meaning at that value is cited where relevant.
  - **known = v [S#]**: not sent; the value is documented (or counted as documented by Jim's ruling, where
    stated).
  - **exception (R#)**: not sent and not known; covered by a policy exception.
  - **UNVERIFIED**: not sent, no primary source states the value, and the response does not report it. Under
    R11 this fails.

## 1. Roster (R11–R20)

| Model @ endpoint | temperature | top_p | freq / pres penalty | top_k | min_p | seed | max_tokens | reasoning | precision | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| `meta-llama/llama-3.1-8b-instruct` @ `deepinfra/fp8` | sent | sent | sent / sent | sent 0 = off [S26, S13] (note d) | sent 0 = disabled [S26] | sent | sent | none: the catalog has `reasoning: null` [S16] and the endpoint lists no `reasoning` param [S19] | fp8 [S19] | **Conforms**; P1 passed [E1] |
| `mistralai/mistral-nemo` @ `deepinfra/fp8` | sent | sent | sent / sent | sent 0 = off [S26, S13] | sent 0 = disabled [S26] | sent | sent | none [S16, S19] | fp8 [S19] | **Conforms**; P1 passed [E1] |
| `mistralai/mistral-small-3.2-24b-instruct` @ `deepinfra/fp8` | sent (note e) | sent | sent / sent | sent 0 = off [S26] | sent 0 = disabled [S26] | sent | sent (endpoint cap 16,384 [S30]) | none: `reasoning: null` [S16]; no `reasoning` param [S30] | fp8, status 0 [S30] | **Conforms**; P1 passed [E1] |
| `openai/gpt-4o-mini` @ `openai` | sent | sent | sent / sent | not accepted ("Not available for OpenAI models" [S24]); **exception (R18)** | not accepted [S30]; **exception (R18)** | sent | sent (`max_tokens` [S30]) | none: `reasoning: null` [S16] | n/a (closed) | **Conforms with exception (R18)**: `top_k` and `min_p` carved out (note h); P4 passed [E1] |
| `anthropic/claude-haiku-4.5` @ `amazon-bedrock/global` | `core`: **known = 1 when omitted** [S20] (note a); `t0`: sent 0 (R20) | `core`: sent (1); `t0`: not sent, **known = 0.999** [S20], **exception (R20, t0 only)** | not accepted [S19]; **known = 0**: "Ignored" [S21], counted as documented 0 by Jim's ruling (R17; note b) | not sent; **known = disabled by default** [S20] (R17; note c) | no such param [S8]; **exception (R17)** | no seed param [S8, S19]; **exception (R12/R17)** | sent | off: no `thinking` field means off [S10]; P3 saw no thinking output [E1] | n/a (closed) | **Conforms with exceptions**: R17 (`seed`, `min_p`); R20 (`top_p` in `t0`). `core` passed P3 [E1]; `t0` passed P5 [E2] (§3) |
| `typesafe/jev-1.13` @ `typesafe` | — | — | — | — | — | — | — | — | unknown [S19] | **Outside the standard: its own declared condition.** The endpoint lists **no** supported parameters (`supported_parameters: []` [S19]), so it takes no sampling settings and none is sent. It is a structured-decision model, not a chat sampler [S19]. R11 does not apply. Its condition is recorded as declared, not as conforming, and it is not in the manifest. The preflight call reported both provider and model [E1] |

**Notes.**

- **a. Haiku, temperature and `top_p` (pinned to `amazon-bedrock/global`, R17).**
  - Setting both returns a 400 on Haiku 4.5 [S9], and Bedrock carries the same warning [S20]. This still holds
    in the current migration guide [S9].
  - Bedrock documents `top_p` default **0.999** and temperature default 1 [S20]. The first-party reference
    documents temperature "Defaults to `1.0`" [S8] and gives **no** `top_p` default [S8].
  - So the `core` cells send `top_p: 1` and omit temperature, which takes Bedrock's documented 1 [S20]. P3
    confirmed that Bedrock accepts `top_p` alone; the temperature itself is not observable in the response and
    rests on [S20].
  - The `t0` variant must send temperature 0, so it sends it alone and `top_p` takes Bedrock's documented
    0.999 [S20], not 1. Jim carved this out for `t0` and Anthropic models on Bedrock only (R20).
  - All three sampling parameters are marked **Deprecated** in the current first-party reference. "Models
    released after Claude Opus 4.6" reject `top_k` and any temperature other than 1.0, and accept only `top_p`
    ≥ 0.99 [S8]. Haiku 4.5 (snapshot `claude-haiku-4-5-20251001` [S12]) is not named as affected, so this is a
    risk to watch, not a finding against it.
- **b. Haiku penalties.**
  - The Messages API has no penalty parameter [S8], and the Anthropic response object reports no sampling
    value [S8].
  - Anthropic's **OpenAI-compatibility layer** documents `frequency_penalty` and `presence_penalty` as
    **"Ignored"** [S21]. That page describes a different surface (`/v1/chat/completions` compat), which
    Anthropic calls "not … production-ready" [S21].
  - **Ruling (R17):** the penalties count as documented 0 on the strength of [S21]. The manifest records the
    caveat that [S21] documents the compatibility surface, not the Messages API.
- **c. Haiku `top_k`.**
  - Bedrock documents `top_k` as **"Disabled by default"** (range 0–500) [S20]. Pinning haiku to
    `amazon-bedrock/global` (R17) makes this value the applicable one.
  - The first-party reference says only "Only sample from the top K options … Recommended for advanced use
    cases only", `minimum: 0`, with **no default** [S8]. The Vertex "Use Claude" page states **no default**
    [S22]. OpenRouter's API overview gives `top_k` the range `[1, Infinity)` [S24].
  - So `top_k` is **omitted**, and Bedrock's documented default (disabled) applies. Sending `top_k: 0` is not
    used, because no source documents 0 as "off" for Claude.
- **d. `top_k` 0 on OpenRouter.**
  - OpenRouter's Parameters page gives `top_k` "Default: 0 … By default this setting is disabled" [S13].
  - Its API-overview types give the `top_k` range as `[1, Infinity)` [S24], so the two OpenRouter sources
    disagree on whether 0 is valid.
  - DeepInfra documents "0 means off, default: 0" [S26].
  - **P1 settled it for the DeepInfra pins:** `top_k: 0` and `min_p: 0` were accepted without a 400, and every
    call was served by DeepInfra [E1].
- **e. mistral-small's catalog default.** The catalog sets `default_parameters.temperature: 0.3` [S16] (so does
  mistral-nemo). Temperature is sent, so this does not bind. It shows why temperature must always be sent.
- **f. (qwen3-14b, removed R19) Qwen3's shipped sampling defaults.** The HF `generation_config.json` sets
  temperature 0.6, `top_p` 0.95 and `top_k` 20 [S29], and the card recommends TopK 20 [S18]. Background to §4.
- **g. (qwen3-14b, removed R19) Qwen3 reasoning off.**
  - **OpenRouter:** `reasoning: {"effort": "none"}` "Disables reasoning entirely" [S14]. The endpoint lists
    `reasoning` and `include_reasoning` [S30]. The catalog marks reasoning `mandatory: false` [S16] with no
    `supported_efforts`, so `{"enabled": false}` was the better-matched form, which DeepInfra treats as equal to
    `effort: "none"` [S27].
  - **DeepInfra:** `reasoning_effort: "none"` or `reasoning: {enabled: false}` "disables reasoning entirely if
    the model supports" [S26, S27]. Qwen3-14B is **not** in its example list [S27].
  - **Model:** `enable_thinking=False` is the hard switch; `/no_think` is a soft switch [S18].
  - **Result (P2):** DeepInfra did not honour `{"enabled": false}`: 8–9 reasoning tokens on every call [E1].
    It fails R1 and was removed (R19).
- **h. gpt-4o-mini `top_k` and `min_p`.**
  - The Chat Completions reference has neither parameter. It describes `top_p` as "nucleus sampling", but it
    documents no top-k or min-p stage, nor the absence of one [S3].
  - The fetched Responses reference has neither parameter either [S23]. The Response object echoes only
    `temperature` and `top_p` [S23].
  - OpenRouter's chat response carries no sampling values (only `system_fingerprint` when the provider
    supports it) [S24]. Its generation-metadata endpoint reports none either [S25].
  - So neither value is documented or reported, and under R11 alone the provider would not be accepted. Jim's
    search of the OpenRouter catalogue (K6-decisions R18) found no OpenAI-hosted model that accepts `top_k` or
    `min_p`, so gpt-4o-mini is kept with a carve-out for both (**R18**).
- **i. Retirement risk (not a conformance failure).** Anthropic lists `claude-haiku-4-5-20251001` as Active,
  with retirement "not sooner than **October 15, 2026**" [S12]. gpt-4o-mini was not on OpenAI's deprecation
  list when read earlier today [S4]; it was not re-read for this revision.

## 2. Answers to the follow-up questions (resolved by R17–R19)

1. **claude-haiku-4.5 (now @ `amazon-bedrock/global`, R17).**
   - **`top_k` when omitted:** "Disabled by default" on Bedrock [S20]. **Known.**
   - **Penalties:** "Ignored" [S21], counted as documented 0 (R17). **Known by ruling.**
   - **`min_p` and seed:** no such parameters and no documented value [S8]. **Exception (R12/R17).**
   - **Response:** reports no sampling value [S8].
   - **temperature plus `top_p`:** still a 400 on Haiku 4.5 [S9, S20]. `core` sends `top_p` 1 alone; `t0`
     sends temperature 0 alone (R20).
2. **gpt-4o-mini via OpenAI.**
   - **`top_k` and `min_p`:** absent from the API [S3, S23, S24]. **Exception (R18).**
   - **Response echo:** the Responses API echoes `temperature` and `top_p` [S23]; Chat Completions does not
     [S3]. OpenRouter's chat response carries neither [S24].
3. **qwen3-14b @ deepinfra/fp8.** Failed P2 [E1]; removed (R19).
4. **mistral-small-3.2-24b @ deepinfra/fp8.** The full set is listed, including `top_k`, `min_p` and `seed`.
   The endpoint is fp8, status 0, with no reasoning param [S30], and the catalog has `reasoning: null` [S16].
   **Confirmed from the snapshot and by P1.**
5. **`top_k` 0 and `min_p` 0 are off on DeepInfra:** "0 means off" and "Set to 0 to disable this" [S26]. The
   OpenRouter sources disagree on whether `top_k` 0 is valid [S13, S24] (note d); P1 showed it is accepted on
   the DeepInfra pins [E1]. OpenRouter's `min_p` default is 0.0 [S13]. DeepInfra's `repetition_penalty`
   (outside the standard) defaults to 1, i.e. neutral [S26].

## 3. Live preflight results (2026-09-30) and the t0 check

The K2 preflight ran 25 calls: 6 chat models × 4 (llama-3.1-8b, mistral-nemo, mistral-small-3.2-24b,
qwen3-14b, gpt-4o-mini, haiku) plus Jev × 1. Run seed 20260930. Actual spend **$0.00424895** (`usage.cost`)
against a computed cap of **$0.033473** (ceiling $0.30) [E1].

- **Strings:** every reported provider matches the snapshot's `provider_name` and every reported model matches
  the slug (Jev with its dated suffix, `typesafe/jev-1.13-20260917`). 0 missing provider or model reports,
  including on the 3 identical (cache-prone) calls per model. No `usage_invalid` or `reply_invalid` [E1].
- **P1 (passed).** OpenRouter accepted `top_k: 0` and `min_p: 0` on all four `deepinfra/fp8` pins without a 400,
  and every call was served by DeepInfra.
- **P2 (failed).** qwen3-14b with `reasoning: {"enabled": false}` reported 8, 8, 9 and 8 reasoning tokens.
  Removed (R19).
- **P3 (passed, `core`).** Haiku on `amazon-bedrock/global` accepted `top_p: 1` without temperature, with no 400
  and no thinking output, served by Amazon Bedrock. Temperature's default of 1 is not observable in the response;
  it rests on [S20].
- **P4 (passed).** gpt-4o-mini accepted the full sent set, including `seed` and `max_tokens`, and reported
  `system_fingerprint`: two values across 4 calls (`fp_0b9898f509`, `fp_7fd239739d`), advisory; `check_receipt`
  counts them.
- **P5 (passed), haiku `t0` (R20).** The t0 variant was added after the preflight script (`86e073d`), so it was
  checked separately, under its own `@security` clearance (K10 step 5; wrapper `53549ad`, evidence `2df4b73`)
  [E2]. Bedrock accepted temperature 0 alone with no 400, the calls were served by Amazon Bedrock, and no thinking
  output returned (0 reasoning tokens). 4 calls, $0.003037 (`usage.cost`). Total spend under the K2 ceiling:
  $0.007286 of $0.30. `top_p` 0.999 is not observable and rests on [S20].
- **Not settleable by any preflight:** values no response reports (haiku's `min_p` and seed; gpt-4o-mini's
  `top_k` and `min_p`) [S8, S23, S24, S25]. They are covered by R12/R17 and R18.
- **Possible avenue:** OpenRouter's Logs page lists "Upstream Requests" [S31]. Whether it shows the forwarded
  request body, and so whether a parameter was dropped, is **UNVERIFIED**, and it needs an account.

## 4. Dropped (R13, R4/R14, R19)

| Model @ endpoint | Why dropped | Evidence |
|---|---|---|
| `openai/gpt-5-nano` @ `openai/flex`, `openai` | Fails R1. Including temperature or `top_p` "will raise an error" [S1]; reasoning is mandatory, with `minimal` as the floor and no `none` [S2, S16]; the fixed sampling values are unsourced; reasoning tokens share the `max_tokens` cap [S3, S13]. Replaced by gpt-4o-mini (R13). The R5 two-tag list is withdrawn. Retirement Dec 11, 2026 [S4] | [S1–S4, S6, S13, S16, S19] |
| `qwen/qwen-2.5-7b-instruct` @ `phala` | Fails R2: its only endpoint states no quantization [S19]. Replaced by qwen3-14b (R14), itself removed (R19) | [S17, S19] |
| `qwen/qwen3-14b` @ `deepinfra/fp8` | Fails R1: DeepInfra ignores `reasoning: {enabled: false}` (P2: 8–9 reasoning tokens on every call, against the 8-token cap). The resolution of its R14 caveat (R19) | [E1], [S18], [S26–S30] |

## 5. Sources (all accessed 2026-09-30)

- **[E1]** K2 live preflight evidence, 2026-09-30 (commit `fbb6513`):
  `experiments/harness/evidence/k2_preflight_2026-09-30.strings.md` and
  `experiments/harness/evidence/k2_preflight_2026-09-30.json.gz`. **Manifest binding:** the `.json.gz` records
  the `manifest_sha256` of `experiments/harness/llm_uniformity.json` at `86e073d` (the run commit). Later
  manifest changes postdate it: the R20 t0 rows (`7db14cb`), the `allowed_exceptions` block (`1992027`) and
  digest rebuilds. [E1] binds that earlier manifest, not the current one.
- **[E2]** K10 haiku t0 live check, 2026-09-30 (wrapper `53549ad`, evidence commit `2df4b73`):
  `experiments/harness/evidence/k10_haiku_t0_2026-09-30.strings.md` and `k10_haiku_t0_2026-09-30.json.gz`.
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
- No API key was used, no `.env` was read, and no paid call was made for the documentary research. The paid
  calls are the K2 preflight's ([E1]) and the K10 haiku t0 check's ([E2]).
- [S5], [S11] and [S15] from rev 1 are no longer cited and were removed. Rev 3 adds [E1] (on-disk evidence) and
  no new external URL.
