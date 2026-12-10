# Stability

**The repository is private; this package is never published.** `pyproject.toml` carries the trove classifier
`Private :: Do Not Upload`, which makes PyPI reject an upload. Install a signed release tag (currently `v1.2.0`; later
`v1.2.N`), never the `release/1.2` branch, or develop from a checkout of `main` (`pip install -e .`); see `docs/CONTRIBUTING.md`.
Experiment 1's 0.2 driver instead uses a non-editable install of a wheel built from a commit and pinned by its SHA-256
(`docs/operator/install-0.2.md`, plan item T3-2).

## Version policy

baseAgent is at **1.x** (currently `1.4.0`, the latest release, on `release/1.4`; `1.3.0` is the latest on
`release/1.3`; `1.2.0` is the latest on `release/1.2`; `1.1.0` is the latest on
`release/1.1`; `1.0.1` is the latest on `release/1.0`; single source `baseagent/_version.py`). 1.4.0 pins
`researchteam v1.4.2`, `agentteams v1.4.5`, and `mathAgents v1.4.0`. 1.2.0 pins
the 1.2 lines of researchteam (v1.2.0), agentteams (v1.2.1) and mathAgents (v1.2.0). 1.1.0 matches the agentteams, researchteam and mathAgents
v1.1.0 releases it pins (the operator, 9 November 2026; it replaces the 2.0.0 label of 6 November, under which no release
was made). <!-- source: Jim, 9 November 2026 --> From 1.0.0 baseAgent follows Semantic Versioning for the public surface below:
- a patch release (1.1.x) only fixes defects;
- a minor release (1.x.0) only adds;
- a change that breaks a public name, signature, documented behaviour or file format waits for 2.0.0.

