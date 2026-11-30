// Families comparison: two or more families (the runs of one setting each), from one experiment or several. Each
// family is summarised on its own (median and band; mean of its completed runs with a Student-t interval); the
// differences from a chosen reference family carry Welch intervals. Descriptive only: no test, no correction for
// multiple comparisons, no verdict. Families are loaded from ?f=<manifest URL>|<config_id>, repeated.
// Metaplan P5: runs of different phases are never compared. When the families' runs span several phases, the page says
// so and computes everything within the phase the reader chooses. Runs excluded by a rule are left out of the
// trajectories and the means, and counted in the table and captions.
import { configLabels, experimentName, LoadError, openManifest, runTable, UrlSource } from "../lib/load.js";
import { dotInterval, lineChart } from "../lib/charts.js";
import { contextBar, crumbsOnly, resultsHref, serverPlace, setTitle, syncAddress, viewHref } from "../lib/context.js";
import { bandByTick, MEAN_CI_METHOD, meanCI, runStatistic, WELCH_METHOD, welch } from "../lib/stats.js";
import { bandAtX, clockCover, clockNote, clockRefused, columnOf, commonChoices, logNote, pairPoints, sameOnEveryScale, sumDropped, xChoices, xColumn, xReason } from "../lib/xaxis.js";
import { axisControls, BASKET_KEY, codeOf, cssVar, dataLine, drawCompareNav, el, fitChoice, fmt, initHeader, nextSteps, readBasket, rowAction, runMarks, store, keepFocus, onResize, plural, showRelease, status, substituted, tableTwin } from "../lib/ui.js";

const d3 = window.d3;
const $ = (id) => document.getElementById(id);
const state = { fams: [], phases: [], phase: null };
const NO_PHASE = "(no phase recorded)";
const phaseOf = (r) => r.phase ?? NO_PHASE;
const COLORS = ["--series-1", "--series-2", "--series-3"];
const MAX_LINES = 100;   // run lines drawn per family at most, evenly spaced in seed order (the bands use every run)
// Results, at a family's experiment when it came from the results server (else the list of experiments).
const resultsAt = (manifest) => { const place = serverPlace(manifest); return place ? resultsHref(place.root, place.rel) : "../results/index.html"; };
// The hub's example comparison (three families of the sweep), for a reader with nothing chosen.
const EXAMPLE = `index.html?${["26424a9dceadbcb0", "2163c3ec4097060d", "7d2196a0d122b488"].map((c) => `f=${encodeURIComponent(`../fixtures/schelling-sweep/manifest.json|${c}`)}`).join("&")}`;
// Clearing the saved choice (the basket chosen on Results): the nav's count goes, and `then` redraws what depended on it.
const clearStep = (then) => ({ text: "Clear the choice", id: "clear", onClick: () => { store(BASKET_KEY, "[]"); drawCompareNav([]); then(); } });

initHeader();
// the pinned settings say what they govern (UX-301)
document.querySelector("[data-pin]").pinLabel = () => `Settings for every chart below: ${plural(state.fams.length, "family", "families")}`;
// Show each run, and how strongly (Jim, 2026-11-02): each family's runs against its mean.
// One control for every chart on the page: each run's line in the trajectories and its dot behind each family's mean.
// 80% at first, so completed (filled) and censored (hollow) runs stay told apart at 3:1 (UX-281); the captions say what
// is on screen (UX-283).
const marks = runMarks($("runs-ctl"), $("main"), { opacity: 80, sync: syncAddress, onStyle: () => redraw(),
  note: "Applies to every chart on this page: each run in the trajectories (as points or lines) and its dot behind each family's mean.",
  onApply: (st) => {
    if (state.trajCap) $("traj-cap").textContent = state.trajCap(st.shown);
    if (state.estCap) $("est-cap").textContent = state.estCap(st.shown);
  } });
// The trajectories' x-axis and scale (Jim, 2026-11-02): time, or any model-level reporter the families share; in the
// pinned settings.
const axis = axisControls(document.querySelector("[data-pin] .controls"), { what: "Trajectories", sync: syncAddress, onChange: () => redraw() });
load().catch((e) => status($("status"), e instanceof LoadError ? e.message : `Could not load the families: ${e.message}`, "error"));
const redraw = () => state.fams.length && keepFocus(render);
// The choices are kept in the address (UX-037), beside the families.
const keep = () => syncAddress({ reporter: $("reporter").value, stat: $("stat").value, ref: $("ref").value, warmup: $("warmup").value, phase: state.phases.length > 1 ? state.phase : null,
  avg: $("avg").value === "median" ? null : $("avg").value });
for (const id of ["reporter", "stat", "ref", "avg"]) $(id).addEventListener("change", () => { keep(); redraw(); });
$("warmup").addEventListener("input", keep);
$("phase").addEventListener("change", () => { if (!state.fams.length) return; state.phase = $("phase").value; keep(); applyPhase(); keepFocus(render); });
$("warmup").addEventListener("input", redraw);
onResize($("traj"), redraw);

