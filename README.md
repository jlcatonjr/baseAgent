# baseAgent

> **Quick links:** **[Interactive Landing App & API Site](https://jlcatonjr.github.io/baseAgent/)** · **[Live Models Lab](https://jlcatonjr.github.io/baseAgent/#/models)** · **[Endowments Sandbox](https://jlcatonjr.github.io/baseAgent/#/endowments)** · **[API Browser](https://jlcatonjr.github.io/baseAgent/#/api)** · **[Manuscripts](https://jlcatonjr.github.io/baseAgent/#/manuscripts)** ([Classic Explorer](https://jlcatonjr.github.io/baseAgent/explorer/))

**baseAgent** is an open-source, object-capability agent-based modeling (ABM) framework designed for running large-scale, mixed populations of rule-based and LLM-augmented agents without sacrificing security, experimental validity, or performance. Every agent starts as a lightweight, standard ABM object scheduled by the model; language-model access and tool harnesses are explicit, attenuable, and revocable capabilities granted only to the agents that need them.

Mixing thousands of deterministic agents with prompt-driven, nondeterministic LLM agents exposes simulations to privilege escalation, silent configuration drift, runaway API spend, and irreproducible results. `baseAgent` prevents those failure modes in one integrated stack.

## The `baseAgent` Nexus: Built for Secure, Reproducible Agentic Experiments

### 1. ABM-First Object-Capability Security (POLA by Construction)
- **Least authority by default:** Every agent reaches only the capabilities explicitly placed in its `Endowment` at construction. There is no global model registry and no back-reference from an agent to the `Model` authority root; reaching beyond granted capabilities raises `CapabilityError`.
- **Confused-deputy safe:** An LLM-augmented agent never holds the underlying model backend—only a `ModelAccess` handle bound to its own agent identity, budget, and `CaveatSet` (restrictions that only narrow authority and fail closed on revocation via `CapabilityManager`).
- **Pay-as-you-go confinement:** Plain agents run natively with zero LLM mediation or adversarial-confinement tax (provided their interactions stay off the mediated boundary). Runtime confinement layers—Endo.js/SES (`lockdown()` / `harden()`), WebAssembly components, or OS sandboxes—engage only where augmented agents hold authority. *(In the Python reference core, capability boundaries are enforced by object-graph and manager logic rather than a hard VM boundary; see [Stability → Honest ceiling](https://jlcatonjr.github.io/baseAgent/stability/#honest-ceiling).)*

### 2. Cryptographically Governed Experimental Integrity
- **Tamper-evident run gates:** Experiment runners bind live-run approvals to SHA-256 hashes of both experiment configuration and gate source code, automatically voiding stale approvals on code or config drift.
- **Hard budget & contract enforcement:** Fixed-ledger spend and attempt ceilings enforce hard cost caps via one-shot reservations, while the public sealed-backend surface (`sealed_backend`, `freeze_profile`) verifies served-model identity and per-cell reasoning-mode contracts.
- **Fault isolation & deterministic resume:** Append-only run journals support deterministic replay and bounded resume after provider interruptions, isolating reasoning or contract breaches cleanly without corrupting completed blocks.

### 3. Verifiable From Formal Model to Published Manuscript
- **Multi-language ocap architecture:** A zero-dependency Python 3.11+ reference core (`baseagent`, `augment`) paired with a hardened JavaScript (Endo.js/SES) port and language-neutral ports/prototypes in C, C++, Rust, Julia, and WebAssembly (`wit/`).
- **Formal & empirical alignment:** Optional proof-harness integration (`pip install -e ".[proofs]"`, pinned to signed `mathAgents v1.4.0` Lean 4 gates) alongside double-auction market benchmarks (`baseagent.markets`) and empirical LLM studies.
- **Unified interactive web application & manuscript publishing:** The [baseAgent Web App](https://jlcatonjr.github.io/baseAgent/) subsumes both the documentation entry and the in-browser Endo.js explorer into one dark/light interface (with `⌘K` / `/` quick-jump, an interactive WASM Sandbox & Confinement Architecture Explorer, and inline glossary tooltips). Visitors can test `CapabilityError`, `peek()`, immutable `endowment.augmented()`, and 1.1+ raw-`LocaleView` refusal live under SES `lockdown()`, run five reference ABM models in the browser (spatial dot worlds for Schelling, Sugarscape, and Sugarscape DGA; live market & firm-distribution monitors for ZI Traders and Axtell Firms), search all 22 `STABILITY.md` public API modules, and open compiled [Research Manuscripts](https://jlcatonjr.github.io/baseAgent/#/manuscripts) (starting with Experiment 1: *Stateless AI Traders in a Continuous Double Auction*). The standalone [Classic Explorer](https://jlcatonjr.github.io/baseAgent/explorer/) remains preserved at `/explorer/`.

## Installation & Quickstart

`baseAgent` requires **Python 3.11+** and has **zero runtime dependencies** for the core and augmented tiers (licensed under **Apache-2.0**):

```bash
git clone https://github.com/jlcatonjr/baseAgent.git
cd baseAgent
pip install -e .          # core + augment (stdlib-only)
pip install -e ".[dev]"   # test suite & schema validation
pytest -q tests/test_api_lite.py
```

- **Getting Started & First Model:** [Getting Started](https://jlcatonjr.github.io/baseAgent/getting-started/)
- **Double-Auction Tutorial:** [Tutorial](https://jlcatonjr.github.io/baseAgent/tutorial/)
- **Public API & Version Policy:** [STABILITY.md](STABILITY.md) · [API Reference](https://jlcatonjr.github.io/baseAgent/api-reference/) · [CHANGELOG.md](CHANGELOG.md)

## Repository Layout

| Path | Purpose |
|---|---|
| `baseagent/` | Python reference core (`Agent`, `Model`, `Endowment`, `Capability`, `Grid`, `Scheduler`, `markets`, `production`) |
| `augment/` | Optional POLA-governed LLM/harness tier (`CapabilityManager`, `ModelAccess`, `CaveatSet`, `llm_choice`, `sealed`, `gateway_client`) |
| `ports/` & `wasm/` | Endo.js/SES, C, C++, Rust, Julia, and WebAssembly component ports and conformance artifacts |
| `models/` & `experiments/` | Reference ABM models (Schelling, Sugarscape, Sugarscape Exchange, Axtell Firms, ZI Traders, CDA) and experiment harnesses |
| `docs_src/` | Source for the unified [Web App & Documentation Site](https://jlcatonjr.github.io/baseAgent/) (`docs_src/landing/`), [Classic Explorer](https://jlcatonjr.github.io/baseAgent/explorer/), and staged [Manuscripts](https://jlcatonjr.github.io/baseAgent/manuscripts/) |
| `Projects/` | Scholarly research deliverables, literature reviews, architecture specs, and Experiment 1 manuscript sources |
| `tests/` & `conformance/` | Unit, API, cross-port conformance, exposure-gate, and Playwright E2E test suites |

## Contributing & Governance

See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) for development setup, test commands, and release-policy conventions. Maintainer workflows and multi-framework agent-team definitions live under `.github/agents/`, `.claude/`, and `docs/researchteam-framework.md` (`agentteams v1.4.5` and `researchteam v1.4.2` are pinned in `toolchain.lock`; `mathAgents v1.4.0` is pinned in `pyproject.toml`).

<!-- Hand-authored public README.md (detached from `researchteam personalize` auto-overwrite). -->
