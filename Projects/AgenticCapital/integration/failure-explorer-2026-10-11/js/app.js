// app.js: page wiring for the failure explorer. Loads index.json and every file it lists (load.js), computes every
// table and test in the page (analysis.js, metrics.js), renders the external reports (report.js) and draws the panels
// with the shared components (charts.js). Import direction: load → stats → estimate → analysis → {charts, report} → app.
import { loadAll } from "./load.js";
import { build } from "./analysis.js";
import { metrics } from "./metrics.js";
import { fillReports, renderVerdicts, renderAnswers, inline } from "./report.js";
import { css, OWN, el, badge, width, debounce, nticks, inkOn, showTipAt, hideTip, hover, summarize, focusableRegions, seqScale,
  rateChart, heatChart, obsExpChart, latencyChart, wilson, fmtPct, fmtInt, fmtP, signed, utc, utcHM, utcIso, plural, daySpan } from "./charts.js";
const d3 = globalThis.d3;
window.__explorerStarted = true;

let loaded;
try { loaded = await loadAll(); }
catch (e) {
  const box = document.getElementById("load-error"); box.hidden = false;
  box.textContent = `The page could not load its data and reports (${e.message}). Open it through a local server in its folder ` +
    `(python3 -m http.server 8000 --bind 127.0.0.1, then http://127.0.0.1:8000/failure-explorer.html), or open failure-explorer.bundle.html.`;
  throw e;
}
const { index, data, reports } = loaded;
const D = build(data, index);
const M = metrics(D);
fillReports(reports, M);
renderVerdicts(document.getElementById("verdicts-a"), reports.panels.verdicts.a, M, "a");
renderVerdicts(document.getElementById("verdicts-b"), reports.panels.verdicts.b, M, "b");
renderAnswers(document.getElementById("answers"), reports.answers, M);

// ---------- header and footer (provenance, from index.json) ----------
(function header() {
  const p = D.provenance;
  document.getElementById("prov-line").textContent = `Index ${index.schema}, generated ${index.generated}; data extracted at repository ${String(index.extracted_at_head || "?").slice(0, 10)}; ` +
    `${index.datasets.length} datasets, ${index.reports.length} reports, ${index.scripts.length} scripts (see INDEX.md)`;
  document.getElementById("foot-exposure").textContent = "Exposure: " + p.exposure;
  document.getElementById("foot-owners").textContent = "Datasets: " + index.datasets.map(d => `${d.id} (${d.owner}): ${d.title}`).join(" · ");
  document.getElementById("foot-inputs").textContent = "Sources: " + p.inputs.map(i => `${i.path}${i.rows != null ? " (" + fmtInt(i.rows) + ")" : ""} sha256 ${String(i.sha256).slice(0, 12)}`).join(" · ");
})();

// ---------- the parity matrix (reports/panels.json) ----------
(function parity() {
  const t = document.getElementById("t-parity");
  t.append(el("caption", { class: "sr" }, "The nine questions and what each part can show"));
  const head = el("tr"); ["#", "Question", "Part A · jlcatonjr's runs", "Part B · Kevin's ZI simulations"].forEach(c => head.append(el("th", { scope: "col" }, c))); const th = el("thead"); th.append(head); t.append(th);
  const tb = el("tbody");
  for (const r of reports.panels.parity) { const tr = el("tr"); r.forEach((v, i) => { const td = el("td", i === 0 ? { class: "n" } : {}, v); if (i === 2 || i === 3) { td.append(document.createTextNode(" · ")); td.append(el("a", { href: `#${i === 2 ? "a" : "b"}-q${r[0]}`, class: "qlink" }, `Open in Part ${i === 2 ? "A" : "B"}`)); } tr.append(td); }); tb.append(tr); }
  t.append(tb);
})();

// ---------- entities ----------
const MODELS = ["jev-1.13", "qwen-2.5-7b", "llama-3.1-8b", "mistral-nemo", "gpt-5-nano"];
const MCOL = { "jev-1.13": "--s1", "qwen-2.5-7b": "--s2", "llama-3.1-8b": "--s3", "mistral-nemo": "--s4", "gpt-5-nano": "--s5" };
const mcol = m => css(MCOL[m] || "--muted");
const BAT = D.battery;
const done = BAT.filter(r => r.err === "none");
const interrupted = BAT.filter(r => r.err !== "none");
const repeats = done.filter(r => r.run_ix > 1).length;
const ERRWORDS = { "operator-SIGINT": "stopped by the operator", "operator-SIGTERM": "terminated by the operator", "cell-watchdog-3600s": "stopped by the 3,600 s cell watchdog", "cell-exit-1": "exited with an error", "other": "other" };
const provOf = {};
for (const r of D.receipts) { if (!provOf[r.model]) provOf[r.model] = {}; provOf[r.model][r.provider] = (provOf[r.model][r.provider] || 0) + r.n; }
const domProv = m => provOf[m] ? Object.entries(provOf[m]).sort((a, b) => b[1] - a[1])[0][0] : "?";
// ---------- every source ----------
(function allSources() {
  const att = s => s.settled ?? ((s.answered || 0) + (s.failures || 0));
  const PROBE_EP = { "parasail/fp8": "Parasail fp8", "deepinfra/fp8": "DeepInfra fp8", "nebius/fp8": "Nebius fp8" };
  const rows = [];
  const G = { wave: "jlcatonjr's runs · battery, both waves · estimated attempts", v1: "jlcatonjr's runs · September runs · attempts", probe: "jlcatonjr's runs · endpoint probe · attempts", pilot: "Kevin's ZI simulations · pilots · settled attempts", screen: "Kevin's ZI simulations · screen v5 (6 Oct) · settled attempts" };
  for (const m of MODELS) { const rs = done.filter(r => r.model === m); rows.push({ owner: "jlcatonjr", grp: G.wave, label: m, sub: `${domProv(m)}${Object.keys(provOf[m] || {}).length > 1 ? " +" + (Object.keys(provOf[m]).length - 1) : ""}`, k: d3.sum(rs, r => r.fail), n: d3.sum(rs, r => r.fail + r.calls) }); }
  for (const [m, g] of d3.group(D.battery_v1, r => r.model)) rows.push({ owner: "jlcatonjr", grp: G.v1, label: m, sub: "routed", k: d3.sum(g, r => r.err), n: d3.sum(g, r => r.calls) });
  for (const [e, g] of d3.group(D.probe, r => r.endpoint)) rows.push({ owner: "jlcatonjr", grp: G.probe, label: "gemma-3-27b-it", sub: PROBE_EP[e] || e, k: g.filter(r => !r.ok).length, n: g.length });
  for (const m of D.pilot.models) rows.push({ owner: "Kevin", grp: G.pilot, label: m.model, sub: m.endpoint, k: m.failures, n: m.settled });
  for (const [m, v] of d3.rollup(D.screens.filter(s => s.screen === "screens_20261006_v5"), g => ({ k: d3.sum(g, s => s.failures || 0), n: d3.sum(g, att), ep: g[0].endpoint }), s => s.model)) rows.push({ owner: "Kevin", grp: G.screen, label: m, sub: v.ep, k: v.k, n: v.n });
  const order = Object.values(G);
  rows.sort((a, b) => order.indexOf(a.grp) - order.indexOf(b.grp) || (b.k > 0) - (a.k > 0) || (b.k / b.n) - (a.k / a.n) || b.n - a.n);
  const draw = () => rateChart("v-all", rows, { group: r => r.grp, left: 380, ev: "failed attempts", refs: [{ v: 0.05, label: "Experiment 1's 5% rule" }], summary: `Infrastructure-failure rate by model and endpoint for ${rows.length} rows, grouped by owner and source.` });
  draw(); window.addEventListener("resize", debounce(draw, 150));
})();

