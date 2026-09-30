# Memo (K8a): v11 received, decisions for your approval, and the production-layer seam

- **To:** Kevin Vallier · **Cc:** John Schuler · **From:** Jim (harness), drafted by the baseAgent harness work
- **Date:** 2026-09-30 · **Status:** FINAL DRAFT for Jim to review and send. Nothing has been sent.

Kevin,

Thank you for both letters, and for pushing v11. Holding round 8 makes sense: the design has been stable since
round 3, and what remains is production engineering, which I will take on (item 3 below). I have made the
decisions below so that the work can move. **Each one is provisional: approve it, or edit it, and I will
follow your edit.**

## 1. v11 is in

- Your branch `agentic-capital-experiment1-v11` (`251b39c`) is merged as-is into `main`, with your authorship
  kept (not yet pushed; it goes up with this memo).
- A security scan of all 178 files, including the 133 compressed results, found no credentials or machine
  data.
- Your 136 tests pass (57 + 53 + 26), run with no API key and no network, against `harness-a12-v1`.
- The key echoed in your round-7 Jev test is a fixture (`sk-or-test-…`), so nothing needs rotating.

## 2. Your four backend findings are fixed at the source

These are in `augment/backends/openrouter.py`, and each of your reproductions is now a regression test that
fails on `harness-a12-v1`:

- **Prices.** Every tariff component is checked. An absent, negative or non-finite price fails closed, and
  `endpoint_tariff()` returns the whole validated tariff.
- **Invalid usage.** A present but invalid usage field (for example `prompt_tokens: 1.5`, a string cost, or a
  NaN or negative cost) is left out and named in `meta["usage_invalid"]`.
- **Jev replies.** The choice, probabilities and confidence are checked against the options sent. A choice
  outside them gives an **empty reply** plus `meta["reply_invalid"]`, so your strict parser counts it as an
  unusable reply (no retries, no extra spend). A returned value never enters `meta`, the reply or an error
  message.
- **The profile** is deep-copied.

On well-formed replies, `meta` is unchanged except for two added digests (§3).

## 3. LLM parameters: one uniform set, sealed

I want every model's parameters to be uniform and provable. The rules:

- **One full parameter set, no deviations.** Every model is held to the same values. Where a provider does not
  let a parameter be set, its fixed value must be **known** (documented, or reported in the response) and must
  equal the standard. Otherwise the provider is not used.
- **Two recorded exceptions.** Claude (served through AWS Bedrock, which documents a `top_k` default) cannot be
  given a seed or `min_p`. gpt-4o-mini has no `top_k` or `min_p`; no OpenAI-hosted model has them. Both are
  recorded policy exceptions, not deviations.
- **Precision must match:** fp8 for the open-weights models.
- **Every backend seals its parameters.** What is sent is frozen when the backend is built and checked again
  before every call. Every reply's `meta` carries `params_digest` (what was sent) and `context_digest` (the
  snapshot, endpoint, precision and code). Both are constant within a run.
- **Our compatibility check, which drives your real `MediatedClient`, journal, replay and coordinator, still
  passes with the digests in `meta`**, including replay equality.

**Proposed standard** (provisional values):

| Parameter | Core cells | Temperature-0 extension |
|---|---|---|
| temperature | 1.0 | 0.0 |
| `top_p` | 1 | 1 |
| frequency and presence penalties | 0 | 0 |
| `top_k`, `min_p` | 0 (off) | 0 (off) |
| `max_tokens` | 8, as in your spec | 8, as in your spec |
| reasoning | none | none |
| seed | per call: H(run seed, agent id, period, call number), recorded on each receipt | same |

For haiku, Anthropic rejects `temperature` and `top_p` together. So haiku is sent `top_p: 1`, and its
documented temperature default of 1.0 applies.

## 4. The model roster (provisional; the conformance check has passed for every model listed)

| Slot | Model @ pinned endpoint | Change from your spec |
|---|---|---|
| open weights | llama-3.1-8b @ `deepinfra/fp8` | — |
| open weights | mistral-nemo @ `deepinfra/fp8` | pin chosen |
| open weights | mistral-small-3.2-24b @ `deepinfra/fp8` | **replaces qwen-2.5-7b.** Its only provider does not state its precision |
| ~~open weights~~ | ~~qwen3-14b @ `deepinfra/fp8`~~ | **tried and removed.** DeepInfra ignores "thinking off" for it (the preflight showed reasoning tokens on every call) |
| small closed | gpt-4o-mini @ `openai` | **replaces gpt-5-nano.** gpt-5-nano rejects `temperature` and `top_p`, has mandatory reasoning, and reasoning tokens eat the 8-token cap. gpt-4o-mini carries the `top_k`/`min_p` exception |
| frontier | claude-haiku-4.5 @ `amazon-bedrock/global` | kept; served via Bedrock, where `top_k` has a documented default (same price) |
| decisions-only | Jev-1.13 | unchanged; your instruction sentence is adopted |

Every model above has passed an upfront conformance check: its snapshot, its documentation and a small live
preflight, which cost $0.004. Every provider and model string matched what we expected, and no report went
missing on repeated, cache-prone calls. So I am not proposing any cap on missing model reports now; that stays
open if the screens show otherwise. The full evidence is in
`experiments/harness/evidence/k2_preflight_2026-09-30.*`.

## 5. Your other items

- **Item 7 (`run_period`): deferred.** Your driver in `sim/ac_sim.py` stays the one Experiment 1 uses. Its
  sha256 is recorded as the reference for a later adoption.
- **The unreported-provider rule: accepted as you wrote it.** Any cap on consecutive missing model reports will
  be proposed only after the preflight measures how often they go missing.
- **The Jev instruction:** your sentence is adopted.

## 6. The production layer: I will take it over, then converge it with the harness

This is your option 1. I will move the production layer into the harness as-is, with your 136 tests as the
acceptance gate. I will then replace its parts one at a time with the harness equivalents (the sealed
backends, the session checks, the receipt checker, the tariff), keeping every test green. You keep the
science.

A seam map is in `K9-production-science-seam.md`. It proposes five small changes on your side, **for your
approval:**

| ID | Change |
|---|---|
| K-a | The retry/journal/gate part of `decide_llm` (lines 571–616) moves behind one `decider.decide(...)` call. Rendering stays yours. |
| K-b | `CODE_ID` stops hashing the production modules at import time. It becomes {science, production, harness}. |
| K-c | `isinstance(run, S.Run)` in the runner becomes a `run.kind` attribute. |
| K-d | `analyze_directory` resolves the approved plan relative to the model directory, not by absolute path. |
| K-e | The analysis freeze keeps `service.py`, or points to its new location. |

**Timing.** The move and the convergence should land **before** the next harness tag and before any screen.
There are no paid records yet, so doing it now costs nothing. Doing it later would force a new cohort. You
will re-pin and re-freeze once, after that tag.

## 7. What I need from you

1. Approve or edit the decisions in §3–§6 (a reply saying "approved" or listing edits is enough).
2. Approve or edit K-a to K-e.
3. Optionally, the exact inputs from your round-6/7 reproductions, so the regression tests use them verbatim.

Best,
Jim
