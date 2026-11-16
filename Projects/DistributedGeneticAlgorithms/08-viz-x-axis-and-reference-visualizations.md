# Choosing the x-axis: an evaluation of the reference DGA visualizations for the viewer (2026-11-02)

**For:** Jim, and whoever implements the viewer change. **Asked:** can the viewer (`viz/index.html`) plot the
DGA's series against something other than time, as Johnson, Caton, Miljkovic and Rayamajhee do? Evaluate the
reference project's visualizations so that their structure can be brought into the viewer.
**Status:** built on 2 November 2026 (branch `feat/dga-viz-x-axis`), with phases 1–4 as below. Jim's decisions are
recorded at the end; the "agents created" clock and cumulative compute time are deferred.

## In short

- **Yes, and most of it needs no model change.** Every chart in the viewer is drawn against its array index, which
  it treats as the tick (`viz/index.html:987`). Any recorded series can serve as the x-axis. A selector with log
  toggles is a change to the viewer alone. One precondition: the recorder must pair values by tick. Today the
  native live columns record series of different lengths and record the first frame twice.
- **baseAgent's series aren't all the paper's quantities.** In particular, `tfp` is wealth per agent in raw units,
  where the reference weights each good by its consumption rate. A new x-axis gives the paper's axes, not its
  figures.
- **The reference's grammar has four parts, and the x-axis is only one of them.**
  1. A choice of "clock": period, cumulative runtime, cumulative exchanges, agents created.
  2. Plotting one fitness measure against another, such as wealth per capital against capital.
  3. Log or linear on each axis.
  4. An ensemble: a mean line plus a faint cloud of every run, one colour per breed set.

  The viewer runs one model at a time. Parts 1–3 fit it directly; part 4 needs a new multi-run mode.
- **Two of the reference's clocks are missing in baseAgent.**
  - No column records exchanges cumulatively. The Market clears its list of settlement prices every tick.
  - Runtime is available only on the native columns, live. The committed fixtures carry no `dt_us`.
- **Three things in the reference shouldn't be copied as they are:**
  - its "generations" axis counts every agent ever created, including the first cohort;
  - its ensemble curves plot a per-period mean of x against a per-period mean of y;
  - wall-clock runtime in a viewer with several language columns measures the implementation as much as the
    agents.

## Sources, placed in time

| Source | Version | Role |
|---|---|---|
| The paper (`johnson-et-al-market-algorithm-as-distributed-genetic-algorithm` in `references/bibliography.bib`) | The PDF at jameslcaton.com, fetched 2 November 2026: 45 pages, a Google Docs render titled "TMAaDGA - JOEIC (Copy)". Its sha256 `7b90c9c0…7c3f7e` equals the corpus copy the bibliography records, so this is the same text | What the published figures show and why |
| `DataAggregator.plotDistributionByPeriod` | `zacharyejohnson/Academics` commit `875e320b` (14 June 2023) | The script that wrote `Sugarscape/plots/`: every variable × three x-axes × four log/linear combinations |
| `Model.plot_data` | current `main` (`051c1333`, 21 December 2023) | The single-run Plotly view with a variable dropdown |
| `MOST_RECENT_ANALYSIS.ipynb` | current `main` (`4da6a406`, 21 December 2023). It reads `Sugarscape_Alt -10-25-2023`, so its data date from about 25 October 2023 | The cells that produced the paper's figures: breed-set ensembles, cumulative runtime, scatter against population |

The June 2023 script predates the paper's figures and uses a different set of variables (it has
`total_agents_created` and `total_exchanges` as clocks). The notebook is the closer match to the published figures.
Where the two differ, this evaluation follows the paper and the notebook.

## What the reference does

### The clocks (x-axes) and why the paper uses them

The paper argues for more than one clock ("Measuring Time", p. 19):
- **Natural time:** periods.
- **Transactions time:** cumulative exchanges, after Mandelbrot, and Easley and López de Prado. It offers "a
  nuanced view by unmasking volatility clusters otherwise obscured in natural time".
- **Computational runtime:** it normalizes time between models whose agents do different amounts of work per
  period. An Optimizer's period costs more computation than a Basic's.

A further reason appears earlier in the paper (p. 6): Kauffman and Levin's result that "the log value of their
fitness criterion improves linearly" over the log of generations. The June 2023 script offers an x-axis it labels
"generations". It doesn't say why; connecting it to Kauffman and Levin is this evaluation's inference.