async function load() {
  const specs = new URLSearchParams(location.search).getAll("f");
  if (specs.length === 1) return offerLinked(specs[0]);
  if (specs.length < 2) return offerChosen();
  const manifests = new Map();
  for (const s of specs) {
    const cut = s.lastIndexOf("|");
    const url = s.slice(0, cut), config = s.slice(cut + 1);
    if (!manifests.has(url)) {
      if (/^[a-z][a-z0-9+.-]*:/i.test(url) || url.startsWith("/")) throw new LoadError("family links must be relative paths on this site");
      const source = new UrlSource(url);
      const m = await openManifest(source, source.first);
      const ex = await experimentName(url);
      manifests.set(url, { source, m, name: ex.name, folder: ex.rel ?? url.replace(/\/?manifest\.json$/, "") });
    }
    const { source, m, name, folder } = manifests.get(url);
    const cfg = m.configs.find((c) => c.config_id === config);
    if (!cfg) throw new LoadError(`setting ${config} is not in ${name}`);
    const runs = m.runs.filter((r) => r.config_id === config);
    const tables = new Map();
    for (const r of runs) {
      const tab = await runTable(source, r);
      if (tab) tables.set(r.run_id, tab);
    }
    state.fams.push({ key: `${url}|${config}`, url, config, m, name, folder, cfg, all: runs, runs, used: runs, tables });
  }
  // Every family's release is named (UX-001): the banner lists each one with its own terms.
  for (const { m } of manifests.values()) showRelease(m);
  // One experiment: its context bar. Several: a short trail back to Results (UX-002).
  if (manifests.size === 1) {
    const [[url, x]] = [...manifests];
    // Its tab is current only when every family of the experiment is shown (UX-028).
    const all = x.m.configs.every((c) => state.fams.some((f) => f.config === c.config_id));
    await contextBar({ view: "families", url, name: x.name, configs: x.m.configs, current: all, runs: x.m.runs });
  } else {
    crumbsOnly([["Results", "../results/index.html"], [`${plural(state.fams.length, "family", "families")} from ${plural(manifests.size, "experiment")}`, null]]);
    setTitle(`${plural(state.fams.length, "family", "families")} from ${plural(manifests.size, "experiment")}`, "Compare families");
  }
  dataLine([...new Set([...manifests.values()].map((x) => x.name))].join(", "), codeOf(...[...manifests.values()].map((x) => x.m)));
  state.unit = state.fams.some((f) => f.all.some((r) => r.time_unit === "period")) ? "period" : "tick";
  $("warmup-unit").textContent = state.unit;
  // Label each family by the parameters that differ AMONG THE COMPARED FAMILIES (not within its own experiment), so a
  // setting that differs in a parameter its own experiment held fixed is never hidden. The wording is configLabels'
  // (UX-246): "the only setting" when nothing differs, "(setting N)" only for settings that would read the same.
  const { labels } = configLabels(state.fams.map((f, i) => ({ config_id: i, config_index: f.cfg.config_index, params: f.cfg.params })));
  // No ordinal (UX-228), and the experiment's name only when the families come from more than one (UX-225), so the
  // labels say what differs and nothing else. Across experiments the name already tells two equal settings apart, so
  // "(setting N)" stays only for two families of the same experiment.
  const several = new Set(state.fams.map((f) => f.name)).size > 1;
  const plain = (i) => labels.get(i).replace(/ \(setting \d+\)$/, "");
  state.fams.forEach((f, i) => {
    const twin = state.fams.some((g, j) => j !== i && g.name === f.name && plain(j) === plain(i));
    f.label = several ? `${f.name}: ${twin ? labels.get(i) : plain(i)}` : labels.get(i);
    f.setting = Object.entries(f.cfg.params).map(([k, x]) => `${k}=${x}`).join(", ") || "defaults";
  });
  // two families that would still read the same (same name, same setting) are told apart by their place in the list
  const dup = (l) => state.fams.filter((g) => g.label === l).length > 1;
  const dups = new Set(state.fams.map((f) => f.label).filter(dup));
  state.fams.forEach((f, i) => { if (dups.has(f.label)) f.label = `${f.label} (${i + 1})`; });
  const common = state.fams.map((f) => f.m.reporters.filter((r) => r.level === "model").map((r) => r.name))
    .reduce((a, b) => a.filter((x) => b.includes(x)));
  if (!common.length) throw new LoadError("these families share no model-level reporter, so there is nothing to compare");
  $("reporter").replaceChildren(...common.map((n) => el("option", { value: n, text: n })));
  fitChoice($("reporter"));
  // the x choices every family offers: the reporters they share, and a clock only where each declares it (lib/xaxis.js)
  const lists = state.fams.map((f) => xChoices(f.m.reporters, f.m.design.every, { units: false, timeWord: state.unit }));
  const choices = commonChoices(lists);
  const askedX = axis.setOptions(choices, state.unit);
  // a clock some family declares but not every one (UX-404)
  const someClock = lists.flat().find((o) => o.value === askedX && o.clock);
  if (askedX) substituted(`${clockRefused(choices, askedX) ?? (someClock ? `Not every family declares ${someClock.clock} cumulative, so "${askedX}" isn't offered as the x-axis`
    : `These families share no reporter "${askedX}" to use as the x-axis`)}; showing ${state.unit}s.`);
  $("ref").replaceChildren(...state.fams.map((f, i) => el("option", { value: String(i), text: f.label })));
  const q = new URLSearchParams(location.search);
  for (const id of ["reporter", "stat", "ref", "avg"]) if ([...$(id).options].some((o) => o.value === q.get(id))) $(id).value = q.get(id);
  if (/^\d+$/.test(q.get("warmup") ?? "")) $("warmup").value = q.get("warmup");
  for (const id of ["view", "traj-panel", "lower"]) $(id).hidden = false;
  state.phases = [...new Set(state.fams.flatMap((f) => f.all.map(phaseOf)))].sort();
  if (state.phases.length > 1) {
    $("phase").replaceChildren(...state.phases.map((p) => el("option", { value: p, text: p })));
    state.phase = state.phases.includes(q.get("phase")) ? q.get("phase") : state.phases[0];   // a shared link's phase (UX-220)
    $("phase").value = state.phase;
  }
  $("phase-wrap").hidden = state.phases.length < 2;
  state.manifests = manifests;
  state.common = common;
  applyPhase();
  status($("status"), `Opened ${plural(state.fams.length, "family", "families")} from ${plural(manifests.size, "experiment")}; every table's hash checked.`);
  drawSteps();
  render();
}