// ---------- Part A: battery explorer ----------
const KINDS = {
  infra: { rateLabel: "Infrastructure-failure rate (estimated)", label: "Infrastructure", k: r => r.fail, n: r => r.fail + r.calls, unit: "attempts (successful calls + estimated failed attempts)", ev: "estimated failed attempts", short: "est. failed" },
  unusable: { rateLabel: "Unusable-reply rate", label: "Unusable reply", k: r => r.unusable, n: r => r.calls, unit: "successful calls (the model answered)", ev: "unusable replies", short: "unusable" },
  length: { rateLabel: "Truncated-reply rate", label: "Truncated", k: r => r.length, n: r => r.calls, unit: "successful calls cut at the token limit", ev: "truncated replies", short: "truncated" },
};
const DIMS = { model: "Model", prov: "Main provider of the cell", substrate: "Substrate (language port)", kind: "Substrate kind", block: "Block (prompt)", seed: "Seed", part: "Battery part", wave: "Wave" };
const DEFAULTS = { kind: "infra", wave: "lean-2026-10", block: "all", skind: "all", time: null, models: MODELS.join() };
const S = { kind: "infra", wave: "lean-2026-10", block: "all", skind: "all", models: new Set(MODELS), time: null, gb: "model", gb2: "substrate", sort: { key: "k", dir: -1 } };
const mid = r => r.t0 == null ? null : (r.t0 + r.t1) / 2;
const BIN = D.provenance.bin_seconds;
function excluded() {
  if (S.kind === "unusable") return "jev-1.13 on the battery's zi block is left out: its draws are not zi options, so every reply is unusable by construction.";
  if (S.kind === "length") return "jev-1.13 is left out: it returns draws, not text, so it cannot be truncated.";
  return "";
}
function baseRows(useTime = true) {
  return done.filter(r => (S.wave === "all" || r.wave === S.wave) && (S.block === "all" || r.block === S.block) && (S.skind === "all" || r.kind === S.skind)
    && S.models.has(r.model) && !(S.kind === "unusable" && r.model === "jev-1.13" && r.seam === "zi") && !(S.kind === "length" && r.model === "jev-1.13")
    && (!useTime || !S.time || (mid(r) >= S.time[0] && mid(r) < S.time[1])));
}
function windows() {
  const rs = done.filter(r => (S.wave === "all" || r.wave === S.wave) && r.t0 != null);
  const [a, b] = d3.extent(rs.flatMap(r => [r.t0, r.t1]));
  const out = [["", "All times"]];
  if (a == null) return out;
  const day = 86400, six = 21600;
  for (let t = Math.floor(a / six) * six; t < b; t += six) out.push([`${t}-${t + six}`, `${utc(new Date(t * 1000))} – ${d3.utcFormat("%H:%M")(new Date((t + six) * 1000))}`]);
  return out;
}
function fillWindows() {
  const s = document.getElementById("f-window"); s.replaceChildren();
  const opts = windows(); let matched = false;
  for (const [v, t] of opts) { const o = el("option", { value: v }, t); if (S.time && v === `${S.time[0]}-${S.time[1]}`) { o.selected = true; matched = true; } s.append(o); }
  if (S.time && !matched) { const o = el("option", { value: "custom" }, `Brushed: ${utc(new Date(S.time[0] * 1000))} – ${utc(new Date(S.time[1] * 1000))}`); o.selected = true; s.append(o); }
}
(function controls() {
  const seg = document.getElementById("f-kind");
  for (const [k, v] of Object.entries(KINDS)) {
    const b = el("button", { type: "button", role: "radio", "aria-checked": String(k === S.kind), tabindex: k === S.kind ? "0" : "-1" }, v.label);
    b.onclick = () => { S.kind = k; seg.querySelectorAll("button").forEach(x => { x.setAttribute("aria-checked", String(x === b)); x.setAttribute("tabindex", x === b ? "0" : "-1"); }); renderBattery(); };
    b.onkeydown = e => { const bs = [...seg.querySelectorAll("button")], i = bs.indexOf(b); const j = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (j) { e.preventDefault(); const n = bs[(i + j + bs.length) % bs.length]; n.focus(); n.click(); } };
    seg.append(b);
  }
  const opt = (sel, vals, cur) => { const s = document.getElementById(sel); vals.forEach(([v, t]) => { const o = el("option", { value: v }, t); if (v === cur) o.selected = true; s.append(o); }); return s; };
  opt("f-wave", [["lean-2026-10", "lean-2026-10 · 4–6 Oct"], ["lean-2026-10-zi-rerun", "zi rerun · 10–11 Oct"], ["all", "Both waves"]], S.wave).onchange = e => { S.wave = e.target.value; S.time = null; renderBattery(); };
  opt("f-block", [["all", "All blocks"], ...[...new Set(done.map(r => r.block))].sort().map(b => [b, b])], "all").onchange = e => { S.block = e.target.value; renderBattery(); };
  opt("f-skind", [["all", "All kinds"], ...[...new Set(done.map(r => r.kind))].sort().map(b => [b, b])], "all").onchange = e => { S.skind = e.target.value; renderBattery(); };
  opt("f-gb", Object.entries(DIMS), S.gb).onchange = e => { S.gb = e.target.value; renderBattery(); };
  opt("f-gb2", Object.entries(DIMS).filter(([k]) => k !== "model"), S.gb2).onchange = e => { S.gb2 = e.target.value; renderBattery(); };
  document.getElementById("f-window").onchange = e => { const v = e.target.value; if (v === "custom") return; S.time = v ? v.split("-").map(Number) : null; renderBattery(); };
  const chips = document.getElementById("f-models");
  for (const m of MODELS) {
    const b = el("button", { type: "button", class: "chip", "aria-pressed": "true" }); const k = el("span", { class: "key", "aria-hidden": "true" }); k.style.background = mcol(m); b.append(k, document.createTextNode(m));
    b.onclick = () => { if (S.models.has(m)) S.models.delete(m); else S.models.add(m); b.setAttribute("aria-pressed", String(S.models.has(m))); renderBattery(); }; chips.append(b);
  }
  document.getElementById("f-reset").onclick = () => {
    S.kind = "infra"; S.wave = "lean-2026-10"; S.block = "all"; S.skind = "all"; S.time = null; S.models = new Set(MODELS);
    document.querySelectorAll("#f-kind button").forEach((x, i) => { x.setAttribute("aria-checked", String(i === 0)); x.setAttribute("tabindex", i === 0 ? "0" : "-1"); }); document.querySelectorAll("#f-models button").forEach(x => x.setAttribute("aria-pressed", "true"));
    document.getElementById("f-wave").value = S.wave; document.getElementById("f-block").value = "all"; document.getElementById("f-skind").value = "all"; renderBattery();
  };
})();
function isDefault() { return S.kind === DEFAULTS.kind && S.wave === DEFAULTS.wave && S.block === "all" && S.skind === "all" && !S.time && S.models.size === MODELS.length; }

function renderBattery() {
  const K = KINDS[S.kind];
  document.getElementById("tl-title").textContent = `${K.ev} per 10-minute bin, by model`;
  document.getElementById("hist-title").textContent = `${K.ev} per battery cell`;
  document.getElementById("f-reset").disabled = isDefault();
  fillWindows();
  const rows = baseRows();
  const parts = [S.kind !== "infra" ? KINDS[S.kind].label : null, S.wave !== "all" ? S.wave : "both waves", S.block !== "all" ? S.block : null, S.skind !== "all" ? S.skind : null, S.models.size < MODELS.length ? [...S.models].join(", ") : null, S.time ? `${utc(new Date(S.time[0] * 1000))}–${utc(new Date(S.time[1] * 1000))} UTC` : null].filter(Boolean);
  const liveText = `Showing ${plural(rows.length, "completed row", "completed rows")} of battery cells (${parts.join(", ")}). ${excluded()}`;
  const live = document.getElementById("live"); if (live.textContent !== liveText) live.textContent = liveText;
  drawTimeline(K); drawDots(K); drawHeat(K); drawA6(K); drawHist(K); drawProv(); drawTable(K); focusableRegions();
}

