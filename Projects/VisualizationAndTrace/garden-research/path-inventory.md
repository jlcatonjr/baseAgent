# Analytics apps: every feature and every path (v2, 31 October 2026)

**Purpose.** The full enumeration that the path investigation (`path-investigation.md`) walks. It was built from the
code (`analytics/`) and from an automated inventory of 102 page states on the review server: controls, cues, errors
and screenshots, on synthetic fixtures only. Features are F-codes; paths are P-codes. v2 adds the 16 features and
18 paths that `@ux-designer`'s completeness review found missing (F29–F44, P24–P41).

## Features

### Everywhere
- **F1 Site nav.**
  - Overview.
  - Browse: Results; Compare families (n), whose count follows the saved comparison; Versions.
  - Open a file: Analysis file; Conformance; Trace replay.
- **F2 Page furniture.** Theme toggle, "Skip to content" link, and page titles naming the data.
- **F3 Context bar,** on every view of an experiment:
  - breadcrumb: Results › folder › experiment › family › run;
  - "This experiment" tabs: Summary, One family, One run, Run accounting, Replay seeds, and Compare its families when
    there are two or more families;
  - the Data line;
  - "On this page" on long pages.
- **F4 Data panel,** on every page that opens data:
  - empty state with three routes: Results, "Open from your disk", "try the example";
  - file choosers: a batch folder, or a file;
  - "Open other data", folded once data is open.
- **F5 Charts.**
  - Tooltips on hover and on keyboard focus of each mark.
  - A table twin per chart ("Table: …") with "Download CSV".
  - Status badges: completed, censored, failed, excluded.

### Hub (`analytics/`)
- **F6** Results-server status line.
- **F7** Three routes:
  - "Open Results";
  - examples: One run; One market run; One family; Compare three families; Run accounting · Replay seeds; An analysis
    file · version 2; Conformance of the language ports;
  - "Open files from your disk": links to the file pages.
- **F8** Glossary of six words, and "Set up the results server" (folded).

### Results (`results/`)
- **F9 List.**
  - "Results folder" chooser, remembered in this browser.
  - "Filter experiments".
  - Experiments table: name link, state, and run counts.
  - A notice when the remembered folder differs from the server's default.
  - "Folder path, and adding or removing folders" (folded).
- **F10 Experiment.**
  - Heading and summary: question, tags, notes, code identity, release banner.
  - "All experiments in <folder>".
  - Families table: name link to One family; "Replay seeds of X"; a "compare" checkbox.
  - Comparison tray: the chosen families, "remove", "Compare these N families", and clear.
  - Runs table, with a "Family (setting)" filter, run links, and a cap of 200.
- **F11 Special experiments:** incomplete (no manifest), unreadable, and withheld (an Experiment 1 import with no
  verified release).

### One family (`ensemble/`)
- **F12 Controls:** "Family (setting)", Reporter, Band, "Statistic per run", "Warm-up ends at", and Phase (only when
  runs span phases).
- **F13 Charts:** trajectories by seed with median and band; one value per run; mean against the number of runs.

### One run (`run/`)
- **F14 Choosing:** a "Family (setting)" filter and a Run chooser.
- **F15 The run:** its record; links to "its family" and "replay its trace" (when a trace was saved); every reporter
  over time; the market section on market runs; outputs and files (each checked against its sha256).

### Run accounting (`accounting/`)
- **F16 Summary:** the experiment's counts.
- **F17 "Share of runs not completed, by setting":** chart, plus "Count as" and "Runs excluded by a rule" choosers.
- **F18 "Why runs did not complete":** reasons by phase.
- **F19 "Runs excluded by a rule".**
- **F20 "All runs":** a "Show" filter, a table capped at 1,000, and "Table: runs (for download)".
- **F21 LLM calls,** shown per setting when runs carry them. Otherwise the section reads "LLM-augmented runs".

### Trace replay (`replay/`)
- **F22 Seeds of one family:** "Family (setting)", Series, Play, "Step back" and "Step forward", a slider (tick or
  period), Speed, a grid per seed, and "Market of seed" on markets.
- **F23 One trace file:** the same controls, for one trace. It refuses unsafe colours from the file.

### Compare families (`families/`)
- **F24 Families chosen:** the saved choice offered as "Compare these N families" or "Remove it", or the families
  given by `?f=`.
- **F25 Controls and outputs.**
  - Controls: Reporter, "Statistic per run", "Warm-up ends at", Phase, "Reference family".
  - Outputs: families table, trajectories, each family's mean (t interval), and differences from the reference (Welch,
    "descriptive, not a test").
  - Warnings when families differ in model, steps, code or host.

### Versions (`versions/`)
- **F26** A Folder chooser, "Folder path", "How experiments are linked", studies and lineage (links to each experiment
  and to the experiment it supersedes), a table of experiments with their links and checks, and notices of broken
  links.

### Analysis file (`compare/`)
- **F27** A file chooser, notices (synthetic; "declared after the data"), primary and secondary bands, comparisons the
  file doesn't rank, file-wide fields, and a release banner.

### Conformance (`conformance/`)
- **F28** A file chooser, the ports table, and "Make a summary file" (folded).

## Paths