// The next steps once families are shown (path map): change them on Results (at the first family's experiment), and
// clear the saved choice when there is one to clear (no button that does nothing).
function drawSteps() {
  const clear = readBasket().length ? clearStep(() => { drawSteps(); $("next").querySelector(".cta")?.focus(); status($("status"), "The saved choice is cleared; the families shown stay until you leave this page."); }) : null;
  // Within-period speed, offered only when these families' runs carry turn paths (speed/; Jim, 2026-11-28).
  const speed = state.fams.some((f) => f.all.some((r) => r.turn_paths)) ? { text: "Within-period speed of these families",
    href: `../speed/index.html?${state.fams.map((f) => `f=${encodeURIComponent(`${f.url}|${f.config}`)}`).join("&")}`, id: "speed" } : null;
  nextSteps($("next"), { secondary: [{ text: "Change the families", href: resultsAt(state.fams[0].url), id: "change" }, speed, clear] });
}

// The runs each family contributes: those of the chosen phase when the families span several (never a mix), and of
// those, the ones not excluded by a rule for the trajectories and means.
function applyPhase() {
  for (const f of state.fams) {
    f.runs = state.phase === null ? f.all : f.all.filter((r) => phaseOf(r) === state.phase);
    f.used = f.runs.filter((r) => !r.excluded);
  }
  drawList();
}

