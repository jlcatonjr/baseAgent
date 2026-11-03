// R1 Analysis file page (report 06 §6.2): displays a baseagent-analysis/v1 or v2 (DRAFT) file and never computes.
// Every number and label on the page is read from the file; the page only groups comparisons by band and unit, so that
// each chart has one axis, and flags a comparison declared after its data. v2 (plan P3): every interval a comparison
// reports is drawn, one line style per interval kind, each labelled with its kind and its level ("level not stated"
// when the file gives none; a level is never inferred), and the file's `details` and `qualifiers` are shown as written.
import { setTitle } from "../lib/context.js";
import { LoadError, parseJSON } from "../lib/load.js";
import { dotInterval } from "../lib/charts.js";
import { bindTip, cssVar, dataLine, el, fmt, initHeader, onResize, openPanel, pageContents, showRelease, status, tableTwin } from "../lib/ui.js";

const $ = (id) => document.getElementById(id);
// Headings by the file's `band` field. A comparison with none is described by what the file does not say (UX-106):
// the word "band" is kept out of the panel for it, since the charts' bands mean something else.
const BANDS = { primary: "Primary", secondary: "Secondary", none: "Comparisons the file does not rank as primary or secondary" };
const CAPTIONS = { primary: "Primary comparisons", secondary: "Secondary comparisons", none: BANDS.none };
const DATE = /^\d{4}-\d{2}-\d{2}/;
let doc = null;

initHeader();
openPanel($("open"), { kinds: ["file"], params: ["analysis"], statusNode: $("status"), onOpen, results: false,
  what: "the comparisons an analysis file reports (baseagent-analysis/v1 or v2), drawn as the file states them",
  example: "index.html?analysis=../fixtures/example.analysis.json" });
onResize($("bands"), () => doc && drawBands());

const isNum = (v) => typeof v === "number" && Number.isFinite(v);
const pair = (v) => (Array.isArray(v) && v.length === 2 && v.every(isNum) ? [v[0], v[1]] : null);
const str = (v) => (typeof v === "string" ? v : null);
const date = (v) => (typeof v === "string" && DATE.test(v) ? v.slice(0, 10) : null);

// The allowlist: only these fields are read; anything else is listed as ignored.
const TOP = ["schema", "title", "synthetic", "note", "produced_by", "declared_at", "data_at", "preregistered", "method", "sources", "comparisons"];
const COMP = ["id", "label", "band", "unit", "estimate", "interval", "level", "method", "n", "margin", "reference", "verdict", "note", "declared_at"];
const TOP2 = [...TOP, "details"];
const COMP2 = [...COMP, "intervals", "details", "qualifiers"];
const VERSIONS = { "baseagent-analysis/v1": 1, "baseagent-analysis/v2": 2 };
const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

// v2 intervals as the file states them. A malformed entry stops the page rather than being drawn as something else.
function projectIntervals(list, i) {
  if (list === undefined || list === null) return [];
  if (!Array.isArray(list)) throw new LoadError(`comparisons[${i}].intervals is not a list`);
  return list.map((v, j) => {
    if (!isObj(v) || typeof v.kind !== "string" || !v.kind || !isNum(v.lo) || !isNum(v.hi)) {
      throw new LoadError(`comparisons[${i}].intervals[${j}] needs a kind and numeric lo and hi`);
    }
    return { kind: v.kind, level: isNum(v.level) ? v.level : null, lo: v.lo, hi: v.hi, method: str(v.method) };
  });
}

