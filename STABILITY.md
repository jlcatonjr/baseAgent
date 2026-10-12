# Stability

**The repository is private; this package is never published.** `pyproject.toml` carries the trove classifier
`Private :: Do Not Upload`, which makes PyPI reject an upload. Install it from a checkout (`pip install -e .`).

## Version policy

baseAgent is at **0.x** (currently `0.2.0.dev0` on `main`, single source `baseagent/_version.py`). Anything may change in a minor
release, and every change to the public surface below gets a `CHANGELOG.md` entry. There is no further SemVer
commitment.

## Public (documented) surface

What is documented here is public; anything undocumented, and every `_name`, is internal.

- `baseagent.__all__`: `Agent`, `Capability`, `CapabilityError`, `Endowment`, `NO_ENDOWMENT`, `Grid`,
  `LocaleView`, `Model`, `RNGStream`, `Scheduler`, `RandomActivation`, `SimultaneousActivation`; and
  `baseagent.__version__`.
- `augment.__all__`, **except** `augmented_goose_backend`: `Ask`, `AskError`, `CapabilityManager`, `ModelAccess`,
  `ModelBackend`, `assert_tier_ran`, `fallback_share`, `outcome_shift`, `exceeds_noise`, `two_control`,
  `mechanism_report`, `MechanismReport`, `Caveat`, `CaveatSet`, `Decision`, `NO_CAVEATS`, `PINNED_VOCABULARY`,
  `max_prompt_len`, `prompt_prefix`, `deny_substring`, `expires_after_tick`, `max_calls`.
- The JSON Schemas shipped in `baseagent/schemas/` (Draft 2020-12): `trace.schema.json`
  (`baseagent-trace/v1`), `check-report.schema.json` (`baseagent-check-report/v1`) and
  `llm-uniformity-manifest.schema.json` (`baseagent.llm-uniformity/v1`).
- The trace format `baseagent-trace/v1` (`viz/trace-schema.md`; the Python emitter `baseagent/trace.py`).
- `baseagent.errors`: `BaseAgentError`, `SchemaError`, `CheckInputError` (each docstring says whether it is fatal).

### Exceptions that stay where they are

These predate v0.1, live in their own (some pinned) modules, and are **not** re-parented under `BaseAgentError`:
`baseagent.CapabilityError`; `augment.caveat.CaveatDenied` (internal; turned into an `AskError` value, never seen
by an agent); in `augment.backends.*` (not covered, below): `ProfileMismatch`, `BackendError`, `UniformityError`,
`GooseBackendError`, `NotConfigured`. `augment.AskError` is a value (the WIT `ask-error` variant), not an exception.

## Not covered

- The `python -m baseagent.checks.*` runners: outside SemVer, like agentteams' `python -m` runners. Their JSON
  output follows `check-report.schema.json`, but flags, finding codes and details may change in any release.
- `augment.backends.*` (the backends, the uniformity checks, the snapshots' layout).
- `augmented_goose_backend`.
- `serve/`, `experiments/` and `models/`: not packaged; used from the checkout. `models/` deliberately has no
  `__init__.py` (a collaborator imports `models.zi_traders` from a nested harness clone as a PEP 420 namespace
  portion; a regular `models` package on `sys.path` would shadow it).
- LLM-augmented paths (live model calls, Goose, the OpenRouter backends).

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
that chooses to reach around it. The runtime boundary for the augmented tier is the operator's OS/WASM confinement
layer. Nothing in 0.1, or so far in 0.2.0.dev0, returns a backend or widens a grant.
