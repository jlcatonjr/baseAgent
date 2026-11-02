// Prototype 1 (Plan B2): per-model contrast panel. Every control changes `state` and calls render(); every view
// re-renders from the same slice. No value is computed across models: rows keep the file's model order and the table is
// not sortable by value. Each on-screen string from ANALYSIS.json carries class "verbatim" and its key (data-key).
import { loadData } from "./load.js";
import { drawRow, domainFor, fmt, pct, glyph } from "./charts.js";

const d3 = window.d3;
const el = id => document.getElementById(id);
function h(tag, attrs = {}, text) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null && v !== false) n.setAttribute(k, String(v));
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}
let DATA, state;
const defaults = () => ({ models: new Set(DATA.models.map(m => m.model)), contrasts: new Set(DATA.contrast_ids), group: "model" });
const atDefaults = () => state.group === "model" && state.models.size === DATA.models.length && state.contrasts.size === DATA.contrast_ids.length;
const visibleModels = () => DATA.models.filter(m => state.models.has(m.model));
const visibleRows = m => m.contrasts.filter(r => state.contrasts.has(r.id));
const cnt = v => (v === null || v === undefined) ? "—" : String(v);
const iv = a => a ? `${fmt(a[0])} to ${fmt(a[1])}` : "—";
function readsText(r) {
  if (!r.drawable) return "—";
  return { equivalence: `the ${pct(DATA.levels.equivalence)} interval`, directional: `the ${pct(DATA.levels.directional)} interval`, both: "both intervals" }[r.reads] || "—";
}
function verbatim(m, key, text, tag = "span") { return h(tag, { class: "verbatim", "data-model": m.model, "data-key": key }, text); }
function ruleBlock(rule, label = "Rule") {
  const d = h("details", { class: "rule" });
  d.append(h("summary", {}, label), h("p", {}, rule.text || "No spec sentence for this string (code text)."));
  const ref = [rule.spec_ref && `Source: ${rule.spec_ref}`, rule.emitted_by && `emitted by ${rule.emitted_by}`].filter(Boolean).join("; ");
  if (ref) d.append(h("p", { class: "ref" }, ref));
  if (rule.note) d.append(h("p", { class: "ref" }, "Note: " + rule.note));
  if (rule.open_for_kevin) d.append(h("p", { class: "ref" }, "Open for Kevin: " + rule.open_for_kevin));
  return d;
}
function denomText(r) {
  const p = [];
  if (r.delta != null) p.push(`margin δ ${fmt(r.delta)}`);
  if (r.diff != null) p.push(`estimated difference (LLM − comparator) ${fmt(r.diff)}`);
  if (r.n_llm != null) p.push(`LLM runs ${r.n_llm}` + (r.n_llm_undefined != null ? ` (${r.n_llm_undefined} not defined)` : ""));
  if (r.n_comparator != null) p.push(`comparator runs ${r.n_comparator}`);
  if (r.runs != null) p.push(`runs trading ${cnt(r.runs_trading)} of ${r.runs}`);
  if (r.method) p.push(`interval method ${r.method}`);
  return p.length ? p.join(" · ") : "This file records no denominator for this contrast.";
}

