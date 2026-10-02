# Changelog

All notable changes to baseAgent are documented here. The format follows
Keep a Changelog (version 1.1.0); see `STABILITY.md` for what is public. The package is
private and is never published.

## [0.1.0] - 2026-10-01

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
