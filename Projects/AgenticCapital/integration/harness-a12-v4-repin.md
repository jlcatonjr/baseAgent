# Re-pin manifest — `harness-a12-v4` (final)

- **For:** Kevin Vallier (simulation) · **Date:** 2026-10-05, finalised 2026-10-06 · **Plan:** step 7 of `tmp/by-week/2026-W41/harness-a12-v4-r28-modality.plan.md` (gitignored)
- **Tag:** `harness-a12-v4` → the commit that finalises this document. All 41 pinned hashes are re-verified at that commit before the tag.
- **STATUS: FINAL.** Jim approved the tag (AC-G3) on 5 October 2026 in a Claude Code session, in his words: *"proceed with 1"* (item 1: approve tagging `harness-a12-v4`).
- **Why there is a v4.** You proposed it in your message of 5 October.
  - **The problem:** gemini-2.5-flash-lite's production screen stopped in `pricing_for`, before any call, with "the pinned endpoint charges a audio price the reservation does not cover".
  - **The way forward you chose (option 1):** Jim extends R28 in a new tag. You then re-pin, rerun the controls and re-screen every model.
  - Jim adopted it in his letter of 5 October (§1).
- **Hashes computed at** `2c66a50`, the branch head (`ac-harness-a12-v4`, over base `52635e9`).
  - No pinned file may change between `2c66a50` and the tag commit. Re-verify all 41 at the tag.
  - **Known stale notes inside pinned files,** carried over from v3 unchanged (v4 touches no pinned file but `llm_runner.py`):
    - the manifest's top-level note says the pin "does not match (fail-closed)", but it matches;
    - the pin file's docstring omits your AC-G1 item 1 approvals ("reasoning: none" rows; gpt-4.1-mini's penalties), which the v3 document lists.

    Correct both at the next re-pin that touches those files.
- **Decisions:**
  - your message of 5 October (the proposal). It is not in the repository; its error string is quoted in `b8735ba` and `e5fbb8b`;
  - Jim's letter of 5 October, §1: `Projects/AgenticCapital/integration/message-to-kevin-and-john-2026-10-05.md` (on `main`, `fbe168a`);
  - `@security` (`references/security-decisions.log.csv`, the three rows of 2026-10-06T00:01:01Z, logged in `2c66a50`).
- **Replaces** `harness-a12-v3` (`8778721`) for Experiment 1 from configuration v14.

**The plan, in brief.** v4 adds the following:
- R28 extended to audio, image and audio-cache prices;
- an offline check, in the manifest preflight, that the production pricing recipe builds for every roster and reserve model.

Nothing else changes: not the roster, the profiles, the manifest, the policy pin, the snapshots or the backends.

The order was:
1. the change and its tests;
2. the preflight check and its evidence;
3. `@code-hygiene` on the branch;
4. `@security`;
5. this document;
6. the tag (AC-G3).

**The commits on `ac-harness-a12-v4`:**

| Commit | What |
|---|---|
| `eb103b8` | The R28 modality extension (`experiments/agenticcapital_production/llm_runner.py`) |
| `b8735ba` | Its tests (`Projects/AgenticCapital/experiment1/sim/test_pipeline.py`) |
| `e5fbb8b` | The preflight pricing check: `experiments/harness/production_pricing_check.py`, `manifest_preflight.py` and `tests/test_manifest_preflight.py` |
| `395503e` | Its evidence: `experiments/harness/evidence/manifest_preflight_2026-10-05_pricing.{json,strings.md}` |
| `2840f8c` | The `@code-hygiene` advisories (docstrings, the offline guard, a timeout, test tightening) |
| `2c66a50` | The `@security` rows |

## What you do (one re-pin, to v14)

1. In `sim/ac_sim.py`, set `CONFIG_PATH` to `config/experiment1_v14.json`.
   - Keep the line's form. The preflight's pricing check reads the configuration file name from that line; a reformatted line makes it fail closed.
2. In `experiment1_v14.json`, set `harness.commit` to the full hash of `harness-a12-v4` and `harness.tag` to `harness-a12-v4`.
   - v14's `version` text must still name the six roster models and say "gpt-4.1-mini in reserve". The harness test that holds the preflight's roster to the configuration reads it.
3. Update the pin literal in `sim/test_ac_sim.py` (`S.CODE_ID['harness_commit']`, now `87787216…`) and the README clone line.
4. Update the nested clone: `git -C baseAgent fetch --tags && git -C baseAgent checkout --detach harness-a12-v4`.
5. Rerun the controls. Re-freeze the analysis. Then run the screens of **every** model at both temperatures, not only gemini's.
   - The v3 screens are a check, not the record. They are repeated at v4 either way.
