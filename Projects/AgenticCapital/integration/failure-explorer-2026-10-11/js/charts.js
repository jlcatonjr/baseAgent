// charts.js: formatting, tooltip and keyboard layer, and the chart components shared by Part A and Part B
// (rateChart, heatChart, obsExpChart, latencyChart). Uses the global d3 loaded by the page (pinned, SRI).
// Imports stats.js only; never analysis.js or report.js.
import { wilson } from "./stats.js";
import { fmtPct, fmtInt, fmtP, signed, utc, utcHM, utcIso, plural, daySpan } from "./format.js";
const d3 = globalThis.d3;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const OWN = { jlcatonjr: { cls: "a", label: "jlcatonjr's runs" }, Kevin: { cls: "b", label: "Kevin's ZI simulations" } };
function el(tag, attrs = {}, text) { const e = document.createElement(tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); if (text != null) e.textContent = text; return e; }
function badge(owner) { const o = OWN[owner]; return el("span", { class: "badge " + o.cls }, o.label); }
function width(id) { const n = document.getElementById(id); return Math.max(280, n.clientWidth || n.parentNode.clientWidth || 600); }
function debounce(f, ms) { let t; return () => { clearTimeout(t); t = setTimeout(f, ms); }; }
function nticks(W, per = 110) { return Math.max(2, Math.min(8, Math.floor(W / per))); }
function inkOn(fill) { const c = d3.rgb(fill); const L = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }; const l = .2126 * L(c.r) + .7152 * L(c.g) + .0722 * L(c.b); return l > .35 ? "#14171a" : "#ffffff"; }

// ---------- tooltip + keyboard (one tab stop per chart; arrow keys move between marks; Esc dismisses) ----------
const tip = document.getElementById("tip");
const TIPS = new WeakMap();
function showTipAt(target, lines, ev) {
  tip.replaceChildren(...lines.map(([cls, t]) => el(cls === "b" ? "b" : "span", cls === "m" ? { class: "m" } : {}, t)));
  tip.hidden = false;
  const r = target.getBoundingClientRect();
  const x = ev && ev.clientX != null ? ev.clientX : r.left + r.width / 2, y = ev && ev.clientY != null ? ev.clientY : r.top + r.height / 2;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, x + 14)) + "px";
  tip.style.top = (y + h + 20 > window.innerHeight ? y - h - 10 : y + 14) + "px";
}
function hideTip() { tip.hidden = true; }
document.addEventListener("keydown", e => { if (e.key === "Escape") hideTip(); });
function hover(sel, fn) {
  sel.classed("mark", true).attr("tabindex", -1).attr("role", "img")
    .each(function (d) { const lines = fn(d); TIPS.set(this, fn); this.setAttribute("aria-label", lines.map(l => l[1]).join(". ")); })
    .on("pointermove", function (ev, d) { showTipAt(this, fn(d), ev); }).on("pointerleave", hideTip)
    .on("focus", function (ev, d) { showTipAt(this, fn(d)); }).on("blur", hideTip)
    .on("keydown", function (ev) {
      const svg = this.ownerSVGElement, marks = [...svg.querySelectorAll(".mark")], i = marks.indexOf(this);
      const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1, Home: -1e9, End: 1e9 }[ev.key];
      if (step == null) return;
      ev.preventDefault();
      const j = Math.max(0, Math.min(marks.length - 1, i + step));
      marks.forEach(m => m.setAttribute("tabindex", "-1")); marks[j].setAttribute("tabindex", "0"); marks[j].focus();
    });
  sel.each(function () { const svg = this.ownerSVGElement; if (svg && !svg.querySelector('.mark[tabindex="0"]')) { const f = svg.querySelector(".mark"); if (f) f.setAttribute("tabindex", "0"); } });
}
function summarize(svg, label) { svg.attr("role", "group").attr("aria-roledescription", "chart").attr("aria-label", label + " Use the arrow keys to move between marks."); }
function focusableRegions() {
  document.querySelectorAll(".tablebox, .scroll").forEach(b => {
    if (b.closest(".tablebox") !== b && b.classList.contains("scroll") && b.parentElement.closest(".tablebox")) return;
    if (!b.hasAttribute("tabindex")) { b.setAttribute("tabindex", "0"); b.setAttribute("role", "region"); const h = b.closest(".panel")?.querySelector("h3,h4"); b.setAttribute("aria-label", (h ? h.textContent : "Scrollable area") + " (scrollable)"); }
  });
}


