# Request: baseAgent v0.1-lite — installable, with schemas and check runners (agentteams pattern)

- **Status:** IMPLEMENTED (v0.1-lite merged to `main` 2026-10-01, tag `ac-api-lite-pre-merge` marks the commit before it). **Do not implement the deferred full-API items** (the CLI, `run_model`, the registry, the full API reference): they are switched off by decision, to be reopened only for a concrete outside consumer and a new request. v3, "lite", narrowed v2 at Jim's direction (§11).
- **Requested by:** Jim (operator).
- **Repository:** `baseAgent`. **Private. It stays private** (§3.8).
- **Written for:** an LLM coding agent that will build this on a branch and stop for review before merging.

Read the whole request before starting. When this request and the code disagree, the code wins: report the
difference instead of guessing. Where it says "propose", record the proposal in your plan and in the final report
before implementing it.

## 1. Why, and what (lite scope)

baseAgent's own install guides tell users to run `pip install -e .` (`docs/macos-installation-protocol.md` lines
304, 311 and 566; `docs/lima-vm-agentic-protocol.md` lines 272 and 1079). That command fails today, because
the repository has no `pyproject.toml`.

v0.1-lite makes that promise true, and adds the pieces that are useful to us now:
1. **Minimal packaging:** `baseagent` and `augment` only.
2. **JSON Schemas** for the data contracts we already have.
3. **Check runners** (manifest, trace, drift), in the agentteams `python -m` style, with dataclass results and a
   fixed verdict vocabulary.
4. **A short public-surface note** (`STABILITY.md`) and a `CHANGELOG.md`.

**Deliberately not in scope** (deferred until a concrete outside consumer exists):
- a `baseagent` console CLI;
- a `run_model` facade or model registry;
- a full per-module API reference with signature-parity tests;
- any SemVer commitment beyond "0.x, documented exports only".

## 2. The agentteams conventions to follow (read these; copy conventions, not code)

agentteams lives at `~/githubrepositories/agentteams`.

| Convention | Where | Here |
|---|---|---|
| The docs define what is public; undocumented names and `_names` are internal | `STABILITY.md:20-27, 38-40` | A short `STABILITY.md` (§4.6) |
| `python -m pkg.module` runners, outside SemVer: JSON on stdout, provenance and notes on stderr, `main(argv=None) -> int`, `raise SystemExit(main())` | `agentteams/research/__main__.py:12-15, 28, 185-186`; `agentteams/scan.py:920-967` | `python -m baseagent.checks.{manifest,trace,drift}` (§4.3) |
| Results as plain `@dataclass`; a verdict from a pure function: HALT / CONDITIONAL_PASS / PASS | `scan.py:110-176` | §4.4 |
| JSON Schemas shipped as package data, Draft 2020-12 | `agentteams/schemas/*.schema.json`; `canonical.py:100` | `baseagent/schemas/` (§4.2) |
| One error base class; each docstring says whether the error is fatal | `agentteams/errors.py` | `baseagent/errors.py` (§4.5) |
| A minimal base; optional extras imported only where used | `pyproject.toml` extras | §4.1 |
| Exit codes documented | `agentteams.1:434-446` | §4.3 |

## 3. Hard constraints

1. **Pinned files: never modify.** A collaborator's experiment pins these by sha256, and its paid runs refuse any
   change. Re-read the authoritative list at the start, from
   `experiments/agenticcapital_production/identity.py`: `HARNESS_FILES`, `HARNESS_DIRS` and `PRODUCTION_DIR`.
   Today it is:
   - `models/zi_traders.py`;
   - `augment/llm_choice.py`, `augment/manager.py`, `augment/caveat.py`, `augment/harness.py`;
   - `baseagent/agent.py`, `baseagent/capability.py`, `baseagent/model.py`, `baseagent/scheduler.py`;
   - `augment/backends/__init__.py`, `augment/backends/openrouter.py`, `augment/backends/reply.py`,
     `augment/backends/uniformity.py`, `augment/backends/uniformity_manifest.py`;
   - `experiments/harness/llm_uniformity.json`, `experiments/harness/uniformity_policy_pin.py`;
   - `augment/backends/snapshots/` (all of it);
   - `experiments/agenticcapital_production/` (all of it).

   `baseagent/__init__.py` and `augment/__init__.py` are **not** pinned. If a design needs a pinned-file change,
   STOP and propose it.
