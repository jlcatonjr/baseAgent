# 06 — Analytics as a baseAgent Feature: Which Standard Interactive Applications to Provide

**Draft v2, 30 October 2026.** Written at Jim's request: treat analytics as a feature of baseAgent rather than of one
study, and identify, without looking at any specific data, which standard interactive applications baseAgent should
provide for analysing the results it generates. Plan: `tmp/by-week/2026-W44/analytics-as-feature.plan.md`. v2
answers an adversarial review, a conflict audit and a technical validation (see "Audit record" at the end).

**Exposure.** No results or data file was opened for this report. Formats were taken from the code that writes them
and from schema documents. The earlier analytics prototypes are reviewed as designs, not as results.

**Scope.** This extends the project's original scope (00 §2), which covered the trace contract and the live viewer,
to analytics in general. 00 and `STATUS.md` record the extension.

**Status of the sources.** Internal claims cite a file and line. External claims cite the project bibliography
(`references/bibliography.bib`). Entries copied from other projects keep their verification notes. New entries were
checked on 30 October against Crossref or by fetching the documentation page. Framework features are as documented
on that date; documentation pages are living documents.

## Summary

1. **Integrated frameworks ship the same single-run kit, and leave exploration to other tools.**
   - **The kit.** Every integrated framework with a graphical interface ships a live view, monitors, an agent
     inspector and parameter controls. Most also write batch output as a table.
   - **The exception.** Of those surveyed, GAMA alone builds in sensitivity analysis and calibration.
   - **Exploration tools.** Elsewhere, OpenMOLE, the EMA Workbench, SALib and BehaviorSearch do that work (§2).
2. **The methods literature asks for more than one run.** It asks for many runs, their spread rather than one
   trajectory, sensitivity analysis beyond one factor at a time, and uncertainty shown honestly (§3). The project's own
   ABM error catalogue names the same failures (E-OUT-03, E-OUT-04, E-OUT-08, E-OUT-11, E-PAR-01, E-PAR-02).
3. **baseAgent has good single-run tools and good study-specific tools, but nothing generic in between.**
   - The live viewer and the docs-site explorer each show one run.
   - The failure explorer, the battery dashboard and the three analytics prototypes analyse many runs, but each is
     tied to its own records.
   - No application opens a saved trace, compares seeds or reads a parameter sweep (§4).
4. **The main gap is data and declarations, not views** (§5).
   - **Data.**
     - `Model.collect` keeps model-level series in memory, with no export.
     - There is no framework-level run record or batch runner.
     - Endowments are never logged.
     - CDA traces fail the framework's own trace check.
   - **Declarations.** A model has no way to declare how it should be drawn, what it reports, or what its analysis
     produced.
5. **Recommendation** (§6–§9).
   - Seven foundation contracts, F1 to F7.
   - Nine standard applications at three levels: single run, many runs, results.
   - Four that only baseAgent can offer: cross-port conformance, authority, LLM-augmented runs and performance.
   - Calibration and scenario discovery are left to existing tools, which baseAgent should feed for plain models
     rather than reimplement.
   - Most of the applications grow out of something already built.

## 1. Question and method

The question is which interactive applications a user of baseAgent should get with the framework, for analysing the
output of any model, plain or LLM-augmented, in any port. "Standard" is read two ways: what established ABM frameworks
ship, and what the methods literature says analysts need.

Method:
- An inventory of every visualization or analytics application in the repository, and of every output format, from
  code, schemas, READMEs and tests.
- A survey of the frameworks' primary documentation and of the analysis and visualization literature.
- A synthesis: the analysis tasks, the applications that serve them, the data each needs, and what exists.

## 2. What established frameworks provide

Y means documented in the framework's own documentation or paper; "ext" means a companion tool; a dash means not found
in the documentation checked, which is not proof of absence.

| Framework | Live view, monitors, inspector, controls | Batch or sweep output | Sensitivity | Calibration | Replications | Replay or video |
|---|---|---|---|---|---|---|
| NetLogo | Y | Y, BehaviorSpace (Center for Connected Learning and Computer-Based Modeling, n.d.) | – | ext, BehaviorSearch (Stonedahl and Wilensky 2011) | Y, repetitions | – |
| Mesa | Y, SolaraViz; inspection only by tooltip | Y, `batch_run` (Mesa Developers, n.d.) | – | – | Y, iterations | – |
| MASON | Y, including inspectors (Luke et al. 2005) | – | – | – | – | Y, movies |
| Repast Simphony | Y, runtime displays (North et al. 2013) | Y, batch parameters | – | – | – | – |
| Repast4Py | no GUI; loggers only (Collier, Ozik and Tatara 2020) | – | – | – | – | – |
| Agents.jl | Y, `abmexploration` (Datseris, Vahdati and DuBois 2022) | Y, `paramscan` (JuliaDynamics, n.d.) | – | – | Y, `ensemblerun!` | Y, `abmvideo` |
| GAMA | Y, including an agent browser (Taillandier et al. 2019) | Y, factorial, LHS and others | Y, Sobol and Morris (GAMA Platform, n.d.) | Y, several search methods | Y, `stochanalyse` | – |
| OpenMOLE, EMA Workbench, SALib | none: exploration tools that run a model many times | Y | Y | Y (OpenMOLE) | Y | – |

Sources for the last row: Reuillon, Leclaire and Rey-Coyrehourcq (2013); Kwakkel (2017); Herman and Usher (2017).
"Replications" means repeated runs of one configuration. It is not the ensemble analysis surveyed by Wang et al.
(2019), which none of the frameworks documents as a view.

**Pattern.**
- **Built-in.** The integrated platforms with a graphical interface build in the single-run kit. Their batch tools
  usually stop at writing a table.
- **Handed off.** Sensitivity analysis, calibration and scenario discovery mostly go to separate exploration tools,
  which run the model as a black box from parameters to outputs.
- **Not documented anywhere.** No framework checked documents a replay of several runs side by side.

