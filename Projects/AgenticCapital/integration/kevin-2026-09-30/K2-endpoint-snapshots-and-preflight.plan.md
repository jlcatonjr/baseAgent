# K2: Endpoint snapshots and per-model preflight

- **Parent:** `00-metaplan.md` · **Branch:** `ac-k-harness` · **Status:** REVISED v3, current through
  K6-decisions R20 (v2 followed the `@adversarial`, `@conflict-auditor`, `@technical-validator` and `@security`
  reviews, 2026-09-30). Steps 1–9 done: snapshots `171b144`; roster rows and preflight script `86e073d`; live
  preflight evidence `fbb6513`; haiku t0 row `7db14cb`. Step 10, the haiku t0 pre-screen check (§9), **done**
  under K10 step 5 (wrapper `53549ad`, evidence `2df4b73`): PASS, 4 calls, $0.003037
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

## 2. Models (the provisional roster, K6-decisions R3, R13, R14, R17–R20)

| Model | OpenRouter slug @ pinned endpoint | Decision | Notes |
|---|---|---|---|
| llama-3.1-8b | `meta-llama/llama-3.1-8b-instruct` @ `deepinfra/fp8` | existing pin | conforms; preflight P1 |
| mistral-nemo | `mistralai/mistral-nemo` @ `deepinfra/fp8` | R3 | conforms; P1 |
| mistral-small-3.2-24b | `mistralai/mistral-small-3.2-24b-instruct` @ `deepinfra/fp8` | R14 | conforms; P1 |
| gpt-4o-mini (small closed slot) | `openai/gpt-4o-mini` @ `openai` | R13, R18 | conforms with the R18 exception (`top_k`, `min_p`); P4 |
| claude-haiku-4.5 (frontier) | `anthropic/claude-haiku-4.5` @ `amazon-bedrock/global` | R17 (replacing R6's `anthropic` pin), R20 | conforms with the R17 exception (`seed`, `min_p`) and, in `t0` only, the R20 exception (`top_p` 0.999). Core confirmed by P3; t0 confirmed by the step-10 live check (§9; `experiments/harness/evidence/k10_haiku_t0_2026-09-30.strings.md`) |
| Jev | `typesafe/jev-1.13` @ `typesafe` | — | its own declared condition, outside the standard and the manifest; one preflight call (reports both strings) |

Kevin's L8 list is superseded in part: `qwen-2.5-7b` was dropped (R4, R14: no stated quantization);
`gpt-5-nano` was dropped (R13: it fails R1), and the R5 two-entry provider list with it; `qwen3-14b` was added
(R14) and removed after the preflight (R19). A slug that cannot be confirmed is reported to Kevin, not
snapshotted.

## 3. Choosing each provider pin (the criteria behind the recommendation; Jim decides, K6-D4 and R3, R13, R14, R17, R18; Kevin approves or edits after)

The pin must serve the slug, accept every profile parameter under `require_parameters: true`, and be up
(`status` 0). Every standard parameter it does not accept must have a known, sourced `provider_fixed` value that
conforms (R11; K1 §8), or be covered by a Jim-approved policy exception (R12, R17, R18, R20). Among the pins that
qualify, preference goes to:

1. The same stated quantization (fp8) across the open-weights chat models (R2). A quantization the endpoint does
   not state does not conform.
2. A `max_completion_tokens` at or above the common `max_tokens`.
3. A lower price.
4. A reported served-provider string.

## 4. Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | primary-producer | Confirm the four slugs against the public models list (no key) | slug list | — |
| 2 | primary-producer | Fetch and freeze the four endpoint snapshots in the existing wrapper (no key; verbatim `response`) | 4 new files in `augment/backends/snapshots/` | 1 |
| 3 | orchestrator | Draft the pin recommendation table (§3) and the D8 evidence (does each endpoint need `reasoning`?) for K6 | input to `K6-decisions-2026-09-30.md` | 2 |
| 4 | primary-producer | Build the profiles; run `check_profile()` offline; add the manifest variants with their `provider_fixed` entries (value, source, date), each conforming to the standard or covered by a policy exception | `llm_uniformity.json` rows; offline test | 3, the conformance table (§9), Jim's recorded decisions (K6 §4–§5), K1 step 5 |
| 5 | primary-producer | Write `experiments/harness/k2_preflight.py` (conditions below). Per chat model: 3 identical prompts, to measure missing reports on cache hits (input to K6-D2), plus 1 different prompt. Jev: 1 call. Each worker calls K1's `assert_session`. | script | 4, K1 complete on `ac-k-harness` |
| 6 | `@security` | Review the script against the conditions below | log row | 5 |
| 7 | orchestrator | Run K1's drift check (blocking fields must pass), then the preflight | `experiments/harness/evidence/k2_preflight_2026-09-30.json` | 6, K6-D5 approved |
| 8 | primary-producer | Strings table, per model: the requested tag; the reported provider (vs `provider_name`); the reported model (vs the slug, dated suffix or not); how many receipts lacked each field; `system_fingerprint`; reasoning tokens; actual cost, with estimates labelled | table in the evidence file, and in K5's manifest | 7 |
| 9 | `@technical-validator` | Check every string in the table against the evidence JSON | findings | 8 |
| 10 | orchestrator | Haiku t0 pre-screen check (R20; §9): a live check of the `t0` variant before any t0 screen. **Done** (K10 step 5: 4 calls, $0.003037, PASS) | `experiments/harness/evidence/k10_haiku_t0_2026-09-30.strings.md` + `.json.gz` | `@security` clearance for this call; before any t0 screen |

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

- A snapshot for every roster model, each with a verbatim `response`, `fetched_at` and `source_url`. The two
  existing snapshots are byte-identical to the tag.
- Every profile passes `check_profile()` offline. K1's `check_manifest` passes for every variant (5 chat models
  × `core` and `t0`; Jev is outside the manifest as its own declared condition).