function drawList() {
  const manifests = state.manifests;
  const notes = [];
  if (state.phases.length > 1) {
    notes.push(`These families' runs come from ${state.phases.length} phases (${state.phases.join(", ")}). Runs of different phases are ` +
      `never compared: every chart and table on this page uses phase ${state.phase} only. Choose another phase under Families.`);
    const none = state.fams.filter((f) => !f.runs.length).map((f) => f.label);
    if (none.length) notes.push(`No runs in phase ${state.phase}: ${none.join("; ")}.`);
  }
  const differ = (what, fn) => { const v = new Set(state.fams.map(fn)); if (v.size > 1) notes.push(`The families differ in ${what}: ${[...v].join(", ")}.`); };
  differ("model", (f) => f.m.model);
  differ("steps requested", (f) => f.m.design.steps);
  differ("sampling interval", (f) => f.m.design.every);
  differ("code commit", (f) => (f.m.commits.length === 1 ? (f.m.commits[0] ?? "unknown").slice(0, 10) : "mixed"));
  // the code identity (a hash of the code's files, when recorded) is compared too: it changes with code a commit doesn't
  // name (uncommitted edits, a study's own harness), and an imported study records an identity and no commit
  differ("code identity", (f) => { const v = identities(f); return v.length === 1 ? (v[0] ?? "not recorded").slice(0, 12) : "mixed"; });
  differ("kind of host", (f) => f.m.hosts.join("+"));
  differ("start date (UTC)", (f) => (f.m.started ?? "unknown").slice(0, 10));
  if (manifests.size > 1) notes.push("These families come from different experiments, so their code can't be confirmed identical: " +
    "uncommitted changes aren't recorded, and a setting's id doesn't cover the model's declaration or its factory's defaults. " +
    "A difference between them may be a difference in code, host or time, not only in setting.");
  const cens = state.fams.map((f) => f.used.filter((r) => r.status !== "completed").length / Math.max(1, f.used.length));
  if (Math.max(...cens) - Math.min(...cens) > 0) notes.push("The families lose different shares of their runs to censoring or failure, " +
    "and the means use completed runs only, so they may describe differently selected runs (see the table).");
  const all = new Set(state.fams.flatMap((f) => f.m.reporters.filter((r) => r.level === "model").map((r) => r.name)));
  if (all.size > state.common.length) notes.push(`Reporters not recorded by every family are left out: ${[...all].filter((n) => !state.common.includes(n)).join(", ")}.`);
  const excl = state.fams.reduce((a, f) => a + f.runs.length - f.used.length, 0);
  if (excl) notes.push(`${plural(excl, "run")} excluded by a rule ${excl === 1 ? "is" : "are"} left out of the trajectories and means (see the "excluded" column).`);
  state.notes = notes;
  const head = el("tr", {}, ...["family", "experiment", "full setting", "model", "phase", "runs", "completed / censored / failed", "excluded by a rule", "seeds", "started (UTC)", "commit", "code identity"].map((c) => el("th", { scope: "col", text: c })));
  const body = state.fams.map((f) => {
    const k = { completed: 0, censored: 0, failed: 0 };
    f.runs.forEach((r) => k[r.status]++);
    const ex = f.runs.filter((r) => r.excluded);
    const phases = [...new Set(f.all.map(phaseOf))];
    // Each family opens in One family, and its experiment in Results when it came from the results server (UX-031):
    // row actions, whose own text names the row (path map).
    const place = serverPlace(f.url);
    return el("tr", {}, el("td", {}, rowAction(f.label, viewHref("ensemble", f.url, f.config))),
      el("td", {}, place ? rowAction(f.name, resultsHref(place.root, place.rel)) : f.name),
      el("td", { text: f.setting }), el("td", { text: f.m.model }),
      el("td", { text: state.phase === null ? phases.join(", ") : `${state.phase} (of ${phases.join(", ")})` }), el("td", { class: "num", text: String(f.runs.length) }),
      el("td", { text: `${k.completed} / ${k.censored} / ${k.failed}` }),
      el("td", { text: ex.length ? ex.map((r) => `${r.run_id}: excluded by rule: ${r.excluded.rule}`).join("; ") : "none" }),
      el("td", { text: f.runs.map((r) => r.seed).join(", ") }),
      el("td", { text: (f.m.started ?? "unknown").replace("T", " ").replace("Z", "") }),
      el("td", { text: f.m.commits.map((c) => (c ? c.slice(0, 10) : "unknown")).join(", ") }),
      el("td", { text: identities(f).map((c) => (c ? c.slice(0, 12) : "not recorded")).join(", ") }));
  });
  $("family-list").replaceChildren(el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table of families" },
    el("table", {}, el("thead", {}, head), el("tbody", {}, ...body))));
}

// The code identities its experiment's runs record (null where a run records none), like `commits`.
const identities = (f) => [...new Set(f.m.runs.map((r) => (typeof r.code_identity === "string" ? r.code_identity : null)))];

// Every exported row says where its numbers came from (Working Rule 1: traceable to the runs).
const ID_COLS = ["family", "experiment", "experiment folder", "setting id", "full setting", "commit"];
const ids = (f) => [f.label, f.name, f.folder, f.config, f.setting, f.m.commits.map((c) => c ?? "unknown").join(" ")];
const phaseCol = () => state.phase ?? "";

// Each run's samples of `rep`, paired with the x-axis's values (time, or the reporter chosen as `ax.x`) into points
// [x, y, t, i] (lib/xaxis.js), with what a log axis can't draw counted.
function seriesOf(f, rep, ax = null) {
  const out = [];
  for (const r of f.used) {
    const tab = f.tables.get(r.run_id);
    const y = tab ? columnOf(tab, rep) : null;
    if (!y) continue;
    const s = { run: r, t: tab.rows.map((x) => x[0]), y };
    Object.assign(s, pairPoints(s.t, ax?.x ? xColumn(tab, ax.x) ?? [] : s.t, y, { logX: ax?.logX, logY: ax?.logY }));
    out.push(s);
  }
  return out;
}