function modelCard(m, hl) {
  const c = h("section", { class: "model-card", "data-model": m.model, "aria-labelledby": `mh-${m.fixture}` });
  const head = h(`h${hl}`, { id: `mh-${m.fixture}` });
  head.append(document.createTextNode(m.model + " "), h("span", { class: "tag" }, "synthetic"));
  c.append(head);
  const dl = h("dl", { class: "ident" });
  const pair = (k, v) => dl.append(h("dt", {}, k), h("dd", {}, v));
  pair("Cohort", cnt(m.cohort)); pair("Plan hash", m.plan_sha.slice(0, 12) + "…"); pair("Analysis code", m.analysis_code.slice(0, 12) + "…");
  pair("Service", cnt(m.expected_service)); pair("File sha256", m.sha256.slice(0, 12) + "…");
  if (m.exploratory) pair("Exploratory", "yes: analysed without the approved plan hash");
  c.append(dl);
  const inf = h("p", { class: "approx" }, "Inference: "); inf.append(verbatim(m, "inference", m.inference)); c.append(inf);
  if (m.decisions_only) {
    const d = m.decisions_only, box = h("div", { class: "own-box" });
    box.append(h("p", { class: "cell" }, d.label_text + "; reported on its own."));
    if (d.departure) { const p = h("p", {}, "Departure: "); p.append(verbatim(m, "departure.label", d.departure.label), document.createTextNode(` (record ${d.departure.record})`)); box.append(p); }
    if (d.argmax) {
      const a = d.argmax, p = h("p", {}, `Argmax check: ${cnt(a.replies_checked)} replies checked, ${cnt(a.unverifiable)} unverifiable. `);
      if (a.note) p.append(verbatim(m, "decisions_only_argmax.note", a.note));
      box.append(p);
      if (a.strict_check) { const q = h("p", {}, "Registered strict check: "); q.append(verbatim(m, "decisions_only_argmax.strict_check", a.strict_check)); box.append(q); }
    }
    c.append(box);
  }
  const den = h("ul", { class: "beside" });
  if (m.pilot_runs_excluded != null) den.append(h("li", {}, `Pilot runs excluded: ${m.pilot_runs_excluded}`));
  if (m.runs_of_other_cohorts_excluded != null) den.append(h("li", {}, `Runs of other cohorts excluded: ${m.runs_of_other_cohorts_excluded}`));
  for (const ic of m.incomplete_cells) {
    const li = h("li", {}, `${ic.cell}: ${cnt(ic.present)} of ${cnt(ic.planned)} planned runs present (${cnt(ic.missing)} missing); efficiency mean ${fmt(ic.eff_mean)}; `);
    li.append(verbatim(m, `incomplete_cells.${ic.cell}.note`, ic.note)); den.append(li);
  }
  if (!m.incomplete_cells.length) den.append(h("li", {}, "No incomplete cell recorded."));
  for (const t of m.lower_tail) den.append(h("li", {}, `Lower tail, ${t.cell}: n ${cnt(t.n)}, mean ${fmt(t.mean)}, minimum ${fmt(t.minimum)}, runs below the comparator's 1st percentile ${cnt(t.runs_below_comparator_1st_percentile)}`));
  c.append(den, h(`h${hl + 1}`, {}, "Cell labels"));
  const ul = h("ul", { class: "labels" });
  for (const L of m.labels) {
    const li = h("li", { "data-cell": L.cell });
    li.append(h("span", { class: "cell" }, L.cell + ": "), verbatim(m, L.key, L.label, "strong"));
    if (L.beside) li.append(h("p", { class: "beside" }, L.beside));
    li.append(ruleBlock(L.rule, "Rule for this label"));
    if (L.inner_rule) li.append(ruleBlock(L.inner_rule, "Rule for the classification inside it"));
    ul.append(li);
  }
  c.append(ul, h("p", { class: "beside" }, `${DATA.not_subtract.text} (${DATA.not_subtract.spec_ref})`));
  return c;
}

function contrastRow(m, r, showModel) {
  const row = h("div", { class: "row", "data-model": m.model, "data-contrast": r.id, "data-drawable": String(r.drawable) });
  const cid = h("div", { class: "cid" }), kind = r.kind.replace("_", "-");
  if (showModel) cid.append(h("span", {}, m.model), h("span", { class: "kind" }, `${r.id}, ${kind}`));
  else cid.append(h("span", {}, r.id), h("span", { class: "kind" }, kind));
  const plot = h("div", { class: "plot" });
  if (r.drawable) { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("width", "1"); s.setAttribute("height", "44"); plot.append(s); }
  else plot.append(h("p", { class: "empty" }, r.empty_reason));
  const v = h("div", { class: "verdict" });
  v.append(verbatim(m, r.key, r.classification, "strong"));
  if (r.direction) { v.append(document.createTextNode(" · ")); v.append(verbatim(m, `contrasts.${r.id}.direction`, r.direction)); }
  v.append(h("p", { class: "denom" }, denomText(r)));
  if (r.method_note) v.append(h("p", { class: "beside" }, r.method_note));
  if (r.rule_check && !r.rule_check.consistent) v.append(h("p", { class: "warn" }, "Fixture check: " + r.rule_check.problems.join("; ") + " (synthetic values are invented)."));
  v.append(ruleBlock(r.rule));
  row.append(cid, plot, v);
  return row;
}

