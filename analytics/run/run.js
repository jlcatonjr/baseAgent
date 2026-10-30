// One execution: the run record, every model-level reporter over time (one small chart each, never two measures on
// one axis), the final outputs and the files, with links to the run's family and its trace replay.
import { configLabels, experimentName, openManifest, projectTable, queryParam, readListed } from "../lib/load.js";
import { lineChart } from "../lib/charts.js";
import { badge, el, fmt, initTheme, onResize, openPanel, plural, status, tableTwin } from "../lib/ui.js";

const $ = (id) => document.getElementById(id);
const state = { m: null, source: null, url: null, run: null, table: null };

initTheme($("theme"));
openPanel($("open"), { kinds: ["folder"], params: ["manifest"], statusNode: $("status"), onOpen });
$("run").addEventListener("change", () => showRun($("run").value).catch((e) => status($("status"), e.message, "error")));
onResize($("series"), () => state.table && drawSeries());

async function onOpen({ source, rel, label }) {
  state.source = source;
  state.url = queryParam("manifest");
  state.m = await openManifest(source, rel);
  const { labels } = configLabels(state.m.configs);
  state.labels = labels;
  $("run").replaceChildren(...state.m.runs.map((r) => el("option", { value: r.run_id, text: `${r.run_id}: ${labels.get(r.config_id)}, seed ${r.seed} (${r.status})` })));
  const want = queryParam("run");
  state.exp = state.url ? (await experimentName(state.url)).name : label;
  await showRun(state.m.runs.some((r) => r.run_id === want) ? want : state.m.runs[0].run_id);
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
    ["Seed", String(r.seed)], ["Steps", `${r.steps_done} of ${r.steps_requested}`], ["Wall time", `${fmt(r.wall_s, 3)} s`],
    ["Port", r.port], ["Code", r.commit ?? "unknown"], ["Kind of host (hashed)", r.host_id ?? "unknown"]];
  $("record").replaceChildren(el("dt", { text: "Status" }), st, ...kv.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  const q = state.url ? `manifest=${encodeURIComponent(state.url)}&config=${r.config_id}` : null;
  const links = [];
  if (q) links.push(el("a", { href: `../ensemble/index.html?${q}`, text: "its family (replications)" }));
  if (state.url && r.files.trace) {
    const dir = state.url.slice(0, state.url.lastIndexOf("/") + 1);
    links.push(el("a", { href: `../replay/index.html?trace=${encodeURIComponent(dir + r.files.trace.path)}`, text: "replay its trace" }));
  }
  $("links").replaceChildren(...links.flatMap((a, i) => (i ? [" · ", a] : [a])));
  state.table = r.files.model_table_json
    ? projectTable(await readListed(state.source, r.files.model_table_json, r.run_id), r.files.model_table_json.path) : null;
  drawSeries();
  drawOutputs();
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
  $("series-cap").textContent = `${plural(t.length, "sample")} from t = ${t[0]} to t = ${t[t.length - 1]}, taken after each step ` +
    "(t = 0 before the first). One chart per reporter, each on its own scale.";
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
    lineChart(fig.firstChild, { lines: [{ name, t, y }], yLabel: unit ? `${name} (${unit})` : name, height: 200,
      tip: (l, j) => [name, `t = ${l.t[j]}`, fmt(l.y[j])] });
    fig.append(tableTwin({ caption: `${name} by tick`, columns: ["t", name], rows: t.map((v, j) => [v, y[j]]), numeric: [0, 1], filename: `${state.run.run_id}-${name}.csv` }));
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
