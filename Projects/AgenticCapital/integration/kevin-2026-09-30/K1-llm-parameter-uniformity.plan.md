# K1: LLM parameter uniformity across execution

- **Parent:** `00-metaplan.md` · **Branch:** `ac-k-harness` (after K3's commits) · **Status:** REVISED v2
  (after `@adversarial`, `@conflict-auditor`, `@technical-validator` and `@security` reviews, 2026-09-30)
- **Source:** operator directive (Jim, 2026-09-30); Kevin's letter L2 (the expected-service check) and L7 (the
  shallow copy); round 7 ("a plan made before a model change could authorize runs after it").

## 1. The problem

"Uniform" means that the parameters a call sends are exactly those someone froze and reviewed. This must hold
for every call in a run, every run in a screen or experiment, every worker process, and every code path the
guarantee covers. Under the strict standard (R1, §8), every model is held to one full parameter set. A value
the provider fixes is recorded with its source and must equal the standard; otherwise the model is substituted.
A value with no documented source is unknown and does not conform.

**What exists at `harness-a12-v1`** (`augment/backends/openrouter.py`, verified by `@technical-validator`):
- Profile keys are fixed; unknown keys fail closed.
- `check_profile()` checks the serialized request against the profile, and the profile against the frozen
  snapshot. It runs **once, in `__init__` (:175)**.
- `answer(sampling=...)` refuses a per-call override.
- The chat provider is pinned, with fallbacks off and `require_parameters: true`.
- `_serialize_settings` deep-copies `reasoning` (:285), and `_request` rebuilds each body from `_settings`
  (:341).
- `effective_settings()` reports what is sent.

**Gaps (corrected against the code):**

