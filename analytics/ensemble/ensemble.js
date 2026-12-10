// M1 replication and ensemble explorer (report 06 §6.2): per-seed trajectories with a quantile band, one value per
// run, and the mean against the number of runs. One configuration at a time: nothing is pooled across them.
// Metaplan P5: nor across phases. When a configuration's runs span several phases, the page says so and shows one
// phase at a time. Runs excluded by a rule stay listed but are left out of the band, the median and the means.
import { configLabels, openManifest, queryParam, runTable, UrlSource } from "../lib/load.js";
import { contextBar, syncAddress, viewHref } from "../lib/context.js";
import { lineChart } from "../lib/charts.js";
import { bandByTick, MEAN_CI_METHOD, meanCI, runningMean, runStatistic } from "../lib/stats.js";
import { axisControls, bindTip, substituted, codeOf, cssVar, dataLine, el, fitChoice, fmt, initHeader, keepFocus, nextSteps, onResize, openPanel, plural, runMarks, showRelease, status, tableTwin } from "../lib/ui.js";
import { bandAtX, clockCover, clockNote, clockRefused, logNote, pairPoints, sameOnEveryScale, sumDropped, xChoices, xColumn, xReason } from "../lib/xaxis.js";

const d3 = window.d3;
const $ = (id) => document.getElementById(id);
const MAX_LINES = 200;   // thin run lines drawn at most (band and median always use every run)
const MAX_DOTS = 400;    // above this many runs, one value per run is a histogram instead of dots
const state = { m: null, source: null, tables: new Map(), config: null, reporter: null, phase: null };
const NO_PHASE = "(no phase recorded)";
const phaseOf = (r) => r.phase ?? NO_PHASE;

initHeader();
// the pinned settings say what they govern (UX-301)
document.querySelector("[data-pin]").pinLabel = () => `Settings for every chart below: ${$("config").selectedOptions[0]?.textContent ?? ""}`;
// Show each run, and how strongly (Jim, 2026-11-02): one control for every chart on the page, so each run's line and
// value read against the median, band and mean. The captions say what is on screen (UX-283), so they are rebuilt when
// the runs are shown or hidden.
const marks = runMarks($("runs-ctl"), $("main"), { sync: (p) => state.url && syncAddress(p), onStyle: () => state.m && keepFocus(render),
  note: "Applies to every chart on this page: each run in the trajectories (as points or lines), its dot in one value per run, and its value by the running mean.",
  onApply: (st) => {
    if (state.trajCap) $("traj-cap").textContent = state.trajCap(st.shown);
    if (state.distCap) $("dist-cap").textContent = state.distCap(st.shown);
    if (state.runCap) $("running-cap").textContent = state.runCap(st.shown);
  } });
// The trajectories' x-axis and scale (Jim, 2026-11-02): time, or any model-level reporter; in the pinned settings.
const axis = axisControls(document.querySelector("[data-pin] .controls"), { what: "Trajectories", sync: (p) => state.url && syncAddress(p), onChange: () => state.m && keepFocus(render) });
openPanel($("open"), { kinds: ["folder"], params: ["manifest"], statusNode: $("status"), onOpen,
  what: "one family (the runs of one setting): each seed's trajectory with a band, one value per run, and the mean against the number of runs",
  example: "index.html?manifest=../fixtures/schelling-sweep/manifest.json" });