| Clock | Reference variable | How it's built | Where used |
|---|---|---|---|
| Period | the DataFrame index | — | Figs 3, 7, 10, 1A, 4A; most notebook cells |
| Cumulative runtime | `runtime` (wall-clock seconds per period, from `growPatches` to the end-of-period statistics, `Model.py:323–367`) | `np.cumsum` per run | Figs 4, 6, 11, 12, 13, 2A |
| Cumulative exchanges | `total_exchanges` (a counter, `Agent.py:974` and seven other sites, never reset) | already cumulative | Fig 2A's y; June 2023 script's x ("exchanges mean") |
| "Generations" | `total_agents_created` (`Model.py:167`, `Agent.py:550`; never reset) | already cumulative | June 2023 script's x ("generations mean") |
| Capital | `population` (each agent is a unit of capital) | — | Figs 5, 8, 9, 3A; notebook scatters |
| Mean mutation rate | `mutate_rate` (mean over agents) | — | Fig 15 (with herder share as y) |

Capital and mean mutation rate are not clocks: they go up and down. The paper plots them as scatters or as a
time-ordered path, never as a function.

### The other three parts of the grammar

- **Scales.** Most published figures are log–log (Figs 3–9). The June 2023 script saves all four combinations
  of each figure: `linxliny`, `logxliny`, `logxlogy`, `linxlogy`.
- **Ensembles.** For each breed set (basic, optimizer, basic-optimizer), every one of 100 runs is drawn faint
  (`lw` 0.1–0.2, `alpha` 0.1–0.2). The cross-run mean is drawn bold in the same colour. Prices use the geometric
  mean, everything else the arithmetic mean (`create_attr_df_from_parquet`, June 2023).
- **Burn-in.** Most cells drop the first 50 or 100 periods. About 2,000 starting agents die back within roughly
  50 periods (paper, p. 20), and that die-off dominates the early scale.
- **Other forms:**
  - a final-period distribution across runs (Fig 14, histogram);
  - population shares (Fig 10);
  - a fitted cubic of herder share on mean mutation rate (Fig 15);
  - statistics from 100-period rolling-window regressions (Figs 16–17).
- **A variable selector.** `Model.plot_data` (Plotly) shows one variable at a time and switches with a dropdown.

### Defects not to copy

1. **`plot_data` doesn't plot against exchanges.** It passes `list(self.data_dict["total_exchanges"])` as x. That
   is a dict, so `list()` returns its keys (periods), not the counts. The view plots against period while appearing
   to plot against exchanges.
2. **"Generations" isn't generation depth.** `total_agents_created` counts the initial 2,000 agents and every birth
   since. It's a cumulative-births clock offset by the initial population. Kauffman and Levin's "generations" is a
   count of rounds of selection, which is closer to lineage depth. Label the reference's measure as "agents
   created", or record true depth (no column records it today).
