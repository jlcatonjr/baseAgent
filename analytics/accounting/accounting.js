// M4 run accounting (report 06 §6.2): completed, censored and failed runs, and why, per configuration. Reads only the
// manifest. Rates carry n and a named interval; configurations are never summed into one rate.
import { configLabels, openManifest } from "../lib/load.js";
import { dotInterval } from "../lib/charts.js";
import { WILSON_METHOD, wilson } from "../lib/stats.js";
import { badge, el, fmt, initTheme, onResize, openPanel, showRelease, status, tableTwin } from "../lib/ui.js";

const d3 = window.d3;

const $ = (id) => document.getElementById(id);
const state = { m: null };

initTheme($("theme"));
openPanel($("open"), { kinds: ["folder"], params: ["manifest"], statusNode: $("status"), onOpen });
$("which").addEventListener("change", () => state.m && drawRates());
$("filter").addEventListener("change", () => state.m && drawRuns());
onResize($("rates"), () => state.m && drawRates());

async function onOpen({ source, rel, label }) {
  state.m = await openManifest(source, rel);
  const m = state.m;
  showRelease(m);
  const cl = configLabels(m.configs);
  state.labels = cl.labels;
  for (const id of ["overview", "rates-panel", "reasons-panel", "runs-panel", "augmented-panel"]) $(id).hidden = false;
  const actual = { completed: 0, censored: 0, failed: 0 };
  m.runs.forEach((r) => actual[r.status]++);
  const notes = [];
  if (["completed", "censored", "failed"].some((k) => m.counts[k] !== actual[k])) {
    notes.push(["warn", `The manifest's counts (${JSON.stringify(m.counts)}) disagree with its runs; this page uses the runs.`]);
  }
  if (m.commits.length > 1) notes.push(["warn", `The runs come from ${m.commits.length} code commits.`]);
  if (m.hosts.length > 1) notes.push(["info", `The runs ran on ${m.hosts.length} kinds of host.`]);
  $("notices").replaceChildren(...notes.map(([k, t]) => el("p", { class: `notice${k === "info" ? " info" : ""}`, text: t })));
  const kv = [["Model", m.model], ["Design", `${m.design.kind}: ${m.configs.length} configurations × ${m.design.seeds.length} seeds`],
    ["Runs", `${m.runs.length}`], ["Completed", String(actual.completed)], ["Censored", String(actual.censored)],
    ["Failed", String(actual.failed)], ["Steps requested", String(m.design.steps)],
    ["Fixed parameters", cl.fixed.join(", ") || "none"], ["Time limit", m.design.max_wall_s ? `${m.design.max_wall_s} s per run` : "none"],
    ["Code", m.commits.map((c) => (c ? c.slice(0, 10) : "unknown")).join(", ")]];
  $("summary").replaceChildren(...kv.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  drawRates();
  drawReasons();
  drawRuns();
  $("augmented").textContent = m.augmented || m.runs.some((r) => r.augmented)
    ? "This batch declares LLM-augmented agents. Their call accounting (usable replies, unusable replies, fallback " +
      "decisions and infrastructure failures, kept apart) needs the augmented call record (F7), which this version " +
      "doesn't read yet. Nothing about those calls is shown here."
    : "No agent in this batch holds the LLM capability, so there are no LLM calls to account for.";
  status($("status"), `Opened the batch ${label}: ${m.runs.length} runs of ${m.model}.`);
}

function cfgLabel(c) {
  return state.labels.get(c.config_id);
}

function drawRates() {
  const m = state.m, which = $("which").value;
  const bad = (r) => (which === "both" ? r.status !== "completed" : r.status === which);
  const rows = m.configs.map((c) => {
    const runs = m.runs.filter((r) => r.config_id === c.config_id);
    const w = wilson(runs.filter(bad).length, runs.length);
    return { key: c.config_id, label: cfgLabel(c), estimate: w.p, lo: w.lo, hi: w.hi, n: w.n, k: w.k, note: `${w.k} of ${w.n}`,
      tip: [cfgLabel(c), `${w.k} of ${w.n} runs`, w.p === null ? "no runs" : `${fmt(w.p * 100, 3)}% (${fmt(w.lo * 100, 3)}–${fmt(w.hi * 100, 3)}%)`] };
  });
  dotInterval($("rates"), { rows, xLabel: "share of runs (%)", reference: 0, xFormat: d3.format(".0%") });
  const what = which === "both" ? "failed or censored" : which;
  $("rates-cap").textContent = `Dot: the share of each configuration's runs that were ${what}; line: ${WILSON_METHOD}; ` +
    "right: the count behind it. Configurations are never added together.";
  $("rates-twin").replaceChildren(tableTwin({ caption: `share ${what} by configuration`,
    columns: ["configuration", "runs", what, "share", "low", "high"],
    rows: rows.map((r) => [r.label, r.n, r.k, r.estimate, r.lo, r.hi]), numeric: [1, 2, 3, 4, 5], filename: "not-completed.csv" }));
}

// A reason's group: the exception type for failures, the limit for censored runs.
function reasonKey(r) {
  if (r.status === "failed") return `failed: ${r.error?.type || "error"}${r.error?.message ? `: ${r.error.message}` : ""}${r.error?.where ? ` (${r.error.where})` : ""}`;
  if (/time limit/.test(r.reason)) return "censored: time limit";
  if (/step limit/.test(r.reason)) return "censored: step limit before the stop condition";
  return `${r.status}: ${r.reason}`;
}

function drawReasons() {
  const m = state.m;
  const groups = new Map();
  for (const r of m.runs.filter((x) => x.status !== "completed")) {
    const k = reasonKey(r);
    if (!groups.has(k)) groups.set(k, { runs: [], configs: new Set() });
    groups.get(k).runs.push(r);
    groups.get(k).configs.add(r.config_index);
  }
  const box = $("reasons");
  if (!groups.size) { box.replaceChildren(el("p", { text: "Every run completed." })); return; }
  const rows = [...groups].sort((a, b) => b[1].runs.length - a[1].runs.length)
    .map(([k, g]) => [k, g.runs.length, [...g.configs].sort((a, b) => a - b).map((i) => cfgLabel(m.configs[i])).join("; "), g.runs.map((r) => r.run_id).join(", ")]);
  const head = el("tr", {}, ...["reason", "runs", "configurations", "run ids"].map((h, i) => el("th", { scope: "col", class: i === 1 ? "num" : null, text: h })));
  const body = rows.map((r) => el("tr", {}, ...r.map((v, i) => el("td", { class: i === 1 ? "num" : null, text: String(v) }))));
  box.replaceChildren(el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table of reasons" },
    el("table", {}, el("thead", {}, head), el("tbody", {}, ...body))));
}