async function onOpen({ source, rel, label, name }) {
  state.source = source;
  state.url = source instanceof UrlSource ? label : null;
  state.name = name;
  state.m = await openManifest(source, rel);
  state.tables.clear();
  const reps = state.m.reporters.filter((r) => r.level === "model");
  // Runs measured by period (a study's import, a market) carry their own run-level measures: start from those.
  if (state.m.runs.some((r) => r.time_unit === "period" && Object.keys(r.outputs).length)) $("stat").value = "recorded";
  if (!reps.length) throw new Error("this batch declares no model-level reporters");
  let fromFiles = 0;
  for (const r of state.m.runs) {
    const tab = await runTable(source, r);
    if (tab) state.tables.set(r.run_id, tab);
    if (tab && r.files.model_table_json) fromFiles++;
  }
  showRelease(state.m);
  dataLine(name, codeOf(state.m));
  // The model's own time unit (UX-005): "period" when the runs say so, else "tick".
  state.unit = state.m.runs.some((r) => r.time_unit === "period") || [...state.tables.values()].some((t) => t.time_unit === "period") ? "period" : "tick";
  $("warmup-unit").textContent = state.unit;
  const { labels } = configLabels(state.m.configs);
  $("config").replaceChildren(...state.m.configs.map((c) => el("option", { value: c.config_id, text: labels.get(c.config_id) })));
  $("reporter").replaceChildren(...reps.map((r) => el("option", { value: r.name, text: r.unit ? `${r.name} (${r.unit})` : r.name })));
  fitChoice($("config"));
  fitChoice($("reporter"));
  const choices = xChoices(state.m.reporters, state.m.design.every, { timeWord: state.unit });
  const askedX = axis.setOptions(choices, state.unit);
  $("warmup").value = state.m.warmup ?? 0;
  const want = queryParam("config");   // a family chosen on the Results page
  state.config = state.m.configs.some((c) => c.config_id === want) ? want : state.m.configs[0].config_id;
  $("config").value = state.config;
  // A shared link's choices (UX-037), each used only when it names one of this page's options.
  const pick = (id, v) => { if (v !== null && [...$(id).options].some((o) => o.value === v)) $(id).value = v; };
  pick("reporter", queryParam("reporter"));
  state.phase = queryParam("phase");   // kept only when it names one of the family's phases (render checks)
  pick("band", queryParam("band"));
  pick("avg", queryParam("avg"));
  pick("stat", queryParam("stat"));
  if (/^\d+$/.test(queryParam("warmup") ?? "")) $("warmup").value = queryParam("warmup");
  state.reporter = $("reporter").value || reps[0].name;
  const askedRep = queryParam("reporter");
  substituted([want && want !== state.config ? `There is no family ${want} in ${name}; showing ${labels.get(state.config)}.` : null,
    askedRep && askedRep !== $("reporter").value ? `${name} records no reporter "${askedRep}"; showing ${state.reporter}.` : null,
    askedX ? `${clockRefused(choices, askedX) ?? `${name} records no reporter "${askedX}" to use as the x-axis`}; showing ${state.unit}s.` : null].filter(Boolean).join(" ") || null);
  for (const id of ["view", "traj-panel", "lower"]) $(id).hidden = false;
  status($("status"), `Opened ${name}: ${plural(state.m.runs.length, "run")} of ${state.m.model}, ` +
    (fromFiles ? `${plural(fromFiles, "table file")} read and their hashes checked` : "") +
    (fromFiles && state.tables.size > fromFiles ? "; " : "") +
    (state.tables.size > fromFiles ? `${fmt(state.tables.size - fromFiles, 4, true)} runs' periods read from the hash-checked runs table` : "") + ".");
  drawContext();
  render();
}

// The bar names the family in view, and the address keeps it (UX-002, UX-007).
function drawContext() {
  const { labels } = configLabels(state.m.configs);
  contextBar({ view: "ensemble", url: state.url, name: state.name, configs: state.m.configs, config: state.config, configLabel: labels.get(state.config), runs: state.m.runs });
  if (state.url) syncAddress({ config: state.config, reporter: state.reporter, band: $("band").value, stat: $("stat").value, warmup: $("warmup").value,
    avg: $("avg").value === "median" ? null : $("avg").value });
}

// The next steps, after the trajectories (path map §2, One family): compare the families when there are two or more,
// else see how the runs ended; replay only a family with a saved trace, and run accounting as a second step only when
// this family has runs that did not complete. Data from disk has no address to follow, so it gets no bar.
function drawNext(cfgRuns) {
  if (!state.url) { nextSteps($("next"), {}); return; }
  const m = state.m;
  const compare = m.configs.length > 1 ? { text: "Compare its families", href: viewHref("families", state.url, null, m.configs), id: "compare-families" } : null;
  const accounting = { text: "Open run accounting", href: viewHref("accounting", state.url), id: "open-accounting" };
  const replay = cfgRuns.some((r) => r.files?.trace) ? { text: "Replay these seeds", href: viewHref("replay", state.url, state.config), id: "replay-seeds" } : null;
  const primary = compare ?? accounting;
  const notDone = cfgRuns.some((r) => r.status !== "completed");
  nextSteps($("next"), { primary, secondary: [replay, notDone && primary !== accounting ? accounting : null] });
}

// A run's address (UX-266: built where every other view link is built), or null for data from disk.
const runAddress = (r) => (state.url ? `${viewHref("run", state.url, r.config_id)}&run=${encodeURIComponent(r.run_id)}` : null);

// The warm-up field redraws as it is typed in ("input"), not on "change", which also fires when it loses focus and
// would redraw under the mark the reader just moved to.
const onControl = () => {
  if (!state.m) return;
  state.config = $("config").value;
  state.reporter = $("reporter").value;
  state.phase = $("phase").value || null;
  drawContext();
  keepFocus(render);
};
for (const id of ["config", "reporter", "band", "stat", "phase", "avg"]) $(id).addEventListener("change", onControl);
$("warmup").addEventListener("input", onControl);
onResize($("traj"), () => state.m && render());

