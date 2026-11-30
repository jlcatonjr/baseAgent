// Within-period speed: for one or more families (the runs of one setting each), how fast their markets realize a
// period's gains, turn by turn, from each run's `turn_paths` (lib/load.js; baseagent/analytics/speed.py), and whether
// that changes from period 1 to the later periods. Families are loaded from ?f=<manifest URL>|<config_id>, repeated,
// as on Compare families. Descriptive only: each family on its own, the run as the unit, nothing pooled across
// families, no test and no verdict. Runs excluded by a rule are left out; runs of different phases are never mixed.
// Definitions: lib/speed.js (agenticStats Projects/within-period-speed/, D1, c0917f18).
import { configLabels, experimentName, LoadError, openManifest, UrlSource } from "../lib/load.js";
import { dotInterval, lineChart } from "../lib/charts.js";
import { crumbsOnly, resultsHref, serverPlace, setTitle, syncAddress } from "../lib/context.js";
import { bandByTick, MEAN_CI_METHOD, meanCI, quantile } from "../lib/stats.js";
import { codeOf, cssVar, dataLine, el, fitChoice, fmt, initHeader, keepFocus, nextSteps, onResize, plural, readBasket, showRelease, status, tableTwin } from "../lib/ui.js";
import { PERIOD_SETS, reachCurve, runSpeed, tauSummary, THRESHOLDS } from "../lib/speed.js";

const d3 = window.d3;
const $ = (id) => document.getElementById(id);
const state = { fams: [], phases: [], phase: null };
const NO_PHASE = "(no phase recorded)";
const phaseOf = (r) => r.phase ?? NO_PHASE;
const COLORS = ["--series-1", "--series-2", "--series-3"];
const pct = (q) => `${Math.round(q * 100)}%`;
const SHARES = ["qf", "qm"]; // share of the period's final gains (turns-to and change panels); share of the maximum gains (reach panel)
const resultsAt = (url) => { const place = serverPlace(url); return place ? resultsHref(place.root, place.rel) : "../results/index.html"; };
const ID_COLS = ["family", "experiment", "experiment folder", "setting id", "full setting"];
const ids = (f) => [f.label, f.name, f.folder, f.config, f.setting];

initHeader();
document.querySelector("[data-pin]").pinLabel = () => `Settings for the charts below (each panel says which apply): ${plural(state.fams.length, "family", "families")}`;
$("periods").replaceChildren(...PERIOD_SETS.map(([v, t]) => el("option", { value: v, text: t })));
for (const id of SHARES) { $(id).replaceChildren(...THRESHOLDS.map((q) => el("option", { value: String(q), text: pct(q) }))); $(id).value = "0.9"; }
const redraw = () => state.fams.length && keepFocus(render);
const keep = () => syncAddress({ path: $("path").value === "level" ? null : $("path").value,
  periods: $("periods").value === "all" ? null : $("periods").value,
  qf: $("qf").value === "0.9" ? null : $("qf").value, qm: $("qm").value === "0.9" ? null : $("qm").value,
  phase: state.phases.length > 1 ? state.phase : null });
for (const id of ["path", "periods", ...SHARES]) $(id).addEventListener("change", () => { keep(); redraw(); });
$("phase").addEventListener("change", () => { if (!state.fams.length) return; state.phase = $("phase").value; keep(); applyPhase(); redraw(); });
onResize($("pathchart"), redraw);
load().catch((e) => status($("status"), e instanceof LoadError ? e.message : `Could not load the families: ${e.message}`, "error"));

