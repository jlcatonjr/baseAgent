// S3 trace replay (report 06 §6.2). One trace, or the traces of one configuration from a batch manifest (the strip).
// A strip shows only runs that the manifest says share a configuration; nothing is averaged here.
import { configLabels, LoadError, openManifest, parseJSON, projectTrace, queryParam, readListed, UrlSource } from "../lib/load.js";
import { contextBar, syncAddress, viewHref } from "../lib/context.js";
import { lineChart } from "../lib/charts.js";
import { axisControls, badge, bindTip, substituted, codeOf, cssVar, dataLine, el, fitChoice, fmt, initHeader, nextSteps, onResize, openPanel, plural, rowAction, showRelease, status, tableTwin } from "../lib/ui.js";
import { clockCover, clockNote, clockRefused, logNote, pairPoints, sumDropped, traceChoices, traceTable, xColumn } from "../lib/xaxis.js";
import { isMarketPortrayal, isMarketTrace, referenceOf, renderMarket } from "./market.js";

const d3 = window.d3;
const $ = (id) => document.getElementById(id);
const MAX_STRIP = 8;
const state = { runs: [], manifest: null, source: null, T: 0, tMin: 0, tMax: 0, series: null, timer: null, market: false, mrun: 0 };
// A run's page, in the open experiment (only for data with an address: disk data gets no cross-page steps).
const runHref = (configId, runId) => `${viewHref("run", state.url, configId)}&run=${encodeURIComponent(runId)}`;

initHeader();
// the pinned settings say what they govern (UX-301)
document.querySelector("[data-pin]").pinLabel = () => ["Replay", $("config-wrap").hidden ? null : $("config").selectedOptions[0]?.textContent,
  $("series").selectedOptions[0]?.textContent].filter(Boolean).join(": ");
// The series chart's x-axis and scale (Jim, 2026-11-02): time, or any of the traces' scalars. Beside the chart it
// governs, not in the pinned playback bar, which it would make taller.
const axis = axisControls($("series-axis"), { sync: (p) => state.url && syncAddress(p), onChange: () => state.series && drawSeries() });
openPanel($("open"), { kinds: ["folder", "file"], params: ["manifest", "trace"], statusNode: $("status"), onOpen,
  what: "saved traces frame by frame: one trace file, or the seeds of one family side by side",
  example: "index.html?trace=../fixtures/schelling-sweep/runs/r01/trace.json" });

async function onOpen({ source, rel, label, name }) {
  stop();
  const doc = parseJSON(await source.bytes(rel), rel);
  state.source = source;
  if (doc && doc.schema === "baseagent-manifest/v1") {
    state.market = isMarketPortrayal(doc);   // the declaration's portrayal (metaplan C1)
    state.manifest = await openManifest(source, rel);
    state.url = source instanceof UrlSource ? label : null;
    state.name = name;
    $("replay-intro").textContent = "The seeds of one family side by side, frame by frame, so a single run isn't read as the result.";
    showRelease(state.manifest);
    dataLine(name, codeOf(state.manifest));
    // The model's own time unit (UX-005): a market, or runs that say "period", step by period.
    state.unit = state.market || state.manifest.runs.some((r) => r.time_unit === "period") ? "period" : "tick";
    fillConfigs();
    // ?run= replays one run within its family, so its status and record stay in view (UX-215); else ?config= picks the
    // family (from Results), else the first.
    const only = state.manifest.runs.find((r) => r.run_id === queryParam("run") && r.files.trace) ?? null;
    const askedRun = queryParam("run");
    const named = state.manifest.runs.find((r) => r.run_id === askedRun) ?? null;   // a run with no trace keeps its family
    const want = only?.config_id ?? named?.config_id ?? queryParam("config");
    const first = state.manifest.configs.some((c) => c.config_id === want) ? want : state.manifest.configs[0].config_id;
    $("config").value = first;
    substituted(askedRun && !only ? (named ? `Run ${askedRun} saved no trace; showing its family.`
      : `There is no run ${askedRun} in ${name}; showing the first family.`)
      : want && want !== first ? `There is no family ${want} in ${name}; showing the first.` : null);
    await loadConfig(first, only?.run_id ?? null);
    status($("status"), `Opened ${name}: ${plural(state.manifest.runs.length, "run")} of ${state.manifest.model} in ` +
      `${plural(state.manifest.configs.length, "setting")}. File hashes checked.`);
  } else if (doc && doc.schema === "baseagent-trace/v1") {
    state.manifest = null;
    state.url = null;   // a lone file is no experiment: no steps into one
    state.only = null;
    $("config-wrap").hidden = true;
    const tr = prep(projectTrace(doc, label));
    state.market = isMarketTrace(tr);
    state.unit = state.market ? "period" : "tick";
    dataLine(name, "code unknown (a lone trace has no run record)");
    state.runs = [{ label: name, seed: null, status: null, trace: tr, tab: traceTable(tr.frames), reference: referenceOf(null, doc) }];
    notices([["warn", "One trace file, opened on its own: it has no run record, so its setting, code and " +
      "status are not shown. Open the batch folder to see its seeds side by side."]]);
    start();
    // A lone file's one step (path map): another file, from the chooser on this page.
    nextSteps($("next"), { secondary: [{ text: "Open another trace file", id: "another-file", onClick: () => {
      const more = $("open").querySelector("details.open-other");
      if (more) more.open = true;
      $("open-file")?.focus();
    } }] });
    status($("status"), `Opened ${name}: ${state.runs[0].trace.frames.length} frames of ${state.runs[0].trace.model}.`);
  } else {
    throw new LoadError(`${label} is neither a baseagent-trace/v1 file nor a baseagent-manifest/v1 file`);
  }
}

