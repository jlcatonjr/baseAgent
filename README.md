# baseAgent

A generalized, **POLA-enforcing agent-based-modeling (ABM) framework** whose language-neutral
template ports to C, Rust, C++, Python, Julia, and hardened JavaScript (Endo.js / SES).

Every agent is **first** an ordinary object-oriented ABM object — state, behavior, and a `step()`
scheduled by the model, exactly like NetLogo, MASON, MESA, Repast, or Agents.jl. What is different
is *how an agent reaches the world*: only through its **endowment**, the set of object-capabilities
the model granted it at construction. There is no ambient authority and no back-reference to the
model. An LLM is not special — it is **one more capability** an agent may be endowed with, an
*augmentation* of the base class, never the base itself.

That single design choice is what makes the framework simultaneously:

- **Secure** — confinement and the caveat machinery engage *only* where the LLM / agentic-harness
  capability is actually held. An agent that calls the model never inherits the model's authority
  (confused-deputy-safe); augmentation is itself attenuable and revocable.
- **Efficient** — a plain agent runs native and fast and pays **no** per-agent LLM or
  adversarial-confinement cost. That is the common ABM case: many cheap agents.
- **Flexible** — capabilities are à la carte. A single model freely mixes plain and LLM-augmented
  agents, and each capability (a scoped locale view, an RNG stream, a market handle, model access) is
  granted explicitly and minimally by default.

## The one invariant

> An agent is a plain OOP object that reaches the world **only through its endowment**. No ambient
> authority, no model back-reference. Adding an LLM means adding the `model-access` capability — the
> same base class, one extra grant.

Where a language *enforces* this differs, and the framework is honest about it: Rust makes it
compile-time (ownership), Endo.js / SES makes it a runtime boundary (hardened closures), and
C / C++ / Julia / Python make it discipline that an OS-confinement layer must backstop.

## Two media in one framework

baseAgent is deliberately two things at once — see
[docs/modeling-vs-production.md](docs/modeling-vs-production.md):

1. **A modeling medium** — a runnable ABM engine you use today to build and study models. This half
   is real, tested, and fast.
2. **A secure-production medium** — a security architecture for deploying potentially adversarial,
   LLM-augmented agents. This half is a *sound foundation and an honest map of the build-out*: the
   enforcement **logic** (mediation, revocation, budgets, fail-closed caveats) is validated
   in-session, but the **unforgeable runtime boundary** (SES / WASM / OS confinement) is
   operator-out-of-band because the in-session sandbox blocks those toolchains. Do not deploy the
   reference implementation as-is as your safety boundary against untrusted agents.

Throughout the repo, **"OOB" (operator-out-of-band)** marks a claim whose real check needs a
toolchain the development sandbox blocks (rustc, clang `wasm32`, `wasmtime`, `npm i ses`, …); the
source is authored for correctness against the shared contracts and the Python reference, and the
operator's first build is the real check.

## Quick start — run the Python reference

The runnable, in-session-validated anchor is the Python reference in [baseagent/](baseagent/) with
three canonical models in [models/](models/):

```bash
python3 -m pytest -q tests/          # core, models, augmentation, caveats, serve tier
python3 models/schelling.py          # segregation: mean same-kind fraction 0.50 → 0.91
python3 models/sugarscape.py         # rules G+M: population 400 → carrying capacity 235, Gini 0.363
python3 models/zi_traders.py         # Gode–Sunder ZI-C: allocative efficiency 0.95, price → CE 105
```

Each model is POLA-structured — agents are endowed only with scoped capabilities (a census / locale
/ sugar-view / market handle plus an RNG stream), never the model or the whole world — and each
reproduces its textbook emergent result.

## Repository layout