So a framework's analytics have two halves. One is a built-in single-run kit. The other is a clean, tabular
interface to the exploration tools. Dorin and Geard (2014) survey how ABM visualizations are used in practice.

## 3. What the analysis literature asks for

| Analysis task | Interactive form that serves it | Sources | Error catalogue |
|---|---|---|---|
| Watch and debug one run | live view with deliberate encodings; one agent's state on demand | Kornhauser, Wilensky and Rand 2009; Dorin and Geard 2014; Shneiderman 1996 | — |
| Enough replications; variation across runs | several seeds side by side; a plot of a statistic against the number of runs | Lee et al. 2015 | E-OUT-03, E-OUT-10 |
| Warm-up and measurement point | time series with the warm-up window and the measurement tick marked | Lee et al. 2015 | E-OUT-01, E-OUT-02 |
| Multimodal or path-dependent outcomes | per-run lines and distributions, not means alone | Lee et al. 2015; Correll and Gleicher 2014 | E-OUT-11 |
| Honest uncertainty | intervals labelled with their method; n beside every rate; hypothetical outcome plots as an option | Hullman, Resnick and Adar 2015; Kale et al. 2019 | E-OUT-04 |
| Sensitivity | one-factor-at-a-time response curves first, to show shape and tipping points; global indices (Sobol, Morris) for interactions | ten Broeke, van Voorn and Ligtenberg 2016; Saltelli et al. 2008 | E-PAR-01, E-PAR-02 |
| Parameter-space analysis | linked views of the input space and the output space | Sedlmair et al. 2014 | — |
| Calibration and pattern fitting | search progress; fitted output against target patterns | Thiele, Kurth and Grimm 2014; Grimm et al. 2005 | — |
| Scenario discovery | which input regions produce an outcome of interest (PRIM boxes) | Bryant and Lempert 2010; Kwakkel 2017 | — |
| Ensemble comparison | small multiples and summary bands across members | Wang et al. 2019 | — |
| Exploration in general | overview first, then zoom and filter, then details on demand; brushing and linking | Shneiderman 1996; Heer and Shneiderman 2012; Brehmer and Munzner 2013 | — |
| Documented analysis | every output linked to its parameters, seed and code version | Grimm et al. 2014; Grimm et al. 2020 | E-PAR-04 |
| LLM-augmented agents | the agent's information set; fallback decisions apart from LLM decisions; unusable replies apart from infrastructure failure; provider and time confounds | project catalogue; replay for debugging in Park et al. 2023 | E-LLM-02, -03, -04, -06, -07 |

The catalogue entries are in `Projects/ABMBestPracticesAudit/data/error-catalogue.json` (v1.1); each ID above was
checked to exist there.

## 4. What baseAgent already has

### 4.1 Applications

| Application | Level | Generic? | Reads | Tests | Where it falls short of a framework feature |
|---|---|---|---|---|---|
| Live viewer, `viz/index.html` | one run, tick by tick | five built-in models (`viz/stream_model.py`:185–186); rendering keyed to model names (`viz/index.html`:947, :1045, :1060) | runs models live (Endo.js under SES, wasm, native over `baseagent-stream/v1`); exports `baseagent-trace/v1` | Node data-path checks (`viz/check_*.mjs`), not run in CI; no browser test | can't open a trace file: the replay engine exists but no menu uses it (`docs_src/guides/visualizing.md`:72–74) |
| Docs-site explorer, `docs_src/explorer/` | one run | Endo.js models | live Endo.js runs | Playwright and axe (`tests/e2e/api_site_e2e.mjs`), run by the operator (`.github/workflows/docs.yml`:14–15) | Endo.js only; no CDA view (`docs_src/interactive-explorer.md`:69–73) |
| Failure explorer, `Projects/AgenticCapital/integration/failure-explorer-2026-10-11/` | call, cell, model | one study; model names hard-coded | allowlisted projections of battery and Experiment 1 records | Playwright, axe, scipy parity; mutation checks described in its README (`:61`) | study-specific extractors; its cross-model sums are flagged for removal (`analytics-presentation-2026-10-28/02-needs-and-inventory.md`:78) |
| Battery dashboard, `Projects/LLMWorkflowReliabilityABM/dashboard/` | model × substrate | one study | aggregated `runs.jsonl` | none | pools across substrates; weak ARIA (both per `02-needs-and-inventory.md`:82) |
| Per-run battery plots, `experiments/battery/make_dist_plot.py`, `make_ci_plot.py` | many runs in one battery run | battery only | `summary_by_cell.csv` | none | D3 from a CDN without an SRI hash (`make_dist_plot.py`:81; `make_ci_plot.py`:228) |
| Analytics prototypes 1 and 2, `Projects/AgenticCapital/integration/analytics-presentation-2026-10-28/prototypes/` (contrast panel, tiered view) | cell to model | Experiment 1 | synthetic `ANALYSIS.json` fixtures | Playwright, axe, mutation | study-specific; adoption awaits the scoring in that study's `04-recommendation.md` |
| Analytics prototype 3 (unusable replies), same folder | cell to model | battery and in-loop runs, not Experiment 1 (`04-recommendation.md`:33) | the failure explorer's battery cells | Playwright, axe, mutation, Beta parity | as prototypes 1 and 2 |

The house standard for an analytics page is already written down in `.claude/skills/d3-explorer/` and
`.claude/skills/ux-audit/references/ui-ux-research-reports.reference.md`:
- an index of data files with sha256 checks;
- allowlisted fields;
- every number from a file, never typed into the page;
- a table twin for every chart;
- Playwright over HTTP, axe in both themes, and mutation-checked tests.

The failure explorer and the three prototypes come closest to it, with the failure explorer's cross-model sums the
known exception. The live viewer, the battery dashboard and the per-run plots don't meet it yet.

### 4.2 Output formats

