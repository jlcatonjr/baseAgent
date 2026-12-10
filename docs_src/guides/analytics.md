# Analysing results

baseAgent can record what a model produces, run it many times, and open the results in nine browser pages. This guide
covers the data side (declaring what a model reports, running a batch, checking it) and then the pages. All of it is
**experimental**: the formats and the Python API may change in any release (`STABILITY.md`). Plain models only: the
batch runner refuses any declaration marked `augmented`.

The design, and what is built and what is not, is in
the VisualizationAndTrace analytics report, doc 06 (§12).
<!-- source: Projects/VisualizationAndTrace/06-analytics-applications-for-baseagent.md -->

## 1. Declare what the model reports

A `Declaration` sits beside a model and edits nothing in it. It names the reporters, and two **facets**: functions on
the model side that read the model or one agent and return a mapping of plain values (bool, int, float, str or None).
Reporters receive only those facets, frozen and read-only, never the model or an agent, so analysis code written later
by someone else holds no reference into the run.

```python
from baseagent.analytics import Declaration, Reporter

def model_facet(m):
    return {"segregation": m.mean_same_kind_fraction(), "unhappy": m.count_unhappy()}

def agent_facet(m, a):
    x, y = m.grid.position_of(a)
    return {"kind": a.kind, "x": x, "y": y}

DECL = Declaration(
    model="schelling",
    reporters=(Reporter("segregation", "model", "fraction", "mean share of same-kind neighbours"),
               Reporter("unhappy", "model", "agents"),
               Reporter("kind", "agent"), Reporter("x", "agent", "cell"), Reporter("y", "agent", "cell")),
    model_facet=model_facet, agent_facet=agent_facet,
    stop=lambda f: f["unhappy"] == 0,          # optional: the model's own end
)
```

A facet value that is not a plain value (an agent, a capability, a list) is refused with an error naming the key.
`models/analytics_specs.py` has the full Schelling declaration, with trace hooks, as a worked example. `models/` is
not packaged, so `--spec models.analytics_specs:...` works from a repository checkout.

A model-level reporter that is a count per tick (units exchanged, say) may be declared a clock:
`Reporter("trades", "model", "units", cumulative=True)`. The manifest then says `"cumulative": true`, and the analytics
pages offer its running total, "cumulative trades", as an x-axis (see "The x-axis" below). A missing or non-finite
sample, or a tick a table skips, adds nothing to that total, and the chart's caption says how many there were after t = 0 (before
the first step, nothing has been counted). A run whose samples start late counts only from there, and the caption says so too. A
negative count makes the total fall. An agent-level reporter can't be declared cumulative. The DGA's spec, `models.analytics_specs:DGA`, declares `exchanges` this way,
so its runs get "cumulative exchanges", the transactions clock.

## 2. Run it

`Collector` drives a model from outside, through `model.step()`. It samples at t = 0, before the first step, and then
after every `every`-th step; the last tick is always sampled. Each table records that point (`"after_step"`) and the
interval, so a reader knows when each value was measured.

`run_one` runs once and returns a **run record** (`baseagent-run/v1`): the model, parameters, seed, code commit, host,
status and final outputs. The status is one of three:

| Status | Meaning |
|---|---|
| completed | the requested steps ran and the model declares no stop condition, or its stop condition held |
| censored | a limit cut the run short: the time limit (host-dependent, checked between steps), or the step limit before the stop condition held |
| failed | the model raised, or the declaration's facets or reporters did (the reason says which); the exception's type, its first line (paths shortened) and the file and line are kept |

Failed and censored runs keep a record, and their samples up to the failure, so they are counted rather than lost.

## 3. Run a batch

```bash
python -m baseagent.analytics.batch --spec models.analytics_specs:SCHELLING --design design.json --out runs/sweep
python -m baseagent.checks.runs runs/sweep
```

`--spec` names an object with `.factory(params, seed)` and `.declaration`. A design names the steps, the seeds, and
the parameter configurations, as a factorial, a Latin hypercube, or rows:

```json
{"steps": 50, "every": 1, "max_wall_s": 60, "levels": ["model", "agent"],
 "seeds": {"base": 1, "replications": 10},
 "params": {"base": {"width": 20, "height": 20}, "factorial": {"threshold": [0.3, 0.5, 0.7]}}}
```

