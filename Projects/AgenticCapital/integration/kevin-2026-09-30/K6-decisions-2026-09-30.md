# K6 decisions for Jim: best path and next-best alternative (2026-09-30)

- **Status:** REVISED v2 (after an `@adversarial` audit of v1); **selections recorded 2026-09-30** (§3) · **Owner:** K6 · **Written for:** James Caton
- Every "best path" below is a recommendation, not a decision. Jim's selections are recorded in §3.

## 1. Facts used (verified on disk, 2026-09-30)

- Kevin's golden prompts (`experiment1/sim/golden/*.txt`) are 2.3–3.7 kB. The 2026-09-29 preflight measured
  753–794 prompt tokens for chat and 1,315–1,503 for Jev
  (`experiments/harness/evidence/a12_preflight_2026-09-29.json`).
- Costs per call in that preflight: llama-3.1-8b about $0.000016; Jev about $0.00006. Jev's snapshot pricing:
  prompt $0.042/M, completion $0. llama reports an **undated** model string
  (`meta-llama/llama-3.1-8b-instruct`); Jev's is dated.
- Kevin's config pre-registers `temperature` and `max_tokens` only as profile **keys**, with no values. The only
  value it gives is `temperature: 0.0` for cell `LS-B-t0`.
- The 2026-09-29 chat profile used `max_tokens: 8`. The battery notes that reasoning models spend reasoning
  tokens out of `max_tokens` and need about 300 to emit anything (`openrouter_backend.mjs:212`).
- The 2026-09-29 Jev instruction was "Choose the option that maximizes your earnings this period." Kevin's
  proposal adds "own" and ", given the rules above".

## 2. Decisions

### J1 — A12 item 7 (Kevin's `run_period` fixes) · K6-D1

- **Best: defer.** Experiment 1 uses Kevin's own driver, which already adds the capacity stop
  (`harness.model` in the config), and Kevin says deferring is fine (L9). The capacity and entry layer is out
  of scope this round (metaplan §8). Adopting the fixes would widen `harness-a12-v2` to a file whose default path
  must be proven byte-identical, which puts a parity step on the path to Kevin's screens. K5 records the sha256
  of `ac_sim.py`, so a later adoption has a fixed target.
- **Next best: adopt as an opt-in driver in `harness-a12-v2`** (K4 option A). Kevin still re-pins once. It is
  worth it only if the entry/exit work is imminent. It costs K4 steps 2–6 before the tag.
- **Rejected:** adopt as the default. That breaks reproduction of every earlier ZI and battery result.

### J2 — Spend cap for K2's live preflight · K6-D5

- **Worst case with haiku-4.5 as the frontier model.** Its list prices, about $1/M input and $5/M output, are an
  **assumption to confirm** against its snapshot. The per-call costs:
  - Haiku: 1,500 input tokens plus 300 output tokens ≈ $0.003, or $0.012 for 4 calls.
  - `gpt-5-nano` with a 2,000-token reasoning budget: about $0.00084.
  - The small models: up to about $0.00015 (qwen at $0.10/M; some llama endpoints charge $0.22/M).
  - Jev: about $0.0001.
  - **Total:** about $0.017; tripled for retries, about $0.05. With a Sonnet-class frontier model ($3/$15 per
    M), the tripled total is about $0.12.
- **Best: a formula cap with a hard ceiling.** The cap is 2 × the worst case computed from the frozen
  snapshots' prices before the run, with a **hard ceiling of $0.30**. It is enforced in code before each call,
  retries included. It adapts to whichever frontier model Kevin picks, and Jim approves one number: the
  ceiling. With haiku it comes to about $0.10.
- **Next best: a fixed cap of $0.10.** It is simpler, and enough for haiku with margin. It would fail partway
  through if Kevin picks a Sonnet-class model, which would need a second approval.
- Either way, the frontier model's calls wait for Kevin's confirmation (K6-D7).

### J3 — Kevin's unreported-provider rule · K6-D2

- **Best: accept it as written. Propose any cap on missing reports after K2 measures them.**
  - For chat, the pin with fallbacks off prevents a silent provider switch.
  - For Jev, which has no pin, Kevin requires every reply to report both provider and model.
  - **A remaining gap under every option.** A weights change behind an **undated** slug (llama reports
    `meta-llama/llama-3.1-8b-instruct`) shows up neither in a model string nor in a missing report. Only
    `system_fingerprint` might reveal it, where a provider reports it. K1's planned `check_receipt` will count
    it, as advisory.
  - K2 measures how often reports go missing on cache hits, so any cap can be proposed from data.