function render() {
  const m = state.m;
  const cfgRuns = m.runs.filter((r) => r.config_id === state.config);
  const phases = [...new Set(cfgRuns.map(phaseOf))].sort();
  if (phases.length > 1) {
    if (!phases.includes(state.phase)) state.phase = phases[0];
    $("phase").replaceChildren(...phases.map((x) => el("option", { value: x, text: `${x} (${plural(cfgRuns.filter((r) => phaseOf(r) === x).length, "run")})` })));
    $("phase").value = state.phase;
  } else {
    state.phase = null;
    $("phase").replaceChildren();
  }
  $("phase-wrap").hidden = phases.length < 2;
  if (state.url) syncAddress({ phase: state.phase });   // the phase in view, or none (UX-220)
  drawNext(cfgRuns);
  const runs = state.phase === null ? cfgRuns : cfgRuns.filter((r) => phaseOf(r) === state.phase);
  const excluded = runs.filter((r) => r.excluded);
  const rep = m.reporters.find((r) => r.name === state.reporter);
  const warmup = Math.max(0, Number($("warmup").value) || 0);
  const p = Number($("band").value) / 100;
  const U = state.unit, Us = `${state.unit}s`;
  const series = [];
  for (const r of runs) {
    const tab = state.tables.get(r.run_id);
    if (!tab) continue;
    const ci = tab.columns.indexOf(state.reporter);
    if (ci < 0) continue;
    series.push({ run: r, t: tab.rows.map((row) => row[0]), y: tab.rows.map((row) => (Number.isFinite(row[ci]) ? row[ci] : null)) });
  }
  const counts = { completed: 0, censored: 0, failed: 0 };
  runs.forEach((r) => counts[r.status]++);
  const notes = [];
  if (counts.failed) notes.push(["warn", `${counts.failed} of ${plural(runs.length, "run")} failed. ` +
    (series.some((s) => s.run.status === "failed") ? "Their samples before the failure are drawn but give no value per run. " : "They have no samples. ") +
    "See run accounting for why."]);
  if (counts.censored) notes.push(["warn", `${counts.censored} of ${plural(runs.length, "run")} were cut short by a limit ` +
    "(censored): their value at the cut-off is not their outcome, so they are drawn hollow and left out of the means."]);
  if (phases.length > 1) notes.unshift(["warn", `This setting's runs come from ${phases.length} phases (${phases.join(", ")}). ` +
    `Runs of different phases are never pooled: every chart and table on this page uses phase ${state.phase} only (${plural(runs.length, "run")}). Choose another phase under Family.`]);
  if (excluded.length) notes.push(["warn", `${plural(excluded.length, "run")} excluded by a rule (${excluded.map((r) => `${r.run_id}: excluded by rule: ${r.excluded.rule}`).join("; ")}) ` +
    `${excluded.length === 1 ? "is" : "are"} drawn as thin lines and listed in the "value per run" table, but left out of the band, the median and the means.`]);
  if (new Set(runs.map((r) => r.commit)).size > 1) notes.push(["warn", "These runs were made from different code commits."]);
  if (new Set(runs.map((r) => r.host_id)).size > 1) notes.push(["info", "These runs ran on more than one kind of host."]);
  $("notices").replaceChildren(...notes.map(([k, t]) => el("p", { class: `notice${k === "info" ? " info" : ""}`, text: t })));
  const cfg = m.configs.find((c) => c.config_id === state.config);
  const kv = [["Model", m.model], ["Parameters", Object.entries(cfg.params).map(([k, v]) => `${k} = ${v}`).join(", ") || "defaults"],
    ["Runs", `${runs.length}: ${counts.completed} completed, ${counts.censored} censored, ${counts.failed} failed` +
      (excluded.length ? `; ${excluded.length} excluded by a rule` : "")],
    ...(phases.length > 1 || cfgRuns.some((r) => r.phase) ? [["Phase", state.phase ?? phases[0]]] : []),
    ["Seeds", runs.map((r) => r.seed).join(", ")], ["Steps requested", String(m.design.steps)],
    ["When sampled", sampledText(series, m.design.every)],
    ["Reporter", rep ? `${rep.name}${rep.unit ? ` (${rep.unit})` : ""}: ${rep.description || "no description declared"}` : ""],
    ["Commit", [...new Set(runs.map((r) => (r.commit ? r.commit.slice(0, 10) : "unknown")))].join(", ")],
    // The Data line names a code identity when the runs record one (UX-103), so the summary gives it too.
    ...(runs.some((r) => r.code_identity) ? [["Code identity", [...new Set(runs.map((r) => (r.code_identity ? r.code_identity.slice(0, 12) : "not recorded")))].join(", ")]] : [])];
  $("summary").replaceChildren(...kv.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));

  // trajectories
  // The x-axis is time, or a reporter chosen as x (lib/xaxis.js): each run's samples are then placed at that reporter's
  // value, and the band and average are taken at a common x, or not drawn when x rises and falls within a run. The
  // statistics never depend on the scale; a log axis only leaves out, when drawing, what it can't draw.
  const ax = axis.state, xName = ax.x, byTime = !xName;
  for (const s of series) {
    const tab = state.tables.get(s.run.run_id);
    const xs = byTime ? s.t : xColumn(tab, xName) ?? [];
    Object.assign(s, pairPoints(s.t, xs, s.y, { logX: ax.logX, logY: ax.logY }));
  }
  // The band and median are drawn only while every run is still sampled: once some runs stop, a band over the rest
  // would describe only the slower runs and read as a trend. At a chosen x, only over the x-range every run covers.
  const kept = series.filter((s) => !s.run.excluded);
  const atX = byTime ? null : bandAtX(kept, [p, 0.5, 1 - p]);
  const allBand = byTime ? bandByTick(kept, [p, 0.5, 1 - p]) : atX.rows;
  const N = kept.filter((s) => s.y.some(Number.isFinite)).length;
  const firstDrop = byTime ? allBand.find((b) => b.n < N) : null;
  const band = firstDrop ? allBand.filter((b) => b.t < firstDrop.t) : allBand;
  const X = byTime ? U : xName;   // the x-axis's name, in captions and tooltips
  // At most MAX_LINES thin lines, evenly spaced through the runs in seed order (the band and median use every run).
  const step = Math.max(1, Math.ceil(series.length / MAX_LINES));
  const drawn = [...series].sort((a, b) => a.run.seed - b.run.seed).filter((_, i) => i % step === 0);
  // as points, each run's samples in a lighter shade of the median's colour (the line colour is too faint for dots)
  const pointColor = d3.interpolateRgb(cssVar("--series-1"), cssVar("--surface-1"))(0.4);
  const style = marks.state.style;
  const tOf = (t) => `${U === "period" ? "period" : "t ="} ${t}`;
  const lines = drawn.map((s) => ({ name: `seed ${s.run.seed}`, t: byTime ? s.t : s.pts.map((q) => q[0]), y: byTime ? s.y : s.pts.map((q) => q[1]),
    color: cssVar("--trace-line"), width: 1.25, marks: false, run: true, pointColor,
    // hovering a run: which run, how it ended, and the sample nearest the pointer (its time, whatever the x-axis)
    runTip: (i) => [`seed ${s.run.seed} (${s.run.run_id})`, s.run.status + (s.run.excluded ? `, excluded by rule: ${s.run.excluded.rule}` : ""),
      ...(byTime ? [tOf(s.t[i]), `${state.reporter} ${fmt(s.y[i])}`] : [tOf(s.pts[i][2]), `${xName} ${fmt(s.pts[i][0])}`, `${state.reporter} ${fmt(s.pts[i][1])}`])] }));
  // the average line: the median (the default) or the mean of the runs at each sample (Jim, 2026-11-02)
  const avg = $("avg").value, avgOf = (b) => (avg === "mean" ? b.mean : b["q0.5"]);
  if (byTime || band.length) lines.push({ name: avg, t: band.map((b) => b.t), y: band.map(avgOf), color: cssVar("--series-1"), width: 2.5 });
  const bandRows = band.map((b) => ({ t: b.t, lo: b[`q${p}`], hi: b[`q${1 - p}`] }));
  const drawnTraj = lineChart($("traj"), { lines, band: bandRows, runStyle: style, warmup: byTime && warmup > 0 ? [0, warmup] : null, xLabel: X, yLabel: state.reporter, height: 300,
    marker: firstDrop && band.length ? { t: firstDrop.t, label: "fewer runs from here" } : null, xInteger: byTime, logX: ax.logX, logY: ax.logY,
    tip: (l, i) => { const b = band[i]; return [byTime ? `t = ${b.t}` : `${xName} ${fmt(b.t)}`, `${avg} ${fmt(avgOf(b))}`, `${Math.round(p * 100)}th–${Math.round((1 - p) * 100)}th: ${fmt(b[`q${p}`])} to ${fmt(b[`q${1 - p}`])}`,
      byTime ? `n = ${b.n} runs at this ${U}` : `n = ${b.n} runs, each interpolated to this ${xName}`]; },
    empty: "No run of this setting has samples of this reporter." });
  const runEvery = drawnTraj?.runEvery ?? 1;
  // what a log axis leaves out, counted over every run's samples, each on one axis (UX-006)
  const logOff = { ...sumDropped(series), band: drawnTraj?.bandOff ?? 0 };
  const runsAre = style === "points" ? "Small dots" : "Thin lines";
  const pct = `${Math.round(p * 100)}th to ${Math.round((1 - p) * 100)}th percentile`;
  const seedOf = (s) => `seed ${s.run.seed}`;
  const noBand = byTime || atX.mode === "grid" ? null : `No ${avg} or band: ${xReason(atX, xName, N)}.`;
  // what the average and band are, at time or at a chosen x
  const summary = byTime
    ? `Thick line: the ${avg} of the ${plural(N, "run")}; band: their ${pct} (linear interpolation). ` + (firstDrop
      ? `Both end at ${U} ${band.length ? band[band.length - 1].t : firstDrop.t}, the last ${U} every run reached; from ${U} ` +
        `${firstDrop.t} not every run has a sample (one has stopped, not started, or skipped it), and a band over the rest would describe only some of them.`
      : `Every run is sampled at every ${U} shown.`)
    : noBand
      ? `${noBand} Each run is joined in time order. Choose ${U} as the x-axis for the ${avg} and band.`
      : `Thick line: the ${avg} of the ${plural(atX.N, "run")} at each ${xName}; band: their ${pct}. Each run is interpolated to ` +
        `${atX.rows.length} values of ${xName}, from ${fmt(atX.range[0])} to ${fmt(atX.range[1])}: the range every run reaches ` +
        (atX.start === atX.end ? `(${seedOf(atX.start)}'s range is the narrowest).` : `(${seedOf(atX.start)} starts highest, ${seedOf(atX.end)} ends lowest).`) +
        (atX.blank ? ` At ${atX.blank} of those values some run has no sample to interpolate from (a gap), so the ${avg} and band are left blank there.` : "") +
        (ax.value !== "linear" ? ` ${sameOnEveryScale(avg)}` : "");
  const goesOn = !byTime && !noBand && kept.some((s) => s.all.some((q) => q[0] < atX.range[0] || q[0] > atX.range[1]));
  const logText = logNote(logOff, X, state.reporter);
  const gaps = byTime ? "" : clockNote(series.map((s) => clockCover(state.tables.get(s.run.run_id), xName)), xName,   // UX-401, UX-501: the runs drawn
    { timeWord: U, band: noBand ? null : avg });
  state.trajCap = (shown) => (shown ? `${runsAre}: each run's ${state.reporter} by ${X}${style === "points" ? ", a dot at each sample" : ""}` +
      (runEvery > 1 ? ` (every ${runEvery}th sample, to keep the chart quick)` : "") + ". " : `Each run's ${style === "points" ? "dots are" : "line is"} hidden (Show each run). `) +
    summary + (shown && (firstDrop || goesOn) ? " The runs go on." : "") +
    (warmup ? (byTime ? ` Shaded: the warm-up, ${Us} 0–${warmup}.` : ` The warm-up (${Us} 0–${warmup}) isn't shaded because the x-axis isn't time; its samples are drawn like the rest.`) : "") +
    (gaps ? ` ${gaps}` : "") + (ax.value !== "linear" ? ` Scale: ${ax.label}.` : "") + (logText ? ` ${logText}` : "") +
    (avg === "mean" && (byTime || band.length) ? ` The mean line is over every run sampled at each ${X}, censored runs included up to their cut-off; the means below use completed runs only.` : "") +
    (shown && drawn.length < series.length ? ` ${runsAre}: ${drawn.length} of the ${series.length} runs, evenly spaced in seed order; the band and ${avg} use every run.` : "");
  $("traj-cap").textContent = state.trajCap(marks.state.shown);
  marks.apply();
  // No band at a chosen x: in the table's place, the reason, announced as the x changes (UX-005).
  if (noBand) $("traj-twin").replaceChildren(el("p", { class: "notice info", role: "status", text: `No band table by ${xName}: ${xReason(atX, xName, N)}. Choose ${U} as the x-axis for one.` }));
  else $("traj-twin").replaceChildren(tableTwin({ caption: `runs sampled, median, band and mean by ${X}`, columns: [byTime ? (U === "period" ? "period" : "t") : xName, byTime ? "runs sampled" : "runs", `q${p}`, "median", `q${1 - p}`, "mean"],
    rows: allBand.map((b) => [b.t, b.n, b[`q${p}`], b["q0.5"], b[`q${1 - p}`], b.mean]), numeric: [0, 1, 2, 3, 4, 5], filename: "band.csv" }));
  // the other charts don't follow the x-axis or scale: their captions say so when either is chosen (UX-004)
  state.axisNote = byTime && ax.value === "linear" ? "" : " The x-axis and scale choices change only the trajectories, not this chart.";

  // one value per run
  const kind = $("stat").value;
  // "recorded": the value the run record itself carries (`outputs`), e.g. a study's run-level measure; else a value
  // computed from the run's samples.
  const per = kind === "recorded"
    ? runs.filter((r) => r.status !== "failed").map((r) => ({ run: r, value: Number.isFinite(r.outputs[state.reporter]) ? r.outputs[state.reporter] : null, t: null }))
    : series.filter((s) => s.run.status !== "failed").map((s) => ({ run: s.run, ...runStatistic(s.t, s.y, kind, warmup) }));
  const valued = per.filter((d) => Number.isFinite(d.value));
  const completed = valued.filter((d) => d.run.status === "completed" && !d.run.excluded);
  const statLabel = kind === "final" ? `${state.reporter} at the run's last sample`
    : kind === "recorded" ? `${state.reporter} as the run record states it` : `mean ${state.reporter} from ${U} ${warmup}`;
  drawDist(valued, statLabel);
  const ci = meanCI(completed.map((d) => d.value));
  const exclValued = valued.filter((d) => d.run.excluded).length;
  const cens = valued.filter((d) => d.run.status === "censored" && !d.run.excluded).length;
  const noValue = per.filter((d) => !Number.isFinite(d.value)).length;
  const lastTs = completed.map((d) => d.t).filter(Number.isFinite);
  const hist = valued.length > MAX_DOTS;
  state.distCap = (shown) => (!shown
    ? `${statLabel}: each run's ${hist ? "histogram bar" : "dot"} is hidden (Show each run); the "value per run" table lists ${state.url ? "and opens " : ""}every run. `
    : hist
      ? `${statLabel}, a histogram of the ${valued.length} runs' values (too many to draw one dot each): each bar is ` +
        "stacked, filled for completed runs, then outlined for censored runs and runs excluded by a rule. "
      : `${statLabel}, one dot per run${cens || exclValued ? ": filled, completed; hollow, censored (the value at the cut-off) or excluded by a rule" : ""}. ` +
        (state.url ? "Each dot opens its run. " : "")) +
    `Bar: the mean of the ${plural(ci.n, "completed run")} with ${MEAN_CI_METHOD}` + (ci.lo === null ? "; it needs at least two." : `; the dashed line carries the mean up${shown ? " through the runs" : ""}.`) +
    (cens ? ` ${plural(cens, "censored run")} left out of the mean.` : "") +
    (exclValued ? ` ${plural(exclValued, "run")} excluded by a rule left out of the mean (drawn hollow).` : "") +
    (state.phase !== null ? ` Phase ${state.phase} only.` : "") +
    (kind === "final" && lastTs.length && Math.min(...lastTs) !== Math.max(...lastTs)
      ? ` Completed runs' last samples fall at ${Us} ${Math.min(...lastTs)}–${Math.max(...lastTs)} (the "last t" column).` : "") +
    (noValue ? ` ${plural(noValue, "run")} ${noValue === 1 ? "has" : "have"} no value: ${kind === "window" ? "they end before the warm-up does" : "no sample"}.` : "") +
    (counts.failed ? ` ${plural(counts.failed, "failed run")} not shown.` : "") + state.axisNote;
  $("dist-cap").textContent = state.distCap(marks.state.shown);
  $("dist-twin").replaceChildren(tableTwin({ caption: "value per run", columns: ["run", "seed", "status", "value", "last t", "phase", "excluded"],
    rows: per.map((d) => [d.run.run_id, d.run.seed, d.run.status, d.value, d.t, phaseOf(d.run), d.run.excluded ? `excluded by rule: ${d.run.excluded.rule}` : ""]),
    numeric: [1, 3, 4], filename: "per-run.csv", link: (row, i) => (i === 0 ? runAddress(per.find((d) => d.run.run_id === row[0]).run) : null) }));

  // mean against the number of completed runs, in seed order
  const ordered = [...completed].sort((a, b) => a.run.seed - b.run.seed);
  const rm = runningMean(ordered.map((d) => d.value));
  const every = Math.max(1, Math.ceil(rm.length / 200));      // at most ~200 drawn points; the table has every k
  const rmDrawn = rm.filter((r, i) => i % every === 0 || i === rm.length - 1);
  // The y-axis fits the means AND their bands from the third run on (UX-007, UX-102): the band over the first one or
  // two runs is wide whatever the data and would flatten everything after it, so only that band is clipped at the
  // axis, and the table gives it in full. The mean line itself always lies inside the plot.
  const settled = rm.filter((r) => r.k >= 3).flatMap((r) => [r.mean, r.lo, r.hi]).filter(Number.isFinite);
  const means = rm.map((r) => r.mean).filter(Number.isFinite);
  // Each completed run's value, a dot at its place in seed order (Jim, 2026-11-02): the mean at k averages the dots at
  // 1 to k. Censored and excluded runs are not in the mean, so they are not drawn. The axis holds every dot.
  const values = ordered.map((d) => d.value);
  const yDomain = settled.length >= 2 ? d3.extent(settled.concat(means, values)) : null;
  const vStep = Math.max(1, Math.ceil(ordered.length / MAX_DOTS));   // at most MAX_DOTS dots, evenly spaced; the table has all
  const valueDots = ordered.map((d, i) => ({ d, k: i + 1 })).filter((q, i) => i % vStep === 0).map(({ d, k }) => ({
    name: `seed ${d.run.seed}`, t: [k], y: [d.value], run: true, marks: false, color: pointColor, pointColor, r: 4,
    runTip: () => [`seed ${d.run.seed} (${d.run.run_id})`, `run ${k} in seed order`, `${state.reporter} ${fmt(d.value)}`,
      `mean of the first ${k}: ${fmt(rm[k - 1].mean)}`] }));
  // The runs whose band is actually clipped: lo or hi outside the axis.
  const off = yDomain === null ? [] : rm.filter((r) => [r.lo, r.hi].some((v) => Number.isFinite(v) && (v < yDomain[0] || v > yDomain[1]))).map((r) => r.k);
  lineChart($("running"), { lines: [...valueDots, { name: "mean", t: rmDrawn.map((r) => r.k), y: rmDrawn.map((r) => r.mean) }], yDomain, runStyle: "points",
    band: rmDrawn.map((r) => ({ t: r.k, lo: r.lo, hi: r.hi })), xLabel: "completed runs (in seed order)", yLabel: `mean ${state.reporter}`,
    tip: (l, i) => [`first ${rmDrawn[i].k} runs`, `mean ${fmt(rmDrawn[i].mean)}`, rmDrawn[i].lo === null ? "no interval below two runs" : `${fmt(rmDrawn[i].lo)} to ${fmt(rmDrawn[i].hi)}`],
    empty: "No completed run has a value to average." });
  state.runCap = (shown) => `The mean of the first k completed runs, with ${MEAN_CI_METHOD}. ` +
    (shown ? `Dots: each completed run's value at its place in seed order, so the mean at k averages the dots at 1 to k (the first dot is the first mean)` +
      (vStep > 1 ? ` (every ${vStep}th run drawn; the table has every run)` : "") + ". " : "Each run's value is hidden (Show each run). ") +
    "The band narrows as runs are added whatever the data; look instead at whether the mean line has settled over the last few runs." +
    (!off.length ? "" : ` The band for the first ${plural(off[off.length - 1], "run")} is wider than the axis; see the table.`) + state.axisNote;
  $("running-cap").textContent = state.runCap(marks.state.shown);
  marks.apply();
  $("running-twin").replaceChildren(tableTwin({ caption: "running mean", columns: ["runs", "mean", "low", "high", "run added", "its value"],
    rows: rm.map((r, i) => [r.k, r.mean, r.lo, r.hi, ordered[i].run.run_id, ordered[i].value]), numeric: [0, 1, 2, 3, 5], filename: "running-mean.csv" }));
}