function drawTimeline(K) {
  const rows = baseRows(false), W = width("v-timeline"), left = 108, right = 14;
  const ext = d3.extent(rows.flatMap(r => r.t0 == null ? [] : [r.t0, r.t1]));
  const vb = d3.select("#v-brush").html(""), vt = d3.select("#v-timeline").html("");
  if (!rows.length || ext[0] == null) { vt.append("div").attr("class", "empty").text("No battery cells match these filters. Reset filters to see them all."); return; }
  const x = d3.scaleUtc().domain([new Date(Math.floor(ext[0] / BIN) * BIN * 1000), new Date((Math.ceil(ext[1] / BIN) + 1) * BIN * 1000)]).range([left, W - right]);
  const binOf = r => Math.floor(mid(r) / BIN) * BIN;
  const vol = d3.rollup(rows, g => d3.sum(g, K.n), binOf), H0 = 54;
  const y0 = d3.scaleLinear().domain([0, d3.max(vol.values()) || 1]).range([H0 - 16, 4]);
  const s0 = vb.append("svg").attr("viewBox", `0 0 ${W} ${H0}`).attr("width", W).attr("height", H0).attr("aria-label", "Call volume over time; drag to choose a time window, or use the Time window filter.").attr("role", "img");
  s0.append("text").attr("class", "lab-mono").attr("x", 0).attr("y", 22).text("volume, all");
  s0.append("text").attr("class", "lab-mono").attr("x", 0).attr("y", 35).text("drag to brush");
  const bins = [...vol.entries()].sort((a, b) => a[0] - b[0]);
  s0.append("path").datum(bins).attr("fill", css("--vol")).attr("d", d3.area().x(d => x(new Date(d[0] * 1000))).y0(H0 - 16).y1(d => y0(d[1])).curve(d3.curveStepAfter));
  s0.append("g").attr("transform", `translate(0,${H0 - 16})`).call(d3.axisBottom(x).ticks(nticks(W - left, 130)).tickSizeOuter(0));
  const br = d3.brushX().extent([[left, 2], [W - right, H0 - 16]]).on("end", ({ selection, sourceEvent }) => {
    if (!sourceEvent) return;
    S.time = selection ? selection.map(v => x.invert(v).getTime() / 1000) : null; renderBattery();
  });
  const bg = s0.append("g").attr("class", "brush").call(br);
  bg.selectAll(".overlay, .selection, .handle").attr("aria-hidden", "true");
  if (S.time) bg.call(br.move, S.time.map(t => x(new Date(t * 1000))));
  const models = MODELS.filter(m => S.models.has(m) && rows.some(r => r.model === m)), fh = 58, gap = 10, H = models.length * (fh + gap) + 24;
  const svg = vt.append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H);
  const totals = models.map(m => { const rs = rows.filter(r => r.model === m); return `${m} ${fmtPct(d3.sum(rs, K.k) / d3.sum(rs, K.n))}`; });
  summarize(svg, `${K.ev} per 10-minute bin, one row per model: ${totals.join("; ")}.`);
  models.forEach((m, i) => {
    const rs = rows.filter(r => r.model === m), g = svg.append("g").attr("transform", `translate(0,${i * (fh + gap)})`);
    const kb = d3.rollup(rs, gg => ({ k: d3.sum(gg, K.k), n: d3.sum(gg, K.n), cells: gg.length }), binOf);
    const arr = [...kb.entries()].map(([t, v]) => ({ t, ...v })).sort((a, b) => a.t - b.t);
    const ymax = d3.max(arr, d => d.k) || 0, nmax = d3.max(arr, d => d.n) || 1;
    const y = d3.scaleLinear().domain([0, Math.max(1, ymax)]).range([fh, 6]), yv = d3.scaleLinear().domain([0, nmax]).range([fh, 6]);
    g.append("path").datum(arr).attr("fill", css("--vol")).attr("opacity", .45).attr("d", d3.area().x(d => x(new Date(d.t * 1000))).y0(fh).y1(d => yv(d.n)).curve(d3.curveStepAfter));
    g.append("line").attr("x1", left).attr("x2", W - right).attr("y1", fh).attr("y2", fh).attr("stroke", css("--axis"));
    const bw = Math.max(1.2, x(new Date(BIN * 1000)) - x(new Date(0)) - 1);
    g.selectAll("rect.b").data(arr.filter(d => d.k > 0)).join("rect").attr("class", "b").attr("x", d => x(new Date(d.t * 1000))).attr("width", bw)
      .attr("y", d => y(d.k)).attr("height", d => Math.max(1.5, fh - y(d.k))).attr("rx", Math.min(2, bw / 2)).attr("fill", mcol(m))
      .call(hover, d => [["b", fmtInt(Math.round(d.k)) + " " + K.ev], ["", `${m}, ${utc(new Date(d.t * 1000))} UTC`], ["m", `${fmtPct(d.k / d.n)} of ${fmtInt(d.n)} · ${plural(d.cells, "cell", "cells")}`]]);
    if (S.time) g.append("rect").attr("x", x(new Date(S.time[0] * 1000))).attr("width", Math.max(0, x(new Date(S.time[1] * 1000)) - x(new Date(S.time[0] * 1000)))).attr("y", 0).attr("height", fh).attr("fill", css("--accent-wash")).attr("pointer-events", "none");
    g.append("text").attr("class", "facet-title").attr("x", 0).attr("y", 16).text(m);
    g.append("text").attr("class", "lab-mono").attr("x", 0).attr("y", 31).text(fmtPct(d3.sum(rs, K.k) / d3.sum(rs, K.n)));
    g.append("text").attr("class", "lab-mono").attr("x", 0).attr("y", 44).text("max " + fmtInt(Math.round(ymax)) + "/bin");
  });
  svg.append("g").attr("transform", `translate(0,${H - 22})`).call(d3.axisBottom(x).ticks(nticks(W - left, 130)).tickSizeOuter(0));
  svg.append("text").attr("class", "lab-mono").attr("x", 0).attr("y", H - 6).text("time, UTC");
  const lg = document.getElementById("lg-tl"); lg.replaceChildren();
  const a = el("span"); const ai = el("i"); ai.style.background = css("--vol"); a.append(ai, document.createTextNode("call volume, each row on its own scale"));
  lg.append(a); MODELS.filter(m => models.includes(m)).forEach(m => { const s = el("span"); const i = el("i"); i.style.background = mcol(m); s.append(i, document.createTextNode(m)); lg.append(s); });
}

function groupKN(rows, K, key) {
  return [...d3.rollup(rows, g => ({ k: d3.sum(g, K.k), n: d3.sum(g, K.n), cells: g.length }), r => String(r[key])).entries()].map(([g, v]) => ({ g, ...v, p: v.n ? v.k / v.n : 0, ci: wilson(v.k, v.n) }));
}
function drawDots(K) {
  document.getElementById("gb-name").textContent = DIMS[S.gb].toLowerCase();
  document.getElementById("a1-measure").textContent = K.rateLabel;
  const sens = D.provenance.failure_estimate_sensitivity;
  document.getElementById("dots-unit").textContent = `Unit: ${K.unit} · Wilson 95% · log scale · each chart has its own scale.${S.kind === "infra" ? ` The interval leaves out estimation error: with the shortest-call unit instead of the fitted reservation, qwen-2.5-7b's estimate is ${fmtInt(sens["qwen-2.5-7b"].smallest_unit)} rather than ${fmtInt(sens["qwen-2.5-7b"].fitted)}.` : ""} ${excluded()}`;
  const data = groupKN(baseRows(), K, S.gb);
  if (S.gb === "seed") data.sort((a, b) => +a.g - +b.g); else data.sort((a, b) => b.p - a.p || b.n - a.n);
  rateChart("v-dots", data.map(d => ({ owner: "jlcatonjr", label: d.g.length > 22 ? d.g.slice(0, 21) + "…" : d.g, sub: S.gb === "model" ? domProv(d.g) + (Object.keys(provOf[d.g] || {}).length > 1 ? " +" + (Object.keys(provOf[d.g]).length - 1) : "") : null, k: d.k, n: d.n, tip: `${DIMS[S.gb]}: ${d.g} · ${plural(d.cells, "cell", "cells")}` })),
    { left: S.gb === "model" ? 300 : 160, refs: S.kind === "infra" ? [{ v: 0.05, label: "Experiment 1's 5% rule" }] : null, ev: K.ev.replace("estimated ", ""), summary: `${K.ev} rate by ${DIMS[S.gb].toLowerCase()}, ${data.length} groups.` });
}

function drawHeat(K) {
  document.getElementById("gb2-name").textContent = DIMS[S.gb2].toLowerCase();
  document.getElementById("heat-measure").textContent = K.rateLabel;
  document.getElementById("heat-unit").textContent = `Unit: ${K.unit}. Each model's row is coloured on its own scale, from 0 to that row's highest rate; the printed values compare across rows. ${excluded()}`;
  const rows = baseRows();
  const models = MODELS.filter(m => rows.some(r => r.model === m));
  let cols = [...new Set(rows.map(r => String(r[S.gb2])))]; cols.sort((a, b) => S.gb2 === "seed" ? a - b : d3.ascending(a, b));
  const cells = d3.rollup(rows, g => ({ k: d3.sum(g, K.k), n: d3.sum(g, K.n) }), r => r.model, r => String(r[S.gb2]));
  heatChart("v-heat", models, cols, (m, c) => cells.get(m)?.get(c), { left: 130, legend: "lg-heat", colName: DIMS[S.gb2], summary: `${K.ev} rate, models by ${DIMS[S.gb2].toLowerCase()}; each row on its own scale, values printed.`, empty: "No battery cells match these filters. Reset filters to see them all." });
}

