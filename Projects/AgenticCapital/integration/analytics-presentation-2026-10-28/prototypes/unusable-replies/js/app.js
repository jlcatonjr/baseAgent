// Prototype 3 (Plan B2): per-cell unusable replies and failures, one facet per model. Every control changes `state` and
// calls render(). Each facet is computed from its own model's runs only; there is no facet, row or number that combines
// models. Sorting and the time window act within one facet.
import { loadData } from "./load.js";
import { prepareModel, filterRuns, cellsOf, sortCells } from "./cells.js";
import { facetMax, axisSvg, drawCell, drawTimeline, pctFmt, pct3, intFmt, IV_LABEL } from "./charts.js";

const d3 = window.d3;
const el = id => document.getElementById(id);
function h(tag, attrs = {}, text) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null && v !== false) n.setAttribute(k, String(v));
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}
let DATA, MODELS, state;
const CONFOUND = "Model and provider are confounded: each model was served by its own provider or providers, so a difference between facets cannot be put down to the model alone. Facets are side by side for reading, not for subtraction.";
const SORTS = [["cell", "Battery-cell order"], ["rate-desc", "Unusable rate, high to low"], ["rate-asc", "Unusable rate, low to high"], ["n-desc", "Answered calls (n), most first"]];
const defaults = () => ({ blocks: new Set(DATA.blocks), substrates: new Set(DATA.substrates), waves: new Set(DATA.waves),
  sort: new Map(), win: new Map(), winLabel: new Map() });
const atDefaults = () => state.blocks.size === DATA.blocks.length && state.substrates.size === DATA.substrates.length &&
  state.waves.size === DATA.waves.length && ![...state.sort.values()].some(v => v !== "cell") && !state.win.size;
const kindText = list => list.length ? list.map(([k, v]) => `${k.replace(/_/g, " ")} ${intFmt(v)}`).join(" · ") : "none";
const failedText = fr => { const e = Object.entries(fr); return e.length ? e.map(([k, v]) => `${k} ${v}`).join(" · ") : "none"; };
const slug = s => s.replace(/[^a-z0-9]+/gi, "-");

function showTip(node, c) {
  const t = el("tip");
  t.replaceChildren(h("strong", {}, `${c.model} · ${c.key}`),
    h("p", {}, `Unusable replies: ${intFmt(c.k)} of n = ${intFmt(c.n)} answered calls, ${pct3(c.rate)}; ${IV_LABEL}: ${pct3(c.ci[0])} to ${pct3(c.ci[1])} (Beta(1,1) prior, equal-tailed).`),
    h("p", {}, `Kinds: ${kindText(c.kind_list)}.`),
    h("p", {}, `Default rule decided about ${pctFmt(c.rule)} of n = ${intFmt(c.opps)} opportunities (estimated: ${intFmt(c.fail)} failed attempts are inferred from the unsettled reservation).`),
    h("p", {}, `Runs: ${c.runs_done} with a result of ${c.runs}; without a result: ${failedText(c.failed_runs)}.`));
  t.hidden = false;
  const b = node.getBoundingClientRect(), w = t.offsetWidth, ht = t.offsetHeight;
  t.style.left = Math.max(8, Math.min(b.left, innerWidth - w - 8)) + "px";
  t.style.top = (b.bottom + ht + 8 < innerHeight ? b.bottom + 6 : Math.max(8, b.top - ht - 6)) + "px";
}
function hideTip() { el("tip").hidden = true; }
const hooks = { show: showTip, hide: hideTip };

function dayWindows(pm) {
  const days = new Set();
  for (const r of pm.runs) if (r.done) days.add(Math.floor(r.mid / 86400));
  return [...days].sort((a, b) => a - b).map(d => [d * 86400, d * 86400 + 86399.999]);
}