// When the samples were taken, saying where the data start (UX-006): "t = 0 is before the first step" only when a
// t = 0 sample with a value exists; period data imported from a study start at period 1. A t = 0 row with no value
// for this reporter (a market's period 0) is said to have none, not described as a sample (UX-110).
function sampledText(series, every) {
  const U = state.unit;
  const first = Math.min(...series.flatMap((s) => s.t).filter(Number.isFinite));
  const when = U === "period" ? "at the end of each period" : `after each step, every ${plural(every ?? 1, "tick")}`;
  if (!Number.isFinite(first)) return when;
  if (first !== 0) return `${when}; ${U} data start at ${U} ${first}`;
  const at0 = series.map((s) => s.y[s.t.indexOf(0)]).filter((v) => v !== undefined);
  if (at0.length && at0.every((v) => !Number.isFinite(v))) return `${when}. ${U === "period" ? "Period" : "Tick"} 0 has no value for this reporter.`;
  return `${when}; t = 0 is before the first ${U === "period" ? "period" : "step"}`;
}

function drawDist(valued, label) {
  const node = $("dist");
  const width = Math.max(200, node.clientWidth || 400), height = 170, m = { t: 16, r: 20, b: 40, l: 20 };
  node.replaceChildren();   // emptied after measuring (see svgFor in lib/charts.js)
  if (!valued.length) { node.append(el("p", { class: "empty-state", text: "No run has a value." })); return; }
  const svg = d3.select(node).append("svg").attr("viewBox", `0 0 ${width} ${height}`).attr("width", width).attr("height", height);
  const g = svg.append("g").attr("transform", `translate(${m.l},${m.t})`);
  const iw = width - m.l - m.r, ih = height - m.t - m.b;
  const vals = valued.map((d) => d.value);
  const ci = meanCI(valued.filter((d) => d.run.status === "completed" && !d.run.excluded).map((d) => d.value));
  const x = d3.scaleLinear().domain(d3.extent(vals.concat([ci.lo, ci.hi].filter(Number.isFinite)))).nice().range([0, iw]);
  if (x.domain()[0] === x.domain()[1]) x.domain([x.domain()[0] - 1, x.domain()[0] + 1]);
  g.append("g").attr("class", "axis").attr("transform", `translate(0,${ih})`).call(d3.axisBottom(x).ticks(5));
  g.append("text").attr("x", iw).attr("y", ih + 32).attr("text-anchor", "end").text(label);
  if (valued.length > MAX_DOTS) return drawHistogram(g, x, valued, iw, ih, ci);
  const yDots = ih * 0.4;
  // stack dots that would overlap (a simple beeswarm by sorted order)
  const sorted = [...valued].sort((a, b) => a.value - b.value);
  const placed = [];
  for (const d of sorted) {
    let k = 0;
    while (placed.some((q) => Math.abs(x(q.value) - x(d.value)) < 9 && q.k === k)) k++;
    placed.push({ ...d, k });
  }
  const cy = (d) => yDots - (d.k % 2 ? -1 : 1) * Math.ceil(d.k / 2) * 9;
  const runs = g.append("g").attr("class", "run-marks");   // shown, hidden and faded by the Show each run control
  const nameOf = (d) => `${d.run.run_id}, seed ${d.run.seed}, ${d.run.status}${d.run.excluded ? `, excluded by rule: ${d.run.excluded.rule}` : ""}: ${fmt(d.value)}`;
  const tipOf = (d) => [`${d.run.run_id}, seed ${d.run.seed}`, d.run.status + (d.run.excluded ? `, excluded by rule: ${d.run.excluded.rule}` : ""), fmt(d.value)];
  const circle = (sel) => sel.attr("cx", (d) => x(d.value)).attr("cy", cy).attr("r", 4)
    .attr("fill", (d) => (d.run.status === "censored" || d.run.excluded ? cssVar("--surface-1") : cssVar("--series-1")))
    .attr("stroke", cssVar("--series-1")).attr("stroke-width", 1.5);
  if (state.url) {
    // Data opened by link: each dot is a real link to its run (UX-232, UX-256), so it opens by click or Enter, in a new
    // tab by Ctrl/Cmd-click or middle-click, and can be copied. The anchor carries the name, the mark and the tab stop;
    // the circle inside it is only drawn. Data from disk has no address to open, so its dots stay plain.
    const runHref = (d) => runAddress(d.run);
    const links = runs.selectAll("a.run").data(placed).join("a").attr("class", "run").attr("href", runHref)
      .attr("aria-label", nameOf);
    circle(links.append("circle"));
    bindTip(links, (d) => [...tipOf(d), `open run ${d.run.run_id}`], { hint: "Enter opens the run", role: "link" });
  } else {
    const dots = circle(runs.selectAll("circle.run").data(placed).join("circle").attr("class", "run")).attr("aria-label", nameOf);
    bindTip(dots, tipOf);
  }
  drawCI(g, x, ci, ih);
  marks.apply();
}