Every configuration runs with the same seeds; a design that repeats a configuration is refused, since its runs would count as extra replications. `--rows-csv` takes one configuration per row, which is how a design
from SALib or the EMA Workbench is run. The output folder holds `manifest.json` (`baseagent-manifest/v1`: the design,
the configurations and every run record) and one folder per run with its tables (JSON and CSV), its trace when the
declaration has trace hooks, and its `run.json`.

**What the runner may do.** It writes only new files inside `--out`, which must be new or empty; it never overwrites
a file and never writes through a symbolic link. It runs Python models in its own process, starts no process and makes
no network call. That confines the runner, not the model: the model's code runs with ordinary Python authority, as it
does anywhere. It refuses any declaration with `augmented=True` until it can meter what LLM calls spend. That refusal
reads the declaration, so it is only as good as the declaration.

`python -m baseagent.checks.runs` checks a batch folder: the manifest against its schema, the counts, each file's
sha256 and size, each table and trace against its schema, and each `run.json` against its manifest record.

## 4. Organise results and track experiments

Three levels, from small to large:

| Level | What it is | Where it lives |
|---|---|---|
| execution | one run | `runs/<run_id>/` in a batch: `run.json`, its tables, its trace |
| family | the runs of one setting (one `config_id`) within one experiment | the batch's `manifest.json` groups them |
| experiment | one batch, plus a record of what it was for | a folder with `manifest.json`, and `experiment.json` when recorded |

A **results root** is any folder holding experiments. `record` runs a design as a named experiment inside a root:

```bash
python -m baseagent.analytics.results roots add ~/results --label main     # register a folder (once)
python -m baseagent.analytics.results record --root main --name "threshold sweep" \
    --spec models.analytics_specs:SCHELLING --design design.json \
    --question "Does segregation rise with the threshold?" --tag schelling --notes "first pass"
python -m baseagent.analytics.results list --root main
```