- **Next best: accept, with a cap now.** Ask Kevin to halt after N consecutive chat receipts with no model
  report, N to be agreed. It catches a model string that stops being reported. The risk is that a guessed N
  halts on harmless cache-hit streaks, the failure Kevin's rule avoids. It does not close the undated-slug gap
  either.
- **Rejected:** go back to refusing at the first missing report. That halts runs on cache hits.

### J4 — Jev instruction sentence · K6-D6

- **Best: accept Kevin's wording:** "Choose the option that maximizes your own earnings this period, given the
  rules above." It restates the goal already in the prompt and adds nothing else. K2's single Jev call uses
  this wording, so it gets one live run before the tag.
- **Next best: keep the sentence already tested live on 2026-09-29, verbatim:** "Choose the option that
  maximizes your earnings this period." It has zero departure from a sentence known to work. The cost: it
  drops Kevin's pointer back to the rules.
- **Third option:** a goal-neutral instruction ("Choose one of the options, given the rules above."), which
  leaves Jev to take the objective from the prompt alone.

### J5 — Positions put to Kevin in the pre-tag query · K6-D3a/b/c

- **D3a Settings.** Kevin's config names the keys but gives no values, so **Kevin sets the values**. The
  question is the shape we propose.
  - **Best: one common `temperature` and one common `max_tokens` for every chat model.** The `max_tokens`
    value, set by Kevin, must be high enough for the reasoning models (≥ 300). This gives full uniformity with
    no deviation to declare. Cell overrides such as `LS-B-t0` become declared variants. The costs: a larger
    worst-case reserve per call, and a chatty model is no longer cut off at a few tokens, so reply length
    reaches Kevin's strict parser. That may raise or lower the unusable-reply rate, and is for Kevin to judge.
    Today's 8-token cap visibly shapes what the parser sees ("13\n\nYou would buy now at").
  - **Next best: one common `temperature`; a small common `max_tokens` for the non-reasoning models; a larger
    `max_tokens` plus a reasoning setting for the reasoning models, declared as a deviation.** This keeps short
    replies for the small models, at the cost of one declared, visible non-uniformity.
- **D3b Digests in `meta`.**
  - **Best:** opt-in. Kevin's receipts and replay equality stay unchanged unless Kevin chooses otherwise.
  - **Next best:** always on. Every receipt is bound to its parameters with no action from Kevin. The cost is
    small, because the re-pin already invalidates old journals, but every receipt's `meta` changes.
- **D3c Unsent parameters.**
  - **Best:** record them in the manifest and leave them at the provider's default. This keeps Kevin's
    pre-registered profile keys; the drift check watches the endpoints.
  - **Next best:** send explicit neutral values (e.g. `top_p: 1`). This removes one source of silent variation,
    but adds profile keys, and `require_parameters: true` may exclude some providers.

### J6 — What starts now

- **Best: start K3's F1, F2 and F4, and fetch the four public snapshots (K2 steps 1–3), now.** None depends on a
  decision, and the Rule 9 CSVs exist. F3 (the Jev reply) waits for Kevin's answer on K6-D9. The snapshots
  supply the evidence for D4 and D8 in the pre-tag query. If Kevin sends their exact reproductions, they are
  added as tests.
- **Next best: fetch only the snapshots. Hold all of K3 until Kevin's answers and reproduction inputs arrive.**
  There is no code risk before the query, and the tests would use Kevin's inputs from the start. It costs
  calendar time on the path to the tag.

### J7 — The plan files

- **Best: commit now, locally. Push after Jim sends the pre-tag query.** Stage by explicit path, so the
  untracked `references/research-cache/` stays out. Kevin then meets our positions framed by the query rather
  than as "best path" labels in a file, and the query stays neutral.
- **Next best: commit and push now.** This gives full transparency, and Kevin and John can read the reasoning
  at once. The cost: the recommendations reach Kevin before the query frames them. A variant pushes everything
  except this file.
- Any push waits for Jim's recorded approval.

## 3. Selections (filled in with Jim)