function prep(tr) {
  tr.ts = tr.frames.map((f) => f.t);
  let max = 0;
  if (tr.cell_kind === "scalar") for (const f of tr.frames) for (const c of f.cells) if (Number.isFinite(c[2])) max = Math.max(max, c[2]);
  tr.scalarMax = max || 1;
  return tr;
}

function fillConfigs() {
  const sel = $("config");
  const { labels } = configLabels(state.manifest.configs);
  sel.replaceChildren(...state.manifest.configs.map((c) => {
    const runs = state.manifest.runs.filter((r) => r.config_id === c.config_id);
    return el("option", { value: c.config_id, text: `${labels.get(c.config_id)} (${plural(runs.length, "run")})` });
  }));
  $("config-wrap").hidden = false;
  fitChoice(sel);
  sel.onchange = () => loadConfig(sel.value).catch((e) => status($("status"), e.message, "error"));
}

async function loadConfig(configId, only = null) {
  stop();
  const m = state.manifest;
  state.config = configId;
  state.only = only;
  const { labels } = configLabels(m.configs);
  await contextBar({ view: "replay", url: state.url, name: state.name, configs: m.configs, config: configId, configLabel: labels.get(configId), run: only, runs: m.runs });
  if (state.url) syncAddress({ config: configId, run: only });
  const runs = m.runs.filter((r) => r.config_id === configId);
  const withTrace = runs.filter((r) => r.files.trace);
  const shown = only ? withTrace.filter((r) => r.run_id === only) : withTrace.slice(0, MAX_STRIP);
  const intro = $("replay-intro");
  document.querySelector("header h1").textContent = only ? `Replay of run ${only}` : `Replay seeds: ${labels.get(configId)}`;   // UX-228
  if (only) {
    const one = shown[0];
    // The run's status is said where the run is named, grid or not (UX-240: a market run has no grid to badge).
    intro.replaceChildren(`Run ${one.run_id}, seed ${one.seed}, of this family, frame by frame. Status: `, badge(one.status), ". ");
  } else {
    intro.textContent = "The seeds of one family side by side, frame by frame, so a single run isn't read as the result.";
  }
  state.runs = [];
  for (const r of shown) {
    const raw = await readListed(state.source, r.files.trace, r.run_id);
    const tr = prep(projectTrace(raw, r.files.trace.path));
    state.runs.push({ label: only ? `run ${r.run_id}, seed ${r.seed}` : `seed ${r.seed}`, seed: r.seed, status: r.status, reason: r.reason, run_id: r.run_id, tab: traceTable(tr.frames, state.manifest.design.every), trace: tr,
      reference: state.market ? referenceOf(r.reference, raw) : null });
  }
  const n = [];
  if (only) n.push(...runNotes(shown[0]).map((t) => ["warn", t]));
  const noTrace = only ? [] : runs.filter((r) => !r.files.trace);
  if (noTrace.length) {
    n.push(["warn", `${noTrace.length} of ${plural(runs.length, "run")} in this family saved no trace: ` +
      noTrace.map((r) => `${r.run_id} (seed ${r.seed}, ${r.status}: ${r.reason})`).join("; ") + "."]);
  }
  if (withTrace.length > MAX_STRIP) n.push(["info", `Showing the first ${MAX_STRIP} of ${withTrace.length} traced runs.`]);
  if (new Set(runs.map((r) => r.commit)).size > 1) n.push(["warn", "These runs were made from different code commits."]);
  notices(n);
  if (!state.runs.length) {
    // nothing to play: no controls that do nothing (UX-216), and a way on
    $("view").hidden = false;
    $("playback").hidden = true;
    $("series-chart").closest("figure").hidden = true;
    $("tick-label").textContent = "";
    $("legend").replaceChildren();
    // UX-242: the chooser is named, and offered only when there is another family to choose.
    const other = !$("config-wrap").hidden && m.configs.length > 1;
    // The way on is the empty state's own steps (path map): why the runs saved no trace, and the family's runs.
    nextSteps($("next"));
    const steps = state.url ? nextSteps(null, { primary: { text: "Open run accounting", href: viewHref("accounting", state.url), id: "accounting" },
      secondary: [{ text: "Open its family", href: viewHref("ensemble", state.url, configId), id: "family" }] }) : null;
    $("grids").replaceChildren(el("div", { class: "empty-state" }, el("p", {}, "No run in this family saved a trace, so there is nothing to replay. ",
      ...(other ? ["Choose another family in the Family (setting) chooser, or see"] : ["See"]), " why runs saved what they did in run accounting."),
      ...(steps ? [steps] : [])));
    $("series-chart").replaceChildren();
    $("series-twin").replaceChildren();
    $("events-fig").hidden = true;
    $("market").hidden = true;
    $("mrun-wrap").hidden = true;
    return;
  }
  start();
  drawSteps(configId, only, withTrace.length, noTrace.length);
}