It creates `<root>/experiments/<UTC date-time>-<slug>/` (the slug is the name in lower case, every other run of
characters turned into `-`, at most 40 characters), writes `experiment.json` first (`baseagent-experiment/v1`:
name, question, tags, notes, what was run, code and host), then runs the batch there. The batch's `manifest.json`,
written last, marks the experiment finished, so an interrupted experiment shows as incomplete rather than vanishing (a
`manifest.json` that is not a `baseagent-manifest/v1` file, or can't be read as JSON, shows as "unreadable manifest").
"Finished" means only that the batch ended: the list shows how many runs completed, were censored or failed. To link
experiments, `--study NAME` groups those of one study and `--supersedes ID` marks a rerun; both are recorded in
`experiment.json` and shown on the Results page.
Existing batch folders need no moving: any folder with a `manifest.json`, up to four levels inside a root, is found
and listed (without a name or question, which only `record` keeps).

**Experiment 1's data is never registered, recorded into, listed or served in place** (inside an `AgenticCapital/experiment1` folder); released data imported elsewhere is served as described in §7. Any folder inside an
`AgenticCapital/experiment1` folder is refused by `roots add` and `record`, and skipped by discovery under any root.
The guard goes by path name only; Experiment 1's exposure rule still binds data copied anywhere else.

The registry of roots is `~/.baseagent/results-roots.json` (or the file `$BASEAGENT_RESULTS_REGISTRY` names). Only
`roots add`, `roots remove` and `roots select` change it; `remove` forgets a folder and leaves its files alone, and
`select` sets the default folder for new viewers. A browser remembers its own last choice, and the Results page says
when that differs from the registry's default. Root ids are hashes of each machine's paths, so share an experiment by
its folder name and a setting by its id, not by a server link.

## 5. Browse and analyse

```bash
python -m baseagent.analytics.results serve      # then open http://127.0.0.1:8765/
```

The hub says whether the server is running and offers three routes: your results, the examples, and files from your
disk. On the **Results** page you pick a folder (your choice is remembered in this browser), filter, and open an
experiment. The address names both (`results/#root=<folder>&exp=<experiment>`), so Back, reload and a link shared on
the same machine return to the same place (root ids differ between machines; see above). An open experiment shows its summary, its families (each name opens the family; "compare"
adds it to a comparison, with the chosen families listed just below), and its runs (the first 200 on screen; Run
accounting lists and downloads them all). From there you analyse at any level:

- **One run**: its record and how it ended, every reporter over time (one chart each), its outputs and files, and
  links to its family and its trace replay. A "Family (setting)" chooser narrows the run list to one family's runs.
- **One family**: the replications page for that setting (trajectories and band, one value per run, the mean against
  the number of runs), or its seeds replayed side by side. When the data came by link, each dot in "one value per run",
  and each run id in its table, is a link to that run's page. Data opened from your disk has plain dots.
- **Compare families**: tick "compare" beside two or more families, from one experiment or several, and open them
  together. The site nav's "Compare families (n)" counts the chosen families and, with two or more, opens them from any page.
  The page labels each family by the parameters that differ among the compared families, warns when they differ in
  model, steps, code commit, code identity or host, and shows each family's median and band, each family's mean of completed runs (Student
  t interval), and each family's difference from a reference family (Welch interval). These are descriptive: 95%
  each, with no correction for making several comparisons, and no test or verdict. When families come from more than
  one experiment, the page says their code can't be confirmed identical. Every exported table names each family's
  experiment folder, setting id and code commit.
- **A family never spans experiments.** The same setting run in two experiments stays two families, because the code,
  host or time may differ; compare them side by side instead of pooling them.

The server is read-only and listens on 127.0.0.1 only. It serves the pages and, from registered folders, only an
experiment's own `.json`, `.csv` and `.jsonl.gz` files, never through a link or a hidden name. An experiment imported
from Experiment 1 is withheld unless its release verifies, re-checked on every request: the list shows only its name
and folder and why, and its files are refused. A synthetic import names no release, so it is withheld too (the pages'
tests open the synthetic imports as static files). It is not per-user: any local
process or user on the machine can reach 127.0.0.1, so serve only where they may read your results.

## 6. Open the applications without the server

Results, Compare families (from your saved choice) and Versions need the results server; the other pages open a batch
folder or a file directly, from any static server (Compare families also opens from `?f=` links, such as the hub's
example):

```bash
python -m http.server -d analytics -b 127.0.0.1 8000     # then http://127.0.0.1:8000/
```

| Application | What it shows | Opens |
|---|---|---|
| Trace replay | one trace scrubbed step by step, in the model's own time unit (tick or period); from a batch, the seeds of one setting side by side | a trace file, or a batch folder |
| One run | one run's record, every reporter over time, outputs and files | a batch folder |
| One family (replications) | for one setting: each seed's trajectory with a quantile band and a warm-up window; one value per run; the mean against the number of runs (its y-axis fits the means and their bands from the third run on and always holds the mean line; where the first runs' band is wider, it is clipped, the caption says for how many runs, and the table gives it in full) | a batch folder |
| Run accounting | completed, censored and failed runs per setting, with intervals, and the reasons by phase | a batch folder |
| Compare families | two or more families, medians and bands, means, differences from a reference | links from Results (or `?f=` links) |
| Analysis file | the comparisons an analysis file reports, as it states them; computes nothing | a `baseagent-analysis/v1` or `v2` file (draft format) |
| Versions | a folder's experiments by study and lineage, code identities and recorded checks | the results server |
| Conformance | each language port's own verdict and counts | a `baseagent-conformance/v1` file |

**Navigation and words.** The site nav, on every page, has **Overview** (the hub), **Browse** (Results, Compare
families, Versions) and **Open a file** (Analysis file, Conformance, Trace replay). One run, One family and Run accounting
are views of an open experiment, so they are reached from it rather than from the site nav; Trace replay is both (from
an experiment, its seeds side by side; from the nav, one trace file). On each view of an experiment, a context bar at
the top shows:

- a breadcrumb: Results › folder › experiment › family › run, each part a link back up;
- the experiment's views (Summary, One family, One run, Run accounting, Replay seeds, Compare its families), every
  link carrying the open data: Summary opens the experiment in Results (`results/#root=&exp=`, only for data from the
  results server); One family, One run and Replay seeds take `?manifest=` and `&config=` for the family in view; Run
  accounting takes `?manifest=` alone; Compare its families takes one `?f=` per family (shown when there are two or
  more);