| # | Selection | Date |
|---|---|---|
| J1 | **Defer** item 7 (best path) | 2026-09-30 |
| J2 | **Formula cap**: 2 × the snapshot worst case, **hard ceiling $0.30**, enforced before each call, retries included (best path) | 2026-09-30 |
| J3 | **Accept Kevin's rule**; propose any missing-report cap after K2 measures (best path) | 2026-09-30 |
| J4 | **Kevin's wording** (best path); K2's Jev call uses it | 2026-09-30 |
| J5 D3a | **Split by model type** (next best): one common temperature; a small common `max_tokens` for the non-reasoning models; a larger `max_tokens` + reasoning setting for reasoning models, declared as a deviation | 2026-09-30 |
| J5 D3b | **Always on** (next best): `params_digest` and `context_digest` in every `meta`. Jim: "We can use compression to reduce the cost of uploading data/results to github." | 2026-09-30 |
| J5 D3c | **Send explicit values** (next best). Follow-up: **neutral sampling + seed**: `top_p: 1`, frequency/presence penalties 0, `top_k`/`min_p` at no-op values where accepted, and a per-call `seed` derived from Kevin's run seed and request id. These are proposals to Kevin, who owns the pre-registered keys | 2026-09-30 |
| J6 | **Start K3 F1/F2/F4 and fetch the four snapshots now**; F3 waits for K6-D9 (best path) | 2026-09-30 |
| J7 | **Commit now, push after Jim sends the pre-tag query** (best path); stage by explicit path | 2026-09-30 |

Positions J5 D3a–c go to Kevin in the pre-tag query as Jim's proposals. Kevin's answers are recorded in K6 step 6.

## 4. Round 3: decisions without a pre-tag query (2026-09-30)

**Process change (Jim):** "we need to just make decisions and ask for kevin's approval or editing after the fact."
The pre-tag query is withdrawn. Every decision below is **provisional, subject to Kevin's approval or edit**. K8's
memo lists them all.

| # | Selection | Supersedes |
|---|---|---|
| R1 | **The parameter standard is strict: one full set, no deviation.** Every model is held to the same full set of parameter values. Where a pinned endpoint does not let a parameter be set, the provider's fixed value is recorded, so that it can be confirmed identical on every call, and it must **conform** to the set. A value that does not conform means a substitution, never a declared deviation. For GA/RL-decided parameters, a default blessed by the modeler is enough. Conformance is established by **upfront exploration** at experiment setup (K2, reframed). | J5 D3a (split `max_tokens`): `max_tokens` becomes one common value. K1's "declared deviations" become recorded provider-fixed values that must conform. |
| R2 | **Precision must match.** Open-weights models run at the same stated quantization (fp8, matching llama `deepinfra/fp8`). | — |
| R3 | mistral-nemo → **`deepinfra/fp8`** | — |
| R4 | qwen-2.5-7b: its only endpoint (Phala) states no quantization, so it **does not conform** (R2). The exploration proposes an fp8 substitute. | — |
| R5 | gpt-5-nano → **`openai/flex` first, `openai` as the automatic fallback** (`provider.order` of these two only, no other fallbacks). The profile's `provider` must accept this two-entry list, which is a change to Kevin's key semantics, flagged for approval. Conformance of its fixed parameters (no temperature, `top_p` or penalties; mandatory reasoning) is decided by the exploration. | — |
| R6 | Frontier model → **claude-haiku-4.5 via `anthropic`**, provisionally (it accepts no penalties or seed: conformance by exploration). | — |
| R7 | **Kevin's production layer: take over, then converge** (Kevin's letter 2, option 1). → new plan **K9** | K7 (round-8 intake) is replaced by intake of v11, now in K9 |
| R8 | K6-D9: an invalid Jev reply → **an empty reply plus `meta.reply_invalid`** | — |
| R9 | Seed rule → **seed = H(run seed, sha256(prompt))**, applied only where the endpoint accepts a seed. Whether the seed stays in the standard is settled by the exploration. | K1 §7's counter variant |
| R10 | Push → **with the reply memo**, which lists every provisional decision for Kevin's approval or edit | J7 ("after the pre-tag query") |

## 5. Round 4: after the conformance exploration (2026-09-30)

Also provisional, subject to Kevin's approval or edit. Evidence: `K2-conformance-table.md` (draft).

