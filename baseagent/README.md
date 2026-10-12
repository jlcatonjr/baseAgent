# baseagent — runnable Python reference (Tracks A + B) + canonical models

A **runnable, POLA-structured reference implementation** of the baseAgent core, with three classic
ABMs built on it to validate the core in-session. This realizes **Track A (core ABM engine)** and
**Track B (capability model & endowment)** of the development metaplan
(`../Projects/CapabilityArchitecture/15-development-metaplan.md`) and the base agent model of doc
`01`. It is the *runnable-now* half of the framework; the WASM-confined augmented tier (Tracks C/D)
and the Endo.js/C reference anchors (Track E) stay operator-OOB / gated (their toolchains are
blocked by the live sandbox).

## What it is

An agent is a plain OOP object (`Agent`: state + `step()`) that reaches the world **only through its
`Endowment`** — the capabilities the model granted it at construction. There is no ambient authority,
no `model` back-reference. An LLM is not special: it would be **one more capability** in an
endowment (the augmentation seam, `Endowment.augmented(...)`), so a plain agent and an LLM agent are
the same base class with different endowments (doc 01).

| Module | Role |
|---|---|
| `capability.py` | `Capability`, `Endowment` — POLA by construction; the augmentation seam |
| `agent.py` | base `Agent` — OOP object, grant-only authority, no ambient reach |
| `scheduler.py` | `RandomActivation`, `SimultaneousActivation` — capability-blind |
| `space.py` | `Grid` (model-owned) exposed to agents only as a scoped `LocaleView` capability |
| `model.py` | `Model` (authority root that endows agents) + `RNGStream` capability |

## Validated in-session (`pytest tests/` → 46 passed)

Three canonical models (`../models/`), each POLA-structured (agents endowed only with scoped
capabilities — a census/locale/sugar-view/market-handle + an RNG stream — never the model or the
whole world) and each reproducing its textbook emergent result:

| Model | Emergent result (seeded, in-session) |
|---|---|
| **Schelling** (`schelling.py`) | mean same-kind-neighbour fraction 0.50 → 0.91; unhappy 407 → 0 |
| **Sugarscape** (`sugarscape.py`, rules G+M) | population 400 → carrying capacity 235; wealth Gini 0.363 |
| **Zero-intelligence traders** (`zi_traders.py`, Gode–Sunder ZI-C) | allocative efficiency 0.95; prices converge to CE = 105 |

**Packaged in 0.2 (plan item T2-8).** The ZI-traders market and the reusable double auction are part of the package as
`baseagent.markets.zi_traders` and `baseagent.markets.cda`, and Experiment 1's production layer as
`baseagent.production`. Their old checkout paths (`models/zi_traders.py`, `models/cda/`,
`experiments/agenticcapital_production/`) are aliases of the same modules (`baseagent/_alias.py`); `models/` keeps no
`__init__.py` (PEP 420; `STABILITY.md`).

## Honest ceiling (doc 01 §2 / §8)

In Python, plain-agent POLA is **discipline + trust, not a runtime boundary**: a hostile agent could
reflect past its endowment (`gc`, `__closure__`, private slots). The framework does **not** claim to
catch that — plain agents are trusted modeler code. The runtime boundary (Layers A/B/C, the
Capability-Manager, the caveat-policy) is reserved for the **augmented / LLM tier** (Tracks C/D),
which this reference deliberately does not build. `tests/test_core.py` includes a test that
*demonstrates* the non-guarantee rather than papering over it.

## Run

```bash
python3 -m pytest -q tests/        # 46 passed (core, 3 models, augmentation + caveat)
python3 models/zi_traders.py       # or schelling.py / sugarscape.py — prints its emergent metrics
```