| Gap | Where | Consequence |
|---|---|---|
| G1 Shallow storage and accessors | `self._profile = dict(profile)` (:166); `profile` returns `dict(self._profile)` (:192); the snapshot is stored uncopied (:172) | Changing the caller's nested `reasoning` does **not** change a sent request today, because `_settings` was already deep-copied. But the `.profile` accessor shares nested objects, and any later re-check of the profile or snapshot would read caller-mutable state. After construction, the snapshot object affects only `snapshot_fetched_at` (:199). This is a robustness gap and the ground for the seal, not a live leak. |
| G2 The check runs only at construction | `_settings` is a mutable dict in a slot (:155, :174) | Anything that mutates `_settings` after construction sends unchecked parameters. |
| G3 No parameter fingerprint | `effective_settings()` is neither hashed nor attached to anything | A receipt, plan or journal cannot be bound to the parameter set that produced it (Kevin's round-7 finding, in harness terms). |
| G4 No cross-model policy | Each profile is checked alone | Nothing records whether the five chat models share temperature, `max_tokens` and reasoning, or why one differs. For example, `gpt-5-nano` may require reasoning; Jev takes neither temperature nor `max_tokens` (:414–416); and Kevin's cell `LS-B-t0` overrides temperature. |
| G5 A second code path that differs | Node `chatBody()` (`experiments/battery/openrouter_backend.mjs:124–130`): defaults `temperature = 0`, `maxTokens = 64`, always sends `usage: {include: true}`, has **no `reasoning` option**, no snapshot check and no seal; `BATTERY_MODELS` sets `maxTokens` to 8 or 2000, and `makeBackend` lets per-call options override everything. Node Jev: a default instruction ("Pick the best option index."), prompts truncated at 4000 characters, a looser option parser, a `{"0":"default"}` fallback, and probabilities passed through unchecked (:203) | For the same profile, the Node/WASM path cannot send the same request as Python. Python treats `temperature` as optional (a `None` value is omitted, :282, :301); Node defaults it to 0. |
| G6 Unsent parameters | `top_p`, `top_k`, penalties and `seed` fall to the provider's defaults | Uniformity holds only up to provider defaults, which a provider can change silently. |
| G7 A stale snapshot | Only the frozen snapshot is ever checked | A change in quantization, `supported_parameters`, `max_completion_tokens` or reasoning rules goes unseen. |
| G8 No process- or run-level assertion | Each worker process builds its own backend | Nothing checks that every worker, and every resumption, uses the same parameters as the manifest and the run record. |

## 2. Deliverables

- **X1 Deep freeze (G1).** Store the profile and snapshot as deep copies via a JSON round trip (which also
  rejects non-JSON values). Make `.profile` and `effective_settings()` return fresh deep copies. K3 F4 does the
  profile copy; K1 does the snapshot and the accessors.
- **X2 Two digests (G2, G3).** A parameter fingerprint must not change when only code changes, so there are two
  digests:
  - `params_digest` = sha256 of the canonical JSON (sorted keys, no spaces) of **what is sent apart from the
    prompt**: the URL, the body minus prompt-derived fields (`messages`; for Jev, `state` and `criteria`), and
    the allowlisted non-secret headers.
  - `context_digest` = sha256 of {the snapshot file sha256, the pinned endpoint tag, the quantization, the
    module sha256}.

  At construction the canonical **bytes** of the settings are frozen and stored, not just their hash.
  **Before every `_post`**, the body actually built (minus prompt fields), the URL and the headers actually used
  are re-canonicalized and compared with those frozen bytes. Any difference raises `ProfileMismatch` before the
  transport is touched. `effective_settings()` gains both digests.
- **X3 Header allowlist (security condition).** The headers used for the digests and for `effective_settings()`
  are filtered through an explicit allowlist (today only `X-OpenRouter-Metadata`). A test fails if
  `Authorization`, or any value shaped like a key, reaches either. The key is still passed to curl through
  stdin, as today.
- **X4 The uniformity manifest (G4, G6).** A new `experiments/harness/llm_uniformity.json`, keyed by
  **(model, profile variant)**, so that a cell override such as `LS-B-t0` is its own variant with its own
  `params_digest`. It holds:
  - `standard`: the full parameter set every chat model is held to (R1; values in §8).
  - For each variant: the profile, the snapshot file and its sha256, the pinned endpoint tag(s), the quantization
    (`unknown` where the snapshot says so, e.g. Jev; for an open-weights chat model `unknown` does not conform,
    R2), `params_digest` and `context_digest`.
  - `provider_fixed`: for each standard parameter the endpoint does not let us set, the value the provider fixes,
    its source (documentation URL or preflight observation) and the date. It must equal the standard's value;
    otherwise the model needs a substitution. No documented source means `unknown`, which does not conform.
  - `coverage`: which code paths the guarantee covers (below).
  - The manifest is **outside Kevin's pinned set**, so its values can change without a re-pin. K5's manifest
    offers Kevin the option to pin it.
  - Pure checker `augment/backends/uniformity.py::check_manifest()`: it rebuilds every backend offline and fails
    on a digest mismatch; a standard parameter that is neither sent nor recorded in `provider_fixed`; a
    `provider_fixed` value that is unsourced, unknown or unequal to the standard; a stale `provider_fixed` entry
    (the endpoint now accepts the parameter); a snapshot sha mismatch; or an unknown key.
- **X5 Session assertion (G8).** `uniformity.assert_session(backend, manifest, variant)` raises unless the
  backend's `params_digest` and `context_digest` equal the manifest's. Each worker process calls it when it
  starts and on every resumption. It is written for our drivers (K2's preflight, the battery's strict path) and
  **offered** to Kevin (K8) for their coordinator and workers, along with recording `params_digest` in their
  journal's session record and plan binding. This closes the "plan before a model change" class in harness
  terms, if Kevin adopts it.
- **X6 Code-path coverage (G5).** The guarantee is stated per path in the manifest's `coverage`:
  - **Python `ChatBackend`/`JevBackend`, which is Kevin's path:** covered by X1–X5.
  - **The Node/WASM path in strict mode:** an **opt-in** `strictProfile` option on `makeChatBackend` and
    `makeJevBackend`. It takes the same profile object, refuses a missing `max_tokens` (and fills in no
    temperature default), supports `reasoning`, and omits `usage.include`. For Jev it requires the profile's
    `jev_instruction` and removes the truncation and the `{"0":"default"}` fallback. A golden parity test
    requires canonical-JSON-identical request parameters from Python and from Node for **every manifest variant,
    chat and Jev**.
  - **The battery's default Node/WASM path:** declared **outside** the guarantee in `coverage`. It stays
    byte-identical for battery reproducibility, which a golden-body test proves.
- **X7 Drift check (G7).** A new `experiments/harness/check_snapshot_drift.py`.
  - **Blocking fields:** `provider_name`, `quantization`, `supported_parameters`, `max_completion_tokens`,
    `reasoning.mandatory`, and every value recorded in the manifest's `provider_fixed` (a change in a
    provider-fixed value, or in the parameter support behind it).
  - **Advisory fields:** `pricing.*`, `status`.
  - It never rewrites a snapshot or re-tags.
  - After the K5 tag, blocking drift **halts the screen** and goes to Jim and Kevin for a decision.
  - Security conditions:
    - no `Authorization` header;
    - it does not load `.env` and does not read `OPENROUTER_API_KEY`;
    - a timeout on every request;
    - requests capped at one per pinned model;
    - no redirects to another host;
    - responses parsed as JSON only;
    - no file writes (it reports on stdout and through its exit code).