async function load() {
  const specs = new URLSearchParams(location.search).getAll("f");
  if (!specs.length) return offerChosen();
  const manifests = new Map();
  for (const s of specs) {
    const cut = s.lastIndexOf("|");
    const url = s.slice(0, cut), config = s.slice(cut + 1);
    if (cut < 1 || /^[a-z][a-z0-9+.-]*:/i.test(url) || url.startsWith("/")) throw new LoadError("family links must be relative paths on this site");
    if (!manifests.has(url)) {
      const source = new UrlSource(url);
      const m = await openManifest(source, source.first);
      const ex = await experimentName(url);
      manifests.set(url, { m, name: ex.name, folder: ex.rel ?? url.replace(/\/?manifest\.json$/, "") });
    }
    const { m, name, folder } = manifests.get(url);
    const cfg = m.configs.find((c) => c.config_id === config);
    if (!cfg) throw new LoadError(`setting ${config} is not in ${name}`);
    state.fams.push({ url, config, m, name, folder, cfg, all: m.runs.filter((r) => r.config_id === config) });
  }
  for (const { m } of manifests.values()) showRelease(m);
  const what = `${plural(state.fams.length, "family", "families")} from ${plural(manifests.size, "experiment")}`;
  crumbsOnly([["Results", "../results/index.html"], [what, null]]);
  setTitle(what, "Within-period speed");
  dataLine([...new Set([...manifests.values()].map((x) => x.name))].join(", "), codeOf(...[...manifests.values()].map((x) => x.m)));
  // Labels: the parameters that differ among the families shown (as on Compare families).
  const { labels } = configLabels(state.fams.map((f, i) => ({ config_id: i, config_index: f.cfg.config_index, params: f.cfg.params })));
  // The same rule as families.js (a shared helper in lib/ is the recorded follow-up, so the two pages cannot drift).
  const several = new Set(state.fams.map((f) => f.name)).size > 1;
  const plain = (i) => labels.get(i).replace(/ \(setting \d+\)$/, "");
  state.fams.forEach((f, i) => {
    const twin = state.fams.some((g, j) => j !== i && g.name === f.name && plain(j) === plain(i));
    f.label = several ? `${f.name}: ${twin ? labels.get(i) : plain(i)}` : labels.get(i);
    f.setting = Object.entries(f.cfg.params).map(([k, x]) => `${k}=${x}`).join(", ") || "defaults";
  });
  const dups = new Set(state.fams.map((f) => f.label).filter((l, i, a) => a.indexOf(l) !== i));
  state.fams.forEach((f, i) => { if (dups.has(f.label)) f.label = `${f.label} (${i + 1})`; });
  const q = new URLSearchParams(location.search);
  for (const id of ["path", "periods", ...SHARES]) if ([...$(id).options].some((o) => o.value === q.get(id))) $(id).value = q.get(id);
  for (const id of ["path", "periods", ...SHARES]) fitChoice($(id));
  state.phases = [...new Set(state.fams.flatMap((f) => f.all.map(phaseOf)))].sort();
  if (state.phases.length > 1) {
    $("phase").replaceChildren(...state.phases.map((p) => el("option", { value: p, text: p })));
    state.phase = state.phases.includes(q.get("phase")) ? q.get("phase") : state.phases[0];
    $("phase").value = state.phase;
  }
  $("phase-wrap").hidden = state.phases.length < 2;
  $("view").hidden = false;
  applyPhase();
  nextSteps($("next"), { secondary: [{ text: "Change the families", href: resultsAt(state.fams[0].url), id: "change" },
    ...(state.fams.length > 1 ? [{ text: "Compare these families' measures", href: `../families/index.html?${state.fams.map((f) => `f=${encodeURIComponent(`${f.url}|${f.config}`)}`).join("&")}`, id: "families" }] : [])] });
  const withPaths = state.fams.reduce((s, f) => s + f.paths.length, 0);
  status($("status"), withPaths ? `Opened ${what}; its data files were verified against their recorded hashes.`
    : `Opened ${what}, but none of their runs carries turn paths, so there is nothing to draw.`, withPaths ? "info" : "warn");
  render();
}