6. **The spec.** Record in A5 that R28 now also covers audio, image and audio-cache prices (the modality extension below), and reference this document.
   - Today A5 describes R28 as haiku's cache-write and web-search rule only.

**What stays as it was in v3:**
- **Roster and reserve:** unchanged (v3 step 6). gpt-4.1-mini stays in reserve.
- **Frozen profiles:** unchanged. `experiments/harness/llm_uniformity.json` is byte-identical to v3 (table below), so v3's profile table, the manifest digests and `expected_service_aliases` all stand.
- **The policy pin:** unchanged (below).
- **`sampling_standard`:** unchanged. The spending rule is not part of it.

**One follow-up on our side, after your v14 branch merges.** `tests/test_manifest_preflight.py` asserts `experiment1_v13.json` in two places: the real pricing check's configuration, and `PPC.config_path()`. Once `ac_sim.py` names v14, those two literals move to v14. The file is a harness test, not a pinned file.

## Pinned files (`HARNESS_FILES`, the snapshots and the production package)

The hashes were computed with `git show 2c66a50:<path> | shasum -a 256`. The last column compares each file with the `harness-a12-v3` tag (`8778721`): **40 unchanged, 1 changed, 0 new.**

The one change is `experiments/agenticcapital_production/llm_runner.py`:
- v3: `ec99ac04f3086ac2514507052e5922e9f450da87c86254ee37c1b7ba876d3d79`;
- v4: `726e378e2e775fb1434fb8178b9d655408c0451b5203ff2439ae09f85805f1d6`.