| Format | Writer | Granularity | Framework or study |
|---|---|---|---|
| `baseagent-trace/v1` | `baseagent/trace.py`; every port; the viewer's export | per run: frames per tick (cells, agent positions, scalars), series, events | framework |
| `baseagent-stream/v1` | each port's `--stream` mode; `viz/stream_model.py` | one NDJSON frame per tick, with compute time `dt_us` | framework; no schema file |
| `baseagent-check-report/v1` | `baseagent/checks/` | one result per check | framework |
| `Model.collect` series | `baseagent/model.py`:75–83 | model-level, per tick, in memory | framework; not exported |
| app-tier audit ledger | `serve/store.py`:81–84 | per host decision | framework; a log of the host's own decisions, not proof of what an agent did (`serve/telemetry.py`:6–8) |
| CDA event recorder | `baseagent/markets/cda/model.py` | per market event | market module |
| battery `calls.jsonl`, in-loop `runs.jsonl`, `summary_by_cell.csv` | `experiments/battery/` | per call, per run, per cell | study |
| Experiment 1 journals, call logs, `ANALYSIS.json` | `baseagent/production/`, `experiments/harness/` | per call, per analysis | study |

## 5. The gap is data and declarations before views

An application for many runs needs a record of each run: its parameters, seed, code version, port, status and
outputs. baseAgent doesn't have one at the framework level:

- **No exportable data collection.**
  - `Model.collect(name, fn)` records one model-level value per tick in memory, and `Model.data(name)` returns it
    (`baseagent/model.py`:75–83).
  - There is no agent-level reporter, no table export and no link to the trace.
  - The reporter function receives the whole model. That is fine for a model-level value the modeller writes, but an
    agent-level reporter built the same way would read every agent's private state with ambient authority.
  - Compare Mesa's DataCollector or Agents.jl's `adata`/`mdata` (JuliaDynamics, n.d.).
- **No run record and no batch runner.**
  - Every multi-run tool in the repository belongs to a study: `run_battery.py`, `run_inloop.py`,
    `launch_wave.mjs`, `dga_experiments.py`, `harness/runner.py` and `baseagent/production/llm_runner.py`.
  - So does each tool's output. The last of these sits in the framework package but runs Experiment 1's cells.
- **No record of authority.**
  - `Model.endow` grants capabilities (`baseagent/model.py`:60), but nothing logs a grant, an attenuation or a
    revocation.
  - The audit ledger records only what passes through the app-tier host (`serve/telemetry.py`:6–8).
- **The trace format is too thin for agent-level analysis.**
  - `baseagent-trace/v1` carries agent positions (`baseagent/schemas/trace.schema.json`:69–77).
  - Per-agent detail exists only through the categorical cell extension that Schelling uses (`viz/trace-schema.md`:52–57).
- **Two format defects.**
  - **CDA traces fail the trace check.**
    - `CDATrace` adds a top-level `metadata` key (`baseagent/markets/cda/model.py`:85–95). Its docstring says the
      viewer ignores unknown keys, but the schema sets `additionalProperties: false` (`trace.schema.json`:8).
    - A minimal `CDATrace` written to a file on 30 October fails `python -m baseagent.checks.trace` with verdict
      HALT: one high-severity finding, "unknown property 'metadata'" at `/metadata`.
    - The CDA model writes its traces through this class (`baseagent/markets/cda/model.py`:450).
    - The CDA test checks the `schema` string and the `metadata` contents but never validates the trace against the
      schema (`tests/test_cda_model.py`:133–142).
  - **The stream format has no schema file** and no `schema` field.
- **No declarations.** A model can't say how it should be drawn, what its reporters mean, or what its analysis
  produced. So each application ends up naming models and studies in its code, as the live viewer and the failure
  explorer do.

Building generic views for many runs on today's outputs would mean writing one adapter per study, which is what has
happened so far.

## 6. Recommended catalogue

### 6.1 Foundation: seven contracts

| ID | Contract | What it adds | Why |
|---|---|---|---|
| F1 | **Data collection with export** | model-level and agent-level reporters, sampled at a declared schedule point, written as a tidy table. An agent-level reporter reads only a read-only facet the agent or model declares, never the agent itself; the explorer's fixed list of read-only accessors is the precedent (`docs_src/interactive-explorer.md`:35–37) | the input to every many-run view; answers E-OUT-01 by recording when a value was measured; keeps POLA |
| F2 | **Run record**, e.g. `baseagent-run/v1` | one record per run: model, port, code identity, parameters, seed, host, status (completed, failed, censored), final outputs, links to the trace and the F1 table | E-PAR-04 and E-OUT-08: every output carries what produced it, and failed runs are present, not missing |
| F3 | **Batch and sweep runner** | runs a design (replications, factorial, Latin hypercube, or a design file from SALib or the EMA Workbench) and writes a manifest of F2 records | the many-run views read the manifest; the exploration tools can drive baseAgent as a black box |
| F4 | **Format repairs** | resolve the CDA `metadata` conflict (allow it in the schema or move it); a schema file for `baseagent-stream/v1` | so every trace a model writes passes its own check |
| F5 | **Authority log** | an event for each endowment, attenuation and revocation, written by `Model` | the only source for "what each agent was granted" (B2) |
| F6 | **Declarations** | a model's portrayal (how to draw it), its reporters' names, units and levels, and a versioned trace extension for agent attributes (`trace/v1.1` or `v2`, checked by the conformance suite) | lets applications stay generic (§7.6) |
| F7 | **Augmented call record** | one record per LLM call: agent, cell, request size, latency, tokens, cost, and outcome kind (usable, unusable reply, fallback decision, infrastructure failure) | B3 and the augmented half of M4; today these records are study-level |

- **What plain agents pay.** F1 to F3 and F6 are ordinary framework code. Plain agents pay for them only in the data
  they choose to record. F7 applies only where an agent holds the LLM capability.
- **Where they start.** All seven should start in the Python reference. They reach the ports through the
  conformance suite, as other core features have.