// The runs each family contributes: those of the chosen phase (never a mix), not excluded by a rule, with turn paths.
function applyPhase() {
  for (const f of state.fams) {
    f.runs = state.phase === null ? f.all : f.all.filter((r) => phaseOf(r) === state.phase);
    f.used = f.runs.filter((r) => !r.excluded);
    f.paths = f.used.filter((r) => r.turn_paths);
  }
  const notes = [];
  if (state.phases.length > 1) notes.push(`These families' runs come from ${state.phases.length} phases (${state.phases.join(", ")}); every chart uses phase ${state.phase} only.`);
  const none = state.fams.filter((f) => !f.paths.length).map((f) => f.label);
  if (none.length && none.length < state.fams.length) notes.push(`No run carries turn paths in: ${none.join("; ")}. Those families are listed but not drawn.`);
  const how = state.fams.every((f) => !f.paths.length) ? el("p", { class: "notice info", role: "status" }, "Turn paths are added when results are imported with ",
    el("code", { text: "--turn-paths FILE" }), " (", el("code", { text: "python -m baseagent.analytics.adapters.exp1" }), "); the file is written by ",
    el("code", { text: "experiments/harness/exp1_turn_paths.py" }), ".") : null;
  const turns = new Set(state.fams.flatMap((f) => f.paths.map((r) => r.turn_paths.turns)));
  if (turns.size > 1) notes.push(`The families allow different numbers of turns per period (${[...turns].sort((a, b) => a - b).join(", ")}); the paths are drawn on one turn axis.`);
  $("notices").replaceChildren(...notes.map((n) => el("p", { class: "notice info", role: "status", text: n })), ...(how ? [how] : []));
  $("family-list").replaceChildren(el("ul", {}, ...state.fams.map((f) => el("li", { text:
    `${f.label}: ${plural(f.runs.length, "run")}${f.runs.length - f.used.length ? ` (${f.runs.length - f.used.length} excluded by a rule)` : ""}, ${f.paths.length} with turn paths` }))));
}

function render() {
  const which = $("periods").value, kind = $("path").value, qf = Number($("qf").value), qm = Number($("qm").value);
  const periodWord = PERIOD_SETS.find(([v]) => v === which)[1];
  const per = state.fams.map((f, i) => ({ f, i, speeds: f.paths.map((r) => runSpeed(r, which, kind)).filter(Boolean) }))
    .filter((p) => p.speeds.length);
  for (const id of ["path-panel", "lower", "ad-panel", "change-panel"]) $(id).hidden = !per.length;
  if (!per.length) return;
  drawPaths(per, kind, periodWord);
  drawTau(per, qf, periodWord);
  drawReach(per, qm, periodWord);
  drawAD(per, periodWord);
  drawChange();
}

const colorOf = (i, n) => (n <= 3 ? cssVar(COLORS[i]) : cssVar("--series-1"));
const turnsOf = (n) => Array.from({ length: n }, (_, t) => t + 1);

function drawPaths(per, kind, periodWord) {
  const what = kind === "shape" ? "share of the period's final gains" : "share of the maximum gains";
  const band = per.map((p) => ({ p, rows: bandByTick(p.speeds.filter((s) => s.meanPath).map((s) => ({ t: turnsOf(s.turns), y: s.meanPath })), [0.1, 0.9]) }));
  const box = $("pathchart");
  box.replaceChildren();
  const tip = (b) => (l, i) => [l.name, `turn ${l.t[i]}`, `mean ${fmt(l.y[i])}`, `10th–90th percentile of runs ${fmt(b.rows[i]["q0.1"])} to ${fmt(b.rows[i]["q0.9"])}`, `${plural(b.rows[i].n, "run")}`];
  const one = per.length <= 3;
  $("path-h").textContent = kind === "shape" ? "Gains realized by turn: share of the period's final gains (shape, timing only)" : "Gains realized by turn: share of the maximum gains (level)";
  if (one) {
    const legend = el("div", { class: "legend" }, ...band.map((b, k) => { const sw = el("span", { class: "sw" }); sw.style.background = colorOf(k, per.length); return el("span", {}, sw, b.p.f.label); }));
    const chart = el("div", { class: "chart" });
    box.append(legend, chart);
    lineChart(chart, { xLabel: "turn", yLabel: what, height: 300,
      lines: band.map((b, k) => ({ name: b.p.f.label, b, t: b.rows.map((r) => r.t), y: b.rows.map((r) => r.mean), color: colorOf(k, per.length), width: 2.5 })),
      bands: band.map((b, k) => ({ rows: b.rows.map((r) => ({ t: r.t, lo: r["q0.1"], hi: r["q0.9"] })), fill: d3.color(colorOf(k, per.length)).copy({ opacity: 0.16 }).formatRgb() })),
      tip: (l, i) => tip(l.b)(l, i), empty: "No family has a path to draw." });
  } else {
    const els = band.map((b) => { const fig = el("figure", {}, el("div", { class: "chart" }), el("figcaption", { text: b.p.f.label })); box.append(fig); return fig; });
    band.forEach((b, k) => lineChart(els[k].firstChild, { xLabel: "turn", yLabel: what, height: 220,
      lines: [{ name: b.p.f.label, t: b.rows.map((r) => r.t), y: b.rows.map((r) => r.mean) }],
      band: b.rows.map((r) => ({ t: r.t, lo: r["q0.1"], hi: r["q0.9"] })), tip: tip(b), empty: "No path to draw." }));
  }
  box.className = one ? "" : "grid-2";
  const shapeLeft = per.map((p) => p.speeds.reduce((s, x) => s + x.nonPositive, 0)).reduce((a, b) => a + b, 0);
  $("path-cap").textContent = `Uses Path and Periods. Each family's mean ${what} by the end of each turn (thick line), averaged first over each run's ${periodWord}, then over its runs; ` +
    `the shaded band runs from the 10th to the 90th percentile of the runs. ` + (one ? "Colours match the legend." : "More than three families: one chart each, on shared axes. ") +
    (kind === "shape" ? ` Periods with no positive gains have no shape path and are left out (${shapeLeft} here).` : "");
  $("path-twin").replaceChildren(tableTwin({ caption: `mean ${what} by family and turn`, columns: [...ID_COLS, "turn", "runs", "10th percentile", "mean", "90th percentile"],
    rows: band.flatMap((b) => b.rows.map((r) => [...ids(b.p.f), r.t, r.n, r["q0.1"], r.mean, r["q0.9"]])), numeric: [5, 6, 7, 8, 9], filename: "speed-paths.csv" }));
}