function project(raw) {
  const version = VERSIONS[raw?.schema];
  if (!version) throw new LoadError("not a baseagent-analysis/v1 or v2 file");
  if (!Array.isArray(raw.comparisons)) throw new LoadError("the file has no comparisons list");
  const [top, comp] = version === 2 ? [TOP2, COMP2] : [TOP, COMP];
  const ignored = Object.keys(raw).filter((k) => !top.includes(k));
  const comps = raw.comparisons.map((c, i) => {
    if (!c || typeof c !== "object") throw new LoadError(`comparison ${i} is not an object`);
    Object.keys(c).filter((k) => !comp.includes(k)).forEach((k) => ignored.push(`comparisons[${i}].${k}`));
    const band = c.band === "primary" || c.band === "secondary" ? c.band : "none";
    const out = { id: String(c.id ?? i), label: str(c.label) ?? String(c.id ?? i), band, unit: str(c.unit), estimate: isNum(c.estimate) ? c.estimate : null,
      interval: pair(c.interval), level: isNum(c.level) ? c.level : null, method: str(c.method), n: Number.isInteger(c.n) ? c.n : null,
      margin: pair(c.margin), reference: isNum(c.reference) ? c.reference : null, verdict: str(c.verdict), note: str(c.note), declared_at: date(c.declared_at) };
    if (version === 2) {
      out.intervals = projectIntervals(c.intervals, i);
      out.details = isObj(c.details) ? c.details : null;
      if (c.details !== undefined && c.details !== null && !out.details) ignored.push(`comparisons[${i}].details (not an object)`);
      out.qualifiers = Array.isArray(c.qualifiers) ? c.qualifiers.filter((q) => typeof q === "string") : [];
      if (Array.isArray(c.qualifiers) && out.qualifiers.length !== c.qualifiers.length) ignored.push(`comparisons[${i}].qualifiers (entries that are not text)`);
    }
    return out;
  });
  return { schemaVersion: version, details: version === 2 && isObj(raw.details) ? raw.details : null,
    title: str(raw.title) ?? "(untitled)", synthetic: raw.synthetic === true, note: str(raw.note),
    tool: str(raw.produced_by?.tool), version: str(raw.produced_by?.version), declared_at: date(raw.declared_at), data_at: date(raw.data_at),
    preregistered: typeof raw.preregistered === "boolean" ? raw.preregistered : null,
    interval: str(raw.method?.interval), level: isNum(raw.method?.level) ? raw.method.level : null,
    sources: Array.isArray(raw.sources) ? raw.sources.map((s) => ({ path: String(s?.path ?? ""), sha256: str(s?.sha256), release: str(s?.release) })) : [],
    comps, ignored };
}

