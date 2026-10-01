# Request: a public API for baseAgent, following the agentteams pattern

- **Status:** READY FOR AN AGENT. v2 (2026-10-01), revised after an `@adversarial` review and a
  `@technical-validator` reference check of v1 (changes in §11).
- **Requested by:** Jim (operator). **Repository:** `baseAgent` (this one).
- **Written for:** an LLM coding agent that will design and build the API on a branch, and stop for review before
  merging.

Read the whole request before starting. When this request and the code disagree, the code wins: report the
difference instead of guessing. Where this request gives a rule, follow it. Where it says "propose", write the
proposal in your plan and in the final report before implementing it.

## 1. What you are building

baseAgent is an object-capability (POLA) agent-based-modelling framework.
- Every agent is a plain object scheduled by a model.
- LLM access is an optional, attenuable, revocable capability. Only that augmented tier is mediated, by
  `augment.CapabilityManager`.

Today baseAgent has **no defined public API**:
- it is not installable (no `pyproject.toml`, `setup.py` or `setup.cfg`);
- only `baseagent/` declares itself a "frozen core contract";
- the other surfaces (`augment/`, `models/`, `experiments/harness/`, `serve/`) are partly exported and partly
  ad-hoc scripts;
- there is no stability policy, CLI, schema set or API reference.

Give baseAgent a **documented, versioned, tested public API**, modelled on agentteams (§2):
- a minimal installable library surface;
- a console CLI;
- module-level runners;
- shipped JSON Schemas;
- one error base class;
- a stability policy;
- contract tests that keep the docs and the code in step.

This is a library-and-CLI API, **not** an HTTP service. `serve/` is a separate, explicitly non-boundary tier, and it
is out of scope (§9).

## 2. The pattern to follow (agentteams; read these first)

agentteams lives at `/home/jamescaton/githubrepositories/agentteams`. Copy its **conventions**, not its code.