- The preflight stays within the cap. Actual spend comes from `usage.cost`, and estimates are labelled
  separately.
- Every string in the table traces to a receipt in the evidence. A result that fails Kevin's L2 rule is flagged
  to Kevin, not accepted silently.

## 6. Decisions (listed in K6)

- K6-D4 (the pins; R3, R13, R14, R17–R19), K6-D5 (the cap), K6-D7 (the frontier model: haiku, R6 as re-pinned
  by R17), K6-D8 (the `reasoning` key), and the exceptions R12, R17, R18, R20. Jim decided all of them
  **before** step 4, so that the tag needs no second re-pin. They are provisional: Kevin
  approves or edits them afterwards through the memo. The model roster is a pre-registered science choice, so
  the pins and any substitutions are labelled provisional science decisions that Kevin reviews.

## 7. Risks

- The frontier model's price: bounded by the in-code cap and the per-model call ceiling.
- A snapshot is one moment in time. The K1 drift check, run before each screen, is the defence. Only the
  blocking fields (provider, quantization, parameters, completion cap, mandatory reasoning) stop a screen.
  Price and status changes are advisory, so an ordinary price change does not force a re-tag.

## 8. Jim's selections (2026-09-30; K6-decisions §3, as amended by §4–§5)

- **The spend cap is a formula (K6-D5).** It is 2 × the worst case computed from the frozen snapshots' prices
  before the run, with a hard ceiling of $0.30, enforced before each call with retries included. For the
  preflight roster it computed to **$0.0335** ($0.033473), against J2's estimate of about $0.10 with haiku.
- **Pin criteria (§3) add explicit-parameter support (K6-D3c).** Prefer endpoints whose
  `supported_parameters` include `top_p`, `frequency_penalty`, `presence_penalty` and `seed` (and `top_k` and
  `min_p` where offered). Each gap becomes a `provider_fixed` entry in the conformance table, which must conform
  (K1 §8).