| Path | What it is |
|---|---|
| [baseagent/](baseagent/) | **Python reference core** (Tracks A + B): `Agent`, `Endowment`, schedulers, model-owned `Grid` exposed as a scoped `LocaleView`. POLA by construction. |
| [models/](models/) | Canonical ABMs on the core — Schelling, Sugarscape, zero-intelligence traders. Each also carries an **opt-in LLM tier** (`llm_agents=…`, `backend=…`; default OFF = plain model unchanged) that endows agents as `LLM*Agent` whose decision is a mediated, fail-closed LLM choice over the model's *legal* option set — via the shared `augment.llm_choice` protocol and `augment.augmented_goose_backend`, with `fallback_rate`/`assert_llm_ran` telemetry. |
| [augment/](augment/) | **Augmented / confined tier** (Track C): the `CapabilityManager` (sole importer of the model backend, single mediation site), the attenuated `ModelAccess` handle, the model-agnostic `llm_choice` protocol, the blessed `augmented_goose_backend`, and caveats-as-data (Track D). Built on the frozen core without editing it. |
| [serve/](serve/) | **Application-tier host reference**: durable revocation / budget / audit store, mediated egress (DLP), limits, multi-tenancy, gateway, secrets. App-tier durability and discipline — **not** a runtime boundary (it runs in the agent's address space; bypass tests prove it). |
| [wit/](wit/) | `baseagent-abm.wit` — the language-neutral capability contract every port binds: the base `step` plus the à-la-carte locale / rng / market capabilities and the `model-access` augmentation. |
| [ports/](ports/) | The same two contracts realized in C, Rust, C++, Julia, and Endo.js. C and Endo.js are the two canonical anchors (bare-metal-efficiency and hardened-ocap tiers). |
| [wasm/](wasm/) | **Route-W**: the WASM-baseline confinement path — a frozen, main-owned WIT world plus the one JS host and a conformance harness that checks the backend is unreachable from a guest's import surface. |
| [viz/](viz/) | Language-neutral trace schema (`baseagent-trace/v1`) and a single D3 template that renders any port's trace unchanged — visualization integrated regardless of source language. |
| [Projects/](Projects/) | The **scholarly-research half**: source-grounded literature reviews and specifications (see below). |
| [docs/](docs/) | Protocols, specs, runbooks, and [docs/baseAgentForBeginners/](docs/baseAgentForBeginners/) (audience-tiered guides + the production-readiness report). |
| [tests/](tests/) | The pytest suite exercising the core, models, augmentation, caveats, and the serve tier. |

## The scholarly-research half

baseAgent carries a heavy, source-grounded research element: every architectural claim is backed by
peer-reviewed or primary computer-science sources, cited in Chicago style. The literature reviews and
specifications live under [Projects/](Projects/):

| Project | Focus |
|---|---|
| `ABMComputation/` | Agent-based computation — foundations and theory. |
| `ABMFrameworks/` | Survey of ABM frameworks (NetLogo, MASON, MESA, Repast, Agents.jl, FLAME, Helipad, peers). |
| `SecurityPOLA/` | Agentic security, the Principle of Least Authority, and the object-capability model. |
| `CapabilityArchitecture/` | The architecture-and-capability specification and development metaplan that the reference implementations realize. |
| `LanguageAnchorSelection/` | The rationale for the C and Endo.js canonical anchors. |
| `CorpusSmokeTest/` | Source-corpus validation. |

Bibliographies live at `Projects/*/references/bibliography.bib`. No reference is fabricated; every
citation is verifiable in its project bibliography.

## Language ports at a glance

All six ports bind the same [wit/](wit/) interface spine and emit the same [viz/](viz/) trace schema.

| Port | In-session status | Enforcement of the endowment invariant |
|---|---|---|
| **Python** ([baseagent/](baseagent/)) | ✅ validated (pytest) | reference semantics; discipline, not a runtime boundary (honest ceiling) |
| **C** (`ports/c/`, canonical) | ✅ validated (clang) | opaque `void*` handles — forgeable → backstopped by OS confinement (Route-C) |
| **Endo.js / SES** (`ports/endojs/`, canonical) | ✅ logic validated (node); SES layer OOB | hardened closures — **strongest**; `census._locale` unreachable by reflection |
| **Rust** (`ports/rust/`) | ⚙ OOB (rustc absent) | endowment = owned fields; POLA is **compile-time** |
| **C++** (`ports/cpp/`) | ⚙ OOB; `-fsyntax-only` clean | RAII (`unique_ptr` / ref); memory-unsafe → Route-C ceiling |
| **Julia** (`ports/julia/`) | ⚙ OOB (julia absent) | Route-C-only; numeric hot-loop anchor |

## Development governance

This repository is developed with an agent-team workflow (governance, security clearance, and
conflict-audit roles) bridged to Claude, GitHub Copilot / VS Code, and a Goose harness. That
infrastructure supports *building* baseAgent — the scholarly research and the reference
implementations — and is documented in [CLAUDE.md](CLAUDE.md), [AGENTS.md](AGENTS.md), and
[.github/](.github/). It is scaffolding around the framework, not part of the framework itself.

## Honest ceiling, restated

The parts of baseAgent that make an agent boundary *unforgeable at runtime* — SES compartments (Layer
A), WASM components (Layer B), and OS confinement (Layer C) — are the operator's build-out, gated on
empirical evidence the in-session sandbox cannot produce. Two limits are permanent and must be
*designed around*, never claimed closed: **T6** (an augmented agent exfiltrating through its own LLM
endpoint) stays bounded-but-never-closed, and the **host is the trusted computing base**. baseAgent
is a genuinely sound foundation and a head start on the hard decisions — and it says so plainly.
