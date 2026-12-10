// ui.js — small shared helpers for the explorer views (no framework, no network).

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
export const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const fmtInt = (n) => Number(n).toLocaleString("en-US");
export const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

/** A number for display: integers with separators; shares as %; others to 3 significant decimals. */
export function fmt(v, unit = "") {
  if (v === null || v === undefined || (typeof v === "number" && !Number.isFinite(v))) return "—";
  if (typeof v !== "number") return String(v);
  if (unit === "share") return `${(100 * v).toFixed(1)}%`;
  if (Number.isInteger(v)) return fmtInt(v);
  return Math.abs(v) >= 100 ? v.toFixed(1) : v.toFixed(3);
}

/** A capability read's value for display: a cell, a count of items, or a short value. */
export function fmtRead(v) {
  if (Array.isArray(v)) {
    if (v.length === 2 && v.every((x) => typeof x === "number")) return `(${v[0]}, ${v[1]})`;
    return `${fmtInt(v.length)} item${v.length === 1 ? "" : "s"}`;
  }
  if (v === null || v === undefined) return "none";
  if (typeof v === "object") return esc(JSON.stringify(v).slice(0, 80));
  return esc(fmt(v));
}

// ---------------------------------------------------------------------------------------------- tooltip
const tip = () => document.getElementById("tooltip");
export function showTip(html, x, y) {
  const t = tip();
  t.innerHTML = html;
  t.hidden = false;
  const r = t.getBoundingClientRect();
  const px = Math.min(window.innerWidth - r.width - 8, x + 14);
  const py = y + 14 + r.height > window.innerHeight ? y - r.height - 10 : y + 14;
  t.style.left = `${Math.max(8, px)}px`;
  t.style.top = `${Math.max(8, py)}px`;
}
export const hideTip = () => { tip().hidden = true; };

// ---------------------------------------------------------------------------------------------- explanation blocks
/** The four-row strip at the top of a view: Question / What runs / How to read it / Try next. */
export function strip({ question, runs, read, next }) {
  return `<dl class="strip">
    <div><dt>Question</dt><dd>${question}</dd></div>
    <div><dt>What runs</dt><dd>${runs}</dd></div>
    <div><dt>How to read it</dt><dd>${read}</dd></div>
    <div><dt>Try next</dt><dd>${next}</dd></div></dl>`;
}

/** The fixed status line: what runs, whether the realm is hardened, what is a stand-in, what the page computes. */
export function statusLine({ runs, standin = "nothing", computed = "nothing" }) {
  const realm = globalThis.__realm === "SES"
    ? `yes: SES <code>lockdown()</code> ran, so every capability is a frozen object`
    : `no: ${esc(globalThis.__realm ?? "SES did not load")}; capabilities are closures, not frozen`;
  return `<ul class="status-line" aria-label="What this view runs">
    <li><span>Runs</span> ${runs}</li>
    <li><span>Hardened</span> ${realm}</li>
    <li><span>Stand-in</span> ${standin}</li>
    <li><span>Computed by this page</span> ${computed}</li></ul>`;
}

// ---------------------------------------------------------------------------------------------- line chart
/**
 * A single-series line chart drawn into `svg` (one y-axis; no dual axes). Hover, focus and the arrow keys show a
 * value; Esc hides it. `points` = [{ t, v }]; `unit` labels the axis; `timeUnit` names x.
 */