function render() {
  const rep = $("reporter").value, kind = $("stat").value;
  const warmup = Math.max(0, Number($("warmup").value) || 0);
  const ref = Number($("ref").value) || 0;
  $("warmup").disabled = kind === "final";
  const notes = [...state.notes];
  if (kind === "final" && new Set(state.fams.map((f) => f.m.design.steps)).size > 1) {
    notes.push(`The families ran for different numbers of steps, so "the run's last sample" falls at different ${state.unit}s; prefer the mean from the warm-up's end.`);
  }
  $("notices").replaceChildren(...notes.map((t) => el("p", { class: "notice", text: t })));

  // trajectories: median and 10th-90th band per family, each cut where its first runs stop; at a chosen x, over the
  // x-range all of that family's runs reach, or none when x rises and falls within its runs (lib/xaxis.js)
  const ax = axis.state, byTime = !ax.x;
  const per = state.fams.map((f) => {
    const s = seriesOf(f, rep, ax);
    const N = s.filter((x) => x.y.some(Number.isFinite)).length;
    if (!byTime) {
      const atX = bandAtX(s, [0.1, 0.5, 0.9]);
      return { f, s, N, band: atX.rows, drop: null, atX };
    }
    const all = bandByTick(s, [0.1, 0.5, 0.9]);
    const drop = all.find((b) => b.n < N);
    return { f, s, N, band: drop ? all.filter((b) => b.t < drop.t) : all, drop };
  });
  // each run's line: its samples by time, or its points at the chosen x
  const xyOf = (x) => (byTime ? { t: x.t, y: x.y } : { t: x.pts.map((q) => q[0]), y: x.pts.map((q) => q[1]) });
  const box = $("traj");
  box.replaceChildren();
  box.className = "";
  // shared axes over every family (positive values only on a log axis)
  const pos = (log) => (v) => Number.isFinite(v) && (!log || v > 0);
  const ys = per.flatMap((p) => p.s.flatMap((x) => xyOf(x).y)).filter(pos(ax.logY));
  const ts = per.flatMap((p) => p.s.flatMap((x) => xyOf(x).t)).filter(pos(ax.logX));
  const yDomain = ys.length ? d3.extent(ys) : null, xDomain = ts.length ? d3.extent(ts) : null;
  const U = state.unit;
  const X = byTime ? U : ax.x;   // the x-axis's name, in captions and tooltips
  const tOf = (t) => `${U === "period" ? "period" : "t ="} ${t}`;
  // each family's runs, at most MAX_LINES, evenly spaced in seed order; drawn under the medians as run marks
  const style = marks.state.style;
  const runLines = (p, color, pointColor = color) => {
    const step = Math.max(1, Math.ceil(p.s.length / MAX_LINES));
    return [...p.s].sort((a, b) => a.run.seed - b.run.seed).filter((_, i) => i % step === 0)
      .map((x) => ({ name: `${p.f.label}: seed ${x.run.seed}`, ...xyOf(x), color, pointColor, width: 1, marks: false, run: true,
        // its time, whatever the x-axis
        runTip: (i) => [p.f.label, `seed ${x.run.seed} (${x.run.run_id}), ${x.run.status}`,
          ...(byTime ? [tOf(x.t[i]), `${rep} ${fmt(x.y[i])}`] : [tOf(x.pts[i][2]), `${ax.x} ${fmt(x.pts[i][0])}`, `${rep} ${fmt(x.pts[i][1])}`])] }));
  };
  // the average line: each family's median (the default) or mean at each sample (Jim, 2026-11-02)
  const avg = $("avg").value, avgOf = (b) => (avg === "mean" ? b.mean : b["q0.5"]);
  const tip = (p) => (l, i) => [p.f.label, byTime ? tOf(p.band[i].t) : `${ax.x} ${fmt(p.band[i].t)}`, `${avg} ${fmt(avgOf(p.band[i]))}`, `10th–90th: ${fmt(p.band[i]["q0.1"])} to ${fmt(p.band[i]["q0.9"])}`,
    byTime ? `${plural(p.band[i].n, "run")}` : `${plural(p.band[i].n, "run")}, each interpolated to this ${ax.x}`];
  const axisOpts = { xLabel: X, xInteger: byTime, logX: ax.logX, logY: ax.logY };
  let runEvery = 1;   // every k-th sample drawn as a dot (lineChart thins very many)
  // what a log axis leaves out, counted over every run's samples, each on one axis (UX-006)
  const logOff = { ...sumDropped(per.flatMap((p) => p.s)), band: 0 };
  if (per.length <= 3) {
    const lines = [], bands = [];
    // the runs in each family's colour, lightened toward the surface so the medians stay on top
    per.forEach((p, i) => lines.push(...runLines(p, d3.interpolateRgb(cssVar(COLORS[i]), cssVar("--surface-1"))(0.45))));
    per.forEach((p, i) => {
      const c = cssVar(COLORS[i]);
      bands.push({ rows: p.band.map((b) => ({ t: b.t, lo: b["q0.1"], hi: b["q0.9"] })), fill: d3.color(c).copy({ opacity: 0.16 }).formatRgb() });
      if (byTime || p.band.length) lines.push({ name: p.f.label, p, t: p.band.map((b) => b.t), y: p.band.map(avgOf), color: c, width: 2.5 });
    });
    const legend = el("div", { class: "legend" }, ...per.map((p, i) => {
      const sw = el("span", { class: "sw" });
      sw.style.background = cssVar(COLORS[i]);
      return el("span", {}, sw, p.f.label);
    }));
    const chart = el("div", { class: "chart" });
    box.append(legend, chart);
    const drawn = lineChart(chart, { lines, bands, runStyle: style, ...axisOpts, yLabel: rep, height: 300, yDomain, xDomain,
      tip: (l, i) => tip(l.p)(l, i), empty: "No family has samples of this reporter." });
    runEvery = drawn?.runEvery ?? 1;
    logOff.band += drawn?.bandOff ?? 0;
  } else {
    box.className = "grid-2";
    const figs = per.map((p) => {   // laid out first, then drawn, so each is measured at its grid width
      const fig = el("figure", {}, el("div", { class: "chart" }), el("figcaption", { text: p.f.label }));
      box.append(fig);
      return fig;
    });
    for (const [i, p] of per.entries()) {
      const drawn = lineChart(figs[i].firstChild, { runStyle: style, lines: [...runLines(p, cssVar("--trace-line"), d3.interpolateRgb(cssVar("--series-1"), cssVar("--surface-1"))(0.4)),
        ...(byTime || p.band.length ? [{ name: p.f.label, t: p.band.map((b) => b.t), y: p.band.map(avgOf) }] : [])],
        band: p.band.map((b) => ({ t: b.t, lo: b["q0.1"], hi: b["q0.9"] })), ...axisOpts, yLabel: rep, height: 220, yDomain, xDomain, tip: tip(p),
        empty: "No samples of this reporter." });
      runEvery = Math.max(runEvery, drawn?.runEvery ?? 1);
      logOff.band += drawn?.bandOff ?? 0;
    }
  }
  const capped = per.filter((p) => p.s.length > MAX_LINES).length;
  const runsAre = style === "points" ? "Small dots: each run's samples" : "Thin lines: each run";
  // at a chosen x: which families have no average and band there, and why (lib/xaxis.js); the caption opens with what
  // is drawn (UX-008)
  const noBand = byTime ? [] : per.filter((p) => p.atX.mode === "none");
  const withBand = byTime ? per : per.filter((p) => p.atX.mode === "grid");
  const whyNot = (p) => `${p.f.label} has no ${avg} or band: ${xReason(p.atX, ax.x, p.N)}.`;
  const blanks = withBand.filter((p) => !byTime && p.atX.blank);
  const atXText = byTime ? "" : (withBand.length
    ? `${withBand.length === per.length ? "Each family's" : `For ${withBand.map((p) => p.f.label).join(" and ")}, the`} ${avg} and band are taken at a common ${ax.x}: ` +
      `each of its runs is interpolated to ${withBand[0].atX.rows.length} values of ${ax.x}, over the range all of them reach. ` : "") +
    noBand.map((p) => `${whyNot(p)} `).join("") +
    blanks.map((p) => `${p.f.label}: at ${p.atX.blank} of those values some run has a gap, so its ${avg} and band are left blank there. `).join("") +
    (noBand.length ? `Choose ${U} as the x-axis for ${noBand.length === per.length ? "the" : "every family's"} ${avg} and band. ` : "") +
    (withBand.length && ax.value !== "linear" ? `${sameOnEveryScale(avg)} ` : "");
  const logText = logNote(logOff, X, rep);
  const gaps = byTime ? "" : per.map((p) => {   // UX-401, UX-501: each family's runs drawn
    const note = clockNote(p.s.map((x) => clockCover(p.f.tables.get(x.run.run_id), ax.x)), ax.x, { timeWord: U, band: p.atX.mode === "grid" ? avg : null });
    return note && `${p.f.label}: ${note}`;
  }).filter(Boolean).join(" ");
  const opening = !byTime && !withBand.length ? `Runs only: no family has a ${avg} or band by ${ax.x}. `
    : `Each family's ${avg} ${rep} (thick line) and 10th–90th percentile (band) by ${X}, over its runs. `;
  state.trajCap = (shown) => opening + atXText +
    (shown ? `${runsAre}${per.length > 3 ? "" : ", in a lighter shade of its family's colour"}${capped ? `; at most ${MAX_LINES} runs a family, evenly spaced in seed order` : ""}` +
      (runEvery > 1 ? `; every ${runEvery}th sample, to keep the chart quick` : "") + ". "
      : `Each run's ${style === "points" ? "dots are" : "line is"} hidden (Show each run). `) +
    (byTime ? `Each ${avg} and band stops at the last ${U} all of that family's runs reached, so a late band never describes only the slower runs${shown ? "; the runs go on" : ""}. ` : "") +
    (ax.value !== "linear" ? `Scale: ${ax.label}. ` : "") +
    (logText ? `${logText} ` : "") + (gaps ? `${gaps} ` : "") +
    (avg === "mean" ? "Bands and mean lines include censored runs up to where each was cut off; the means of one value per run (below) use completed runs only. "
      : "Bands include censored runs up to where each was cut off; the means use completed runs only. ") +
    (per.length > 3 ? "More than three families: one chart each, on shared axes." : "Shared axes; colours match the legend.") +
    (Math.min(...per.map((p) => p.N)) < 10 ? " With fewer than ten runs a band is close to the lowest-to-highest range." : "") +
    coinciding(per, avgOf);
  $("traj-cap").textContent = state.trajCap(marks.state.shown);
  // families with no band at a chosen x: the reason, announced as the x changes (UX-005), before the table of the rest
  $("traj-twin").replaceChildren(...(noBand.length ? [el("p", { class: "notice info", role: "status", text: `No band by ${ax.x}: ${noBand.map(whyNot).join(" ")}` })] : []), tableTwin({ caption: `median, band and mean by family and ${X}`, columns: [...ID_COLS, byTime ? (U === "period" ? "period" : "t") : ax.x, "runs", "q0.1", "median", "q0.9", "mean"],
    rows: per.flatMap((p) => p.band.map((b) => [...ids(p.f), b.t, b.n, b["q0.1"], b["q0.5"], b["q0.9"], b.mean])), numeric: [6, 7, 8, 9, 10, 11], filename: "families-band.csv" }));

  // one value per run -> each family's mean of completed runs
  const stats = per.map((p) => {
    const vals = p.s.filter((x) => x.run.status === "completed").map((x) => runStatistic(x.t, x.y, kind, warmup).value).filter(Number.isFinite);
    // each run's value for the chart: completed filled, censored hollow (its value at the cut-off, left out of the mean)
    const points = p.s.filter((x) => x.run.status !== "failed").map((x) => { const v = runStatistic(x.t, x.y, kind, warmup).value;
      return { value: v, hollow: x.run.status === "censored", tip: [p.f.label, `seed ${x.run.seed} (${x.run.run_id}), ${x.run.status}`, `${fmt(v)}${x.run.status === "censored" ? " (at the cut-off; not in the mean)" : ""}`] }; });
    return { p, vals, points, ci: meanCI(vals), cens: p.s.filter((x) => x.run.status === "censored").length, failed: p.f.used.filter((r) => r.status === "failed").length,
      excl: p.f.runs.length - p.f.used.length };
  });
  const what = kind === "final" ? `${rep} at each run's last sample` : `mean ${rep} from ${U} ${warmup}`;
  dotInterval($("est"), { xLabel: what, rows: stats.map((s, i) => ({ key: String(i), label: s.p.f.label, estimate: s.ci.mean, lo: s.ci.lo, hi: s.ci.hi, points: s.points,
    note: s.ci.n === 0 && s.cens ? `n = 0 (${s.cens} censored)` : `n = ${s.ci.n}`, tip: [s.p.f.label, `mean ${fmt(s.ci.mean)}`, s.ci.lo === null ? "no interval (fewer than two runs)" : `${fmt(s.ci.lo)} to ${fmt(s.ci.hi)}`, `${plural(s.ci.n, "completed run")}`] })) });
  const left = stats.filter((s) => s.cens || s.failed || s.excl).map((s) => `${s.p.f.label}: ${s.cens} censored, ${s.failed} failed, ${s.excl} excluded by a rule`);
  state.estCap = (shown) => `The mean of ${what} over each family's completed runs (large dot with a dark ring), with ${MEAN_CI_METHOD} (line). ` +
    (shown ? "Behind them, the value of each completed or censored run: filled, completed; hollow, censored (its value at the cut-off). " +
      "Failed runs and runs excluded by a rule are not drawn. "
      : "Each run's value is hidden (Show each run). ") +
    "Censored, failed and excluded runs are left out of the mean" +
    (left.length ? ` (${left.join("; ")}).` : "; none here.") + (state.phase !== null ? ` Phase ${state.phase} only.` : "");
  marks.apply();   // puts the choice back on the redrawn runs, and writes the caption
  $("est-twin").replaceChildren(tableTwin({ caption: "each family's mean", columns: [...ID_COLS, "statistic", "completed runs", "mean", "low", "high", "censored left out", "failed", "excluded by a rule, left out", "phase"],
    rows: stats.map((s) => [...ids(s.p.f), what, s.ci.n, s.ci.mean, s.ci.lo, s.ci.hi, s.cens, s.failed, s.excl, phaseCol()]), numeric: [7, 8, 9, 10, 11, 12, 13], filename: "families-means.csv" }));

  // differences from the reference family
  const r0 = stats[ref];
  const diffs = stats.map((s, i) => ({ s, i, w: welch(s.vals, r0.vals) })).filter((d) => d.i !== ref);
  $("diff-h").textContent = `Differences from ${r0.p.f.label} (descriptive, not a test)`;
  dotInterval($("diff"), { xLabel: `difference in ${what} (descriptive, not a test)`, reference: 0, rows: diffs.map((d) => ({ key: String(d.i), label: d.s.p.f.label,
    estimate: d.w.diff, lo: d.w.lo, hi: d.w.hi, note: `${d.w.na} vs ${d.w.nb}`,
    tip: [`${d.s.p.f.label} minus the reference`, `difference ${fmt(d.w.diff)}`, d.w.lo === null ? "no interval (too few runs or no spread)" : `${fmt(d.w.lo)} to ${fmt(d.w.hi)}`, `${d.w.na} vs ${d.w.nb} completed runs`] })) });
  $("diff-cap").textContent = `Each family's mean minus the reference family's (${r0.p.f.label}), with ${WELCH_METHOD}. Descriptive: ` +
    `${plural(diffs.length, "interval")} at 95% each, with no correction for making several comparisons, and no test or verdict. ` +
    "Families from different experiments may also differ in code or host (see the notes under Families)." + (state.phase !== null ? ` Phase ${state.phase} only.` : "");
  $("diff-twin").replaceChildren(tableTwin({ caption: "differences from the reference", columns: [...ID_COLS, "minus (reference)", "reference experiment folder", "reference setting id", "statistic", "difference", "low", "high", "Welch df", "n", "n reference", "phase"],
    rows: diffs.map((d) => [...ids(d.s.p.f), r0.p.f.label, r0.p.f.folder, r0.p.f.config, what, d.w.diff, d.w.lo, d.w.hi, d.w.df, d.w.na, d.w.nb, phaseCol()]), numeric: [10, 11, 12, 13, 14, 15], filename: "families-differences.csv" }));
}

