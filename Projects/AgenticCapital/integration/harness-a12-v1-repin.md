# Re-pin manifest — `harness-a12-v1`

- **For:** Kevin Vallier (simulation) · **Date:** 2026-09-29 · **Plan:** P2
- **Tag:** `harness-a12-v1` → commit **`06fdbc7900469e0487fe11ba0a02aab29445a6e4`**
- **Nothing here is done for you.** Re-pinning is your decision (P0 packet §B) and changes your `CODE_ID`.

## What the tag adds for Experiment 1 (spec §A12 items 1–6)

1. A backend per model reachable only through `CapabilityManager`: `augment/backends/openrouter.py`
   (`ChatBackend`, `JevBackend`), built from a frozen profile and checked against it before any call
   (unknown profile keys and unsupported parameters fail closed; provider pinned with fallbacks off).
2. `Ask.meta`: a JSON-plain dict — `provider` (served), `provider_requested`, `model` (verbatim; Jev's is dated),
   `system_fingerprint`, `prompt_tokens`, `completion_tokens`, `reasoning_tokens`, `cost` (omitted when the
   provider reports none, so your `_settled_cost` falls back rather than crashing), `request_bytes`,
   `generation_id`; Jev adds `distribution`, `draw` (the API's argmax — it samples nothing) and `confidence`.
   `latency_ms` is not in `meta` (your receipts already record latency outside it).
3. Provider pinned in the profile, fallbacks off (verified live: a request pinned to a provider that does not
   serve the model returns HTTP 404).
4. Temperature is sent only when the profile gives one (`0.0` is sent; `None` omits it).
5. Jev: `state` = your whole prompt, `instructions` = the profile's fixed `jev_instruction`, `criteria` = your
   options (your proposal; B1 item 2 lists it as Jim's decision).
6. Registry: `prompt_regime` column with "induced value, Tier A" / "induced value, Tier B" rows.

Evidence: offline compat check against your real `MediatedClient`, `Journal`, `finalize_journal`,
`replay_run`, `Coordinator.settle` and `after_receipt` — PASS (562 receipts each for chat and Jev);
live preflight — PASS (`experiments/harness/evidence/a12_preflight_2026-09-29.json`).

## Pinned files at the tag (sha256)

| File | sha256 at `harness-a12-v1` | vs `7cc1600` |
|---|---|---|
| `models/zi_traders.py` | `9f81192c3b3b723475218b8a8c2a4ce4c5c5f1b85526d33c74ed0fae05b74364` | unchanged |
| `augment/llm_choice.py` | `f319bfcef3e745ef26f0d86b6f994ea171262c094fd4092d41709252b06017c9` | unchanged |
| `augment/manager.py` | `e40bd43112ee8cec492c3467c6fdc0adbb9fddc8e560a78f6b3bd971216e6545` | CHANGED (additive: Ask.meta) |
| `augment/caveat.py` | `e249092aa649bfcb232d93aee2e2d48f838f51c88b155ebfb468293d6c733d8b` | unchanged |
| `augment/harness.py` | `07995ad9dfd3d8d300d70f78bae98a0f93c3f9bd7c9310cfb7ccb0f423f5a22f` | unchanged |
| `baseagent/agent.py` | `5d3ae32460d774b3130f7e57445e32b91249beaef764b6e2634484eb6e40f296` | unchanged |
| `baseagent/capability.py` | `08e129e0cbcd1ae7268710545ce4182270b17db38be390225861f47c6181c707` | unchanged |
| `baseagent/model.py` | `725a60661ff10d3b070c6035ac6cd5999d3479cbd34fd5dee0372a8242d5aec5` | unchanged |
| `baseagent/scheduler.py` | `4aa3175d609673da15dde3820556a8bc8880e968edc64530b784aeaf07ca9dd9` | unchanged |

Proposed additions to `HARNESS_FILES` (so a local edit to the backend fails your dirty check):

| File | sha256 |
|---|---|
| `augment/backends/openrouter.py` | `f445aabe43ae9be429020a2ef0c9c35fdb7125e30420d422539bcb416ea18877` |
| `augment/backends/reply.py` | `f0d38a73a13a40b4a2f815923ee3d03f4aa0e3e8755cc2132539be1305b0965c` |

## Re-pin procedure (if you choose to)

1. In your nested harness checkout: `git fetch --tags && git checkout --detach harness-a12-v1`.
2. In `config/experiment1_v8.json`, set `harness.commit` to `06fdbc7900469e0487fe11ba0a02aab29445a6e4` (your check uses a prefix match; the full
   hash is safest). Optionally add the two files above to `HARNESS_FILES`.
3. This changes `CODE_ID` (the config hash is part of it), so `code_sha` changes and `analyze.py` rejects pilot
   or plan rows frozen under the old one. Re-pin **before** any screen, pilot or plan freeze, and re-freeze.
4. Journals recorded before the re-pin cannot be replayed or resumed under the new `CODE_ID`.

## Things to know

- An unreported served provider (`meta.provider = None`): on the first receipt your drift reader locks to
  `[None, model]` and halts at the next properly reported receipt; if it is never reported, the drift check
  never halts. OpenRouter omits the metadata on cache hits. (P0 decision.)
- When the provider reports no cost, your runner settles from tokens × price or the reservation, and
  `recorded_usage` reports that estimate as spend. (P0 decision.)
- Jev cannot be provider-pinned (the decisions API has no routing); your drift check still sees a change.
