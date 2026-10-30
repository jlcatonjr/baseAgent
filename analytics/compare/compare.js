// R1 comparison panel (report 06 §6.2): displays a baseagent-analysis/v1 (DRAFT) file and never computes. Every
// number and label on the page is read from the file; the page only groups comparisons by band and unit, so that each
// chart has one axis, and flags a comparison declared after its data.
import { LoadError, parseJSON } from "../lib/load.js";
import { dotInterval } from "../lib/charts.js";
import { el, fmt, initTheme, onResize, openPanel, status, tableTwin } from "../lib/ui.js";

const $ = (id) => document.getElementById(id);
const BANDS = { primary: "Primary", secondary: "Secondary", none: "No band declared" };
const DATE = /^\d{4}-\d{2}-\d{2}/;
let doc = null;

initTheme($("theme"));
openPanel($("open"), { kinds: ["file"], params: ["analysis"], statusNode: $("status"), onOpen });
onResize($("bands"), () => doc && drawBands());

const isNum = (v) => typeof v === "number" && Number.isFinite(v);
const pair = (v) => (Array.isArray(v) && v.length === 2 && v.every(isNum) ? [v[0], v[1]] : null);
const str = (v) => (typeof v === "string" ? v : null);
const date = (v) => (typeof v === "string" && DATE.test(v) ? v.slice(0, 10) : null);

// The allowlist: only these fields are read; anything else is listed as ignored.
const TOP = ["schema", "title", "synthetic", "note", "produced_by", "declared_at", "data_at", "preregistered", "method", "sources", "comparisons"];
const COMP = ["id", "label", "band", "unit", "estimate", "interval", "level", "method", "n", "margin", "reference", "verdict", "note", "declared_at"];

function project(raw) {
  if (!raw || raw.schema !== "baseagent-analysis/v1") throw new LoadError("not a baseagent-analysis/v1 file");
  if (!Array.isArray(raw.comparisons)) throw new LoadError("the file has no comparisons list");
  const ignored = Object.keys(raw).filter((k) => !TOP.includes(k));
  const comps = raw.comparisons.map((c, i) => {
    if (!c || typeof c !== "object") throw new LoadError(`comparison ${i} is not an object`);
    Object.keys(c).filter((k) => !COMP.includes(k)).forEach((k) => ignored.push(`comparisons[${i}].${k}`));
    const band = c.band === "primary" || c.band === "secondary" ? c.band : "none";
    return { id: String(c.id ?? i), label: str(c.label) ?? String(c.id ?? i), band, unit: str(c.unit), estimate: isNum(c.estimate) ? c.estimate : null,
      interval: pair(c.interval), level: isNum(c.level) ? c.level : null, method: str(c.method), n: Number.isInteger(c.n) ? c.n : null,
      margin: pair(c.margin), reference: isNum(c.reference) ? c.reference : null, verdict: str(c.verdict), note: str(c.note), declared_at: date(c.declared_at) };
  });
  return { title: str(raw.title) ?? "(untitled)", synthetic: raw.synthetic === true, note: str(raw.note),
    tool: str(raw.produced_by?.tool), version: str(raw.produced_by?.version), declared_at: date(raw.declared_at), data_at: date(raw.data_at),
    preregistered: typeof raw.preregistered === "boolean" ? raw.preregistered : null,
    interval: str(raw.method?.interval), level: isNum(raw.method?.level) ? raw.method.level : null,
    sources: Array.isArray(raw.sources) ? raw.sources.map((s) => ({ path: String(s?.path ?? ""), sha256: str(s?.sha256) })) : [],
    comps, ignored };
}

async function onOpen({ source, rel, label }) {
  doc = project(parseJSON(await source.bytes(rel), rel));
  $("header-panel").hidden = false;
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
    ["Intervals", `${doc.interval ?? "method not stated"}, level ${lvl(doc.level)} (unless a comparison says otherwise)`],
    ["Sources", doc.sources.length ? doc.sources.map((s) => `${s.path}${s.sha256 ? ` (sha256 ${s.sha256.slice(0, 12)}…, not checked here)` : ""}`).join("; ") : "none listed"]];
  $("meta").replaceChildren(...kv.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  drawBands();
  status($("status"), `Opened ${label}: ${doc.comps.length === 1 ? "1 comparison" : `${doc.comps.length} comparisons`}.`);
}

function afterData(c) {
  const d = c.declared_at ?? doc.declared_at;
  return Boolean(d && doc.data_at && d > doc.data_at);
}

function drawBands() {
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
      fig.append(tableTwin({ caption: `${BANDS[band]} comparisons${unit ? `, ${unit}` : ""}`,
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
