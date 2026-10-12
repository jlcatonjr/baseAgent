# Changelog

All notable changes to baseAgent are documented here. The format follows
Keep a Changelog (version 1.1.0); see `STABILITY.md` for what is public. The package is
private and is never published.

## [0.2.0] - Unreleased

Development of 0.2 happens on `main`; 0.1 is maintained on the `release/0.1` branch (framework documentation and
security fixes only). The work is sequenced by the AgenticCapital integration plan
(`Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/PLAN.md`), which moves Experiment 1 to 0.2
before its final runs.

### Changed
- `baseagent.__version__` is `0.2.0.dev0` (PEP 440).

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