function facet(pm, i, width) {
  const win = state.win.get(pm.model) || null;
  const runs = filterRuns(pm, state, win);
  const cells = sortCells(cellsOf(pm, runs, DATA.blocks, DATA.label_kinds), state.sort.get(pm.model) || "cell");
  const id = `f-${slug(pm.model)}`;
  const sec = h("section", { class: "facet", "data-model": pm.model, "data-brush": win ? win.join(",") : "", "aria-labelledby": `${id}-h` });
  const head = h("h2", { id: `${id}-h`, class: "facet-title" });
  head.append(h("span", { class: "facet-model" }, pm.model), h("span", { class: "facet-banner" }, DATA.banner));
  sec.append(head);
  let shown = 0, noResult = 0; for (const r of runs) { shown++; if (!r.done) noResult++; }
  sec.append(h("p", { class: "facet-meta" }, `${pm.slug}. ${intFmt(shown)} of ${intFmt(pm.runs.length)} runs pass the filters${win ? " and this facet's time window" : ""}; ${noResult} of them ended without a result.` +
    (win ? " While a time window is set, runs without a result (they have no time) are left out." : "")));
  for (const [b, t] of Object.entries(pm.undefined_blocks)) if (state.blocks.has(b)) sec.append(h("p", { class: "note" }, `${b}: ${t}`));

  const ctl = h("div", { class: "facet-ctl" });
  const sl = h("label", { for: `${id}-sort` }, "Sort battery cells in this facet"), ss = h("select", { id: `${id}-sort`, "data-role": "sort" });
  for (const [v, t] of SORTS) { const o = h("option", { value: v }, t); if ((state.sort.get(pm.model) || "cell") === v) o.selected = true; ss.append(o); }
  ss.onchange = () => { state.sort.set(pm.model, ss.value); render(); };
  const wl = h("label", { for: `${id}-win` }, "Time window"), ws = h("select", { id: `${id}-win`, "data-role": "window" });
  ws.append(h("option", { value: "" }, "All times"));
  for (const [a, b] of dayWindows(pm)) ws.append(h("option", { value: `${a},${b}` }, `${d3.utcFormat("%-d %b %Y")(new Date(a * 1000))} (UTC day)`));
  if (win) {
    const v = win.join(",");
    if (![...ws.options].some(o => o.value === v)) ws.append(h("option", { value: v }, "Brushed window"));
    ws.value = v;
  }
  ws.onchange = () => { if (ws.value) state.win.set(pm.model, ws.value.split(",").map(Number)); else state.win.delete(pm.model); render(); };
  const clr = h("button", { type: "button", "data-role": "clear-window", disabled: win ? null : "disabled" }, "Clear time window");
  clr.onclick = () => { state.win.delete(pm.model); render(); };
  for (const [l, c] of [[sl, ss], [wl, ws]]) { const d = h("div", { class: "ctl" }); d.append(l, c); ctl.append(d); }
  ctl.append(clr); sec.append(ctl);

  const tlw = Math.max(260, Math.min(width, 1100));
  const fig = h("figure", { class: "timeline" });
  const cap = h("figcaption", {}, `Runs of ${pm.model} over time (UTC): each dot is one run's unusable-reply share. Each dot's share is out of that run's own answered calls; runs with few calls scatter widely; the y-axis is this facet's own. Drag across the plot to keep only that window in this facet; no other facet changes.`);
  const tsvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  tsvg.setAttribute("role", "img"); tsvg.setAttribute("aria-label", `Timeline of ${pm.model}'s runs; the time window is also set with the Time window menu.`);
  fig.append(cap, tsvg); sec.append(fig);
  const tl = drawTimeline(tsvg, pm, runs, win, tlw, w => { if (w) state.win.set(pm.model, w); else state.win.delete(pm.model); render(); });
  sec.append(h("p", { class: "win-desc" }, `Time window: ${tl.describe(win)}.`));

  if (!cells.length) { sec.append(h("p", { class: "empty" }, "No battery cell of this model passes the filters.")); return { sec, cells }; }
  const pw = Math.max(140, Math.min(420, width - 40 < 700 ? width - 40 : Math.floor(width * 0.34)));
  const drawn = cells.filter(c => c.ci);
  const axis = h("div", { class: "row axis-row", "aria-hidden": "true" });
  const asvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  axis.append(h("span", { class: "cell-label" }, "Unusable-reply rate →"), asvg);
  sec.append(axis);
  const xmax = drawn.length ? axisSvg(asvg, facetMax(drawn), pw) : 0.01;
  const list = h("div", { class: "rows roving", role: "group", "aria-label": `Cells of ${pm.model}` });
  for (const c of cells) {
    const row = h("div", { class: "row", "data-model": pm.model, "data-cell": c.key });
    const lab = h("span", { class: "cell-label" }); lab.append(h("span", { class: "blk" }, c.block), h("span", { class: "sub" }, c.substrate));
    row.append(lab);
    if (c.ci) {
      const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); row.append(s); drawCell(s, c, xmax, pw, hooks);
      const nums = h("span", { class: "nums" });
      nums.append(h("span", { class: "rate" }, pct3(c.rate)), document.createTextNode(" "), h("span", { class: "nlab", "data-n": c.n }, `(${intFmt(c.k)} of n = ${intFmt(c.n)})`));
      nums.append(h("span", { class: "ci-txt" }, `${IV_LABEL}: ${pct3(c.ci[0])} to ${pct3(c.ci[1])}`));
      nums.append(h("span", { class: "rule", "data-rule": c.rule, "data-opps": c.opps }, `default rule ≈ ${pctFmt(c.rule)} (estimated), n = ${intFmt(c.opps)}`));
      row.append(nums);
    } else {
      row.append(h("span", { class: "empty" }, !c.defined ? "Not defined for this model and block (see the note above)." : "No run in this battery cell returned a result, so there is no rate."));
      row.append(h("span", { class: "nums" }));
    }
    const kinds = h("span", { class: "kinds" });
    kinds.append(h("span", { class: "k-un" }, c.defined ? `Kinds: ${kindText(c.kind_list)}` : "Kinds: not defined"),
      h("span", { class: "k-fail" }, `Failed attempts (estimated) ${intFmt(c.fail)} · runs without a result: ${failedText(c.failed_runs)}`));
    row.append(kinds);
    list.append(row);
  }
  sec.append(list);
  return { sec, cells };
}

