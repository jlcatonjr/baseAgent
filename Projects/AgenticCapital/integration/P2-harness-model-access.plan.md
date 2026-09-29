# P2 — Harness model access for Experiment 1 (Kevin's A12 items 1–6)

- **Parent:** `00-metaplan.md` · **Branch:** `ac-p2-harness` · **Status:** MERGED to `main` 2026-09-29 (plan REVISED v3 (second `@conflict-auditor` pass applied)) (after `@adversarial`,
  `@conflict-auditor` and an OpenRouter docs check, 2026-09-29)
- **Requirements:** Experiment 1 spec Part A §A12 items 1–6, Part B §B1 items 2–4.

## 1. How Kevin's code will consume this (verified)

- `MediatedClient` does `CapabilityManager(backend)`, `cap.ask(text)`, and reads `getattr(res, 'meta', None)`
  as a **dict**. It puts `meta` into events, the trace hash, the journal and reconciliation, and compares it for
  equality on replay (`ac_sim.py` ~498–566, ~1182; `calllog.py` 81, 126–133).
- The runner settles cost from `meta['cost']`, else from `prompt_tokens`/`completion_tokens`; it halts a model
  when the `[meta['provider'], meta['model']]` pair changes, and skips the check if both are absent
  (`llm_runner.py`).
- **Kevin's pin check runs at import:** `CODE_ID` hashes the nine `HARNESS_FILES` under `experiment1/baseAgent/`
  and requires that checkout's git HEAD to start with `config.harness.commit` (`7cc1600`) and the pinned files to
  be clean. A non-git copy yields HEAD `None`, which Kevin's code treats as a labelled fixture run; paid runs
  still refuse it (`require_verified_harness`). Re-pinning therefore means Kevin edits
  `config/experiment1_v8.json`, which changes `CODE_ID`; the pre-registration cites that config's hash.
- **Step 0 (done 2026-09-29):** `git diff 7cc1600 HEAD -- <nine files>` is empty; nothing has drifted.

## 2. Deliverables

1. **`augment/manager.py` (additive).** `Ask.__slots__` gains `meta`; `Ask.ok(value, meta=None)`. At the single
   success site (`manager.py:301`): if `value` is a `Reply` (a `str` subclass), set `meta` to a fresh,
   JSON-plain copy (str, int, finite float, bool, None, list, dict only; anything else is an error) and pass
   `str(value)`; otherwise pass `value` through **unchanged**. The tool path gets the same unwrap only if
   `answer_with_tools` returns a `Reply` first. The WIT contract is unchanged; `meta` is information about the
   call and confers no authority.