function drawCI(g, x, ci, ih) {
  if (ci.lo !== null) {
    const yb = ih * 0.85;
    meanRule(g, x, ci, yb - 24);
    g.append("line").attr("x1", x(ci.lo)).attr("x2", x(ci.hi)).attr("y1", yb).attr("y2", yb).attr("stroke", cssVar("--text-primary")).attr("stroke-width", 2);
    g.append("rect").attr("x", x(ci.mean) - 1.5).attr("y", yb - 6).attr("width", 3).attr("height", 12).attr("fill", cssVar("--text-primary"));
    g.append("text").attr("x", x(ci.mean)).attr("y", yb - 10).attr("text-anchor", "middle").text(`mean of completed, n = ${ci.n}`);
  }
}

// Many runs: a histogram of the values, each bar stacked: completed runs filled at the bottom, censored runs and runs
// excluded by a rule outlined above them (hollow, as the dots draw them), so no bar reads as all completed. The mean of
// completed runs and its interval below. Bars carry tooltips and keyboard focus.
function drawHistogram(g, x, valued, iw, ih, ci) {
  const bins = d3.bin().value((d) => d.value).domain(x.domain()).thresholds(x.ticks(30))(valued).filter((b) => b.length);
  const top = ih * 0.7;
  const y = d3.scaleLinear().domain([0, d3.max(bins, (b) => b.length) || 1]).range([top, 0]);
  const full = (d) => d.run.status === "completed" && !d.run.excluded;
  const parts = bins.flatMap((b) => { const k = b.filter(full).length;
    return [{ b, k, part: "completed", lo: 0, hi: k }, { b, k, part: "censored or excluded", lo: k, hi: b.length }].filter((q) => q.hi > q.lo); });
  const runs = g.append("g").attr("class", "run-marks");
  const bars = runs.selectAll("rect.bin").data(parts).join("rect").attr("class", "bin").attr("data-part", (q) => q.part)
    .attr("x", (q) => x(q.b.x0) + 0.5).attr("width", (q) => Math.max(1, x(q.b.x1) - x(q.b.x0) - 1))
    .attr("y", (q) => y(q.hi)).attr("height", (q) => y(q.lo) - y(q.hi))
    .attr("fill", (q) => (q.part === "completed" ? cssVar("--series-1") : cssVar("--surface-1")))
    .attr("stroke", (q) => (q.part === "completed" ? null : cssVar("--series-1"))).attr("stroke-width", (q) => (q.part === "completed" ? null : 1.5))
    .attr("aria-label", (q) => `${plural(q.hi - q.lo, `${q.part} run`)} from ${fmt(q.b.x0)} to ${fmt(q.b.x1)}`);
  bindTip(bars, (q) => [`${fmt(q.b.x0)} to ${fmt(q.b.x1)}`, plural(q.b.length, "run"), `${q.k} completed`, `${q.b.length - q.k} censored or excluded by a rule`]);
  if (ci.lo !== null) {
    const yb = ih * 0.88;
    meanRule(g, x, ci, yb - 8);
    g.append("line").attr("x1", x(ci.lo)).attr("x2", x(ci.hi)).attr("y1", yb).attr("y2", yb).attr("stroke", cssVar("--text-primary")).attr("stroke-width", 2);
    g.append("rect").attr("x", x(ci.mean) - 1.5).attr("y", yb - 6).attr("width", 3).attr("height", 12).attr("fill", cssVar("--text-primary"));
  }
  runs.append("text").attr("x", iw).attr("y", 10).attr("text-anchor", "end").text(`${valued.length} runs, as a histogram`);
  marks.apply();
}

// The mean as a dashed rule through the runs' marks, drawn over them, so each run's value reads against it directly.
function meanRule(g, x, ci, bottom) {
  g.append("line").attr("class", "mean-rule").attr("x1", x(ci.mean)).attr("x2", x(ci.mean)).attr("y1", 0).attr("y2", bottom)
    .attr("stroke", cssVar("--text-primary")).attr("stroke-width", 1.5).attr("stroke-dasharray", "4 3").attr("aria-hidden", "true");
}