- the **Data** line: what is open (the experiment's name, or the folder's or file's name, never a path), the releases
  behind it ("no release" when none), and the code it came from ("code identity <short>", else "commit <short>", else
  "code unknown");
- on long pages, an "On this page" list of their sections.

Data opened from your disk can't follow a link, so the bar names it and says to open the same folder on the other
views; opening it also clears the previous link from the address, so a reload never shows other data under its name.

**The address keeps the pages' choices,** so a reload, or a link shared on the same machine, shows the same view:

| Choice | Parameter |
|---|---|
| family | `?config=` |
| run | `?run=` (on the replay, one run of its family) |
| reporter | `?reporter=` |
| band | `?band=` |
| statistic | `?stat=` |
| warm-up | `?warmup=` |
| reference family | `?ref=` |
| phase | `?phase=` |
| Run accounting's choices | `?count=`, `?show=`, `?excluded=`, `?llm=` |
| the replay's series, time point and speed | `?series=`, `?t=`, `?speed=` |
| Versions' folder | `?root=` |
| the trajectories' average line (median or mean) | `?avg=mean` |
| Show each run, its opacity, and how runs are drawn | `?runs=hidden`, `?opacity=` (10–100), `?runsas=lines` |
| the charts' x-axis and scale | `?x=<reporter>` (time when absent), `?scale=logy`, `logx` or `loglog` |

**Next steps.** Each view of an experiment ends its answer with a "Next steps" bar. The bar holds one filled primary
step (the step most readers take next) and up to three outlined secondary ones:

| View | The primary step |
|---|---|
| Summary | "Open run accounting" when runs did not complete, with a line saying how many; otherwise "Compare its families" or "Open its family" |
| One family | "Compare its families"; with a single family, "Open run accounting" |
| One run | "Replay this run" when a trace was saved, otherwise "Open its family"; for a failed run, "Open run accounting" |
| Run accounting | "Open run" for the first run that did not complete; when every run completed, "Compare its families" or "Open its family" |
| Replay | "Open this family", or "Back to run" from one run's replay |

In tables, a step from one row (a family, a run, an experiment) is a bold link with "›". Plain underlined links appear
only inside sentences and navigation. The experiment's views are a flat strip of tabs, with the current one
underlined. On a narrow screen the strip scrolls; the current tab stays in view, and an edge fades where more tabs lie.

**Pinned settings.** On every page whose settings redraw the charts below (One family, Compare families, Replay, Run
accounting and One run), the settings stay at the top of the window once scrolling would take them out of view, so a
change shows at once in the charts. The bar shows only the settings, with no
line of text above them (a screen reader names it for what it governs), and Replay's bar keeps the current tick. Nothing below jumps when it pins, and a
focused control or an in-page link is never left under it. A bar taller than a third of the window is not pinned (a
phone, 200% zoom, a short window). There, once the settings have scrolled away, a "Settings" button at the top opens
them as a panel over the page, at most half the window high, with focus in its first control; "Close settings" or
Escape closes it and returns focus to the button. Controls beside the one chart they change
(Compare's reference family; Run accounting's "Count as not completed", "Show" and "Share to chart") stay in place, and
Results, Versions, the analysis file and Conformance have no chart settings to pin.

**The x-axis.** On One family, Compare families, One run and Replay, an x-axis choice draws the over-time charts
against time (the default: ticks, or periods) or against any model-level reporter the data declare, and a scale choice
draws them linear, with a log y-axis, a log x-axis, or log on both axes. Nothing is model-specific: the reporters
offered are the ones the experiment's manifest declares (on Replay, the ones the trace records), and on Compare families the ones
every family shares. A reporter declared cumulative also gives a clock, "cumulative <name>", its running total,
listed first; it is offered only when every tick is sampled (`every` = 1), since a running total of samples taken less
often would undercount, and otherwise it is listed as unavailable, with a note under the choice saying why. On Compare
families it is offered only when every family declares it and samples every tick. On Replay it is offered for a batch's traces that carry the count; a lone trace file declares nothing, so there it isn't. The choices sit in the pinned settings, named for what they change ("Trajectories: x-axis" on One
family and Compare families, "Reporter charts: x-axis" on One run), except on Replay, where they sit beside the series
chart. The charts that don't follow them (one value per run, the running mean) say so while either is chosen.
- **Each run's samples** are placed at the chosen reporter's value and joined in time order, so where that reporter
  falls, the line doubles back. Each sample's tooltip still gives its tick or period. On One run, the reporter chosen as
  x has no chart of its own (it would be a diagonal), and a run that doesn't record it is drawn by time, with a note. On
  Replay, the dashed line at the current tick becomes a dark dot on each run where it is at that tick (or at its last
  sample, if it has ended), and the runs' names move from the line ends into those dots' tooltips.
- **Averages and bands at a chosen x** are taken at a common x, never by averaging each run's x and y separately. When
  the chosen reporter moves one way within every run (it never decreases, like a running total, or never increases,
  like a stock drawn down), each run is interpolated linearly to 200 evenly spaced values of it, over the range every
  run reaches, and the statistics are taken there. The caption names the runs that set that range, and the table gives
  the statistics by that reporter. Nothing is invented: where a run has a gap (samples with no value), the band and
  average are left blank at the values inside it, and the caption counts them. The page refuses a band, says why and
  draws the runs alone when:
  - the reporter rises and falls within some runs (the caption says how many), so the runs reach a given value at
    different times and more than once, and no average at a common x exists;
  - some runs have values but none of the reporter to place them at;
  - it stays at one value, or the runs' ranges don't overlap.

  In the band table's place, a note gives the reason, and screen readers announce it as the choice changes.
- **The scale changes only the drawing.** The averages and bands are computed the same way on every scale. A log axis
  can't show zero or below: those samples aren't drawn, the caption counts them on each axis, and the band breaks
  (it is never joined across) where its lower edge is zero or below. A log axis says "(log scale)" in its title.
- **The warm-up** is shaded only when the x-axis is time; otherwise the caption says it isn't. The one value per run
  and the mean against the number of runs don't depend on the x-axis.
- A shared address naming a reporter the data lack falls back to time, and the page says so.

**The average line.** On One family and Compare families, an "Average line" dropdown draws the trajectories' thick
line as the median of the runs at each sample (the default) or their mean. The percentile band stays the same either
way, and the line still stops where the first runs stop. The mean line is over every run sampled at that time, censored
runs included up to their cut-off; the means of one value per run use completed runs only, and the captions say so.
The trajectories' table gives both the median and the mean at every sample.

**Each run against the median and the mean.** One family and Compare families have one "Show each run" toggle and a
"Run opacity" slider in the page's controls panel. They act on every chart on the page that draws individual runs: each
run's line in the trajectories, and its value next to the mean. The toggle shows or hides those marks, and the slider
fades them, so the median, band and mean read against the runs they summarise. The median, band, mean and intervals
always stay. Each caption says whether the runs are shown, and the axes don't change when they are hidden. A third
box, "Runs drawn as", draws the trajectories' runs as points (a dot at each sample, the default) or as lines; above
20,000 dots in a chart, every k-th sample is drawn and the caption says so. Hovering a run's dot or line shows a
tooltip with the run (seed and run id), how it ended, and the nearest sample's time and value, and lights up that whole
run. Hovering a run's dot by the mean shows its run and value. These tooltips are pointer-only, because the runs are too
many to be keyboard stops; the charts' own marks (the median, the means, One family's value dots) stay keyboard
reachable.
- **One family.** Each run's trajectory is drawn under the median and band. In "One value per run", a dashed line
  carries the mean up through the dots (above 400 runs, through the histogram's bars). Hidden dots leave the tab order,
  and the "value per run" table still lists every run. A focused dot is drawn in full whatever the opacity. In "Mean
  against the number of runs", each completed run's value is a dot at its place in seed order, so the mean at k
  averages the dots at 1 to k (the first dot is the first mean). Censored and excluded runs are not in the mean and are
  not drawn; above 400 runs, every k-th is drawn. The table adds the run added at each k and its value.
- **Compare families.** Each family's runs are drawn in a lighter shade of its colour, under its median (with more than
  three families, in each family's own chart; at most 100 runs a family, evenly spaced in seed order).
  Behind each family's mean are its completed runs (filled) and censored runs (hollow, at their value at the cut-off,
  left out of the mean). Failed runs and runs excluded by a rule have no value and are not drawn there. The mean is a
  larger dot with a dark ring, so it never reads as one more run.