// No families in the address (the page was opened from the nav): offer the families chosen on Results (UX-006).
// Families whose average lines (`avgOf`: median or mean) are the same at every point draw over each other, so one can't
// be seen (UX-231): say so.
function coinciding(per, avgOf) {
  const key = (p) => JSON.stringify(p.band.map((b) => [b.t, avgOf(b)]));
  const groups = new Map();
  for (const p of per) if (p.band.length) groups.set(key(p), [...(groups.get(key(p)) ?? []), p.f.label]);
  const same = [...groups.values()].filter((g) => g.length > 1);
  return same.map((g) => ` The lines of ${g.join(" and ")} coincide: they are drawn over each other.`).join("");
}

// A link naming one family shows that family and asks for another (UX-218), as the saved choice does, rather than
// read as if nothing were chosen.
async function offerLinked(spec) {
  const cut = spec.lastIndexOf("|");
  const url = spec.slice(0, cut), config = spec.slice(cut + 1);
  if (/^[a-z][a-z0-9+.-]*:/i.test(url) || url.startsWith("/")) throw new LoadError("family links must be relative paths on this site");
  const source = new UrlSource(url);
  const m = await openManifest(source, source.first);
  const { name } = await experimentName(url);
  const label = configLabels(m.configs).labels.get(config);
  if (!label) throw new LoadError(`setting ${config} is not in ${name}`);
  status($("status"), "This link names one family; choose at least one more to compare.", "warn");
  dataLine(name, codeOf(m));   // which experiment the family is from (orientation)
  $("chosen").replaceChildren(el("p", {}, el("strong", { text: `${name}: ${label}` })),
    el("p", {}, "In Results, tick \"compare\" beside it and at least one more family; they may come from different experiments."),
    oneSteps(url, config));
}