// The next-steps bar (path map §2). One run: back to its record, all the seeds, its family. The seeds: their family,
// the experiment's other families, and run accounting when some runs saved no trace. Disk data has no address, so it
// gets only the steps on this page.
function drawSteps(configId, only, traced, untraced) {
  const url = state.url, m = state.manifest;
  const family = url ? { text: only ? "Open its family" : "Open this family", href: viewHref("ensemble", url, configId), id: "family" } : null;
  if (only) {
    nextSteps($("next"), { primary: url ? { text: `Back to run ${only}`, href: runHref(configId, only), id: "run" } : null,
      secondary: [traced > 1 ? { text: "Replay all seeds", id: "all-seeds", onClick: () => loadConfig(configId)
        .then(() => $("next").querySelector(".cta")?.focus()).catch((e) => status($("status"), e.message, "error")) } : null, family] });
    return;
  }
  nextSteps($("next"), { primary: family, secondary: [
    url && m.configs.length > 1 ? { text: "Compare its families", href: viewHref("families", url, null, m.configs), id: "families" } : null,
    url && untraced ? { text: "Open run accounting", href: viewHref("accounting", url), id: "accounting" } : null] });
}

// A run's own notice, in the run page's words (run/run.js), so its replay reads the same as its record (UX-240).
function runNotes(r) {
  if (r.status === "failed") return [`This run failed: ${r.reason}${r.error ? ` (${r.error.type}: ${r.error.message}${r.error.where ? `, ${r.error.where}` : ""})` : ""}. Its samples before the failure are shown.`];
  if (r.status === "censored") return [`This run was cut short: ${r.reason}. Its last values are where it stopped, not its outcome.`];
  return [];
}