function wireRoving() {
  for (const grp of document.querySelectorAll("#facets .roving")) {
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

function table(perModel) {
  const t = el("t-cells"); t.replaceChildren();
  t.append(h("caption", {}, `${DATA.banner}. One row per model and battery cell; rows of one model stay together, in the file's model order. Rows follow each facet's time window, where one is set.`));
  const cols = ["Model", "Block", "Substrate", "Runs with a result / runs", "Unusable (k)", "Answered calls (n)", "Unusable rate", IV_LABEL, "Default rule (estimated)", "Opportunities (n, estimated)", "Failed attempts (estimated)", "Runs without a result", "Kinds"];
  const hr = h("tr"); for (const c of cols) hr.append(h("th", { scope: "col" }, c)); const th = h("thead"); th.append(hr); t.append(th);
  const tb = h("tbody"); let n = 0;
  for (const { pm, cells } of perModel) for (const c of cells) {
    const tr = h("tr", { "data-model": pm.model, "data-cell": c.key }); n++;
    const td = (v, cls) => tr.append(h("td", cls ? { class: cls } : {}, v));
    td(pm.model); td(c.block); td(c.substrate); td(`${c.runs_done} / ${c.runs}`, "num");
    td(c.defined ? intFmt(c.k) : "not defined", "num"); td(intFmt(c.n), "num td-n");
    td(c.ci ? pct3(c.rate) : "—", "num td-rate"); td(c.ci ? `${pct3(c.ci[0])} to ${pct3(c.ci[1])}` : "—", "num");
    td(c.rule === null ? "—" : pctFmt(c.rule), "num td-rule"); td(intFmt(c.opps), "num"); td(intFmt(c.fail), "num");
    td(failedText(c.failed_runs)); td(c.defined ? kindText(c.kind_list) : "not defined");
    tb.append(tr);
  }
  t.append(tb);
  el("tbl-count").textContent = `${n} row${n === 1 ? "" : "s"} (model × battery cell)`;
  return n;
}

function render() {
  hideTip();
  const box = el("facets"), width = Math.min(box.clientWidth || innerWidth, 1180);
  box.replaceChildren();
  const facetModels = MODELS;
  const perModel = [];
  facetModels.forEach((pm, i) => { const { sec, cells } = facet(pm, i, width); box.append(sec); perModel.push({ pm, cells }); });
  const n = table(perModel);
  el("live").textContent = `${MODELS.length} model facets; ${state.blocks.size} of ${DATA.blocks.length} blocks, ${state.substrates.size} of ${DATA.substrates.length} substrates, ${state.waves.size} of ${DATA.waves.length} waves (${n} rows)`;
  el("f-reset").disabled = atDefaults();
  for (const inp of document.querySelectorAll("#filters input[type=checkbox]")) inp.checked = state[inp.dataset.dim].has(inp.value);
  wireRoving();
}

function buildControls() {
  for (const [dim, id, vals] of [["blocks", "f-blocks", DATA.blocks], ["substrates", "f-substrates", DATA.substrates], ["waves", "f-waves", DATA.waves]]) {
    const fs = el(id);
    for (const v of vals) {
      const lab = h("label", { class: "chk" }), cb = h("input", { type: "checkbox", value: v, "data-dim": dim }); cb.checked = true;
      cb.onchange = () => { cb.checked ? state[dim].add(v) : state[dim].delete(v); render(); };
      lab.append(cb, document.createTextNode(" " + v)); fs.append(lab);
    }
  }
  el("f-reset").onclick = () => { state = defaults(); render(); };
}

function buildLegend() {
  const d = DATA.definitions, ul = h("ul", { class: "legend-items" });
  for (const [k, t] of [["Battery cell", d.cell], ["Wave", d.wave], ["Dot", "the unusable-reply rate, k / n: k unusable replies of n answered calls. n is printed beside every rate. An open dot marks k = 0."],
    ["Line", `the ${IV_LABEL}: ${d.interval}`], ["Unusable reply", d.unusable], ["Default rule (estimated)", `(k + failed attempts) / (n + failed attempts). A failed attempt is ${d.failed_attempt}.`],
    ["Scale", "each facet's axis runs from 0 to its own largest interval end, so dot positions are not comparable between facets."]]) {
    const li = h("li"); li.append(h("strong", {}, k + ": "), document.createTextNode(t)); ul.append(li);
  }
  el("legend").append(ul);
}

const setBannerH = () => document.documentElement.style.setProperty("--banner-h", el("banner").getBoundingClientRect().height + "px");
async function main() {
  try { DATA = await loadData(); }
  catch (e) { const le = el("load-error"); le.textContent = "The data did not load: " + e.message; le.hidden = false; return; }
  el("banner-text").textContent = DATA.banner; setBannerH();
  MODELS = DATA.models.map(m => prepareModel(m, DATA.fields));
  for (const id of ["confound-facets", "confound-table"]) el(id).textContent = CONFOUND;
  state = defaults(); buildControls(); buildLegend(); render();
  let w = innerWidth;
  addEventListener("resize", () => { setBannerH(); if (Math.abs(innerWidth - w) > 4) { w = innerWidth; render(); } });
  document.addEventListener("keydown", e => { if (e.key === "Escape") hideTip(); });
}
main();