| Path | From → to | Features |
|---|---|---|
| P1 | First visit: the hub; read it; choose a route | F6–F8 |
| P2 | Hub → Open Results → folder → filter → experiment (summary) | F9, F10 |
| P3 | Experiment → family link → One family → change each control → back up by breadcrumb | F3, F12, F13 |
| P4 | Experiment → run link → One run → replay its trace → back | F14, F15, F22 |
| P5 | Experiment → "Replay seeds of X" → play, step, scrub → another family | F22 |
| P6 | Experiment → tick two families → tray → "Compare these N families" → reference → remove one → nav count | F10, F24, F25 |
| P7 | Experiment → "Compare its families" tab | F25 |
| P8 | Experiment → Run accounting → filters → reasons → all runs → download → a run | F16–F21 |
| P9 | Across experiments: tick in experiment A, tick in experiment B → compare | F10, F24 |
| P10 | Versions → folder → lineage → an experiment, and the one it supersedes | F26 |
| P11 | Nav → Analysis file → example or file from disk | F27 |
| P12 | Nav → Conformance → file | F28 |
| P13 | Nav → Trace replay → file from disk; a hostile file | F23 |
| P14 | A view page opened with no data → its empty-state routes | F4 |
| P15 | A batch folder opened from disk on One family, One run or Run accounting (no server) | F3, F4 |
| P16 | Withheld, incomplete and unreadable experiments | F11 |
| P17 | Bad addresses: unknown experiment, missing manifest, tampered file | F9, F4 |
| P18 | Back, forward, reload, and a shared link on the same machine | all |
| P19 | P2–P5 at 390 px | all |
| P20 | P2–P5 by keyboard only | all |
| P21 | Dark theme on each page | F2 |
| P22 | Phased and LLM data (`llm-accounting`): Phase on family, compare and accounting; LLM calls | F12, F21, F25 |
| P23 | Market data (`market`): market run, market replay, family pages in periods | F15, F22 |

## Added after the UX expert's completeness review (v2)

### Features

| # | Feature | Where |
|---|---|---|
| F29 | Drag-and-drop zone on the file pages | `lib/ui.js` |
| F30 | Pages open automatically from `?manifest=`, `?trace=`, `?analysis=` or `?summary=`. A `?f=` must be relative | `lib/ui.js`, `families.js` |
| F31 | Theme cycles through system, light and dark | `lib/ui.js` |
| F32 | Table twins: at most 1,000 rows, with a note. The CSV guards against spreadsheet formulas | `lib/ui.js` |
| F33 | A chooser with one option shows as text; one with none is hidden | `lib/ui.js` (`fitChoice`) |
| F34 | Release banner: one release, several, or one that states no terms | `lib/ui.js` |
| F35 | Hub server line, in three states: running, 0 folders, not answering | `lib/hub.js` |
| F36 | Results: "Clear the choice", the basket announcement, a "(missing)" folder, no folders, server down, and columns dropped below 600 px | `results.js` |
| F37 | One family: at most 200 run lines; a histogram above 400 runs; the "recorded value" statistic | `ensemble.js` |
| F38 | Compare families: small multiples for 4 or more families; an error when the families share no reporter; a single `?f=` | `families.js` |
| F39 | Run accounting: "Share to chart"; notices when counts disagree, and for several commits or hosts | `accounting.js` |
| F40 | Replay: events chart, legend and shared colour scale, at most 8 seeds, a notice of runs with no trace, a market opening at its last period | `replay.js` |
| F41 | Market portrayal: three figures and five CSVs | `replay/market.js` |
| F42 | Run: notices for failed or cut-short runs (with the error type), and empty market panels | `run.js` |
| F43 | Analysis file: "qualifiers" and "other fields, as written" | `compare.js` |
| F44 | Tooltip closes on Esc; focus stays on its mark when a chart redraws | `lib/ui.js` |

### Paths

| Path | What |
|---|---|
| P24 | Server down, no folders, a missing folder: on the hub, Results, Versions and Compare families |
| P25 | Unknown `#exp=`, `?run=`, `?config=` or `?reporter=` |
| P26 | One run → "replay its trace" (a lone trace) → back |
| P27 | Open by link, then "Open other data" from disk; reload |
| P28 | Bad inputs: wrong schema, not JSON, no manifest, a hash mismatch, an absolute address, a single `?f=` |
| P29 | Caps: 200 runs, 1,000 rows, 8 seeds, 200 lines, histogram above 400 |
| P30 | Download CSV: file name and rows |
| P31 | Tooltip by hover and focus; Esc; at the edge |
| P32 | All three theme states, including grids and market colours |
| P33 | Release banner: shown, and cleared when other data is opened |
| P34 | Comparison choice: one family, remove, clear, across experiments |
| P35 | Replay: speed while playing, step at the limits, slider by keyboard |
| P36 | 320 px, reduced motion |
| P37 | Choosers with one option |
| P38 | Four or more families (small multiples) |
| P39 | Drop a file vs. choose one by keyboard |
| P40 | Every choice round-trips through the address |
| P41 | An experiment with one family: no "Compare its families" tab |

## Walk coverage (31 October)

**Walked with Playwright on the review server.** The logs and scripts are in `evidence/`; the screenshots are not
committed (see `evidence/README.md`).
- P1–P28, P30, P31, P33–P38, P40 and P41 (P15 and P40 in part; see `path-investigation.md` §1);
- P32 in the dark theme only, so system and light are covered by the light runs;
- P36 at 320 px, without reduced motion.

**Not walked:**
- **P29** (the caps). The e2e suite checks only the 200-line limit and the histogram (`import-perf`); R16 adds the
  rest.
- **P39** (drag-and-drop).
- **A verified release.** No signed release exists.
- **A screen reader and 200% zoom.** Only the roles were inspected.