function drawHist(K) {
  const rows = baseRows(), box = d3.select("#v-hist").html("");
  const buckets = [[0, 0, "0"], [1, 1, "1"], [2, 2, "2"], [3, 5, "3–5"], [6, 20, "6–20"], [21, 100, "21–100"], [101, 1e9, "101+"]];
  const models = MODELS.filter(m => rows.some(r => r.model === m));
  let exp = 0, obs = 0;
  for (const m of models) { const rs = rows.filter(r => r.model === m); const p = d3.sum(rs, K.k) / (d3.sum(rs, K.n) || 1); for (const r of rs) { exp += 1 - Math.pow(1 - p, K.n(r)); obs += K.k(r) > 0 ? 1 : 0; } }
  document.getElementById("hist-sub").textContent = rows.length ? `How many events each battery cell had, by model: ${fmtInt(obs)} of ${plural(rows.length, "cell", "cells")} had at least one.` : "";
  const lg = document.getElementById("lg-hist"); lg.replaceChildren();
  if (!rows.length) { box.append("div").attr("class", "empty").text("No battery cells match these filters. Reset filters to see them all."); return; }
  models.forEach(m => { const s = el("span"); const i = el("i"); i.style.background = mcol(m); s.append(i, document.createTextNode(m)); lg.append(s); });
  const data = [];
  for (const m of models) for (const [a, b, lab] of buckets) data.push({ m, lab, c: rows.filter(r => r.model === m && K.k(r) >= a && K.k(r) <= b).length });
  const W = width("v-hist"), H = 210, left = 46, top = 8, bottom = 34;
  const x0 = d3.scaleBand().domain(buckets.map(b => b[2])).range([left, W - 8]).paddingInner(.18), x1 = d3.scaleBand().domain(models).range([0, x0.bandwidth()]).padding(.08);
  const y = d3.scaleSymlog().constant(1).domain([0, d3.max(data, d => d.c) || 1]).range([H - bottom, top]);
  const svg = box.append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H);
  summarize(svg, `Battery cells by number of ${K.ev}, grouped by model; ${fmtInt(obs)} of ${fmtInt(rows.length)} cells had at least one.`);
  svg.append("g").attr("transform", `translate(${left},0)`).call(d3.axisLeft(y).tickValues([0, 1, 10, 100, 1000].filter(v => v <= y.domain()[1])).tickFormat(d3.format("~s")).tickSize(-(W - left - 8))).call(g => g.select(".domain").remove());
  svg.append("g").attr("transform", `translate(0,${H - bottom})`).call(d3.axisBottom(x0).tickSizeOuter(0));
  svg.append("text").attr("class", "lab-mono").attr("x", W - 8).attr("y", H - 2).attr("text-anchor", "end").text(K.ev + " per cell (symlog y)");
  svg.selectAll("rect.h").data(data.filter(d => d.c > 0)).join("rect").attr("x", d => x0(d.lab) + x1(d.m)).attr("width", x1.bandwidth()).attr("y", d => y(d.c)).attr("height", d => y(0) - y(d.c)).attr("rx", 2).attr("fill", d => mcol(d.m))
    .call(hover, d => [["b", plural(d.c, "cell", "cells")], ["", `${d.m}: ${d.lab} ${K.ev}`]]);
}

function drawProv() {
  const rs = D.receipts.filter(r => r.model !== "jev-1.13" && S.models.has(r.model) && (S.block === "all" || r.block === S.block) && (!S.time || (r.t != null && r.t >= S.time[0] && r.t < S.time[1])) && (S.wave === "all" || r.wave === S.wave));
  const data = [...d3.rollup(rs, g => ({ k: d3.sum(g, r => r.length), n: d3.sum(g, r => r.n) }), r => r.model, r => r.provider)].flatMap(([m, mp]) => [...mp].map(([p, v]) => ({ owner: "jlcatonjr", grp: m, label: p, k: v.k, n: v.n })));
  data.sort((a, b) => d3.ascending(MODELS.indexOf(a.grp), MODELS.indexOf(b.grp)) || b.n - a.n);
  rateChart("v-prov", data, { group: r => r.grp, left: 200, ev: "truncated replies", summary: `Share of calls truncated at the token limit, by model and served provider, ${data.length} rows.`, empty: "No receipts match these filters. Reset filters to see them all." });
}

function drawTable(K) {
  const rows = baseRows();
  const cols = [["model", "Model", 0], ["k", K.short, 1], ["rate", "Share", 1], ["substrate", "Substrate", 0], ["block", "Block", 0], ["seed", "Seed", 1], ["prov", "Main provider", 0], ["calls", "Calls", 1], ["when", "Start (UTC)", 0], ["run_ix", "Completion #", 1]];
  const data = rows.map(r => ({ ...r, k: Math.round(K.k(r)), rate: K.k(r) / (K.n(r) || 1), when: r.t0 }));
  const { key, dir } = S.sort; data.sort((a, b) => dir * d3.ascending(a[key], b[key]));
  const t = document.getElementById("t-cells"); t.replaceChildren();
  t.append(el("caption", { class: "sr" }, `Battery cells in the current filter, sorted by ${cols.find(c => c[0] === key)[1]} ${dir < 0 ? "descending" : "ascending"}`));
  const thead = el("thead"), tr = el("tr");
  for (const [k, lab, num] of cols) {
    const th = el("th", Object.assign(num ? { class: "n" } : {}, { scope: "col", "aria-sort": S.sort.key === k ? (dir < 0 ? "descending" : "ascending") : "none" }));
    const b = el("button", { type: "button" }, lab + (S.sort.key === k ? (dir < 0 ? " ↓" : " ↑") : ""));
    b.onclick = () => { S.sort = { key: k, dir: S.sort.key === k ? -S.sort.dir : -1 }; drawTable(K); document.querySelector(`#t-cells th:nth-child(${cols.findIndex(c => c[0] === k) + 1}) button`).focus(); };
    th.append(b); tr.append(th);
  }
  thead.append(tr); t.append(thead);
  const tb = el("tbody");
  if (!data.length) { const r = el("tr"); r.append(el("td", { colspan: String(cols.length), class: "empty" }, "No battery cells match these filters. Reset filters to see them all.")); tb.append(r); }
  for (const r of data.slice(0, 200)) {
    const row = el("tr");
    for (const [k, , num] of cols) {
      let v = r[k]; if (k === "rate") v = fmtPct(v); else if (k === "when") v = v ? utc(new Date(v * 1000)) : "–"; else if (num && typeof v === "number") v = fmtInt(v);
      row.append(el("td", num ? { class: "n" } : {}, v == null ? "–" : String(v)));
    }
    tb.append(row);
  }
  t.append(tb);
  const inter = interrupted.filter(r => S.wave === "all" || r.wave === S.wave);
  document.getElementById("tbl-count").textContent = `${plural(data.length, "completed row", "completed rows")}${data.length > 200 ? ", first 200 shown" : ""} · ${plural(inter.length, "interrupted row", "interrupted rows")} in this wave, left out of the rates and rerun to completion (${[...d3.rollup(inter, g => g.length, r => r.err)].map(([k, v]) => `${v} ${ERRWORDS[k] || k}`).join(", ")}) · ${fmtInt(D.provenance.cells_with_completed_row)} of ${fmtInt(D.provenance.cells_planned)} planned cells completed · completion # above 1 marks a repeat completion with identical results`;
}

(function cofailure() {
  const T = D.tests.battery_cofailure, models = MODELS.filter(m => T.some(t => t.A === m || t.B === m));
  const cw = 92, ch = 40, left = 120, top = 40, W = left + cw * models.length + 10, H = top + ch * models.length + 8;
  const svg = d3.select("#v-cof").html("").append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H);
  summarize(svg, `Co-failure ratios between ${models.length} models: rows are the model failing, columns the model measured.`);
  const div = d3.scaleDiverging(t => d3.interpolateRgbBasis([css("--div-lo"), css("--div-mid"), css("--div-hi")])(t)).domain([-1.5, 0, 1.5]);
  svg.append("text").attr("class", "lab-mono").attr("x", left).attr("y", 12).text("Columns: model B, whose rate is measured");
  svg.append("text").attr("class", "lab-mono").attr("x", 0).attr("y", top - 6).text("Rows: model A");
  models.forEach((m, j) => svg.append("text").attr("class", "lab-strong").attr("x", left + j * cw + cw / 2).attr("y", top - 8).attr("text-anchor", "middle").style("font-size", "10.5px").text(m));
  models.forEach((A, i) => {
    svg.append("text").attr("class", "lab-strong").attr("x", 0).attr("y", top + i * ch + ch / 2 + 4).text(A);
    models.forEach((B, j) => {
      const t = T.find(t => t.A === A && t.B === B), x0 = left + j * cw, y0 = top + i * ch;
      if (!t) { svg.append("rect").attr("x", x0 + 1).attr("y", y0 + 1).attr("width", cw - 2).attr("height", ch - 2).attr("fill", css("--bg")).attr("stroke", css("--axis")).attr("stroke-dasharray", "2 2"); return; }
      const lr = t.ratio ? Math.log10(t.ratio) : (t.rate_inside === 0 ? -1.5 : 0), fill = div(lr);
      const r = svg.append("rect").attr("x", x0 + 1).attr("y", y0 + 1).attr("width", cw - 2).attr("height", ch - 2).attr("rx", 2).attr("fill", fill);
      svg.append("text").attr("x", x0 + cw / 2).attr("y", y0 + ch / 2 + 4).attr("text-anchor", "middle").attr("pointer-events", "none")
        .style("fill", inkOn(fill)).style("font", "500 12px " + css("--f-mono")).text(t.ratio == null ? "–" : t.ratio >= 10 ? t.ratio.toFixed(0) + "×" : t.ratio.toFixed(2) + "×");
      r.datum(t).call(hover, d => [["b", d.ratio == null ? "no failures" : d.ratio.toFixed(2) + "×"], ["", `${d.B} while ${d.A} failing: ${d.inside[0]} of ${fmtInt(d.inside[1])}`], ["", `elsewhere: ${d.outside[0]} of ${fmtInt(d.outside[1])}`], ["m", `${plural(d.bins, "failing bin", "failing bins")} of ${d.A} · p ${fmtP(d.p)} · Holm ${fmtP(d.p_holm)} (descriptive)`]]);
    });
  });
  const lg = document.getElementById("lg-cof");
  [["--div-lo", "B fails less while A fails"], ["--div-mid", "no change (1×)"], ["--div-hi", "B fails more while A fails"]].forEach(([c, t]) => { const s = el("span"); const i = el("i"); i.style.background = css(c); i.style.outline = "1px solid " + css("--axis"); s.append(i, document.createTextNode(t)); lg.append(s); });
  lg.append(el("span", {}, "Counts are small outside qwen's row and column; see k of n on each cell."));
})();