function drawTau(per, q, periodWord) {
  const sums = per.map((p) => ({ p, s: tauSummary(p.speeds, q, quantile) }));
  $("tau-h").textContent = `Turns to ${pct(q)} of the period's own final gains`;
  dotInterval($("tau"), { xLabel: `turn at which ${pct(q)} of the period's final gains is reached (median, with the 25th to 75th percentile)`,
    rows: sums.map(({ p, s }) => ({ key: String(p.i), label: p.f.label, estimate: s.median, lo: s.q25, hi: s.q75, note: `${s.n} periods, ${p.speeds.length} runs`,
      tip: [p.f.label, s.median === null ? "no period with positive gains" : `median turn ${fmt(s.median)}`, s.q25 === null ? "" : `25th–75th percentile ${fmt(s.q25)} to ${fmt(s.q75)}`, `${plural(s.n, "period")}`].filter(Boolean) })) });
  const left = sums.reduce((a, x) => a + x.s.undefined, 0);
  $("tau-cap").textContent = `Uses Periods and Share of final gains; Path does not apply. For each family, over its runs' ${periodWord}: the median turn by whose end ${pct(q)} of the period's own final gains had been realized, ` +
    `with the 25th to 75th percentile. These count periods, pooled over each family's runs. Turns are whole numbers, so medians move in steps. ` +
    `Left out: ${plural(left, "period")} with no positive gains.`;
  const rows = per.flatMap((p) => THRESHOLDS.map((t) => { const s = tauSummary(p.speeds, t, quantile); return [...ids(p.f), pct(t), s.n, s.median, s.q25, s.q75, s.undefined]; }));
  $("tau-twin").replaceChildren(tableTwin({ caption: "turns to a share of the period's final gains", columns: [...ID_COLS, "share", "periods", "median turn", "25th percentile", "75th percentile", "periods with no positive gains"],
    rows, numeric: [6, 7, 8, 9, 10], filename: "speed-turns-to-final.csv" }));
}

