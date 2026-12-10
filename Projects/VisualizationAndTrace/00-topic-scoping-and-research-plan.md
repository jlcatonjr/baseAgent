# 00 — Topic Scoping and Research Plan: Visualization and Trace

**Project:** `Projects/VisualizationAndTrace/`
**Author:** Claude (Opus 4.8, ResearchTeam primary-producer role), on operator request
**Created:** 2026-09-07
**Plan of record:** `tmp/by-week/2026-W37/missing-domain-projects.plan.md` (+ `.steps.csv`)
**Citation style:** Chicago author-date (17th ed.). Internal claims are path-grounded and tagged
`[INTERNAL]` against a file on disk (the source of record).

---

## 1. Purpose

This project documents baseAgent's **visualization and trace-rendering subsystem** — the part of the
framework that turns an agent-based model run, executed in any of several languages and confinement
tiers, into something a human can watch, scrub, compare, and download. The subsystem is small on disk
but conceptually load-bearing: it is the concrete demonstration of the framework's thesis that
**visualization is integrated regardless of the implementation language** because every port emits its
run as one language-neutral data contract (`viz/trace-schema.md`:1–8 `[INTERNAL]`).

The deliverable is a source-grounded description of three things and how they fit together:

1. the **trace schema** (`baseagent-trace/v1`) that every language port emits and the D3 viewer reads;
2. the **three execution modes** (trace / live / wasm) by which the viewer can drive a model, and the
   render-check harness that validates the data path in-session; and
3. the **in-browser rendering architecture** — the live D3 + SES viewer, its vendored dependencies,
   and the Python reference-sample generator.

## 2. Scope

**In scope (source of record on disk):**

- `viz/README.md` — the viewer's own description of what it is and its honest ceiling.
- `viz/trace-schema.md` — the `baseagent-trace/v1` data contract.
- `viz/index.html` — the live D3 + SES viewer (engines, render, playback loop, trace download,
  Execution-modes tab).
- `viz/check_render.mjs` — the node harness that replays every render computation against the saved
  sample traces.
- `viz/make_samples.py` — the Python reference-sample producer.
- `viz/samples/*.trace.json` — the shipped reference traces (native runs across Python / C / C++ /
  Rust / Julia / Endo.js).
- `viz/vendor/` — the vendored D3 and SES builds that let the page run offline.
- `docs/viz-execution-modes-report.md` — the accuracy-audited explanation and design spec for the
  trace / live / wasm modes.

**Out of scope (named, not developed here):**

- The **model semantics** themselves (Schelling's rule, Sugarscape metabolism, ZI budget constraint,
  Axtell best-response). Those are the L0 core owned by `models/` and `ports/`; this project treats
  them as the *input* to visualization, not its subject.
- The **capability / confinement architecture** in depth (SES Layer A, the wasm Layer B, WIT). That is
  `Projects/CapabilityArchitecture/`'s subject; this project cites it where the viewer's modes touch it
  but does not re-derive it.
- The **wasm build toolchain** (`wasm/scripts/build-*.sh`, `jco` transpilation). This project records
  that built artifacts are a runtime precondition of the wasm mode but does not document how they are
  built.
- **Browser-only rendered pixels and pointer interactions.** The build sandbox has no browser
  (`viz/README.md`:77–91 `[INTERNAL]`); anything that can only be confirmed by a real browser render is
  marked as such and is not claimed as validated.

**Amendment (2026-10-30).** At Jim's request the scope is extended to analytics in general: which standard
interactive applications baseAgent should provide for analysing any results (component 06). For 06, external
sources may also be new entries checked against Crossref or the documentation page, not only pool copies (§4, rule 3);
each new entry's note records the check.

## 3. Research questions

- **RQ1 — Data contract.** What exactly is a `baseagent-trace/v1` document, which fields are required
  vs optional, and what invariant lets one D3 template render any conforming trace regardless of the
  producing language?
- **RQ2 — Execution modes.** What are the trace, live, and wasm modes; where does `step()` run in each;
  what confines the agent in each; and what do their combinations teach?
