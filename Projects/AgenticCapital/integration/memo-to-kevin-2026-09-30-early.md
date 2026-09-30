# Memo (K8a): v11 received, decisions for your approval, and the production-layer seam

- **To:** Kevin Vallier · **Cc:** John Schuler · **From:** Jim (harness), drafted by the baseAgent harness work
- **Date:** 2026-09-30 · **Status:** final; sent by Jim with the cover message of the same date.

Kevin,

Thank you for both letters, and for pushing v11. Holding round 8 makes sense: the design has been stable since
round 3, and what remains is production engineering, which I will take on (item 3 below). I have made the
decisions below so that the work can move. **Each one is provisional: approve it, or edit it, and I will
follow your edit.**

## 1. v11 is in

- Your branch `agentic-capital-experiment1-v11` (`251b39c`) is merged as-is into `main`, with your authorship
  kept. All of the work described here is on `main`. Anything you want changed can be changed from there.
- A security scan of all 178 files, including the 133 compressed results, found no credentials or machine
  data.
- Your 136 tests pass (57 + 53 + 26), run with no API key and no network, against `harness-a12-v1`.
- The key echoed in your round-7 Jev test is a fixture (`sk-or-test-…`), so nothing needs rotating.

## 2. Your four backend findings are fixed at the source

These are in `augment/backends/openrouter.py`. Each finding now has regression tests, written from your
letters' descriptions, that fail on `harness-a12-v1` and pass now:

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

I propose that every model's parameters be uniform and provable. The proposed rules (provisional, like everything
here):

- **One full parameter set, no deviations.** Every model is held to the same values. Where a provider does not
  let a parameter be set, its fixed value must be **known** (documented, or reported in the response) and must
  equal the standard. Otherwise the provider is not used.
- **Policy exceptions I have approved provisionally (yours to accept or reject):**
  - Claude (served through AWS Bedrock, which documents a `top_k` default) cannot be given a seed or `min_p`.
  - gpt-4o-mini has no `top_k` or `min_p`; no OpenAI-hosted model has them.
  - In the temperature-0 cell only, haiku is sent temperature 0 without `top_p` (see below), so it runs at
    Bedrock's documented `top_p` default of 0.999.
- **Precision must match:** fp8 for the open-weights models.
- **Every backend seals its parameters.** What is sent is frozen when the backend is built and checked again
  before every call. Every reply's `meta` carries `params_digest` (what was sent) and `context_digest` (the
  snapshot, endpoint, precision and code). Both are constant within a run.
- **Our compatibility check, which drives your real `MediatedClient`, journal, replay and coordinator, still
  passes with the digests in `meta`**, including replay equality.
- **What this changes in your pre-registration:**
  - `top_p`, the two penalties, `top_k`, `min_p` and the seed become **new keys in your `profile_keys`**.
  - The seed needs your production layer (which I take over, §6) to supply each call's identity: agent id,
    period and call number. A resumed run rebuilds the call number from the journal.
  - Seeds are best-effort. OpenAI does not guarantee determinism (gpt-4o-mini reported two
    `system_fingerprint` values in four calls), and Bedrock takes no seed at all.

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

Temperature 1.0 (core) and the 8-token cap are the values your spec (Parts B–D) states. Anthropic rejects
`temperature` and `top_p` together, which affects haiku in two ways:
- **Core cells:** haiku is sent `top_p: 1` alone, and its documented temperature default of 1.0 applies.
- **Temperature-0 cell:** haiku is sent temperature 0 alone, under the `top_p` exception above.

## 4. The model roster (provisional; each chat model has passed a small conformance preflight)