function drawReach(per, q, periodWord) {
  const curves = per.map((p) => ({ p, c: reachCurve(p.speeds, q) }));
  $("reach-h").textContent = `Periods reaching ${pct(q)} of the maximum gains`;
  const box = $("reach");
  box.replaceChildren();
  const few = per.length <= 3;
  const pctOf = (v) => (v === null ? "–" : `${fmt(100 * v, 3)}%`);
  const tip = (l, i) => [l.name, `turn ${l.t[i]}`, `${fmt(l.y[i])} of ${plural(l.c.n, "period")} reached ${pct(q)} by then`, `never: ${pctOf(l.c.never)} of the periods`];
  // the share that never reaches it, beside the chart (UX-007): an outcome, so it is shown, not only in the caption
  box.append(el("div", { class: "legend" }, ...curves.map(({ p, c }, k) => {
    const sw = el("span", { class: "sw" });
    sw.style.background = few ? colorOf(k, per.length) : cssVar("--series-1");
    return el("span", {}, sw, `${p.f.label} (never: ${pctOf(c.never)} of ${plural(c.n, "period")})`);
  })));
  if (few) {
    const chart = el("div", { class: "chart" });
    box.append(chart);
    lineChart(chart, { xLabel: "turn", yLabel: `share of periods at ${pct(q)} of the maximum gains`, height: 260,
      lines: curves.map(({ p, c }, k) => ({ name: p.f.label, c, t: turnsOf(c.turns), y: c.reached, color: colorOf(k, per.length), width: 2.5 })),
      tip, empty: "No family has a period to count." });
  } else {
    const grid = el("div", { class: "grid-2" });
    box.append(grid);
    const figs = curves.map(({ p }) => { const fig = el("figure", {}, el("div", { class: "chart" }), el("figcaption", { text: p.f.label })); grid.append(fig); return fig; });
    curves.forEach(({ p, c }, k) => lineChart(figs[k].firstChild, { xLabel: "turn", yLabel: `share at ${pct(q)} of the maximum`, height: 200,
      lines: [{ name: p.f.label, c, t: turnsOf(c.turns), y: c.reached }], tip, empty: "No period to count." }));
  }
  $("reach-cap").textContent = `Uses Periods and Share of maximum gains; Path does not apply. For each family, over its runs' ${periodWord}: the share of periods whose gains had reached ${pct(q)} of the maximum by the end of each turn. ` +
    "These count periods, pooled over each family's runs. A period that never reaches it is an observed outcome, not a missing one; the legend gives each family's share that never does." +
    (few ? " Colours match the legend." : " More than three families: one chart each, on shared axes.");
  $("reach-twin").replaceChildren(tableTwin({ caption: `share of periods reaching ${pct(q)} of the maximum gains, by turn`, columns: [...ID_COLS, "turn", "periods", "share reached", "share never"],
    rows: curves.flatMap(({ p, c }) => c.reached.map((v, t) => [...ids(p.f), t + 1, c.n, v, c.never])), numeric: [5, 6, 7, 8], filename: "speed-reach.csv" }));
}

function drawAD(per, periodWord) {
  const stats = per.map((p) => ({ p, a: meanCI(p.speeds.map((s) => s.A)), d: meanCI(p.speeds.map((s) => s.D)) }));
  dotInterval($("ad"), { xLabel: "time-weighted efficiency: the mean share of the maximum gains in hand over the turns",
    rows: stats.map(({ p, a }) => ({ key: String(p.i), label: p.f.label, estimate: a.mean, lo: a.lo, hi: a.hi, note: `n = ${a.n}`,
      tip: [p.f.label, `mean ${fmt(a.mean)}`, a.lo === null ? "no interval (fewer than two runs)" : `${fmt(a.lo)} to ${fmt(a.hi)}`, `${plural(a.n, "run")}`] })) });
  $("ad-cap").textContent = `Chart: time-weighted efficiency; delay loss is in the table. Uses Periods; Path and Share do not apply. Each family's mean time-weighted efficiency over its runs (each run averaged over its ${periodWord}), with ${MEAN_CI_METHOD}. ` +
    "The table adds delay loss: the period's efficiency minus its time-weighted efficiency.";
  $("ad-twin").replaceChildren(tableTwin({ caption: "time-weighted efficiency and delay loss", columns: [...ID_COLS, "runs", "time-weighted efficiency", "efficiency low", "efficiency high", "delay loss", "delay loss low", "delay loss high"],
    rows: stats.map(({ p, a, d }) => [...ids(p.f), a.n, a.mean, a.lo, a.hi, d.mean, d.lo, d.hi]), numeric: [5, 6, 7, 8, 9, 10, 11], filename: "speed-time-weighted.csv" }));
}