- **F3 holds authority itself.**
  - It spawns processes and writes files, so it gets a scoped grant: writes confined to its output directory, and
    processes only for the ports a design names.
  - It refuses a design with augmented agents unless the user sets an explicit spending budget.

### 6.2 Standard applications

**Single run**

| ID | Application | Serves | Needs | Grows from |
|---|---|---|---|---|
| S1 | **Live run view**: spatial or network view, monitors, play/step, parameter controls | watching and debugging | F6 portrayal | the live viewer and the docs explorer |
| S2 | **Agent inspector and table**: one agent's state on click; all agents as a filterable table | details on demand; large populations | F1 facets, F6 | the docs explorer's inspector |
| S3 | **Trace replay**: open any saved trace, scrub its timeline, show events; then, once F2 says which traces share a configuration, open several seeds as a strip so that one run doesn't read as the result | E-OUT-03; post-hoc debugging | F4; F2 for the strip | the viewer's unused replay engine |

**Many runs** (all read F2 manifests)

| ID | Application | Serves | Needs | Grows from |
|---|---|---|---|---|
| M1 | **Replication and ensemble explorer**: per-seed trajectories, quantile bands, distributions of final outputs, a statistic against the number of runs, a marked warm-up window | E-OUT-02, -03, -10, -11 | F1–F3 | the battery's per-run plots (forest and distribution) |
| M2 | **Parameter-sweep explorer**: linked input and output views (scatter matrix or parallel coordinates; faceted response curves; heatmaps over two parameters) | parameter-space analysis | F1–F3 | nothing; new |
| M3 | **Sensitivity view**: one-factor-at-a-time response curves with run spread; Sobol or Morris indices with their intervals, computed by SALib and displayed | E-PAR-01, E-PAR-02 | F3 | nothing; new |
| M4 | **Run accounting**: completed, failed and censored runs, and why; for augmented agents, fallback decisions and unusable replies kept apart from infrastructure failure | E-OUT-08, E-VER-05, E-LLM-03, E-LLM-07 | F2; F7 for augmented runs | the failure explorer and prototype 3 |

**Results**

| ID | Application | Serves | Needs | Grows from |
|---|---|---|---|---|
| R1 | **Comparison panel**: estimates of declared comparisons with their intervals, the interval method named, n shown, drawn against a margin where one is declared, primary and secondary results in separate bands where declared, nothing pooled that the analysis doesn't pool | honest uncertainty; claim scope | an analysis-output file (below) | the designs of prototypes 1 and 2, if their study adopts them |

R1 must not become a verdict machine.
- **It displays, and never computes.**
  - It reads an analysis-output file that a separate analysis tool wrote, and draws it.
  - That file carries its own method, n, sha256, and its declaration date set against the data date, so a comparison
    declared after the data shows as such.
  - R1 prints the file's own labels and never computes an interval or a verdict.
- **The schema must allow simpler analyses.** It has to accept an analysis with no margin, no primary band and no
  pre-registration. Otherwise Experiment 1's frame becomes everyone's.

### 6.3 Applications only baseAgent can offer

| ID | Application | What it shows | Needs | Grows from |
|---|---|---|---|---|
| B1 | **Cross-port conformance view** | the same model across the ports (the Python reference, C, C++, Rust, Julia, Endo.js and the wasm components). For models with a seed-level identity claim (today, CDA v15), the same seed's trajectories and the first point of divergence; for the others, distributions over seeds, since ports need not match bit for bit (`viz/trace-schema.md`:65–67) | F1 and F2 in every port | the static 50-seed equivalence report (`viz/docs/axis-a-equivalence-50seed.md`) and the conformance suite |
| B2 | **Authority view**, in two labelled parts | **granted authority**: what each agent was endowed with, attenuated or had revoked, over time (from F5); **host-observed crossings**: each crossing of the mediated boundary that the host saw (from the audit ledger), labelled a lower bound | F5; the ledger | the docs explorer's Endowments view |
| B3 | **LLM-augmented run analytics**, engaged only where an agent holds the LLM capability | decision-trace replay (what the agent saw, what it chose, what was parsed); calls, latency, tokens and cost; outcome kinds; provider and time on one timeline | F7 | the failure explorer, the battery dashboard and prototype 3 |
| B4 | **Performance view** | compute time per tick (`dt_us`) by port, compared only between runs on the same recorded host; for augmented agents, network latency shown apart from compute | F2 (host) | the viewer's live ticks-per-second readout |

- **B2** makes the framework's central claim inspectable, within limits.
  - An agent that bypasses the host in-process leaves no trace in the ledger (`serve/telemetry.py`:6–8).
  - So the crossings part never draws an absent crossing as "did not happen".
- **B3** follows the framework's own rule of paying only where the capability is held. A model with no augmented
  agents never loads it.
  - Park et al. (2023) provide replay for debugging generative agents.
  - No source checked documents a call, cost and latency dashboard for LLM-agent simulations. B3's dashboard part
    therefore rests on this project's own records and error catalogue.

### 6.4 Leave to existing tools, and feed them (plain models)

- **Calibration** (OpenMOLE; BehaviorSearch-style search; Stonedahl and Wilensky 2011; Thiele, Kurth and Grimm 2014)
  and **scenario discovery** (PRIM in the EMA Workbench; Bryant and Lempert 2010; Kwakkel 2017; Kwakkel and EMA
  Workbench contributors, n.d.) are mature in tools built for them.
- baseAgent should provide F2 and F3 in a form those tools read, plus a worked example, and not rebuild their methods.
- **This holds for plain models.** For augmented models, provider drift and confounds with time (E-LLM-04) make
  black-box calibration ill-posed, and every evaluation spends money. The export examples are therefore for plain
  models only.
- A pattern-fit overlay (fitted output against target patterns; Grimm et al. 2005) could later sit inside M1.

## 7. Requirements every application meets

