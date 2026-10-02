# Re-pin manifest — `harness-a12-v2` (final)

- **For:** Kevin Vallier (simulation) · **Date:** 2026-10-01 · **Plan:** K13 step 5 (K5)
- **Tag:** `harness-a12-v2` → the commit containing this file. Prepared at `d6a1512`; cut on 2026-10-02, after Kevin
  approved the K13 items without edits (Part A v3.0, item 14). Every pinned file below was re-verified at the tagged
  commit (35 of 35).
- **Replaces** the interim pins `ac-k9-test-pin` (35af68a), `ac-k12-test-pin` (4112786) and `ac-k13-test-pin` (d458a43).

## What you do (one re-pin, to v12)

1. In `sim/ac_sim.py`, set `CONFIG_PATH` to `config/experiment1_v12.json`.
2. In `experiment1_v12.json`, set `harness.commit` to the full hash of `harness-a12-v2`, and `harness.tag` to `harness-a12-v2`.
3. Update the pin literal in `sim/test_ac_sim.py` and the README clone line.
4. Update the nested clone: `git -C baseAgent fetch --tags && git -C baseAgent checkout --detach harness-a12-v2`.
5. Rerun the controls. Re-freeze the analysis, whose hash changed in K13. Then run the screens at both temperatures.

Every chat model's profile in the manifest passes v12's required-key and declared-key checks; a K13 test checks this.

**Live drift check (2026-10-01):** none of the seven roster models shows blocking drift. gemma and mistral-nemo have advisory price or status changes only. The only blocking drift is on gpt-5-nano, which is not in the roster.

**Final drift check (2026-10-02, before the tag):** 7 snapshots, 0 blocking. Two advisories, both on gemma-3-27b: status changes at `nebius/fp8` and `novita/bf16`, neither of which is the pinned endpoint (`deepinfra/fp8`).

## Pinned files at the tag (`HARNESS_FILES`, the snapshots and the production package)

| File | sha256 | vs `harness-a12-v1` |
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
| `augment/backends/openrouter.py` | `9251fe331ac36586ba1a774fe6d2cbfc586652e1917da40a956f11876a5eb515` | changed |
| `augment/backends/reply.py` | `f0d38a73a13a40b4a2f815923ee3d03f4aa0e3e8755cc2132539be1305b0965c` | unchanged |
| `augment/backends/uniformity.py` | `514cb5364ea3ece201312b284a9c49b7c825be742dfe6cf70d2b9964c0db7355` | new |
| `augment/backends/uniformity_manifest.py` | `d1a04c4bd529ac5ca9cfa370705508f4933816e9db3aebaee7bc308c6efb9658` | new |
| `experiments/harness/llm_uniformity.json` | `7614832dc51fd76b02c793cae6efd0ba7744dd801e38432d981d810d48ce8f0a` | new |
| `experiments/harness/uniformity_policy_pin.py` | `e96edd550edb3d2b45d87bfcc4b08f7e366087215848116569f0b6c8bba7f192` | new |
| `augment/backends/snapshots/anthropic__claude-haiku-4.5.endpoints.json` | `355ce4744d114beab0dfa2ff3fa76d6ec6644e086500ef4f320f7d743ce78c89` | new |
| `augment/backends/snapshots/google__gemma-3-27b-it.endpoints.json` | `029ddf1327e86abbd90c81640640f26ca09b27580f339cc61ebb11ae92239928` | new |
| `augment/backends/snapshots/meta-llama__llama-3.1-8b-instruct.endpoints.json` | `a58d42ebd180d579dee32d2fdc03da13b8dcf5be0e93eec51490dcd4ea5e9dab` | unchanged |
| `augment/backends/snapshots/mistralai__mistral-nemo.endpoints.json` | `4d364aca1e763d6e4c04c2d21ed675da141f85d977a4b72640a2be018a6105a1` | new |
| `augment/backends/snapshots/mistralai__mistral-small-3.2-24b-instruct.endpoints.json` | `c5a85b87cec8a271b5805ae9b9cdb59f7480efb515c1a6a54ff5ad54563aa3cd` | new |
| `augment/backends/snapshots/openai__gpt-4o-mini.endpoints.json` | `382808cc8abf2cb40de9ae7d363a297530bbfc9ebfb446111857b3408c233cdb` | new |
| `augment/backends/snapshots/openai__gpt-5-nano.endpoints.json` | `d3049c37a4e496bfdea1f8a1e1dbafb630d74a94e8f5abbbc28f89d371955afb` | new |
| `augment/backends/snapshots/qwen__qwen-2.5-7b-instruct.endpoints.json` | `7e87ec7eaa4f98059452a69737efbc1014a7e79cc8ed3751e8c8abaac31d11ac` | new |
| `augment/backends/snapshots/qwen__qwen3-14b.endpoints.json` | `0c9a477564b6b8aaf684460779bdb89b300a55ca8aaf0dbf1e14b5c828a258ef` | new |
| `augment/backends/snapshots/typesafe__jev-1.13.endpoints.json` | `336e70842362460f58602e93988b647147c24444cb696fd37aede5e1968621b3` | unchanged |
| `experiments/agenticcapital_production/__init__.py` | `3bebd6f3ce0e31abc7e62442c93f3598390b9b34ae386b6b97de3cb5b9a5d915` | new |
| `experiments/agenticcapital_production/calllog.py` | `b80f4ca6b0231db4a901b0b28e174090a2c80e4e05176362877550721cc672e8` | new |
| `experiments/agenticcapital_production/conformance.py` | `1bda369534f837301c12bdca3487b844dea810b83f1185173c7a4f59c3e7c9d4` | new |
| `experiments/agenticcapital_production/decider.py` | `5482787d91e2888b82fd9aa2b2aeb72e2e577e9e6b7c90fad957572f9c9842c9` | new |
| `experiments/agenticcapital_production/identity.py` | `8d9d316554c4744d0b18decdbc0467057f7174a8ad2c489bee425ebe597005ff` | new |
| `experiments/agenticcapital_production/journal.py` | `af3b8ae64c55943824dbd482aae1134c443f921cd81cd33fefab34cb0697eee5` | new |
| `experiments/agenticcapital_production/llm_runner.py` | `6b4687729119396d725a0b5f15c3c7fca77a3b5a2e50595531da1f51396771fd` | new |
| `experiments/agenticcapital_production/plans.py` | `ccb9e18a26bf622b7138336f234b56812ceb9ff8f4fbe9ec15b23dc86fcbfab2` | new |
| `experiments/agenticcapital_production/service.py` | `809d3e442ffd1b078829d47f69bc8946300660930b8fff318baeac6cf72efe84` | new |