(function probe() {
  const P = D.probe, labels = [...new Set(P.map(r => r.label))];
  const plain = (l, r) => { const m = /^P(\d)-([a-z]+)-c(\d)(-paced(\d+)s)?/.exec(l); if (!m) return l; const prov = { parasail: "Parasail", deepinfra: "DeepInfra", nebius: "Nebius" }[m[2]] || m[2]; return `Phase ${m[1]} · ${prov} · ${m[3] === "1" ? "one call at a time" : m[3] + " at a time"}${m[5] ? `, paced every ${m[5]} s` : ""}`; };
  function draw() {
    const W = width("v-probe"), narrow = W < 520, rowH = narrow ? 76 : 62, left = 6, right = 6, H = labels.length * rowH + 4;
    const svg = d3.select("#v-probe").html("").append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H);
    summarize(svg, `Probe calls over time in ${labels.length} phases: ${labels.map(l => { const rs = P.filter(r => r.label === l); return `${plain(l)}: ${rs.filter(r => !r.ok).length} of ${rs.length} failed`; }).join("; ")}.`);
    labels.forEach((l, i) => {
      const rs = P.filter(r => r.label === l), g = svg.append("g").attr("transform", `translate(0,${i * rowH})`);
      const x = d3.scaleLinear().domain(d3.extent(rs, r => r.t)).range([left, W - right]);
      const k = rs.filter(r => !r.ok).length, ci = wilson(k, rs.length);
      g.append("text").attr("class", "lab-strong").attr("x", 0).attr("y", 12).text(plain(l));
      g.append("line").attr("x1", left).attr("x2", W - right).attr("y1", 30).attr("y2", 30).attr("stroke", css("--grid"));
      g.selectAll("rect").data(rs).join("rect").attr("x", r => x(r.t) - 1.5).attr("width", 3).attr("y", r => r.ok ? 24 : 17).attr("height", r => r.ok ? 12 : 26).attr("rx", 1.5)
        .attr("fill", r => r.ok ? css("--ok") : css("--bad")).call(hover, r => [["b", r.ok ? "answered" : "failed, HTTP " + (r.status ?? "?")], ["", `${plain(l)}, call ${r.i}, ${utc(new Date(r.t * 1000))} UTC`], ["m", `${fmtInt(r.lat_ms)} ms${r.err ? " · " + r.err : ""}`]]);
      const l1 = k ? `${k} of ${rs.length} failed (${fmtPct(k / rs.length)}, ${narrow ? "" : "Wilson "}95% ${fmtPct(ci[0])}–${fmtPct(ci[1])})` : `no failures in ${rs.length} calls`, l2 = `${utc(new Date(rs[0].t * 1000))}–${d3.utcFormat("%H:%M")(new Date(rs[rs.length - 1].t * 1000))} UTC`;
      if (narrow) { g.append("text").attr("class", "lab-mono").attr("x", 0).attr("y", 54).text(l1); g.append("text").attr("class", "lab-mono").attr("x", 0).attr("y", 68).text(l2); }
      else g.append("text").attr("class", "lab-mono").attr("x", 0).attr("y", 54).text(l1 + " · " + l2);
    });
  }
  draw(); window.addEventListener("resize", debounce(draw, 150));
})();

(function v1() {
  const V = D.battery_v1;
  const by = [...d3.rollup(V, g => ({ k: d3.sum(g, r => r.err), n: d3.sum(g, r => r.calls), errs: g.reduce((a, r) => { for (const [e, c] of Object.entries(r.errs)) a[e] = (a[e] || 0) + c; return a; }, {}) }), r => r.model)].map(([m, v]) => ({ owner: "jlcatonjr", label: m, k: v.k, n: v.n, tip: Object.entries(v.errs).map(([e, c]) => `${c} × ${e}`).join(", ") })).sort((a, b) => (b.k / b.n) - (a.k / a.n) || b.n - a.n);
  const draw = () => {
    rateChart("v-v1err", by, { left: 190, refs: [{ v: 0.05, label: "Experiment 1's 5% rule" }], ev: "failed attempts", summary: `Infrastructure failures in the September battery runs by model.` });
    const ok = V.map(r => ({ ...r, n: r.measured }));
    const models = [...new Set(ok.map(r => r.model))].sort(), seams = [...new Set(ok.map(r => r.seam))].sort();
    const cells = d3.rollup(ok, g => ({ k: d3.sum(g, r => r.unusable), n: d3.sum(g, r => r.n) }), r => r.model, r => r.seam);
    heatChart("v-v1heat", models, seams, (m, s) => cells.get(m)?.get(s), { left: 190, legend: "lg-v1", colName: "seam", summary: "Unusable replies in the September battery runs, models by seam; each row on its own scale." });
  };
  draw(); window.addEventListener("resize", debounce(draw, 150));
})();

