# Known limitations

What baseAgent does not do yet, or does differently from what you might expect. The public surface, the version
policy and the honest ceiling are in [Stability](stability.md); the security limits are in
[Security model](security-model.md). This page collects the rest, with where each is tracked.

## The framework

- **POLA in Python is discipline, not a runtime boundary.** See [Stability](stability.md), "Honest ceiling", and
  [Security model](security-model.md).
- **`LocaleView.neighbours()` returns agent objects by default.** Facets (`expose=`) are opt-in in 1.1, every
  in-repository model uses them, and the object default is deprecated; facets become the default in 3.0
  ([Concepts](concepts.md), "Space"). An augmented agent is already refused an object view, in Python
  and in Endo.js. In Endo.js the refusal depends on the augmentation being marked (`markAugmentation()`): the port has
  no built-in LLM capability, so a capability that reaches a model must mark itself, and a wrapper must be marked again.
- **The ports differ in how they refuse.** Python, Endo.js, C++ and Julia raise or throw; Rust returns a `Result`; C
  returns a code its caller must check ([Ports](ports.md)).
- **Not published.** The package is private and never goes to PyPI; install from a checkout
  ([Get started](getting-started.md)).

## The models

- **Sugarscape's death threshold.** Every port kills an agent only when its sugar falls below zero. Rule M as
  restated by Izquierdo et al. (2009)<!-- cite:Izquierdo2009Markov --> kills it at zero or below. The ports keep `< 0`
  (operator's decision, 2026-10-23); the book's own text has not been checked ([Sugarscape](models/sugarscape.md)).
- **Bit identity holds per Python minor version.** Python 3.12's float `sum()` is compensated, so a measure such as
  Schelling's segregation can differ in its last bit between 3.11 and 3.12 ([Porting](guides/porting.md)).
- **The ports do not match Python bit for bit.** Each port uses its own random generator, so runs agree within a port,
  not across ports ([Models](models/index.md); [Porting](guides/porting.md)).
- **The CDA market has no view in the explorer.** Its v15 version is ported to Endo.js, C, C++, Rust and Julia
  (`ports/*/cda_v15/`) and checked by `experiments/harness/cda_v15_port_conformance.py`
  ([CDA market](models/cda-market.md)).

## The explorer and the viewer

- **The explorer runs only the Endo.js port**, under SES `lockdown()`; the Python reference is documented, not run
  ([API explorer](interactive-explorer.md)).
- **The viewer's ZI column steps tick by tick through model internals**, because the model offers only whole periods
  (`runPeriod()`); the explorer steps whole periods. Adding a tick API means editing `zi_traders.mjs`, which the
  in-guest WebAssembly build bundles ([Visualizing](guides/visualizing.md)).
- **The viewer cannot open a trace file.** Its trace-replay engine is kept, by decision, but no menu uses it
  ([Visualizing](guides/visualizing.md)).

## Builds and checks

- **The WebAssembly builds are made by the operator**, are not in the repository, and go stale when their sources
  change. `node wasm/scripts/check-artifacts-fresh.mjs` reports which. Every build script now records its sources, but
  artifacts built before 2026-10-23 by six of them show as untracked until rebuilt, and the Julia WasmGC fallback
  (`wasm/julia/guest.wasm`) is outside the checked drop-zone (`wasm/scripts/README.md`). A record covers the sources a
  build lists, not its toolchain.
- **The Julia reach test runs in CI only from this release on.** Until the pytest job's Julia step (added on #217) is on
  `main`, `tests/test_port_reach_julia.py` skips in CI and runs on any machine with Julia.
- **The browser end-to-end test is run by the operator** before a release of the site, not in CI
  (`tests/e2e/api_site_e2e.mjs`).

The repository's own tooling (agent bridges, Goose, Codex) has its own known issues, listed in the
[Changelog](changelog.md).

## References

--8<-- "docs_src/reference/_generated/known-limitations-references.md"