| Convention | Where in agentteams | Here |
|---|---|---|
| The docs define the public API; undocumented names and `_names` are internal | `STABILITY.md:20-27, 38-40`; `docs_src/api-reference/index.md` | Only what `docs/api-reference/` documents is public |
| SemVer, deprecation and release policy | `STABILITY.md:7-107` (SemVer coverage 7-70; deprecation 89-98); `CHANGELOG.md` (Keep a Changelog, `[Unreleased]`) | `STABILITY.md` and `CHANGELOG.md` at the repo root. agentteams' policy starts at 1.0.0; baseAgent starts at **0.1.0**, so state what 0.x means (§4.8) |
| One thin console entry point | `pyproject.toml:89` (`agentteams = "build_team:main"`); `agentteams/cli/app.py:74` (`def main(argv: list[str] \| None = None, ...) -> int`) | `baseagent = "baseagent.cli:main"`, with `main(argv=None) -> int` |
| argparse with flags, not subcommands | `agentteams/cli/parser.py`. Its mutually exclusive groups at :85 and :484 are option groups, not a mode group | baseAgent uses **one** mutually exclusive mode group (§4.3). This is a small deliberate tightening; note it in `STABILITY.md` |
| `--json`: data only on stdout, human text on stderr | `cli/json_mode.py:50-53` | agentteams honours `--json` only with `--dry-run`. baseAgent **deliberately widens** it to every read-only mode; record this as a documented deviation |
| Documented exit codes | the man page `agentteams.1:434-446` (0, 1, 2, 3 reserved). `cli/exit_codes.py` only finalizes 0/1 | Own table, §4.3 (exit 2 is argparse's usage error) |
| `python -m pkg.module` runners, outside SemVer: JSON to stdout, provenance and notes to stderr | `research/__main__.py:12-15` (why runners stay outside the CLI), `:28` (`main(argv=None) -> int`), `:185-186` (`raise SystemExit(main())`); `scan.py:920-967` | Check runners (§4.4) |
| Results as plain `@dataclass`; a fixed verdict vocabulary set by a pure function | `scan.py:110-176` (`ScanFinding`, `ScanReport`, `verdict_for_findings`; HALT / CONDITIONAL_PASS / PASS) | §4.5 |
| JSON Schemas shipped as package data, Draft 2020-12 | `agentteams/schemas/*.schema.json`; `canonical.py:100` (`Draft202012Validator`) | `baseagent/schemas/` (§4.6) |
| One error base class; each docstring says whether the error is fatal | `agentteams/errors.py` (`AgentTeamsError`; subclasses also inherit a builtin) | `BaseAgentError` (§4.7) |
| Optional extras, imported only where used; a minimal base | `pyproject.toml` extras `research`, `browser`, `signing` | §4.1 |
| Contract tests | `tests/test_api_doc_parity.py`, `test_api_doc_signatures.py`, `test_console_script_entrypoints.py`, `test_cli_output_contract.py`, `test_cli_reference_flag_parity.py`, `test_packaging_schemas.py` | Equivalents (§6) |

## 3. Hard constraints (read before writing code)

1. **Pinned files: never modify.** A collaborator's experiment pins these by sha256, and its paid runs refuse any
   change. Re-read the authoritative list at the start, from `experiments/agenticcapital_production/identity.py`:
   `HARNESS_FILES`, `HARNESS_DIRS` and `PRODUCTION_DIR`. As of today:
   - **`HARNESS_FILES`:**
     - `models/zi_traders.py`;
     - `augment/llm_choice.py`, `augment/manager.py`, `augment/caveat.py`, `augment/harness.py`;
     - `baseagent/agent.py`, `baseagent/capability.py`, `baseagent/model.py`, `baseagent/scheduler.py`;
     - `augment/backends/__init__.py`, `augment/backends/openrouter.py`, `augment/backends/reply.py`,
       `augment/backends/uniformity.py`, `augment/backends/uniformity_manifest.py`;
     - `experiments/harness/llm_uniformity.json`, `experiments/harness/uniformity_policy_pin.py`.
   - **`HARNESS_DIRS`:** `augment/backends/snapshots/`.
   - **`PRODUCTION_DIR`:** `experiments/agenticcapital_production/`.

   Your API **wraps and re-exports** these. It never edits them. If a design needs a change in a pinned file, STOP
   and propose it instead. Consequences:
   - existing exceptions (`CapabilityError`, `AskError`, `ProfileMismatch`, `BackendError`, `UniformityError`, …)
     cannot be re-parented under the new base class. Document them instead (§4.7);
   - re-exports of `augment.backends.*` go in **new, unpinned modules**, never in the pinned
     `augment/backends/__init__.py`. `baseagent/__init__.py` and `augment/__init__.py` are not pinned and may be
     extended.
2. **The collaborator's import isolation (critical).**
   - The collaborator's code puts a nested harness clone first on `sys.path` and does `import models.zi_traders`
     (`Projects/AgenticCapital/experiment1/sim/ac_sim.py` ~50-53). In that clone, `models` is a **namespace
     package**: there is no `models/__init__.py`, although `models/cda/__init__.py` exists.
   - Under PEP 420, a regular `models` package anywhere on `sys.path` beats namespace portions, even earlier ones.
     So installing a regular `models` would make the collaborator **silently import the wrong `zi_traders`**.
   - Therefore: **do NOT add `models/__init__.py`, and do NOT package `models/` or `serve/`.** The v0.1
     distribution contains only `baseagent` and `augment`. The model registry loads models from the repository
     checkout, and the docs say so.
   - Gate 5b (§6) checks this in an installed venv.
3. **POLA and capability invariants.** The API must not create ambient authority.
   - No public facade function returns a backend.
   - No helper widens a grant or bypasses `CapabilityManager._ask`'s order (revocation, budget, caveats, backend).
   - Re-exporting `CapabilityManager` and `ModelAccess`, as `augment.__all__` already does, is acceptable. The docs
     must state the honest ceiling from `augment/README.md`: in Python this is discipline, not a runtime boundary,
     and a manager's backend is reachable by attribute.
4. **No network and no spend in the public API.**
   - The base install, `baseagent.api` and the CLI make **no network calls** and **no paid model calls**.
   - The live drift check exists **only** as the runner `python -m baseagent.checks.drift --live`, outside SemVer,
     sending public GETs with no key.
   - No v0.1 command spends money. The existing `--live` scripts stay as they are, behind `@security` clearance.
5. **Keys.** Only `key=` or `OPENROUTER_API_KEY`. Never in argv, repr, results, errors, logs or JSON output. Library
   and CLI code never read `.env`.
6. **Do-not-run.** Never execute `Projects/AgenticCapital/experiment1/redteam/*/repro.py` or `spec/build_*.py`, and
   never run any `--live` script.
7. **No behaviour change to existing code paths.** Existing scripts, tests and the collaborator's simulation behave
   identically. The facade only adds.

## 4. What to build (v0.1.0)

### 4.1 Packaging

- **`pyproject.toml`:**
  - distribution `baseagent`; packages **`baseagent` and `augment` only** (see §3.2);
  - `requires-python` set to the lowest version you verify; at minimum the local interpreter's version. Name the
    tested versions in `STABILITY.md`;
  - **no CI workflow change** in v0.1.
- **Version:** a single source, `baseagent/_version.py` (`__version__ = "0.1.0"`), read by pyproject as `dynamic`.
  - `baseagent/__init__.py` imports it, replacing `0.0.1-reference`.
  - A test asserts that metadata and the source agree when installed.
  - A stale installed distribution must never override the source when the code runs from the repo.
- **Dependencies:**
  - The base depends only on what `baseagent/` and `augment/` import **at module level**. Audit this, and
    note that `augment/__init__.py` imports `augmented_goose_backend`, which reaches a subprocess runner.
  - Keep the base minimal: stdlib plus `jsonschema`, if the schemas need it at runtime.
  - Extras: `dev` (pytest, build). Add an `llm` extra only if the backends need a third-party package (audit; likely
    none). Each extra is imported only at the point of use, with a pyproject comment explaining why it is separate.
- **Console script:** `baseagent = "baseagent.cli:main"`. Ship the schemas as package data.
- **Offline build:** `pip wheel . --no-deps` (or `python -m build --no-isolation`) succeeds without network access.

### 4.2 The public Python surface (documented in `docs/api-reference/`)

Confirm each member against the code. Drop anything that doesn't exist, or that you can't safely promise, and
report it.

| Import path | Public members | Notes |
|---|---|---|
| `baseagent` | the current `__all__`: Agent, Capability, CapabilityError, Endowment, NO_ENDOWMENT, Grid, LocaleView, Model, RNGStream, Scheduler, RandomActivation, SimultaneousActivation; and `__version__` | The frozen core: document, don't change. Promise `Trace` (`baseagent/trace.py:19`) only if you judge it stable; propose either way |
| `augment` | the current `__all__`: Ask, AskError, CapabilityManager, ModelAccess, ModelBackend, the caveat API, the validity API, `augmented_goose_backend` | Document the mediation order and the honest ceiling. `augmented_goose_backend` is **outside SemVer** (it reaches a subprocess) |
| `augment.api_backends` (new, unpinned) | re-exports of `augment.backends.openrouter`: ChatBackend, JevBackend, Reply, ProfileMismatch, BackendError, canonical_json, endpoint_tariff | Advanced and outside SemVer in 0.1 (the paths are LLM and spend); documented, with that label |
| `augment.api_uniformity` (new, unpinned) | re-exports of `augment.backends.uniformity`: check_receipt, expected_service, model_matches, check_manifest, assert_session, UniformityError, load_manifest | Public: pure checks, no network |
| `baseagent.api` (new) | the facade: `list_models() -> list[ModelInfo]`; `run_model(name, *, seed, steps, params=None) -> RunResult`; `check_manifest(path=None) -> CheckReport`; `check_drift() -> CheckReport` (**offline**: validates the frozen snapshots locally against the manifest); `validate_trace(obj_or_path) -> CheckReport` | It must not import `augment` or `models` at module level. Import lazily inside the functions |

**`run_model`: the safety rules.**
- The registry lives in `baseagent/api.py` or a private sibling module. Each entry declares:
  - the model's import path (loaded from the repo checkout);
  - an explicit **parameter allowlist** with types and defaults;
  - a **`steps` adapter**, because the constructors differ. For example, `CDAMarketModel` has no `steps` but has
    `max_ticks`, and `ZIMarketModel` runs periods.
- Any key not on the allowlist raises `UnsafeRunRequest`. The allowlist never contains `backend`, `llm_*`, `*_cls`,
  `budget` or anything taking a callable.
- After construction, `run_model` asserts that **no agent is an instance of an `LLM*` class** (`LLMTrader`,
  `LLMSchellingAgent`, `LLMFirmAgent`, `LLMSugarAgent`, …), and that the model holds no `CapabilityManager`.
  Otherwise it raises `UnsafeRunRequest`.
- Start the registry with the models whose plain run is clean. Propose which ones, e.g. Schelling, the ZI market,
  Axtell firms, the CDA market and Sugarscape, after confirming each constructor.
- LLM-augmented runs are not in the v0.1 public API. Document how they are done today, via `CapabilityManager`, as
  "advanced, outside SemVer".

### 4.3 The CLI (`baseagent`)

- `baseagent.cli:main(argv: list[str] | None = None) -> int`, with argparse and **one** mutually exclusive mode group:
  - `--version`;
  - `--list-models`;
  - `--run-model NAME --seed N --steps N [--param K=V ...]`;
  - `--check-manifest [PATH]`;
  - `--check-drift` (offline, as in §4.2);
  - `--validate-trace PATH`.
- `--json` (every mode): stdout carries exactly one JSON document, and all human text goes to stderr. Without
  `--json`, the output is human-readable.
- **Exit codes:**

  | Code | Meaning |
  |---|---|
  | 0 | success / PASS |
  | 1 | error, or a check verdict of HALT |
  | 2 | usage error (argparse's own) |
  | 3 | drift found, or a CONDITIONAL_PASS |

- `docs/cli-reference.md` documents the CLI, with a flag-parity test.

### 4.4 Module runners (outside SemVer)

- `python -m baseagent.checks.manifest [PATH]`, `python -m baseagent.checks.trace PATH` and
  `python -m baseagent.checks.drift [--live]`.
- `--live` is the **only** network path in the package: public unauthenticated GETs, delegating to
  `experiments/harness/check_snapshot_drift.py`'s logic. Read it as a library if it is on the path; otherwise
  propose how to share it without packaging `experiments/`.
- Each runner has `main(argv=None) -> int`, JSON on stdout, provenance and notes on stderr, and
  `raise SystemExit(main())`.

### 4.5 Results and verdicts

- Use `@dataclass` results:
  - `ModelInfo(name, import_path, params: dict, description)`;
  - `RunResult(model, seed, steps, summary: dict, trace_digest)`, where **`trace_digest` = sha256 of the canonical
    JSON of the run's trace** (sorted keys, compact separators; reuse `canonical_json` semantics);
  - `CheckFinding(code, severity, message, location)`;
  - `CheckReport(kind, findings, verdict, details: dict)`.
- Serialize with `dataclasses.asdict`.
- Verdicts: **PASS / CONDITIONAL_PASS / HALT**, set by a pure `verdict_for(findings)`: any high finding gives HALT,
  any other finding gives CONDITIONAL_PASS, none gives PASS.
- Map existing outputs onto it. Example: `check_manifest`'s `{'ok', 'failures', 'entries'}` gives HALT if there are
  any failures, else PASS.
- **Determinism:** the same name, seed, steps and params produce the same `trace_digest`, run twice in one process
  and in two processes. Test it.

### 4.6 Schemas (`baseagent/schemas/*.schema.json`, Draft 2020-12)

- `trace.schema.json` (`baseagent-trace/v1`, from `viz/trace-schema.md`).
- `run-result.schema.json` and `check-report.schema.json`.
- `llm-uniformity-manifest.schema.json`, describing what `augment/backends/uniformity_manifest.py` enforces. The
  manifest itself is pinned: don't change it.
- Tests validate against these: the committed manifest, a sample trace (the root `*.trace.json` or `viz/` samples),
  and every CLI JSON output.

### 4.7 Errors

- New `baseagent/errors.py`: `class BaseAgentError(Exception)`, with subclasses `ModelNotFound`,
  `UnsafeRunRequest` and `SchemaError`, and more if needed. Each docstring says whether it is fatal.
- `docs/api-reference/errors.md` lists these and the existing pinned-module exceptions, with their import paths.

### 4.8 Documentation

- `docs/api-reference/`: `index.md` names the supported import surface; one page per public module, with
  `### name(params)` signature headings.
- `docs/cli-reference.md`.
- `STABILITY.md`:
  - SemVer from 0.1.0. **0.x:** minor releases may break, always with a CHANGELOG entry and a deprecation warning
    where feasible.
  - **Covered:** the CLI flags and exit codes; the documented Python API; the schemas; the trace format.
  - **Not covered:** undocumented names and `_names`; the `python -m` runners; `augment.api_backends`;
    `augmented_goose_backend`; `serve/`; `experiments/`; `models/` internals beyond the registry names;
    LLM-augmented paths.
  - The `--json` and mode-group deviations from agentteams (§2).
  - The tested Python versions.
- `CHANGELOG.md` (Keep a Changelog), and one README paragraph pointing to all of this.

## 5. Process

1. Branch `api-v0.1` from `main`. Work in small logical commits, each ending with
   `Co-Authored-By: <your model> <noreply@anthropic.com>`. **Do not push, merge, tag or publish.**
2. Rule 9 (this repo's `CLAUDE.md` and `.claude/CLAUDE.md`):
   - before the first change, write `tmp/by-week/<YYYY-Www>/baseagent-api.plan.md` and `baseagent-api.steps.csv`
     (`step,agent,action,inputs,outputs,status,notes,depends_on`);
   - keep the CSV current;
   - record every "propose" item there.
3. **First step: measure the baseline.** Run root `pytest` on `main` and record the exact failing test IDs. The
   record says 18 (`test_serve` 9, `test_gateway` 3, `test_llm_choice` 3, and `test_composition_e2e`,
   `test_no_closed_residual` and `test_schelling_llm` 1 each), but re-measure it. Also confirm the §4.2 surface
   against the code.
4. Use the project's governance agents where available: `@security` (keys, network, packaging), `@code-hygiene`
   (before merge) and `@adversarial` (the stability promises and the run_model safety rules).

## 6. Gates (all must pass on the branch)

1. Root `pytest`: the failing set is **exactly the baseline's IDs**. Nothing new; nothing masked or deleted.
2. **Contract tests:**
   - doc parity (every documented module and member exists);
   - signature parity (documented signatures equal the real ones, via `ast`/`inspect`);
   - the console script imports and runs;
   - the CLI output contract (one JSON document on stdout, text on stderr, the documented exit codes for success,
     usage error and each verdict);
   - CLI flag parity with `docs/cli-reference.md`;
   - schema conformance;
   - packaging: an offline wheel build that contains the schemas;
   - the `__version__` single source;
   - `run_model` safety: a disallowed parameter, an LLM agent class, and an unknown model each refuse;
   - determinism.
3. **Clean install offline:** in a fresh venv, `pip install .`, then `baseagent --version`,
   `baseagent --list-models --json`, `baseagent --run-model <a plain model> --seed 1 --steps 5 --json`,
   `baseagent --check-manifest --json` and `baseagent --check-drift --json`. Run them under `unshare -rn` where it is
   available; else under the network-blocking test fixture.
4. **No network, subprocess or spend in the public API:**
   - after `import baseagent.api` and `import baseagent.cli`, assert via `sys.modules` that neither `augment` nor
     `models` was imported;
   - a pytest fixture that blocks sockets and `subprocess` (monkeypatched to raise) runs every CLI mode and every
     `baseagent.api` function. Only the drift runner's `--live` is exempt, and it isn't run in tests.
5. **The collaborator is unaffected:**
   - **5a:** `git diff main -- <every pinned path>` is empty. `python experiments/harness/a12_compat_check.py`
     passes. The collaborator's three suites pass, run as they run them from `Projects/AgenticCapital/experiment1`
     (`python3 sim/test_ac_sim.py`, `python3 sim/test_pipeline.py`, `python3 analysis/test_analysis.py`), with a
     **real nested clone** at `./baseAgent` at the commit named by `config/experiment1_v11.json` `harness.commit`,
     keyless, under `unshare -rn`.
   - **5b (installed-shadowing check):** repeat 5a's three suites inside a venv where the branch is `pip install .`ed,
     and assert that `zi_traders` is imported from the nested clone:
     `ac_sim`'s `Z.__file__` resolves under `./baseAgent/`.
6. `python -m agentteams.scan` over the branch diff: no high-severity findings.

## 7. Deliverables checklist

- [ ] `pyproject.toml`; `baseagent/_version.py`
- [ ] `baseagent/api.py` (plus a private registry module, if used), `baseagent/cli.py`, `baseagent/errors.py`,
      `baseagent/results.py`
- [ ] `baseagent/checks/{manifest,trace,drift}.py`, with their `python -m` runners
- [ ] `baseagent/schemas/*.schema.json`
- [ ] `augment/api_backends.py` and `augment/api_uniformity.py` (unpinned re-exports)
- [ ] `docs/api-reference/` (index, one page per public module, errors), `docs/cli-reference.md`, `STABILITY.md`,
      `CHANGELOG.md`, the README paragraph
- [ ] contract, safety and determinism tests (§6, gates 2–5) and the network/subprocess-blocking fixture
- [ ] the Rule 9 plan and steps CSV
- [ ] a final report (§8)

## 8. Final report (return this when done)

Keep it to at most 600 words:
- the branch and its commits;
- the public surface as built (a table);
- every "propose" item and how it was resolved;
- the gate results, with numbers:
  - the baseline and final failing IDs;
  - the collaborator's three suites under 5a and 5b;
  - the clean-install commands;
- anything that would need a pinned-file change, as **proposals only**;
- follow-ups, e.g. the `serve/store.py:126` `_ask` override, which lacks `sampling`, `tools` and `tool_exec` and is
  the likely cause of the serve/gateway/composition failures (confirm the count); and the stale `test_llm_choice`
  and `test_schelling_llm` expectations.

## 9. Out of scope (do not do)

- An HTTP/REST server, or any change to `serve/`, including its `_ask` bug.
- Packaging `models/` or `serve/`, or adding `models/__init__.py` (§3.2).
- WIT (`wit/baseagent-abm.wit`) or the language ports (`ports/`, `wasm/`).
- Any edit to a pinned file, to the collaborator's `Projects/AgenticCapital/experiment1/**`, or to the uniformity
  manifest or policy pin.
- Fixing the pre-existing test failures.
- CI workflow changes; publishing to PyPI; pushing, tagging, merging.

## 10. Stop and report, instead of improvising, when

- a gate cannot pass without weakening a check;
- a public member would expose a backend or widen authority;
- packaging would change how the collaborator's simulation imports the harness (gate 5b);
- a model can't be run plainly without an LLM-related parameter.

Report what you found, the options, and a recommendation.

## 11. Revision log (v1 → v2)

| Source | Finding | Change |
|---|---|---|
| `@adversarial` 1 (critical) | An installed regular `models` package shadows the collaborator's namespace `models` (PEP 420), and no gate caught it | Package only `baseagent` and `augment`; no `models/__init__.py`; new gate 5b in an installed venv |
| `@adversarial` 2 | The static no-network gate could not pass: `augment/__init__` reaches a subprocess runner | Gate 4: an import-isolation assertion plus a socket/subprocess-blocking fixture; the facade imports lazily |
| `@adversarial` 3 | `run_model` had no parameter mapping, and LLM detection was undefined | Per-model allowlist and steps adapter; a refusal list; a post-construction `LLM*` and manager check |
| `@adversarial` 4 | Exit code 2 collides with argparse | 2 = usage error; 3 = drift or CONDITIONAL_PASS |
| `@adversarial` 5, `@technical-validator` | `--json` misrepresented agentteams; exit-code and parser citations were imprecise | Recorded as a deliberate deviation; citations corrected |
| `@adversarial` 6 | `check_drift(live=True)` was in the SemVer API | The facade is offline only; live only via the runner, outside SemVer |
| `@adversarial` 7–8 | Open "decide" items; gaps (version source, Python versions, CI, digest, determinism, baseline) | Rules given, or "propose" required; `_version.py`; `requires-python`; no CI change; digest defined; determinism test; baseline re-measured |
| `@technical-validator` | `augment.uniformity` doesn't exist (`augment.backends.uniformity` does); `PRODUCTION_DIR` was unnamed; STABILITY and runner line ranges were off; `models/cda/__init__.py` exists | Import paths, pinned list and citations corrected; the namespace detail noted in §3.2 |
