// report.js: renders the external reports (reports/*.md, reports/panels.json) into the page.
// Safety (@security, 2026-10-11): a small Markdown subset is turned into DOM nodes with textContent only, never
// innerHTML; links are allowed only to in-page "#" anchors or https: URLs; {{metric}} placeholders resolve only
// against the fixed list from metrics.js, and an unknown key or format renders a visible error (and logs one, which
// the Playwright harness treats as a failure). Verdict cards carry asserts; a failed assert shows a stale banner.
// Imports format.js only (never charts.js or analysis.js).
import { fmtInt, fmtPct, fmtP } from "./format.js";

const FORMATS = {
  int: v => fmtInt(Math.round(v)), pct: v => fmtPct(v), p: v => fmtP(v), ms: v => `${fmtInt(Math.round(v))} ms`,
  x2: v => `${(+v).toFixed(2)}×`, fix1: v => (+v).toFixed(1), fix2: v => (+v).toFixed(2), raw: v => String(v),
};
const OWNER = { a: ["a", "jlcatonjr's runs"], b: ["b", "Kevin's ZI simulations"] };

export function parseReport(text) {
  const meta = {}; let body = text;
  const fm = /^---\n([\s\S]*?)\n---\n/.exec(text);
  if (fm) { body = text.slice(fm[0].length); for (const line of fm[1].split("\n")) { const i = line.indexOf(":"); if (i > 0) meta[line.slice(0, i).trim()] = line.slice(i + 1).trim(); } }
  const blocks = new Map(), re = /^::: ([\w-]+)\n([\s\S]*?)\n:::$/gm; let m;
  while ((m = re.exec(body))) blocks.set(m[1], m[2].trim());
  return { meta, blocks };
}