async function onOpen({ source, rel, label, name }) {
  setTitle(name, "Analysis file");
  doc = project(parseJSON(await source.bytes(rel), rel));
  $("header-panel").hidden = false;
  // A source that names a release puts it in the banner (UX-001); the file states no terms, so none are assumed here.
  for (const s of doc.sources) if (s.release) showRelease({ release: { id: s.release, publication: null } });
  dataLine(name, "code unknown");
  $("title").textContent = doc.synthetic && !/synthetic/i.test(doc.title) ? `${doc.title} (synthetic)` : doc.title;
  const notes = [];
  if (doc.synthetic) notes.push(["warn", `Synthetic: this file says its numbers are invented.${doc.note ? ` Its note: ${doc.note}` : ""}`]);
  const late = doc.comps.filter((c) => afterData(c));
  if (late.length) notes.push(["warn", `${late.length === 1 ? "1 comparison was" : `${late.length} comparisons were`} declared after the data date: ` + late.map((c) => c.label).join("; ") + "."]);
  const undated = doc.comps.filter((c) => !(c.declared_at ?? doc.declared_at));
  if (doc.data_at && undated.length) notes.push(["info", `${undated.length === doc.comps.length ? "No comparison has" : `${undated.length} comparisons have no`} declaration date, so whether ${undated.length === 1 ? "it was" : "they were"} declared before the data can't be shown. Dates are days: a declaration later on the data's own day isn't flagged.`]);
  if (!doc.data_at) notes.push(["info", "The file gives no data date, so whether a comparison was declared before the data can't be shown."]);
  if (doc.ignored.length) notes.push(["info", `Fields this page doesn't read were ignored: ${doc.ignored.join(", ")}.`]);
  $("notices").replaceChildren(...notes.map(([k, t]) => el("p", { class: `notice${k === "info" ? " info" : ""}`, text: t })));
  const lvl = (v) => (v === null ? "not stated" : `${fmt(v * 100, 3)}%`);
  const said = (v) => (v === null ? "not stated" : `${v} (the file says so; not checked here)`);
  const kv = [["Produced by", [doc.tool, doc.version && `version ${doc.version}`].filter(Boolean).join(", ") || "not stated"],
    ["Comparisons declared", said(doc.declared_at)], ["Data dated", said(doc.data_at)],
    ["Pre-registered", said(doc.preregistered === null ? null : doc.preregistered ? "yes" : "no")],
    ["Intervals", `${doc.interval ?? "method not stated"}, level ${lvl(doc.level)} (unless a comparison says otherwise)` +
      (doc.schemaVersion === 2 ? "; each entry in a comparison's interval list states its own level, or none" : "")],
    ["Sources", doc.sources.length ? doc.sources.map((s) => `${s.path}${s.sha256 ? ` (sha256 ${s.sha256.slice(0, 12)}…, not checked here)` : ""}${s.release ? `, release ${s.release}` : ""}`).join("; ") : "none listed"]];
  $("meta").replaceChildren(...kv.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  $("file-details").hidden = !doc.details;
  $("file-details-body").replaceChildren(...(doc.details ? [fieldsTable("file-wide fields", doc.details)] : []));
  drawBands();
  pageContents();
  status($("status"), `Opened ${name}: ${doc.comps.length === 1 ? "1 comparison" : `${doc.comps.length} comparisons`}.`);
}

function afterData(c) {
  const d = c.declared_at ?? doc.declared_at;
  return Boolean(d && doc.data_at && d > doc.data_at);
}

function drawBands() {
  if (doc.schemaVersion === 2) return drawBandsV2();
  const box = $("bands");
  box.replaceChildren();
  for (const band of ["primary", "secondary", "none"]) {
    const comps = doc.comps.filter((c) => c.band === band);
    if (!comps.length) continue;
    const sec = el("section", { class: "panel", "aria-labelledby": `band-${band}` }, el("h2", { id: `band-${band}`, text: BANDS[band] }));
    box.append(sec);
    // One chart per unit; a comparison with no unit gets its own chart, since nothing says it shares a scale.
    const groups = [];
    for (const c of comps) {
      const g = c.unit ? groups.find((x) => x.unit === c.unit) : null;
      if (g) g.items.push(c); else groups.push({ unit: c.unit ?? "", items: [c] });
    }
    for (const { unit, items: group } of groups) {
      const margins = [...new Set(group.map((c) => JSON.stringify(c.margin)))];
      const refs = [...new Set(group.map((c) => c.reference))];
      const fig = el("figure");
      const chart = el("div", { class: "chart" });
      fig.append(chart);
      sec.append(fig);
      const rows = group.map((c) => ({ key: c.id, label: c.label, estimate: c.estimate, lo: c.interval?.[0] ?? null, hi: c.interval?.[1] ?? null,
        mark: afterData(c) ? "hollow" : "solid", tip: tipFor(c) }));
      dotInterval(chart, { rows, xLabel: unit || "value", margin: margins.length === 1 ? group[0].margin : null,
        reference: refs.length === 1 ? group[0].reference : null });
      const parts = [`${group.length === 1 ? "1 comparison" : `${group.length} comparisons`}${unit ? ` in ${unit}` : ", no unit given"}. Dot: the estimate; line: the interval the file reports.`];
      if (margins.length === 1 && group[0].margin) parts.push(`Dashed box: the margin the file declares, ${fmt(group[0].margin[0])} to ${fmt(group[0].margin[1])}.`);
      else if (margins.length > 1) parts.push("The comparisons declare different margins, so none is shaded; see the table.");
      if (refs.length === 1 && group[0].reference !== null) parts.push(`Vertical line: the reference value ${fmt(group[0].reference)}.`);
      if (group.some(afterData)) parts.push("Hollow: declared after the data.");
      if (group.some((c) => !c.interval)) parts.push("A dot with no line has no interval in the file.");
      const levels = new Set(group.filter((c) => c.interval).map((c) => c.level ?? doc.level));
      if (levels.size > 1) parts.push("Their interval levels differ (see the table), so the lines are not equally wide by construction.");
      fig.append(el("figcaption", { text: parts.join(" ") }));
      fig.append(tableTwin({ caption: `${CAPTIONS[band]}${unit ? `, ${unit}` : ""}`,
        columns: ["id", "comparison", "estimate", "low", "high", "level", "method", "n", "margin low", "margin high", "label in the file", "declared", "note"],
        rows: group.map((c) => [c.id, c.label, c.estimate, c.interval?.[0] ?? null, c.interval?.[1] ?? null, c.level ?? doc.level,
          c.method ?? doc.interval, c.n, c.margin?.[0] ?? null, c.margin?.[1] ?? null, c.verdict, c.declared_at ?? doc.declared_at, c.note]),
        numeric: [2, 3, 4, 5, 7, 8, 9], filename: `comparisons-${band}${unit ? `-${unit}` : ""}.csv` }));
      const list = el("ul", { class: "labels" });
      for (const c of group) list.append(el("li", { text: `${c.label}: ${c.verdict ? `“${c.verdict}” (the file's label)` : "no label in the file"}; n = ${c.n ?? "not stated"}` }));
      fig.append(list);
    }
  }
}

function tipFor(c) {
  const lvl = c.level ?? doc.level;
  return [c.label, `estimate ${fmt(c.estimate)}`,
    c.interval ? `${lvl === null ? "" : `${fmt(lvl * 100, 3)}% `}interval ${fmt(c.interval[0])} to ${fmt(c.interval[1])} (${c.method ?? doc.interval ?? "method not stated"})` : "no interval in the file",
    `n = ${c.n ?? "not stated"}`, c.verdict ? `file's label: ${c.verdict}` : "no label in the file"];
}

// -- v2 ----------------------------------------------------------------------------------------------------------
// One line style per interval kind, in the order the kinds first appear in the file. Width and dash differ, so kinds
// stay apart without colour; past five kinds the styles repeat in the next series colour.
const STYLES = [{ width: 4, dash: null, name: "thick line" }, { width: 1.5, dash: null, name: "thin line" },
  { width: 2, dash: "6 4", name: "dashed line" }, { width: 2.5, dash: "0.5 4", name: "dotted line" },
  { width: 2, dash: "10 3 2 3", name: "dash-dot line" }];
const GAP = 9;   // vertical spacing between the stacked intervals of one comparison, in px
const exact = (v) => (v === null || v === undefined ? "not stated" : String(v));   // numbers as the file writes them
const lvlText = (v) => (v === null ? "level not stated" : `level ${fmt(v * 100, 3)}%`);

// Every interval of a comparison: v2's list, then a v1 `interval` (its level falls back to the file-wide one, as in v1).
function intervalsOf(c) {
  const out = [...(c.intervals ?? [])];
  if (c.interval) out.push({ kind: "interval", level: c.level ?? doc.level, lo: c.interval[0], hi: c.interval[1], method: c.method ?? doc.interval });
  return out;
}

function kindStyles() {
  const kinds = [...new Set(doc.comps.flatMap((c) => intervalsOf(c).map((v) => v.kind)))];
  return new Map(kinds.map((k, i) => [k, { ...STYLES[i % STYLES.length], color: `--series-${1 + (Math.floor(i / STYLES.length) % 3)}` }]));
}

function swatch(st) {
  const svg = window.d3.create("svg").attr("width", 30).attr("height", 10).attr("aria-hidden", "true").attr("focusable", "false");
  svg.append("line").attr("x1", 3).attr("x2", 27).attr("y1", 5).attr("y2", 5).attr("stroke", cssVar(st.color))
    .attr("stroke-width", st.width).attr("stroke-dasharray", st.dash).attr("stroke-linecap", "round");
  return svg.node();
}

function legend(kinds, styles) {
  return el("div", { class: "legend", "data-legend": "kinds" }, el("span", { text: "Line style per interval kind:" }),
    ...kinds.map((k) => el("span", { "data-kind": k }, swatch(styles.get(k)), " ", el("code", { text: k }), ` ${plainKind(k)} (${styles.get(k).name})`)));
}

// The kind in plain words beside its code name: "welch_directional_interval" -> "welch directional interval".
const plainKind = (k) => k.replace(/[_-]+/g, " ").trim();
// A display of the file, not a verdict (UX-009): the estimate the file gives lies outside the interval it gives. Only
// for a kind whose name contains "directional" (directional_interval, welch_directional_interval): an equivalence or a
// generic interval is not one the estimate is expected to fall in, so "outside" would read as a finding it is not.
const OUTSIDE = "As written: the estimate lies outside this interval.";
const directional = (v) => typeof v.kind === "string" && v.kind.includes("directional");
const outside = (c, v) => directional(v) && isNum(c.estimate) && (c.estimate < Math.min(v.lo, v.hi) || c.estimate > Math.max(v.lo, v.hi));

function ivTip(c, v) {
  return [`${c.label}: ${v.kind}`, lvlText(v.level), `${exact(v.lo)} to ${exact(v.hi)}`, `method: ${v.method ?? "not stated"}`,
    ...(outside(c, v) ? [OUTSIDE] : [])];
}

// Rows of comparisons on one shared x-axis; each row stacks its intervals around the estimate's dot.
function multiInterval(node, rows, { margin, reference, xLabel, styles }) {
  const d3 = window.d3;
  node.replaceChildren();
  const vals = rows.flatMap((c) => [c.estimate, ...c.ivs.flatMap((v) => [v.lo, v.hi])]).concat(margin ?? []).concat(reference ?? []).filter(isNum);
  if (!vals.length) {
    node.append(el("p", { class: "empty-state", text: `The file reports no estimate and no interval for ${rows.map((c) => c.label).join(", ")}.` }));
    return false;
  }
  const top = 24, bottom = 36;
  const heights = rows.map((c) => Math.max(34, 16 + GAP * c.ivs.length));
  const ih = heights.reduce((a, b) => a + b, 0);
  const width = Math.max(200, node.clientWidth || 600);
  const labelW = Math.min(240, Math.max(90, width * 0.38));
  const iw = width - labelW - 24;
  const svg = d3.select(node).append("svg").attr("viewBox", `0 0 ${width} ${top + bottom + ih}`).attr("width", width).attr("height", top + bottom + ih);
  const g = svg.append("g").attr("transform", `translate(${labelW},${top})`);
  const x = d3.scaleLinear().domain(d3.extent(vals)).nice().range([0, iw]);
  if (x.domain()[0] === x.domain()[1]) x.domain([x.domain()[0] - 1, x.domain()[0] + 1]);
  g.append("g").attr("class", "grid").attr("transform", `translate(0,${ih})`)
    .call(d3.axisBottom(x).ticks(5).tickSize(-ih).tickFormat("")).call((s) => s.select(".domain").remove());
  if (margin) {
    g.append("rect").attr("x", x(margin[0])).attr("width", Math.max(1, x(margin[1]) - x(margin[0]))).attr("y", 0)
      .attr("height", ih).attr("fill", cssVar("--margin-band")).attr("stroke", cssVar("--border")).attr("stroke-dasharray", "4 3");
  }
  if (reference !== null && isNum(reference)) {
    g.append("line").attr("x1", x(reference)).attr("x2", x(reference)).attr("y1", 0).attr("y2", ih).attr("stroke", cssVar("--text-muted")).attr("stroke-width", 1);
  }
  g.append("g").attr("class", "axis").attr("transform", `translate(0,${ih})`).call(d3.axisBottom(x).ticks(5));
  if (xLabel) g.append("text").attr("x", iw).attr("y", ih + 30).attr("text-anchor", "end").text(xLabel);
  let y0 = 0;
  rows.forEach((c, ri) => {
    const row = g.append("g").attr("class", "row").attr("transform", `translate(0,${y0 + heights[ri] / 2})`);
    y0 += heights[ri];
    row.append("text").attr("x", -8).attr("text-anchor", "end").attr("dy", "0.32em").text(c.label.length > 38 ? c.label.slice(0, 37) + "…" : c.label);
    c.ivs.forEach((v, j) => {
      const off = (j - (c.ivs.length - 1) / 2) * GAP;
      const st = styles.get(v.kind);
      const tip = ivTip(c, v);
      const iv = row.append("g").attr("class", "iv").attr("data-kind", v.kind).attr("data-level", v.level === null ? "not stated" : v.level)
        .attr("data-outside", outside(c, v) ? "yes" : null)
        .attr("aria-label", tip.join(", "));
      iv.append("line").attr("x1", x(v.lo)).attr("x2", x(v.hi)).attr("y1", off).attr("y2", off).attr("stroke", "transparent").attr("stroke-width", GAP);
      iv.append("line").attr("x1", x(v.lo)).attr("x2", x(v.hi)).attr("y1", off).attr("y2", off).attr("stroke", cssVar(st.color))
        .attr("stroke-width", st.width).attr("stroke-dasharray", st.dash).attr("stroke-linecap", "round");
      bindTip(iv, () => tip);
    });
    if (isNum(c.estimate)) {
      const tip = [c.label, `estimate ${exact(c.estimate)}`, `n = ${exact(c.n)}`, c.verdict ? `file's label: ${c.verdict}` : "no label in the file"];
      const dot = row.append("circle").attr("cx", x(c.estimate)).attr("r", 5).attr("stroke", cssVar("--series-1")).attr("stroke-width", 2)
        .attr("fill", afterData(c) ? cssVar("--surface-1") : cssVar("--series-1")).attr("aria-label", tip.join(", "));
      bindTip(dot, () => tip);
    }
  });
}

// A field/value table for a `details` object: strings as written, everything else as JSON.
function fieldsTable(caption, obj) {
  const entries = Object.entries(obj);
  if (!entries.length) return el("p", { class: "empty-state", text: `No ${caption}.` });
  const value = (v) => (typeof v === "string" ? v : isObj(v) || Array.isArray(v) ? el("pre", {}, el("code", { text: JSON.stringify(v, null, 1) })) : JSON.stringify(v));
  const table = el("table", { class: "fields" }, el("caption", { class: "skip", text: caption }),
    el("thead", {}, el("tr", {}, el("th", { scope: "col", text: "field" }), el("th", { scope: "col", text: "value, as written" }))),
    el("tbody", {}, ...entries.map(([k, v]) => el("tr", {}, el("th", { scope: "row", text: k }), el("td", {}, value(v))))));
  return el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": `table: ${caption}` }, table);
}

function drawBandsV2() {
  const box = $("bands");
  box.replaceChildren();
  const styles = kindStyles();
  for (const band of ["primary", "secondary", "none"]) {
    const comps = doc.comps.filter((c) => c.band === band).map((c) => ({ ...c, ivs: intervalsOf(c) }));
    if (!comps.length) continue;
    const sec = el("section", { class: "panel", "aria-labelledby": `band-${band}` }, el("h2", { id: `band-${band}`, text: BANDS[band] }));
    box.append(sec);
    const groups = [];
    for (const c of comps) {
      const g = c.unit ? groups.find((x) => x.unit === c.unit) : null;
      if (g) g.items.push(c); else groups.push({ unit: c.unit ?? "", items: [c] });
    }
    for (const { unit, items: group } of groups) {
      const margins = [...new Set(group.map((c) => JSON.stringify(c.margin)))];
      const refs = [...new Set(group.map((c) => c.reference))];
      const kinds = [...new Set(group.flatMap((c) => c.ivs.map((v) => v.kind)))];
      const fig = el("figure");
      if (kinds.length) fig.append(legend(kinds, styles));
      const chart = el("div", { class: "chart" });
      fig.append(chart);
      sec.append(fig);
      const drawn = multiInterval(chart, group, { margin: margins.length === 1 ? group[0].margin : null, reference: refs.length === 1 ? group[0].reference : null,
        xLabel: unit || "value", styles });
      const nIv = group.reduce((a, c) => a + c.ivs.length, 0);
      const parts = [`${group.length === 1 ? `${group[0].label}` : `${group.length} comparisons`}${unit ? ` in ${unit}` : ", no unit given"}: ` +
        `${nIv === 1 ? "1 interval" : `${nIv} intervals`} as the file reports them, one line each, stacked; dot: the estimate.`];
      if (margins.length === 1 && group[0].margin) parts.push(`Dashed box: the margin the file declares, ${fmt(group[0].margin[0])} to ${fmt(group[0].margin[1])}.`);
      else if (margins.length > 1) parts.push("The comparisons declare different margins, so none is shaded; see the table.");
      if (refs.length === 1 && group[0].reference !== null) parts.push(`Vertical line: the reference value ${fmt(group[0].reference)}.`);
      if (group.some(afterData)) parts.push("Hollow: declared after the data.");
      if (group.some((c) => c.ivs.some((v) => v.level === null))) parts.push("Where the file states no level for an interval, none is assumed.");
      if (new Set(group.flatMap((c) => c.ivs.map((v) => v.level))).size > 1) parts.push("The intervals' levels differ, so their widths are not comparable by construction.");
      // Nothing drawn (no estimate, no interval: UX-108): no caption about lines and dots, only the chart's own message.
      if (drawn !== false) fig.append(el("figcaption", { text: parts.join(" ") }));
      const rows = group.flatMap((c) => (c.ivs.length ? c.ivs : [null]).map((v) => [c.id, c.label, c.estimate, v?.kind ?? null,
        v ? (v.level === null ? "not stated" : v.level) : null, v?.lo ?? null, v?.hi ?? null, v?.method ?? null, c.n, c.verdict,
        v && outside(c, v) ? "outside, as written" : ""]));
      fig.append(tableTwin({ caption: `${CAPTIONS[band]}${unit ? `, ${unit}` : ""}${group.length === 1 ? `, ${group[0].label}` : ""}`,
        columns: ["id", "comparison", "estimate", "interval kind", "level", "low", "high", "method", "n", "label in the file", "estimate outside the interval"],
        rows, numeric: [2, 5, 6, 8], filename: `comparisons-${band}${unit ? `-${unit}` : ""}${group.length === 1 ? `-${group[0].id}` : ""}.csv` }));
      const list = el("ul", { class: "labels" });
      for (const c of group) {
        const ivs = el("ul", {}, ...c.ivs.map((v) => el("li", { "data-kind": v.kind, "data-outside": outside(c, v) ? "yes" : null },
          el("code", { text: v.kind }), `, ${lvlText(v.level)}: ${exact(v.lo)} to ${exact(v.hi)}`,
          outside(c, v) ? el("span", { class: "as-written", text: ` ${OUTSIDE}` }) : null)));
        list.append(el("li", {}, `${c.label}: ${c.verdict ? `“${c.verdict}” (the file's label)` : "no label in the file"}; estimate ${exact(c.estimate)}; n = ${exact(c.n)}` +
          (c.ivs.length ? "" : "; no interval in the file"), c.ivs.length ? ivs : null));
      }
      fig.append(list);
      for (const c of group) {
        if (c.qualifiers?.length) {
          sec.append(el("h3", { text: `${c.label}: qualifiers, as written` }), el("ul", { class: "labels qualifiers" }, ...c.qualifiers.map((q) => el("li", { text: q }))));
        }
        // Collapsed by default: a contrast can carry many fields, and the page should stay scannable.
        if (c.details) sec.append(el("details", { class: "help fields-box" }, el("summary", { text: `${c.label}: other fields, as written (${Object.keys(c.details).length})` }),
          fieldsTable(`${c.label} fields`, c.details)));
      }
    }
  }
}
