# Changelog

All notable changes to baseAgent are documented here. The format follows
Keep a Changelog (version 1.1.0); see `STABILITY.md` for what is public. The package is
private and is never published.

## [Unreleased]

## [0.2.9] - 2026-11-03

A correction to GPT-6 Luna's entry in the uniformity manifest. Its core profile now states `"temperature": null`, as
`claude-haiku-4.5`'s does. No code changes. The request Luna sends, its `params_digest` and `context_digest`, and the
policy pin are all unchanged: temperature is still not sent. A test now checks every manifest profile against the
configuration's required keys.

### Why

Experiment 1's configuration requires the key `temperature` in a model profile. The 0.2.8 entry left it out, so
`resolve_arm` refused Luna when a market run's manifest was built, a step the screen doesn't reach (Kevin Vallier's
report of 3 November 2026). Environments on earlier wheels are unaffected.

## [0.2.8] - 2026-11-03

A roster addition for Experiment 1: GPT-6 Luna (`openai/gpt-6-luna`) at OpenAI (`openai`), with reasoning effort
"none", in the core condition only, and the backend change it needs: `augment/backends/openrouter.py` now handles an
endpoint's long-prompt price tiers. No market, agent, prompt, driver or analysis code changes. The uniformity manifest
(every entry's `context_digest`), one endpoint snapshot, one evidence file, the policy pin, the pricing check's roster
and the tests that pin them change.

### Why

Kevin Vallier proposed Luna on 26 October 2026 and agreed the entry on 3 November 2026, with the temperature caveat. In
his checks on the reliability screen's 240 prompts, from his own account, Luna with reasoning effort "none" reported 0
reasoning tokens on every reply. Capped at 8 output tokens it answered all 240, every reply usable, at 5 output tokens
per reply, every call served by OpenAI, for $0.017 in all. With `require_parameters`, OpenRouter refused temperature
0.0 and 1.0 for this endpoint ("No endpoints found that can handle the requested parameters"). So Luna runs at OpenAI's
documented default temperature and has no temperature-zero cells. Entry: Jim Caton, 3 November 2026.

### Added

- **Manifest entry** `gpt-6-luna` core only. Its profile sends reasoning `{effort: "none"}`, at most 8 output tokens
  and seed rule `call-identity-v1-int31`, and no sampling parameter: the `openai` endpoint lists none of them.
- **Snapshot** `augment/backends/snapshots/openai__gpt-6-luna.endpoints.json` (sha256 `262392101a688723…`, fetched
  2026-11-03T16:26:39Z): OpenRouter's public endpoint listing. The pinned `openai` endpoint's standard price is $0.10
  per million input tokens and $0.50 per million output tokens.
- **Evidence** `experiments/harness/evidence/gpt6luna_probes_2026-11-03.json` (sha256 `a22e823bc9f3c683…`): the
  summaries of Kevin's three checks (26 October reasoning, 2 November capped, 3 November temperature), copied verbatim.
- **Policy rows**: six `provider_fixed` rows for `gpt-6-luna` @ `openai`, each equal to the core standard:
  - `temperature` 1, `top_p` 1, `frequency_penalty` 0 and `presence_penalty` 0, OpenAI's documented defaults (OpenAPI
    spec, openai/openai-openapi commit 73e5f9e0). The temperature row is approved by Kevin and Jim with the caveat;
    the others rest on gpt-4.1-mini's documented basis;
  - `top_k` and `min_p` 0 under the absent-sampler rule, as for gpt-4o-mini and gpt-4.1-mini.
- **Policy pin** `fd3313f8…` (was `9c2f7a7b…`).

### Changed

- **Long-prompt price tiers** (`augment/backends/openrouter.py`; Jim Caton, 3 November 2026). Luna's listing carries
  `pricing.overrides`: higher prices from 272,000 prompt tokens. Before 0.2.8 any such field failed every price read
  closed, so Luna could not be priced, reserved or drift-checked. Now:
  - `endpoint_tariff` accepts `overrides` only as a non-empty list of tiers, each with an integer `min_prompt_tokens`
    above 0 and every other value a valid price; anything else still fails closed. The tariff it returns is the base
    rate, unchanged for every caller: a tier is never a priced component.
  - `endpoint_tier_floor` gives the lowest tier threshold, or none.
  - Before a call (`answer` and `build_request`), a request whose prompt could reach that threshold is refused with
    `ProfileMismatch`, and no call is made. The bound can't undercount: the prompt's UTF-8 bytes plus 64 tokens for
    the message template (`TIER_MARGIN_TOKENS`). Experiment 1's prompts are about 690 tokens.
  - After a call, a reported `prompt_tokens` at or above the threshold is never priced at the base rate. It is named
    in `usage_invalid`, and the count is kept as `tier_breach`. The coordinator settles it at its reservation and
    halts the directory (an accounting halt), as for any invalid usage.