| Slot | Model @ pinned endpoint | Change to your spec's candidate list |
|---|---|---|
| open weights | llama-3.1-8b @ `deepinfra/fp8` | — |
| open weights | mistral-nemo @ `deepinfra/fp8` | pin chosen |
| open weights | mistral-small-3.2-24b @ `deepinfra/fp8` | **replaces qwen-2.5-7b.** Its only provider does not state its precision |
| ~~open weights~~ | ~~qwen3-14b @ `deepinfra/fp8`~~ | **tried and removed.** DeepInfra ignores "thinking off" for it (the preflight showed reasoning tokens on every call) |
| small closed | gpt-4o-mini @ `openai` | **replaces gpt-5-nano.** gpt-5-nano rejects `temperature` and `top_p`, has mandatory reasoning, and reasoning tokens eat the 8-token cap. gpt-4o-mini carries the `top_k`/`min_p` exception |
| frontier | claude-haiku-4.5 @ `amazon-bedrock/global` | kept; served via Bedrock (same price), where `top_k` has a documented default. Anthropic's own docs say penalties are ignored (0) |
| decisions-only | Jev-1.13 | unchanged; your instruction sentence is adopted |

Each chat model above passed an upfront conformance check. The check covered its snapshot, its documentation
and a small live preflight: four calls per model and one for Jev, $0.0042 in total. Every provider and model
string matched what we expected, and no report went missing on the repeated, cache-prone calls. A handful of
calls does not measure a rate, but it gives no reason for a cap now. One variant has **not** yet been run live:
haiku's temperature-0 variant (temperature 0 alone), which was added after the preflight. It gets a one-call
check before any temperature-0 screen. gemma-3-27b (on `deepinfra/fp8`, with no
reasoning mode) is available if you want a fourth open-weights model. The evidence is in
`experiments/harness/evidence/k2_preflight_2026-09-30.*`.

## 5. Your other items

- **Item 7 (`run_period`): deferred.** Your driver in `sim/ac_sim.py` stays the one Experiment 1 uses. Its
  sha256 is recorded as the reference for a later adoption.
- **The unreported-provider rule: accepted as you wrote it.** The preflight saw no missing reports, so no cap
  is proposed; I will revisit this if the screens show missing reports.

## 6. The production layer: I will take it over, then converge it with the harness

This is your option 1. I will move the production layer into the harness as-is, with your 136 tests as the
acceptance gate. I will then replace its parts one at a time with the harness equivalents (the sealed
backends, the session checks, the receipt checker, the tariff), keeping every test green. You keep the
science. Note that K-b and K-e change `CODE_ID` and the analysis freeze, so you re-freeze once.

A seam map is in `K9-production-science-seam.md`. It proposes five small changes on your side, **for your
approval:**

| ID | Change |
|---|---|
| K-a | The retry/journal/gate part of `decide_llm` (lines 571–616) moves behind one `decider.decide(...)` call. Rendering stays yours. |
| K-b | `CODE_ID` stops hashing the production modules at import time. It becomes {science, production, harness}. |
| K-c | `isinstance(run, S.Run)` in the runner becomes a `run.kind` attribute. |
| K-d | `analyze_directory` resolves the approved plan relative to the model's output directory (`out_dir`), not by absolute path. |
| K-e | The analysis freeze keeps `service.py`, or points to its new location. |

**Timing.** The move and the convergence should land **before** the next harness tag and before any screen.
There are no paid records yet, so doing it now costs nothing. Doing it later would force a new cohort. You
will re-pin and re-freeze once, after that tag.

## 7. What I need from you

1. Approve or edit each science-touching decision (a reply saying "approved", or listing edits, is enough):
   a. temperature 1.0 (core) and 0.0 (t0), `top_p` 1, penalties 0, `top_k`/`min_p` off, `max_tokens` 8,
      reasoning none;
   b. the new profile keys and the per-call seed;
   c. the roster (§4: mistral-small in, qwen-2.5-7b and gpt-5-nano out, gpt-4o-mini in, haiku via Bedrock);
   d. the three policy exceptions (Claude seed/`min_p`; gpt-4o-mini `top_k`/`min_p`; haiku `top_p` at t0);
   e. item 7 deferred; your unreported-provider rule; your Jev sentence;
   f. my taking over the production layer (§6).
2. Approve or edit K-a to K-e.
3. Optionally, the exact inputs from your round-6/7 reproductions, so the regression tests use them verbatim.

Best,
Jim