function notices(list) {
  $("notices").replaceChildren(...list.map(([kind, text]) => el("p", { class: `notice${kind === "info" ? " info" : ""}`, text })));
}

function start() {
  $("view").hidden = false;
  $("playback").hidden = false;
  $("series-chart").closest("figure").hidden = false;
  const all = state.runs.flatMap((r) => r.trace.ts);
  state.tMin = Math.min(...all);
  state.tMax = Math.max(...all);
  state.T = state.market ? state.tMax : state.tMin;   // a market opens on the whole run; step back to see it unfold
  // one colour scale across the strip, so the seeds' grids can be compared
  state.scalarMax = Math.max(...state.runs.map((r) => r.trace.scalarMax));
  const names = [...new Set(state.runs.flatMap((r) => Object.keys(r.trace.frames[0]?.scalars ?? {}).concat(
    r.trace.frames.flatMap((f) => Object.keys(f.scalars)))))];
  $("series").replaceChildren(...(names.length ? names : ["(none)"]).map((n) => el("option", { value: n, text: n })));
  fitChoice($("series"));
  state.series = names.includes(queryParam("series")) ? queryParam("series") : names[0] ?? null;
  $("series").value = state.series ?? "";
  $("series").onchange = () => { state.series = $("series").value; drawSeries(); keepPlace(); };
  // a clock the manifest declares (a lone trace declares none); the runs' frames as tables, for the x column
  const m = state.manifest;
  const choices = m ? traceChoices(names, m.reporters, m.design.every, { timeWord: state.unit }) : names;
  const askedX = axis.setOptions(choices, state.unit);
  const lone = !m && askedX?.startsWith("cumulative ") && names.includes(askedX.slice("cumulative ".length));   // UX-003
  if (askedX) substituted(`${clockRefused(choices, askedX) ?? (lone ? `A lone trace file declares no clocks, so "${askedX}" isn't offered; open its batch folder to use it`
    : `These traces record no scalar "${askedX}" to use as the x-axis`)}; showing ${state.unit}s.`);
  const t0 = Number(queryParam("t"));
  if (queryParam("t") !== null && Number.isInteger(t0) && t0 >= state.tMin && t0 <= state.tMax) state.T = t0;
  if ([...$("speed").options].some((o) => o.value === queryParam("speed"))) $("speed").value = queryParam("speed");
  const tick = $("tick");
  tick.min = state.tMin;
  tick.max = state.tMax;
  tick.value = state.T;
  buildGrids();
  const U = state.unit;
  $("tick-word").textContent = U === "period" ? "Period" : "Tick";
  $("back").setAttribute("aria-label", `Step back to the previous ${U}`);
  $("fwd").setAttribute("aria-label", `Step forward to the next ${U}`);
  for (const o of $("speed").options) o.textContent = `${o.value} ${U}s/s`;
  $("mrun-wrap").hidden = !state.market || state.runs.length < 2;
  $("market").hidden = !state.market;
  state.mrun = 0;
  $("mrun").replaceChildren(...state.runs.map((r, i) => el("option", { value: String(i), text: r.label })));
  $("mrun").onchange = () => { state.mrun = Number($("mrun").value); drawMarket(); };
  render();
}

function frameAt(tr, T) {
  let lo = 0, hi = tr.ts.length - 1, best = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (tr.ts[mid] <= T) { best = mid; lo = mid + 1; } else hi = mid - 1;
  }
  return best;
}

function buildGrids() {
  const spatial = state.runs.filter((r) => r.trace.grid);
  const box = $("grids");
  box.replaceChildren();
  box.className = state.runs.length > 1 ? "strip" : "";
  const headOf = (r) => {
    const head = el("div", {}, el("strong", { text: r.label }), " ");
    if (r.status) head.append(badge(r.status));
    // Each seed opens its run's record (path map: "Open run rNN"); one run's replay has "Back to run" instead.
    if (state.url && !state.only && r.run_id) head.append(" ", rowAction(`Open run ${r.run_id}`, runHref(state.config, r.run_id)));
    return head;
  };
  for (const r of spatial) {
    const canvas = el("canvas", { class: "grid-canvas", role: "img" });
    r.canvas = canvas;
    r.caption = el("figcaption");
    box.append(el("figure", {}, headOf(r), canvas, r.caption));
  }
  // No grid and no market: each run's label and status still show, and the empty stage says why (UX-001, UX-004).
  if (!spatial.length && !state.market) {
    if (state.runs.some((r) => r.status)) box.append(...state.runs.map((r) => el("figure", {}, el("figcaption", {}, headOf(r)))));   // UX-605: each figure is named
    box.append(el("p", { class: "hint", id: "no-grid", role: "note", text: `These traces record no grid, so playback moves only the chart's mark for the current ${state.unit}: a dashed line against time, or a dot on each line against another x.` }));   // UX-601, UX-606
  }
  const tr = state.runs[0].trace;
  const leg = $("legend");
  leg.replaceChildren();
  if (spatial.length && tr.cell_kind === "categorical") {
    for (const [k, v] of Object.entries(tr.legend)) {
      const sw = el("span", { class: "sw" });
      sw.style.background = v.color;
      leg.append(el("span", {}, sw, `${v.label} (${k})`));
    }
  } else if (spatial.length) {
    leg.append(el("span", { text: `Cell value: light (0) to dark (${fmt(state.scalarMax)}), one scale for every grid shown.` }));
  }
  if (spatial.some((r) => r.trace.frames.some((f) => f.agents.length))) leg.append(el("span", { text: "● agent" }));
}

