// Prototype 2 (Plan B2): tiered results view. One grid per model, in the file's order: a column per contrast and five
// bands in the file's fixed order (data/tiers.json "tiers"). The Confirmatory band cannot be hidden or moved; the page
// offers no reordering. Nothing is computed across models, and no value is drawn on a shared scale. Each on-screen string
// from ANALYSIS.json carries class "verbatim", its key (data-key) and its tier (data-tier).
import { loadData } from "./load.js";

const d3 = window.d3;
const el = id => document.getElementById(id);
function h(tag, attrs = {}, text) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null && v !== false) n.setAttribute(k, String(v));
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}
let DATA, shown;
const TIER = id => DATA.tiers.find(t => t.id === id);
const cnt = v => (v === null || v === undefined) ? "—" : Array.isArray(v) ? `${v[0]} to ${v[1]}` : String(v);
const colsText = cols => cols.length === DATA.contrast_ids.length ? "all contrasts" : cols.length === 1 ? cols[0] : `${cols[0]}–${cols[cols.length - 1]}`;
const slug = s => s.replace(/[^A-Za-z0-9]+/g, "-");
const code = t => h("code", {}, t);
function denomText(d) {
  const p = [];
  if (d.llm_runs != null) p.push(`LLM runs ${d.llm_runs}` + (d.llm_runs_undefined != null ? ` (${d.llm_runs_undefined} not defined)` : ""));
  if (d.comparator_runs != null) p.push(`comparator runs ${d.comparator_runs}`);
  if (d.runs != null) p.push(`runs with trades ${cnt(d.runs_trading)} of ${d.runs}`);
  p.push(`the rule reads ${d.reads}`);
  return "Denominator: " + p.join("; ") + ".";
}

function verbatim(m, it, tag = "span") {
  return h(tag, { class: "verbatim", "data-model": m.model, "data-key": it.key, "data-tier": it.tier }, it.text);
}
function stringNode(m, it) {
  const f = document.createDocumentFragment();
  f.append(verbatim(m, it, it.key.startsWith("labels.") || it.key.endsWith(".classification") ? "strong" : "span"));
  if (it.code_text) f.append(document.createTextNode(" "), h("span", { class: "codetext" }, DATA.code_text_marker));
  return f;
}
function fieldsNode(m, it) {
  const p = h("p", { class: "fields" });
  p.append(h("span", { class: "flabel" }, it.label + ": "));
  if (!it.fields.length) p.append(document.createTextNode("no values recorded."));
  it.fields.forEach((f, i) => {
    if (i) p.append(document.createTextNode("; "));
    p.append(document.createTextNode(f.name + " "));
    if (f.key) p.append(h("span", { class: "verbatim", "data-model": m.model, "data-key": f.key, "data-tier": it.tier }, f.text));
    else p.append(h("span", { class: "num" }, cnt(f.value)));
  });
  return p;
}

function cellNode(m, band, row, c, ri) {
  const start = DATA.contrast_ids.indexOf(c.cols[0]);
  const g = h("div", { role: "gridcell", class: `gc tier-${band.tier}`, tabindex: "-1", "data-tier": band.tier, "data-row": ri,
    "data-col": start, "data-span": c.cols.length, "data-model": m.model,
    style: `grid-column:${start + 2} / span ${c.cols.length}` });
  g.append(h("span", { class: "ctag" }, `${row.name}, ${colsText(c.cols)}: `));
  for (const it of c.items) {
    if (it.kind === "string") {
      const p = h("p", { class: "item" });
      if (it.cell) p.append(h("span", { class: "cellname" }, it.cell + ": "));
      p.append(stringNode(m, it)); g.append(p);
      if (it.beside) g.append(h("p", { class: "beside" }, it.beside));
    } else g.append(fieldsNode(m, it));
  }
  if (c.denom) g.append(h("p", { class: "denom" }, denomText(c.denom)));
  if (c.placeholder) g.append(h("p", { class: "placeholder" }, c.placeholder));
  if (c.empty) g.append(h("p", { class: "empty" }, c.empty));
  if (c.reading) g.append(h("p", { class: "reading" }, `How to read it: ${c.reading.text} (${c.reading.spec_ref})`));
  g._cell = c; g._row = row; g._band = band;
  return g;
}