2. **The collaborator's import isolation (critical).**
   - The collaborator puts a nested harness clone first on `sys.path` and does `import models.zi_traders`. In that
     clone, `models` is a **namespace package** (no `models/__init__.py`, though `models/cda/__init__.py` exists).
   - Under PEP 420, a regular `models` package anywhere on `sys.path` beats namespace portions, even earlier ones.
   - So: **do NOT add `models/__init__.py`, and do NOT package `models/` or `serve/`.** Gate 5b checks this in an
     installed venv.
3. **POLA.**
   - Nothing new returns a backend or widens a grant.
   - Re-exports of `augment.backends.*` go in new, unpinned modules, if needed at all.
   - The honest ceiling (`augment/README.md`) stays true: in Python this is discipline, not a runtime boundary.
4. **No network and no spend.**
   - Installing, importing, and every runner without `--live` make **no network calls** and **no paid calls**.
   - `python -m baseagent.checks.drift --live` is the only network path: public unauthenticated GETs, no key.
5. **Keys.** Never read `.env`. Never print, log, return or embed a key.
6. **Do-not-run.** Never execute `Projects/AgenticCapital/experiment1/redteam/*/repro.py` or `spec/build_*.py`, and
   never run any `--live` script. The drift runner's `--live` is not run in tests.
7. **No behaviour change.** Existing scripts, tests and the collaborator's simulation behave identically, whether or
   not the package is installed.
8. **Privacy: the repository is private and stays private.**
   - Do not change repository visibility. Do not publish to PyPI or any index. Add no publish workflow, upload
     configuration, or public links or badges.
   - Add the trove classifier `"Private :: Do Not Upload"` to `pyproject.toml`; PyPI rejects uploads carrying it.
   - Do not push, tag or open PRs. Pushing is the operator's step.
   - Keep the license as it is (Apache-2.0 is already adopted); add no new license text.

## 4. What to build

### 4.1 Packaging (`pyproject.toml`)

- Distribution `baseagent`; packages **`baseagent` and `augment` only**.
  - Find and include their subpackages: e.g. `augment.backends`, with `augment/backends/snapshots/*.json` as
    package data, so the backends load their snapshots when installed.
  - Verify how `augment` locates its snapshots and the manifest. If any path assumes the repo layout, e.g.
    `experiments/harness/llm_uniformity.json`, record it in the report. Do not move pinned files.
- `classifiers` includes `"Private :: Do Not Upload"`.
- `requires-python`: the lowest version you verify, at least the local interpreter. Name the tested versions in
  `STABILITY.md`.
- **Version:** a single source, `baseagent/_version.py` (`__version__ = "0.1.0"`), read by pyproject as `dynamic`.
  `baseagent/__init__.py` imports it, replacing `0.0.1-reference`. From the repo checkout, the source wins over any
  installed metadata.
- **Dependencies:**
  - Audit what `baseagent/` and `augment/` import at **module level**. Note that `augment/__init__.py` imports
    `augmented_goose_backend`, which reaches a subprocess runner.
  - The base stays minimal: stdlib, plus `jsonschema` only if the schema checks need it at runtime.
  - Extras: `dev` (pytest, build, jsonschema). Each extra is imported only where used, with a comment explaining
    why it is separate.
- No console script in v0.1-lite.
- **Builds offline:** `pip wheel . --no-deps --no-build-isolation` (or the equivalent) succeeds without network
  access.

### 4.2 Schemas (`baseagent/schemas/*.schema.json`, Draft 2020-12, shipped as package data)

- `trace.schema.json`: `baseagent-trace/v1`, from `viz/trace-schema.md` and `baseagent/trace.py`.
- `check-report.schema.json`: the runners' JSON output.
- `llm-uniformity-manifest.schema.json`: the structure `augment/backends/uniformity_manifest.py` enforces. Do not
  change the manifest itself.

### 4.3 Check runners (`baseagent/checks/`, outside SemVer)