function drawGrid(r) {
  const tr = r.trace, g = tr.grid, i = frameAt(tr, state.T);
  const box = r.canvas.parentElement.clientWidth || 300;
  const size = Math.max(2, Math.floor(Math.min(box, 520) / g.width));
  const cv = r.canvas;
  cv.width = size * g.width;
  cv.height = size * g.height;
  const ctx = cv.getContext("2d");
  ctx.fillStyle = cssVar("--empty-cell");
  ctx.fillRect(0, 0, cv.width, cv.height);
  if (i < 0) {
    r.caption.textContent = `t = ${state.T}: before this run's first frame.`;
    cv.setAttribute("aria-label", `${r.label}: no frame yet`);
    return;
  }
  const f = tr.frames[i];
  const ramp = d3.scaleSequential(d3.interpolateBlues).domain([0, state.scalarMax]);
  const counts = new Map();
  for (const c of f.cells) {
    const key = String(c[2]);
    counts.set(key, (counts.get(key) ?? 0) + 1);
    ctx.fillStyle = tr.cell_kind === "categorical" ? (tr.legend[key]?.color ?? "#888888") : ramp(Number(c[2]) || 0);
    ctx.fillRect(c[0] * size, c[1] * size, size, size);
  }
  if (f.agents.length) {
    ctx.fillStyle = cssVar("--text-primary");
    for (const a of f.agents) {
      ctx.beginPath();
      ctx.arc(a[0] * size + size / 2, a[1] * size + size / 2, Math.max(1, size * 0.3), 0, 2 * Math.PI);
      ctx.fill();
    }
  }
  const ended = f.t < state.T ? ` This run's last frame is t = ${f.t}${r.reason ? ` (${r.reason})` : ""}.` : "";
  r.caption.textContent = `Showing t = ${f.t}.${ended}`;
  const desc = tr.cell_kind === "categorical"
    ? [...counts].map(([k, n]) => `${n} ${tr.legend[k]?.label ?? k}`).join(", ")
    : `${f.cells.length} cells`;
  cv.setAttribute("aria-label", `${r.label} grid at t = ${f.t}: ${desc}${f.agents.length ? `, ${f.agents.length} agents` : ""}`);
  r.counts = counts;
  r.shownT = f.t;
}

function render() {
  $("tick").value = state.T;
  $("tick-label").textContent = state.unit === "period"
    ? `Period ${state.T} of ${state.tMin}–${state.tMax}${state.tMin === 0 ? " (0 is before the first period)" : ""}.`
    : `Tick ${state.T} of ${state.tMin}–${state.tMax}.`;
  $("back").disabled = state.T <= state.tMin;
  $("fwd").disabled = state.T >= state.tMax;
  for (const r of state.runs) if (r.canvas) drawGrid(r);
  drawSeries();
  if (state.market) drawMarket();
  else drawEvents();
}