// ---------- Part B: pilots and screens ----------
// Part A 6, 7, 8 (same components as Part B)
function drawA6(K) {
  const rows = baseRows(), out = [];
  for (const m of MODELS.filter(m => rows.some(r => r.model === m))) {
    const rs = rows.filter(r => r.model === m); const p = d3.sum(rs, K.k) / (d3.sum(rs, K.n) || 1);
    out.push({ label: m, obs: rs.filter(r => K.k(r) > 0).length, exp: d3.sum(rs, r => 1 - Math.pow(1 - p, K.n(r))), tip: `${plural(rs.length, "cell", "cells")} · rate ${fmtPct(p)}` });
  }
  obsExpChart("v-a6", out, { obsLabel: "cells hit, observed", expLabel: "cells hit, expected if independent", summary: `Battery cells with at least one ${K.ev.replace(/s$/, "")}, observed against expected if independent, per model.` });
}
(function a7a8() {
  const draw = () => {
    const us = done.filter(r => !(r.model === "jev-1.13" && r.seam === "zi"));
    const blocks = [...new Set(us.map(r => r.block))].sort(), models = MODELS.filter(m => us.some(r => r.model === m));
    const cells = d3.rollup(us, g => ({ k: d3.sum(g, r => r.unusable), n: d3.sum(g, r => r.calls) }), r => r.model, r => r.block);
    heatChart("v-a7", models, blocks, (m, b) => cells.get(m)?.get(b), { left: 130, legend: "lg-a7", colName: "block", summary: "Unusable-reply rate in the battery, models by prompt block; each row on its own scale, values printed." });
    document.getElementById("a7-unit").textContent = "Unit: answered calls. Each model's row is coloured on its own scale, from 0 to that row's highest rate; the printed values compare across rows. jev-1.13 on the battery's zi block is left out: its draws are not zi options.";
    const q = (a, f) => d3.quantile(a.slice().sort(d3.ascending), f);
    const rows = [...d3.group(D.probe, r => r.endpoint)].map(([e, g]) => { const f = g.filter(r => !r.ok).map(r => r.lat_ms), o = g.filter(r => r.ok).map(r => r.lat_ms);
      return { label: `gemma-3-27b-it · ${({ "parasail/fp8": "Parasail fp8", "deepinfra/fp8": "DeepInfra fp8", "nebius/fp8": "Nebius fp8" })[e] || e}`, sub: `${plural(g.length, "attempt", "attempts")}, endpoint probe`, fail: f.length ? { med: q(f, .5), q1: q(f, .25), q3: q(f, .75), n: f.length } : null, ok: { med: q(o, .5), q1: q(o, .25), q3: q(o, .75), n: o.length } }; });
    latencyChart("v-a8", rows, { summary: "Latency of failed and answered calls in Jim's endpoint probe, by endpoint." });
  };
  draw(); window.addEventListener("resize", debounce(draw, 150));
})();
// Part B panels: the same numbered questions and components as Part A.
const PM = D.pilot.models;
const SCR = D.screens;
const scrAtt = s => s.settled ?? ((s.answered || 0) + (s.failures || 0));
const scrLabel = s => { const m = /2026100(\d)_(v\d)/.exec(s.screen || s); return m ? `screen ${m[2]} (${m[1]} Oct)` : String(s); };
const epLabel = e => (e || "").replace(" (per README v15)", "");
const COND = { core: "temperature 1", t0: "temperature 0" };
(function partB() {
  const draw = () => {
    // 1 rate by model and endpoint
    rateChart("v-b1", PM.map(m => ({ owner: "Kevin", label: m.model, sub: m.endpoint, k: m.failures, n: m.settled, tip: `${m.runs_published} of ${m.runs_planned} runs · ${plural(m.halts ?? 0, "halt", "halts")}` })).sort((a, b) => (b.k / b.n) - (a.k / a.n) || b.n - a.n),
      { left: 300, ev: "failed attempts", refs: [{ v: 0.05, label: "Experiment 1's 5% rule" }], summary: `Infrastructure-failure share of each pilot, against the 5% rule.` });
    const v5 = d3.rollups(SCR.filter(s => s.screen.endsWith("v5")), g => ({ k: d3.sum(g, s => s.failures || 0), n: d3.sum(g, scrAtt), ep: g[0].endpoint }), s => s.model);
    rateChart("v-b1s", v5.map(([m, v]) => ({ owner: "Kevin", label: m, sub: v.ep, k: v.k, n: v.n })).sort((a, b) => (b.k / b.n) - (a.k / a.n) || b.n - a.n),
      { left: 300, ev: "failed attempts", refs: [{ v: 0.05, label: "Experiment 1's 5% rule" }], summary: `Infrastructure-failure share in the v5 screens by model.` });
    // 4 same model, different endpoint
    const b4 = [];
    for (const model of ["gemma-3-27b-it", "llama-3.3-70b-instruct"]) {
      for (const [scr, g] of d3.groups(SCR.filter(s => s.model === model), s => s.screen)) b4.push({ owner: "Kevin", grp: model, label: scrLabel(g[0]), sub: epLabel(g[0].endpoint), k: d3.sum(g, s => s.failures || 0), n: d3.sum(g, scrAtt) });
      const pm = PM.find(m => m.model === model); if (pm) b4.push({ owner: "Kevin", grp: model, label: "pilot, 9–10 Oct", sub: pm.endpoint, k: pm.failures, n: pm.settled });
    }
    rateChart("v-b4", b4, { group: r => r.grp, left: 300, ev: "failed attempts", refs: [{ v: 0.05, label: "Experiment 1's 5% rule" }], summary: "Infrastructure-failure share of gemma-3-27b and llama-3.3-70b at each screen and in the pilot, as their endpoint changed." });
    // 5 coincide (coarse)
    rateChart("v-b5", PM.map(m => ({ owner: "Kevin", label: m.model, sub: `${m.endpoint} · ${utcIso(m.segments[0].started_utc)}–${utcIso(m.finished_utc)}`, k: m.failures, n: m.settled })).sort((a, b) => (b.k / b.n) - (a.k / a.n)),
      { left: 330, ev: "failed attempts", refs: [{ v: 0.05, label: "Experiment 1's 5% rule" }], summary: "Whole-pilot failure share of the five pilots that ran at the same time on one key." });
    // 6 clustering: halts observed vs expected; segments by parallelism
    obsExpChart("v-b6", D.tests.pilot_halts.filter(t => t.observed > 0 || t.expected >= 0.1).map(t => ({ label: t.model, obs: t.observed, exp: t.expected, tip: `${t.ratio ? t.ratio + "× expected · " : ""}${fmtPct(t.share_in_halts)} of failed attempts sat inside a halt · per segment: ${t.segments.map(s => `${s.workers} in parallel ${s.observed} vs ${s.expected}`).join("; ")}` })),
      { obsLabel: "halts observed", expLabel: "halts expected if attempts failed independently", summary: "Halts observed against halts expected if attempts failed independently, per pilot." });
    const segs = [];
    for (const m of PM.filter(m => m.segments.length > 1)) m.segments.forEach(s => segs.push({ owner: "Kevin", grp: m.model, label: `${s.workers} in parallel`, sub: `from ${utcIso(s.started_utc)} UTC`, k: s.failures, n: s.settled, indent: false, tip: s.note || "" }));
    rateChart("v-b6b", segs, { group: r => r.grp, left: 300, ev: "failed attempts", refs: [{ v: 0.05, label: "Experiment 1's 5% rule" }], summary: "Failure share by runs in parallel for the two failing pilots." });
    // 8 latency (medians only)
    latencyChart("v-b8", PM.filter(m => m.lat_ok_ms).map(m => ({ label: m.model, sub: m.endpoint, fail: m.lat_fail_ms ? { med: m.lat_fail_ms } : null, ok: { med: m.lat_ok_ms } })), { summary: "Median latency of failed and answered attempts in the two pilots that record it." });
    b2(); b7(); b3();
  };
  // 2 and 7: heat maps with a column selector, same form as Part A's
  const COLS = { screen: ["screen", s => scrLabel(s)], condition: ["screen condition", s => COND[s.condition] || s.condition] };
  for (const [sel, nameId] of [["f-b2", "b2-name"], ["f-b7", "b7-name"]]) { const e = document.getElementById(sel); for (const [k, [lab]] of Object.entries(COLS)) e.append(el("option", { value: k }, lab[0].toUpperCase() + lab.slice(1))); e.onchange = () => { document.getElementById(nameId).textContent = COLS[e.value][0]; sel === "f-b2" ? b2() : b7(); }; }
  function heatFrom(id, measure, colKey, lg, unitId, unitText) {
    const [cname, cf] = COLS[colKey];
    const rowsOrder = [...new Set(SCR.map(s => s.model))];
    const colsOrder = [...new Set(SCR.map(cf))];
    const cells = d3.rollup(SCR, g => measure === "infra" ? { k: d3.sum(g, s => s.failures || 0), n: d3.sum(g, scrAtt) } : { k: d3.sum(g, s => s.unusable || 0), n: d3.sum(g, s => s.answered || 0) }, s => s.model, cf);
    heatChart(id, rowsOrder, colsOrder, (r, c) => cells.get(r)?.get(c), { left: 200, legend: lg, colName: cname, summary: `${measure === "infra" ? "Infrastructure-failure" : "Unusable-reply"} rate, models by ${cname}; each row on its own scale, values printed.` });
    document.getElementById(unitId).textContent = unitText;
  }
  function b2() { heatFrom("v-b2", "infra", document.getElementById("f-b2").value || "screen", "lg-b2", "b2-unit", "Unit: settled attempts (screens v3: answered + failures). Each model's row is coloured on its own scale, from 0 to that row's highest rate; the printed values compare across rows. With condition columns, all three screens are pooled across their different endpoints; the default shows one column per screen."); }
  function b7() { heatFrom("v-b7", "unusable", document.getElementById("f-b7").value || "screen", "lg-b7", "b7-unit", "Unit: answered calls. Each model's row is coloured on its own scale, from 0 to that row's highest rate; the printed values compare across rows."); }
  // 3 timeline of pilot segments (Gantt)
  function b3() {
    const rows = []; for (const m of PM) m.segments.forEach((s, i) => rows.push({ m, s, i, start: new Date(s.started_utc), stop: new Date((s.stopped_utc && new Date(s.stopped_utc) > new Date(s.started_utc)) ? s.stopped_utc : (i === m.segments.length - 1 ? m.finished_utc : m.segments[i + 1].started_utc)) }));
    const W = Math.max(560, width("v-b3")), left = 200, right = 16, rowH = 26, H = rows.length * rowH + 40;
    const probeT = d3.extent(D.probe, r => r.t * 1000);
    const x = d3.scaleUtc().domain([d3.min(rows, r => r.start), d3.max(rows, r => r.stop)]).range([left, W - right]);
    const svg = d3.select("#v-b3").html("").append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H);
    summarize(svg, `Pilot segments over time for ${PM.length} models, ${rows.length} segments, with failure shares.`);
    svg.append("g").attr("transform", `translate(0,${H - 22})`).call(d3.axisBottom(x).ticks(nticks(W - left, 120)).tickSize(-(H - 26))).call(g => g.select(".domain").remove());
    svg.append("text").attr("class", "lab-mono").attr("x", 0).attr("y", H - 6).text("time, UTC");
    svg.append("rect").attr("x", x(new Date(probeT[0]))).attr("width", Math.max(2, x(new Date(probeT[1])) - x(new Date(probeT[0])))).attr("y", 0).attr("height", H - 22).attr("fill", css("--accent-wash")).attr("stroke", css("--accent"));
    svg.append("text").attr("class", "lab-mono").attr("x", x(new Date(probeT[1])) + 4).attr("y", 10).style("fill", css("--accent")).text("Jim's probe (Part A)");
    const g = svg.selectAll("g.r").data(rows).join("g").attr("transform", (d, i) => `translate(0,${i * rowH + 16})`);
    g.append("text").attr("class", "lab-strong").attr("x", d => d.i ? 14 : 0).attr("y", 12).style("font-weight", d => d.i ? 400 : null).text(d => d.i ? `${d.s.workers} in parallel` : `${d.m.model} (${d.s.workers} in parallel)`);
    g.append("rect").attr("x", d => x(d.start)).attr("y", 3).attr("height", 12).attr("rx", 2).attr("width", d => Math.max(2, x(d.stop) - x(d.start))).attr("fill", d => d.s.failures ? css("--ink") : css("--ok"))
      .call(hover, d => [["b", `${fmtPct(d.s.failures / d.s.settled)} failed (${fmtInt(d.s.failures)} of ${fmtInt(d.s.settled)})`], ["", `${d.m.model}, ${d.s.workers} in parallel`], ["m", `${utc(d.start)}–${utc(d.stop)} UTC${d.s.note ? " · " + d.s.note : ""}`]]);
    g.append("text").attr("class", "lab-mono").each(function (d) {
      const inside = x(d.stop) + 64 > W, fill = d.s.failures ? css("--ink") : css("--ok");
      d3.select(this).attr("x", inside ? x(d.stop) - 4 : x(d.stop) + 4).attr("text-anchor", inside ? "end" : "start").attr("y", 13).style("fill", inside ? inkOn(fill) : null).text(fmtPct(d.s.failures / d.s.settled));
    });
  }
  draw(); window.addEventListener("resize", debounce(draw, 150));
})();