| Runner | What it does | Network |
|---|---|---|
| `python -m baseagent.checks.manifest [PATH] [--pin SHA]` | Validates the manifest against its schema, then calls the existing `check_manifest` (lazily imported from `augment.backends.uniformity`) with the policy pin. By default it reads `APPROVED_POLICY_SHA256` from `experiments/harness/uniformity_policy_pin.py` with `ast` (never import it) when run from the repo; installed, it needs `--pin`. Propose the exact rule | none |
| `python -m baseagent.checks.trace PATH` | Validates a trace file against `trace.schema.json`, plus any invariants `viz/trace-schema.md` states that the schema can't express | none |
| `python -m baseagent.checks.drift [--live]` | **Without `--live`:** validates the frozen snapshots locally (parse, the `provider_name` and pricing fields the backends read) for the roster in the manifest. **With `--live`:** delegates to `experiments/harness/check_snapshot_drift.py`'s logic. Propose how to reuse it without packaging `experiments/`, e.g. run it from the repo only, refusing when installed outside the repo | none, except `--live` |

- Each runner has `main(argv=None) -> int` and `raise SystemExit(main())`. It prints one JSON document
  (`CheckReport`) to stdout and provenance and notes to stderr.
- **Exit codes:**

  | Code | Meaning |
  |---|---|
  | 0 | PASS |
  | 1 | HALT, or an error |
  | 2 | usage error (argparse) |
  | 3 | CONDITIONAL_PASS, or drift found |

  Document them in `STABILITY.md`.

### 4.4 Results and verdicts (`baseagent/checks/_report.py` or similar)

- Dataclasses: `CheckFinding(code, severity, message, location)` and
  `CheckReport(kind, findings, verdict, details: dict)`.
- Serialize with `dataclasses.asdict`.
- A pure function `verdict_for(findings)`: any high finding gives HALT; any other finding gives CONDITIONAL_PASS;
  none gives PASS. Map existing outputs onto it; e.g. `check_manifest`'s `failures` give HALT.

### 4.5 Errors (`baseagent/errors.py`)

- `class BaseAgentError(Exception)`, with subclasses as the runners need (e.g. `SchemaError`, `CheckInputError`).
  Each docstring says whether the error is fatal.
- Existing exceptions in pinned modules stay where they are. Name them in `STABILITY.md`.

### 4.6 Documentation

- **`STABILITY.md`, short:**
  - Version 0.x: anything may change in a minor release, always with a `CHANGELOG.md` entry.
  - **Public, i.e. documented:** the current `baseagent.__all__`, `augment.__all__` (`augmented_goose_backend`
    excepted), the schemas, and the trace format.
  - **Not covered:**
    - the `python -m baseagent.checks.*` runners, which are outside SemVer like agentteams' runners;
    - `augment.backends.*`;
    - `augmented_goose_backend`;
    - `serve/`, `experiments/` and `models/` (not packaged);
    - LLM-augmented paths.
  - The exit codes, the tested Python versions, and the honest ceiling.
  - "The repository is private; this package is never published."
- **`CHANGELOG.md`** (Keep a Changelog), with the 0.1.0 entry.
- **Fix the install guides** so their commands work and say what gets installed:
  - `docs/macos-installation-protocol.md` and `docs/lima-vm-agentic-protocol.md`;
  - mention that `models/` and `experiments/` are used from the checkout, not installed.

## 5. Process

1. Branch `api-v0.1-lite` from `main`. Work in small logical commits, each ending with
   `Co-Authored-By: <your model> <noreply@anthropic.com>`. **No push, merge, tag or publish.**
2. Rule 9 (this repo's `CLAUDE.md`): before the first change, write
   `tmp/by-week/<YYYY-Www>/baseagent-api-lite.plan.md` and `.steps.csv`
   (`step,agent,action,inputs,outputs,status,notes,depends_on`). Keep the CSV current, and record every "propose"
   item there.
3. **First step: measure the baseline.** Run root `pytest` on `main` and record the exact failing test IDs. The
   record says 18 (`test_serve` 9, `test_gateway` 3, `test_llm_choice` 3, and `test_composition_e2e`,
   `test_no_closed_residual` and `test_schelling_llm` 1 each).

## 6. Gates (all must pass)

1. Root `pytest` fails **exactly the baseline's IDs**. Nothing new; nothing masked or deleted.
2. **New tests:**
   - each runner's JSON contract (one JSON document on stdout, text on stderr, the documented exit codes for
     PASS, HALT, usage error and CONDITIONAL_PASS);
   - schema conformance: the committed manifest, a sample trace (the root `*.trace.json` or `viz/` samples) and the
     runners' outputs validate;
   - `verdict_for`;
   - the `__version__` single source;
   - packaging: an offline wheel build containing `baseagent/schemas/*.json` and `augment/backends/snapshots/*.json`,
     and no `models` or `serve` package.