| File | sha256 | vs `harness-a12-v3` |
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
| `augment/backends/openrouter.py` | `8bed407242520d86269082ca19603e7ed3726e464f65b8c0ed38df3a927152be` | unchanged |
| `augment/backends/reply.py` | `f0d38a73a13a40b4a2f815923ee3d03f4aa0e3e8755cc2132539be1305b0965c` | unchanged |
| `augment/backends/uniformity.py` | `514cb5364ea3ece201312b284a9c49b7c825be742dfe6cf70d2b9964c0db7355` | unchanged |
| `augment/backends/uniformity_manifest.py` | `0ea93825ad70192f6bb0f62ddc3345e3a7a88e9a5f890091ababd3a9364ad585` | unchanged |
| `experiments/harness/llm_uniformity.json` | `ac4f09b862ef17a782c0b8ca925e09bc2cb3f3f21e1086a3f9daef0217618270` | unchanged |
| `experiments/harness/uniformity_policy_pin.py` | `f61a903d34c57e624f6021e04d942f4be36aa58c55c7f5a30d445e5d7c0f7f2f` | unchanged |
| `augment/backends/snapshots/anthropic__claude-haiku-4.5.endpoints.json` | `355ce4744d114beab0dfa2ff3fa76d6ec6644e086500ef4f320f7d743ce78c89` | unchanged |
| `augment/backends/snapshots/google__gemini-2.5-flash-lite.endpoints.json` | `96f16313b3849f185aa62caa3cdff0f4553028abcc924d9d30231756e20f6a47` | unchanged |
| `augment/backends/snapshots/google__gemma-3-12b-it.endpoints.json` | `8531712d4972f5c8d1c9299cb0a0009d8c22cba9197d368907c9ecd748e02f56` | unchanged |
| `augment/backends/snapshots/google__gemma-3-27b-it.endpoints.json` | `029ddf1327e86abbd90c81640640f26ca09b27580f339cc61ebb11ae92239928` | unchanged |
| `augment/backends/snapshots/meta-llama__llama-3.1-8b-instruct.endpoints.json` | `a58d42ebd180d579dee32d2fdc03da13b8dcf5be0e93eec51490dcd4ea5e9dab` | unchanged |
| `augment/backends/snapshots/meta-llama__llama-3.3-70b-instruct.endpoints.json` | `231fde55e293d36100fa0013c56246680c5ac10381502e51424583ae787824d2` | unchanged |
| `augment/backends/snapshots/mistralai__mistral-nemo.endpoints.json` | `4d364aca1e763d6e4c04c2d21ed675da141f85d977a4b72640a2be018a6105a1` | unchanged |
| `augment/backends/snapshots/mistralai__mistral-small-3.2-24b-instruct.endpoints.json` | `c5a85b87cec8a271b5805ae9b9cdb59f7480efb515c1a6a54ff5ad54563aa3cd` | unchanged |
| `augment/backends/snapshots/openai__gpt-4.1-mini.endpoints.json` | `2692bf032cee3a2f50944f6a357322f245000ec259d912b159b9ec58df543169` | unchanged |
| `augment/backends/snapshots/openai__gpt-4o-mini.endpoints.json` | `382808cc8abf2cb40de9ae7d363a297530bbfc9ebfb446111857b3408c233cdb` | unchanged |
| `augment/backends/snapshots/openai__gpt-5-nano.endpoints.json` | `d3049c37a4e496bfdea1f8a1e1dbafb630d74a94e8f5abbbc28f89d371955afb` | unchanged |
| `augment/backends/snapshots/qwen__qwen-2.5-7b-instruct.endpoints.json` | `7e87ec7eaa4f98059452a69737efbc1014a7e79cc8ed3751e8c8abaac31d11ac` | unchanged |
| `augment/backends/snapshots/qwen__qwen3-14b.endpoints.json` | `0c9a477564b6b8aaf684460779bdb89b300a55ca8aaf0dbf1e14b5c828a258ef` | unchanged |
| `augment/backends/snapshots/qwen__qwen3-30b-a3b-instruct-2507.endpoints.json` | `1a3592605664c77baa42fcc25199f3ad2953c892b2341990a883d7283cfa6f73` | unchanged |
| `augment/backends/snapshots/typesafe__jev-1.13.endpoints.json` | `336e70842362460f58602e93988b647147c24444cb696fd37aede5e1968621b3` | unchanged |
| `experiments/agenticcapital_production/__init__.py` | `3bebd6f3ce0e31abc7e62442c93f3598390b9b34ae386b6b97de3cb5b9a5d915` | unchanged |
| `experiments/agenticcapital_production/calllog.py` | `6432b96d9baf2c93c72a979b313e81d687e19edf6d5a5b9523ea300db804d22a` | unchanged |
| `experiments/agenticcapital_production/conformance.py` | `f2808cdfbed05d235ac81f933db5ec1dc9865a78b4d7e246686a578b6fdc3550` | unchanged |
| `experiments/agenticcapital_production/decider.py` | `cd9e8a47e65916a86523411ac3bd6cdd1154a99d531a1c528fc1b63ec7c66261` | unchanged |
| `experiments/agenticcapital_production/failure_labels.py` | `b49f8b06500d5eda23efa7fe570e32566329b3fd4e866dbaf7fbbfa72a4d9806` | unchanged |
| `experiments/agenticcapital_production/identity.py` | `8d9d316554c4744d0b18decdbc0467057f7174a8ad2c489bee425ebe597005ff` | unchanged |
| `experiments/agenticcapital_production/journal.py` | `af3b8ae64c55943824dbd482aae1134c443f921cd81cd33fefab34cb0697eee5` | unchanged |
| `experiments/agenticcapital_production/llm_runner.py` | `726e378e2e775fb1434fb8178b9d655408c0451b5203ff2439ae09f85805f1d6` | changed |
| `experiments/agenticcapital_production/plans.py` | `ccb9e18a26bf622b7138336f234b56812ceb9ff8f4fbe9ec15b23dc86fcbfab2` | unchanged |
| `experiments/agenticcapital_production/service.py` | `809d3e442ffd1b078829d47f69bc8946300660930b8fff318baeac6cf72efe84` | unchanged |

The preflight files v4 adds or changes (`experiments/harness/production_pricing_check.py`, new, and `experiments/harness/manifest_preflight.py`) are not pinned. Neither is imported by the simulation or the production layer.

## Uniformity manifest and policy pin

- **The manifest is unchanged** (`llm_uniformity.json`, same hash as v3). Its 20 entries and their `params_digest` and `context_digest` are those of the v3 document.
- **The pin is unchanged:** `APPROVED_POLICY_SHA256 = 67183e9d827ab2e208d977ee3170626390693803b02bfadae0afb21ac5a0e632` (`experiments/harness/uniformity_policy_pin.py`, same hash as v3). All the approvals the v3 document lists stand.
- **The spending rule is not under the policy pin.** It lives in `llm_runner.py`, a pinned file, so the change shows as that file's new hash, not as a new policy hash.

## What changed in v4

**Why gemini stopped.** `recipe_from_tariff` requires every `TARIFF_ZERO` component (`request`, `image`, `web_search`, `audio`, `input_audio_cache`) to be 0, unless R28's `TARIFF_UNREACHABLE` lists it.
- **At v3 that list had only** `input_cache_write`, `input_cache_write_1h` and `web_search`.
- **gemini's pinned `google-ai-studio` tariff** (its frozen snapshot) prices:
  - `audio` at 3e-7;
  - `image` at 1e-7;
  - `input_audio_cache` at 3e-8 USD per token.

  It also prices `input_cache_write` and `web_search`, which v3's R28 already covered. So `pricing_for` refused it at the first of the three, `audio`.