1. **Honesty.**
   - n beside every rate.
   - The interval method named.
   - Failed and censored runs shown.
   - No pooling the analysis doesn't declare.
   - Each view names the level it shows: run, cell, model or across models.
2. **Provenance.** Every view links back to the F2 record: parameters, seed, code identity, port and host.
3. **Least authority for the applications themselves.**
   - An application reads only the files in its index, and only their allowlisted fields. The failure explorer's
     allowlists and the prototypes' closed vocabularies are the precedent.
   - The model never touches the page. The trusted host renders, as in the live viewer (`viz/README.md`:15–17).
   - **Analytics are served by a static, read-only server that can't spawn processes.** The viewer's loopback
     backend spawns unsandboxed processes with arguments from the browser, validated to numbers and enums
     (`viz/README.md`:30, :45–47). It stays a
     local development tool for S1's native columns only.
4. **Pinned dependencies.**
   - Libraries are vendored, as in `viz/vendor/`, for pages that must work offline.
   - Otherwise they load from a CDN with an SRI hash, as in the failure explorer.
   - The battery's two per-run plot scripts need this fixed.
5. **Accessible and tested.**
   - WCAG 2.2 AA.
   - A table twin and CSV export for every chart.
   - Playwright over HTTP, axe in both themes, and mutation-checked tests.
   - These run in CI, plus the `@orchestrator`'s Playwright run on the exact file before anything is published
     (`.claude/CLAUDE.md`, Project-Specific Rules).
6. **Generic by declaration.**
   - A model declares its portrayal, its reporters and its analysis output (F6).
   - No application names a model or a study in its code.
7. **Publication gates.**
   - A `@ux-designer` audit and `@security` clearance come before every publication.
   - Pages showing Experiment 1 material stay with Jim, Kevin and John until Kevin's paper is out, as the study's
     own recommendation requires (`analytics-presentation-2026-10-28/04-recommendation.md`:64–65).
   - Which Experiment 1 data any page may read is governed by the integration plan's decisions
     (`Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/data/decisions.json`) and John's and
     Kevin's release.

## 8. Reuse map

| Existing application | Becomes | Main change |
|---|---|---|
| Live viewer | S1, S3, B4 | portrayal from F6; turn on trace replay; browser tests in CI |
| Docs explorer | S1, S2, B2 | keep as the documentation-site front end; add the CDA view |
| Failure explorer | M4, B3 | extractors reading F2 and F7 instead of study files; drop the cross-model sums |
| Battery per-run plots | M1 | read F2 manifests; SRI; tests |
| Battery dashboard | B3 (part) | retire once B3 covers it |
| Prototypes 1 and 2 | R1's design, if adopted | the Experiment 1 study decides first, from its scores (`04-recommendation.md`, decision record) |
| Prototype 3 | M4's design | as the failure explorer |
| 50-seed equivalence report | B1 | interactive, reading F2 records from each port |

## 9. Suggested build order

1. **F4 format repairs**, starting with the CDA schema conflict, which is a defect now.
2. **F1, F2 and F6** in the Python reference, with conformance tests.
3. **S3 single-trace replay**, which needs only F4 and existing traces.
4. **F3 batch runner** (with its scoped grant and budget rule). Then **S3's several-seed strip**, **M1** and **M4**,
   which turn the existing study-specific tools into framework ones.
5. **CI for the analytics tests**: the viewer's Node checks and every application's Playwright suite.
6. **R1**, once the analysis-output schema is agreed (§10).
7. **M2 and M3**, with SALib as the computation for M3.
8. **F7, then B3.** These can move up to step 4 if the next LLM battery needs them.
9. **F5, then B2.**
10. **B1**, once F1 and F2 reach every port through conformance, and **B4**.
11. **Export examples** for OpenMOLE and the EMA Workbench, for plain models.

## 10. Questions for Jim

1. **Where they live.**
   - Recommended: one analytics package, served statically, with the docs explorer kept as the documentation-site
     front end.
   - This departs from the Experiment 1 study's provisional placement, which puts its prototypes in
     `docs_src/explorer/` and beside the failure explorer (`04-recommendation.md`:53–58). That placement was for one
     study's pages, and it is still open until that study's scores are in.
2. **Scope of version 1.** The foundation plus S3, M1, M4 and R1 is a coherent first release. M2, M3 and B1 to B4
   would follow.
3. **Language.**
   - The applications: D3 in the browser, reading files, as now. Or also a Python-side interface, as Mesa and
     Agents.jl offer. Recommended: browser only for now.
   - The data: whether F1 and F2 must be language-neutral from the start, or the Python reference first. Recommended:
     specify them language-neutrally, as `baseagent-trace/v1` was, and implement in Python first.
4. **Who owns the analysis-output schema** that R1 reads: you, or you with Kevin and John, since Experiment 1 would be
   its first user.
5. **Experiment 1.**
   - Nothing here changes Experiment 1's code, its registered design or the `dev/agenticcapital-alignment` branch.
     Those stay frozen under the branch rule.
   - Whether Experiment 1's pages later move onto R1 and M4 is that study's decision, after its scores.

## 11. Limits

- **Documentation only.** The framework survey rests on documentation checked on one date, and a dash means "not
  found in the documentation checked".
- **The CDA defect was confirmed on a minimal trace**, not on a trace from a full CDA run.
- **One source not found.** A source on visual analytics for ABM that was looked for (Kelly et al.) was not found and
  is not used.
- **No support for B3's dashboard part.** No external source documents a call, cost and latency dashboard for
  LLM-agent simulations, so that part rests on the project's own needs.
- **No data read.** Nothing here was tested against data, by design.

## 12. Build status (2026-10-30)

Jim approved the recommendations in §10 on 30 October ("Proceed with development according to your recommendation").
Version 1 is built on branch `feat/analytics-v1`: one static package (`analytics/`), browser applications, formats
specified as JSON Schemas and implemented in Python first. Plan: `tmp/by-week/2026-W44/analytics-v1-build.plan.md`
in the main checkout (`tmp/` is not tracked).

