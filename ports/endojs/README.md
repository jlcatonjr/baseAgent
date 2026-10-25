# baseAgent — Endo.js / SES managed-ocap anchor (Track E)

The **canonical Track-E JS anchor** of baseAgent: a pure-ES-module realization of the base `Agent`,
the capability/endowment ocap model, the scheduler, and the model authority-root — plus the three
canonical models (Schelling, Sugarscape, ZI-traders) — all POLA-structured. It binds to the same
language-neutral contracts as every other port:

- **`wit/baseagent-abm.wit`** — the interface spine (`locale`, `rng`, `market`, `model-access`;
  `plain-agent` / `augmented-agent` worlds). The JS capabilities realize these semantics natively.
- **`viz/trace-schema.md`** — the `baseagent-trace/v1` data spine. Each model emits one conforming
  JSON, rendered by the same D3 template (`viz/index.html`) with no knowledge of the producing
  language.
- The **Python reference** (`baseagent/` + `models/`) — this port mirrors its structure and
  reproduces its emergent results (not bit-for-bit; each port is internally deterministic per
  trace-schema rule 5).

## Two run modes

### (a) `run.mjs` — plain node, no SES  ✅ VALIDATED IN-SESSION

```bash
node ports/endojs/run.mjs
```

Runs all three models, asserts the emergent results, prints metrics, and writes
`viz/samples/endojs-{schelling,sugarscape,zi}.trace.json`. No dependencies — pure ES modules.

**In-session validated metrics** (re-measured 2026-10-22 with node v24.22.1, `node ports/endojs/run.mjs`, on
`fix/api-remediation-2026-10-22`; this port's PRNG; the committed `viz/samples/endojs-*.trace.json` regenerate byte for
byte):

| Model | Result | Assertions |
|---|---|---|
| Schelling (30×30, density 0.8, threshold 0.55, seed 42, 40 ticks) | segregation **0.496 → 0.928**, unhappy **417 → 0** (quiescent from tick 15) | mild preference drives high segregation |
| Sugarscape (n=400, 50×50, seed 42, 150 ticks) | population **400 → 241** plateau, surviving-wealth **Gini 0.382** | die-off to carrying capacity; skewed wealth |
| ZI-traders (seed 0, 25 periods) | efficiency **0.946**, mean price **105.98** (CE **105.0**), **11.24** trades/period | high efficiency + price convergence from zero intelligence |

All 12 emergent-result assertions pass; all three traces parse and conform to `baseagent-trace/v1` (series aligned to
frames). This table had kept earlier values: Sugarscape 211, Gini 0.384 until `fefebe62` (2026-08-28, the random rule-M
tie-break), and Schelling 0.917 until `8b906111` (2026-09-25, the strict parser unification); both checked by running
each commit and its parent. The Python anchor at the same settings: Schelling 0.502 → 0.907; Sugarscape 400 → 235,
Gini 0.363; ZI efficiency 0.952, mean price 102.06 (`ports/README.md` gives the commands).

### (b) `harden.mjs` — SES-hardened entry  ⚠ OPERATOR-OOB (authored, not run in-session)

```bash
npm install --prefix /abs/path/to/vetted ses@<pinned-version>   # BLOCKED in the live sandbox (EPERM)
BASEAGENT_SES=/abs/path/to/vetted/node_modules/ses node ports/endojs/harden.mjs
```

SES is loaded only from `BASEAGENT_SES`, which must be the absolute path to a pinned, vetted `ses` package directory;
without it, or if the entry resolves outside that directory, `harden.mjs` refuses to run (exit 2). A bare
`import 'ses'` is never used, because module resolution could pick up an unvetted copy (CWE-427). Then
`lockdown(); harden(...)`. Freezes the realm's shared intrinsics (no prototype
pollution) and transitively hardens every minted capability into a tamper-proof ocap handle — the
**runtime boundary** the plain-node path lacks. **Not run in-session**: `npm install ses` fails with
EPERM under the live sandbox, and **SES-on-StarlingMonkey is UNVERIFIED** (doc 05 §F3); the wasm
Component packaging route additionally needs the SES no-eval precompiled path
(`__syncModuleFunctor__`, doc 05 §F3/F4).