- **Every entry's `context_digest` changes in 0.2.8**, because it binds `openrouter.py`'s sha256. All 25 entries are
  rebuilt; the digest rebuild changes neither `params_digest` nor the policy pin. The 0.2.5 Gemma 4 test fixture is
  rebuilt the same way. Endpoints without tiers behave exactly as before. Models already running keep their own
  environments and wheels (0.2.7 and earlier), pinned to their own digests.
- **A changed dated model name is blocking drift** (`experiments/harness/check_snapshot_drift.py`; Jim Caton,
  3 November 2026). The endpoint `name`, which carries the dated model version ("OpenAI | openai/gpt-6-luna-20260922"),
  joins the blocking fields, matched by tag. A live check of all 18 snapshots on 3 November 2026 found no name that
  differs from its snapshot, so the rule applies to every snapshot. The script is not part of the code identity or of
  any digest.
- **The flex and priority tiers** (Jim Caton, 3 November 2026: record and reconcile, no code change). OpenRouter's
  receipt names the provider "OpenAI" for the pinned `openai` endpoint and for `openai/flex` and `openai/fast` alike,
  so the receipt can't tell them apart; costs are recorded per call and reconciled against the standard rate in the
  cost report after the screens.
- **The pricing check's roster** (`experiments/harness/manifest_preflight.py`) names `gpt-6-luna` and prices it at core
  only (`PRICING_CORE_ONLY`), because it has no t0 entry.

### Unchanged

`allowed_exceptions`, `policy_exceptions` and `reasoning_reporting` are unchanged: reasoning is sent, and provider
"OpenAI" already has its reporting row. The other entries' profiles and `setup.py` are unchanged; the wheel carries
the new manifest, pin and backend as it carries every release's. `simulation_code` changes, because it covers the
backend, the manifest and the snapshots, so 0.2.8 needs its own configuration (v21) and approval. The runs pinned to
0.2.7 are unaffected.

## [0.2.7] - 2026-10-22

The run-level reasoning rule for Experiment 1, decided by Kevin Vallier as PI on 22 October 2026, with Jim Caton's
support. The manifest, the snapshots, the policy pin and the backend are unchanged.

### Why

gemini-3.1-flash-lite, whose lowest thinking level is "minimal" rather than off, stopped its v18 cohort-2 confirmatory
runs on one reply that reported 2 reasoning tokens, in 117,213 attempts. Under 0.2.6 any reasoning reply halts the whole
model directory, and lifting a halt starts a new cohort. At that rate the remaining confirmatory runs would very likely
meet more such replies, so gemini could not finish.

### Changed

- **A reasoning reply in a MARKET RUN no longer halts the model directory** (`baseagent/production/llm_runner.py`). The
  reply never reaches the market, as before, and its receipt keeps its meta as evidence. Then:
  1. a `set_aside` record (`why: reasoning`) is written into the run's journal and `ReasoningSetAside` stops the run;
  2. `run_task` moves the journal aside as `<key>.journal.jsonl.reasoning-<k>`, where it is kept and never published;
  3. it appends the case to `REASONING_SET_ASIDE.jsonl` (cohort, cell, phase, seed, run key, journal, receipt, reason);
  4. it makes a fresh run on the **same seed**, so the pre-registered seed list is unchanged.

  The ledger row is written before the move, under the name the move will give, and is never written twice, so a
  stop at any point neither loses nor double-counts a case. A journal that carries the record, left by a process that
  stopped before the move, is set aside on the next attempt. The retry is a loop in `run_task`, not recursion. On reopening, `_rebuild` treats a recorded set-aside as resolved, not as a new halt. `reasoning_set_asides()`
  reads the ledger.
- **The cap.** The directory still halts (`ReasoningBreach`) when a cell's set-asides in the current cohort and phase
  exceed 5% (`REASONING_SET_ASIDE_SHARE`) of its planned runs, or when no planned size is known. `Coordinator.run` records
  the planned runs per (cell, phase) from its task list, and refuses a task list that repeats a (cell, phase, seed).
  Every stage entry point passes its stage's whole seed list, so the denominator is that cell's planned runs.
- **Cohort rollover** now also moves set-aside journals (`*.journal.jsonl.reasoning-k`, and the existing
  `.unstarted-k`) into `cohort<k>/`, so they never count as the new cohort's records.
- **Standalone calls are unchanged:** a reasoning reply in a screen or a diagnostic record still halts the directory.