function seqScale(domainMax, symlog) {
  const interp = t => d3.interpolateRgbBasis([css("--seq0"), css("--seq1"), css("--seq2"), css("--seq3"), css("--seq4"), css("--seq5")])(t);
  return symlog ? d3.scaleSequentialSymlog(interp).domain([0, domainMax]) : d3.scaleSequential(interp).domain([0, domainMax]);
}

// ---------- shared chart components (used identically by Part A and Part B) ----------
// rateChart: one row per group; dot + Wilson 95% interval on a log scale; zero-event rows show their count, no interval
// (Jim, 2026-10-11); circle = jlcatonjr's runs, square = Kevin's ZI simulations; optional reference lines and group headers.
function rateChart(id, rows, o = {}) {
  const box = d3.select("#" + id).html("");
  if (!rows.length) { box.append("div").attr("class", "empty").text(o.empty || "No rows match these filters. Reset filters to see them all."); return; }
  rows.forEach(r => { r.p = r.n ? r.k / r.n : 0; r.ci = wilson(r.k, r.n); });
  const W = Math.max(o.minW || 0, width(id)), narrow = W < 560, rowH = rows.length > 30 ? 14 : (narrow && o.subOnSecondLine !== false ? 30 : 20), gh = 26, right = o.rightW || 66;
  const left = Math.min(o.left || 300, W * (narrow ? .42 : .46));
  const groups = o.group ? d3.groups(rows, o.group) : [[null, rows]];
  const H = d3.sum(groups, ([g, rs]) => rs.length * rowH + (g ? gh : 0)) + 30;
  const pos = rows.filter(r => r.k > 0);
  const lo = Math.max(1e-7, (d3.min(pos, r => r.ci[0] > 0 ? r.ci[0] : r.p) || 1e-4) / 1.6), hi = Math.min(1, (d3.max(pos, r => r.ci[1]) || 1e-2) * 1.25, ...(o.refs || []).map(rf => 1));
  const hiAll = Math.max(hi, ...(o.refs || []).map(rf => rf.v * 1.3));
  const x = d3.scaleLog().domain([lo, Math.min(1, hiAll)]).range([left, W - right]).clamp(true);
  const svg = box.append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H);
  summarize(svg, o.summary || `${rows.length} rows: rate with Wilson 95% interval on a log scale.`);
  let dec = d3.range(Math.ceil(Math.log10(x.domain()[0])), Math.floor(Math.log10(x.domain()[1])) + 1).map(e => Math.pow(10, e));
  const maxT = nticks(W - left - right, 64); while (dec.length > maxT) dec = dec.filter((_, i) => i % 2 === 0);
  if (dec.length < 2) { const cand = x.ticks(6); dec = []; for (const v of cand) if (!dec.length || x(v) - x(dec[dec.length - 1]) >= 46) dec.push(v); }
  svg.append("g").attr("transform", `translate(0,${H - 22})`).call(d3.axisBottom(x).tickValues(dec).tickFormat(d3.format("~%")).tickSize(-(H - 26))).call(g => g.select(".domain").remove());
  for (const rf of o.refs || []) {
    svg.append("line").attr("x1", x(rf.v)).attr("x2", x(rf.v)).attr("y1", 0).attr("y2", H - 22).attr("stroke", css("--ref")).attr("stroke-width", 1.5);
    const lab = narrow ? rf.label.replace("Experiment 1's ", "Exp. 1 ") : rf.label, room = W - x(rf.v) - 8 > lab.length * 6.8;
    svg.append("text").attr("x", room ? x(rf.v) + 4 : x(rf.v) - 4).attr("text-anchor", room ? "start" : "end").attr("y", 10).style("fill", css("--ref")).style("font", "500 11px " + css("--f-mono")).text(lab);
  }
  if (o.rightLabel) svg.append("text").attr("class", "lab-mono").attr("x", W - right + 6).attr("y", 10).text(o.rightLabel);
  let y = o.refs ? 14 : 0;
  for (const [gname, rs] of groups) {
    if (gname) { svg.append("text").attr("class", "group-title").attr("x", 0).attr("y", y + 16).text(gname); svg.append("line").attr("x1", 0).attr("x2", W).attr("y1", y + 21).attr("y2", y + 21).attr("stroke", css("--rule")); y += gh; }
    const g = svg.append("g").selectAll("g.r").data(rs).join("g").attr("transform", (d, i) => `translate(0,${y + i * rowH + 4})`);
    const subX = d => narrow ? (d.indent ? 14 : 0) : (d.indent ? 14 : Math.min(150, left * .42));
    g.append("text").attr("class", "lab-strong").attr("x", d => d.indent ? 14 : 0).attr("y", 9).style("font-weight", d => d.indent ? 400 : null).text(d => d.label);
    g.append("text").attr("class", "lab-mono").attr("x", subX).attr("y", d => narrow && !d.indent && rowH >= 30 ? 23 : 9).text(d => { if (!d.sub) return ""; if (d.indent && d.label) return ""; const room = narrow ? left - 8 : left - subX(d) - 8; const mx = Math.floor(room / 6.3); return d.sub.length > mx ? d.sub.slice(0, mx - 1) + "…" : d.sub; });
    const sq = d => (d.owner || o.owner) === "Kevin";
    const sz = d => d.indent ? 3.5 : 4.5;
    g.filter(d => d.k > 0).append("line").attr("x1", d => x(Math.max(x.domain()[0], d.ci[0]))).attr("x2", d => x(d.ci[1])).attr("y1", 5).attr("y2", 5).attr("stroke", d => d.color || css("--ink-2")).attr("stroke-width", 2).attr("stroke-linecap", "round");
    g.filter(d => d.k > 0).each(function (d) {
      const s = d3.select(this), cx = x(d.p), col = d.color || (d.indent ? css("--ink-2") : css("--ink"));
      (sq(d) ? s.append("rect").attr("x", cx - sz(d)).attr("y", 5 - sz(d)).attr("width", 2 * sz(d)).attr("height", 2 * sz(d)).attr("rx", 1.5) : s.append("circle").attr("cx", cx).attr("cy", 5).attr("r", sz(d)))
        .attr("fill", col).attr("stroke", css("--surface")).attr("stroke-width", 2);
    });
    g.filter(d => d.k === 0).append("text").attr("class", "lab-mono").attr("x", left + 4).attr("y", 9).text(d => `no ${o.ev || "failures"} in ${fmtInt(d.n)}`);
    g.append("text").attr("class", "lab-mono").attr("x", W - right + 6).attr("y", 9).text(d => d.right != null ? d.right : fmtPct(d.p));
    g.append("rect").attr("x", 0).attr("y", -3).attr("width", W).attr("height", rowH).attr("fill", "transparent").call(hover, d => [["b", d.k ? `${fmtPct(d.p)}  (${fmtInt(Math.round(d.k))} of ${fmtInt(d.n)})` : `No ${o.ev || "failures"} in ${fmtInt(d.n)}`], ["", [d.label || d.parent, d.sub].filter(Boolean).join(" · ")], ["m", [d.k ? `Wilson 95% ${fmtPct(d.ci[0])}–${fmtPct(d.ci[1])}` : "", d.tip || ""].filter(Boolean).join(" · ")]]);
    y += rs.length * rowH;
  }
}
// heatChart: rows × columns; each row coloured on its own scale; values printed in cells (Jim's decision 8).
function heatChart(id, rowsOrder, colsOrder, cellFn, o = {}) {
  const box = d3.select("#" + id).html("");
  if (!rowsOrder.length || !colsOrder.length) { box.append("div").attr("class", "empty").text(o.empty || "No rows match these filters. Reset filters to see them all."); return; }
  const fmtCell = p => p === 0 ? "0" : p < 0.0001 ? "<.01%" : p < 0.1 ? (p * 100).toFixed(p < 0.01 ? 2 : 1) + "%" : (p * 100).toFixed(0) + "%";
  const cw = Math.max(44, Math.min(70, (width(id) - (o.left || 150)) / colsOrder.length)), ch = 26, left = o.left || 150;
  const longest = d3.max(colsOrder, c => Math.min(18, String(c).length)) || 4, rot = longest > cw / 6.5;
  const top = rot ? 24 + Math.ceil(longest * 6.2 * Math.sin(Math.PI / 3)) : 26;
  const W = left + cw * colsOrder.length + 10, H = top + ch * rowsOrder.length + 4;
  const svg = box.append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H);
  summarize(svg, o.summary || `Heat map, ${rowsOrder.length} rows by ${colsOrder.length} columns; each row on its own colour scale, values printed.`);
  colsOrder.forEach((c, j) => { const s = String(c), lab = s.length > 18 ? s.slice(0, 17) + "…" : s;
    if (rot) svg.append("text").attr("class", "lab-mono").attr("transform", `translate(${left + j * cw + cw / 2 + 3},${top - 6}) rotate(-60)`).text(lab);
    else svg.append("text").attr("class", "lab-strong").attr("x", left + j * cw + cw / 2).attr("y", top - 10).attr("text-anchor", "middle").text(lab); });
  rowsOrder.forEach((rname, i) => {
    const vals = colsOrder.map(c => cellFn(rname, c));
    const rowMax = d3.max(vals, v => v && v.n ? v.k / v.n : 0) || 0;
    const color = rowMax > 0 ? seqScale(rowMax, false) : () => css("--seq0");
    svg.append("text").attr("class", "lab-strong").attr("x", 0).attr("y", top + i * ch + ch / 2 + 4).text(String(rname).length > 24 ? String(rname).slice(0, 23) + "…" : rname);
    colsOrder.forEach((c, j) => {
      const v = vals[j], x0 = left + j * cw + 1, y0 = top + i * ch + 1;
      if (!v || !v.n) { svg.append("rect").attr("x", x0).attr("y", y0).attr("width", cw - 2).attr("height", ch - 2).attr("rx", 2).attr("fill", css("--bg")).attr("stroke", css("--axis")).attr("stroke-dasharray", "2 2"); return; }
      const p = v.k / v.n, fill = color(p);
      svg.append("rect").attr("x", x0).attr("y", y0).attr("width", cw - 2).attr("height", ch - 2).attr("rx", 2).attr("fill", fill)
        .datum({ rname, c, ...v }).call(hover, d => [["b", fmtPct(d.k / d.n)], ["", `${d.rname}, ${o.colName || ""} ${d.c}`], ["m", `${fmtInt(Math.round(d.k))} of ${fmtInt(d.n)}`]]);
      svg.append("text").attr("x", x0 + (cw - 2) / 2).attr("y", y0 + ch / 2 + 3).attr("text-anchor", "middle").attr("pointer-events", "none").style("fill", inkOn(fill)).style("font", "10px " + css("--f-mono")).text(fmtCell(p));
    });
  });
  if (o.legend) {
    const lg = document.getElementById(o.legend); lg.replaceChildren(); const sc = seqScale(1, false);
    [[0, "0"], [.5, "half the row's highest"], [1, "the row's highest rate"]].forEach(([v, lab]) => { const s = el("span"); const i = el("i"); i.style.background = sc(v); i.style.outline = "1px solid " + css("--axis"); s.append(i, document.createTextNode(lab)); lg.append(s); });
    const s = el("span"); const i = el("i"); i.style.background = css("--bg"); i.style.border = "1px dashed " + css("--axis"); s.append(i, document.createTextNode("no records")); lg.append(s);
  }
}
// obsExpChart: observed vs expected-if-independent counts per model (clustering), same form in both parts.
function obsExpChart(id, rows, o = {}) {
  const box = d3.select("#" + id).html("");
  if (!rows.length) { box.append("div").attr("class", "empty").text("No rows match these filters."); return; }
  const W = width(id), rowH = 34, left = Math.min(170, W * .36), right = 92, H = rows.length * rowH + 30;
  const x = d3.scaleSymlog().constant(1).domain([0, d3.max(rows, r => Math.max(r.obs, r.exp)) * 1.1 || 1]).range([left, W - right]);
  const svg = box.append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H);
  summarize(svg, o.summary || `Observed against expected counts for ${rows.length} models.`);
  const tv = [0, 1, 10, 100, 1000, 10000].filter(v => v <= x.domain()[1]);
  svg.append("g").attr("transform", `translate(0,${H - 22})`).call(d3.axisBottom(x).tickValues(tv).tickFormat(d3.format("~s")).tickSize(-(H - 26))).call(g => g.select(".domain").remove());
  svg.append("text").attr("class", "lab-mono").attr("x", W - 4).attr("y", H + 10).attr("text-anchor", "end").text("symlog scale");
  const g = svg.selectAll("g.r").data(rows).join("g").attr("transform", (d, i) => `translate(0,${i * rowH + 4})`);
  g.append("text").attr("class", "lab-strong").attr("x", 0).attr("y", 12).text(d => d.label);
  g.append("rect").attr("x", left).attr("y", 3).attr("height", 9).attr("rx", 2).attr("width", d => Math.max(1, x(d.obs) - left)).attr("fill", css("--ink"));
  g.append("rect").attr("x", left).attr("y", 15).attr("height", 9).attr("rx", 2).attr("width", d => Math.max(1, x(d.exp) - left)).attr("fill", "none").attr("stroke", css("--ink-2")).attr("stroke-width", 1.5);
  g.append("text").attr("class", "lab-mono").attr("x", W - right + 6).attr("y", 11).text(d => `obs ${fmtInt(d.obs)}`);
  g.append("text").attr("class", "lab-mono").attr("x", W - right + 6).attr("y", 23).text(d => `exp ${d.exp < 10 ? d.exp.toFixed(1) : fmtInt(Math.round(d.exp))}`);
  g.append("rect").attr("width", W).attr("height", rowH).attr("fill", "transparent").call(hover, d => [["b", `observed ${fmtInt(d.obs)}, expected ${d.exp.toFixed(1)}`], ["", d.label], ["m", d.tip || ""]]);
  const lgId = id + "-lg"; let lg = document.getElementById(lgId);
  if (!lg) { lg = el("div", { class: "legend", id: lgId }); document.getElementById(id).after(lg); }
  lg.replaceChildren();
  [["filled", o.obsLabel || "observed"], ["outline", o.expLabel || "expected if independent"]].forEach(([k, t]) => { const s = el("span"); const i = el("i"); if (k === "filled") i.style.background = css("--ink"); else i.style.border = "1.5px solid " + css("--ink-2"); s.append(i, document.createTextNode(t)); lg.append(s); });
}
// latencyChart: failed vs answered per endpoint; median mark, optional interquartile bar.
function latencyChart(id, rows, o = {}) {
  const box = d3.select("#" + id).html("");
  const W = width(id), rowH = 40, left = Math.min(230, W * .4), right = 16, H = rows.length * rowH + 30;
  const vals = rows.flatMap(r => [r.fail, r.ok].filter(Boolean).flatMap(v => [v.q1 ?? v.med, v.q3 ?? v.med]));
  const x = d3.scaleLinear().domain([0, d3.max(vals) * 1.1]).range([left, W - right]).nice();
  const svg = box.append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H);
  summarize(svg, o.summary || `Median latency of failed and answered calls for ${rows.length} endpoints.`);
  svg.append("g").attr("transform", `translate(0,${H - 22})`).call(d3.axisBottom(x).ticks(nticks(W - left, 80)).tickFormat(v => fmtInt(v) + " ms").tickSize(-(H - 26))).call(g => g.select(".domain").remove());
  const g = svg.selectAll("g.r").data(rows).join("g").attr("transform", (d, i) => `translate(0,${i * rowH + 4})`);
  g.append("text").attr("class", "lab-strong").attr("x", 0).attr("y", 12).text(d => d.label);
  g.append("text").attr("class", "lab-mono").attr("x", 0).attr("y", 26).text(d => d.sub || "");
  for (const [key, yy, col, lab] of [["fail", 8, "--bad", "failed"], ["ok", 22, "--ok", "answered"]]) {
    const gg = g.filter(d => d[key]);
    gg.filter(d => d[key].q1 != null).append("line").attr("x1", d => x(d[key].q1)).attr("x2", d => x(d[key].q3)).attr("y1", yy).attr("y2", yy).attr("stroke", css(col)).attr("stroke-width", 3).attr("stroke-linecap", "round").attr("opacity", .6);
    gg.append("circle").attr("cx", d => x(d[key].med)).attr("cy", yy).attr("r", 4.5).attr("fill", css(col)).attr("stroke", css("--surface")).attr("stroke-width", 2)
      .call(hover, d => [["b", `${fmtInt(d[key].med)} ms median, ${lab}`], ["", d.label], ["m", (d[key].q1 != null ? `middle half ${fmtInt(d[key].q1)}–${fmtInt(d[key].q3)} ms · ` : "") + (d[key].n != null ? plural(d[key].n, "call", "calls") : "median only")]]);
  }
  g.filter(d => !d.fail).append("text").attr("class", "lab-mono").attr("x", left + 4).attr("y", 12).text("no failed attempts");
  const lgId = id + "-lg"; let lg = document.getElementById(lgId);
  if (!lg) { lg = el("div", { class: "legend", id: lgId }); document.getElementById(id).after(lg); }
  lg.replaceChildren(); [["--bad", "failed"], ["--ok", "answered"]].forEach(([c, t]) => { const s = el("span"); const i = el("i"); i.style.background = css(c); s.append(i, document.createTextNode(t)); lg.append(s); });
}


export { fmtPct, fmtInt, fmtP, signed, utc, utcHM, utcIso, plural, daySpan };
export { css, OWN, el, badge, width, debounce, nticks, inkOn, showTipAt, hideTip, hover, summarize, focusableRegions, seqScale, rateChart, heatChart, obsExpChart, latencyChart, wilson };