// Part B 9: pilot segments table
(function segTable() {
  const t = document.getElementById("t-segments");
  const cols = [["model", "Model", 0], ["endpoint", "Endpoint", 0], ["workers", "Runs in parallel", 1], ["start", "Start (UTC)", 0], ["stop", "Stop (UTC)", 0], ["settled", "Settled", 1], ["failures", "Failed attempts", 1], ["share", "Share", 1], ["halts", "Halts", 1]];
  const data = []; for (const m of PM) m.segments.forEach((s, i) => data.push({ model: m.model, endpoint: m.endpoint, workers: s.workers, start: s.started_utc, stop: s.stopped_utc || (i === m.segments.length - 1 ? m.finished_utc : null), settled: s.settled, failures: s.failures, share: s.failures / s.settled, halts: s.halts ?? (m.segments.length === 1 ? m.halts : null) }));
  const st = { key: "share", dir: -1 };
  function draw() {
    t.replaceChildren(); t.append(el("caption", { class: "sr" }, `Pilot segments, ${data.length} rows, sorted by ${cols.find(c => c[0] === st.key)[1]}`));
    const thead = el("thead"), tr = el("tr");
    for (const [k, lab, num] of cols) { const th = el("th", Object.assign(num ? { class: "n" } : {}, { scope: "col", "aria-sort": st.key === k ? (st.dir < 0 ? "descending" : "ascending") : "none" })); const b = el("button", { type: "button" }, lab + (st.key === k ? (st.dir < 0 ? " ↓" : " ↑") : "")); b.onclick = () => { st.dir = st.key === k ? -st.dir : -1; st.key = k; draw(); t.querySelector(`th:nth-child(${cols.findIndex(c => c[0] === k) + 1}) button`).focus(); }; th.append(b); tr.append(th); }
    thead.append(tr); t.append(thead);
    const tb = el("tbody");
    data.slice().sort((a, b) => st.dir * d3.ascending(a[st.key], b[st.key])).forEach(r => { const row = el("tr"); cols.forEach(([k, , num]) => { let v = r[k]; if (k === "start" || k === "stop") v = v ? utcIso(v) : "–"; else if (k === "share") v = fmtPct(v); else if (num && typeof v === "number") v = fmtInt(v); row.append(el("td", num ? { class: "n" } : {}, v == null ? "–" : String(v))); }); tb.append(row); });
    t.append(tb);
    document.getElementById("seg-count").textContent = `${plural(data.length, "segment", "segments")} from ${plural(PM.length, "pilot", "pilots")}; sortable by any column.`;
  }
  draw();
})();

(function screens() {
  const t = document.getElementById("t-screens");
  t.append(el("caption", { class: "sr" }, "Experiment 1 screens by screen, model and condition, with each model's note once"));
  const cols = [["screen", "Screen", 0], ["model", "Model", 0], ["endpoint", "Endpoint", 0], ["condition", "Condition", 0], ["status", "Status", 0], ["answered", "Answered", 1], ["unusable", "Unusable", 1], ["failures", "Infra. failures", 1], ["settled", "Settled", 1], ["share", "Infra. share", 1]];
  const thead = el("thead"), tr = el("tr"); cols.forEach(([, l, n]) => tr.append(el("th", Object.assign(n ? { class: "n" } : {}, { scope: "col" }), l))); thead.append(tr); t.append(thead);
  const tb = el("tbody");
  const byModel = d3.group(D.screen_notes, n => n.model);
  const noteText = m => { const ns = byModel.get(m); if (!ns) return null; return [...d3.group(ns, n => n.note)].map(([txt, g]) => `${g.map(n => scrLabel(n.screen)).join(", ")}: ${txt.replace(/out_of_range_(\w+)/g, (m, w) => "out of range (" + w.replace(/_/g, " ") + ")")}${g[0].converted ? " (times converted from EDT)" : ""}`).join(" · "); };
  const models = [...new Set(D.screens.map(s => s.model).concat(D.screen_notes.map(n => n.model)))];
  for (const m of models) {
    for (const s of D.screens.filter(s => s.model === m)) {
      const row = el("tr"); const st = s.settled ?? (s.answered != null && s.failures != null ? s.answered + s.failures : null);
      for (const [k, , nn] of cols) {
        let v = k === "share" ? (st ? (s.settled == null ? "≈ " : "") + fmtPct((s.failures || 0) / st) : "–") : k === "settled" ? (st == null ? null : (s.settled == null ? "≈ " : "") + fmtInt(st)) : s[k];
        if (k === "screen") v = scrLabel(s); if (k === "condition") v = COND[v] || v; if (k === "endpoint") v = epLabel(v) || null;
        row.append(el("td", nn ? { class: "n" } : {}, v == null ? "–" : String(v)));
      }
      tb.append(row);
    }
    const nt = noteText(m);
    if (nt) { const r = el("tr", { class: "note-row" }); r.append(el("td", { colspan: String(cols.length) }, `Note on ${m}, by screen: ${nt}`)); tb.append(r); }
  }
  t.append(tb);
})();