- **The 4 October preflight could not catch this.** It never built the production recipe.

**The R28 modality extension** (`llm_runner.py`, `eb103b8`; docstring follow-up `2840f8c`):
- **`TARIFF_UNREACHABLE` gains** `audio`, `image` and `input_audio_cache`, under a new kind, `modality`. The existing entries keep their kinds: `cache` for the two cache-write prices, `search` for `web_search`.
- **`request_features` returns a third key, `modality`.** It is reachable when the sealed request could carry non-text input or ask for non-text output. That is the case if any of these holds:
  - a message whose content is not one plain string;
  - `tools`, `tool_choice` or `plugins`;
  - any of the keys `modalities`, `audio`, `input_audio`, `image_url`, `file`, `video_url` or `image_config`, anywhere in the settings or the prompt shape (`MODALITY_KEYS`);
  - a `type` of `image_url`, `input_audio`, `file`, `video_url`, `image`, `audio` or `video` at any depth (`MODALITY_PART_TYPES`).

  A text-only seal leaves `modality` unreachable, so the three prices are left out of the recipe. If a request could reach them, they count again under `TARIFF_ZERO`, so a nonzero price is refused.
- **`UNREACHABLE_USAGE_KEYS` gains `audio_tokens` and `image_tokens`.** The settlement guard halts the directory on a receipt that reports either with a nonzero value. Zero values and cache reads still don't halt.
  - **Source of the names:** OpenRouter's published OpenAPI schema (`https://openrouter.ai/openapi.json`, fetched 2026-10-05, sha256 `590a4ab70a459e529ce8a0266c57286327c25804fc1fe8ecfb6d6cd5c5001f1e`) and its usage-accounting page.
    - `audio_tokens`: `ChatUsage.prompt_tokens_details` and `completion_tokens_details`;
    - `image_tokens`: `completion_tokens_details` (image generation and batch usage) and `prompt_tokens_details` (embeddings and batch usage).
  - **No recorded receipt in the repository carries either field.** The names come from the schema alone. The schema has no separate usage field for audio-cache reads; `audio_tokens` covers audio.
- **`request` stays in `TARIFF_ZERO`.** A per-request price is not modal, so a nonzero one is still refused, for a text-only seal too.
- **Messages:** the accounting halt now reads "cache-write, web-search, audio or image usage … the sealed request cannot trigger". The `cost_unreported_r28` flag's comment names the modality surcharge.

**The preflight pricing check** (`e5fbb8b`, `2840f8c`):
- **`experiments/harness/production_pricing_check.py`** runs `llm_runner.pricing_for` over the frozen snapshots, offline, in a child process.
  - The child runs under `python -I`, from the repository root, with an environment of `PATH` and `LANG` only, so it has no key.
  - It refuses socket connections and new processes (including `os.system`, `popen`, `fork`, `spawn*`, `exec*` and `posix_spawn*`) before it imports the production layer.
  - It binds a stand-in simulation whose configuration is the real one: the file `ac_sim.py` names as `CONFIG_PATH`. So `backend_for`'s profile-key checks are the production ones.
  - Every refusal is reported as data.
- **`manifest_preflight.py`** runs the check by default, in the dry run and before `--live`.
  - **What it prices:** `PRICING_ROSTER`, the roster's five chat models and gpt-4.1-mini, at core and t0, plus every selected manifest entry. A test holds `PRICING_ROSTER` equal to the manifest's chat models not annotated as excluded, and each name to the configuration's roster sentence.
  - **It fails closed:** a refused recipe, a roster model without a manifest entry, a missing result or a failed child makes the dry run exit 2, and `--live` abort before the key is read.
  - **Options:** `--no-pricing-check` skips it in the dry run only, and is refused with `--live`. `--pricing-check` is a separate free, offline mode; with `--date` it writes the evidence below.

## What the extension does not do

**The usage-key halt can fire only if a receipt's metadata carries those keys.** The sealed chat backend (`augment/backends/openrouter.py`, `_parse`) copies only `prompt_tokens`, `completion_tokens`, `reasoning_tokens` and `cost` into the receipt's metadata.
- So, on the production path, the new `audio_tokens` and `image_tokens` keys are not seen. The same was already true of the cache-write and web-search keys in v3.
- **The working backstop is the existing halt** on a reported cost above its reservation. A modal surcharge appears in the provider's reported cost, and a cost above the reservation halts the directory as before.
- **A receipt settled without the provider's cost** (`tokens` or `reservation`) for a model with unreachable tariff components is flagged `cost_unreported_r28`, as in v3. It doesn't halt.