function header(m) {
  const box = h("div", { class: "ident-box" });
  const dl = h("dl", { class: "ident" });
  const pair = (k, v) => dl.append(h("dt", {}, k), h("dd", {}, v));
  pair("Cohort", cnt(m.cohort)); pair("Plan hash", m.plan_sha.slice(0, 12) + "…"); pair("Analysis code", m.analysis_code.slice(0, 12) + "…");
  pair("Service", cnt(m.expected_service)); pair("File sha256", m.sha256.slice(0, 12) + "…");
  if (m.exploratory) pair("Exploratory", "yes: analysed without the approved plan hash");
  box.append(dl);
  const inf = h("p", { class: "approx" }); inf.append(verbatim(m, { key: "inference", text: m.inference, tier: "identity" })); box.append(inf);
  if (m.decisions_only) {
    const d = m.decisions_only, own = h("div", { class: "own-box" });
    own.append(h("p", { class: "cell" }, d.label_text + "; reported on its own."));
    if (d.departure) { const p = h("p", {}, "Departure: "); p.append(verbatim(m, { key: "departure.label", text: d.departure.label, tier: "identity" }), document.createTextNode(` (record ${d.departure.record})`)); own.append(p); }
    if (d.argmax) {
      const a = d.argmax, p = h("p", {}, `Argmax check: ${cnt(a.replies_checked)} replies checked, ${cnt(a.unverifiable)} unverifiable. `);
      if (a.note) p.append(verbatim(m, { key: "decisions_only_argmax.note", text: a.note, tier: "identity" }));
      own.append(p);
      if (a.strict_check) { const q = h("p", {}, "Registered strict check: "); q.append(verbatim(m, { key: "decisions_only_argmax.strict_check", text: a.strict_check, tier: "identity" })); own.append(q); }
    }
    box.append(own);
  }
  const den = h("ul", { class: "denoms" });
  if (m.pilot_runs_excluded != null) den.append(h("li", {}, `Pilot runs excluded: ${m.pilot_runs_excluded}`));
  if (m.runs_of_other_cohorts_excluded != null) den.append(h("li", {}, `Runs of other cohorts excluded: ${m.runs_of_other_cohorts_excluded}`));
  for (const ic of m.incomplete_cells) {
    const li = h("li", {}, `${ic.cell}: ${cnt(ic.present)} of ${cnt(ic.planned)} planned runs present (${cnt(ic.missing)} missing); efficiency mean ${cnt(ic.eff_mean)}; `);
    li.append(verbatim(m, { key: ic.key, text: ic.note, tier: "identity" })); den.append(li);
  }
  if (!m.incomplete_cells.length) den.append(h("li", {}, "No incomplete cell recorded."));
  box.append(den);
  return box;
}

function modelSection(m) {
  const id = slug(m.fixture);
  const s = h("section", { class: "model", "data-model": m.model, "aria-labelledby": `mh-${id}` });
  const hd = h("h2", { id: `mh-${id}` }); hd.append(document.createTextNode(m.model + " "), h("span", { class: "tag" }, "synthetic"));
  s.append(hd, header(m));
  const grid = h("div", { class: "grid", role: "grid", "aria-label": `${m.model}: results by band and contrast`, "aria-describedby": `detail-${id}`, "data-model": m.model });
  const hr = h("div", { role: "row", class: "row r-head" });
  hr.append(h("div", { role: "columnheader", class: "ch ch0" }, "Band and row"));
  for (const c of DATA.contrast_ids) hr.append(h("div", { role: "columnheader", class: "ch" }, c));
  grid.append(hr);
  let ri = 0;
  for (const band of m.bands) {
    const t = TIER(band.tier), on = !t.optional || shown.has(t.id);
    const tr = h("div", { role: "row", class: `row band-title tier-${band.tier}`, "data-tier": band.tier });
    const th = h("div", { role: "rowheader", class: `bt tier-${band.tier}` });
    th.append(h("h3", { class: "bt-name" }, t.title));
    th.append(h("p", { class: "bt-scope" }, t.scope));
    if (band.title_item) { const p = h("p", { class: "bt-note" }); p.append(stringNode(m, band.title_item)); th.append(p); }
    if (!on) th.append(h("p", { class: "empty" }, "Band hidden. Turn it on under \"Bands shown\"."));
    tr.append(th); grid.append(tr);
    for (const row of band.rows) {
      const r = h("div", { role: "row", class: `row band-row tier-${band.tier}`, "data-tier": band.tier });
      if (!on) r.hidden = true;
      r.append(h("div", { role: "rowheader", class: `rh tier-${band.tier}` }, row.name));
      for (const c of row.cells) r.append(cellNode(m, band, row, c, ri));
      grid.append(r); ri++;
    }
  }
  s.append(grid);
  const det = h("div", { class: "detail", id: `detail-${id}`, "aria-live": "polite", "data-model": m.model });
  det.append(h("p", { class: "muted" }, "Focus a cell in the grid to read the rule for its string."));
  s.append(det);
  wireGrid(grid, det, m);
  return s;
}