// ---------- tests ----------
(function tests() {
  const FAM = { battery_infra: ["Battery: infrastructure", "jlcatonjr"], battery_time_stratified: ["Battery: within the same 10-minute bin", "jlcatonjr"], battery_cofailure: ["Battery: co-failure", "jlcatonjr"], battery_unusable: ["Battery: unusable replies", "jlcatonjr"], battery_truncation_provider: ["Battery: truncated replies by provider", "jlcatonjr"], battery_v1: ["September runs", "jlcatonjr"], probe: ["Endpoint probe", "jlcatonjr"], pilot: ["Experiment 1 pilots", "Kevin"], pilot_halts: ["Experiment 1 pilots: halt clustering", "Kevin"], screens: ["Experiment 1 screens", "Kevin"] };
  const sel = document.getElementById("f-fam"); sel.append(el("option", { value: "all" }, "All families"));
  for (const [k, [v, o]] of Object.entries(FAM)) sel.append(el("option", { value: k }, `${v} (${OWN[o].label})`));
  const t = document.getElementById("t-tests");
  function draw() {
    t.replaceChildren(); t.append(el("caption", { class: "sr" }, "Every statistical test, descriptive"));
    const cols = ["Owner", "Family", "Test", "χ²", "df", "χ²/df", "p", "Holm p", "V", "k / n"];
    const thead = el("thead"), tr = el("tr"); cols.forEach((c, i) => tr.append(el("th", Object.assign(i > 2 ? { class: "n" } : {}, { scope: "col" }), c))); thead.append(tr); t.append(thead);
    const tb = el("tbody");
    for (const [fam, [lab, o]] of Object.entries(FAM)) {
      if (sel.value !== "all" && sel.value !== fam) continue;
      for (const x of D.tests[fam] || []) {
        const r = el("tr"); const td0 = el("td"); td0.append(badge(o)); r.append(td0);
        [lab, x.name, x.df === 0 ? "–" : x.chi2 != null ? d3.format(",.1f")(x.chi2) : "–", x.df ?? "–", x.df ? (x.chi2 / x.df).toFixed(2) : "–", x.df === 0 ? "not testable" : x.p == null ? "descriptive" : fmtP(x.p), x.df === 0 || x.p == null ? "–" : fmtP(x.p_holm), x.V != null ? x.V.toFixed(4) : "–", x.k != null ? fmtInt(x.k) + " / " + fmtInt(x.n) : x.inside ? `${x.inside[0]}/${fmtInt(x.inside[1])} vs ${x.outside[0]}/${fmtInt(x.outside[1])}` : x.observed != null ? `obs ${fmtInt(x.observed)} vs exp ${x.expected}` : "–"]
          .forEach((v, i) => r.append(el("td", i > 1 ? { class: "n" } : {}, String(v))));
        tb.append(r);
      }
    }
    if (!tb.children.length) { const r = el("tr"); r.append(el("td", { colspan: String(cols.length), class: "empty" }, "No tests in this family.")); tb.append(r); }
    t.append(tb);
  }
  sel.onchange = draw; draw();
})();
// ---------- tabs: Part A (jlcatonjr) / Part B (Kevin, selfreferencing) ----------
const TABS = { a: { tab: "tab-a", panel: "sec-part-a", name: "Part A · Jim (jlcatonjr)" }, b: { tab: "tab-b", panel: "sec-part-b", name: "Part B · Kevin (selfreferencing)" } };
let activeTab = "a";
const tabbar = document.getElementById("tabbar");
// ids for the first panel of each numbered question: a-q1 … a-q9, b-q1 … b-q9 (deep links and cross-links)
for (const [k, v] of Object.entries(TABS)) for (const p of document.querySelectorAll(`#${v.panel} .panel`)) {
  const qn = p.querySelector(".qn"); if (!qn) continue; const id = `${k}-q${qn.textContent.trim()}`; if (!document.getElementById(id)) p.id = id;
}
function qLink(part, q, text) { const a = el("a", { href: `#${part}-q${q}`, class: "qlink" }, text || `Open question ${q} in Part ${part.toUpperCase()}`); return a; }
function stickyOffset() {
  let off = tabbar.getBoundingClientRect().height;
  const f = document.querySelector("#sec-part-a .filters");
  if (activeTab === "a" && f && getComputedStyle(f).position === "sticky") off += f.getBoundingClientRect().height;
  return off;
}
function setTabbarVar() {
  document.documentElement.style.setProperty("--tabbar-h", tabbar.getBoundingClientRect().height + "px");
  const f = document.querySelector("#sec-part-a .filters"), sticky = f && activeTab === "a" && getComputedStyle(f).position === "sticky";
  document.documentElement.style.setProperty("--filters-h", sticky ? f.getBoundingClientRect().height + "px" : "0px");
}
function questionAtTop() {
  const top = stickyOffset() + 8;
  const panels = [...document.querySelectorAll(`#${TABS[activeTab].panel} .panel`)].filter(p => p.querySelector(".qn"));
  // the panel the reader is looking at: the first whose lower part is still on screen below the sticky bars
  const visibleH = window.innerHeight - top, need = Math.min(160, visibleH / 3);
  const first = panels[0] && panels[0].getBoundingClientRect();
  if (first && first.top > window.innerHeight) return null;   // the reader is above the parts
  const cur = panels.find(p => p.getBoundingClientRect().bottom > top + need);
  return cur ? cur.querySelector(".qn").textContent.trim() : null;
}
function scrollToPanel(el) { const y = el.getBoundingClientRect().top + window.scrollY - stickyOffset() - 10; window.scrollTo({ top: Math.max(0, y), behavior: "instant" }); }
function selectTab(k, opts = {}) {
  if (!TABS[k]) return;
  const partsTop = document.getElementById("parts").getBoundingClientRect().top;
  const q = opts.sync === false || k === activeTab ? null : questionAtTop();
  for (const [kk, v] of Object.entries(TABS)) {
    const on = kk === k, tb = document.getElementById(v.tab);
    tb.setAttribute("aria-selected", String(on)); tb.setAttribute("tabindex", on ? "0" : "-1");
    document.getElementById(v.panel).hidden = on ? false : "until-found";
  }
  const changed = k !== activeTab; activeTab = k; hideTip(); setTabbarVar();
  if (opts.updateUrl !== false) history.replaceState(null, "", "#part-" + k);
  if (opts.focus) document.getElementById(TABS[k].tab).focus();
  if (changed) window.dispatchEvent(new Event("resize"));   // charts drawn while hidden redraw at their real width
  setTimeout(() => {
    let target = null;
    if (q) target = [...document.querySelectorAll(`#${TABS[k].panel} .panel`)].find(p => (p.querySelector(".qn") || {}).textContent === q);
    if (opts.scrollTo) target = opts.scrollTo;
    if (target) scrollToPanel(target);
    else if (changed && partsTop < 0) scrollToPanel(document.getElementById(TABS[k].panel));
    if (changed) {
      const h3 = target && target.querySelector && target.querySelector("h3");
      const title = h3 ? [...h3.childNodes].filter(n => !(n.classList && (n.classList.contains("badge") || n.classList.contains("qn") || n.classList.contains("follows") || n.classList.contains("fixed")))).map(n => n.textContent).join("").trim() : "";
      document.getElementById("tabstatus").textContent = `Showing ${TABS[k].name.replace(" · ", ", ")}, ${q ? `at question ${q}${title ? ": " + title : ""}` : "from the top"}.`;
    }
  }, changed ? 220 : 0);
}
for (const [k, v] of Object.entries(TABS)) {
  const b = document.getElementById(v.tab);
  b.addEventListener("click", () => selectTab(k));
  b.addEventListener("keydown", e => {
    const keys = Object.keys(TABS), i = keys.indexOf(k);
    const j = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: keys.length - 1 }[e.key];
    if (j == null) return; e.preventDefault();
    selectTab(keys[(j + keys.length) % keys.length], { focus: true });
  });
}
function openTarget(id) {
  const target = document.getElementById(id); if (!target) return false;
  if (id === "part-a" || id === "part-b" || id === "parts") { selectTab(id === "part-b" ? "b" : "a", { sync: false, updateUrl: false, scrollTo: document.getElementById(id === "part-b" ? "sec-part-b" : "sec-part-a") }); return true; }
  const sec = target.closest("#sec-part-a, #sec-part-b"); if (!sec) return false;
  selectTab(sec.id === "sec-part-a" ? "a" : "b", { sync: false, updateUrl: false, scrollTo: target.closest(".panel") || target });
  return true;
}
function fromHash() { const id = decodeURIComponent(location.hash.slice(1)); if (id) openTarget(id); }
window.addEventListener("hashchange", fromHash);
// in-page links into a part work even when the address already holds that hash (no hashchange on a repeat click)
document.addEventListener("click", e => {
  const a = e.target.closest && e.target.closest('a[href^="#"]'); if (!a) return;
  const id = decodeURIComponent(a.getAttribute("href").slice(1));
  if (openTarget(id)) { e.preventDefault(); history.replaceState(null, "", "#" + id); }
});
// in-page search (Ctrl+F) reaches the hidden part: hidden="until-found" fires beforematch
for (const [k, v] of Object.entries(TABS)) document.getElementById(v.panel).addEventListener("beforematch", () => selectTab(k, { sync: false }));
if ("ResizeObserver" in window) new ResizeObserver(() => setTabbarVar()).observe(tabbar);
// WCAG 2.4.11: a focused element inside the parts must not sit under the sticky tab bar or filters. Browsers do not scroll
// an on-screen element that a sticky bar covers, so do it here (elements taller than the view are left alone).
document.addEventListener("focusin", e => {
  const t = e.target; if (!t.closest || !t.closest("#parts") || t.closest("#tabbar, .filters")) return;
  const r = t.getBoundingClientRect(); if (!r.height || r.height > window.innerHeight * .8) return;
  const cover = stickyOffset() + (document.getElementById("tabbar").getBoundingClientRect().top > 2 ? 0 : 0);
  const barBottom = document.getElementById("tabbar").getBoundingClientRect().top + cover;
  if (r.top < barBottom + 4) window.scrollBy({ top: r.top - barBottom - 12, behavior: "instant" });
});
window.addEventListener("resize", debounce(setTabbarVar, 100));
setTabbarVar();
for (const [sec, own] of [["#sec-part-a", "jlcatonjr"], ["#sec-part-b", "Kevin"]]) document.querySelectorAll(`${sec} .panel h3`).forEach(h3 => { const b = badge(own); b.style.marginRight = "6px"; h3.prepend(b); });
renderBattery();
window.addEventListener("resize", debounce(renderBattery, 150));
fromHash();