function drawRuns() {
  const m = state.m, f = $("filter").value;
  const runs = m.runs.filter((r) => f === "all" || r.status === f);
  const cols = ["run", "configuration", "seed", "status", "steps done", "of", "wall s", "reason"];
  const head = el("tr", {}, ...cols.map((h, i) => el("th", { scope: "col", class: [2, 4, 5, 6].includes(i) ? "num" : null, text: h })));
  const body = runs.map((r) => {
    const c = m.configs.find((x) => x.config_id === r.config_id);
    const cells = [r.run_id, c ? cfgLabel(c) : r.config_id, r.seed, null, r.steps_done, r.steps_requested, fmt(r.wall_s, 3), reasonKey(r).replace(/^\w+: /, "")];
    return el("tr", {}, ...cells.map((v, i) => i === 3 ? el("td", {}, badge(r.status)) : el("td", { class: [2, 4, 5, 6].includes(i) ? "num" : null, text: String(v) })));
  });
  const csvRows = runs.map((r) => [r.run_id, r.config_index, r.seed, r.status, r.steps_done, r.steps_requested, r.wall_s, r.reason,
    r.error?.type ?? "", r.error?.message ?? "", r.commit ?? ""]);
  $("runs").replaceChildren(
    el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table of runs" }, el("table", {}, el("thead", {}, head), el("tbody", {}, ...body))),
    tableTwin({ caption: "runs (for download)", columns: ["run", "config", "seed", "status", "steps done", "steps requested", "wall s", "reason",
      "error type", "error message", "commit"], rows: csvRows, numeric: [1, 2, 4, 5, 6], filename: "runs.csv" }));
}