// Market portrayal (metaplan P6): one run's prices, quotes, trades and book, chosen with "Market of".
function drawMarket() {
  $("events-fig").hidden = true;
  const r = state.runs[state.mrun] ?? state.runs[0];
  renderMarket($("market"), { label: state.runs.length > 1 ? `Market of ${r.label}` : "Market", trace: r.trace,
    reference: r.reference, upTo: state.T, file: r.run_id ?? "market" });
}

function seriesOf(r) {
  const tr = r.trace;
  return { t: tr.frames.map((f) => f.t), y: tr.frames.map((f) => (Number.isFinite(f.scalars[state.series]) ? f.scalars[state.series] : null)) };
}

// The series table, redrawn with every tick and resize, stays open when the reader opened it (a redraw used to swap in a
// closed one, so the table shut under the reader, and the e2e CSV check raced it).
function seriesTwin(twin) {
  const open = $("series-twin").querySelector("details.twin")?.open;
  $("series-twin").replaceChildren(twin);
  if (open) twin.open = true;
}

function drawSeries() {
  if (!state.series) {
    $("series-chart").replaceChildren(el("p", { class: "empty-state", text: `These traces carry no per-${state.unit} scalars.` }));
    $("series-twin").replaceChildren();
    $("series-cap").textContent = "";
    return;
  }
  const multi = state.runs.length > 1;
  const unit = state.unit;
  const tOf = (t) => (unit === "period" ? `period ${t}` : `t = ${t}`);
  // the x-axis: time, or a scalar chosen as x (lib/xaxis.js); each run's samples are then placed at that scalar's value
  const ax = axis.state, xName = ax.x, byTime = !xName;
  const style = { color: multi ? cssVar("--trace-line") : cssVar("--series-1"), width: multi ? 1.5 : 2 };
  const lines = state.runs.map((r) => ({ name: r.label, ...seriesOf(r), label: multi ? r.label : null, ...style }));
  // each run's samples paired with the x; what a log axis leaves out is counted over them, each on one axis (UX-006)
  const xCols = byTime ? [] : state.runs.map((r) => xColumn(r.tab, xName));   // null: this run doesn't record that x
  const paired = lines.map((l, k) => pairPoints(l.t, byTime ? l.t : xCols[k] ?? [], l.y, { logX: ax.logX, logY: ax.logY }));
  const logOff = sumDropped(paired);
  if (!byTime) {
    lines.forEach((l, k) => {
      const pp = paired[k];
      // no label at the line's end: at a chosen x the runs end close together and the labels would collide; each dot names its run
      Object.assign(l, { pts: pp.pts, t: pp.pts.map((q) => q[0]), y: pp.pts.map((q) => q[1]), label: null });
    });
    // the current tick or period: each run's point there, drawn as a dot (a dashed line at one x would mean nothing here)
    for (const l of [...lines]) {
      const q = [...l.pts].reverse().find((d) => d[2] <= state.T);
      if (q) lines.push({ name: `${l.name} at ${tOf(q[2])}`, now: q, t: [q[0]], y: [q[1]], dots: true, r: 5, ring: cssVar("--surface-1"), color: cssVar("--text-primary") });
    }
  }
  const drawn = lineChart($("series-chart"), { lines, cursor: byTime ? state.T : null, yLabel: state.series, xLabel: byTime ? unit : xName,
    xInteger: byTime, logX: ax.logX, logY: ax.logY,
    tip: (l, i) => (byTime ? [l.name, tOf(l.t[i]), `${state.series} = ${fmt(l.y[i])}`]
      : l.now ? [l.name, `${xName} = ${fmt(l.now[0])}`, `${state.series} = ${fmt(l.now[1])}`]
        : [l.name, tOf(l.pts[i][2]), `${xName} = ${fmt(l.pts[i][0])}`, `${state.series} = ${fmt(l.pts[i][1])}`]) });
  const logText = logNote(logOff, byTime ? unit : xName, state.series);
  const lacking = byTime ? [] : state.runs.filter((_, k) => !xCols[k]).map((r) => r.label);
  const base = !byTime && lacking.length && xName.startsWith("cumulative ") ? xName.slice("cumulative ".length) : xName;   // UX-002: the count it totals
  // why a line ends early, per run (UX-001); completed runs differ only when the model stops them
  const endsDiffer = new Set(state.runs.filter((r) => r.status === "completed").map((r) => r.trace.frames.at(-1)?.t)).size > 1;
  const stopped = state.runs.filter((r) => r.status === "censored" || r.status === "failed").map((r) => (r.status === "failed"
    ? ` ${r.label} failed: ${r.reason}. Its line ends at its last sample.` : ` ${r.label} was cut short: ${r.reason}. Its line ends there.`));
  const isClock = !byTime && Boolean(clockCover(state.runs.find((_, k) => xCols[k])?.tab ?? { columns: [], rows: [] }, xName));
  const gaps = byTime ? "" : clockNote(state.runs.map((r) => clockCover(r.tab, xName)), xName, { timeWord: unit });   // UX-401, UX-501
  const now = byTime ? `the dashed line is the current ${unit}` : `the dark dot on each line is where it is at the current ${unit}, or at its last sample if it has ended${multi ? "; hover or focus a dot for its run" : ""}`;
  $("series-cap").textContent = (multi
    ? `${state.series} ${byTime ? "for each seed of this setting" : `against ${xName} for each seed of this setting`} (one line per run; ${now}). ` +
      (endsDiffer ? `Runs end at different ${unit}s when the model's stop condition holds.` : "") + stopped.join("")
    : `${state.series} by ${byTime ? unit : xName} (${now}).`) +
    (byTime || paired.every((p) => p.xDir === "up" || p.xDir === "flat") ? "" : ` Each line joins its samples in time order, so where ${xName} falls it doubles back.`) +   // UX-602: only when some run's x falls
    (lacking.length ? ` ${lacking.join(", ")} didn't record ${base}, so no line is drawn for ${lacking.length === 1 ? "it" : "them"}${base === xName ? "" : ` against ${xName}`}.` : "") +
    (!byTime && isClock ? ` ${xName} is this page's running total of each run's ${xName.slice("cumulative ".length)}, from every ${unit}'s sample; no run records it.` : "") +   // UX-603
    (gaps ? ` ${gaps}` : "") +
    (ax.value !== "linear" ? ` Scale: ${ax.label}.` : "") +
    (logText ? ` ${logText}` : "");
  if (!byTime) {
    // the table: each run's samples by time, with the x and the series side by side
    const rows = state.runs.flatMap((r, k) => r.trace.frames.map((f, i) => [r.label, f.t, xCols[k]?.[i] ?? null, f.scalars[state.series] ?? null]));
    seriesTwin(tableTwin({ caption: `${state.series} and ${xName} by ${unit}, each run`, columns: ["run", unit === "period" ? "period" : "t", xName, state.series],
      rows, numeric: [1, 2, 3], filename: `${state.series}-by-${xName}.csv` }));
    return;
  }
  const ts = [...new Set(lines.flatMap((l) => l.t))].sort((a, b) => a - b);
  const rows = ts.map((t) => [t, ...lines.map((l) => { const i = l.t.indexOf(t); return i < 0 ? null : l.y[i]; })]);
  seriesTwin(tableTwin({ caption: `${state.series} by ${unit}`, columns: [unit === "period" ? "period" : "t", ...lines.map((l) => l.name)],
    rows, numeric: lines.map((_, i) => i + 1).concat(0), filename: `${state.series}.csv` }));
}