| # | Selection | Consequence |
|---|---|---|
| R11 | **The value of a parameter that is not sent must be known.** A documented default, or a value reported in the response, is enough. **If no value can be determined, the provider is not accepted.** "The API has no such parameter" does not conform by inference alone. | The follow-up exploration must find documented values for haiku's `top_k`, penalties and `min_p`, and for gpt-4o-mini's `top_k` and `min_p` (or observe them in responses). Otherwise those providers fail. |
| R12 | **The seed stays in the standard. Anthropic gets a policy carve-out** if there is no way to seed it: "We need to be able to use Anthropic." | The carve-out covers the seed only, and only for Anthropic endpoints. It is recorded in the manifest as a policy exception, not a deviation. |
| R13 | **The small closed slot: `openai/gpt-4o-mini` @ `openai`**, replacing gpt-5-nano. | gpt-5-nano is dropped (it fails R1). The R5 flex/openai list is withdrawn with it. gpt-4o-mini's `top_k`/`min_p` fall under R11. |
| R14 | **Open-weights list: llama-3.1-8b and mistral-nemo, plus `mistralai/mistral-small-3.2-24b-instruct` and `qwen/qwen3-14b`, all @ `deepinfra/fp8`.** qwen3-14b carries a caveat for further research: its thinking is on by default, and whether DeepInfra honours "off" must be verified. | qwen-2.5-7b is dropped (R2). |
| R15 | **Seed rule: seed = H(run seed, agent id, period, call number within the run)**, recorded in each receipt. Resumed runs rebuild the call number from the journal (we own it under K9). | Supersedes R9 (prompt hash). The seal fixes the rule; the per-call check recomputes the seed from the call identity. |
| R16 | K1 core design points accepted as built: drift exits 2 when a snapshot cannot be checked; an endpoint that disappears is blocking, a new one advisory; `check_receipt` keeps the prior fingerprint on the caller's side; digests are always in `meta`. | — |
| R17 | **haiku-4.5 is pinned to `amazon-bedrock/global`**, replacing `anthropic` (R6); the price is the same. AWS documents `top_k` as "disabled by default" for Claude on Bedrock. The penalties count as documented 0: Anthropic's own compatibility docs say they are "ignored". **The Anthropic carve-out narrows to `seed` and `min_p`**, the two values documented nowhere. | The K2 preflight must confirm that the Bedrock endpoint accepts `top_p` alone, and that temperature defaults to 1.0 there (AWS documents a default of 1). |
| R18 | **Closed slot: use an OpenAI model that conforms; if none exists, carve out gpt-4o-mini.** Search of 2026-09-30 (public OpenRouter catalogue, 104 `openai/*` models): **no OpenAI-hosted model accepts `top_k` or `min_p`.** The only OpenAI-family model with the full set at fp8 is `gpt-oss-120b @ mancer/fp8`, an open-weights reasoning model whose reasoning cannot be switched off (to verify), so it fails the reasoning standard. → **`gpt-4o-mini @ openai` with a carve-out for `top_k` and `min_p`.** | The carve-out is recorded in the manifest as a policy exception (approver Jim, 2026-09-30). |
| R19 | **Preflight outcome (2026-09-30, `experiments/harness/evidence/k2_preflight_2026-09-30.*`, $0.00425 of a $0.0335 cap): qwen3-14b is removed.** DeepInfra ignores `reasoning: {enabled: false}` (8–9 reasoning tokens on every call, against an 8-token cap), so it fails R1. This is the resolution of its R14 caveat under Jim's rule; it is not a new decision. The other six conform: every reported provider and model string matches, 0 missing reports on the identical (cache-prone) calls, `top_k` 0 is accepted on DeepInfra, and Bedrock accepts `top_p` alone with no thinking output. | **K6-D2 input:** 0 missing reports were measured, so no cap on missing model reports is proposed now; this is revisited if the screens show otherwise. gpt-4o-mini reported two `system_fingerprint` values across 4 calls (advisory; `check_receipt` counts them). The open-weights set is llama-3.1-8b, mistral-nemo and mistral-small-3.2-24b. gemma-3-27b (no reasoning mode) remains available if a fourth is wanted. |
| R20 | **haiku in the temperature-0 cell: a carve-out.** haiku @ `amazon-bedrock/global` gets a t0 variant that sends temperature 0 alone, so `top_p` takes Bedrock's documented default of 0.999 instead of the standard's 1. This is a third policy exception, **scoped to condition t0 and to Anthropic models on Bedrock only.** | The core cells are unchanged (`top_p` 1 sent; temperature provider-fixed at 1.0). The manifest gains condition-scoped provider_fixed and policy_exception entries. |