function render() {
  hideTip();
  const panels = el("panels"), pending = [], ms = visibleModels();
  panels.replaceChildren();
  if (!ms.length) panels.append(h("p", { class: "empty" }, "No model selected. Select a model above to show its panel."));
  else if (state.group === "model") {
    for (const m of ms) {
      const p = h("div", { class: "model-panel", "data-model": m.model });
      p.append(modelCard(m, 2), h("h3", {}, `Contrasts, ${m.model}`));
      const list = h("div", { class: "rows roving", role: "group", "aria-label": `Contrasts for ${m.model}` });
      const rows = visibleRows(m);
      if (!rows.length) list.append(h("p", { class: "empty" }, "No contrast selected."));
      for (const r of rows) { const rw = contrastRow(m, r, false); list.append(rw); if (r.drawable) pending.push([rw, m, r]); }
      p.append(list); panels.append(p);
    }
  } else {
    const cards = h("section", { class: "cards", "aria-labelledby": "h-cards" });
    cards.append(h("h2", { id: "h-cards" }, "Identity and cell labels, per model"));
    for (const m of ms) cards.append(modelCard(m, 3));
    const cs = h("section", { class: "cgroups", "aria-labelledby": "h-cg" });
    cs.append(h("h2", { id: "h-cg" }, "Contrasts, models in the file's order"));
    const ids = DATA.contrast_ids.filter(id => state.contrasts.has(id));
    if (!ids.length) cs.append(h("p", { class: "empty" }, "No contrast selected."));
    const ownLabel = (DATA.models.find(x => x.decisions_only) || {}).decisions_only?.label_text;
    for (const id of ids) {
      const g = h("section", { class: "cgroup", "data-contrast": id });
      g.append(h("h3", {}, id), h("p", { class: "beside scale-note" }, "Each row uses its own model's scale; read each row against its own margin band, not against the row above it."));
      const chat = h("div", { class: "rows roving", role: "group", "aria-label": `${id}, chat models` });
      const own = h("div", { class: "rows roving own", role: "group", "aria-label": `${id}, decisions-only model, reported on its own` });
      for (const m of ms) {
        const r = m.contrasts.find(x => x.id === id); if (!r) continue;
        const rw = contrastRow(m, r, true);
        (m.decisions_only ? own : chat).append(rw);
        if (r.drawable) pending.push([rw, m, r]);
      }
      if (chat.children.length) g.append(chat);
      if (own.children.length) g.append(h("h4", {}, `${ownLabel}: reported on its own`), own);
      cs.append(g);
    }
    panels.append(cards, cs);
  }
  for (const [rw, m, r] of pending) {
    const svg = rw.querySelector(".plot svg");
    drawRow(svg, m, r, domainFor(m), Math.max(160, Math.floor(svg.parentNode.clientWidth)), DATA.levels, { show: showTip, hide: hideTip });
  }
  wireRoving();
  const n = renderTable();
  el("live").textContent = `Showing ${state.models.size} of ${DATA.models.length} models and ${state.contrasts.size} of ${DATA.contrast_ids.length} contrasts (${n} row${n === 1 ? "" : "s"}).`;
  el("f-reset").disabled = atDefaults();
  for (const b of el("f-models").querySelectorAll("button")) b.setAttribute("aria-pressed", String(state.models.has(b.dataset.model)));
  for (const cb of el("f-contrasts").querySelectorAll("input")) cb.checked = state.contrasts.has(cb.value);
  el("f-group").value = state.group;
}