## POLA structure (what "managed ocap" means here)

- **The model is the authority root.** It owns the world (grid, sugar field, market) and mints one
  narrow capability per agent at construction. Capabilities flow strictly downward.
- **An agent reaches the world ONLY through its endowment** — a frozen name→capability map. `cap(name)`
  on an un-granted name **throws** (`CapabilityError`; POLA-by-name, not merely denied). There is no
  `agent.model` back-reference and no ambient/global registry.
- **Capabilities are hardened closures.** Each capability captures its private authority (the locale
  view, the sugar field, the market, the RNG cursor) in a **closure variable no reflection can
  reach** — e.g. `census._locale` is `undefined` from outside. This is genuinely stronger
  encapsulation than the Python anchor's `__slots__` sealing (which `gc`/attribute access still
  pierces, Python "POLA leak ledger" #1).
- **`harden()` where SES is present.** `core/harden.mjs`'s `maybeHarden` is the identity on the
  plain-node path and the real SES `harden` under lockdown — the same core source runs both ways.

### Honest ceiling

- **Plain-node POLA is discipline + closure capture, NOT the SES runtime boundary.** Closure capture
  protects each capability's *own* state, but without `lockdown()` the shared intrinsics/prototypes
  remain mutable and ambient host globals (`globalThis`, `process`, `fetch`) remain reachable. Only
  `harden.mjs` (OOB) closes that — and only for the confined tier.
- **Plain agents are trusted modeler code** (doc 01 §2). The runtime boundary is reserved for the
  *augmented* (LLM) tier — which these three guardrail-compliant plain-agent models deliberately do
  not use (no real LLM, no wasm).
- **Cross-language traces need not match bit-for-bit** (trace-schema rule 5); each is internally
  deterministic for a fixed seed. This port uses its own `mulberry32`/`xmur3` PRNG, so numbers differ
  slightly from Python while the emergent *phenomena* match.

## Layout

```
ports/endojs/
  core/
    harden.mjs       maybeHarden (SES seam; identity on plain node) + sesActive()
    capability.mjs   CapabilityError, makeEndowment (hardened closure), NO_ENDOWMENT
    rng.mjs          makeRNGStream + deriveSeed (mulberry32 / xmur3, cross-process deterministic)
    agent.mjs        base Agent (aid + endowment + step; cap(name) POLA-by-name)
    scheduler.mjs    Scheduler, RandomActivation, SimultaneousActivation
    space.mjs        Grid (model-owned) + makeLocaleView (scoped spatial capability)
    model.mjs        Model authority-root (owns rng, endows agents, collectors)
    trace.mjs        Trace builder → baseagent-trace/v1
    index.mjs        frozen public core surface (models import ONLY from here)
  models/
    schelling.mjs    NeighbourCensus capability + SchellingAgent + SchellingModel
    sugarscape.mjs   SugarField (model-owned) + SugarView capability + SugarAgent + Model + gini()
    zi_traders.mjs   Market (model-owned CDA) + MarketHandle capability + ZITrader + Model
  run.mjs            (a) plain-node: run + assert + write traces  ✅ in-session
  harden.mjs         (b) SES-hardened entry                       ⚠ operator-OOB
  README.md
```

## The v15 market (`cda_v15/`, plan items T4-1 and T4-7)

`cda_v15/` holds two things. One is Experiment 1's v15 continuous double auction (`docs/specs/cda-v15.spec.md`),
written natively in ES modules on this port's `core/harden.mjs` seam. The other is the CPython-semantics MT19937
generator it runs on (`docs/specs/rng-cpython-mt19937.spec.md`).

- It passes every RNG vector.
- It passes the conformance harness, `--port endojs`: 44,000 of 44,000 control runs at draw level and 132 of 132 saved
  streams.
- It ran both on plain Node and under SES `lockdown()`.

See `cda_v15/README.md`. The older `core/rng.mjs` (mulberry32) is unchanged; the three canonical models above still
use it.