### Unchanged

The detection of reasoning is unchanged: `reasoning_tokens` above 0 or unreported, `reasoning_present`, and `<think`.
The analysis code is unchanged: a set-aside run never publishes a result, so the analysis sees one result per seed.
`simulation_code` changes, because it covers `llm_runner.py`, so 0.2.7 needs its own configuration (v20) and approval.

## [0.2.6] - 2026-10-22

A roster change for Experiment 1, prepared for Kevin Vallier's decision as PI: Gemma 4 31B (`gemma-4-31b-it`) moves
from Crusoe (`crusoe/bf16`) to DeepInfra's fp8 endpoint (`deepinfra/fp8`). No market, agent, prompt, driver, backend or
analysis code changes. The manifest and the tests that pin it change; the snapshot and the policy pin don't.

### Why

Crusoe's capacity on OpenRouter refused 117 of 596 calls (19.6%) in a 20-minute probe, up to 9 in a row. Experiment 1's
core screen for Gemma 4 stopped under Part A item 22 after Crusoe refused 18 of its first 80 calls. Under the runner's
exact request, `deepinfra/fp8` refused none of 586, with 0 reasoning tokens, no reasoning fields, and every reply
usable (`Projects/AgenticCapital/integration/gemma4-endpoint-probe-2026-10-22.json`, branch `docs/t51-battery-recommendation-2026-10-22`).

### Changed

- **Gemma 4's core and t0 entries** move to `deepinfra/fp8`. fp8 is R2's stated precision for open-weights models. The
  endpoint lists all eight standard parameters, so every one is sent at the standard value, with no provider-fixed value
  or recorded deviation. Reasoning off is sent and checked on every call. DeepInfra already has a `reasoning_reporting`
  row.
- **R2's named bf16 exception** for `crusoe/bf16` is removed: it admits no entry now, and the manifest refuses an
  exception that admits nothing. R2 itself is unchanged. The exception mechanism stays tested on 0.2.5's Crusoe entries
  (`tests/fixtures/gemma4_crusoe_bf16_v025.json`).

### Unchanged

The snapshot `google__gemma-4-31b-it.endpoints.json`, frozen on 18 October, already lists `deepinfra/fp8`, so it isn't
re-fetched. The policy blocks and their pin, every other entry, and the backend's code are all unchanged.
`simulation_code` changes, because it covers the manifest, so 0.2.6 needs its own configuration and approval.

## [0.2.5] - 2026-10-21

A fix to the reasoning check, for Experiment 1's gemini-3.1-flash-lite. The manifest, the snapshots, the policy pin and
every policy block are unchanged.

### Fixed

- **A thought signature alone is no longer read as reasoning** (a deliberate narrowing of a fail-closed safety check). gemini-3.1-flash-lite at Google Vertex halted on its
  first call of the core screen (kind reasoning-breach, "reasoning_present is True"). It reported 0 reasoning tokens,
  1 completion token and a normal stop. Gemini 3.x attaches an opaque thought signature to its replies, and OpenRouter
  passes it on as a `reasoning_details` entry of type `reasoning.encrypted`. The fail-closed check counted any
  non-empty `reasoning_details` as reasoning. For gemini-2.5-flash-lite with reasoning off, Google AI Studio returned
  no `reasoning_details` at all (`manifest_preflight_2026-10-02_core_probe_gemini-int31.json.gz`).

  `augment.backends.openrouter._signature_only` exempts a reply only when every one of these holds:
  - `reasoning_tokens` is reported, and is exactly 0;
  - `reasoning` and `reasoning_content` are empty;
  - every `reasoning_details` entry is a `reasoning.encrypted` dict whose keys are only `type`, `data`, `format`, `index`
    and `id` (any other key, text or summary included, withholds the exemption);
  - the content is a plain string without `<think`.

  Such a reply has `reasoning_present` False, and its meta carries `reasoning_signature_only: true`, written only then
  (like `usage_invalid`), so every exemption is on the record and every other reply's meta is unchanged. Anything else
  is decided exactly as before.
- **Every manifest entry's `context_digest` is re-recorded.** The digest binds the backend module's source, so the
  backend change moves it for all 24 entries. `params_digest`, the snapshots and the policy blocks are unchanged.

  Operator decision: Jim Caton, 21 October 2026. The reading of Part A's entry condition, "reasoning off" as 0
  reasoning tokens and no reasoning text, is put to Kevin Vallier as PI.

### Unchanged

Every other check of the reasoning contract is unchanged: the halt on `reasoning_tokens` > 0, the halt on an unreported
count, and the `<think` test. `simulation_code` changes, because it covers the backend module, so 0.2.5 needs its own
configuration and approval.