- **RQ3 — Validation ceiling.** What does `check_render.mjs` actually verify in-session, and what is
  explicitly *not* verified (the honest browser-only ceiling)?
- **RQ4 — Rendering architecture.** How does the viewer construct, step, render, and record a model
  live in the browser; how are the two heavy dependencies (D3, SES) vendored; and how are the shipped
  sample traces produced?
- **RQ5 — Analytics (added 2026-10-30, component 06).** Which standard interactive applications should
  baseAgent provide for analysing any model's results, what data and declarations do they need, and which of
  the existing applications can each grow from?

## 4. Method

1. **Read the source of record first.** Every file in §2 is read with Read/Grep before any claim is
   written. No behaviour is characterized from memory.
2. **Path-ground every internal claim.** Each claim about baseAgent cites a real file and, where apt, a
   line number, tagged `[INTERNAL]`. The verifier can open the cited line and confirm.
3. **Cite external scholarship only from the verified pool.** External sources (ABM visualization
   platforms, provenance/trace capture, in-browser rendering) are cited only by copying a
   already-verified `.bib` entry verbatim from `Projects/ABMComputation/`,
   `Projects/ABMFrameworks/`, or `Projects/CapabilityArchitecture/`. No `.bib` entry is invented.
4. **Well-formed ≠ resolved.** A clean render-check or a resolving DOI is treated as *navigation*, never
   as proof of non-fabrication. Uncertain items are marked `UNVERIFIED` and excluded from load-bearing
   use.

## 5. Component plan

| # | Deliverable | Kind | Grounding |
|---|-------------|------|-----------|
| 00 | `00-topic-scoping-and-research-plan.md` | scope | this file |
| 01 | `01-literature-review.md` | external lit | pool citations, Chicago author-date |
| 02 | `02-trace-schema-and-execution-modes.md` | `[INTERNAL]` | `viz/trace-schema.md`, `docs/viz-execution-modes-report.md`, `viz/check_render.mjs` |
| 03 | `03-rendering-architecture-and-vendoring.md` | `[INTERNAL]` | `viz/index.html`, `viz/vendor/`, `viz/make_samples.py`, `viz/samples/` |
| 04 | `04-conclusion-and-executive-summary.md` | synthesis | 00–03 |
| 06 | `06-analytics-applications-for-baseagent.md` | synthesis and recommendation (added 2026-10-30) | the code and schemas on disk; framework documentation; the methods literature |
| — | `references/bibliography.bib` | refs | verbatim pool entries actually cited; checked new entries for 06 |
| — | `STATUS.md` | status | phase table + binding discipline |

The audit ledger (05) is produced by the orchestrator, not here; this project is left audit-ready.

## 6. Cross-project relationships

- **Consumes ABM run traces** from `models/` (`models/schelling.py`, `models/sugarscape.py`,
  `models/zi_traders.py`, `models/axtell_firms.py` — all present `[INTERNAL]`) and their Endo.js ports
  (`ports/endojs/models/*.mjs`, present `[INTERNAL]`), plus experiment output under `experiments/`
  (`experiments/live/`, `experiments/harness/`, `experiments/results/` present `[INTERNAL]`). The
  visualization subsystem is downstream of model execution: it renders what those produce.
- **References** `Projects/CapabilityArchitecture/` for the confinement layers (SES Layer A, wasm
  Layer B, WIT) that the live and wasm modes rely on; it cites that architecture rather than redoing
  it.
- **Relates to** the ABM-frameworks survey (`Projects/ABMFrameworks/`) for the external comparison
  point in Doc 01: mainstream ABM platforms (NetLogo, MASON, Repast, Mesa, Agents.jl) each couple a
  model runtime to a *platform-specific* visualizer; baseAgent's design instead separates a
  language-neutral trace from a single renderer.
- **Does not duplicate** the model-semantics documentation; those live with the models.

## References

This scoping document makes no external scholarly claims; its external comparison is developed and
cited in `01-literature-review.md`. Internal references are the on-disk files enumerated in §2 and §6,
each cited inline with its path (source of record).