// One family named or chosen (path map): choose another on Results at its experiment; or open it. `extra` adds a step.
function oneSteps(url, config, extra = null) {
  return nextSteps(null, { primary: { text: "Choose another family", href: resultsAt(url), id: "choose" },
    secondary: [{ text: "Open this family", href: viewHref("ensemble", url, config), id: "family" }, extra] });
}

function offerChosen() {
  const b = readBasket();
  // After a clear, the next state's first step takes the focus, so it is not lost with the button that went.
  const clear = clearStep(() => { offerChosen(); $("chosen").querySelector(".cta")?.focus(); });
  if (b.length >= 2) {
    const href = `index.html?${b.map((x) => `f=${encodeURIComponent(`${x.manifest}|${x.config}`)}`).join("&")}`;
    status($("status"), `You have chosen ${plural(b.length, "family", "families")} on Results.`);
    $("chosen").replaceChildren(el("ul", {}, ...b.map((x) => el("li", { text: x.label }))),
      nextSteps(null, { primary: { text: `Compare these ${b.length} families`, href, id: "compare" },
        secondary: [{ text: "Change the families", href: resultsAt(b[0].manifest), id: "change" }, clear] }));
    return;
  }
  status($("status"), b.length === 1 ? "One family chosen; choose at least one more." : "No families chosen yet.", "warn");
  // The one chosen family: its name, and the steps on (UX-031; path map): another family, this one, or clear it.
  if (b.length === 1) {
    $("chosen").replaceChildren(el("p", {}, el("strong", { text: b[0].label })),
      el("p", {}, "In Results, tick \"compare\" beside at least one more family; it may come from a different experiment."),
      oneSteps(b[0].manifest, b[0].config, clear));
    return;
  }
  $("chosen").replaceChildren(el("p", {}, "In Results, open an experiment and tick \"compare\" beside two or more families; they may come from different experiments."),
    nextSteps(null, { primary: { text: "Open your results", href: "../results/index.html", id: "results" },
      secondary: [{ text: "Try the example", href: EXAMPLE, id: "example" }] }));
}