function drawEvents() {
  const r = state.runs[0];
  const evs = r.trace.events;
  const field = evs.length ? Object.keys(evs[0]).find((k) => k !== "t" && k !== "kind" && Number.isFinite(evs[0][k])) : null;
  const fig = $("events-fig");
  if (!field) { fig.hidden = true; return; }
  if (state.runs.length > 1) {
    fig.hidden = false;
    $("events-chart").replaceChildren(el("p", { class: "empty-state", text: "Events are shown for one trace at a time: open a single trace to see them." }));
    $("events-cap").textContent = "";
    $("events-twin").replaceChildren();
    return;
  }
  fig.hidden = false;
  const node = $("events-chart");
  // measured before it is emptied: an empty chart has no height, and reading layout then would shorten the page and
  // pull the scroll position up (a redraw near the bottom jumped)
  const width = Math.max(200, node.clientWidth || 600);
  node.replaceChildren();
  const height = 220, m = { t: 12, r: 24, b: 36, l: 56 };
  const svg = d3.select(node).append("svg").attr("viewBox", `0 0 ${width} ${height}`).attr("width", width).attr("height", height);
  const g = svg.append("g").attr("transform", `translate(${m.l},${m.t})`);
  const iw = width - m.l - m.r, ih = height - m.t - m.b;
  const x = d3.scaleLinear().domain(d3.extent(evs, (e) => e.t)).range([0, iw]);
  if (x.domain()[0] === x.domain()[1]) x.domain([x.domain()[0] - 1, x.domain()[0] + 1]);
  const y = d3.scaleLinear().domain(d3.extent(evs, (e) => e[field])).nice().range([ih, 0]);
  g.append("g").attr("class", "axis").attr("transform", `translate(0,${ih})`).call(d3.axisBottom(x).ticks(6));
  g.append("g").attr("class", "axis").call(d3.axisLeft(y).ticks(5));
  const jitter = (i) => ((i * 37) % 11 - 5) / 5 * Math.min(6, iw / Math.max(1, x.domain()[1] - x.domain()[0]) / 3);
  const dots = g.selectAll("circle").data(evs.map((e, i) => ({ ...e, i }))).join("circle")
    .attr("cx", (e) => x(e.t) + jitter(e.i)).attr("cy", (e) => y(e[field])).attr("r", 4)
    .attr("fill", (e) => (e.t <= state.T ? cssVar("--series-2") : "none"))
    .attr("stroke", cssVar("--series-2")).attr("stroke-width", 1.5)
    .attr("aria-label", (e) => `${e.kind} at t = ${e.t}, ${field} ${fmt(e[field])}`);
  bindTip(dots, (e) => [e.kind, `t = ${e.t}`, `${field} = ${fmt(e[field])}`]);
  $("events-cap").textContent = `Events by ${state.unit}: the field "${field}" (the first numeric field of the events) of each ` +
    `${[...new Set(evs.map((e) => e.kind))].join(", ")} event, filled up to the current ${state.unit} and spread sideways within ` +
    `a ${state.unit} so they don't overlap.`;
  $("events-twin").replaceChildren(tableTwin({ caption: "Events", columns: ["t", "kind", field],
    rows: evs.map((e) => [e.t, e.kind, e[field]]), numeric: [0, 2], filename: "events.csv" }));
}

