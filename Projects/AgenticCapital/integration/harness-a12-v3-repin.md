# Re-pin manifest — `harness-a12-v3` (final)

- **For:** Kevin Vallier (simulation) · **Date:** 2026-10-04, finalised 2026-10-05 · **Plan:** P3 step 16 (`tmp/by-week/2026-W40/ac-v3/P3-harness-a12-v3.plan.md`, gitignored)
- **Tag:** `harness-a12-v3` → the commit that finalises this document (the last edit, which records how the notice reached you and the window's outcome). All 41 pinned hashes are re-verified at that commit before the tag.
- **STATUS: FINAL.** Both conditions for the tag are met:
  - **The AC-G1b window is closed: you agreed to (b).**
    - **The notice was not emailed.** You read the update letter (`message-to-kevin-2026-10-04-update.md`, §1, as of
      `da4d57a`) in the repository. The combined email was never sent either.
    - **You answered on 5 October:** `kevin-reply-2026-10-05-update.md` (`b312a57`), item 1. It says there was no
      objection to (b), which you had already agreed to by email on 4 October (11:14 PM EDT), and asks us to tag when
      ready. The Thursday 8 October date no longer applies.
  - **Jim approved the tag (AC-G3)** on 5 October 2026.

  AC-G1b (b) stands, so the policy is not reverted and nothing needs re-pinning. As your reply says, spec v3.2 will record the absent-sampler rule, gemini's two recorded deviations (`top_k` = 64 and the undocumented penalties), the retirement of R18, and that this rule replaces R11 of 30 September.
- **Hashes computed at** `b0d6983` (the merge of `origin/main` into `ac-harness-a12-v3`). Every pinned file there is byte-identical to `bd3eeb4`, the commit the live preflight ran at.
  - No pinned file may change between `b0d6983` and the tag commit. Re-verify all 41 at the tag.
  - **The notice.** The pinned rows cite "Kevin notified c1252ae". c1252ae holds the notice's wording; the standalone
    note and the combined email are marked superseded (neither was sent). The notice is carried as §1 of
    `message-to-kevin-2026-10-04-update.md`, with three corrections to the `c1252ae` wording:
    - the roster sentence now says (b) keeps qwen against the strict reading of Kevin's item 1;
    - the merge is described as done;
    - the window closes at the end of Thu 8 Oct.

    How the notice reached you is recorded above (read in the repository; not emailed).
  - **Known stale notes inside pinned files,** left as they are so the preflight evidence stays valid:
    - the manifest's top-level note says the pin "does not match (fail-closed)", but it now matches;
    - the pin file's docstring omits Kevin's AC-G1 item 1 approvals ("reasoning: none" rows; gpt-4.1-mini's
      penalties), which this document lists.

    Correct both at the next re-pin.
- **Decisions:**
  - your AC-G1 answers (3 Oct): `Projects/AgenticCapital/integration/kevin-reply-2026-10-03-ac-g1.md`;
  - Jim's AC-G1b (b) (4 Oct): `Projects/AgenticCapital/integration/jim-decision-2026-10-04-ac-g1b.md`;
  - your answers to the update letter (5 Oct), including no objection to AC-G1b (b):
    `Projects/AgenticCapital/integration/kevin-reply-2026-10-05-update.md`.
- **Replaces** `harness-a12-v2` (`c748d41`) for Experiment 1 from configuration v13.

**The plan, in brief.** P3 adds the following:
- the new roster's entries and snapshots;
- `finish_reason` and `reasoning_present` on chat replies;
- the `reasoning-breach` halt;
- the screen failure labels;
- a generic preflight;
- your AC-G1 answers and Jim's AC-G1b.

The order was: probe (AC-G2, 2 Oct), your answers (AC-G1, 3 Oct), Jim's AC-G1b (4 Oct), the re-pin under `@security`, `@code-hygiene` on the whole branch, the live preflight (4 Oct), the drift check, this document, and then the tag (AC-G3) after your window.

## What you do (one re-pin, to v13)

1. In `sim/ac_sim.py`, set `CONFIG_PATH` to `config/experiment1_v13.json`.
2. In `experiment1_v13.json`, set `harness.commit` to the full hash of `harness-a12-v3` and `harness.tag` to `harness-a12-v3`.
3. Update the pin literal in `sim/test_ac_sim.py` (`S.CODE_ID['harness_commit']`, now `c748d410…`) and the README clone line.
4. Update the nested clone: `git -C baseAgent fetch --tags && git -C baseAgent checkout --detach harness-a12-v3`.
5. Rerun the controls. Re-freeze the analysis. Then run the screens at both temperatures.

The steps that are new in v3:

6. **Roster.**
   - **Run:** gpt-4o-mini, gemma-3-27b-it, Jev, llama-3.3-70b-instruct, gemini-2.5-flash-lite, qwen3-30b-a3b-instruct-2507.
   - **Reserve:** gpt-4.1-mini.
   - **Excluded** (entries kept, annotated "excluded at the 2 Oct 2026 screens; A8 record pending"): llama-3.1-8b, mistral-nemo, mistral-small-3.2-24b-instruct, claude-haiku-4.5.
     - **haiku must not run until your approval of R17/R20 is recorded** (`@security`, step-14 condition 3).
   - gemma-3-12b is dropped (AC-G1 item 3). Its snapshot is frozen, but it has no manifest entry.
7. **Frozen profiles.** Copy them exactly from `experiments/harness/llm_uniformity.json` `models[].profile`.
   - Each t0 profile is its core profile with `temperature` 0.0. This was checked for all six.
   - Every seeded profile uses `call-identity-v1-int31`.
   - The Node `strictProfile` path refuses int31, so Experiment 1 runs on the Python harness only.
   - Jev's profile is unchanged from v12.

   | Model | Core profile (t0: `"temperature": 0.0`) |
   |---|---|
   | gpt-4o-mini | `{"provider": "openai", "slug": "openai/gpt-4o-mini", "temperature": 1.0, "top_p": 1, "frequency_penalty": 0, "presence_penalty": 0, "seed_policy": {"rule": "call-identity-v1-int31"}, "max_tokens": 8}` |
   | gemma-3-27b-it | `{"provider": "deepinfra/fp8", "slug": "google/gemma-3-27b-it", "temperature": 1.0, "top_p": 1, "frequency_penalty": 0, "presence_penalty": 0, "top_k": 0, "min_p": 0, "seed_policy": {"rule": "call-identity-v1-int31"}, "max_tokens": 8}` |
   | llama-3.3-70b-instruct | `{"provider": "deepinfra/turbo", "slug": "meta-llama/llama-3.3-70b-instruct", "temperature": 1.0, "top_p": 1, "frequency_penalty": 0, "presence_penalty": 0, "top_k": 0, "min_p": 0, "seed_policy": {"rule": "call-identity-v1-int31"}, "max_tokens": 8}` |
   | gemini-2.5-flash-lite | `{"provider": "google-ai-studio", "slug": "google/gemini-2.5-flash-lite", "temperature": 1.0, "top_p": 1, "seed_policy": {"rule": "call-identity-v1-int31"}, "max_tokens": 8, "reasoning": {"enabled": false}}` |
   | qwen3-30b-a3b-instruct-2507 | `{"provider": "nebius/fp8", "slug": "qwen/qwen3-30b-a3b-instruct-2507", "temperature": 1.0, "top_p": 1, "frequency_penalty": 0, "presence_penalty": 0, "top_k": 0, "seed_policy": {"rule": "call-identity-v1-int31"}, "max_tokens": 8}` |
   | gpt-4.1-mini (reserve) | `{"provider": "openai", "slug": "openai/gpt-4.1-mini", "temperature": 1.0, "top_p": 1, "seed_policy": {"rule": "call-identity-v1-int31"}, "max_tokens": 8}` |

8. **The fixture marker.** The fixture and offline driver passes `fixture_contract=DC.HARNESS_CONTRACT` (3) at every cohort start:
   - in `Coordinator(...)`, `run_cell`, `run_interleaved`, and the offline `run_screen_for_model`;
   - a production screen refuses the marker.

   Three rules apply:
   - `new_cohort` withdraws the marker, so pass it again for each cohort.
   - A v12-era directory that has recorded calls needs `new_cohort` before it can be marked.
   - Fixture replies must carry `reasoning_present: false` and `reasoning_tokens: 0`.
9. **The K13 compatibility test.** `test_k13_every_manifest_profile_passes_the_v12_required_and_declared_keys` is in `sim/test_pipeline.py`, not `test_ac_sim.py`. It asserts `len(profiles) == 13`, which is the manifest's 12 entries plus Jev.
   - The v3 manifest has **20 entries** (10 models × core/t0), so the count becomes **21** with Jev.
   - Every v3 profile uses only keys that v12 declares (its `profile_keys` and `optional_profile_keys`), including gemini's `reasoning`.
10. **`expected_service_aliases`:** keep it empty, as in v12. At the 4 Oct preflight, every roster and reserve model returned exactly its snapshot `provider_name` and its slug, at both temperatures, with no dated suffix:

    | Model | Reported provider | Reported model |
    |---|---|---|
    | gpt-4o-mini | `OpenAI` | `openai/gpt-4o-mini` |
    | gemma-3-27b-it | `DeepInfra` | `google/gemma-3-27b-it` |
    | llama-3.3-70b-instruct | `DeepInfra` | `meta-llama/llama-3.3-70b-instruct` |
    | qwen3-30b-a3b-instruct-2507 | `Nebius` | `qwen/qwen3-30b-a3b-instruct-2507` |
    | gemini-2.5-flash-lite | `Google AI Studio` | `google/gemini-2.5-flash-lite` |
    | gpt-4.1-mini | `OpenAI` | `openai/gpt-4.1-mini` |

    gemini's native finish reason is `STOP`, and gpt-4.1-mini's is `completed`. Neither affects the service check.
11. **`sampling_standard`:** replace v12's text with the following.

    > one uniform, sealed set per condition, from the harness's uniformity manifest (experiments/harness/llm_uniformity.json): core temperature 1.0, t0 temperature 0.0; top_p 1; frequency and presence penalties 0; top_k and min_p 0 (off); max_tokens 8; no reasoning; seed_policy call-identity-v1-int31 (a hash of the run seed, the trader, the period and the call number, with the top bit cleared: 0 <= seed < 2^31; AC-G1 item 4); a setting that a provider's documented API does not have is taken as not applied, which is the standard's off (the absent-sampler rule, AC-G1b), and is recorded as a provider-fixed value: OpenAI top_k and min_p (gpt-4o-mini, gpt-4.1-mini; R18 is retired), Nebius min_p (qwen3-30b-a3b-instruct-2507) and Google min_p (gemini-2.5-flash-lite); gpt-4.1-mini's penalties are OpenAI's documented default 0 (provider-fixed); the recorded deviations are gemini-2.5-flash-lite's at Google AI Studio: top_k fixed at 64 (Google's documentation; AC-G1 item 2(a)) and the frequency and presence penalties at Google's undocumented defaults (AC-G1b); the remaining policy exceptions are the manifest's, for the excluded claude-haiku-4.5 only (Claude on Bedrock: no seed or min_p; haiku at t0: temperature 0 alone, top_p at Bedrock's default 0.999)

12. **Run concurrency.** At the preflight, at concurrency 1, DeepInfra returned HTTP 429 ("Provider returned error"):
    - gemma-3-27b-it: 4 at core and 6 at t0;
    - llama-3.3-70b-instruct: 2 at core.

    These are capacity limits, not conformance failures. Choose the run's concurrency and retry pacing for the two DeepInfra models with this in mind.

Every chat profile in the manifest passes v12's required-key and declared-key checks, and `check_manifest` reports ok, 0 failures, 20 entries at `b0d6983`.

**Drift check (2026-10-04):** 6 snapshots (the roster's five chat models and the reserve), 0 blocking. The advisories are on endpoints that are not pinned. The result is recorded in the P3 step record; no evidence file was committed.

## Pinned files (`HARNESS_FILES`, the snapshots and the production package)

The hashes were computed with `git show b0d6983:<path> | shasum -a 256` and are identical at `bd3eeb4`. The last column compares each file with the `harness-a12-v2` tag (`c748d41`): 27 unchanged, 8 changed, 6 new.

| File | sha256 | vs `harness-a12-v2` |
|---|---|---|
| `models/zi_traders.py` | `9f81192c3b3b723475218b8a8c2a4ce4c5c5f1b85526d33c74ed0fae05b74364` | unchanged |
| `augment/llm_choice.py` | `f319bfcef3e745ef26f0d86b6f994ea171262c094fd4092d41709252b06017c9` | unchanged |
| `augment/manager.py` | `e40bd43112ee8cec492c3467c6fdc0adbb9fddc8e560a78f6b3bd971216e6545` | unchanged |
| `augment/caveat.py` | `e249092aa649bfcb232d93aee2e2d48f838f51c88b155ebfb468293d6c733d8b` | unchanged |
| `augment/harness.py` | `07995ad9dfd3d8d300d70f78bae98a0f93c3f9bd7c9310cfb7ccb0f423f5a22f` | unchanged |
| `baseagent/agent.py` | `5d3ae32460d774b3130f7e57445e32b91249beaef764b6e2634484eb6e40f296` | unchanged |
| `baseagent/capability.py` | `08e129e0cbcd1ae7268710545ce4182270b17db38be390225861f47c6181c707` | unchanged |
| `baseagent/model.py` | `725a60661ff10d3b070c6035ac6cd5999d3479cbd34fd5dee0372a8242d5aec5` | unchanged |
| `baseagent/scheduler.py` | `4aa3175d609673da15dde3820556a8bc8880e968edc64530b784aeaf07ca9dd9` | unchanged |
| `augment/backends/__init__.py` | `93b2158630f065a7ece1a0826dc7c4159506a077daab19ee42ac8287a5913953` | unchanged |
| `augment/backends/openrouter.py` | `8bed407242520d86269082ca19603e7ed3726e464f65b8c0ed38df3a927152be` | changed |
| `augment/backends/reply.py` | `f0d38a73a13a40b4a2f815923ee3d03f4aa0e3e8755cc2132539be1305b0965c` | unchanged |
| `augment/backends/uniformity.py` | `514cb5364ea3ece201312b284a9c49b7c825be742dfe6cf70d2b9964c0db7355` | unchanged |
| `augment/backends/uniformity_manifest.py` | `0ea93825ad70192f6bb0f62ddc3345e3a7a88e9a5f890091ababd3a9364ad585` | changed |
| `experiments/harness/llm_uniformity.json` | `ac4f09b862ef17a782c0b8ca925e09bc2cb3f3f21e1086a3f9daef0217618270` | changed |
| `experiments/harness/uniformity_policy_pin.py` | `f61a903d34c57e624f6021e04d942f4be36aa58c55c7f5a30d445e5d7c0f7f2f` | changed |
| `augment/backends/snapshots/anthropic__claude-haiku-4.5.endpoints.json` | `355ce4744d114beab0dfa2ff3fa76d6ec6644e086500ef4f320f7d743ce78c89` | unchanged |
| `augment/backends/snapshots/google__gemini-2.5-flash-lite.endpoints.json` | `96f16313b3849f185aa62caa3cdff0f4553028abcc924d9d30231756e20f6a47` | new |
| `augment/backends/snapshots/google__gemma-3-12b-it.endpoints.json` | `8531712d4972f5c8d1c9299cb0a0009d8c22cba9197d368907c9ecd748e02f56` | new |
| `augment/backends/snapshots/google__gemma-3-27b-it.endpoints.json` | `029ddf1327e86abbd90c81640640f26ca09b27580f339cc61ebb11ae92239928` | unchanged |
| `augment/backends/snapshots/meta-llama__llama-3.1-8b-instruct.endpoints.json` | `a58d42ebd180d579dee32d2fdc03da13b8dcf5be0e93eec51490dcd4ea5e9dab` | unchanged |
| `augment/backends/snapshots/meta-llama__llama-3.3-70b-instruct.endpoints.json` | `231fde55e293d36100fa0013c56246680c5ac10381502e51424583ae787824d2` | new |
| `augment/backends/snapshots/mistralai__mistral-nemo.endpoints.json` | `4d364aca1e763d6e4c04c2d21ed675da141f85d977a4b72640a2be018a6105a1` | unchanged |
| `augment/backends/snapshots/mistralai__mistral-small-3.2-24b-instruct.endpoints.json` | `c5a85b87cec8a271b5805ae9b9cdb59f7480efb515c1a6a54ff5ad54563aa3cd` | unchanged |
| `augment/backends/snapshots/openai__gpt-4.1-mini.endpoints.json` | `2692bf032cee3a2f50944f6a357322f245000ec259d912b159b9ec58df543169` | new |
| `augment/backends/snapshots/openai__gpt-4o-mini.endpoints.json` | `382808cc8abf2cb40de9ae7d363a297530bbfc9ebfb446111857b3408c233cdb` | unchanged |
| `augment/backends/snapshots/openai__gpt-5-nano.endpoints.json` | `d3049c37a4e496bfdea1f8a1e1dbafb630d74a94e8f5abbbc28f89d371955afb` | unchanged |
| `augment/backends/snapshots/qwen__qwen-2.5-7b-instruct.endpoints.json` | `7e87ec7eaa4f98059452a69737efbc1014a7e79cc8ed3751e8c8abaac31d11ac` | unchanged |
| `augment/backends/snapshots/qwen__qwen3-14b.endpoints.json` | `0c9a477564b6b8aaf684460779bdb89b300a55ca8aaf0dbf1e14b5c828a258ef` | unchanged |
| `augment/backends/snapshots/qwen__qwen3-30b-a3b-instruct-2507.endpoints.json` | `1a3592605664c77baa42fcc25199f3ad2953c892b2341990a883d7283cfa6f73` | new |
| `augment/backends/snapshots/typesafe__jev-1.13.endpoints.json` | `336e70842362460f58602e93988b647147c24444cb696fd37aede5e1968621b3` | unchanged |
| `experiments/agenticcapital_production/__init__.py` | `3bebd6f3ce0e31abc7e62442c93f3598390b9b34ae386b6b97de3cb5b9a5d915` | unchanged |
| `experiments/agenticcapital_production/calllog.py` | `6432b96d9baf2c93c72a979b313e81d687e19edf6d5a5b9523ea300db804d22a` | changed |
| `experiments/agenticcapital_production/conformance.py` | `f2808cdfbed05d235ac81f933db5ec1dc9865a78b4d7e246686a578b6fdc3550` | changed |
| `experiments/agenticcapital_production/decider.py` | `cd9e8a47e65916a86523411ac3bd6cdd1154a99d531a1c528fc1b63ec7c66261` | changed |
| `experiments/agenticcapital_production/failure_labels.py` | `b49f8b06500d5eda23efa7fe570e32566329b3fd4e866dbaf7fbbfa72a4d9806` | new |
| `experiments/agenticcapital_production/identity.py` | `8d9d316554c4744d0b18decdbc0467057f7174a8ad2c489bee425ebe597005ff` | unchanged |
| `experiments/agenticcapital_production/journal.py` | `af3b8ae64c55943824dbd482aae1134c443f921cd81cd33fefab34cb0697eee5` | unchanged |
| `experiments/agenticcapital_production/llm_runner.py` | `ec99ac04f3086ac2514507052e5922e9f450da87c86254ee37c1b7ba876d3d79` | changed |
| `experiments/agenticcapital_production/plans.py` | `ccb9e18a26bf622b7138336f234b56812ceb9ff8f4fbe9ec15b23dc86fcbfab2` | unchanged |
| `experiments/agenticcapital_production/service.py` | `809d3e442ffd1b078829d47f69bc8946300660930b8fff318baeac6cf72efe84` | unchanged |

## Uniformity manifest entries (digests)

| Model | Condition | Endpoint | params_digest | context_digest |
|---|---|---|---|---|
| llama-3.1-8b | core | `deepinfra/fp8` | `f9ac5619ea6b3897…` | `730eba84b49c151d…` |
| llama-3.1-8b | t0 | `deepinfra/fp8` | `f3f1a9f6394ad9ff…` | `730eba84b49c151d…` |
| mistral-nemo | core | `deepinfra/fp8` | `7a25ed42f5275a11…` | `6f5ce919da868441…` |
| mistral-nemo | t0 | `deepinfra/fp8` | `0b42090eeaee5e47…` | `6f5ce919da868441…` |
| mistral-small-3.2-24b-instruct | core | `deepinfra/fp8` | `60554882c4c58dbe…` | `8cf952e60a236156…` |
| mistral-small-3.2-24b-instruct | t0 | `deepinfra/fp8` | `f823e7b9b43bf04c…` | `8cf952e60a236156…` |
| gpt-4o-mini | core | `openai` | `726a658f03eb5a6b…` | `de7b8169243f5fe2…` |
| gpt-4o-mini | t0 | `openai` | `4ab20babd20a8333…` | `de7b8169243f5fe2…` |
| claude-haiku-4.5 | core | `amazon-bedrock/global` | `dde0724eed75fcd5…` | `96cde766736ac077…` |
| claude-haiku-4.5 | t0 | `amazon-bedrock/global` | `e63c2904ced12f3b…` | `96cde766736ac077…` |
| gemma-3-27b-it | core | `deepinfra/fp8` | `9f82e76ad1348f10…` | `3bfb8326402d0799…` |
| gemma-3-27b-it | t0 | `deepinfra/fp8` | `139b3563e21ef1f3…` | `3bfb8326402d0799…` |
| llama-3.3-70b-instruct | core | `deepinfra/turbo` | `879200c71ae92403…` | `fa29f34bed8f55f7…` |
| llama-3.3-70b-instruct | t0 | `deepinfra/turbo` | `bfdea0f13d80d331…` | `fa29f34bed8f55f7…` |
| qwen3-30b-a3b-instruct-2507 | core | `nebius/fp8` | `5164bf295e074078…` | `8e5f1917b536d11a…` |
| qwen3-30b-a3b-instruct-2507 | t0 | `nebius/fp8` | `599da8849ae954de…` | `8e5f1917b536d11a…` |
| gemini-2.5-flash-lite | core | `google-ai-studio` | `9c73c892a6a6f383…` | `8755f83ba830ad71…` |
| gemini-2.5-flash-lite | t0 | `google-ai-studio` | `f60ef12af5fecfbc…` | `8755f83ba830ad71…` |
| gpt-4.1-mini | core | `openai` | `fdd5c67bdcb4d6ff…` | `16e00cc5b5eba6f3…` |
| gpt-4.1-mini | t0 | `openai` | `9102dcb6bfd5e2b3…` | `16e00cc5b5eba6f3…` |

Jev (`typesafe/jev-1.13`) is a declared condition outside the manifest. Its identity is recorded at its screen.

`context_digest` follows `openrouter.py`'s sha256, so every entry's `context_digest` differs from v2's. `params_digest` changed where the profile changed: the int31 seed rule now applies to every seeded entry.

## Policy pin and approvals

- **The pin:** `APPROVED_POLICY_SHA256 = 67183e9d827ab2e208d977ee3170626390693803b02bfadae0afb21ac5a0e632` (`experiments/harness/uniformity_policy_pin.py`).
  - It covers the canonical JSON of the three policy blocks: `allowed_exceptions`, `reasoning_reporting` and `provider_fixed`.
  - It was recomputed at `b0d6983` with `uniformity_manifest.policy_sha256`. `check_manifest`: ok, 0 failures, 20 entries.
- **Approvals:**
  - **Jim, 30 Sep:**
    - R12 (the Anthropic seed carve-out);
    - R17 (narrowed to seed and `min_p`; it also covers haiku's two documented penalty rows);
    - R20 (Bedrock `top_p` at t0 only).

    R17 and R20 remain provisional subject to you, and haiku is excluded.
  - **Kevin, AC-G1 (3 Oct):**
    - item 2(a): gemini's `top_k` = 64, a recorded deviation;
    - item 6: the four `reasoning_reporting` rows (DeepInfra, Nebius, OpenAI and Google AI Studio, all `true`);
    - item 1: the "reasoning: none" rows for llama-3.3-70b, qwen and gpt-4.1-mini, and gpt-4.1-mini's documented penalty rows (0).
  - **Jim, AC-G1b, option (b) (4 Oct):**
    - the absent-sampler rule: the `provider_fixed` 0 rows for OpenAI `top_k` and `min_p` (both OpenAI models), Nebius `min_p` and Google `min_p`. This retires R18;
    - gemini's undocumented frequency and presence penalties, recorded as deviations.
- **`@security`** (`references/security-decisions.log.csv`):
  - **2026-10-04T17:39:05Z, step 13d:** re-pin to `0fcc538c…` over `allowed_exceptions` and `reasoning_reporting`. CONDITIONAL PASS.
  - **2026-10-04T18:16:44Z, step 14:** re-pin to `67183e9d…`, with `provider_fixed` brought under the pin. CONDITIONAL PASS. The conditions held open:
    - Jim confirms when the notice was sent;
    - no tag and no experiment run before the window closes;
    - no haiku run until your R17/R20 approval is recorded.

## What changed in v3

- **Chat reply meta** (`augment/backends/openrouter.py`) records:
  - `finish_reason` and the provider's `native_finish_reason`, when reported;
  - `reasoning_present`, always written. It is true if `message.reasoning` or `reasoning_details` is non-empty, or the content has a `<think` tag.

  Unreported fields are omitted. The raw reasoning fields are not stored.
- **The `reasoning-breach` halt** (`decider.py`, `llm_runner.py`). `HARNESS_CONTRACT = 3`, and the check applies from contract 3.
  - **Scope:** a cohort whose execution identity, or whose fixture marker, records contract ≥ 3.
  - **Never judged:** Jev (by backend kind) and pre-v3 cohorts.
  - **What breaches,** on a chat reply:
    - `reasoning_tokens` > 0 or not a valid count;
    - `reasoning_present` true or missing;
    - a missing count from a provider that reports it.
  - **What happens:** the reply becomes a `reasoning-breach` error receipt with its meta kept. It never reaches the market, so the counts are unchanged. `ReasoningBreach` halts the model's directory, and re-admission is your ruling.
  - **Fixture cohorts** are checked when they are marked (AC-G1 item 5).
- **Screen failure labels** (`experiments/agenticcapital_production/failure_labels.py`). Each screen writes `SCREEN_RESULT[.t0].labels.json` beside its result. It is bound to the record's sha256, the cohort, the condition and the labeller's sha256, and `recompute` checks it. It is descriptive only: `verify_screen`, the pass rule and the counts do not read it.
  - **The labels, in precedence order:** `reasoning_leak`, `empty_at_cap`, `empty_other`, `out_of_range_grid_price`, `out_of_range_ambiguous`, `out_of_range_other`, `echoed_option_line`, `index_with_punctuation`, `marked_up_number`, `visible_reasoning_cut`, `prose_complete`, `other`.
  - **`out_of_range_ambiguous`** is a grid price ≤ 20, which could also be an option index.
- **Seed rule `call-identity-v1-int31`:** the same call-identity hash with the top bit cleared (`v & 0x7FFFFFFF`). Google AI Studio refused seeds ≥ 2³¹. The rule is uniform across every seeded chat entry, and a test enforces this. `check_manifest` treats it as equivalent to the standard's `call-identity-v1`.
- **The five approved departures from report #19 §6** (approval request, item 7; AC-G1 item 7):
  1. The request side keeps the existing manifest rule. Approved `not_sendable_reason` stays the only exception, and no request changes.
  2. A per-provider "reports / doesn't report" flag (`reasoning_reporting`) replaces "the authoritative usage field". All four providers are "reports", and a missing row counts as reporting (fail-closed).
  3. The qwen3-14b test fixture is synthetic, built from its recorded token counts.
  4. gemini's `top_k` was a fallback trigger only under item 2(b). You chose item 2(a).
  5. A breach halts the model's directory, not just the run.
- **The absent-sampler rule** (AC-G1b): where a provider's documented API has no such setting, the sampler is taken as not applied. It is recorded as a `provider_fixed` row equal to the standard, with a real approver; `provider_fixed` is now under the pin.
- **`experiments/harness/manifest_preflight.py`:** the reviewed, generic successor to `k2_preflight.py`, which is untouched.
  - **Options:** `--date`, `--condition`, `--only`, `--probe`, `--live` and `--stats-for`.
  - **Spend control:** an in-process cap and a file ledger.
  - **Model-specific checks:** qwen's model string must be exact (#19-R3), and gemini must report reasoning off (#19-R2).
  - **Also:** a new top-level `reasoning_reporting` block in the manifest, and a check that refuses a `provider_fixed` "reasoning: none" row when the snapshot marks reasoning mandatory.

## Evidence

- **Probe, 2 Oct (AC-G2),** 2 calls per new model at core; $0.0012 in all (`experiments/harness/evidence/`):
  - `manifest_preflight_2026-10-02_core_probe.{json.gz,strings.md}`: gemini returned HTTP 400 on seeds ≥ 2³¹;
  - `manifest_preflight_2026-10-02_core_probe_gemini-int31.{json.gz,strings.md}`: the int31 re-probe passed, and the reasoning-on control reported 406 reasoning tokens;
  - `manifest_preflight_2026-10-02_core_probe_stats.{json.gz,strings.md}` and `manifest_preflight_2026-10-02_core_probe_gemini-int31_stats.{json.gz,strings.md}`: OpenRouter generation stats; the native reasoning count was 0 on every roster call.
- **Live preflight, 4 Oct** (18:25–18:27 UTC, at `bd3eeb4`, pin `67183e9d…`; committed in `cb58631`):
  - **Files:**
    - `experiments/harness/evidence/manifest_preflight_2026-10-04_core.{json.gz,strings.md}`;
    - `experiments/harness/evidence/manifest_preflight_2026-10-04_t0.{json.gz,strings.md}`.
  - **Result:** all six chat models (the roster and gpt-4.1-mini) PASS `provider_exact` and `meta_fields` at both conditions.
    - qwen also passes `model_exact`, and gemini passes `reasoning_off`.
    - `reasoning_present` was false and reasoning tokens were 0 on every successful call. OpenRouter's native reasoning count was 0 throughout.
    - `would_breach` was 0 on every model.
  - **HTTP 429 at DeepInfra:** 12 responses across 6 calls, each call tried twice: core, gemma 2 calls and llama 1 (6 responses); t0, gemma 3 calls (6 responses). This is capacity, not conformance. gemma completed 2 calls at core and 1 at t0.
  - **Spend:** $0.00248706 (core) + $0.00249546 (t0) = $0.0050, under the AC-G2 cap of $0.25. The ledger went to $0.01027582.
- **Drift check, 4 Oct:** 6 snapshots, 0 blocking; the advisories were on endpoints that are not pinned.