- The marks start at full opacity on One family and at 80% on Compare families.

**An address that names something the data doesn't hold** (an experiment, folder, run, family or reporter) gets a
notice under the context bar saying what is shown instead. It goes when the family, run, folder or reporter
chooser changes. **A load error** shows as an alert, which clears at the next change of a choice. A family is named by its settings
(`threshold=0.3, density=0.8`), or "the only setting". A page opened with nothing says what it shows and offers
Results, your disk or an example; once data is open, its file choosers fold into "Open other data". The pages label a
commit "Commit", and add a "Code identity" row (on Compare families, a column) wherever the runs record one. A control
with nothing to choose (one option, or none) is shown as text. The pages use one vocabulary, defined on the hub: an
**experiment** is one recorded batch, a **setting** is one set of parameter values, a **family** is the runs of one
setting (every chooser that picks the family in view is labelled "Family (setting)"), a **reporter** is a value the model records over time,
and a **censored** run stopped early at a step or time limit. Time is in the model's own unit: "period" for data whose
runs say so (a market, an imported study), "tick" otherwise. Period data imported from a study start at period 1, and
the pages say so rather than describe a t = 0 sample.

Each page reads only the files you open, or a same-origin relative `?manifest=`, `?trace=`, `?analysis=`, `?summary=`
(the Conformance page) or `?f=` link (`?config=` and `?run=` pick a family or a run; `?reporter=`, `?band=`,
`?stat=`, `?warmup=` and `?ref=` restore the page's choices) and
the files that manifest lists in its own folder, and checks every listed file against its sha256. It never pools runs
across settings. Means and their Student-t intervals use completed runs only; censored runs are shown apart.
A quantile band stops where the first runs stop; on Compare families, bands include censored runs up to where each was
cut off, while the means use completed runs only, and a family with no completed run shows "n = 0 (k censored)". Every chart has a table and a CSV download, and every interval names
its method. Under 480 px wide, a dot-and-interval chart puts each row's label, in full, on its own line over its row,
with three ticks and a wrapped axis caption. Counts in sentences carry thousands separators ("44,000"). The hub links to examples: a real Schelling batch with one configuration that fails on purpose (one run,
one family, compare families, replay, run accounting), a real market run of the double auction and its seeds replayed,
a synthetic analysis file and a synthetic version-2 file whose numbers are invented, and the committed conformance
evidence.

## 7. Studies, releases, markets and conformance (analytics v2)

**Importing Experiment 1's results.** `python -m baseagent.analytics.adapters.exp1 controls --source controls_vN.json
--root ROOT --release ID [--events]`, or `... t51 --source T51_MODEL_FOLDER --root ROOT --release ID`, writes new
experiments into a registered results root.
- **Controls:** a family is a cell (world, arm, capacity, grid) and a run is one line of the runs file. Each run carries
  the study's 39 measures and its five periods inline, and the manifest keeps the runs in one `runs.jsonl.gz`. The pages
  read that table in one go: a 44,000-run experiment opens in under 5 s (tested).
  If none of the summary's cell keys matches a key built from the runs, the import halts.
- **T51:** one experiment per phase, tier and cohort, and each run carries its LLM call accounting. An imported run is
  "completed" when its result file exists; the study's own exclusions are in its ANALYSIS.json, which this import does
  not read. A run is marked excluded only by its result file's own flags (`fixture: true`, `harness_verified: false`).
- **Turn paths (within-period speed):** `--turn-paths FILE` adds, to each run it names, the gains realized by the end of
  each turn of each period (`baseagent-turn-paths/v2`, which adds each period's trades and stop cause; v1 files are still read; `baseagent/analytics/speed.py`). The file is written by
  `experiments/harness/exp1_turn_paths.py`, in the environment the results were made under: for controls it re-runs each
  seed (no model calls) and requires the recorded trace_sha; for T51 it reads each run's journal and requires the
  journal's stream to match the result's trace_sha. It holds gains only. Like every source file, a release must cover it.
  The import refuses an entry whose trace_sha, period count or final gains disagrees with its run (and, for controls, its
  stop turn: a T51 result records none), or that names no run. The **Within-period speed** page (`speed/`, offered on Compare families when the families' runs carry
  paths) then shows, per family and never pooled: the path by turn, turns to 50/80/90% of the final gains, the share
  of periods reaching a share of the maximum gains, time-weighted efficiency and delay loss, and period 1 against the
  later periods within each run. It is descriptive: the methods follow agenticStats' within-period-speed plan, not yet
  validated there.
- **What it refuses:**
  - any source file that a verified release doesn't cover. Synthetic shapes are exempt only when they lie in
    `analytics/fixtures/exp1-shapes/` and are listed, with their sha256, in `analytics/fixtures/index.json`;
  - a results root inside the repository, unless gitignored (`analytics/fixtures/` takes synthetic imports only);
  - any key it doesn't know. Nothing is written in that case.

**Default results.** `baseagent/analytics/catalogs/default-results.json` lists the results the app offers by default
(Experiment 1: the final v22 control record and the five T51 models with an analysis), as repository-relative sources,
each with its adapter. `python -m baseagent.analytics.defaults sync [--events]` imports each entry straight from the
repository into `~/.baseagent/results/defaults` (or `--root`), registered as `defaults` (under its folder name if that label is taken) and selected the first time;
so **Open your results** opens it.
- It goes through the same adapters and gates: an entry no single verified release fully covers is reported as not
  released and skipped, and the others go on; one whose files are split across two releases is refused.
- An entry already imported from the same bytes is not imported again (the root's `.defaults-state.json`). A changed
  source is imported again; the earlier experiments are kept, and each new one's `supersedes` names the one it replaces
  (the **Versions** page follows these links).
- Each import records the code that made it in `source.importer`: the package version, a sha256 over the importer's
  module closure and the measure dictionary (provenance), and a narrower `format_sha256` over the files that decide
  the mapping. It shows edits to those files on disk, not edits made only in memory. When `format_sha256` has changed
  since an entry was imported, `sync` and `list` say so and nothing is imported; `sync --reimport ID` imports it anew
  (the earlier experiments are kept and superseded, nothing is deleted). Re-importing adds copies, so use it when the
  change matters to you, not routinely.
- `sync --dry-run` checks every entry without importing and exits 1 unless all are clean. It lists unknown keys as key
  paths (file names, line numbers and bracketed names masked) with how many files each occurs in. For T51 entries it
  lists every unknown key; for a control record a value refusal stops that entry's check, and is printed with its
  quoted values masked. Use it before a first sync, after a pull, and before announcing a release
  (`references/releases/README.md`, step 4). It reads the same files `sync` reads.
- `defaults list` shows the entries and what is imported, reading no source file. `defaults release-files [--only ID
  ...] [--events]` prints the `files` list (path and sha256) a release record needs for those entries.
- A later experiment follows the same path: an adapter in `defaults.ADAPTERS` and its rows in the catalogue.

**Releases.** Imported Experiment 1 data is usable only while a release record in `references/releases/<id>.json` is in
force. The operator writes the record, naming the Experiment 1 investigators as releasers with date and channel, every file with its
sha256, and the terms, and signs it with the pinned key. The record must also be unexpired and unrevoked.
<!-- source: the releasers are John and Kevin -->
- An agent can neither write nor sign one.
- Check a record with `python -m baseagent.analytics.releases check <id>`.
- The server re-checks the release on every request for imported files.
- Every page showing released data carries a banner naming every release behind the data on the page (two families
  from two releases name both), each with its own terms (a verified release always states them). The Analysis file page
  shows the banner when a source of the analysis file names a release; the file carries the release's id, not its
  terms, so there the banner reads "Release X states no terms; treat it as collaborators only, not for publication."
  rather than guess them.
- `references/releases/README.md` describes the operator's steps.

**Phases, exclusions and LLM calls.**
- **Phases.** When runs span several phases (pilot, confirmatory, ...), the family pages compare or pool runs only within
  one chosen phase, and say so.
- **Exclusions.** Runs excluded by a rule are listed with the rule and reason. They are left out of means and rates
  unless you choose to count them.
- **LLM calls.** When runs carry LLM call accounting, Run accounting shows each of the study's fields under its own name,
  as a share of attempts, with n, the runs behind each count, and a Wilson interval; `usable` and `no_quote` are shown
  as counts only, because no field states their denominator. Attempts within a run are not
  independent, so the page says the interval is too narrow; the runs are the independent units. Infrastructure
  failures are kept apart from replies, and "unusable replies" is never derived. Cost is shown per setting; a total
  is labelled an accounting sum across the settings counted, not a comparison, and says how many of the counted runs
  have a recorded cost ("…: $0.1284, from the 6 of 6 runs with a recorded cost.").

**Markets.** `--spec models.analytics_specs:CDA` runs the double-auction market (plain ZI-C, ZI-U, TAKE, ZIP, GD),
one period per step. Replay and One run then show:
- prices by period against the competitive price and interval (the mean trade price as dots joined by a thin line);
- every quote and trade; quotes come from the traders' price menus, so rows of quotes sit at the menu's ends
  (`c_min` and `v_max`): those are the market's bounds, and the chart pads its axis so nothing is cut off;
- the book (at most one quote per side in this market), with its own bid/ask legend and labelled lines.

Each has a table. The 39 run measures and 13 period fields are defined in
`baseagent/analytics/dictionaries/cda-measures.json`, from the specifications only. Four are marked "undefined in spec"
rather than guessed.

**Provenance and versions.** A spec may list its code files (`code_files`). Each run then records `code.files`
{path: sha256} and `code.identity`. The Versions page (served by `results serve`):
- groups a folder's experiments by `--study`;
- follows `--supersedes` from oldest to newest, and says whether the code identity changed;
- shows recorded determinism and regression checks verbatim;
- flags links to experiments missing from the folder.

**Analysis file page, version 2 (DRAFT).** The page also opens `baseagent-analysis/v2`:
- each comparison may list several intervals, each with its kind (in code style, with a plain-words label) and level
  ("level not stated" when the file gives none);
- a directional interval (a kind whose name contains "directional") that doesn't contain the file's estimate is
  marked "As written: the estimate lies outside this interval." Equivalence and other intervals are never marked. This
  displays the file; it is not a verdict;
- comparisons the file ranks neither primary nor secondary are grouped under "Comparisons the file does not rank as
  primary or secondary";
- a comparison with no estimate and no interval gets no chart caption, only "The file reports no estimate and no
  interval for <id>.";
- `details` and `qualifiers` are shown as written.

`python -m baseagent.analytics.adapters.exp1_analysis FILE --out OUT.json --release ID` converts an
`ANALYSIS.json`-shaped file under the importer's gates (a verified release, or a listed synthetic fixture; `--out`
outside the repository unless gitignored). It halts on any key it doesn't know.

**Conformance.** `python -m baseagent.analytics.adapters.conformance --out FILE` summarises
the seven cleared files `experiments/harness/evidence/cda_v15_port_*_2026-10-13.json`, pinned by sha256, and nothing
else, for the Conformance page; the summary is checked against its schema before it is written. The page shows each
language port's own verdict and counts and computes none.

**Large families.** The one-family page draws at most 200 run lines, evenly spaced in seed order. The band, median
and means use every run, and the caption says so. Above 400 runs, one value per run becomes a histogram, with completed
runs filled and censored or excluded runs stacked on top as outlines (the caption says so). On screen,
tables show their first 1,000 rows; their CSV has every row.

## 8. Check the applications

```bash
node analytics/tests/check_data.mjs                               # statistics vs numpy/scipy; fixture hashes
AXE_PATH=/path/to/axe.min.js node analytics/tests/e2e.mjs        # Playwright over HTTP, both themes, 320–1280 px
AXE_PATH=/path/to/axe.min.js node analytics/tests/mutations.mjs  # the e2e harness must catch every listed breakage
python3 analytics/make_fixtures.py                                # regenerate the examples after a format change
```

The counts as of the last run (2026-10-30) are in report 06 §12.

## Not built yet

The authority view, parameter-sweep and sensitivity views, the performance view, and runs of the native ports through
the batch runner. Report 06 §9 and §12 give the order and what is built.

The over-time charts' axis titles don't carry units yet: an axis reads "cumulative exchanges" or "population", not
"cumulative exchanges (units)" or "population (agents)", although the x-axis choice lists the manifest's units (UX-604,
deferred from the 4 November 2026 Replay audit).
