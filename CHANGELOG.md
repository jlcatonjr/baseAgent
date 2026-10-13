# Changelog

All notable changes to baseAgent are documented here. The format follows
Keep a Changelog (version 1.1.0); see `STABILITY.md` for what is public. The package is
private and is never published.

## [0.2.0] - Unreleased

Development of 0.2 happens on `main`; 0.1 is maintained on the `release/0.1` branch (framework documentation and
security fixes only). The work is sequenced by the AgenticCapital integration plan
(`Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/PLAN.md`), which moves Experiment 1 to 0.2
before its final runs.

### Added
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

### Changed
- `baseagent.__version__` is `0.2.0.dev0` (PEP 440).
- The old checkout paths `models.zi_traders`, `models.cda.*` and `experiments.agenticcapital_production.*` are now
  aliases that resolve to the packaged modules themselves (the same objects, never a second copy;
  `baseagent/_alias.py`). They are not in the wheel. `models/` still has no `__init__.py` (PEP 420): a 0.1 nested
  clone's `models.zi_traders` still resolves to the clone. New code should import the packaged names.
- The tutorial's Route B (`docs/tutorials/zi-vs-llm-on-baseagent.md`) imports `baseagent.markets.cda`.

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