// The address keeps the replay's place (series, time point, speed), written when it rests, not on every frame (UX-220).
const keepPlace = () => state.url && syncAddress({ series: state.series, t: state.T, speed: $("speed").value });
function stop() {
  if (state.timer) clearInterval(state.timer);
  state.timer = null;
  $("play").textContent = "Play";
}
function play() {
  if (state.timer) clearInterval(state.timer);
  state.timer = setInterval(() => {
    if (state.T >= state.tMax) return (stop(), keepPlace());
    state.T += 1;
    render();
  }, 1000 / Number($("speed").value));
}
$("play").addEventListener("click", () => {
  if (state.timer) return (stop(), keepPlace());
  if (state.T >= state.tMax) state.T = state.tMin;
  $("play").textContent = "Pause";
  play();
});
// A new speed takes effect at once, playing or not (UX-207).
$("speed").addEventListener("change", () => (state.timer ? play() : keepPlace()));
$("back").addEventListener("click", () => { stop(); state.T = Math.max(state.tMin, state.T - 1); render(); keepPlace(); });
$("fwd").addEventListener("click", () => { stop(); state.T = Math.min(state.tMax, state.T + 1); render(); keepPlace(); });
$("tick").addEventListener("input", () => { stop(); state.T = Number($("tick").value); render(); keepPlace(); });
onResize($("view"), () => { if (state.runs.length) render(); });