3. **Offline install works:** in a fresh venv, `pip install -e .` and `pip install .` both succeed (with
   `--no-build-isolation` if needed). Then:
   - `python -c "import baseagent, augment; print(baseagent.__version__)"` prints `0.1.0`;
   - each runner without `--live` exits as documented.

   Use `unshare -rn` where available, else a socket-blocking fixture.
4. **No network or subprocess** in the runners without `--live`: a pytest fixture that blocks sockets and
   `subprocess` (monkeypatched to raise) runs all three runners.
5. **The collaborator is unaffected:**
   - **5a:** `git diff main -- <every pinned path>` is empty. `python experiments/harness/a12_compat_check.py`
     passes. The collaborator's suites pass, run as they run them from `Projects/AgenticCapital/experiment1`
     (`python3 sim/test_ac_sim.py`, `python3 sim/test_pipeline.py`, `python3 analysis/test_analysis.py`), with a
     **real nested clone** at `./baseAgent` at the commit named by `config/experiment1_v11.json`
     `harness.commit`, keyless, under `unshare -rn`.
   - **5b (installed-shadowing check):** repeat 5a's suites in a venv where the branch is `pip install .`ed, and
     assert that `ac_sim`'s `Z.__file__` resolves under the nested `./baseAgent/`.
6. **Privacy:**
   - `pyproject.toml` carries `"Private :: Do Not Upload"`;
   - no file adds a publish workflow, an index URL or upload credentials;
   - `gh api repos/jlcatonjr/baseAgent --jq .private` is still `true` (read-only check).
7. `python -m agentteams.scan` over the branch diff shows no high-severity findings.

## 7. Deliverables

- [ ] `pyproject.toml`; `baseagent/_version.py`; `baseagent/errors.py`
- [ ] `baseagent/schemas/{trace,check-report,llm-uniformity-manifest}.schema.json`
- [ ] `baseagent/checks/` (`_report.py`, and `manifest.py`, `trace.py` and `drift.py`, each with `python -m`
      support)
- [ ] `STABILITY.md`, `CHANGELOG.md`, the corrected install guides
- [ ] tests (§6, gates 2–4) with the blocking fixture
- [ ] the Rule 9 plan and steps CSV
- [ ] a final report (§8)

## 8. Final report (≤500 words)

- the branch and its commits;
- what was packaged, including package data, and the dependency audit;
- every "propose" item and its resolution;
- the gate results, with numbers (the baseline and final failing IDs; the collaborator's suites under 5a and 5b; the
  install commands);
- any pinned-file proposal;
- follow-ups (e.g. the `serve/store.py:126` `_ask` bug, the deferred CLI and `run_model`).

## 9. Out of scope

- A CLI; `run_model`; a model registry; a per-module API reference; signature-parity tests.
- An HTTP server, or any change to `serve/`.
- Packaging `models/` or `serve/`, or adding `models/__init__.py`.
- WIT, the ports, `wasm/`.
- Any pinned file; `Projects/AgenticCapital/experiment1/**`; the manifest; the policy pin.
- Fixing the pre-existing test failures; CI changes.
- Publishing, pushing, tagging, or changing repository visibility.

## 10. Stop and report, instead of improvising, when

- a gate can't pass without weakening a check;
- packaging changes how the collaborator imports the harness;
- an installed `augment` can't find its snapshots or manifest without moving pinned files;
- anything would make the repository or package public.

## 11. Revision log

- **v1 → v2:** `@adversarial` and `@technical-validator` fixes. The main one: no `models/__init__.py`, because of PEP
  420 shadowing of the collaborator's import, plus a gate for it. See the commit `a027dcf` message.
- **v2 → v3 (lite, Jim 2026-10-01):**
  - scope narrowed to packaging, schemas, check runners and a short stability note; the CLI, `run_model`, the
    registry, the full API reference and signature parity are deferred;
  - privacy constraints added (§3.8, gate 6);
  - the broken `pip install -e .` in the install guides becomes the motivating fix.