function renderTable() {
  const t = el("t-contrasts"); t.replaceChildren();
  t.append(h("caption", {}, "One row per model and contrast, in the file's model order, then C1 to C8. Not sortable by value: ranking rows would compare models the analysis keeps apart."));
  const cols = ["Model", "Contrast", "Classification (verbatim)", "Rule reads", `${pct(DATA.levels.equivalence)} equivalence interval`, `${pct(DATA.levels.directional)} directional interval`, "Margin δ", "Estimated difference (LLM − comparator)", "LLM runs (not defined)", "Comparator runs", "Runs trading of runs", "Interval method", "Fixture check"];
  const thead = h("thead"), hr = h("tr"); cols.forEach(c => hr.append(h("th", { scope: "col" }, c))); thead.append(hr);
  const tb = h("tbody"); let n = 0;
  for (const m of visibleModels()) for (const r of visibleRows(m)) {
    n++;
    const row = h("tr", { "data-model": m.model, "data-contrast": r.id });
    const td = (v, num) => row.append(h("td", num ? { class: "num" } : {}, v));
    td(m.model); td(r.id);
    const c = h("td"); c.append(verbatim(m, r.key, r.classification)); row.append(c);
    td(readsText(r)); td(iv(r.eq), true); td(iv(r.dir), true); td(fmt(r.delta), true); td(fmt(r.diff), true);
    td(r.n_llm != null ? `${r.n_llm} (${cnt(r.n_llm_undefined)})` : "—", true); td(cnt(r.n_comparator), true);
    td(r.runs != null ? `${cnt(r.runs_trading)} of ${r.runs}` : "—", true); td(r.method || "—");
    td(!r.rule_check ? "—" : r.rule_check.consistent ? "consistent with the rule" : r.rule_check.problems.join("; "));
    tb.append(row);
  }
  if (!n) { const row = h("tr"); row.append(h("td", { colspan: cols.length, class: "empty" }, "No rows: select a model and a contrast.")); tb.append(row); }
  t.append(thead, tb);
  el("tbl-count").textContent = `${n} row${n === 1 ? "" : "s"}`;
  return n;
}