function ruleLines(box, rule, label) {
  if (!rule) return;
  box.append(h("p", { class: "d-rule" }, `${label}: ${rule.text || "No spec sentence for this string (code text)."}`));
  const ref = [rule.spec_ref && `Source: ${rule.spec_ref}`, rule.emitted_by && `emitted by ${rule.emitted_by}`].filter(Boolean).join("; ");
  if (ref) box.append(h("p", { class: "ref" }, ref));
  if (rule.note) box.append(h("p", { class: "ref" }, "Note: " + rule.note));
  if (rule.open_for_kevin) box.append(h("p", { class: "ref" }, "Open for Kevin: " + rule.open_for_kevin));
}
function showDetail(det, m, g) {
  const c = g._cell, band = g._band, row = g._row;
  det.replaceChildren(h("h4", {}, `${TIER(band.tier).title} · ${row.name} · ${colsText(c.cols)}`));
  for (const it of c.items) {
    const box = h("div", { class: "d-item", "data-key": it.key });
    if (it.kind === "string") {
      const p = h("p"); p.append(code(it.key), document.createTextNode(`: "${it.text}"`)); box.append(p);
      ruleLines(box, it.rule, "Rule (label_map.json)");
      if (it.inner_rule) ruleLines(box, it.inner_rule, "Rule for the classification inside it");
      if (it.sensitivity) {
        const s = it.sensitivity;
        const p = h("p", { class: "ref" }); p.append(code(s.key), document.createTextNode(": " + Object.entries(s).filter(([k]) => k !== "key").map(([k, v]) => `${k} ${cnt(v)}`).join("; "))); box.append(p);
      }
    } else {
      const p = h("p"); p.append(code(it.key), document.createTextNode(": "));
      it.fields.forEach((f, i) => { if (i) p.append(document.createTextNode("; ")); p.append(document.createTextNode(`${f.name} (`), code(f.field), document.createTextNode(`) ${f.key ? `"${f.text}"` : cnt(f.value)}`)); });
      box.append(p);
      box.append(h("p", { class: "ref" }, "Counts as recorded in the file; this record has no label_map.json rule."));
    }
    det.append(box);
  }
  if (c.denom) det.append(h("p", { class: "denom" }, denomText(c.denom)));
  if (c.placeholder) det.append(h("p", {}, c.placeholder));
  if (c.empty) det.append(h("p", {}, c.empty));
  if (c.reading) det.append(h("p", { class: "d-rule" }, `Reading (${c.reading.spec_ref}): ${c.reading.text}`));
}

function wireGrid(grid, det, m) {
  const cellsOf = () => [...grid.querySelectorAll('[role="gridcell"]')].filter(x => !x.closest("[hidden]"));
  const first = cellsOf()[0]; if (first) first.tabIndex = 0;
  const move = to => { for (const x of grid.querySelectorAll('[role="gridcell"]')) x.tabIndex = -1; to.tabIndex = 0; to.focus(); };
  grid.addEventListener("focusin", e => { const g = e.target.closest('[role="gridcell"]'); if (g) { for (const x of grid.querySelectorAll('[role="gridcell"]')) x.tabIndex = -1; g.tabIndex = 0; showDetail(det, m, g); } });
  grid.addEventListener("click", e => { const g = e.target.closest('[role="gridcell"]'); if (g) g.focus(); });
  grid.addEventListener("keydown", e => {
    const g = e.target.closest('[role="gridcell"]'); if (!g) return;
    const all = cellsOf(), row = +g.dataset.row, col = +g.dataset.col;
    const rows = [...new Set(all.map(x => +x.dataset.row))];
    const inRow = r => all.filter(x => +x.dataset.row === r);
    const covering = (r, c) => inRow(r).find(x => c >= +x.dataset.col && c < +x.dataset.col + +x.dataset.span) || inRow(r)[0];
    const here = inRow(row), i = here.indexOf(g), ri = rows.indexOf(row);
    let to = null;
    if (e.key === "ArrowRight") to = here[i + 1]; else if (e.key === "ArrowLeft") to = here[i - 1];
    else if (e.key === "ArrowDown" && ri < rows.length - 1) to = covering(rows[ri + 1], col);
    else if (e.key === "ArrowUp" && ri > 0) to = covering(rows[ri - 1], col);
    else if (e.key === "Home") to = here[0]; else if (e.key === "End") to = here[here.length - 1];
    else return;
    e.preventDefault(); if (to) move(to);
  });
}

