# Re-pin manifest — `harness-a12-v5` (final)

- **For:** Kevin Vallier (simulation) · **Date:** 2026-10-06 · **Plan:** `tmp/by-week/2026-W41/harness-a12-v5-endpoints.plan.md` (gitignored)
- **Tag:** `harness-a12-v5` → the commit that finalises this document. All 41 pinned hashes (table below) are re-verified at that commit before the tag.
- **STATUS: FINAL.**
  - **Kevin confirmed gemma's `min_p` basis and asked for the tag** (6 Oct 2026; verbatim in `kevin-reply-2026-10-06-v5-gemma-basis.md`). The parameter exists at Parasail, OpenRouter doesn't forward it, and vLLM's documented default of 0 applies: a known value equal to the standard under Part A's main rule. Spec v3.4 records this basis with its two caveats.
  - **Jim approved the tag (AC-G3)** on 6 Oct 2026 in a Claude Code session, in his words: *"Proceed according to kevin's response"*.
  - **`@code-hygiene`:** CONDITIONAL PASS, all five advisories applied (`9082ccd`).
  - **`@security`:** condition (2) of the policy-pin review (Kevin's answer) is recorded. The 41 pinned hashes were re-verified at the tag commit before the tag.
- **Why there is a v5.**
  - DeepInfra failed 62% and 67% of gemma's v4 screen calls, with every call failing from midnight to about 4:30 AM on 6 October.
  - It failed 10% of llama's calls at temperature 0, and returned HTTP 429 to both models' preflight calls on 4 October.
  - Jim proposed the move in `reply-to-kevin-2026-10-06-status.md` §2. Kevin approved it in §6 of `kevin-status-and-questions-2026-10-06.md` (`e30027e`, merged in PR #30).
- **Hashes computed at** `c0ed58d`, the branch head (`ac-harness-a12-v5`, over base `73d52cc`).
- **Replaces** `harness-a12-v4` (`f3e034f`) for Experiment 1 from configuration v15.

**The plan, in brief.** v5 changes three things:
- **gemma-3-27b-it:** moves from `deepinfra/fp8` to **`parasail/fp8`**.
- **llama-3.3-70b-instruct:** moves from `deepinfra/turbo` to **`akashml/fp8`**.
- **qwen3-30b-a3b-instruct-2507:** marked excluded, since it left the roster (§6 item 2).

The production package, the backends, R28 and the spending rule are byte-identical to v4.

**The commits on `ac-harness-a12-v5`:**

| Commit | What |
|---|---|
| `007e58f` | The move. Fresh snapshots for both models; manifest `models[10-13]`; `provider_fixed` (the reasoning rows moved, two `min_p` rows added); the policy pin; tests; the probe and documentation evidence; the `@security` rows |
| `e373bc8` | qwen marked excluded: its manifest notes begin "excluded", and the preflight's `PRICING_ROSTER` drops it |
| `18a7dd4` | This document (first version) |
| `c0ed58d` | gemma's manifest note: the final temperature-0 failure rate, 67% |
| `9082ccd` | `@code-hygiene` advisories (tests and `manifest_preflight.py` comments; no pinned file) and this document's revision after the conflict audit |

## What you do (one re-pin, to v15)

1. Write `config/experiment1_v15.json` from v14.
   - **`harness`:** `tag` `harness-a12-v5` and `commit`, the full hash of the tag.
   - **`version`:** it must name the five roster models (gpt-4o-mini, gemma-3-27b-it, Jev, llama-3.3-70b-instruct, gemini-2.5-flash-lite) and say "gpt-4.1-mini in reserve". The harness test that holds the preflight's roster to the configuration reads it. qwen may be named as excluded.
   - **`sampling_standard`:** add the new provider-fixed rows:
     - AkashML's `min_p` (llama), under the absent-sampler rule;
     - Parasail's `min_p` (gemma), on vLLM's documented default 0.0 (see below).
   - **`expected_service_aliases`:** none needed. The probe saw "Parasail" and "AkashML" reported exactly as the snapshots name them.
   - **llama's allocation:** recompute it by C4's rule.
     - At AkashML's $0.20 / $0.52 per million, llama's "twice ZI-C's spread" figure is about $197 (950.6 million input tokens × $0.20, plus 1,706,684 calls × 8 output tokens × $0.52, per million), up from $99. C4's rule (× 1.5, rounded up to $50) gives **$300**, up from $150.
     - gemma stays at **$150** by the same rule: its input price is unchanged ($0.08), and its output price ($0.45, up from $0.16) hardly matters at 8 tokens or fewer.
     - These are estimates from C1 and C2. The pilot measures the real cost.
     - Kevin noted both (6 Oct): with qwen's $150 released, the five allocations still total $1,000 ($250 + $150 + $100 + $300 + $200).
2. In `sim/ac_sim.py`, set `CONFIG_PATH` to `config/experiment1_v15.json`. Keep the line's form; the preflight's pricing check reads the file name from it.
3. Update the pin literal in `sim/test_ac_sim.py` (`S.CODE_ID['harness_commit']`) and the README clone line.
4. Update the nested clone: `git -C baseAgent fetch --tags && git -C baseAgent checkout --detach harness-a12-v5`.
5. Rerun the controls, re-freeze the analysis (archiving the v14 freeze with its reason), and regenerate the comparator block.
6. **Before any v15 screen**, the spec (Part A v3.4, Parts B to D v0.13):
   - **as you committed in §6, item 2:** qwen's removal recorded as a roster change, and "every roster model is screened again" in Part A and Parts B to D;
   - **recommended, so the spec carries what §6 agreed:** the contingency (§6 item 2), the 5% infrastructure-failure rule (§6 item 1), this document referenced, and Parasail and AkashML in the slot table and C2/C3.
7. Then screen **every roster model** at both temperatures. The v4 screens are void.
   - The written rule applies (§6 item 1): an endpoint with more than 5% infrastructure failures in its v15 screen, or in the pilot, is reported to you and Jim before anything more runs on it.

**One follow-up on our side, after your v15 branch merges.** `tests/test_manifest_preflight.py` asserts `experiment1_v14.json` in three places: `_priced`'s default, the real pricing check's configuration, and `PPC.config_path()`. They move to v15 once `ac_sim.py` names it. That file is a harness test, not a pinned file.

## gemma's `min_p`: a different basis from the one you approved

Your §6, item 1: "min_p is recorded under the absent-sampler rule once both providers' documentation is checked". The check found the following.

- **AkashML (llama):** its chat-completion reference has no `min_p`, so the absent-sampler rule applies as you approved.
- **Parasail (gemma):** its Parameters page says "Parasail supports all parameters that vLLM supports".
  - vLLM documents `min_p: float = 0.0`, "Set to 0 to disable this".
  - So `min_p` **is** a Parasail setting. It is not absent, and the absent-sampler rule does not literally apply.
  - The `parasail/fp8` endpoint lists no `min_p`, so OpenRouter does not forward it, and vLLM's documented default applies.
  - That default is 0, the standard's off.
  - **Two caveats.** The vLLM page is the `latest` documentation, not a pinned version. And the basis assumes Parasail runs vLLM's defaults, which its page implies but does not state for this deployment.
  - The row therefore rests on Part A's main rule: a known value, documented, equal to the standard. Jim approved this basis as operator.
- **The outcome is the same; only the basis differs.** Kevin confirmed this basis on 6 October (`kevin-reply-2026-10-06-v5-gemma-basis.md`).
- **One note for review on AkashML:** its reference also lists no `top_k`.
  - The endpoint lists `top_k`, so the profile sends `top_k: 0` and OpenRouter forwards it.
  - Whether AkashML applies 0 or ignores a parameter it lacks, the result is the standard's off.

Verbatim excerpts, URLs and page hashes: `experiments/harness/evidence/provider_docs_2026-10-06_harness-a12-v5.md`.

## The probe (capped, live; `@security` cleared)

| Model | Endpoint | Reported provider | Reported model | Calls (core, t0) | First-attempt HTTP 200 | Reasoning tokens | `reasoning_present` |
|---|---|---|---|---|---|---|---|
| gemma-3-27b-it | `parasail/fp8` | Parasail | `google/gemma-3-27b-it` | 2, 2 | 4 of 4 | 0 | false |
| llama-3.3-70b-instruct | `akashml/fp8` | AkashML | `meta-llama/llama-3.3-70b-instruct` | 2, 2 | 4 of 4 | 0 | false |

- **Spend:** $0.00073, from a fresh ledger. Earlier AC-G2 spend is unknown, because no ledger was left on disk.
- **Evidence:** `experiments/harness/evidence/manifest_preflight_2026-10-06_{core,t0}_probe.{json.gz,strings.md}`.
- **A few calls are no test of capacity.** Your v15 screens are the real test of the new endpoints.

## Uniformity manifest and policy pin

- **`check_manifest`** with the new pin: ok, 0 failures, 20 entries.
- **The new digests**, rebuilt offline by `check_manifest`:

  | Entry | `params_digest` | `context_digest` |
  |---|---|---|
  | gemma-3-27b-it/core | `d7e02ca89ae6a9520662447250f181c4c3c5d07159d6270af73d3881456f1ae5` | `2f281d379dea9cd9de7a873f8c740390385a16519f72a75107ceb7cd484a520a` |
  | gemma-3-27b-it/t0 | `1a1573cc2bfb4643704e50dff5a806222fcba9fd266bba3367a3a7f024780445` | `2f281d379dea9cd9de7a873f8c740390385a16519f72a75107ceb7cd484a520a` |
  | llama-3.3-70b-instruct/core | `8243f485f11b86a02f3ba5569ef1e6506a4d36a82aa0ba88be2a80fcdcc72f6a` | `e00f0c7b1cceb81aea499690797d8f4e19683a5c36e3fe7f2b6eb0428cbd8ce2` |
  | llama-3.3-70b-instruct/t0 | `abc17bd4945d52e8d8f9c51024351e30c7fb17acb48eb15724beebab033931d2` | `e00f0c7b1cceb81aea499690797d8f4e19683a5c36e3fe7f2b6eb0428cbd8ce2` |

- **`APPROVED_POLICY_SHA256`:** `67183e9d827ab2e208d977ee3170626390693803b02bfadae0afb21ac5a0e632` becomes `ae8c507059feffd38839655f4b03366b6fe0493676de26f204c2aa784f76f5bc`.
  - Only `provider_fixed` changed. `allowed_exceptions`, `reasoning_reporting` and `policy_exceptions` are byte-identical to v4. No exception was added or widened.
  - Approved by Jim as operator. `@security` reviewed all three blocks before the commit: a CONDITIONAL PASS (the security log, 6 Oct 2026). Its condition (2), Kevin's answer on gemma's basis, is met (6 Oct 2026).
- **The two stale notes the v4 document flagged are corrected:**
  - the manifest's top-level note on the pin;
  - the pin's docstring now lists your AC-G1 item 1 approvals and records the AC-G1b window as closed.
- **Parasail and AkashML have no `reasoning_reporting` rows.** So a missing reasoning count halts, which is the strict default. Both reported the count on every probe call.

## Pinned files (`HARNESS_FILES`, the snapshots and the production package)

| File | sha256 at `c0ed58d` | vs `harness-a12-v4` |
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
| `experiments/harness/llm_uniformity.json` | `94f755beec17bec40a4f8a7757d525abe21cb93a53a8d498fff9daefa0c34da1` | **changed** |
| `experiments/harness/uniformity_policy_pin.py` | `6252a5b8ed983033e717c702e687fea64f16788f54dc74936aeccbe8fa8b0493` | **changed** |
| `augment/backends/snapshots/anthropic__claude-haiku-4.5.endpoints.json` | `355ce4744d114beab0dfa2ff3fa76d6ec6644e086500ef4f320f7d743ce78c89` | unchanged |
| `augment/backends/snapshots/google__gemini-2.5-flash-lite.endpoints.json` | `96f16313b3849f185aa62caa3cdff0f4553028abcc924d9d30231756e20f6a47` | unchanged |
| `augment/backends/snapshots/google__gemma-3-12b-it.endpoints.json` | `8531712d4972f5c8d1c9299cb0a0009d8c22cba9197d368907c9ecd748e02f56` | unchanged |
| `augment/backends/snapshots/google__gemma-3-27b-it.endpoints.json` | `cfafa040a374c1e358179fac03a54432e4b5f3436fed6d1ce9cbe860010bd3d0` | **changed** |
| `augment/backends/snapshots/meta-llama__llama-3.1-8b-instruct.endpoints.json` | `a58d42ebd180d579dee32d2fdc03da13b8dcf5be0e93eec51490dcd4ea5e9dab` | unchanged |
| `augment/backends/snapshots/meta-llama__llama-3.3-70b-instruct.endpoints.json` | `43cd9729374d6f60522ec9eca4413565f14b404dcb162d9da9a6874be1ae3d7a` | **changed** |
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
| `experiments/agenticcapital_production/llm_runner.py` | `726e378e2e775fb1434fb8178b9d655408c0451b5203ff2439ae09f85805f1d6` | unchanged |
| `experiments/agenticcapital_production/plans.py` | `ccb9e18a26bf622b7138336f234b56812ceb9ff8f4fbe9ec15b23dc86fcbfab2` | unchanged |
| `experiments/agenticcapital_production/service.py` | `809d3e442ffd1b078829d47f69bc8946300660930b8fff318baeac6cf72efe84` | unchanged |

## Tests at `c0ed58d`

- `tests/test_k1_manifest.py`, `test_manifest_preflight.py`, `test_k1_uniformity.py`, `test_k2_preflight.py` and `test_openrouter_backend.py`: 400 pass at `c0ed58d` (412 with `test_reconcile_r28.py`). (The security log's 412, at `007e58f`, also counted the 12 tests of `test_reconcile_r28.py`.)
  - The record tests follow the new roster.
  - New: `test_v5_endpoint_rows`.
  - `test_an_absent_sampler_row_is_needed` now also covers the two new `min_p` rows.
- **The full suite** (`tests/`, at `e373bc8`; `c0ed58d` changes only a manifest note): 1,574 passed, 45 skipped, and 3 failures, all unrelated. They are the scikit-learn sugarscape tests, and scikit-learn is not installed in the interpreter used.
- **The simulation's own tests** (`Projects/AgenticCapital/experiment1/sim/`) run against the pinned nested clone. They change with your re-pin.