function downloadCsv() {
  const head = ["record", "model", "item", "text", "analysis_json_key", "rule_reads", "eq_level", "eq_lo", "eq_hi", "dir_level", "dir_lo", "dir_hi", "delta", "diff", "n_llm", "n_llm_undefined", "n_comparator", "runs_trading", "runs", "method", "fixture_check", "source"];
  const esc = v => { const s = v === undefined || v === null ? "" : String(v); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const lines = [`# ${DATA.banner}`, `# ${DATA.approximate_sentence}`, head.join(",")];
  const push = o => lines.push(head.map(k => esc(o[k])).join(","));
  for (const m of visibleModels()) {
    push({ record: "inference", model: m.model, text: m.inference, analysis_json_key: "inference" });
    for (const L of m.labels) push({ record: "cell label", model: m.model, item: L.cell, text: L.label, analysis_json_key: L.key, source: L.rule.spec_ref });
    for (const r of visibleRows(m)) push({
      record: "contrast", model: m.model, item: r.id, text: r.classification, analysis_json_key: r.key,
      rule_reads: r.drawable ? r.reads : "", eq_level: r.drawable ? r.eq_level : "", eq_lo: r.eq?.[0], eq_hi: r.eq?.[1],
      dir_level: r.drawable ? r.dir_level : "", dir_lo: r.dir?.[0], dir_hi: r.dir?.[1], delta: r.delta, diff: r.diff,
      n_llm: r.n_llm, n_llm_undefined: r.n_llm_undefined, n_comparator: r.n_comparator, runs_trading: r.runs_trading, runs: r.runs,
      method: r.method, fixture_check: r.rule_check ? (r.rule_check.consistent ? "consistent" : r.rule_check.problems.join("; ")) : "", source: r.rule.spec_ref });
  }
  const url = URL.createObjectURL(new Blob([lines.join("\n") + "\n"], { type: "text/csv;charset=utf-8" }));
  const a = h("a", { href: url, download: "contrast-panel-synthetic.csv" }); document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function showTip(node, m, r) {
  const t = el("tip");
  t.replaceChildren(h("strong", {}, r.classification), h("p", {}, `${m.model} · ${r.id}`),
    h("p", {}, `${pct(DATA.levels.equivalence)} equivalence interval ${iv(r.eq)}; ${pct(DATA.levels.directional)} directional interval ${iv(r.dir)}; margin ±${fmt(r.delta)}; estimated difference (LLM − comparator) ${fmt(r.diff)}.`),
    h("p", {}, `The rule reads ${readsText(r)}: ${r.rule.text || "no spec sentence (code text)"}`));
  if (r.rule.spec_ref) t.append(h("p", { class: "ref" }, `Source: ${r.rule.spec_ref}`));
  t.hidden = false;
  const b = node.getBoundingClientRect(), w = t.offsetWidth, ht = t.offsetHeight;
  t.style.left = Math.max(8, Math.min(b.left, innerWidth - w - 8)) + "px";
  t.style.top = (b.bottom + ht + 8 < innerHeight ? b.bottom + 6 : Math.max(8, b.top - ht - 6)) + "px";
}
function hideTip() { el("tip").hidden = true; }

function wireRoving() {
  for (const grp of document.querySelectorAll("#panels .roving")) {
    const marks = [...grp.querySelectorAll(".mark")];
    marks.forEach((mk, i) => mk.setAttribute("tabindex", i === 0 ? "0" : "-1"));
    grp.onkeydown = e => {
      const i = marks.indexOf(document.activeElement); if (i < 0) return;
      let j = null;
      if (e.key === "ArrowDown" || e.key === "ArrowRight") j = Math.min(marks.length - 1, i + 1);
      else if (e.key === "ArrowUp" || e.key === "ArrowLeft") j = Math.max(0, i - 1);
      else if (e.key === "Home") j = 0; else if (e.key === "End") j = marks.length - 1;
      else if (e.key === "Escape") { hideTip(); return; }
      if (j === null) return;
      e.preventDefault(); marks[i].setAttribute("tabindex", "-1"); marks[j].setAttribute("tabindex", "0"); marks[j].focus();
    };
  }
}

function buildControls() {
  const fm = el("f-models");
  for (const m of DATA.models) {
    const b = h("button", { type: "button", "aria-pressed": "true", "data-model": m.model }, m.model);
    b.onclick = () => { state.models.has(m.model) ? state.models.delete(m.model) : state.models.add(m.model); render(); };
    fm.append(b);
  }
  const fc = el("f-contrasts");
  for (const id of DATA.contrast_ids) {
    const lab = h("label", { class: "chk" }), cb = h("input", { type: "checkbox", value: id }); cb.checked = true;
    cb.onchange = () => { cb.checked ? state.contrasts.add(id) : state.contrasts.delete(id); render(); };
    lab.append(cb, document.createTextNode(" " + id)); fc.append(lab);
  }
  el("f-group").onchange = e => { state.group = e.target.value; render(); };
  el("f-reset").onclick = () => { state = defaults(); render(); };
  el("f-export").onclick = downloadCsv;
}

function buildLegend() {
  const ul = h("ul", { class: "legend-items" });
  const item = (k, text) => { const li = h("li"); li.append(glyph(k), document.createTextNode(text)); ul.append(li); };
  item("eq", `Solid line: the ${pct(DATA.levels.equivalence)} equivalence interval. "Equivalent" needs it inside the margin band.`);
  item("dir", `Dashed line: the ${pct(DATA.levels.directional)} directional interval. "Materially higher" or "lower" needs it wholly beyond +δ or −δ.`);
  item("reads", "Thicker line: the interval this row's rule reads (both are thick for \"unresolved\").");
  item("band", "Band with edges: the margin (−δ, +δ). The axis is in units of each row's own δ; each model's span is set by its own values only.");
  item("pt", "Dot: the estimated difference (LLM − comparator), the point estimate.");
  el("legend").append(ul, h("p", {}, "Labels are printed verbatim from the file; focus or hover a row for its rule. Rows are never sorted or combined across models."));
}

const setBannerH = () => document.documentElement.style.setProperty("--banner-h", el("banner").getBoundingClientRect().height + "px");
async function main() {
  try { DATA = await loadData(); }
  catch (e) { const le = el("load-error"); le.textContent = "The data did not load: " + e.message; le.hidden = false; return; }
  el("banner-text").textContent = DATA.banner; setBannerH();
  state = defaults(); buildControls(); buildLegend(); render();
  let w = innerWidth;
  addEventListener("resize", () => { setBannerH(); if (Math.abs(innerWidth - w) > 4) { w = innerWidth; render(); } });
  document.addEventListener("keydown", e => { if (e.key === "Escape") hideTip(); });
}
main();