function renderTable() {
  const t = el("t-strings"); t.replaceChildren();
  t.append(h("caption", {}, "One row per string, model by model in the file's order, then band by band. Not sortable: a ranking would compare models the analysis keeps apart."));
  const cols = ["Model", "Tier", "Contrast", "String (verbatim)", "ANALYSIS.json key", "Rule reference"];
  const thead = h("thead"), hr = h("tr"); cols.forEach(c => hr.append(h("th", { scope: "col" }, c))); thead.append(hr);
  const tb = h("tbody"); let n = 0;
  const add = (m, tier, contrast, key, text, ref) => {
    n++;
    const r = h("tr", { "data-model": m.model, "data-key": key, "data-tier": tier });
    r.append(h("td", {}, m.model), h("td", {}, tier === "identity" ? "Model header" : TIER(tier).title), h("td", {}, contrast));
    const c = h("td"); c.append(h("span", { class: "verbatim", "data-model": m.model, "data-key": key, "data-tier": tier }, text)); r.append(c);
    r.append(h("td", { class: "key" }, key), h("td", {}, ref || "no spec sentence (code text)"));
    tb.append(r);
  };
  for (const m of DATA.models) {
    for (const [k, v] of Object.entries(m.verbatim)) if (!m.bands.some(b => keysOf(b).has(k))) add(m, "identity", "—", k, v, "");
    for (const b of m.bands) {
      if (b.title_item) add(m, b.tier, "band title", b.title_item.key, b.title_item.text, b.title_item.code_text ? "" : (b.title_item.rule.spec_ref || "label_map.json"));
      for (const row of b.rows) for (const c of row.cells) for (const it of c.items) {
        if (it.kind === "string") add(m, b.tier, colsText(c.cols), it.key, it.text, it.code_text ? "" : (it.rule.spec_ref || "label_map.json"));
        else for (const f of it.fields) if (f.key) add(m, b.tier, colsText(c.cols), f.key, f.text, "");
      }
    }
  }
  t.append(thead, tb);
  el("tbl-count").textContent = `${n} row${n === 1 ? "" : "s"}`;
}
function keysOf(b) {
  const s = new Set(); if (b.title_item) s.add(b.title_item.key);
  for (const row of b.rows) for (const c of row.cells) for (const it of c.items) { if (it.kind === "string") s.add(it.key); else for (const f of it.fields) if (f.key) s.add(f.key); }
  return s;
}

function render() {
  const box = d3.select("#models"); box.selectAll("*").remove();
  for (const m of DATA.models) box.node().append(modelSection(m));
  const opt = DATA.tiers.filter(t => t.optional);
  el("live").textContent = `Confirmatory band always shown; ${opt.filter(t => shown.has(t.id)).length} of ${opt.length} optional bands shown; the table lists every band.`;
}
function buildControls() {
  const fb = el("f-bands");
  for (const t of DATA.tiers) {
    const lab = h("label", { class: "chk" }), cb = h("input", { type: "checkbox", value: t.id }); cb.checked = true;
    if (!t.optional) { cb.disabled = true; lab.append(cb, document.createTextNode(` ${t.title} (always shown)`)); }
    else { cb.onchange = () => { cb.checked ? shown.add(t.id) : shown.delete(t.id); render(); }; lab.append(cb, document.createTextNode(" " + t.title)); }
    fb.append(lab);
  }
}

const setBannerH = () => document.documentElement.style.setProperty("--banner-h", el("banner").getBoundingClientRect().height + "px");
async function main() {
  try { DATA = await loadData(); }
  catch (e) { const le = el("load-error"); le.textContent = "The data did not load: " + e.message; le.hidden = false; return; }
  el("banner-text").textContent = DATA.banner; setBannerH();
  shown = new Set(DATA.tiers.filter(t => t.optional).map(t => t.id));
  buildControls(); render(); renderTable();
  addEventListener("resize", setBannerH);
}
main();