- **X8 Expected-service checker (L2).** Pure functions:
  - `expected_service(profile, snapshot)` returns the snapshot's `provider_name` and the slug.
  - `check_receipt(meta, expected, *, require_report)` implements Kevin's rule as a library call. A missing
    report is counted, and is not decisive unless `require_report` is set (Jev). A reported provider must equal
    `provider_name`. A reported model must equal the slug, or the slug plus a dated suffix. It also counts
    changes in `system_fingerprint` (advisory: a signal of different weights behind the same slug).

  It is offered at the source (K8), not imposed. Kevin already has an equivalent at their boundary.
- **X9 Documentation.** A "Parameter uniformity" section in `augment/README.md`:
  - what is guaranteed on which path;
  - what is only recorded (provider-fixed values, with their sources);
  - the ceiling: provider defaults and silent server-side changes are seen only through the drift check, the
    served strings and `system_fingerprint`. In Python the seal is discipline, not unforgeability.

## 3. Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | orchestrator | Confirm K3 has landed on `ac-k-harness`; rebase | branch state | K3 |
| 2 | primary-producer | X1 + tests: after construction, mutating the caller's profile, nested `reasoning` or snapshot changes neither `.profile` nor `effective_settings()` nor any sent body | `openrouter.py`, `tests/test_openrouter_uniformity.py` | 1 |
| 3 | primary-producer | X2 + X3 + tests: mutating `_settings`, the headers or the URL by reflection makes the next `answer()` raise, and a recording transport shows it was never called; a code-only change moves `context_digest` but not `params_digest`; the key never appears in either digest or in `effective_settings()` | same | 2 |
| 4 | primary-producer | `uniformity.py`: X4 checker, X5 `assert_session`, X8, with tests (every seeded defect fails) | `augment/backends/uniformity.py`, tests | 3 |
| 5 | primary-producer | Manifest schema (`standard`, `provider_fixed`, `coverage`), plus rows for the existing variants (llama-3.1-8b, Jev); K2 adds the rest from its conformance table | `experiments/harness/llm_uniformity.json` | 4, Jim's recorded decisions (K6 §4 R1) |
| 6 | primary-producer | X6: Node `strictProfile` (chat + Jev + reasoning); parity test over every manifest variant; golden test that the battery's default path is unchanged | `openrouter_backend.mjs` (opt-in only), `tests/test_request_parity_py_node.py` | 3, 5 |
| 7 | primary-producer | X7 script + an offline fixture test (blocking vs advisory) | `experiments/harness/check_snapshot_drift.py`, test | 4 |
| 8 | `@security` | Review X3, X6 and X7 against the conditions above | log row | 6, 7 |
| 9 | primary-producer | X9 README section | `augment/README.md` | 3–7 |
| 10 | `@code-hygiene`, `@technical-validator` | Audit the branch; confirm the plan's claims against the code | findings | 9 |
| 11 | `@adversarial`, `@conflict-auditor` | Merge-ready review | findings | 10 |

## 4. Acceptance

- After construction, no caller-held object can change a sent request, `.profile` or `effective_settings()`.
- Mutating the sealed settings, headers or URL makes the next call fail before the transport is called.
- `params_digest` depends only on what is sent. A code-only change leaves it unchanged and moves
  `context_digest`.
- `check_manifest` passes on the committed manifest and fails on each seeded defect. `assert_session` fails on
  a variant mismatch.
- The parity test passes for every manifest variant, chat and Jev, in strict mode. The battery's default Node
  body is byte-identical to today.
- The drift check passes on today's live endpoints for the two existing snapshots, or reports the drift.
- `meta` equals `harness-a12-v1`'s for the same transport fixture **plus exactly** `params_digest` and
  `context_digest` (K6-D3b: always on), and `a12_compat_check.py` passes.

## 5. Decisions this plan needs (listed in K6)

All are decided by Jim and provisional; Kevin approves or edits them afterwards through the memo. The values of
`temperature` and `max_tokens` are pre-registered science choices, so they are labelled provisional science
decisions that Kevin reviews.
- **K6-D3a The standard:** one full set for every chat model, including one `max_tokens` (R1, §8).
- **K6-D3b Digests in `Reply.meta`:** always on (§7).
- **K6-D3c Explicit values:** sent wherever the endpoint accepts them; otherwise recorded in `provider_fixed`
  and required to conform (§7, §8).
- **K6-D8 `reasoning` as a profile key:** Kevin's pre-registered `profile_keys` are provider, slug, temperature
  and `max_tokens`. The standard has one reasoning setting for all models (R1), which adds a key. The key change
  is proposed to Kevin.

## 6. Risks

- Canonical-bytes comparison rejects any real difference; ordering alone cannot trip it.
- The parity test needs `node`. It skips with a visible reason if `node` is absent, and K5's regression run
  requires it to be present and passing.
- The guarantee does not cover the battery's default Node/WASM path. This is stated, not hidden.