## [0.2.4] - 2026-10-21

A roster change for Experiment 1: gemini-3.1-flash-lite at Google Vertex (`google-vertex/global`) replaces
gemini-2.5-flash-lite at Google AI Studio. No market, agent, prompt, driver or analysis code changes. The uniformity
manifest, one endpoint snapshot, one evidence file, the policy pin and the tests that pin them change.

### Why

OpenRouter's upstream quota for gemini-2.5-flash-lite refused calls in waves ("temporarily rate-limited upstream").
Experiment 1's pilot for it stalled at 12 of 50 runs. A probe from a separate account refused 164 of 529 calls (31%)
over 30 minutes, up to 12 in a row. Google has limited access to the 2.5 models since 18 September 2026. Under the
runner's request, gemini-3.1-flash-lite refused none of 1,159 calls, at Vertex and at AI Studio. It reported 0
reasoning tokens with reasoning off, every reply was usable, and it honoured temperature. Operator decision: Jim
Caton, 21 October 2026 (`Projects/AgenticCapital/integration/report-to-kevin-2026-10-21-gemini-replacement.md`).

### Added

- **Manifest entries** `gemini-3.1-flash-lite` core (temperature 1.0) and t0 (temperature 0.0) at
  `google-vertex/global`. Their profile is gemini-2.5-flash-lite's with the slug and provider changed: `top_p` 1, at
  most 8 output tokens, reasoning off, seed rule `call-identity-v1-int31`.
- **Snapshot** `augment/backends/snapshots/google__gemini-3.1-flash-lite.endpoints.json`: OpenRouter's public endpoint
  listing, fetched 2026-10-21.
