# STATUS — Visualization and Trace

**Project:** `Projects/VisualizationAndTrace/`
**Created:** 2026-09-07 · **Author:** Claude (Opus 4.8, ResearchTeam roles), on operator request
**Plan of record:** `tmp/by-week/2026-W37/missing-domain-projects.plan.md` (+ `.steps.csv`)

## Purpose

A source-grounded description of baseAgent's **visualization and trace-rendering subsystem** — the
part of the framework that turns an ABM run (in any language, in any of three execution modes) into a
watchable, scrubbable, downloadable artifact. The project documents three things and how they compose:

1. the **`baseagent-trace/v1` data contract** every language port emits and the one D3 template reads;
2. the **three execution modes** (trace · live · wasm) the viewer drives a model with, and the
   `check_render.mjs` render-check that validates the data path in-session; and
3. the **in-browser rendering architecture** — the live D3 + SES viewer, its vendored dependencies,
   and the Python reference-sample generator.

## Phase status

| Phase | Deliverable | State | Gate |
|-------|-------------|-------|------|
| 0 Scope | `00-topic-scoping-and-research-plan.md` | **DONE** | scope, RQs, method, cross-project relationships defined |
| 1 Lit review | `01-literature-review.md` | **DONE** | pool citations only (verbatim); Chicago author-date; `## References` with URLs/DOIs; UNVERIFIED items isolated (§7) |
| 2 Trace & modes | `02-trace-schema-and-execution-modes.md` | **DONE** | `[INTERNAL]` path-grounded to `viz/trace-schema.md`, `docs/viz-execution-modes-report.md`, `viz/check_render.mjs` (file:line) |
| 3 Rendering arch | `03-rendering-architecture-and-vendoring.md` | **DONE** | `[INTERNAL]` path-grounded to `viz/index.html`, `viz/vendor/`, `viz/make_samples.py`, `viz/samples/` (file:line) |
| 4 Conclusion | `04-conclusion-and-executive-summary.md` | **DONE** | synthesis + executive summary + open items; `## References` with URLs/DOIs |
| — Refs | `references/bibliography.bib` | **VERIFIED** | 18 entries copied VERBATIM for 00–04; 29 added 2026-10-30 for 06 (13 copied verbatim from other project pools, 16 new, each checked against Crossref or the page); 22 added 2026-10-31 for 07 (each checked against Crossref or the page, or marked); no invented entry |
| 5 Audit ledger | `05-adversarial-conflict-audit.md` | **DONE** | covers 00–04 |
| 6 Analytics catalogue | `06-analytics-applications-for-baseagent.md` | **DRAFT v2 (2026-10-30)** | scope extended to analytics in general (00 §2, amendment); new bib entries checked against Crossref or the page; adversarial, conflict and technical audits done; citation audit PASS; §10 recommendations approved by Jim 2026-10-30; v1 built on `feat/analytics-v1` (§12) |
| 7 Garden UX program | `07-garden-ux-research-program.md` | **DRAFT v2 (2026-10-31)** | research program + integration strategies for layered disclosure (Jim's request); 22 new bib entries, Crossref- or page-checked; adversarial and conflict audits done; §9 decided 31 Oct; P0 done; `garden-research/` holds the task list (v2), the path inventory and the path investigation (v2: 41 paths, UX-214–237, R1–R23) |

## Binding discipline (see CLAUDE.md Constitutional Rules 5, C-4)

- **Internal claims are path-grounded.** Every claim about baseAgent cites a real file on disk
  (`[INTERNAL]`, source of record), with a line number where apt. Each cited path was read before the
  claim was written.
- **No fabricated references.** For 00–04, every external source is a verbatim copy of an already-verified pool
  `.bib` entry (keys/URLs/DOIs/notes unaltered). For 06 (2026-10-30), new entries were also added, each checked
  against Crossref or by fetching the page, with the check recorded in its note. No `.bib` entry was invented. A source absent from the
  pool was marked **UNVERIFIED** (`01` §7) and excluded from load-bearing use.
- **Well-formed is not resolved.** A clean `check_render.mjs` run and resolving pool DOIs are
  navigation for a human to confirm, never proof of non-fabrication or of correct rendered pixels.
- **Honest ceiling carried through.** The literal canvas/SVG pixels and pointer interactions are
  browser-only and not captured in-session (`viz/README.md`:77–91); the wasm mode needs operator-built
  artifacts. Both caveats are stated in every relevant component.

## Open items

- **Stale sample fixtures.** `viz/samples/` holds four older `*-wasm` / `wasm-*` fixtures not
  referenced by any current MATRIX cell (`03` §8) — candidates for a `@cleanup` review; left untouched
  (non-destructive default).
- **No dedicated external source** for browser-D3-scientific-rendering or formal provenance exists in
  the pool; that discussion is argued by analogy and grounded internally (`01` §7). None fabricated.

## Cross-project relationships

- **Consumes** ABM run traces from `models/` and `ports/endojs/models/` and experiment output under
  `experiments/`; the visualization subsystem is downstream of model execution.
- **References** `Projects/CapabilityArchitecture/` for the confinement layers (SES Layer A, wasm
  Layer B, WIT) the live and wasm modes rely on; cites rather than re-derives.
- **Relates to** `Projects/ABMFrameworks/` for the external comparison point (platform-coupled vs
  contract-coupled visualization); does not duplicate it.