## Uniformity manifest entries (digests)

| Model | Condition | Endpoint | params_digest | context_digest |
|---|---|---|---|---|
| llama-3.1-8b | core | `deepinfra/fp8` | `fe6818559df6556b…` | `92c2b0420651b0d1…` |
| llama-3.1-8b | t0 | `deepinfra/fp8` | `838e2ddc7495da0f…` | `92c2b0420651b0d1…` |
| mistral-nemo | core | `deepinfra/fp8` | `01c1bd7fa0ff5bc2…` | `2116fb9186ebf379…` |
| mistral-nemo | t0 | `deepinfra/fp8` | `a655e2a2444ebfd2…` | `2116fb9186ebf379…` |
| mistral-small-3.2-24b-instruct | core | `deepinfra/fp8` | `fd8e2b5b9ecaa697…` | `3d11760d89a87fea…` |
| mistral-small-3.2-24b-instruct | t0 | `deepinfra/fp8` | `c9dec3cc3d350108…` | `3d11760d89a87fea…` |
| gpt-4o-mini | core | `openai` | `dff53ea1edc8dd6e…` | `bcdb04ae5335b6af…` |
| gpt-4o-mini | t0 | `openai` | `023e4d57b00c7354…` | `bcdb04ae5335b6af…` |
| claude-haiku-4.5 | core | `amazon-bedrock/global` | `dde0724eed75fcd5…` | `d869d5d2cd71e056…` |
| claude-haiku-4.5 | t0 | `amazon-bedrock/global` | `e63c2904ced12f3b…` | `d869d5d2cd71e056…` |
| gemma-3-27b-it | core | `deepinfra/fp8` | `c17affde3069b098…` | `d32ec466c838c2d4…` |
| gemma-3-27b-it | t0 | `deepinfra/fp8` | `4b18e80864ff6cdf…` | `d32ec466c838c2d4…` |

Jev (`typesafe/jev-1.13`) is a declared condition outside the manifest; its identity is recorded at its screen.

## Items in this tag and their approvals (see the breadcrumbs)

- **R28:** the haiku Bedrock tariff rule. Approved by you on 1 October.
- **K13**, approved by you without edits (recorded in Part A v3.0, item 14):
  - the T=0 robustness entry point (`run_robustness`);
  - the plan reserve, with its 1.25 margin (`T0_COST_MARGIN`);
  - `close_t0_screen`, for a T=0 screen stopped by infrastructure;
  - the analysis change (T=0 runs are checked against the t0 profile recorded at their screen).

  See `kevin-2026-09-30/K13-revision-breadcrumbs.md`.
