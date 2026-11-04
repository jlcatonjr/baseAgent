// One execution: the run record, every model-level reporter over time (one small chart each, never two measures on
// one axis), the final outputs and the files, with next steps to the run's family, its trace replay or run accounting.
import { configLabels, experimentName, openManifest, parseJSON, projectTrace, queryParam, readListed, runTable, UrlSource } from "../lib/load.js";
import { lineChart } from "../lib/charts.js";
import { contextBar, syncAddress, viewHref } from "../lib/context.js";
import { axisControls, pageContents, substituted, badge, codeOf, dataLine, el, fitChoice, fmt, initHeader, keepFocus, nextSteps, onResize, openPanel, plural, showRelease, status, tableTwin, wallTime } from "../lib/ui.js";
import { clockCover, clockNote, clockRefused, logNote, pairPoints, xChoices, xColumn } from "../lib/xaxis.js";
import { isMarketPortrayal, isMarketTrace, referenceOf, renderMarket } from "../replay/market.js";

const $ = (id) => document.getElementById(id);
const state = { m: null, source: null, url: null, run: null, table: null };

initHeader();
// the pinned settings say what they govern (UX-301)
document.querySelector("[data-pin]").pinLabel = () => `Every chart below shows run ${$("run").value}`;
// The charts' x-axis and scale (Jim, 2026-11-02): time, or any model-level reporter; in the pinned settings.
const axis = axisControls(document.querySelector("[data-pin]"), { what: "Reporter charts", sync: (p) => state.url && syncAddress(p), onChange: () => state.table && keepFocus(drawSeries) });
openPanel($("open"), { kinds: ["folder"], params: ["manifest"], statusNode: $("status"), onOpen, what: "one run of an experiment: its record, how it ended, and every value it recorded over time",
  example: "index.html?manifest=../fixtures/schelling-sweep/manifest.json&run=r09" });
$("run").addEventListener("change", () => showRun($("run").value).catch((e) => status($("status"), e.message, "error")));
// The family chooser narrows the run list to one family's runs (UX-020: a list of 44,000 runs is no choice).
$("run-config").addEventListener("change", () => {
  fillRuns($("run-config").value);
  showRun($("run").value).catch((e) => status($("status"), e.message, "error"));
});
onResize($("series"), () => state.table && drawSeries());
onResize($("market"), () => state.market && state.trace &&
  renderMarket($("market"), { label: `Run ${state.run.run_id}`, trace: state.trace, reference: state.reference, file: state.run.run_id }));

async function onOpen({ source, rel, label, name }) {
  state.source = source;
  state.url = source instanceof UrlSource ? label : null;   // disk data has no address (UX-214)
  state.market = isMarketPortrayal(parseJSON(await source.bytes(rel), rel));   // the declaration's portrayal (C1)
  state.m = await openManifest(source, rel);
  const { labels } = configLabels(state.m.configs);
  state.labels = labels;
  showRelease(state.m);
  $("run-config").replaceChildren(...state.m.configs.map((c) => el("option", { value: c.config_id, text: labels.get(c.config_id) })));
  fitChoice($("run-config"));
  const want = state.m.runs.find((r) => r.run_id === queryParam("run"));
  const cfg = want?.config_id ?? (state.m.configs.some((c) => c.config_id === queryParam("config")) ? queryParam("config") : state.m.runs[0].config_id);
  fillRuns(cfg);
  state.exp = state.url ? (await experimentName(state.url)).name : name;
  const askedRun = queryParam("run"), askedCfg = queryParam("config");
  const unit = state.m.runs.some((r) => r.time_unit === "period") || state.market ? "period" : "tick";
  const choices = xChoices(state.m.reporters, state.m.design.every, { timeWord: unit });
  const askedX = axis.setOptions(choices, unit);
  substituted([askedRun && !want ? `There is no run ${askedRun} in ${state.exp}; showing run ${$("run").value}.`
    : !askedRun && askedCfg && cfg !== askedCfg ? `There is no family ${askedCfg} in ${state.exp}; showing ${labels.get(cfg)}.` : null,
  askedX ? `${clockRefused(choices, askedX) ?? `${state.exp} records no reporter "${askedX}" to use as the x-axis`}; showing ${unit}s.` : null].filter(Boolean).join(" ") || null);
  await showRun(want ? want.run_id : $("run").value);
  dataLine(state.exp, codeOf(state.m));
  status($("status"), `Opened ${state.exp}: ${plural(state.m.runs.length, "run")} of ${state.m.model}.`);
}

function fillRuns(config) {
  $("run-config").value = config;
  $("run").replaceChildren(...state.m.runs.filter((r) => r.config_id === config)
    .map((r) => el("option", { value: r.run_id, text: `${r.run_id}: seed ${r.seed} (${r.status})` })));
  fitChoice($("run"));
}