2. **`augment/backends/openrouter.py` (new, canonical harness model access).** The battery's
   `run_inloop.py` backends stay frozen for battery reproducibility.
   - `Reply(str)` with `.meta`.
   - `ChatBackend.from_profile(profile, *, key=None, transport=None, endpoint_snapshot=None)`. Accepted profile
     keys: Kevin's `provider`, `slug`, `temperature`, `max_tokens`, plus `reasoning` (an OpenRouter reasoning
     object, e.g. `{"effort": "none"}`). **Unknown keys fail closed.** New key names are flagged to Kevin for
     agreement (P0).
   - Request: `model`, `messages`, `max_tokens`; `temperature` only when not `None` (`0.0` is sent);
     `reasoning` when given; `provider: {order: [<slug>], allow_fallbacks: false, require_parameters: true}`;
     header `X-OpenRouter-Metadata: enabled` to learn the served provider. No `usage.include` (deprecated).
   - `effective_settings()` returns the serialized request settings and this module's sha256. `check_profile()`
     compares (a) the serialized request with the profile and (b) the profile with a frozen snapshot of the
     pinned endpoint's `supported_parameters` (from `/api/v1/models/{slug}/endpoints`, saved in
     `augment/backends/snapshots/`), and raises `ProfileMismatch` before any call (e.g. temperature for an
     endpoint that does not support it, `effort: "none"` for a reasoning-mandatory model). A handle's
     non-empty `sampling` is refused, so a grant cannot override the frozen profile.
   - `meta`: `provider` (served, from `openrouter_metadata`), `provider_requested` (the pinned slug), `model`
     (the response's `model`, verbatim), `system_fingerprint`, `prompt_tokens`, `completion_tokens`,
     `reasoning_tokens`, `cost` (`usage.cost`, USD; `None` if absent), `latency_ms`, `request_bytes`,
     `generation_id`. Never headers, never the key.
   - `JevBackend.from_profile(...)`: `POST /api/alpha/decisions` with `state` = the whole prompt,
     `questions.choice = {type: "choice", instructions: <profile.jev_instruction>, criteria: <options parsed from
     "N: description" lines>}`; reply text = the chosen key. `meta` adds `distribution` (the returned
     `probabilities`), `draw` (the returned `choice`, which is the argmax — the API samples nothing),
     `confidence`, and `cost` / tokens from `usage.{input_tokens, output_tokens, cost}`. The fixed instruction
     sentence lives in the profile, so it is part of what Kevin freezes. This implements Kevin's proposal;
     B1 item 2 lists it as Jim's decision (P0).
   - Key: an explicit argument or `OPENROUTER_API_KEY` from the environment; never in `repr`, exceptions or
     logs. Transport errors raise so the manager maps them to `backend-unavailable`.
3. **`experiments/battery/openrouter_backend.mjs` (opt-in only; defaults unchanged).** Options `provider`
   (pin + no fallbacks), `temperature: null` (omit), `metadata: true` (header, and record served provider,
   model and `usage.cost` in the ledger), and `stateLimit` for Jev (default stays 4,000). **Bug fix:** Jev cost
   and tokens are read from `usage.{input_tokens, output_tokens, cost}` (today it reads chat keys and records
   $0). Needed by P5's live step.
4. **Registry:** `prompt_regime` column in `experiments/harness/registry.csv` (blank for existing rows), exposed
   by `spec.py`; rows for Experiment 1 Tier A and Tier B.
5. **Guard test** `tests/test_harness_pin_guard.py` (internal hygiene): the eight pinned files other than
   `augment/manager.py` are byte-identical to `7cc1600`. It exists once P2 merges; P3 and P4 run it after rebasing
   onto that `main`.
6. **Tag and re-pin manifest,** after the live preflight: annotated tag `harness-a12-v1`;
   `integration/harness-a12-v1-repin.md` with the full 40-character commit, the new sha256 of each pinned file,
   the re-pin procedure (check out detached at the tag, edit `harness.commit`, re-freeze before any screen or
   paid run), the `CODE_ID` consequence, and a proposal to add `augment/backends/openrouter.py` to
   `HARNESS_FILES`.

## 3. Verification

- Offline unit tests (injected transport): request body per profile (pinning, `require_parameters`, header,
  temperature omitted when `None`, `0.0` sent, reasoning), `ProfileMismatch` before any call, unknown-key
  refusal, `meta` extraction and JSON-plainness, key absent from `repr`/errors, error mapping, Jev request and
  `meta`. Existing `tests/test_augment*.py` green; the `str`-only unwrap leaves other backends unchanged.
- **Compatibility (offline):** in a scratch directory outside any git repository, a copy of `experiment1/` (from
  `main` after P1) with a `git archive` export of the `ac-p2-harness` head at `./baseAgent`. Kevin's real
  `MediatedClient` drives the new backend over a scripted transport; assert `meta` reaches the receipts, the
  cost and drift readers accept it, and replay equality holds.
- **Live preflight (hard cap $0.40, cumulative across chat and Jev):** spend enforced in code before each call —
  chat: reserve `max_tokens` × the snapshot's listed prices plus the prompt; Jev (input-billed): reserve the
  serialized request's tokens × Jev's input price from Kevin's shipped price list
  (`experiment1/results/pricing/openrouter_models_20260929.json`) — and refuse at the cap. One cheap non-reasoning open-weights model served by several
  providers, pinned to one; a few calls; assert served provider = pinned, `model` recorded. One negative call
  pinned to a provider that does not serve the model must error (fallbacks off). A few Jev calls (input-only
  billing) with `distribution` recorded. The key is read from `.env` inside the Python process, not exported.
  Actual spend reported from receipts.
- `@security` (key handling, Python and Node); `@code-hygiene`; merge.

## 4. Out of scope, and decisions routed to P0

A12 item 7 (adopting Kevin's `run_period` fixes into the harness) is Jim's decision (P0). The battery's
`run_inloop.py` instruction duplication and hard-coded prices are reported, not changed.

## 5. Steps

| # | Step | Depends |
|---|---|---|
| 0 | Pinned-file drift check | done |
| 1 | `Ask.meta` + `manager.py:301` unwrap + tests | — |
| 2 | Endpoint snapshots for the chosen live model(s) | — |
| 3 | `openrouter.py` chat + Jev backends + offline tests | 1, 2 |
| 4 | Node opt-in options + Jev cost bug fix | — |
| 5 | Registry column + rows | — |
| 6 | Guard test | 1 |
| 7 | Compatibility test with Kevin's `MediatedClient` | 3, P1 |
| 8a | `@security` key-handling review (Python backend) | 3 |
| 8 | Live preflight (`experiments/harness/a12_live_preflight.py`; $0.40 cumulative) | 3, 8a |
| 9 | `@code-hygiene`; merge; tag; re-pin manifest | all |