3. **Mean against mean.** For a non-period x, the script and notebook plot `mean_runs(y)[t]` against `mean_runs(x)[t]`,
   pairing each period's averages. This is not the average of the runs' curves on that x. When runs progress at
   different speeds (they do: Basic runs need 100,000 periods to match Optimizers' runtime), it blends runs that are
   at different points on the x-axis. The June 2023 script also draws every run's cloud against the mean x
   (`old875_DataAggregator.py:226`), so its clouds share the defect. Only the notebook's cells draw each run against
   its own x. A faithful mean resamples each run onto a common x-grid and averages there. The viewer should do that,
   or say what it does.
4. **Wall-clock runtime is machine- and implementation-specific.** In the paper, one Python implementation on one
   cluster makes runtime a proxy for decision cost. In baseAgent's viewer, the same model runs in Python, C, C++,
   Rust, Julia, Endo.js and Wasm, so cumulative runtime compares languages as much as breeds. It is also
   nondeterministic: the same seed gives a different curve on every run. It suits comparing breeds within one
   column, and should be labelled per column and kept out of any cross-language parity check.
5. **Log scales and zeros.** `births`, `basic_share` and `herder_share` start at or reach 0, and `average_price` is
   `null` before the first trade. On a log axis these points must be dropped and the count of dropped points shown,
   never silently clipped.

## What the viewer has today

- **Charts:** one small line chart per recorded series (`drawCharts`, `viz/index.html:973`; `lineChart`, `:981`).
  The x is the array index, which equals the tick (`:987`). Hover finds the nearest tick by bisecting x (`:998`),
  which assumes x is sorted.
- **Recorder:** `rec.series[name]` gets a value whenever a frame carries that scalar (`record`, `:843`), key by key.
  **Index is therefore not always tick.**
  - On the native live columns, `ticks/sec` is absent from the first frame (`:442`), so that series is one shorter.
  - `reset` records the peeked first frame (`:1115`), and the first `advance` records it again (`:1138`).
  - Frames dropped when the queue fills (`:475`) are missing from every series.

  The fixtures pad missing values with `null`, so index matches tick there. The downloaded trace keeps the same
  arrays (`baseagent-trace/v1`, `viz/trace-schema.md`).
- **One run at a time.** A model or seed change resets the recorder (`reset`, `:1079`). Nothing keeps a previous
  run for comparison.
- **DGA series** (the same names in the Endo.js engine, `scal` at `:339`, the Python stream `viz/stream_model.py:84`,
  and the native binaries): `population`, `average_price`, `gini_wealth`, `tfp`, `capital`, `mean_r`, `births`,
  `basic_share`, `mean_gamma`, `herder_share` (the fixtures add `mean_theta`).
- **Runtime:** native live columns put each frame's `dt_us` into the series as `compute_µs/tick` (`:441`). The
  Endo.js and Wasm columns don't time `step()`. The trace fixtures (`viz/samples/*-dga*.trace.json`) have no
  `dt_us` at all.
- **Run length:** the fixtures hold 100 ticks (`python-dga.trace.json`: frames to t = 100). The live columns run
  until extinction. The paper's runs are 60,000 and 100,000 periods. A log–log view of 100 ticks shows little more
  than the die-off.

### Matching the reference's variables to baseAgent's series

| Reference | baseAgent | Status |
|---|---|---|
| `population` (capital) | `population`, `capital` (an alias) | ✓ |
| `total_agents_created` ("generations") | initial `n` + `births` (`births` is cumulative: `sugarscape_exchange.mjs:540`, `:758`; the same in Python and C) | ✓ derivable in the viewer; `n` is the agent-count control |
| `total_exchanges` | — (`Market.periodPrices` gets one entry per settled unit, `:485`, and is cleared each tick, `:442`) | ✗ needs a new collector in every port. Both models count one exchange per unit (`Agent.py:968–974`), but baseAgent caps a pair at 50 units (`maxUnitsPerPair`, `:424`) and gives each agent one partner per tick, where the reference has neither limit. The two clocks therefore differ in scale, and their slopes shouldn't be compared directly |
| `runtime`, cumulative | `compute_µs/tick` (native live only) | partial |
| `total_avg_price` (geometric mean) | `average_price` (geometric mean of the tick's prices) | ✓ |
| `wealth_per_capita` (wealth / population) | `tfp` (total sugar + spice / agents alive after the step, `models/sugarscape.py:1135`) | ≈ related, not equal. The reference weights each good by its consumption rate (wealth = Σ good / consumption rate, `Agent.py:230`, `:505`: periods until death). It also divides wealth summed after the step's deaths and births by the population counted before them (`Model.py:290`, `:325`). Label baseAgent's series "wealth per agent (TFP)", or add a consumption-weighted collector if the paper's figure is to be matched |
| `real_income_per_capital`, `income`, `savings`, `consumption` | — | ✗ not modelled |
| `mutate_rate` | `mean_r` | ✓ |
| `num_herders / population` | `herder_share` | ✓ |
| `num_basics / population` | `basic_share` | ✓ |
| `reservation_ratio` (geometric mean over all agents, `Model.py:279`, `:305`) | `mean_gamma` (arithmetic mean over Basics only) | ≈ a different mean over a different population |
| `price_variance` | — (the per-tick prices exist; their spread isn't recorded) | ✗ cheap to add with exchanges |
| wealth vs child-count herders | — | ✗ |
| — | `gini_wealth` | baseAgent only |

## Proposed design

The viewer is generic: Schelling, Sugarscape, ZI and Axtell use the same charts. The selector should be generic
too, and DGA-specific clocks should be derived series that any model can offer.

### Phase 1: an x-axis selector (viewer only)

- **One "x" control** above the charts. Its options:
  - `tick` (the default; today's behaviour);
  - every recorded series;
  - derived clocks, offered only where their inputs exist:
    - `agents created` = initial n + `births` (DGA);
    - `cumulative compute (ms)` = running sum of `compute_µs/tick` (native live columns).

  Selecting a series as x re-plots every other series against it.
- **Pair x and y by tick, not by array index.** The recorder must keep each value's `t` (a per-tick row, or a `t`
  array beside each series), and a repeated `t` must be recorded once. Show the number of dropped frames when the
  native queue sheds any, because cumulative compute then undercounts.
- **The initial n for "agents created":** a live engine knows it from its control. A trace doesn't record `n`, but
  `population` at t = 0 is n (250 in `python-dga.trace.json`). Use it when the trace starts at t = 0, and otherwise
  don't offer the clock. No agents are created outside reproduction in either model (`Agent.py:550`;
  `sugarscape_exchange.mjs:758`), so n + `births` is exact.
- **Log x and log y toggles,** applied to all charts. Non-positive points are dropped, and each chart says how
  many.
- **Path or function, chosen by the data.** If the chosen x never decreases, draw a line as today. If it doesn't
  (population, `mean_r`), draw points joined faintly in time order, with colour running from early to late, so a
  loop reads as a loop.
- **Hover by nearest point in two dimensions** (a quadtree or `d3.Delaunay`), not by bisecting x. The tooltip gives
  the tick as well as x and y.
- **Burn-in control:** "skip first N ticks" (default 0), as the notebook's `[50:]` and `[100:]`.
- **A recorded fact, not a schema change:** the trace keeps its per-tick arrays, and x is a view setting. A
  downloaded trace is unchanged.

This gives the x-axes of the paper's Figs 3, 5, 7 and 15: period, capital and mean mutation rate. It also gives
agents created and, on native columns, runtime (Figs 4 and 6). It doesn't reproduce those figures' y-values:
baseAgent's wealth measure differs (see the table above), and savings and income aren't modelled.

### Phase 2: an exchanges clock (all ports)

- Add two collectors to the source of record (`models/sugarscape.py`): `exchanges` (units settled this tick, the
  length of the Market's price list before it clears) and `price_dispersion` (the standard deviation of that tick's
  prices). The viewer derives cumulative exchanges.
- Mirror them in Endo.js, C, C++, Rust, Julia and the Wasm host, with the same names, and in each `--stream` frame.
- **Parity:** the counters draw no randomness, so trajectories are unchanged. `check_dga_native.mjs` tests that
  each listed scalar is present (`k in sc`, `:174`), so extra scalars pass and the old fixtures stay valid. The
  fixtures need regenerating only for the trace columns to offer the exchanges clock. Add the two names to its
  `METRICS` list (`:167`) only once every port emits them. The fidelity gates (layer 1) are unaffected. Add one deterministic check that `exchanges` on a fixed
  tick equals the number of settlements the primitive checks already perform.

### Phase 3: ensembles (the paper's main figure form)

The paper's claims are about distributions over 100 runs per breed set. A single run can't show them. Two ways:
- **In-browser batch** (Endo.js column only): run R seeds per configuration without drawing, in a Web Worker,
  keeping only the series. It's cheap for hundreds of ticks; at the paper's horizons it is not, and the page would
  need to say so.
- **Load a batch file:** a script runs the Python source of record for R seeds × configurations and writes one
  file of per-run series (a new `baseagent-ensemble/v1`, or a list of `baseagent-trace/v1` without frames). The
  viewer draws the cloud and mean. This is the faithful route to the paper's horizons, and runs offline.

Either way, draw each run faint and the mean bold, one colour per configuration (all Basic, all Optimizer, mixed;
optionally GA breed), and compute the mean on a common x-grid (defect 3). Geometric mean for prices, as the
reference does.

### Phase 4: the remaining forms (optional)

A final-tick distribution across runs (Fig 14), population shares as stacked areas (Fig 10), and a fitted curve on
an x–y scatter (Fig 15). The rolling-window regressions (Figs 16–17) are analysis, not viewing, and belong in a
script.

## Checks before it ships

- `node viz/check_render.mjs`, `node viz/check_dga.mjs` and each `check_dga_native.mjs` pass.
- **A new render check for the selector:**
  - for a fixture, x = `births` + n gives a non-decreasing axis;
  - x = `population` takes the path branch;
  - log axes drop exactly the non-positive points and report them.
- **Playwright end-to-end over HTTP** on the exact page, iterated to PASS with 0 failures (the rule for any explorer
  page published or republished; `.claude/skills/d3-explorer/references/playwright-e2e.md`). Include keyboard
  access to the new controls.
- A `@ux-designer` audit of the control layout, since the control row is already long.

## Decisions for Jim

1. **Scope now:** Phase 1 only (viewer, about a day's work, no model change), or Phases 1–2 (adds the exchanges
   clock to every port and regenerates 20 fixtures)? *Recommendation: Phase 1 first, then Phase 2 as its own PR.*
2. **"Generations":** label the reference's measure "agents created" and stop there, or also record true lineage
   depth (a parent-depth + 1 field at birth, in every port)? *Recommendation: "agents created" now; depth only if
   the Kauffman–Levin comparison is to be made in baseAgent.*
3. **Runtime:** offer cumulative compute only within one native column, labelled with the language, and never across
   columns? Or also time the Endo.js and Wasm `step()` in the browser (`performance.now()`, coarsened by browsers)?
   *Recommendation: native only, labelled.*
4. **Ensembles:** in-browser batch, a Python batch file, or both? *Recommendation: the batch file, since it reaches
   the paper's horizons and keeps the Python model the source of record.*

## What was built (2 November 2026)

Jim, 2 November: "Build the plan end-to-end. We can put off the Generations and Computation time features until after
this initial build. Results loading should occur using the same structure that we currently use."

- **Decision 1:** phases 1–4 together. **Decisions 2 and 3:** deferred (no "agents created" clock, no compute-time
  clock yet). **Decision 4:** ensembles load as ordinary `baseagent-trace/v1` files by naming convention, the way the
  viewer already loads its samples; no new format and no manifest.
- **Phase 2 (all ports):** `exchanges` and `price_dispersion` in Python, Endo.js, C, C++, Rust, Julia and the Wasm
  host, and in each `--stream` frame. The 20 DGA fixtures were regenerated; each equals its committed version once the
  two series are removed, so trajectories are unchanged in Python, C, C++, Rust and Julia. Endo.js and the Wasm host
  have no fixture, so each was run in node before and after the change: Endo.js for four breed settings × 80 ticks
  (population, price, TFP, births, mean r, mean θ and capital identical), and the Wasm host, driven by the JS
  reference guest (`wasm/endojs/guest.mjs`), for three configurations × 60 ticks (every other scalar and the cell
  counts identical). `viz/check_dga_native.mjs` now requires both and checks that
  `price_dispersion` is null exactly when `exchanges` is 0. (Its "population grows" band fails the four `--split`
  fixtures, which start at 2,000 agents and shrink; that predates this change and the gate is documented for the
  default fixture.)
- **Phase 1 (viewer):** the recorder keeps a tick array and one value per series per tick, recording a repeated tick
  once; the chart-axes bar (x-axis, log x, log y, skip first N ticks); paths for an x that rises and falls; hover by
  nearest point. The derived clock offered is cumulative exchanges.
- **Phases 3–4:** the ensemble panel (16 seeds × 3 breed sets × 1,000 ticks, `viz/make_ensemble.py`), the mean at a
  common x, the cubic fit, the final-value strip and table. The mixed breed set (`breeds="evolve"`) is not the
  paper's basic-optimizer run: it starts 50/50 and changes breed only by mutation at birth, because baseAgent's
  herding doesn't copy breed. The panel says so.
- **What is and isn't checked across ports.** Python's `_price_dispersion` is the reference. The Endo.js port is
  cross-checked against a Python-computed value (`viz/check_dga.mjs`). The native ports and the Wasm host are checked
  only for the two series' presence and their null pattern, and by the parity proof (trajectories unchanged); their
  values aren't compared with Python's. Their trajectories differ from Python's (the RNGs differ), so a value check
  would need a `--selftest` primitive, as the geometric-mean settlement has; none exists yet for this statistic.
- **Not built from "Checks before it ships":** the `births` + n check, since the "agents created" clock was deferred.
- **Checks:** `viz/check_xaxis.mjs` (the math, on synthetic cases, every fixture and every run) and the Playwright
  harness `tests/e2e/viz_xaxis_e2e.mjs` (over HTTP through `live-server.mjs`, including the native C column).

## The same x-axis in the analytics app (3 November 2026)

This viewer's x-axis serves the DGA traces only. Jim asked for it in the app that loads results for any model as
well, so `analytics/` has its own version: any model-level reporter a manifest declares can be the x on One family,
Compare families, One run and Replay, with linear or log scales, kept in the address as `?x=` and `?scale=`. Its math,
in `analytics/lib/xaxis.js`, carries no model names. It takes the band and average at a common x only where x moves one
way in every run, and refuses them, with the reason, where x rises and falls, a run has no x, or the runs share no
range; gaps are left blank, never bridged. It offered no derived clock at first: a DGA run's cumulative exchanges
appeared there only if the model recorded them as a reporter. Since FU4 (Jim's decision of 3 November 2026), a model
can declare a model-level reporter `cumulative` (a count per tick), and the app then offers its running total,
"cumulative <name>", as an x-axis for runs sampled every tick (a missing sample adds nothing, and the caption says how many); plan
`tmp/by-week/2026-W45/fu4-cumulative-clock-2026-11-03.{plan.md,steps.csv}`. FU4 reached `main` with PR #299 (`eb68d88d`).
On `dev/main` (4 November 2026, clock gap C, PR #308, `480eec1f`), the DGA's analytics spec
(`models.analytics_specs:DGA`) marks `exchanges` cumulative, so its runs get the clock in the app; it reached `main` with the `dev/main` merge-back, PR #360 (`5c6cf054`, 16 November 2026). The analytics x-axis itself was merged on
`feat/analytics-v1` (merges `c537b041` and `5605052d`) and reached `main` with PR #280 (`b6ce8597`); plan `tmp/by-week/2026-W45/analytics-x-axis-2026-11-02.{plan.md,steps.csv}`.

## One module for both (3 November 2026)

Until both were on `main`, the viewer and the app each had their own copy of the math, and the copies differed. Now
`analytics/lib/xaxis.js` holds the model-agnostic part, and `viz/xaxis.mjs` imports it. That part pairs x and y by
sample index, judges which way x moves, interpolates without bridging a gap, takes the average at a common x and
gives the reason when there is none. The viewer keeps what is its own: the tick name, the cumulative-exchanges clock,
the geometric mean for prices (passed to the shared `bandAtX` as its mean, with a `count` of the values it uses), burn-in, the cubic fit and the final
values. Three things change in the viewer's ensemble mean, all to the app's rules:

- **The mean no longer depends on the scale.** On a log x-axis it used to interpolate in log x, and the log axes
  left out points at or below zero. It now uses every finite sample after burn-in, with linear interpolation, whatever
  the axes; a log axis only hides the points it can't draw, and the line breaks there. The panel says so on a log
  scale. On a log x the grid points are still spaced in log x, so the first decades (the die-off) aren't thin, but the
  mean at each point is the same as on a linear axis (`bandAtX`'s `logGrid` option).
- **A gap is left blank, not bridged.** Where a run has no value between two samples, the grid points there get no
  mean, the line breaks, and the panel counts them. On the committed ensemble no grid point is blank for any pair of
  x and y whose mean is drawn at a common x, in any breed set; `viz/check_xaxis.mjs` checks every pair.
- **An x that only falls is averaged too**, read backwards, as in the app.

The reason a mean is missing is now worded by the app's `xReason`, and the advice to choose tick or cumulative
exchanges is given only when x rises and falls. CI now runs `viz/check_xaxis.mjs` beside the app's data check, so a
change to the shared math that breaks the viewer fails there. The cubic fit is unchanged: it is still fitted in
the axes' own space, as the paper's Fig. 15 is, and the panel says so. Plan:
`tmp/by-week/2026-W45/xaxis-one-module-2026-11-03.{plan.md,steps.csv}`.

**The geometric mean's run count (FU2).** A geometric mean leaves out values at or below zero, so the run count shown
with it (the tooltip, the table's "runs" column) counts only the values above zero. A tick with none gets no point,
and a grid point with none gets no mean; `bandAtX` counts such points as `noMean`, apart from gaps. The panel's notes
give each cause its own sentence. `average_price`, the only geometric series, is above zero throughout the committed
ensemble, so its numbers are unchanged; `viz/check_xaxis.mjs` checks that none of its means leaves a value out. Plan:
`tmp/by-week/2026-W45/fu2-viz-geomean-count-2026-11-03.{plan.md,steps.csv}`.

## Hand-off

The plan for this evaluation is `tmp/by-week/2026-W45/dga-viz-x-axis-evaluation-2026-11-02.{plan.md,steps.csv}`.
Implementation follows `07-viz-feature-integration-plan.md`'s pattern: a plan, phases committed one at a time, and
the parity gates green throughout.