function errorSpan(msg) {
  console.error("report: " + msg);
  const s = document.createElement("span"); s.className = "report-error"; s.textContent = `[${msg}]`; return s;
}
function value(M, key, fmt) {
  if (!(key in M)) return errorSpan(`unknown metric: ${key}`);
  const v = M[key];
  if (v === null || v === undefined || (typeof v === "number" && !Number.isFinite(v))) return document.createTextNode("–");
  const f = FORMATS[fmt || "raw"]; if (!f) return errorSpan(`unknown format: ${fmt}`);
  return document.createTextNode(f(v));
}
// inline: {{key|fmt}}, **bold**, *italic*, `code`, [text](#anchor or https://…)
const TOKEN_SRC = /\{\{\s*([\w]+)(?:\|(\w+))?\s*\}\}|\*\*(.+?)\*\*|\*(.+?)\*|`([^`]+)`|\[([^\]]+)\]\(([^)\s]+)\)/.source;
export function inline(text, M) {
  const frag = document.createDocumentFragment(); let last = 0, m;
  const TOKEN = new RegExp(TOKEN_SRC, "g");   // one regex per call: nested calls (bold, italic) must not share lastIndex
  while ((m = TOKEN.exec(text))) {
    if (m.index > last) frag.append(document.createTextNode(text.slice(last, m.index)));
    if (m[1]) frag.append(value(M, m[1], m[2]));
    else if (m[3] != null) { const b = document.createElement("b"); b.append(inline(m[3], M)); frag.append(b); }
    else if (m[4] != null) { const i = document.createElement("i"); i.append(inline(m[4], M)); frag.append(i); }
    else if (m[5] != null) { const c = document.createElement("span"); c.className = "code"; c.textContent = m[5]; frag.append(c); }
    else if (m[6] != null) {
      const href = m[7];
      if (/^#[\w-]+$/.test(href) || /^https:\/\/[^\s"'<>]+$/.test(href)) { const a = document.createElement("a"); a.href = href; a.className = href.startsWith("#") ? "qlink" : ""; a.textContent = m[6]; frag.append(a); }
      else frag.append(document.createTextNode(m[6]));
    }
    last = TOKEN.lastIndex;
  }
  if (last < text.length) frag.append(document.createTextNode(text.slice(last)));
  return frag;
}
const badge = k => { const s = document.createElement("span"); s.className = "badge " + OWNER[k][0]; s.textContent = OWNER[k][1]; return s; };
// A block: paragraphs (blank-line separated); "### " heading; "- " list items; a paragraph starting "[a] " / "[b] " gets an owner badge.
export function block(md, M, { inlineOnly = false } = {}) {
  const frag = document.createDocumentFragment();
  const paras = md.split(/\n\s*\n/);
  if (inlineOnly && paras.length === 1 && !/^(### |- )/.test(paras[0])) { frag.append(inline(paras[0].replace(/\n/g, " "), M)); return frag; }
  for (const p of paras) {
    const lines = p.split("\n");
    if (lines[0].startsWith("### ")) { const h = document.createElement("h3"); h.append(inline(lines[0].slice(4), M)); frag.append(h); lines.shift(); if (!lines.length) continue; }
    if (lines.every(l => l.startsWith("- "))) { const ul = document.createElement("ul"); for (const l of lines) { const li = document.createElement("li"); li.append(inline(l.slice(2), M)); ul.append(li); } frag.append(ul); continue; }
    const el = document.createElement("p"); let t = lines.join(" ");
    const own = /^\[(a|b)\] /.exec(t); if (own) { el.append(badge(own[1]), document.createTextNode(" ")); t = t.slice(4); }
    el.append(inline(t, M)); frag.append(el);
  }
  return frag;
}
// Fill every element carrying data-report="file#block".
export function fillReports(reports, M, root = document) {
  for (const el of root.querySelectorAll("[data-report]")) {
    const [file, id] = el.getAttribute("data-report").split("#");
    const r = reports[file];
    if (!r || !r.blocks.has(id)) { el.replaceChildren(errorSpan(`missing report block ${file}#${id}`)); continue; }
    const inlineOnly = /^(P|SPAN|DD|DIV)$/.test(el.tagName) && !el.hasAttribute("data-report-block");
    el.replaceChildren(block(r.blocks.get(id), M, { inlineOnly }));
  }
}
function check(a, M) {
  const lhs = M[a.metric], rhs = typeof a.value === "string" ? M[a.value] : a.value;
  if (!(a.metric in M) || (typeof a.value === "string" && !(a.value in M))) return { ok: false, why: `unknown metric in assert: ${a.metric} ${a.op} ${a.value}` };
  const ok = { ">": lhs > rhs, "<": lhs < rhs, ">=": lhs >= rhs, "<=": lhs <= rhs, "==": lhs === rhs }[a.op];
  return { ok: !!ok, why: `${a.metric} ${a.op} ${a.value} is false (now ${lhs} vs ${rhs})` };
}
// Verdict cards from panels.json; part "a" or "b"; each links to its question's panel.
export function renderVerdicts(box, cards, M, part) {
  const sorted = [...cards].sort((x, y) => x.q - y.q);
  for (const c of sorted) {
    const d = document.createElement("article"); d.className = "verdict";
    const h = document.createElement("h4"); h.append(inline(c.h, M));
    const n = document.createElement("div"); n.className = "num"; n.append(inline(c.num, M));
    const sm = document.createElement("small"); sm.append(inline(c.unit, M)); n.append(sm);
    const p = document.createElement("p"); p.append(inline(c.text, M));
    const src = document.createElement("div"); src.className = "src";
    src.append(document.createTextNode(`${OWNER[part][1]} · question ${c.q} · ${c.src} · `));
    const a = document.createElement("a"); a.href = `#${part}-q${c.q}`; a.className = "qlink"; a.textContent = `Open question ${c.q} in Part ${part.toUpperCase()}`; src.append(a);
    const failed = (c.asserts || []).map(x => check(x, M)).filter(r => !r.ok);
    d.append(h, n, p, src);
    if (failed.length) {
      d.classList.add("stale");
      const s = document.createElement("p"); s.className = "stale-note"; s.setAttribute("role", "note");
      s.textContent = "This verdict no longer matches the data: " + failed.map(f => f.why).join("; ") + ". Revise reports/panels.json.";
      d.prepend(s); console.warn("report: stale verdict: " + c.h + " — " + failed.map(f => f.why).join("; "));
    }
    box.append(d);
  }
}
export function renderAnswers(box, answers, M) {
  for (const id of [...answers.blocks.keys()]) { const d = document.createElement("div"); d.append(block(answers.blocks.get(id), M)); box.append(d); }
}