async function showRun(id) {
  const r = state.m.runs.find((x) => x.run_id === id);
  state.run = r;
  $("run").value = id;
  for (const p of ["view", "series-panel", "out-panel"]) $(p).hidden = false;
  $("run-h").textContent = `Run ${r.run_id}: ${state.labels.get(r.config_id)}, seed ${r.seed}`;
  await contextBar({ view: "run", url: state.url, name: state.exp ?? "experiment", configs: state.m.configs, config: r.config_id,
    configLabel: state.labels.get(r.config_id), run: r.run_id, runs: state.m.runs });
  if (state.url) syncAddress({ config: r.config_id, run: r.run_id });
  const notes = [];
  if (r.status === "failed") notes.push(`This run failed: ${r.reason}${r.error ? ` (${r.error.type}: ${r.error.message}${r.error.where ? `, ${r.error.where}` : ""})` : ""}. Its samples before the failure are shown.`);
  if (r.status === "censored") notes.push(`This run was cut short: ${r.reason}. Its last values are where it stopped, not its outcome.`);
  $("notices").replaceChildren(...notes.map((t) => el("p", { class: "notice", text: t })));
  const st = el("dd", {}, badge(r.status), ` ${r.reason}`);
  const kv = [["Model", state.m.model], ["Setting", Object.entries(r.params).map(([k, v]) => `${k} = ${v}`).join(", ") || "defaults"],
    ["Seed", String(r.seed)], [r.time_unit === "period" || state.market ? "Periods" : "Steps", `${r.steps_done} of ${r.steps_requested}`], ["Wall time", wallTime(r.wall_s)],
    ["Port", r.port], ["Commit", r.commit ?? "unknown"],
    // The Data line names a code identity when the runs record one (UX-103), so the record gives it too.
    ...(state.m.runs.some((x) => x.code_identity) ? [["Code identity", r.code_identity ?? "not recorded"]] : []),
    ["Host (hashed id)", r.host_id ?? "unknown"]];
  $("record").replaceChildren(el("dt", { text: "Status" }), st, ...kv.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  drawNext(r);
  state.table = await runTable(state.source, r);
  drawSeries();
  drawOutputs();
  await drawMarket(r);
  pageContents();
}

// The next steps (path map §2, One run), in place of the old "its family · replay its trace" line: replay the run when it
// saved a trace, else open its family; a failed run leads to run accounting, and a censored one offers it. The replay
// opens this run within its experiment, so its family, status and record stay in view (UX-215). Data from disk has no
// address to follow, so it gets no bar (UX-214).
function drawNext(r) {
  if (!state.url) { nextSteps($("next"), {}); return; }
  const family = { text: "Open its family", href: viewHref("ensemble", state.url, r.config_id), id: "open-family" };
  const accounting = { text: "Open run accounting", href: viewHref("accounting", state.url), id: "open-accounting" };
  const replay = r.files.trace ? { text: "Replay this run", href: `${viewHref("replay", state.url, r.config_id)}&run=${encodeURIComponent(r.run_id)}`, id: "replay-run" } : null;
  const steps = r.status === "failed" ? { primary: accounting, secondary: [family] }
    : r.status === "censored" ? { primary: replay ?? family, secondary: [replay ? family : null, accounting] }
    : { primary: replay ?? family, secondary: [replay ? family : null] };
  nextSteps($("next"), steps);
}

function drawSeries() {
  const box = $("series");
  box.replaceChildren();
  const tab = state.table;
  if (!tab || !tab.rows.length) {
    box.append(el("p", { class: "empty-state", text: "This run recorded no model-level samples." }));
    $("series-cap").textContent = "";
    return;
  }
  const t = tab.rows.map((r) => r[0]);
  const period = state.run.time_unit === "period" || tab.time_unit === "period" || state.market;
  // t = 0 is described only when the table has it: period data imported from a study start at period 1 (UX-006). A
  // t = 0 row with no values (a market's period 0) is said to have none, not described as a sample (UX-110).
  const U = period ? "period" : "tick";
  const empty0 = t[0] === 0 && tab.rows[0].slice(1).every((v) => !Number.isFinite(v));
  const start = t[0] !== 0 ? `(${U} data start at ${U} ${t[0]})`
    : empty0 ? `(${U} 0 has no values; it is before the first ${period ? "period" : "step"})` : `(t = 0 is before the first ${period ? "period" : "step"})`;
  // the x-axis: time, or a reporter chosen as x (lib/xaxis.js), each sample placed at that reporter's value
  const ax = axis.state, xName = ax.x;
  const xs = xName ? xColumn(tab, xName) : null;
  const byTime = !xs;
  // a reporter chosen as x that this run doesn't record: time, said so (UX-012)
  const lacks = xName && !xs ? ` Run ${state.run.run_id} records no ${xName}; its charts are by ${U}.` : "";
  const gaps = xs ? clockNote([clockCover(tab, xName)], xName, { timeWord: U }) : "";   // UX-401, UX-501
  const X = byTime ? U : xName;
  $("series-h").textContent = byTime ? "Every reporter over time" : `Every reporter against ${xName}`;
  const each = byTime ? "One chart per reporter, each on its own scale."
    : `One chart per other reporter against ${xName}, each on its own y scale, its samples joined in time order (a line whose ${xName} falls doubles back).`;
  $("series-cap").textContent = (period
    ? `${plural(t.length, "sample")} from ${period ? "period" : "t ="} ${t[0]} to ${t[t.length - 1]}, taken at the end of each period ` +
      `${start}. ${each}`
    : `${plural(t.length, "sample")} from t = ${t[0]} to t = ${t[t.length - 1]}, taken after each step ` +
      `${start}. ${each}`) + lacks + (gaps ? ` ${gaps}` : "") + (ax.value !== "linear" ? ` Scale: ${ax.label}.` : "");
  // Lay every figure out first, then draw, so each chart is measured at its final width in the grid.
  const figs = [];
  tab.columns.slice(1).forEach((name, i) => {
    const y = tab.rows.map((r) => (Number.isFinite(r[i + 1]) ? r[i + 1] : null));
    if (!y.some((v) => v !== null) || (!byTime && name === xName)) return;
    const fig = el("figure", {}, el("div", { class: "chart" }));
    box.append(fig);
    figs.push({ fig, name, y, unit: tab.units[i + 1] });
  });
  const tOf = (v) => (period ? `period ${v}` : `t = ${v}`);
  for (const { fig, name, y, unit } of figs) {
    const pp = pairPoints(t, xs ?? t, y, { logX: ax.logX, logY: ax.logY });
    const line = byTime ? { name, t, y } : { name, t: pp.pts.map((q) => q[0]), y: pp.pts.map((q) => q[1]) };
    const drawn = lineChart(fig.firstChild, { lines: [line], yLabel: unit ? `${name} (${unit})` : name, height: 200, xLabel: byTime ? (period ? "period" : "tick") : X,
      xInteger: byTime, logX: ax.logX, logY: ax.logY,
      // each sample's time, whatever the x-axis
      tip: (l, j) => (byTime ? [name, tOf(l.t[j]), fmt(l.y[j])] : [name, tOf(pp.pts[j][2]), `${xName} ${fmt(pp.pts[j][0])}`, fmt(pp.pts[j][1])]) });
    if (byTime && t[0] === 0 && y[0] === null) fig.append(el("figcaption", { text: `${period ? "Period" : "Tick"} 0 has no value for this reporter.` }));
    const off = logNote({ x: pp.dropped.nonPositiveX, y: pp.dropped.nonPositiveY }, X, name);
    if (off) fig.append(el("figcaption", { text: off }));
    fig.append(tableTwin({ caption: byTime ? `${name} by ${period ? "period" : "tick"}` : `${name} by ${xName}`, columns: [period ? "period" : "t", ...(byTime ? [] : [xName]), name],
      rows: t.map((v, j) => [v, ...(byTime ? [] : [xs[j]]), y[j]]), numeric: byTime ? [0, 1] : [0, 1, 2], filename: `${state.run.run_id}-${name}.csv` }));
  }
}

function drawOutputs() {
  const r = state.run;
  const out = Object.entries(r.outputs);
  const files = Object.entries(r.files).map(([k, f]) => [k, f.path, f.bytes, f.sha256.slice(0, 16) + "…"]);
  $("outputs").replaceChildren(
    tableTwin({ caption: "files of this run (each checked against its sha256 when opened)", columns: ["file", "path", "bytes", "sha256"], rows: files, numeric: [2], filename: `${r.run_id}-files.csv` }),
    ...(out.length ? [tableTwin({ caption: "final outputs (the last sample)", columns: ["reporter", "value"], rows: out, numeric: [1], filename: `${r.run_id}-outputs.csv` })] : []));
}

// The market portrayal (metaplan P6): this run's prices, quotes, trades and book, from its trace (checked against its
// sha256) and its reference values.
async function drawMarket(r) {
  const panel = $("market-panel");
  state.trace = null;
  if (!state.market) { panel.hidden = true; return; }
  panel.hidden = false;
  if (!r.files.trace) {
    $("market").replaceChildren(el("p", { class: "empty-state", text: `Run ${r.run_id} has no trace, so its market can't be drawn (${r.status}: ${r.reason}).` }));
    return;
  }
  const raw = await readListed(state.source, r.files.trace, r.run_id);
  const tr = projectTrace(raw, r.files.trace.path);
  if (!isMarketTrace(tr)) {
    $("market").replaceChildren(el("p", { class: "empty-state", text: `Run ${r.run_id}'s trace has no priced quotes and trades.` }));
    return;
  }
  state.trace = tr;
  state.reference = referenceOf(r.reference, raw);
  renderMarket($("market"), { label: `Run ${r.run_id}`, trace: tr, reference: state.reference, file: r.run_id });
}