export function lineChart(svg, { points, label, unit, timeUnit, live, yMin = null, yMax = null }) {
  const W = Math.max(260, svg.clientWidth || 420), H = 150, M = { l: 52, r: 54, t: 10, b: 26 };
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const vals = points.map((p) => p.v).filter((v) => v !== null && Number.isFinite(v));
  let lo = yMin ?? Math.min(0, ...vals), hi = yMax ?? Math.max(...vals, lo + 1e-9);
  if (unit === "share") { lo = 0; hi = 1; }
  if (hi === lo) hi = lo + 1;
  const tMax = Math.max(1, points.length ? points[points.length - 1].t : 1);
  const x = (t) => M.l + (t / tMax) * (W - M.l - M.r);
  const y = (v) => M.t + (1 - (v - lo) / (hi - lo)) * (H - M.t - M.b);
  const parts = [];
  for (const k of [0, 0.5, 1]) {
    const v = lo + k * (hi - lo);
    parts.push(`<line class="gridline" x1="${M.l}" x2="${W - M.r}" y1="${y(v)}" y2="${y(v)}"/>`,
      `<g class="axis"><text x="${M.l - 6}" y="${y(v) + 4}" text-anchor="end">${esc(fmt(v, unit))}</text></g>`);
  }
  parts.push(`<g class="axis"><text x="${M.l}" y="${H - 6}">${esc(timeUnit)} 0</text>` +
    `<text x="${W - M.r}" y="${H - 6}" text-anchor="end">${esc(timeUnit)} ${tMax}</text></g>`);
  let d = "", pen = false;
  for (const p of points) {
    if (p.v === null || !Number.isFinite(p.v)) { pen = false; continue; }
    d += `${pen ? "L" : "M"}${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`;
    pen = true;
  }
  parts.push(`<path d="${d}" fill="none" stroke="${cssVar("--text")}" stroke-width="2" stroke-linejoin="round"/>`);
  const last = [...points].reverse().find((p) => p.v !== null && Number.isFinite(p.v));
  if (last) parts.push(`<text class="end-label" x="${x(last.t) + 4}" y="${y(last.v) + 4}">${esc(fmt(last.v, unit))}</text>`);
  const hov = svg._hover;
  if (hov !== undefined && points[hov]) {
    const p = points[hov];
    parts.push(`<line class="crosshair" x1="${x(p.t)}" x2="${x(p.t)}" y1="${M.t}" y2="${H - M.b}"/>`);
    if (p.v !== null && Number.isFinite(p.v)) parts.push(`<circle cx="${x(p.t)}" cy="${y(p.v)}" r="4" fill="${cssVar("--text")}" stroke="${cssVar("--surface")}" stroke-width="2"/>`);
  }
  svg.innerHTML = `<title>${esc(label)}</title>` + parts.join("");
  svg.setAttribute("aria-label", `${label} (${unit}) over ${tMax} ${timeUnit}s: ${last ? fmt(last.v, unit) : "no value yet"} at ${timeUnit} ${last ? last.t : 0}. The table lists every value.`);
  const say = (i, cx, cy) => {
    const p = svg._points[i];
    if (!p) return;
    showTip(`<strong>${esc(timeUnit)} ${p.t}</strong>${esc(fmt(p.v, unit))} ${esc(label)}`, cx, cy);
    if (live) live.textContent = `${timeUnit} ${p.t}: ${label} ${fmt(p.v, unit)}.`;
  };
  svg._points = points;
  svg._meta = { W, tMax, M };
  if (!svg._wired) {
    svg._wired = true;
    svg.addEventListener("mousemove", (e) => {
      const pts = svg._points, meta = svg._meta;
      if (!pts?.length || !meta) return;
      const r = svg.getBoundingClientRect(), sx = ((e.clientX - r.left) / r.width) * meta.W;
      const t = Math.round(((sx - meta.M.l) / (meta.W - meta.M.l - meta.M.r)) * meta.tMax);
      const found = pts.findIndex((p) => p.t >= t);
      const i = Math.max(0, Math.min(pts.length - 1, found === -1 ? pts.length - 1 : found));
      svg._hover = i; svg._redraw(); say(i, e.clientX, e.clientY);
    });
    svg.addEventListener("mouseleave", () => { svg._hover = undefined; svg._redraw(); hideTip(); });
    svg.addEventListener("keydown", (e) => {
      const pts = svg._points; if (!pts?.length) return;
      let i = svg._hover ?? pts.length - 1;
      if (e.key === "ArrowLeft") i = Math.max(0, i - 1);
      else if (e.key === "ArrowRight") i = Math.min(pts.length - 1, i + 1);
      else if (e.key === "Home") i = 0;
      else if (e.key === "End") i = pts.length - 1;
      else if (e.key === "Escape") { svg._hover = undefined; svg._redraw(); hideTip(); return; }
      else return;
      e.preventDefault(); svg._hover = i; svg._redraw();
      const r = svg.getBoundingClientRect(); say(i, r.left + 20, r.top + 20);
    });
    svg.addEventListener("blur", () => { svg._hover = undefined; svg._redraw(); hideTip(); });
  }
}