| Item | Built | Where |
|---|---|---|
| F1 | yes; agent-level reporters read frozen scalar facets only | `baseagent/analytics/declare.py`, `collect.py` |
| F2 | yes | `baseagent/analytics/record.py`; `run.schema.json` |
| F3 | yes, in process, Python models only | `baseagent/analytics/batch.py`, `outdir.py`; `manifest.schema.json` |
| F4 | yes; the CDA fix is in the schema, the CDA model is unchanged | `trace.schema.json`; `stream.schema.json`; `baseagent/checks/stream.py` |
| F6 | partly: reporters, units, warm-up, stop condition and trace hooks; no versioned trace extension yet | `declare.py` |
| S3, M1, M4, R1 | yes (R1's page is named Analysis file on screen since the navigation revision of 2026-10-30) | `analytics/replay/`, `ensemble/`, `accounting/`, `compare/` |
| Tests | Python suite (`tests/test_analytics_*.py` with the API and CDA tests: 400 pass, 1 skipped); `check_data.mjs` in CI (640 checks); Playwright with axe (1,833 checks) and its mutation check (60 breakages, all caught) run locally (counts of 2026-10-30, after the navigation revision) | `tests/test_analytics_*.py`, `analytics/tests/` |
| Results tracking (added 2026-10-30, after §10) | yes: a registry of results folders, named experiments (`baseagent-experiment/v1`), discovery of batch folders, a read-only loopback server, and pages for one run, one family and Compare families (several families across experiments) | `baseagent/analytics/results.py`; `analytics/results/`, `run/`, `families/` |
| F7 | partly: imported runs carry the study's own LLM call accounting and Run accounting shows it (analytics v2, P4); nothing meters calls a batch makes, so F3 still refuses augmented models | `baseagent/analytics/adapters/exp1_t51.py`; `analytics/accounting/` |
| B1 | partly: a view of the committed port-conformance evidence (analytics v2, P9); no port runs through the batch runner | `baseagent/analytics/adapters/conformance.py`; `analytics/conformance/` |
| F5, M2, M3, B2–B4 | no (§9 steps 7–11). The families page covers part of M2 (two or more settings side by side), descriptively | — |

**Analytics v2 (2026-10-30).** A review of how Experiment 1's data is structured (keys only, no values) found the
pages could not open a real study. Ten plans followed, coordinated by a metaplan
(`tmp/by-week/2026-W44/analytics-v2/METAPLAN.md`, revision 2 after @adversarial and @conflict-auditor). Wave 0 set
shared contracts; six lanes built in parallel.

| Plan | Built |
|---|---|
| P1 | Experiment 1 importer |
| P2 | signed release records and the release banner |
| P3 | analysis v2 (DRAFT) and its adapter |
| P4 | LLM call accounting |
| P5 | phases and exclusions |
| P6 | market view |
| P8 | measure dictionary |
| P7 | provenance and the Versions page |
| P9 | the Conformance page (this report's B1, from committed evidence) |
| P10 | deterministic fixtures; the browser tests stay local, and their CI job awaits @security |

Nothing was imported from real data. That waits for a release record written and signed by the operator.

Departures from this report:

- **F3 refuses every augmented model, budget or not.** §6.1 asks for a refusal unless a budget is set, but nothing can
  enforce a budget until F7 records what calls spend. The refusal reads the model's own declaration.
- **F3 starts no process.** §6.1 allows processes for the ports a design names; v1 runs Python models in process
  only, so B1 waits for a port-running mode.
- **`OutputDir` confines the runner, not the model.** A plain model runs in the same process with ordinary Python
  authority (@security, 2026-10-30).
- **S3 is a new page, not the viewer's replay engine.** §6.2, §8 and §9 planned to switch on the viewer's unused
  replay engine; S3 was built instead as `analytics/replay/`, beside the other applications, so it shares their loader
  and checks. The viewer's engine stays unused.
- **Applications read what the reader opens, not an index.** §7.3 says an application reads only the files in its
  index. The pages read files the reader opens, or a same-origin relative `?manifest=`, `?trace=`, `?analysis=`, `?summary=` or `?f=` link
  and the files that manifest lists in its own folder, each checked against its sha256; only the fixtures have an
  index. A Content-Security-Policy keeps every page to its own origin (@security, 2026-10-30).
- **A local server for results, beside the static one.** §7.3 calls for a static, read-only server. Browsing many
  registered folders needs one that can read them, so `results serve` is read-only, loopback-only, Host-checked and
  confined to an experiment's own `.json`, `.csv` and `.jsonl.gz` files in registered roots (@security, 2026-10-30);
  an imported Experiment 1 experiment is withheld, files and summary alike, unless its release verifies, re-checked
  per request (a synthetic import names no release, so it is withheld too). The other pages still run from any
  static server, except Versions and Compare families opened from the families chosen on Results, which need it.
- **Experiment 1's data is kept out by path.** `roots add` and `record` refuse, and discovery skips, any folder inside
  an `AgenticCapital/experiment1` folder (@adversarial, 2026-10-30). The guard is by name; the exposure rule still binds
  copies elsewhere.
- **Comparing families is descriptive.** The families page shows Welch differences from a reference family, 95% each,
  with no correction for several comparisons and no verdict; it is not R1, which only draws an analysis file.
- **Reviews changed the statistics.** Means use a Student-t interval and completed runs only; quantile bands stop
  where runs start to stop; a design that repeats a configuration is refused (@adversarial and @ux-designer,
  2026-10-30).
- **R1's format is a draft** (`analysis.schema.json`), pending §10 question 4. Its example file is synthetic.
- **The CI step for the analytics tests is partial.** The Playwright suite needs browsers and npm packages that CI does
  not install, which is a separate @security decision (§9 step 5).

## Audit record

- **@adversarial** (CONDITIONAL; findings 1–4 to resolve before adoption). All ten findings were taken:
  1. B2 split into two parts, with F5 added.
  2. F1 reads facets only.
  3. F5 to F7 added.
  4. R1 displays only.
  5. F3 is scoped and budgeted, and §6.4 is limited to plain models.
  6. §2 claims narrowed and AnyLogic dropped.
  7. Build order fixed.
  8. Agent attributes moved to F6 as a versioned change.
  9. B4 compares on the same host only.
  10. Questions for Jim added.
- **@conflict-auditor** (17 conflicts; 1 HIGH). All 17 were resolved here or in 00, `STATUS.md` and the bibliography
  header, except number 17. That one, `docs_src/interactive-explorer.md`:75–76 pointing readers to the viz app "for
  recording and replaying traces", is a docs fix outside this report; it was resolved on `feat/analytics-v1` (§12),
  where both pages now send readers to `analytics/replay/`. The log is at
  `tmp/by-week/2026-W44/conflict-log-2026-10-30-analytics.csv`.
- **@conflict-auditor re-check of v2.** It found 16 of the 17 resolved, with number 6 (older provenance text in
  `STATUS.md` and the bibliography header) still open, and three new items:
  - this audit record overstating the fixes;
  - the `@ux-designer` publication gate missing;
  - no research question for 06 in 00.

  All four were then fixed. 00 now carries RQ5.
- **@technical-validator** (24 claims: 13 confirmed, 1 wrong, 10 imprecise). Every one was corrected. The "seven
  ports" claim was replaced by the list of ports. The wrong line range for `CDATrace` and the description of the CDA
  test were both fixed.

## References

> Each entry is on a single line and ends with its source link (URL or DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Brehmer, Matthew, and Tamara Munzner. 2013. "A Multi-Level Typology of Abstract Visualization Tasks." *IEEE Transactions on Visualization and Computer Graphics* 19 (12): 2376–85. https://doi.org/10.1109/TVCG.2013.124.

Bryant, Benjamin P., and Robert J. Lempert. 2010. "Thinking Inside the Box: A Participatory, Computer-Assisted Approach to Scenario Discovery." *Technological Forecasting and Social Change* 77 (1): 34–49. https://doi.org/10.1016/j.techfore.2009.08.002.

Center for Connected Learning and Computer-Based Modeling. n.d. "BehaviorSpace Guide." NetLogo User Manual. Accessed October 30, 2026. https://docs.netlogo.org/behaviorspace.html.

Collier, Nicholson T., Jonathan Ozik, and Eric R. Tatara. 2020. "Experiences in Developing a Distributed Agent-Based Modeling Toolkit with Python." In *2020 IEEE/ACM 9th Workshop on Python for High-Performance and Scientific Computing (PyHPC)*, 1–12. https://doi.org/10.1109/PyHPC51966.2020.00006.

Correll, Michael, and Michael Gleicher. 2014. "Error Bars Considered Harmful: Exploring Alternate Encodings for Mean and Error." *IEEE Transactions on Visualization and Computer Graphics* 20 (12): 2142–51. https://doi.org/10.1109/TVCG.2014.2346298.

Datseris, George, Ali R. Vahdati, and Timothy C. DuBois. 2022. "Agents.jl: A Performant and Feature-Full Agent-Based Modeling Software of Minimal Code Complexity." *SIMULATION* 100 (10): 1019–31. https://doi.org/10.1177/00375497211068820.

Dorin, Alan, and Nicholas Geard. 2014. "The Practice of Agent-Based Model Visualization." *Artificial Life* 20 (2): 271–89. https://doi.org/10.1162/artl_a_00129.

GAMA Platform. n.d. "Exploration Methods." GAMA Platform wiki. Accessed October 30, 2026. https://gama-platform.org/wiki/ExplorationMethods.

Grimm, Volker, Eloy Revilla, Uta Berger, Florian Jeltsch, Wolf M. Mooij, Steven F. Railsback, Hans-Hermann Thulke, Jacob Weiner, Thorsten Wiegand, and Donald L. DeAngelis. 2005. "Pattern-Oriented Modeling of Agent-Based Complex Systems: Lessons from Ecology." *Science* 310 (5750): 987–91. https://doi.org/10.1126/science.1116681.

Grimm, Volker, Jacqueline Augusiak, Andreas Focks, Béatrice M. Frank, Faten Gabsi, Alice S. A. Johnston, et al. 2014. "Towards Better Modelling and Decision Support: Documenting Model Development, Testing, and Analysis Using TRACE." *Ecological Modelling* 280: 129–39. https://doi.org/10.1016/j.ecolmodel.2014.01.018.

Grimm, Volker, Steven F. Railsback, Christian E. Vincenot, Uta Berger, Cara Gallagher, Donald L. DeAngelis, Bruce Edmonds, et al. 2020. "The ODD Protocol for Describing Agent-Based and Other Simulation Models: A Second Update to Improve Clarity, Replication, and Structural Realism." *Journal of Artificial Societies and Social Simulation* 23 (2): 7. https://doi.org/10.18564/jasss.4259.

Heer, Jeffrey, and Ben Shneiderman. 2012. "Interactive Dynamics for Visual Analysis." *Communications of the ACM* 55 (4): 45–54. https://doi.org/10.1145/2133806.2133821.

Herman, Jon, and Will Usher. 2017. "SALib: An Open-Source Python Library for Sensitivity Analysis." *Journal of Open Source Software* 2 (9): 97. https://doi.org/10.21105/joss.00097.

Hullman, Jessica, Paul Resnick, and Eytan Adar. 2015. "Hypothetical Outcome Plots Outperform Error Bars and Violin Plots for Inferences about Reliability of Variable Ordering." *PLOS ONE* 10 (11): e0142444. https://doi.org/10.1371/journal.pone.0142444.

JuliaDynamics. n.d. "Agents.jl API: run!, ensemblerun!, paramscan." Agents.jl documentation (stable). Accessed October 30, 2026. https://juliadynamics.github.io/Agents.jl/stable/api/.

Kale, Alex, Francis Nguyen, Matthew Kay, and Jessica Hullman. 2019. "Hypothetical Outcome Plots Help Untrained Observers Judge Trends in Ambiguous Data." *IEEE Transactions on Visualization and Computer Graphics* 25 (1): 892–902. https://doi.org/10.1109/TVCG.2018.2864909.

Kornhauser, Douglas, Uri Wilensky, and William Rand. 2009. "Design Guidelines for Agent Based Model Visualization." *Journal of Artificial Societies and Social Simulation* 12 (2): 1. https://www.jasss.org/12/2/1.html.

Kwakkel, Jan H. 2017. "The Exploratory Modeling Workbench: An Open Source Toolkit for Exploratory Modeling, Scenario Discovery, and (Multi-Objective) Robust Decision Making." *Environmental Modelling & Software* 96: 239–50. https://doi.org/10.1016/j.envsoft.2017.06.054.

Kwakkel, Jan H., and EMA Workbench contributors. n.d. "Exploratory Modelling Workbench Documentation." Accessed October 30, 2026. https://emaworkbench.readthedocs.io/en/latest/.

Lee, Ju-Sung, Tatiana Filatova, Arika Ligmann-Zielinska, Behrooz Hassani-Mahmooei, Forrest Stonedahl, Iris Lorscheid, Alexey Voinov, J. Gary Polhill, Zhanli Sun, and Dawn C. Parker. 2015. "The Complexities of Agent-Based Modeling Output Analysis." *Journal of Artificial Societies and Social Simulation* 18 (4): 4. https://doi.org/10.18564/jasss.2897.

Luke, Sean, Claudio Cioffi-Revilla, Liviu Panait, Keith Sullivan, and Gabriel Balan. 2005. "MASON: A Multiagent Simulation Environment." *SIMULATION* 81 (7): 517–27. https://doi.org/10.1177/0037549705058073.

Mesa Developers. n.d. "Visualization (SolaraViz) and Batch Runner API Reference." Mesa documentation. Accessed October 30, 2026. https://mesa.readthedocs.io/latest/apis/visualization.html (batch runner: https://mesa.readthedocs.io/stable/apis/batchrunner.html).

North, Michael J., Nicholson T. Collier, Jonathan Ozik, Eric R. Tatara, Charles M. Macal, Mark Bragen, and Pam Sydelko. 2013. "Complex Adaptive Systems Modeling with Repast Simphony." *Complex Adaptive Systems Modeling* 1 (3). https://doi.org/10.1186/2194-3206-1-3.

Park, Joon Sung, Joseph C. O'Brien, Carrie J. Cai, Meredith Ringel Morris, Percy Liang, and Michael S. Bernstein. 2023. "Generative Agents: Interactive Simulacra of Human Behavior." arXiv:2304.03442. https://arxiv.org/abs/2304.03442.

Reuillon, Romain, Mathieu Leclaire, and Sébastien Rey-Coyrehourcq. 2013. "OpenMOLE, a Workflow Engine Specifically Tailored for the Distributed Exploration of Simulation Models." *Future Generation Computer Systems* 29 (8): 1981–90. https://doi.org/10.1016/j.future.2013.05.003.

Saltelli, Andrea, Marco Ratto, Terry Andres, Francesca Campolongo, Jessica Cariboni, Debora Gatelli, Michaela Saisana, and Stefano Tarantola. 2008. *Global Sensitivity Analysis: The Primer*. Chichester: Wiley. https://doi.org/10.1002/9780470725184.

Sedlmair, Michael, Christoph Heinzl, Stefan Bruckner, Harald Piringer, and Torsten Möller. 2014. "Visual Parameter Space Analysis: A Conceptual Framework." *IEEE Transactions on Visualization and Computer Graphics* 20 (12): 2161–70. https://doi.org/10.1109/TVCG.2014.2346321.

Shneiderman, Ben. 1996. "The Eyes Have It: A Task by Data Type Taxonomy for Information Visualizations." In *Proceedings 1996 IEEE Symposium on Visual Languages*, 336–43. IEEE. https://doi.org/10.1109/VL.1996.545307.

Stonedahl, Forrest, and Uri Wilensky. 2011. "Finding Forms of Flocking: Evolutionary Search in ABM Parameter-Spaces." In *Multi-Agent-Based Simulation XI*, 61–75. Lecture Notes in Computer Science. Berlin, Heidelberg: Springer. https://doi.org/10.1007/978-3-642-18345-4_5.

Taillandier, Patrick, Benoit Gaudou, Arnaud Grignard, Quang-Nghi Huynh, Nicolas Marilleau, Philippe Caillou, Damien Philippon, and Alexis Drogoul. 2019. "Building, Composing and Experimenting Complex Spatial Models with the GAMA Platform." *GeoInformatica* 23 (2): 299–322. https://doi.org/10.1007/s10707-018-00339-6.

ten Broeke, Guus, George van Voorn, and Arend Ligtenberg. 2016. "Which Sensitivity Analysis Method Should I Use for My Agent-Based Model?" *Journal of Artificial Societies and Social Simulation* 19 (1): 5. https://doi.org/10.18564/jasss.2857.

Thiele, Jan C., Winfried Kurth, and Volker Grimm. 2014. "Facilitating Parameter Estimation and Sensitivity Analysis of Agent-Based Models: A Cookbook Using NetLogo and R." *Journal of Artificial Societies and Social Simulation* 17 (3): 11. https://www.jasss.org/17/3/11.html.

Wang, Junpeng, Subhashis Hazarika, Cheng Li, and Han-Wei Shen. 2019. "Visualization and Visual Analysis of Ensemble Data: A Survey." *IEEE Transactions on Visualization and Computer Graphics* 25 (9): 2853–72. https://doi.org/10.1109/TVCG.2018.2853721.