Every change to the public surface gets a `CHANGELOG.md` entry. Anything not listed here, and every `_name`, may still
change in any release. Maintenance: `release/1.2` was cut from `main` at `59c63f19` for 1.2.0 and takes backports only; `release/1.1` was cut
at the 1.1.0 release and takes fixes on request; `release/1.0`
takes fixes on request; `main` is the next release's line (`docs/release-policy.md`). `0.1` stays maintained on
`release/0.1` for Experiment 1's 0.1 record; Experiment 1's final runs stay pinned to v0.2.x wheels (v0.2.3 for configuration v16; v0.2.4 to
v0.2.9 for the replacement, moved and added models, configurations v17 to v22), with fixes on `release/0.2`. The 0.1
import aliases (`baseagent/_alias.py`) are deprecated and kept through 1.x; they are removed no earlier than 2.0. <!-- source: decision D29 -->
Experiment 1 is reproduced
from its 0.2.x tags and wheels, never from `main` (Experiment 1's `REPRODUCING-v1.0.md`).
<!-- source: Projects/AgenticCapital/experiment1/REPRODUCING-v1.0.md -->

## Public (documented) surface

What is documented here is public; anything undocumented, and every `_name`, is internal.

- `baseagent.__all__`: `Agent`, `Augmentation` (since 1.1), `Capability`, `CapabilityError`, `Endowment`,
  `NO_ENDOWMENT`, `Grid`, `LocaleView`, `Model`, `RNGStream`, `Scheduler`, `RandomActivation`,
  `SimultaneousActivation`; and `baseagent.__version__`. Since 1.1, `Grid.locale_for(..., move_radius=, expose=)`,
  `LocaleView.tally` and the `Neighbour` facets `neighbours()` returns for a view minted with `expose`.
- **Deprecated in 1.1, changed in 2.0:** `LocaleView.neighbours()` on a view minted without `expose` returns agent
  objects and warns (`DeprecationWarning`, once per process); in 2.0 it returns facets. Already in 1.1, an `Endowment`
  refuses an `Augmentation` together with such a view (the operator's ruling of 2026-10-22). <!-- source: Jim's ruling of 2026-10-22 -->
- `augment.__all__`, **except** `augmented_goose_backend`: `Ask`, `AskError`, `CapabilityManager`, `ModelAccess`,
  `ModelBackend`, `assert_tier_ran`, `fallback_share`, `outcome_shift`, `exceeds_noise`, `two_control`,
  `mechanism_report`, `MechanismReport`, `Caveat`, `CaveatSet`, `Decision`, `NO_CAVEATS`, `PINNED_VOCABULARY`,
  `max_prompt_len`, `prompt_prefix`, `deny_substring`, `expires_after_tick`, `max_calls`.
- **The decision protocol** (0.2), in `augment.__all__` and in `augment.llm_choice`: `llm_choice`, `Choice`,
  `request_choice`, `request_value`, `classify_reply`, `parse_index`, `parse_int_in_range`, `encode_choices`,
  `tally_decisions`, `SUBSTITUTE`, `NO_QUOTE`. Two modes of `request_choice`: `on_unusable=SUBSTITUTE` (the default)
  substitutes the caller's `default()` for an unusable reply (`decided_by` "default"); `on_unusable=NO_QUOTE`
  substitutes nothing (`value` None, `decided_by` "none", `reason` from `classify_reply`: "empty", "out_of_range" or
  "unparseable", or the mediated error kind, or "exception"). `augment/llm_choice.py`'s docstring is the contract.
- **The sealed-backend recipe** (0.2), `augment.sealed.__all__`: `freeze_profile`, `profile_sha256`,
  `sealed_backend`, `check_manifest`, `assert_session`, `ScriptedBackend` (the test backend: no network, no key),
  `SealedBackendRefused`, `ProfileMismatch`, `UniformityError`, `KINDS`, `is_ci_run` (since T4-9). Only these entry
  points are public; what the backends they return do inside (`augment.backends.*`) stays not covered.
- **The gateway client protocol v1** (0.2): `docs/specs/gateway-client-protocol.md`, and `augment.gateway_client.__all__`:
  `GatewayClient`, `GatewayProtocolError`, `UnsafeSocketDirectory` (since 1.1), `check_socket_directory` (since 1.1), `validate_request`, `encode_request`, `encode_reply`, `decode_reply`,
  `prompt_sha256`, `PROTOCOL`, `REQUEST_KEYS`, `ERROR_KINDS`, `MAX_REQUEST_BYTES`, `MAX_REPLY_BYTES`. The gateway
  itself (plan item T4-9) is `serve/llm_gateway.py`, run from a checkout (`docs/operator/gateway-0.2.md`); like the
  rest of `serve/` it is not packaged and not covered.
- **The double-auction market** (0.2), `baseagent.markets`:
  - `baseagent.markets.zi_traders`: `Market`, `MarketHandle`, `ZITrader`, `LLMTrader`, `ZIMarketModel`,
    `competitive_equilibrium`.
  - `baseagent.markets.cda`: `CDAMarketModel` (also `baseagent.markets.cda.model.CDAMarketModel`; its docstring lists
    every parameter); `baseagent.markets.cda.strategies`: `STRATEGY_NAMES` (ZI-C, ZI-U, TAKE, ZIP, GD), `CDATrader`,
    `make_strategy`, `ZIP_PUBLISHED`; `baseagent.markets.cda.institutions`: `INSTITUTIONS`, `clear_call`,
    `CallResult`; `baseagent.markets.cda.market`: `ObservedMarket`, `ShoutEvent`; `baseagent.markets.cda.capabilities`:
    `ShoutFeed`; `baseagent.markets.cda.information`: `mint`, `mint_exp1`, `render_information`,
    `TREATMENT_STRINGS`, `EXP1_TREATMENTS`, `ALL_TREATMENTS`, `InformedLLMTrader`;
    `baseagent.markets.cda.exp1_prompt`: `render_prompt`, `prompt_inputs`, `renderer`, `PROMPTS_SHA256` (its default
    renderer path is Experiment 1's `prompts.py` in a repository checkout; installed, pass `path` to `renderer` or
    `render_prompt`);
    `baseagent.markets.cda.v15`: `run`, `canonical_sha`, `recorded_sha`, `resolve_arm`, `WORLDS`, `ARMS`, documented
    against `docs/specs/cda-v15.spec.md`. What the v15 specification leaves open is not promised here.
- **The production layer** (0.2; it serves Experiment 1 and, experimentally, Experiment 2), `baseagent.production`:
  `bind`, `science`, `call_record`, `item_set_hash`, `science_module`; `baseagent.production.decider`: `Decider`, `make`, `MediatedClient`,
  `EndowedClient`, `endowment_custody`, `RecordedClient`, `InfrastructureInterrupt`, `CustodyError`,
  `check_trader_budget`; `baseagent.production.journal`: `Journal`, `resume_from_journal`, `finalize_journal`,
  `scan_journal`, `read_journal`; `baseagent.production.identity`: `compose`, `require_verified_harness`,
  `HARNESS_FILES`, `HARNESS_DIRS`, `PRODUCTION_DIR`; `baseagent.production.conformance`: `verdict`, `assert_session`,
  `GateError`; `baseagent.production.calllog`: `CallLog`. The identity check refuses a production layer loaded from
  anywhere but the pinned checkout (`identity.compose`), so Experiment 1's 0.1 paid runs still need a checkout. The 0.2
  driver's identity (`identity.compose_v02`, not a public name) also accepts a non-editable installed distribution
  pinned to a commit, with the same keys and values as a checkout at that commit (T3-2). Paid runs on it stay refused
  until a T5-1 approval artifact binds the 0.2.x release commit its configuration names (v0.2.3 to v0.2.9) and the wheel's SHA-256, which is then checked against the installation's
  `direct_url.json` (`archive_info.hashes`).
- The JSON Schemas shipped in `baseagent/schemas/` (Draft 2020-12): `trace.schema.json`
  (`baseagent-trace/v1`), `check-report.schema.json` (`baseagent-check-report/v1`) and
  `llm-uniformity-manifest.schema.json` (`baseagent.llm-uniformity/v1`).
- The trace format `baseagent-trace/v1` (`viz/trace-schema.md`; the Python emitter `baseagent/trace.py`). Since
  2026-10-30 it allows an optional top-level `metadata` object (additive: every earlier trace still validates).
- `baseagent.errors`: `BaseAgentError`, `SchemaError`, `CheckInputError` (each docstring says whether it is fatal).
- `baseagent.mutation.mutate_boolean` (since 0.2; re-exported by `models.sugarscape_genetics`).

### Exceptions that stay where they are

These predate v0.1, live in their own (some pinned) modules, and are **not** re-parented under `BaseAgentError`:
`baseagent.CapabilityError`; `augment.caveat.CaveatDenied` (internal; turned into an `AskError` value, never seen
by an agent); in `augment.backends.*` (not covered, below): `BackendError`, `GooseBackendError`, `NotConfigured`,
and `ProfileMismatch` and `UniformityError`, which since 0.2 are also public under their `augment.sealed` names
(`augment.sealed.ProfileMismatch`, `augment.sealed.UniformityError`; the same classes). `augment.AskError` is a value (the WIT `ask-error` variant), not an exception.

## Not covered

- The `python -m baseagent.checks.*` runners: outside SemVer, like agentteams' `python -m` runners. Their JSON
  output follows `check-report.schema.json`, but flags, finding codes and details may change in any release.
- `augment.backends.*` (the backends, the uniformity checks, the snapshots' layout).
- `augmented_goose_backend`: exported in `augment.__all__` for convenience, but excluded from the public surface
  above (the one exception named there).
- `serve/`, `experiments/` and `models/`: not packaged; used from the checkout. `models/` deliberately has no
  `__init__.py` (a collaborator imports `models.zi_traders` from a nested harness clone as a PEP 420 namespace
  portion; a regular `models` package on `sys.path` would shadow it). For the same reason the market is packaged as
  `baseagent.markets`, never as a top-level `models` package (`tests/test_api_02.py` guards both).
- The pre-0.2 checkout paths `models.zi_traders`, `models.cda.*` and `experiments.agenticcapital_production.*`: kept as
  aliases of the packaged modules (the same objects; `baseagent/_alias.py`) for existing code, not in the wheel, and
  may be removed in a later minor release. `baseagent._alias` is internal.
- **Never mix 0.1 and 0.2 `models` in one process.** A 0.1 run (Experiment 1's 0.1 driver, which puts its nested
  clone of `models.*` first on `sys.path`) must not share a process with imports through the 0.2 shims
  (`models.cda`, `models.zi_traders` or `experiments.agenticcapital_production` from a 0.2 checkout). `models` is one
  namespace package per process: whichever portion supplies a submodule first wins, so mixing could give the 0.1
  driver a 0.2 module or the reverse. Run each in its own process (`tests/test_api_02.py` checks that the clone wins
  when it is first on the path).
- LLM-augmented paths (live model calls, Goose, the OpenRouter backends).
- **The production layer's internal modules.** These are internal to the production runners (Experiment 1's paid
  runner and Experiment 2's driver and confirmatory runner), are not part of the public surface above, and may change
  in any release:
  - `baseagent.production.llm_runner`: the paid-run coordinator and writer and its production entry points
    (Experiment 1's; Experiment 2's driver uses its endowment custody, `for_run`, and its `require_verified`, which
    reaches Experiment 2's paid gate);
  - `baseagent.production.failure_labels`: a descriptive second axis on the reliability screen's unusable replies,
    which never decides usability;
  - `baseagent.production.script_custody`: Experiment 2's custody adapter, the sealed per-trader decision seam through
    which a script trader's card reaches the decider;
  - `baseagent.production.script_controls`: Experiment 2's offline control backends (the placebo and obedient
    controls and the traders' twin RNG streams);
  - `baseagent.production.spend`: the spend controls of paid runs from the installed wheel (the worst-case bound of a
    call and the append-only run ledger) used by Experiment 2's confirmatory runner.
- `baseagent.script_mode` (`ScriptModeMixin`, `script_options_from`): an internal helper the built-in seams' LLM agents
  and models share. Seam authors use the script harness's own API (`augment.script.check_style`, `configure_agent`
  and `ask_card`; experimental, below) instead.
- **Analytics, experimental since 2026-10-30** (the VisualizationAndTrace analytics report, doc 06): <!-- source: Projects/VisualizationAndTrace/06-analytics-applications-for-baseagent.md -->
  `baseagent.analytics` (declarations, collection, run records, the batch runner, `OutputDir`, and
  `baseagent.analytics.results`: the registry of results folders, `record` and the read-only server), the schemas
  `experiment.schema.json` (`baseagent-experiment/v1`), `release.schema.json` (`baseagent-release/v1`),
  `measures.schema.json` (`baseagent-measures/v1`), `conformance.schema.json` (`baseagent-conformance/v1`),
  `baseagent.analytics.releases`, `baseagent.analytics.adapters` (Experiment 1, analysis and conformance adapters),
  `baseagent/analytics/dictionaries/`,
  `table.schema.json` (`baseagent-table/v1`), `run.schema.json` (`baseagent-run/v1`), `manifest.schema.json`
  (`baseagent-manifest/v1`) and `analysis.schema.json` (`baseagent-analysis/v1` and `baseagent-analysis/v2`, both
  DRAFT; the owner of v1 is still open, and v2 is what `adapters.exp1_analysis` writes and the Analysis file page reads),
  `stream.schema.json` (`baseagent-stream/v1`: a format the ports already emit, written down on 2026-10-30 and not yet
  checked against the native ports' streams), and the applications in `analytics/`. They may change in any release
  until they are listed above.
- **The script harness, experimental since 2026-11-16** (contract `docs/specs/script-card.spec.md`):
  - the package `augment.script` and `python -m augment.script`;
  - the seam modules `baseagent.markets.script_seams` and `models/script_seams.py`;
  - `baseagent.markets.cda.script_trader.ScriptCDATrader`;
  - the `llm_prompt` and `llm_script` parameters of `ZIMarketModel`, `CDAMarketModel`, `SchellingModel`,
    `SugarscapeModel` and `AxtellModel`;
  - the `prompt_style`, `script_options` and `last_script` attributes of the LLM agents;
  - the rule functions `quote_price`, `relocation_target`, `tied_alternatives` and `choose_among`;
  - `augment.llm_choice.tally_outcomes` and `strict_int`;
  - `request_value`'s `on_unusable` parameter;
  - the models' `no_decisions` counters.
  - `augment.script.pins` (`TemplatePin`, `PinMismatch`, `pin_for`, `require_pin`, `require_pins`) and
    `augment.script.card.extra_text_hashes`; a requested extra's extractor source and declared `wording` enter
    `template_sha256` (a template without extras hashes as before);
  - Experiment 2's identity and paid gates in `baseagent.production.identity`: `EXP2_SCHEMA`, `APPROVAL_FIELDS_EXP2`,
    `require_paid_exp2`, `require_pilot_exp2`, `require_probe_exp2`, `require_confirmatory_exp2` and
    `security_row_verdict` (the last four since 1.3.0; the operator, 26 November 2026), the keyword-only `schema` of `compose_v02` and the keyword-only `fields` and `extra_want` of
    `require_approval` (their defaults keep Experiment 1's checks unchanged).

  Card text and template hashes may change in any release until these are listed above. A registered experiment
  pins the hashes it ran.
- **The market's no-substitution, period-rule and membership options, experimental since 1.2.0** (additive. At the
  defaults, behaviour and random draws are unchanged, but `CDAMarketModel` traces gain additive keys even then:
  metadata `period_rules`, `llm_membership`, `llm_on_unusable`, `quiescence`, `max_ticks`, `turns` and `stop_codes`,
  and frame scalars `stop`, `ticks` and `late_bookings`):
  - the `llm_on_unusable` parameter (`"default"` or `"no_quote"`) of `ZIMarketModel` and `CDAMarketModel`, and their
    `llm_on_unusable` attribute;
  - `LLMTrader.on_unusable`, the class attribute `NO_QUOTE_ENTRY` (on `LLMTrader` and `InformedLLMTrader`), and
    `baseagent.markets.zi_traders.check_no_quote_entry`, `check_on_unusable` and `ON_UNUSABLE_MODES`;
  - the models' `no_decision_rate()`;
  - the `period_rules` (None or `"booked"`) and `llm_membership` (`"main"` or `"substream"`) parameters and attributes
    of `ZIMarketModel` and `CDAMarketModel`, `ZIMarketModel.late_bookings`, `PERIOD_RULES`, `LLM_MEMBERSHIPS`,
    `check_period_rules` and `check_llm_membership`;
  - those metadata keys and frame scalars, and `baseagent.markets.cda.model.STOP_CODES`.

  The defaults stay as they are through 1.x; `"no_quote"`, `"booked"` and `"substream"` as defaults are 2.0
  candidates. The period-rule and membership options are Python-only (`ports/README.md`).
- **The `agentteams` runner backend, experimental since 2026-12-07** (`baseagent.agentteams-runner/v1`, Phase 1):
  - `baseagent/schemas/agentteams-runner.schema.json` (registered in `baseagent/checks/_schema.py` `SCHEMAS`);
  - `augment/backends/openrouter_multiturn.py` (sibling sealed multi-turn + tools backend and `substep_call_seed`);
  - `augment/backends/agentteams_runner.py` (`AgentTeamsRunnerBackend` and `ScriptedMultiTurnBackend`).

  They may change in any release until listed under the public surface above; `augment/backends/openrouter.py`,
  `augment/manager.py`, and `baseagent/` core remain untouched.

## Check runners: exit codes

| Code | Meaning |
|---|---|
| 0 | PASS |
| 1 | HALT, or an error (an input that could not be checked is never reported as clean) |
| 2 | usage error (argparse) |
| 3 | CONDITIONAL_PASS, or drift found |

**The JSON `verdict` field, not the exit code, decides whether to block.** Drift found means exit 3 even when
the verdict is HALT: `drift --live` with blocking drift prints verdict HALT and exits 3. Any consumer that gates
on a runner must read `verdict` (HALT blocks); an exit code of 3 only says "look at the report".

Each runner prints exactly one JSON document on stdout and its provenance and notes on stderr; a usage error
(exit 2) prints argparse's usage text on stderr and nothing on stdout. The default manifest, the policy pin and
`--live` are taken only from the repository checkout that holds the running `baseagent` package (never from the
current directory); installed in site-packages, pass the manifest PATH and `--pin`. Without `--live`,
no runner opens a network connection or starts a subprocess; `drift --live` makes public, unauthenticated GETs to
`https://openrouter.ai` only, never with a key, and only from a repository checkout.

## Tested Python versions

- **3.11.7**: the full test suite, the offline wheel build, and offline `pip install .` / `pip install -e .`.
- **3.12.11**: offline `pip install .` / `pip install -e .`, import, and every runner without `--live`.

`requires-python = ">=3.11"` (the lowest version verified).

## Honest ceiling

In Python, POLA here is **discipline plus trust, not a runtime boundary** (`augment/README.md`, "Honest
ceiling"): an agent reaches only its endowment by construction of the object graph, but Python cannot stop code
that chooses to reach around it. One known exception in the object graph itself: `LocaleView.neighbours()` returns
neighbouring agent objects, whose `endowment` is a public attribute, so a holder of a raw `LocaleView` can reach their
capabilities (within their own minted bounds) and replace their endowment. A view minted with `expose` (1.1) returns
read-only facets instead, and every in-repository model uses it; the object default is deprecated, refused for an
augmented holder, and replaced by facets in 2.0 (`docs_src/concepts.md`, "Space"). The runtime boundary for the augmented tier is the operator's OS/WASM confinement
layer. Nothing in 0.1 or 0.2 hands a backend to an agent or widens a grant. The one 0.2 constructor of a
backend, `augment.sealed.sealed_backend`, builds it for its caller (the authority root), who gives it to one
`CapabilityManager`; the gateway client holds only a session handle.
