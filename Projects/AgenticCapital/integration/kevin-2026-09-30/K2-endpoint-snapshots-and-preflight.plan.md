# K2: Endpoint snapshots and per-model preflight

- **Parent:** `00-metaplan.md` · **Branch:** `ac-k-harness` · **Status:** REVISED v2 (after `@adversarial`,
  `@conflict-auditor`, `@technical-validator` and `@security` reviews, 2026-09-30)
- **Source:** Kevin's letter L8. Before any model's screen, Kevin needs a frozen endpoint snapshot for every
  model to be run, and the exact provider and model strings each API reports.

## 1. Facts (verified 2026-09-30)

- At `harness-a12-v1`, `augment/backends/snapshots/` holds only `meta-llama__llama-3.1-8b-instruct.endpoints.json`
  and `typesafe__jev-1.13.endpoints.json`. Each is the verbatim public
  `GET https://openrouter.ai/api/v1/models/<slug>/endpoints` body, wrapped as
  `{fetched_at, note, response, slug, source_url}`.
- Strings reported in the 2026-09-29 preflight (`experiments/harness/evidence/a12_preflight_2026-09-29.json`):
  requested tag `deepinfra/fp8`; served provider `DeepInfra` (the snapshot's `provider_name`); model
  `meta-llama/llama-3.1-8b-instruct`. For Jev: provider `TypeSafe` (requested `typesafe`), model
  `typesafe/jev-1.13-20260917` (with a dated suffix).
- The chat `check_profile()` fails closed on: a pin that does not serve the model, an ambiguous tag,
  `max_tokens` above `max_completion_tokens`, an unsupported temperature, or mandatory reasoning that the
  profile disables (:103–107, :326, :328, :336). The Jev check covers only the served and ambiguous cases.
- Jev's snapshot gives its quantization as unknown, so "uniform precision" cannot be checked for Jev. It is
  recorded as `unknown` in K1's manifest.

## 2. Models

| Kevin's name | OpenRouter slug (confirmed against the models list at fetch time) | What to watch for |
|---|---|---|
| mistral-nemo | `mistralai/mistral-nemo` | several providers, with different quantizations |
| qwen-2.5-7b | `qwen/qwen-2.5-7b-instruct` | several providers |
| gpt-5-nano | `openai/gpt-5-nano` | Reasoning may be mandatory. If so it needs K6-D8 (a `reasoning` profile key) and a declared deviation, and its reasoning tokens count against `max_tokens`. |
| frontier | `anthropic/claude-haiku-4.5` (Kevin's "most likely"; **K6-D7**) | Does "reasoning off" need an explicit setting (K6-D8), or is reasoning off when omitted? It also costs far more than the small models. |

A slug that cannot be confirmed is reported to Kevin, not snapshotted.

## 3. Choosing each provider pin (the criteria behind the recommendation; Jim and Kevin decide, K6-D4)

The pin must serve the slug, accept every profile parameter under `require_parameters: true`, and be up
(`status` 0). Among the pins that qualify, preference goes to:

1. The same quantization class across the small chat models, recorded in the manifest.
2. A `max_completion_tokens` at or above the common `max_tokens`.
3. A lower price.
4. A reported served-provider string.

## 4. Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | primary-producer | Confirm the four slugs against the public models list (no key) | slug list | — |
| 2 | primary-producer | Fetch and freeze the four endpoint snapshots in the existing wrapper (no key; verbatim `response`) | 4 new files in `augment/backends/snapshots/` | 1 |
| 3 | orchestrator | Draft the pin recommendation table (§3) and the D8 evidence (does each endpoint need `reasoning`?) for K6 | input to `K6-decisions-2026-09-30.md` | 2 |
| 4 | primary-producer | Build the profiles; run `check_profile()` offline; add the manifest variants with deviations declared | `llm_uniformity.json` rows; offline test | 3, K6-D3a/D4/D7/D8 answered by Jim and Kevin, K1 step 5 |
| 5 | primary-producer | Write `experiments/harness/k2_preflight.py` (conditions below). Per chat model: 3 identical prompts, to measure missing reports on cache hits (input to K6-D2), plus 1 different prompt. Jev: 1 call. Each worker calls K1's `assert_session`. | script | 4, K1 complete on `ac-k-harness` |
| 6 | `@security` | Review the script against the conditions below | log row | 5 |
| 7 | orchestrator | Run K1's drift check (blocking fields must pass), then the preflight | `experiments/harness/evidence/k2_preflight_2026-09-30.json` | 6, K6-D5 approved |
| 8 | primary-producer | Strings table, per model: the requested tag; the reported provider (vs `provider_name`); the reported model (vs the slug, dated suffix or not); how many receipts lacked each field; `system_fingerprint`; reasoning tokens; actual cost, with estimates labelled | table in the evidence file, and in K5's manifest | 7 |
| 9 | `@technical-validator` | Check every string in the table against the evidence JSON | findings | 8 |

**Security conditions for step 5 (from `@security`):**
- **Key handling.**
  - Read the key from the repo-root `.env` with a parser, never by sourcing the file in a shell.
  - Pass it to the backend as `key=`, and never set it in `os.environ`: curl is a subprocess and would inherit
    it.
- **Spend cap.**
  - Enforce the cap before every call, against the worst case (prompt cost plus `max_tokens` × the completion
    price). Retries count against it.
  - Set a per-model call ceiling: 4 per chat model, 1 for Jev.
- **Evidence.**
  - Evidence holds parsed `meta` only: no raw headers, argv, environment, tracebacks with locals, hostnames or
    home paths.
  - Run `agentteams.scan` over the evidence before it is committed.

## 5. Acceptance

- Four snapshots, each with a verbatim `response`, `fetched_at` and `source_url`. The two existing snapshots
  are byte-identical to the tag.
- Every profile passes `check_profile()` offline. K1's `check_manifest` passes for every variant (5 chat models
  and their cell variants, plus Jev).
- The preflight stays within the cap. Actual spend comes from `usage.cost`, and estimates are labelled
  separately.
- Every string in the table traces to a receipt in the evidence. A result that fails Kevin's L2 rule is flagged
  to Kevin, not accepted silently.

## 6. Decisions (listed in K6)

- K6-D4 (the pins), K6-D5 (the cap), K6-D7 (the frontier model), K6-D8 (the `reasoning` key). All are answered
  **before** step 4, through the pre-tag query, so that the tag needs no second re-pin.

## 7. Risks

- The frontier model's price: bounded by the in-code cap and the per-model call ceiling.
- A snapshot is one moment in time. The K1 drift check, run before each screen, is the defence. Only the
  blocking fields (provider, quantization, parameters, completion cap, mandatory reasoning) stop a screen.
  Price and status changes are advisory, so an ordinary price change does not force a re-tag.

## 8. Revision v3: Jim's selections (2026-09-30)

- **The spend cap is a formula (K6-D5).** It is 2 × the worst case computed from the frozen snapshots' prices
  before the run, with a hard ceiling of $0.30, enforced before each call with retries included.
- **Pin criteria (§3) add explicit-parameter support (K6-D3c).** Prefer endpoints whose
  `supported_parameters` include `top_p`, `frequency_penalty`, `presence_penalty` and `seed` (and `top_k` and
  `min_p` where offered). Each gap becomes a declared deviation in the D4 table.
- **The Jev call uses Kevin's instruction sentence (K6-D6).**
- **Preflight profiles use the split settings (K6-D3a)** and the explicit neutral values with a derived seed. A
  run seed and request ids fixed for the preflight are recorded in the evidence.
- **Evidence files are committed compressed** (`.json.gz`), per Jim's compression direction, with a small
  uncompressed strings table kept for review.

## 9. Revision v4: K2 is the upfront conformance exploration (Jim, 2026-09-30; K6-decisions §4)

K2 now does what Jim's standard requires at experiment setup. For every candidate (model, endpoint), it
establishes each standard parameter's **effective value**: either sent, or fixed by the provider and documented.
It then checks that value against the standard before any screen.

- **Pins so far:**
  - llama `deepinfra/fp8`
  - mistral-nemo `deepinfra/fp8` (R3)
  - gpt-5-nano `openai/flex` then `openai` (R5)
  - haiku-4.5 `anthropic` (R6)
  - qwen-2.5-7b: needs an fp8 substitute (R4)
- **Snapshot facts (fetched 2026-09-30):**
  - gpt-5-nano's endpoints accept no temperature, `top_p` or penalties, and Azure's accept no `max_tokens`.
  - haiku's endpoints accept no penalties or seed.
  - qwen-2.5-7b has one endpoint (Phala, precision unknown).
- **Output:** `K2-conformance-table.md`. For each model and each standard parameter it gives the status (sent /
  provider-fixed: value + source / unknown) and a verdict (conforms / does not). For each model that does not
  conform, it proposes a substitute: a model/endpoint that conforms, drawn from Kevin's candidate list where
  possible (spec Parts B–D). Jim decides; Kevin approves or edits after.
- **The open questions the table must settle:**
  - Is gpt-5-nano's fixed temperature 1.0, and does its mandatory "minimal" reasoning conform to the standard's
    reasoning setting?
  - Can haiku's missing seed and penalties conform? (A penalty that is absent is effectively 0; an absent seed is
    unseeded.)
  - Is one common `max_tokens` compatible with a reasoning model and Kevin's 8-token cap?
- **The live preflight** then runs only on conforming (model, endpoint) pairs, under the formula cap (ceiling
  $0.30).