// Period 1 against the later periods, within each run (a paired difference), whatever the Periods choice: the place to
// review whether speed changes across periods.
function drawChange() {
  const q = Number($("qf").value), kind = $("path").value;
  const per = state.fams.map((f, i) => {
    const pairs = f.paths.map((r) => ({ a: runSpeed(r, "first", kind), b: runSpeed(r, "later", kind) })).filter((x) => x.a && x.b);
    const diff = meanCI(pairs.map((x) => x.b.A - x.a.A));
    const dd = meanCI(pairs.map((x) => x.b.D - x.a.D));
    const tf = tauSummary(pairs.map((x) => x.a), q, quantile), tl = tauSummary(pairs.map((x) => x.b), q, quantile);
    return { f, i, pairs, diff, dd, first: meanCI(pairs.map((x) => x.a.A)), later: meanCI(pairs.map((x) => x.b.A)),
      dFirst: meanCI(pairs.map((x) => x.a.D)), dLater: meanCI(pairs.map((x) => x.b.D)), tf, tl };
  }).filter((p) => p.pairs.length);
  $("change-panel").hidden = !per.length;
  if (!per.length) return;
  dotInterval($("change"), { xLabel: "later periods minus period 1, in time-weighted efficiency (within each run)", reference: 0,
    rows: per.map((p) => ({ key: String(p.i), label: p.f.label, estimate: p.diff.mean, lo: p.diff.lo, hi: p.diff.hi, note: `n = ${p.diff.n}`,
      tip: [p.f.label, `difference ${fmt(p.diff.mean)}`, p.diff.lo === null ? "no interval (fewer than two runs)" : `${fmt(p.diff.lo)} to ${fmt(p.diff.hi)}`, `${plural(p.diff.n, "run")}`] })) });
  $("change-cap").textContent = "Always period 1 against periods 2 onward: the Periods choice does not apply here; Share of final gains sets the table's turn columns. " +
    `For each run: its mean time-weighted efficiency over periods 2 onward minus its period 1 value; the dot is the mean over the runs, with ${MEAN_CI_METHOD}. ` +
    "A difference near zero is consistent with little change in time-weighted efficiency; it is not evidence of no change. That measure moves with both how much " +
    "of the gains is realized and how early, so the table adds the change in delay loss, which measures timing alone, and the median turn to " +
    `${pct(q)} of the final gains in each. Descriptive, not a test.`;
  $("change-twin").replaceChildren(tableTwin({ caption: "period 1 against the later periods", columns: [...ID_COLS, "runs", "period 1: time-weighted efficiency", "later: time-weighted efficiency", "difference", "low", "high",
    `period 1: median turn to ${pct(q)}`, `later: median turn to ${pct(q)}`, "period 1: delay loss", "later: delay loss", "difference in delay loss", "delay loss difference low", "delay loss difference high"],
    rows: per.map((p) => [...ids(p.f), p.diff.n, p.first.mean, p.later.mean, p.diff.mean, p.diff.lo, p.diff.hi, p.tf.median, p.tl.median,
      p.dFirst.mean, p.dLater.mean, p.dd.mean, p.dd.lo, p.dd.hi]), numeric: [5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17], filename: "speed-period-change.csv" }));
}

// No families in the address: offer the families chosen on Results.
function offerChosen() {
  const b = readBasket();
  if (b.length) {
    const href = `index.html?${b.map((x) => `f=${encodeURIComponent(`${x.manifest}|${x.config}`)}`).join("&")}`;
    status($("status"), `You have chosen ${plural(b.length, "family", "families")} on Results.`);
    $("chosen").replaceChildren(el("ul", {}, ...b.map((x) => el("li", { text: x.label }))),
      nextSteps(null, { primary: { text: `Show the speed of ${b.length === 1 ? "this family" : `these ${b.length} families`}`, href, id: "show" },
        secondary: [{ text: "Change the families", href: resultsAt(b[0].manifest), id: "change" }] }));
    return;
  }
  status($("status"), "No families chosen yet.", "warn");
  $("chosen").replaceChildren(el("p", {}, "In Results, open an experiment and tick \"compare\" beside one or more families whose runs carry turn paths."),
    nextSteps(null, { primary: { text: "Open your results", href: "../results/index.html", id: "results" } }));
}
