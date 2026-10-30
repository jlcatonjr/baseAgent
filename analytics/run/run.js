// One execution: the run record, every model-level reporter over time (one small chart each, never two measures on
// one axis), the final outputs and the files, with links to the run's family and its trace replay.
import { configLabels, experimentName, openManifest, parseJSON, projectTrace, queryParam, readListed, runTable } from "../lib/load.js";
import { lineChart } from "../lib/charts.js";
import { badge, codeOf, dataLine, el, fitChoice, fmt, initTheme, onResize, openPanel, plural, showRelease, status, tableTwin, wallTime } from "../lib/ui.js";
import { isMarketPortrayal, isMarketTrace, referenceOf, renderMarket } from "../replay/market.js";

const $ = (id) => document.getElementById(id);
const state = { m: null, source: null, url: null, run: null, table: null };

initTheme($("theme"));
openPanel($("open"), { kinds: ["folder"], params: ["manifest"], statusNode: $("status"), onOpen });
$("run").addEventListener("change", () => showRun($("run").value).catch((e) => status($("status"), e.message, "error")));
onResize($("series"), () => state.table && drawSeries());
onResize($("market"), () => state.market && state.trace &&
  renderMarket($("market"), { label: `Run ${state.run.run_id}`, trace: state.trace, reference: state.reference, file: state.run.run_id }));

async function onOpen({ source, rel, label, name }) {
  state.source = source;
  state.url = queryParam("manifest");
  state.market = isMarketPortrayal(parseJSON(await source.bytes(rel), rel));   // the declaration's portrayal (C1)
  state.m = await openManifest(source, rel);
  const { labels } = configLabels(state.m.configs);
  state.labels = labels;
  showRelease(state.m);
  $("run").replaceChildren(...state.m.runs.map((r) => el("option", { value: r.run_id, text: `${r.run_id}: ${labels.get(r.config_id)}, seed ${r.seed} (${r.status})` })));
  const want = queryParam("run");
  fitChoice($("run"));
  state.exp = state.url ? (await experimentName(state.url)).name : name;
  await showRun(state.m.runs.some((r) => r.run_id === want) ? want : state.m.runs[0].run_id);
  dataLine(state.exp, codeOf(state.m));
  status($("status"), `Opened ${state.exp}: ${plural(state.m.runs.length, "run")} of ${state.m.model}.`);
}

async function showRun(id) {
  const r = state.m.runs.find((x) => x.run_id === id);
  state.run = r;
  $("run").value = id;
  for (const p of ["view", "series-panel", "out-panel"]) $(p).hidden = false;
  $("run-h").textContent = `Run ${r.run_id}: ${state.labels.get(r.config_id)}, seed ${r.seed}`;
  const crumbs = [el("a", { href: "../results/index.html", text: "Results" }), " › ", state.exp ?? "experiment", " › ",
    state.url ? el("a", { href: `../ensemble/index.html?manifest=${encodeURIComponent(state.url)}&config=${r.config_id}`, text: `family ${state.labels.get(r.config_id)}` })
      : `family ${state.labels.get(r.config_id)}`, " › ", `run ${r.run_id}`];
  $("crumbs").replaceChildren(...crumbs);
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
  const q = state.url ? `manifest=${encodeURIComponent(state.url)}&config=${r.config_id}` : null;
  const links = [];
  if (q) links.push(el("a", { href: `../ensemble/index.html?${q}`, text: "its family (replications)" }));
  if (state.url && r.files.trace) {
    const dir = state.url.slice(0, state.url.lastIndexOf("/") + 1);
    links.push(el("a", { href: `../replay/index.html?trace=${encodeURIComponent(dir + r.files.trace.path)}`, text: "replay its trace" }));
  }
  $("links").replaceChildren(...links.flatMap((a, i) => (i ? [" · ", a] : [a])));
  state.table = await runTable(state.source, r);
  drawSeries();
  drawOutputs();
  await drawMarket(r);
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
  $("series-cap").textContent = period
    ? `${plural(t.length, "sample")} from ${period ? "period" : "t ="} ${t[0]} to ${t[t.length - 1]}, taken at the end of each period ` +
      `${start}. One chart per reporter, each on its own scale.`
    : `${plural(t.length, "sample")} from t = ${t[0]} to t = ${t[t.length - 1]}, taken after each step ` +
      `${start}. One chart per reporter, each on its own scale.`;
  // Lay every figure out first, then draw, so each chart is measured at its final width in the grid.
  const figs = [];
  tab.columns.slice(1).forEach((name, i) => {
    const y = tab.rows.map((r) => (Number.isFinite(r[i + 1]) ? r[i + 1] : null));
    if (!y.some((v) => v !== null)) return;
    const fig = el("figure", {}, el("div", { class: "chart" }));
    box.append(fig);
    figs.push({ fig, name, y, unit: tab.units[i + 1] });
  });
  for (const { fig, name, y, unit } of figs) {
    lineChart(fig.firstChild, { lines: [{ name, t, y }], yLabel: unit ? `${name} (${unit})` : name, height: 200, xLabel: period ? "period" : "tick",
      tip: (l, j) => [name, period ? `period ${l.t[j]}` : `t = ${l.t[j]}`, fmt(l.y[j])] });
    if (t[0] === 0 && y[0] === null) fig.append(el("figcaption", { text: `${period ? "Period" : "Tick"} 0 has no value for this reporter.` }));
    fig.append(tableTwin({ caption: `${name} by ${period ? "period" : "tick"}`, columns: [period ? "period" : "t", name], rows: t.map((v, j) => [v, y[j]]), numeric: [0, 1], filename: `${state.run.run_id}-${name}.csv` }));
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