- **The Jev call uses Kevin's instruction sentence (K6-D6).**
- **Preflight profiles use the strict standard (R1**, which supersedes the split settings of K6-D3a) and the
  explicit neutral values with the R15 seed. The run seed fixed for the preflight (20260930) is recorded in the
  evidence.
- **Evidence files are committed compressed** (`.json.gz`), per Jim's compression direction, with a small
  uncompressed strings table kept for review.

## 9. K2 as the upfront conformance exploration, and its outcome (Jim, 2026-09-30; K6-decisions §4–§5)

K2 does what Jim's standard requires at experiment setup. For every candidate (model, endpoint), it establishes
each standard parameter's **effective value**: either sent, or fixed by the provider and known from a documented
default or a reported value (R11). It then checks that value against the standard before any screen.

- **Output:** `K2-conformance-table.md` (rev 3). For each model and each standard parameter it gives the status
  (sent / known value + source / policy exception / unknown) and a verdict. Models that did not conform were
  substituted or carved out by Jim (R13, R14, R17, R18, R19, R20); Kevin approves or edits after.
- **Roster:** §2. Every row pins a single endpoint tag.
- **Live preflight (step 7, 2026-09-30; evidence `experiments/harness/evidence/k2_preflight_2026-09-30.json.gz`
  and `.strings.md`, commit `fbb6513`):**
  - 25 calls: 6 chat models (the five roster models plus qwen3-14b) × 4, plus Jev × 1. Run seed 20260930.
  - Spend: **$0.00425** actual (`usage.cost`, $0.00424895) against the computed cap of **$0.0335**
    ($0.033473; hard ceiling $0.30). J2 in `K6-decisions-2026-09-30.md` had estimated the cap at about $0.10
    with haiku; the formula, computed from the frozen snapshots' prices for this roster, gave $0.0335.
  - Every reported provider and model string matches; 0 missing reports, including on the identical
    (cache-prone) calls (input to K6-D2: no cap on missing reports is proposed now, R19).
  - P1: `top_k` 0 and `min_p` 0 accepted on every `deepinfra/fp8` pin. P3: haiku on Bedrock accepts `top_p`
    alone, with no thinking output (temperature 1.0 is not observable in the response; it rests on AWS's
    documented default). P4: gpt-4o-mini accepts the full sent set and reports `system_fingerprint` (two values
    across 4 calls; advisory).
  - P2: qwen3-14b returned 8–9 reasoning tokens on every call despite `reasoning: {enabled: false}`, so it fails
    R1 and is removed (R19).
- **Evidence binds the run-time manifest.** `k2_preflight_2026-09-30.json.gz` records the `manifest_sha256` of
  `llm_uniformity.json` as it stood at `86e073d`, the commit the preflight ran from. Later manifest changes
  postdate it: the R20 t0 rows (`7db14cb`), the `allowed_exceptions` block (`1992027`) and digest rebuilds. The
  evidence therefore binds that earlier manifest, not the one on `main` today.
- **Pre-screen check (step 10): done, PASS.** R20's `t0` entry (temperature 0 sent alone, no `top_p`, on
  `amazon-bedrock/global`) was added (`7db14cb`) after the `86e073d` preflight script, so the preflight's haiku
  calls sent `top_p` 1 only. Under its own `@security` clearance, K10 step 5 ran the t0 variant live (wrapper
  `53549ad`, evidence `2df4b73`: `experiments/harness/evidence/k10_haiku_t0_2026-09-30.strings.md` and
  `.json.gz`). Bedrock accepted temperature 0 alone with no 400, it was served as Amazon Bedrock, and no thinking
  output returned (reasoning tokens 0 on all calls). 4 calls; $0.003037 (`usage.cost`). Total spend under the
  K2 ceiling: $0.007286 of $0.30. The `top_p` default of 0.999 is not observable in the response and rests on
  AWS's documentation.