`@security` accepted this residual risk for gemini (2026-10-06T00:01:01Z, R28 modality extension at `2840f8c`): **CONDITIONAL PASS**, on three conditions. Status as of 2026-10-06 (`references/security-decisions.log.csv`, the conditions-verification row of that date): c1 and c3 met; c2 open until results are reported (tool: `experiments/harness/reconcile_r28.py`):
- **c1:** you approve the spending-rule change and re-pin (v14);
- **c2:** every receipt flagged `cost_unreported_r28` is reconciled against OpenRouter generation stats before results are reported;
- **c3:** the AC-G3 tag pins the reviewed commit (`2840f8c` or a later reviewed one).

Its advisory (non-blocking): also treat modality as reachable when the snapshot lists a non-text output modality. **This is not implemented.** Today reachability is judged from the sealed request alone.

The other two rows of the same time are **PASS**: the production pricing preflight (at `2840f8c`), and the 2026-10-05 pricing evidence.

## Evidence

- **Offline pricing check, 5 October** (`manifest_preflight.py --pricing-check --date 2026-10-05` at `e5fbb8b`; no key, no call, no ledger; committed in `395503e`):
  - **Files:** `experiments/harness/evidence/manifest_preflight_2026-10-05_pricing.{json,strings.md}`.
  - **Configuration:** `experiment1_v13.json`.
  - **Result: ok, 12 of 12 recipes build:** the six models (the roster's five chat models and gpt-4.1-mini) at core and t0.
    - Every recipe has `max_output_tokens` 8, `input_copies` 1 and `overhead_tokens` 64.

    | Model | Input (USD/Mtok) | Output (USD/Mtok) |
    |---|---|---|
    | gpt-4o-mini | 0.15 | 0.6 |
    | gemma-3-27b-it | 0.08 | 0.16 |
    | llama-3.3-70b-instruct | 0.1 | 0.32 |
    | gemini-2.5-flash-lite | 0.1 | 0.4 |
    | qwen3-30b-a3b-instruct-2507 | 0.1 | 0.3 |
    | gpt-4.1-mini (reserve) | 0.4 | 1.6 |

  - **gemini:** its audio, image and audio-cache prices are unreachable by its text-only seal.
  - **gpt-4.1-mini:** still passes, as Jim's letter promised. Its `web_search` price is unreachable, as in v3.
- **Against v3's `llm_runner.py`,** the same check reports `REFUSED gemini-2.5-flash-lite/core|t0: ValueError: the pinned endpoint charges a audio price the reservation does not cover`, and the dry run aborts. The new gemini test in `test_pipeline.py` fails at `8778721` with the same error.
- **`@security`** re-ran the check, without writing, at `2840f8c`: 12 of 12 recipes build.
- **No live preflight or drift check** was run for v4. No profile, snapshot or manifest entry changed, so the 4 October live preflight and drift check still describe the endpoints.

## Tests at `2c66a50`

All runs were offline, with no key (`env -u OPENROUTER_API_KEY`).

| Suite | Result |
|---|---|
| `sim/test_pipeline.py` | 79/79 |
| `analysis/test_analysis.py` | 33/33 |
| `sim/test_ac_sim.py` | 56/57 |
| `tests/test_manifest_preflight.py` | 108 passed |

- **`test_pipeline.py`:** 78 as before, plus 1 new, `test_v4_r28_modality_gemini_s_recipe_and_the_audio_and_image_guard`. It covers:
  - gemini's recipe at core and t0;
  - nine reachable-modality requests, each refused;
  - each of the three prices on its own;
  - the per-request price;
  - the halt on nonzero audio or image usage, and no halt on zero values or cache reads.

  One line of the existing R28 test changed: its `request_features` equality now includes `'modality': False`.
- **`test_ac_sim.py`:** the 1 failure is `test_the_pinned_harness_includes_the_backends_and_their_snapshots`. It asserts the hard-coded v3 commit `8778721`, and passes after your v14 re-pin (step 3 above).
- **How the suites were run:** the simulation's checkout guard requires the nested clone's head to be the declared commit. So the three science suites ran on a scratch copy of `2c66a50`, with the copy's own commit as `harness.commit`. That is why the pin literal is the one failure in `test_ac_sim.py`.