## 7. Revision v3: Jim's selections (2026-09-30; `K6-decisions-2026-09-30.md` §3)

These override the recommendations in §2 and §5 where they differ; §8 overrides this section. The profile-key
changes are **provisional**: Kevin approves or edits them through the memo.

- **K6-D3b, always on.** `Reply.meta` always carries `params_digest` and `context_digest`, and the opt-in flag
  is dropped. The digests are constant within a run. Kevin's results are already stored as `.jsonl.gz`, where
  they compress to almost nothing, so the upload cost is negligible. Per Jim, compression is the standing answer
  to upload cost; K2 and K9 evidence keeps the same convention. Consequence: `meta` on well-formed replies is no
  longer byte-identical to v1. K5 lists this among the changes Kevin must accept.
- **K6-D3c, explicit values with a seed.**
  - `CHAT_PROFILE_KEYS` gains `top_p`, `frequency_penalty`, `presence_penalty`, `top_k`, `min_p` and
    `seed_policy`.
  - `check_profile()` refuses a parameter the pinned endpoint's `supported_parameters` lacks. A model whose
    endpoint rejects one (e.g. a reasoning model that refuses `top_p`) does not send the key; the provider's
    value goes into `provider_fixed` and must conform (§8).
  - **The seed and the seal:** see §8 (R9). The request-id derivation and the per-call counter are superseded.
  - `seed` stays in `augment/llm_params._FORBIDDEN_FIELDS`, which governs **mutation** and is unaffected: the
    seed is never agent-mutable.
  - Provider seed support is best-effort. The manifest records it per endpoint (`seed` in
    `supported_parameters`), and the README states the ceiling.
- **K6-D3a:** the split by model type is superseded by R1 (§8): one common `max_tokens` and one reasoning
  setting for every model.
- **Scope added to steps 2–5:** new profile keys, the endpoint-support check, the seed derivation and its test
  (the same inputs give the same seed; a tampered seed is refused before the transport), and manifest fields
  `explicit` and `seed_supported`.

## 8. Revision v4: strict standard (Jim, 2026-09-30; K6-decisions §4 R1, R2, R5, R9). Supersedes §7 where they differ

- **No declared deviations.** The manifest's `deviations` list is removed. It is replaced by `provider_fixed`: for
  each (model, endpoint) and each parameter of the standard set that the endpoint does not accept, the value the
  provider fixes, a **source** (provider documentation URL, or a preflight observation) and the date. For each
  such entry, `check_manifest` fails unless the value **equals the standard's value**. A non-conforming model
  fails closed and needs a substitution. **Unknown fails closed:** a value with no documented source is
  `unknown` and does not conform.
- **The standard set** (`standard` in the manifest; values provisional, for Kevin's approval or edit):
  - temperature 1.0 (Kevin's core cells), with a separate standard for the temperature-0 extension;
  - `top_p` 1;
  - frequency and presence penalties 0;
  - `top_k` and `min_p` off;
  - the seed rule R9;
  - **one** `max_tokens` for all models;
  - reasoning: one setting for all models;
  - precision: fp8 for the open-weights models.
- **GA/RL tier:** a parameter decided by `augment/llm_params` mutation may run at its default only with a
  `modeler_blessing` entry (who, when, which parameter).
- **Precision (R2)** is part of `context_digest` and is checked by `check_manifest` for the open-weights models.
- **Provider lists (R5):** `provider` may be a list of endpoint tags (`["openai/flex", "openai"]`), serialized as
  `provider.order` with `allow_fallbacks: false`. Every listed endpoint must independently pass `check_profile`
  and conformance. This changes Kevin's key semantics and goes to Kevin for approval.
  - `context_digest` covers the **ordered** list, and the seal covers it too.
  - The dollar reservation uses the **higher** of the listed endpoints' prices.
  - The preflight must verify that `order` plus `allow_fallbacks: false` actually reaches the second tag.
    Until then this is UNVERIFIED.
  - **Known limit:** both gpt-5-nano endpoints report `provider_name` "OpenAI", so the provider string cannot
    tell the served tier (`flex` or standard) apart. The preflight tests whether any response metadata reveals
    the tier.
- **Seed (R9):** `seed = int.from_bytes(sha256(run_seed ‖ sha256(prompt))[:4])`, sent only where the endpoint
  accepts `seed` (the formula is under review with Jim). The per-call check recomputes the seed from the prompt
  and refuses a mismatch. No counter, so the rule is resume-safe.
  - The seal fixes only the rule: the profile carries `seed_policy: {rule: "h32-v1"}`, and `seed_policy.rule`
    is in `params_digest`.
  - `run_seed` is **not** part of `params_digest`. It is supplied per run and recorded in the run manifest.