- **Evidence** `experiments/harness/evidence/gemini31_replacement_probe_2026-10-21.json`: aggregate counts from the
  probe (1,984 calls, $0.31, on Jim's account rather than the T5-1 run account) and the Google documentation checked.
- **Policy rows** for provider "Google" and the exact slug `google/gemini-3.1-flash-lite`, the same recorded
  deviations as gemini-2.5-flash-lite's:
  - `top_k` 64 (fixed, per Google's Gemini 3.1 Flash-Lite model page);
  - `frequency_penalty` and `presence_penalty` undocumented;
  - `min_p` provider-fixed at 0 under the absent-sampler rule.
- **Policy pin** `9c2f7a7b…` (was `ae8c5070…`).

### Unchanged

gemini-2.5-flash-lite's entries, snapshot and policy rows stay, as the record of the model it replaces. The other
entries, `reasoning_reporting` and the wheel's build inputs are unchanged. `simulation_code` changes, because it
covers the manifest and the snapshots, so 0.2.4 needs its own configuration and approval. The runs pinned to 0.2.3
are unaffected.

## [0.2.3] - 2026-10-19

A packaging fix. On an installed 0.2.1 or 0.2.2 wheel the uniformity conformance gate always failed closed, so every
paid stage was refused. The manifest, its entries, its evidence hashes, the policy pin and every policy block are
unchanged. Paid runs stay refused until the T5-1 approval artifact exists.

### Fixed

- **The installed conformance gate now finds the manifest's evidence files.** `check_manifest` reads the evidence
  file of each `reasoning_reporting` row (two `experiments/harness/evidence/manifest_preflight_2026-10-02_*.json.gz`
  files, four rows) relative to `augment.backends.uniformity_manifest.EVIDENCE_ROOT`. That was the repository root in
  a checkout, but site-packages in an installed wheel, and the wheel did not carry the files. So
  `baseagent.production.conformance.verdict()` failed with four "evidence: file ... not found (fail-closed)" failures,
  and `llm_runner.conformance_gate` refused every paid stage (screens, pilot and the rest). Tests and the end-to-end
  rehearsal run from the repository tree, so none of them caught it. Operator decision (Jim Caton, 19 October 2026):
  ship the evidence inside the wheel.
  - `setup.py` reads the list of evidence files from the manifest being packaged. It ships each one
    byte-identically at its repository path under `baseagent/production/_harness/`, beside the manifest and policy
    pin copies. A missing file, a path that is not plain and relative, or a SHA-256 that differs from the manifest's
    fails the build.
  - `conformance.EVIDENCE_ROOT` is the repository root in a checkout (unchanged) and `_harness/` in an installed
    wheel, with the same test that already selects the manifest's copy. `verdict()` passes it to `check_manifest`
    explicitly. `uniformity_manifest.EVIDENCE_ROOT`, the default for other callers, resolves the same way. The files
    are still checked against the manifest's SHA-256. A missing or altered file still fails closed.
  - The 0.2 code identity (`identity.v02_data_files`) now also lists the evidence files. Each is keyed by its
    repository path, so an installed identity still equals a checkout's. Installed, they are verified against RECORD
    like the manifest copy. This adds two keys to `framework_files`, in checkouts and installs alike; nothing else in
    the identity changes.

### Changed

- **The documented build inputs** (`docs/operator/install-0.2.md` step 1, and its copy in
  `docs/operator/release-0.2.0.md`) add the two evidence files to the `git archive` list. `t32_installed_identity.py`
  and `t31_driver_acceptance.py` export them too.

## [0.2.2] - 2026-10-18

Kevin's roster decision of 13 October 2026 for Experiment 1 (consolidated report, item 1): Gemma 4 31B at
`crusoe/bf16` takes gemma's place, and llama's place is left empty. Experiment 1's pins move only through the T5-1
amendment, never through a release, and paid runs stay refused until the T5-1 approval artifact exists.

### Added

- **`google/gemma-4-31b-it` pinned to OpenRouter's `crusoe/bf16` endpoint.** Its public endpoint listing is frozen as
  `augment/backends/snapshots/google__gemma-4-31b-it.endpoints.json` (fetched 2026-10-18T03:16:44Z). The pinned
  endpoint is bf16, status 0, at $0.14 / $0.40 per million input / output tokens, and it lists all eight standard
  parameters. The uniformity manifest (`experiments/harness/llm_uniformity.json`) has core and t0 entries for it:
  every standard parameter is sent, reasoning is sent off (`{"enabled": false}`, as for gemini-2.5-flash-lite), the
  seed rule is `call-identity-v1-int31`, and the provider is pinned with fallbacks off. No `provider_fixed` row is
  needed, so the policy pin is unchanged. The production recipe derives its price from the snapshot.
- **R2's one named precision exception.** R2 stays as it was: open-weights models run at fp8. The checker now reads an
  optional `precision.exceptions` list. A row names one model slug, one pinned endpoint and one quantization, with a
  reason, an approver and a date. It admits only an open-weights entry with exactly that slug and endpoint whose
  snapshot quantization is the row's. Any other entry fails R2 with the same message as before. A malformed,
  duplicate, "pending" or unused row fails. The block sits beside R2 in `precision`, outside the policy pin. The
  manifest has one row: `google/gemma-4-31b-it` at `crusoe/bf16`, bf16, "Kevin's roster decision of 13 Oct; sole
  open-weights model". Its approver is Kevin Vallier (PI), who chose this option and asked to be recorded as the
  approver (PR #150 comment of 18 October 2026; #123 comment 6245862523), with Jim Caton (operator, 18 October
  2026). The manifest schema gains `precision.exceptions`.

### Known risks

- **Reasoning off is not yet verified at Crusoe.** Gemma 4 has a configurable thinking mode. No preflight has shown
  that Crusoe honours `reasoning: {"enabled": false}` (0 reasoning tokens); DeepInfra did not honour it for
  qwen3-14b. Crusoe has no `reasoning_reporting` row, so a missing reasoning-token count halts the run (fail-closed).
  A capped preflight at core and t0 is needed before any paid run.
- **Capacity.** Kevin's exploratory screen recorded 176 refused attempts at Crusoe over twelve hours at one call at a
  time; the snapshot's one-day uptime was 97.6%.

## [0.2.1] - 2026-10-13

The release Experiment 1's final runs pin (T5-1, D32). Paid runs stay refused until the T5-1 approval artifact exists.

### Added

- **The v15 market in five more languages, and as a Wasm module** (plan items T4-1 to T4-7; decisions D5, D6, D10):
  `ports/c/cda_v15`, `ports/cpp/cda_v15`, `ports/rust/cda_v15` (also built for `wasm32-wasip1` and run by wasmtime),
  `ports/julia/cda_v15` and `ports/endojs/cda_v15` (plain Node, or SES `lockdown()` with an explicit `--ses`). Each
  reimplements CPython's generator (`docs/specs/rng-cpython-mt19937.spec.md`) and the v15 market
  (`docs/specs/cda-v15.spec.md`) with no third-party dependency. Each reproduces Experiment 1's control record: all
  44,000 control runs at draw level, the 132 saved streams by replay, and every generator vector
  (`experiments/harness/evidence/cda_v15_port_*_2026-10-13.json`).
- **Cross-port conformance** (plan item T4-8; decision D11): the batch protocol `conformance/PROTOCOL.md`, the port
  registry `conformance/ports.json`, the harness `experiments/harness/cda_v15_port_conformance.py` (with a Python
  reference), and `.github/workflows/conformance.yml`, which checks every port on pull requests (a fast subset) and
  nightly (the full record).
- The v15 specification clarifies the order of effects in a trade (§5.1), makes the draw order and IEEE evaluation
  normative for ZIP (§6.3), and allows one shared GD history (§6.4). All five ports raised these points.
- **The shared LLM gateway** (plan item T4-9; decision D25): `serve/llm_gateway.py`, one Python process on a
  Unix-domain socket that speaks the client protocol v1 (`docs/specs/gateway-client-protocol.md`). It meets the server
  conditions of `@security`'s placement review: a 0700 directory and a 0600 socket with no TCP listener; peer
  credentials checked and audited; the closed request shape; per-session `PersistentCapabilityManager`s with one
  attenuated `ModelAccess` per agent and durable revocation; a request record synced to the journal before every call;
  replay sessions with no backend; no sealed backend in a CI run; every LLM10 limit set explicitly; keys loaded only
  through `serve/secrets_providers.py`. Entry point `python -m serve.llm_gateway serve --config <file>`. Operator
  guide: `docs/operator/gateway-0.2.md`. Tests: `tests/test_llm_gateway.py`. Not packaged (it runs from a checkout,
  like the rest of `serve/`). Its configuration's closed shape and loader are `serve/gateway_config.py`; the
  configuration file must be owned by the gateway's uid and not group- or other-writable.
- `augment.sealed.is_ci_run()` (was the private `_ci`): whether the environment marks a CI run.
- `serve.store.PersistentPolicyStore` takes `check_same_thread` (default unchanged), so the threaded gateway can share
  one connection behind its own lock.

### Added (T5-1: the paid-path gate and run custody; Experiment 1's amendment is a draft for Kevin's and John's approval, D26)
- **The 0.2 paid-path gate:** `identity.require_paid_v02` reads the declared commit, wheel SHA-256 and approval from
  Experiment 1's configuration; it refuses unless the committed approval artifact matches, and the installed wheel and
  the recomputed identity verify. `require_verified_v02` takes `declared_commit`, `declared_wheel_sha256` and
  `installed` (checking direct_url.json `archive_info.hashes.sha256` through `check_wheel_hash`). `llm_runner.require_verified`
  routes the paid path to it when the 0.2 driver is bound; the 0.1 check is unchanged.
- `production.science_module` maps a module name through the bound simulation's `SCIENCE_MODULES` (the 0.2 driver's
  `screen02` and `diagnostics02`).
- Experiment 1 (not part of the package): the draft configuration `experiment1_v16.json` and the 0.2 science scripts;
  `spec/AMENDMENT-T5-1-0.2.0-draft.md`. Paid runs stay refused until the amendment is approved and its artifact
  committed. The wheel `v0.2.0` predates this wiring, so the final runs need the release that contains it.
- **Paid market runs take endowment custody:** `client_for(...).for_run` builds an `EndowedClient` with the per-trader
  budget the configuration declares (`llm.trader_budget_paid`, read by `llm_runner.run_trader_budget`) when the bound
  driver declares `CUSTODY = 'endowment'`; `Coordinator.run_task` uses it. Before this, the production factory built a
  client-custody `MediatedClient`, which the 0.2 driver refuses. Screens and diagnostics keep the factory's client.
- `require_paid_v02` refuses an interpreter other than the configuration's `harness.python` (T5-1-a).

## [0.2.0] - 2026-10-13

0.2 is the release AgenticCapital's Experiment 1 moves to before its final runs (decision D21). 0.1 (`v0.1.0` =
`281a8de`, the code behind the experiment's existing record) is maintained on `release/0.1`. The work was sequenced by
the integration plan (`Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/PLAN.md`); every item
below has its own pull request with its reviews and evidence.

### Highlights
- **One v15 market, specified and reproduced.** `docs/specs/cda-v15.spec.md` specifies Experiment 1's market. Test
  vectors are pinned in `docs/specs/cda-v15-vectors/`, and the random-number generator is specified in
  `docs/specs/rng-cpython-mt19937.spec.md` (T1-6, T1-7).
- **`baseagent.markets.cda` reproduces Experiment 1's control record** exactly: all 44,000 control runs at draw level
  and all 132 saved streams by replay (`experiments/harness/cda_v15_conformance.py`; T2-1 to T2-3, T2-10).
- **Experiment 1's 0.2 driver** (`Projects/AgenticCapital/experiment1/sim/ac_sim02.py`; T3-1) runs on that market,
  without the four 0.1 workarounds. It passes the replay oracle (44,000 runs, 132 streams), and its scripted LLM runs
  match v0.1.0's (15 journals and 1,756 prompts identical). It runs from a checkout or from a hash-pinned installed
  wheel (T3-2). Paid runs on it stay refused until the final runs are re-pinned (T5-1).

### Added
- **The v15 event stream:** `CDAMarketModel(..., recorder=...)` (kevin_cda), `baseagent.markets.cda.v15` (T2-3).
- **Experiment 1's prompt inputs as granted, read-only views:** treatments `exp1:A` and `exp1:B` in
  `baseagent.markets.cda.information`; `exp1_prompt` renders from the views only (T2-4).
- **Endowment custody of model handles:** `baseagent.production.decider.endowment_custody` and `EndowedClient`. A finite
  per-trader budget is required (or an opt-out is recorded), the handles are revocable, and journal-before-call is kept.
  `ModelAccess.charge` can only lower a budget (T2-5).
- **The decision protocol's no-substitution mode:** `request_choice(..., on_unusable=NO_QUOTE)` and the public, total
  `classify_reply` (T2-6).
- `baseagent.mutation.mutate_boolean`: the framework imports no model (T2-7).
- **A documented API for the double-auction pathway** (plan item T2-8; `docs/specs/baseagent-api-0.2.request.md`).
  Each surface below is public as `STABILITY.md` lists it:
  - `baseagent.markets`: the market, packaged. `baseagent.markets.zi_traders` (was `models/zi_traders.py`) and
    `baseagent.markets.cda` (was `models/cda/`): `CDAMarketModel`, the strategies, institutions, information views,
    `exp1_prompt` and the v15 market `v15`. Behaviour is unchanged: the 132 saved v15 streams and the draw-level
    conformance check reproduce.
  - `baseagent.production`: Experiment 1's production layer, packaged (was `experiments/agenticcapital_production/`):
    the decider, `MediatedClient` and endowment custody, journal-before-call, the code identity and the conformance
    gate. `identity.PRODUCTION_DIR` is now `baseagent/production`, and `identity.HARNESS_FILES` also hashes the moved
    market, the alias shims and `baseagent/_alias.py`.
  - `augment.__all__` gains the decision protocol: `llm_choice`, `Choice`, `request_choice`, `request_value`,
    `classify_reply`, `parse_index`, `parse_int_in_range`, `encode_choices`, `tally_decisions`, `SUBSTITUTE` and
    `NO_QUOTE` (both modes documented).
  - `augment.sealed`: the sealed-backend recipe (`freeze_profile`, `profile_sha256`, `sealed_backend`,
    `check_manifest`, `assert_session`) and `ScriptedBackend` for tests. `sealed_backend` refuses a network backend in
    a CI run. The backends' internals (`augment.backends.*`) stay not covered.
  - `augment.gateway_client` and `docs/specs/gateway-client-protocol.md`: the shared gateway's client protocol v1
    (Unix-domain socket, decision D25; a closed request shape of `session`, `aid`, `oid`, `ps`, `prompt`) and its
    Python client. The gateway itself is plan item T4-9.
- **Experiment 1's 0.2 driver on an installed baseAgent** (plan item T3-2; `docs/operator/install-0.2.md`). The driver
  imports packaged names only and chooses its framework with `EXP1_FRAMEWORK` (`checkout` or `installed`). Its code
  identity, computed from the installed files, equals a checkout's at the same commit. The commit comes from
  `direct_url.json` (`vcs_info.commit_id`) or from `baseagent/_commit_stamp.txt`, which `git archive` fills in
  (`.gitattributes` export-subst). Every framework file must match RECORD. Editable installs are refused. `setup.py`
  ships byte-identical copies of the uniformity manifest and its policy pin as `baseagent/production/_harness/`, and
  `exp1_prompt.render_prompt` takes `path`. Checked end to end by `experiments/harness/t32_installed_identity.py` and
  `tests/test_installed_02.py`. Paid runs on the 0.2 driver stay refused until T5-1.
- Tests: `tests/test_api_02.py` (each surface, the PEP 420 guard, the old paths as aliases, the tutorial's imports
  against this file's names) and `tests/test_gateway_client.py` (against a fake in-process server).

- **Tools and evidence:**
  - the replay oracle `experiments/harness/exp1_replay_oracle.py` (T0-3);
  - the trace exporter `exp1_trace_export.py` (T1-3);
  - `cda_v15_conformance.py`, `t25_custody_equivalence.py`, `t31_driver_acceptance.py` and
    `t32_installed_identity.py`, with evidence in `experiments/harness/evidence/`.
- **CI:** `.github/workflows/tests.yml`. It runs pytest on Python 3.11 and 3.12 and the DAG checks, and guards that
  release/0.1's pinned files are unchanged from v0.1.0. Dependencies install from a hash-locked
  `.github/ci-requirements.txt` (T0-4).
- **Graphs:** `figures/dags/`, a fail-closed toolkit of auditable architecture and model graphs, with a gallery. The
  integration graph is a regression check (T0-5).
- **Documentation:**
  - `docs/tutorials/zi-vs-llm-on-baseagent.md` and `docs/glossary.md` (T1-5);
  - `docs/migration-0.1-to-0.2.md`, with deprecations (T2-9);
  - `docs/operator/install-0.2.md` (T3-2);
  - `augment/README.md` on custody and the no-substitution mode (T1-2);
  - the API request `docs/specs/baseagent-api-0.2.request.md` (T1-9);
  - the gateway security review `docs/reviews/llm-gateway-placement-2026-10-12.security-review.md` (T1-8; D25: a
    Unix-domain socket).

### Changed
- `baseagent.__version__` is `0.2.0` (`0.2.0.dev0` during development).
- The old checkout paths `models.zi_traders`, `models.cda.*` and `experiments.agenticcapital_production.*` are now
  aliases that resolve to the packaged modules themselves (the same objects, never a second copy;
  `baseagent/_alias.py`). They are not in the wheel. `models/` still has no `__init__.py` (PEP 420): a 0.1 nested
  clone's `models.zi_traders` still resolves to the clone. New code should import the packaged names.
- The tutorial's Route B (`docs/tutorials/zi-vs-llm-on-baseagent.md`) imports `baseagent.markets.cda`.

- The two 0.1 pin guards (`tests/test_harness_pin_guard.py`, `tests/test_failure_labels.py`) apply on the 0.1 line
  only. On 0.2, pinned files may change (D21), and release/0.1 keeps the guards in CI.

### Deprecated
- The 0.1 workarounds are deprecated in 0.2, still work, and are removed no earlier than 0.3: the constructor rebuild,
  the class swap, private fill and settle reads, and direct book writes (`docs/migration-0.1-to-0.2.md`). The old
  checkout import paths are deprecated aliases on the same schedule.

## [0.1.0] - 2026-10-01

**What 0.1.0 names.** The annotated tag `v0.1.0` is commit `281a8de`, the same commit as `harness-a12-v5`, the code
behind Experiment 1's record (its pilot, screens and control runs). The version string alone does not name a code tree:
`harness-a12-v1` (`06fdbc7`) predates `_version.py`, and `harness-a12-v2` to `harness-a12-v5` all report `0.1.0`
though their code differs. Name a 0.1 tree by its commit, or by Experiment 1's code identity, never by the version string.

**The commits Experiment 1 pinned** (tags; Experiment 1's configuration version at each):

| Tag | Commit | Date | Experiment 1 configuration |
|---|---|---|---|
| `harness-a12-v1` | `06fdbc7` | 2026-09-29 | v11 |
| `harness-a12-v2` | `c748d41` | 2026-10-02 | v12 |
| `harness-a12-v3` | `8778721` | 2026-10-05 | v13 |
| `harness-a12-v4` | `f3e034f` | 2026-10-05 | v14 |
| `harness-a12-v5` | `281a8de` | 2026-10-06 | v15 (= `v0.1.0`) |


### Added
- `pyproject.toml`: the `baseagent` distribution, packaging `baseagent` and `augment` (with `augment.backends`)
  and their data (the JSON Schemas and the frozen endpoint snapshots). No runtime dependencies; a `dev` extra
  (pytest, build, jsonschema). Classifier `Private :: Do Not Upload`. `pip install -e .`, as the install guides
  say, now works.
- `baseagent/_version.py`: the single source of the version, read by `pyproject.toml` and `baseagent/__init__.py`.
- `baseagent/errors.py`: `BaseAgentError`, `SchemaError`, `CheckInputError`.
- `baseagent/schemas/`: `trace.schema.json`, `check-report.schema.json`, `llm-uniformity-manifest.schema.json`
  (Draft 2020-12).
- `baseagent/checks/`: `CheckFinding`, `CheckReport`, `verdict_for`, and the runners
  `python -m baseagent.checks.manifest`, `.trace` and `.drift` (outside SemVer).
- `STABILITY.md`, this changelog, and `tests/test_api_lite.py`.

### Changed
- `baseagent.__version__` is `0.1.0` (was `0.0.1-reference`).
- `docs/macos-installation-protocol.md` and `docs/lima-vm-agentic-protocol.md`: the install commands now work and
  say what is installed (`models/`, `experiments/` and `serve/` stay in the checkout).
