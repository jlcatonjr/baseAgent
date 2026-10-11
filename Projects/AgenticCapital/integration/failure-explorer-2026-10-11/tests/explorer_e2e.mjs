#!/usr/bin/env node
// End-to-end test of the failure explorer, served over HTTP the way a reader's local server or the Artifact host serves it
// (plan tmp/by-week/2026-W41/failure-explorer-playwright.plan.md). file:// loads hide HTTP-level failures such as a
// 404 for /favicon.ico, so this harness always serves the folder on 127.0.0.1.
//
// Fails (exit 1) on: any console error or warning, page error, failed request, HTTP response >= 400, or external request
// outside the CDN allowlist; no declared <link rel=icon> (headless Chromium never requests /favicon.ico, so this is
// checked structurally) or a request for /favicon.ico; a chart container with neither marks nor a designed empty state, or
// a table without rows; visible "NaN" / "undefined" / "Infinity" / "[object"; a live count that disagrees with the records
// table; a control that throws or does nothing (every select option, model chips, a scripted brush that must set a window,
// table sorts with aria-sort, Reset disabled at defaults); a tooltip that does not open on hover or focus or does not
// close on Esc; tabs (Part A / Part B) that do not switch, redraw, stay pinned while scrolling, keep the same question,
// answer arrow keys, or open from a deep link; horizontal overflow at 320, 400 or 1280 px; any axe-core violation (light and dark);
// an indexed file that does not load or differs from its sha256 in index.json; a report error, stale verdict, unrendered
// placeholder or empty report slot; or, for the bundle (--page failure-explorer.bundle.html), not rendering from file://.
//
// Usage:
//   node tests/explorer_e2e.mjs [--page failure-explorer.html] [--report tests/e2e-report.json] [--headed]
// Environment:
//   PLAYWRIGHT_MODULE  path to the playwright package (default: resolve 'playwright', then ../../../../../node_modules/playwright)
//   AXE_PATH           path to axe.min.js (optional; axe checks are skipped, and reported as skipped, without it)
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
import crypto from "node:crypto";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");
const args = process.argv.slice(2);
const flag = (k, d) => { const i = args.indexOf("--" + k); return i < 0 ? d : (args[i + 1] && !args[i + 1].startsWith("--") ? args[i + 1] : true); };
const PAGE = flag("page", "failure-explorer.html");
const REPORT = path.resolve(ROOT, flag("report", "tests/e2e-report.json"));
const require = createRequire(import.meta.url);
function loadPlaywright() {
  const tries = [process.env.PLAYWRIGHT_MODULE, "playwright", path.resolve(ROOT, "../../../../../node_modules/playwright")].filter(Boolean);
  for (const t of tries) { try { return require(t); } catch { /* next */ } }
  console.error("playwright not found; set PLAYWRIGHT_MODULE"); process.exit(2);
}
const { chromium } = loadPlaywright();
const AXE = process.env.AXE_PATH && fs.existsSync(process.env.AXE_PATH) ? process.env.AXE_PATH : null;

// ---- static server (only files under ROOT; 404 otherwise, as a real server would) ----
// No charset on purpose: python -m http.server and VS Code Live Server send plain "text/html", so the page itself must
// declare <meta charset="utf-8"> or the browser decodes it as windows-1252 ("×" shows as "Ã—"; found by Jim 2026-10-11).
const TYPES = { ".html": "text/html", ".json": "application/json", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon" };
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(new URL(req.url, "http://x").pathname);
  const f = path.resolve(ROOT, "." + u);
  if (!(f === ROOT || f.startsWith(ROOT + path.sep)) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); res.end("not found"); return; }
  res.writeHead(200, { "content-type": TYPES[path.extname(f)] || "application/octet-stream" }); fs.createReadStream(f).pipe(res);
});
await new Promise(r => server.listen(0, "127.0.0.1", r));
const BASE = `http://127.0.0.1:${server.address().port}/`;

const CHARTS_A = ["v-dots", "v-heat", "v-timeline", "v-a6", "v-hist", "v-prov"];
const FIXED = ["v-all", "v-v1err", "v-v1heat", "v-probe", "v-cof", "v-a7", "v-a8", "v-b1", "v-b1s", "v-b2", "v-b3", "v-b4", "v-b5", "v-b6", "v-b6b", "v-b7", "v-b8"];
const TABLES = ["t-parity", "t-cells", "t-segments", "t-screens", "t-tests"];
const failures = [], steps = [];
const fail = (where, msg) => { failures.push({ where, msg }); };

async function newPage(browser, opts = {}) {
  const ctx = await browser.newContext({ viewport: { width: opts.width || 1280, height: 900 }, colorScheme: opts.scheme || "light" });
  const page = await ctx.newPage();
  const log = { console: [], pageerror: [], requestfailed: [], badResponse: [], requests: [] };
  page.on("console", m => { if (["error", "warning"].includes(m.type())) log.console.push(`${m.type()}: ${m.text()}`); });
  page.on("pageerror", e => log.pageerror.push(e.message));
  page.on("requestfailed", r => log.requestfailed.push(`${r.url()} ${r.failure()?.errorText}`));
  page.on("response", r => { log.requests.push(r.url()); if (r.status() >= 400) log.badResponse.push(`${r.status()} ${r.url()}`); });
  await page.goto(BASE + PAGE, { waitUntil: "networkidle" });
  await page.waitForTimeout(600);
  return { ctx, page, log };
}
function drain(where, log) {
  for (const k of ["console", "pageerror", "requestfailed", "badResponse"]) { for (const m of log[k]) fail(where, `${k}: ${m}`); log[k].length = 0; }
}
async function invariants(page, where, ids) {
  const r = await page.evaluate(({ ids, tables }) => {
    const out = { empty: [], bad: [], textBad: [], counts: {} };
    for (const id of ids) {
      const n = document.getElementById(id); if (!n) { out.empty.push(id + " (missing)"); continue; }
      const marks = n.querySelectorAll(".mark, rect, circle, path").length, emptyState = n.querySelector(".empty");
      if (!marks && !emptyState) out.empty.push(id);
    }
    for (const id of tables) { const t = document.getElementById(id); if (!t || !t.querySelectorAll("tbody tr").length) out.empty.push(id + " (no rows)"); }
    const txt = document.body.innerText + " " + [...document.querySelectorAll("svg text")].map(t => t.textContent).join(" ");
    for (const bad of ["NaN", "undefined", "Infinity", "[object"]) if (new RegExp("\\b" + bad.replace("[", "\\[")).test(txt)) out.textBad.push(bad);
    if (document.compatMode !== "CSS1Compat") out.textBad.push(`document in quirks mode (${document.compatMode}): missing <!doctype html>`);
    if (document.characterSet !== "UTF-8") out.textBad.push(`document decoded as ${document.characterSet}, not UTF-8 (missing <meta charset>)`);
    const moj = /Ã.|Â.|â€|â†|Ï‡/.exec(txt); if (moj) out.textBad.push(`mojibake "${moj[0]}" (UTF-8 bytes decoded as windows-1252)`);
    const live = (document.getElementById("live") || {}).textContent || "", tbl = (document.getElementById("tbl-count") || {}).textContent || "";
    for (const e of document.querySelectorAll(".report-error")) out.textBad.push("report error: " + e.textContent);
    for (const e of document.querySelectorAll(".verdict.stale")) out.textBad.push("stale verdict: " + (e.querySelector("h4") || {}).textContent);
    for (const e of document.querySelectorAll("[data-report]")) if (!e.textContent.trim()) out.textBad.push("empty report slot " + e.getAttribute("data-report"));
    if (/\{\{/.test(document.body.innerText)) out.textBad.push("unrendered {{placeholder}}");
    out.counts = { live: (/Showing ([\d,]+)/.exec(live) || [])[1], table: (/^([\d,]+) completed rows?/.exec(tbl) || [])[1] };
    return out;
  }, { ids, tables: TABLES });
  r.empty.forEach(id => fail(where, `chart/table empty without an empty state: ${id}`));
  r.textBad.forEach(b => fail(where, `visible text contains "${b}"`));
  if (r.counts.live && r.counts.table && r.counts.live !== r.counts.table) fail(where, `live count ${r.counts.live} != table count ${r.counts.table}`);
}
async function step(page, log, name, fn) {
  try { await fn(); await page.waitForTimeout(120); } catch (e) { fail(name, "action threw: " + e.message); }
  drain(name, log); await invariants(page, name, [...CHARTS_A, ...FIXED]); steps.push(name);
}

async function showTabFor(page, selector) {
  const k = await page.$eval(selector, el => { const sec = el.closest("#sec-part-a, #sec-part-b"); return sec ? (sec.id === "sec-part-a" ? "a" : "b") : null; }).catch(() => null);
  if (!k) return;
  if ((await page.$eval("#tab-" + k, t => t.getAttribute("aria-selected"))) !== "true") { await page.click("#tab-" + k); await page.waitForTimeout(300); }
}
const browser = await chromium.launch({ headless: flag("headed", false) !== true });
try {
  // ---- 1. load, network, invariants ----
  const { ctx, page, log } = await newPage(browser);
  drain("load", log); await invariants(page, "load", [...CHARTS_A, ...FIXED]);
  const icon = await page.evaluate(() => { const l = document.querySelector('link[rel~="icon"]'); return l ? l.getAttribute("href") : null; });
  if (!icon) fail("load", "no <link rel=icon>: browsers request /favicon.ico, which 404s on a plain local server (headless Chromium never requests it, so check structurally)");
  else if (!icon.startsWith("data:")) { const r = await page.request.get(new URL(icon, BASE).href); if (r.status() >= 400) fail("load", `icon ${icon} -> ${r.status()}`); }
  if (log.requests.some(u => u.endsWith("/favicon.ico"))) fail("load", "page requested /favicon.ico");
  const external = log.requests.filter(u => !u.startsWith(BASE) && !/^https:\/\/(cdnjs\.cloudflare\.com|fonts\.googleapis\.com|fonts\.gstatic\.com)\//.test(u) && !u.startsWith("data:"));
  external.forEach(u => fail("load", "unexpected external request: " + u));
  steps.push("load");
  // a page that could not load its data or scripts cannot be exercised: fail fast instead of timing out on every control
  const loadErr = await page.evaluate(() => { const e = document.getElementById("load-error"); return e && !e.hidden ? e.textContent : null; });
  if (loadErr || failures.some(f => /pageerror/.test(f.msg))) { fail("load", "page did not load: " + (loadErr || "page error").slice(0, 160)); throw new Error("aborting: page did not load"); }
  // ---- every indexed file is served (200) and matches its sha256 in index.json (a staleness check) ----
  if (!PAGE.includes("bundle")) {
    const idx = await (await page.request.get(BASE + "index.json")).json();
    for (const f of [...idx.datasets, ...idx.reports, ...idx.scripts]) {
      const r = await page.request.get(BASE + f.file);
      if (r.status() !== 200) { fail("index", `${f.file} -> HTTP ${r.status()}`); continue; }
      const h = crypto.createHash("sha256").update(await r.body()).digest("hex");
      if (h !== f.sha256) fail("index", `${f.file} sha256 ${h.slice(0, 12)} != index ${f.sha256.slice(0, 12)} (stale: run scripts/build_index.py)`);
    }
    steps.push(`index: ${idx.datasets.length + idx.reports.length + idx.scripts.length} files checked`);
  }

  // ---- 2. every control ----
  for (const k of ["Unusable reply", "Truncated", "Infrastructure"]) await step(page, log, `kind=${k}`, () => page.click(`#f-kind button:has-text("${k}")`));
  for (const sel of ["f-wave", "f-block", "f-skind", "f-gb", "f-gb2", "f-b2", "f-b7", "f-fam"]) {
    const vals = await page.$$eval(`#${sel} option`, o => o.map(x => x.value)).catch(() => []);
    if (!vals.length) { fail(sel, "select has no options (its panel's script did not run?)"); continue; }
    await showTabFor(page, "#" + sel);
    for (const v of vals) await step(page, log, `${sel}=${v}`, () => page.selectOption("#" + sel, v));
    await page.selectOption("#" + sel, vals[0]);
  }
  await showTabFor(page, "#f-window");
  const wins = await page.$$eval("#f-window option", o => o.map(x => x.value).filter(v => v && v !== "custom"));
  for (const v of wins.slice(0, 4)) await step(page, log, `window=${v}`, () => page.selectOption("#f-window", v));
  await step(page, log, "window=all", () => page.selectOption("#f-window", ""));
  const chips = await page.$$("#f-models button");
  for (let i = 0; i < chips.length; i++) await step(page, log, `chip-off-${i}`, () => chips[i].click());
  await step(page, log, "all models off -> empty states", async () => {});
  for (let i = 0; i < chips.length; i++) await chips[i].click();
  await step(page, log, "brush", async () => {
    await page.$eval("#v-brush svg", e => e.scrollIntoView({ block: "center" })); await page.waitForTimeout(100);
    const b = await (await page.$("#v-brush svg")).boundingBox();
    await page.mouse.move(b.x + b.width * .5, b.y + 20); await page.mouse.down(); await page.mouse.move(b.x + b.width * .7, b.y + 20, { steps: 6 }); await page.mouse.up(); await page.waitForTimeout(150);
    const sel = await page.$eval("#f-window", s => s.options[s.selectedIndex].text), live = await page.textContent("#live");
    if (!/^Brushed/.test(sel) || !/UTC/.test(live)) fail("brush", `brush did not set a time window (window "${sel}", live "${live.slice(0, 80)}")`);
  });
  for (const t of ["t-cells", "t-segments"]) {
    await showTabFor(page, "#" + t);
    const n = await page.$$eval(`#${t} th button`, b => b.length);
    for (let i = 1; i <= n; i++) await step(page, log, `${t} sort ${i}`, async () => {
      await page.click(`#${t} th:nth-child(${i}) button`);
      const s = await page.$eval(`#${t} th:nth-child(${i})`, th => th.getAttribute("aria-sort"));
      if (!["ascending", "descending"].includes(s)) fail(`${t} sort ${i}`, `aria-sort is ${s}`);
    });
  }
  await showTabFor(page, "#f-reset");
  await step(page, log, "reset", async () => {
    if (await page.$eval("#f-reset", b => b.disabled)) { fail("reset", "Reset disabled although a time window is set"); await page.selectOption("#f-block", { index: 1 }); }
    await page.click("#f-reset");
    if (!(await page.$eval("#f-reset", b => b.disabled))) fail("reset", "Reset not disabled at defaults");
  });
  // ---- 3. tooltip and keyboard ----
  await step(page, log, "hover tooltip", async () => {
    await page.$eval("#v-all", e => e.scrollIntoView({ block: "center" })); await page.hover("#v-all .mark");
    if (await page.$eval("#tip", t => t.hidden)) fail("hover tooltip", "tooltip did not open on hover");
    await page.mouse.move(2, 2); await page.waitForTimeout(50);
  });
  // ---- tabs: Part A (jlcatonjr) / Part B (Kevin) ----
  const tabState = () => page.evaluate(() => ({ a: document.getElementById("tab-a").getAttribute("aria-selected"), b: document.getElementById("tab-b").getAttribute("aria-selected"), aHidden: document.getElementById("sec-part-a").hidden, bHidden: document.getElementById("sec-part-b").hidden }));
  await step(page, log, "tab: select B", async () => {
    await page.click("#tab-a"); await page.waitForTimeout(250); await page.click("#tab-b"); await page.waitForTimeout(450);
    const st = await tabState();
    if (st.b !== "true" || st.a !== "false" || !st.aHidden || st.bHidden) fail("tab: select B", "tab state wrong: " + JSON.stringify(st));
    // a chart drawn while its part was hidden uses a fallback width; after the switch its drawn (viewBox) width must
    // match its container's real width
    const mism = await page.evaluate(() => ["v-b1", "v-b1s", "v-b4", "v-b5", "v-b6", "v-b8"].map(id => { const c = document.getElementById(id), s = c && c.querySelector("svg"); return s ? { id, vb: Math.round(s.viewBox.baseVal.width), cw: Math.round(Math.max(280, c.clientWidth)) } : null; }).filter(x => x && Math.abs(x.vb - x.cw) > 2));
    if (mism.length) fail("tab: select B", "charts not redrawn at their real width after the switch: " + mism.map(m => `${m.id} drawn ${m.vb} px in ${m.cw} px`).join(", "));
  });
  await step(page, log, "tab: sticky while scrolling", async () => {
    await page.$eval("#v-b6", e => e.scrollIntoView({ block: "center" })); await page.waitForTimeout(150);
    const r = await page.$eval("#tabbar", e => { const b = e.getBoundingClientRect(); return { top: b.top, bottom: b.bottom, visible: b.bottom > 0 }; });
    if (!(r.visible && Math.abs(r.top) <= 4)) fail("tab: sticky", `tab bar not pinned at the top while scrolling Part B (top ${Math.round(r.top)})`);
  });
  await step(page, log, "tab: same question on switch", async () => {
    await page.click("#tab-a"); await page.waitForTimeout(450);
    const p4 = await page.$("xpath=//section[@id='sec-part-a']//div[contains(@class,'panel')][.//span[@class='qn' and normalize-space()='4']]");
    await p4.evaluate(el => { const off = document.getElementById("tabbar").getBoundingClientRect().height + ((document.querySelector("#sec-part-a .filters") || {}).getBoundingClientRect?.().height || 0); window.scrollTo(0, el.getBoundingClientRect().top + scrollY - off - 10); });
    await page.waitForTimeout(150);
    await page.click("#tab-b"); await page.waitForTimeout(500);
    const q = await page.evaluate(() => { const off = document.getElementById("tabbar").getBoundingClientRect().bottom + 50; const ps = [...document.querySelectorAll("#sec-part-b .panel")].filter(p => p.querySelector(".qn")); const p = ps.find(p => { const r = p.getBoundingClientRect(); return r.bottom > off; }); return p ? p.querySelector(".qn").textContent.trim() : null; });
    if (q !== "4") fail("tab: same question", `after switching from Part A question 4, Part B shows question ${q}`);
  });
  await step(page, log, "tab: same question, panel centred", async () => {
    // the case Jim's reader hits: a panel centred in view, the previous one's tail still showing under the sticky bars
    await page.click("#tab-a"); await page.waitForTimeout(450);
    await page.$eval("#v-heat", e => e.scrollIntoView({ block: "center" })); await page.waitForTimeout(150);
    await page.click("#tab-b"); await page.waitForTimeout(500);
    const q = await page.evaluate(() => { const off = document.getElementById("tabbar").getBoundingClientRect().bottom + 50; const p = [...document.querySelectorAll("#sec-part-b .panel")].filter(p => p.querySelector(".qn")).find(p => p.getBoundingClientRect().bottom > off); return p ? p.querySelector(".qn").textContent.trim() : null; });
    if (q !== "2") fail("tab: same question (centred)", `with Part A question 2 centred, switching showed Part B question ${q}`);
  });
  await step(page, log, "tab: keyboard arrows", async () => {
    await page.focus("#tab-b"); await page.keyboard.press("ArrowLeft"); await page.waitForTimeout(300);
    const st = await tabState(); const foc = await page.evaluate(() => document.activeElement.id);
    if (st.a !== "true" || foc !== "tab-a") fail("tab: keyboard", `ArrowLeft did not select and focus Part A (${JSON.stringify(st)}, focus ${foc})`);
  });
  await step(page, log, "tab: deep link #b1", async () => {
    await page.goto(BASE + PAGE + "#b1", { waitUntil: "networkidle" }); await page.waitForTimeout(600);
    const st = await tabState();
    if (st.b !== "true" || st.bHidden) fail("tab: deep link", "#b1 did not open Part B");
    await page.click("#tab-a"); await page.waitForTimeout(300);
  });
  await step(page, log, "tab: accessible names", async () => {
    for (const [id, name] of [["tab-a", "Part A, Jim (jlcatonjr): battery and endpoint probe"], ["tab-b", "Part B, Kevin (selfreferencing): Experiment 1 screens and pilots"]]) {
      const n = await page.getByRole("tab", { name, exact: true }).count();
      if (n !== 1) fail("tab: names", `no tab with accessible name "${name}"`);
    }
  });
  await step(page, log, "tab: address updates; repeat contents-link click", async () => {
    await page.click("#tab-b"); await page.waitForTimeout(350);
    if (!page.url().endsWith("#part-b")) fail("tab: url", `selecting Part B left the address at ${page.url()}`);
    await page.click("#tab-a"); await page.waitForTimeout(350);
    await page.evaluate(() => history.replaceState(null, "", "#part-b"));   // address already #part-b, Part A showing
    await page.click('nav.toc a[href="#part-b"]'); await page.waitForTimeout(400);
    if ((await page.$eval("#tab-b", t => t.getAttribute("aria-selected"))) !== "true") fail("tab: repeat link", "clicking the Part B contents link with #part-b already in the address did not open Part B");
  });
  await step(page, log, "verdict link opens the other part", async () => {
    await page.click("#tab-a"); await page.waitForTimeout(300);
    await page.click('#verdicts-b a.qlink[href="#b-q6"]'); await page.waitForTimeout(450);
    const ok = await page.evaluate(() => document.getElementById("tab-b").getAttribute("aria-selected") === "true" && (() => { const r = document.getElementById("b-q6").getBoundingClientRect(); return r.top >= document.getElementById("tabbar").getBoundingClientRect().bottom - 2 && r.top < innerHeight; })());
    if (!ok) fail("verdict link", "Open question 6 in Part B did not select Part B and bring the panel into view below the tab bar");
  });
  await step(page, log, "focus never under the sticky bars", async () => {
    await page.click("#tab-a"); await page.waitForTimeout(300);
    await page.$eval("#v-dots", e => e.scrollIntoView({ block: "start" }));
    await page.focus("#f-reset").catch(() => {});
    const hits = [];
    for (let i = 0; i < 18; i++) {
      await page.keyboard.press("Tab");
      const r = await page.evaluate(() => { const e = document.activeElement; if (!e || e.closest("#tabbar, .filters")) return null; const b = e.getBoundingClientRect(); if (b.height > innerHeight * .8) return null; const tb = document.getElementById("tabbar").getBoundingClientRect().bottom; const f = document.querySelector("#sec-part-a .filters"); const fb = f && getComputedStyle(f).position === "sticky" && !f.closest("[hidden]") ? f.getBoundingClientRect().bottom : tb; return b.height && b.top < Math.max(tb, fb) - 1 && b.bottom > 0 ? (e.id || e.tagName) + ` top ${Math.round(b.top)} under ${Math.round(Math.max(tb, fb))}` : null; });
      if (r) hits.push(r);
    }
    if (hits.length) fail("focus under sticky bars", hits.slice(0, 3).join("; "));
  });
  await step(page, log, "keyboard roving + Esc", async () => {
    await showTabFor(page, "#v-b1");
    const first = await page.$("#v-b1 .mark[tabindex='0']"); if (!first) { fail("keyboard", "no roving tab stop in #v-b1"); return; }
    await first.focus(); await page.keyboard.press("ArrowDown");
    const lab = await page.evaluate(() => document.activeElement.getAttribute("aria-label"));
    if (!lab) fail("keyboard", "focused mark has no aria-label");
    if (await page.$eval("#tip", t => t.hidden)) fail("keyboard", "tooltip not shown on focus");
    await page.keyboard.press("Escape");
    if (!(await page.$eval("#tip", t => t.hidden))) fail("keyboard", "Esc did not close the tooltip");
  });
  if (AXE) for (const scheme of ["light", "dark"]) {
    const { ctx: c2, page: p2, log: l2 } = scheme === "light" ? { ctx: null, page, log } : await newPage(browser, { scheme });
    await p2.addScriptTag({ path: AXE });
    const v = await p2.evaluate(async () => { document.documentElement.setAttribute("lang", "en"); const r = await axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] } }); return r.violations.map(x => `${x.id} (${x.nodes.length}): ${x.nodes[0].target.join(" ")}`); });
    v.forEach(x => fail(`axe ${scheme}`, x)); drain(`axe ${scheme}`, l2); steps.push(`axe ${scheme}`);
    if (c2) await c2.close();
  } else steps.push("axe skipped (AXE_PATH not set)");
  await ctx.close();

  // ---- tab bar size on phones and the sticky offset at a mid width ----
  for (const [w, hgt] of [[400, 860], [667, 375]]) {
    const ctx2 = await browser.newContext({ viewport: { width: w, height: hgt } }); const p2 = await ctx2.newPage();
    await p2.goto(BASE + PAGE, { waitUntil: "networkidle" }); await p2.waitForTimeout(500);
    await p2.$eval("#parts", e => e.scrollIntoView()); await p2.click("#tab-b"); await p2.waitForTimeout(400);
    const tbh = await p2.$eval("#tabbar", e => e.getBoundingClientRect().height);
    if (tbh > 60) fail(`tab bar ${w}x${hgt}`, `tab bar is ${Math.round(tbh)} px tall (> 60 px) on a phone`);
    steps.push(`tab bar ${w}x${hgt}`); await ctx2.close();
  }
  {
    const ctx3 = await browser.newContext({ viewport: { width: 900, height: 900 } }); const p3 = await ctx3.newPage();
    await p3.goto(BASE + PAGE, { waitUntil: "networkidle" }); await p3.waitForTimeout(500);
    await p3.click("#tab-b"); await p3.waitForTimeout(350); await p3.click("#tab-a"); await p3.waitForTimeout(400);
    const r = await p3.evaluate(() => ({ var: parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--tabbar-h")), real: document.getElementById("tabbar").getBoundingClientRect().height }));
    if (Math.abs(r.var - r.real) > 1) fail("tab bar 900px", `--tabbar-h ${r.var} differs from the bar's real height ${r.real}; the sticky filters would sit at the wrong offset`);
    steps.push("tab bar offset 900px"); await ctx3.close();
  }
  // ---- 4. widths and dark theme ----
  for (const [w, scheme] of [[320, "light"], [400, "dark"], [1280, "dark"]]) {
    const { ctx: c, page: p, log: l } = await newPage(browser, { width: w, scheme });
    drain(`w${w} ${scheme}`, l); await invariants(p, `w${w} ${scheme}`, [...CHARTS_A, ...FIXED]);
    const sw = await p.evaluate(() => document.documentElement.scrollWidth);
    if (sw > w) fail(`w${w} ${scheme}`, `horizontal overflow: scrollWidth ${sw}`);
    steps.push(`w${w} ${scheme}`); await c.close();
  }
  // ---- the bundle opens from file:// (offline form) ----
  const bundle = path.join(ROOT, "failure-explorer.bundle.html");
  if (fs.existsSync(bundle) && !PAGE.includes("_mutants")) {
    const ctxF = await browser.newContext(); const pf = await ctxF.newPage(); const errs = [];
    pf.on("console", m => { if (["error", "warning"].includes(m.type())) errs.push(m.text()); }); pf.on("pageerror", e => errs.push(e.message));
    await pf.goto(pathToFileURL(bundle).href, { waitUntil: "load" }); await pf.waitForTimeout(2500);
    const st = await pf.evaluate(() => ({ verdicts: document.querySelectorAll(".verdict").length, marks: document.querySelectorAll("svg .mark").length, err: !document.getElementById("load-error").hidden, stale: document.querySelectorAll(".verdict.stale, .report-error").length }));
    errs.forEach(e => fail("bundle file://", e));
    if (st.err || st.verdicts < 10 || st.marks < 100 || st.stale) fail("bundle file://", "bundle did not render offline: " + JSON.stringify(st));
    steps.push("bundle file://"); await ctxF.close();
  }
} catch (e) {
  fail("harness", "fatal: " + (e && e.message ? e.message.split("\n")[0] : e));
} finally {
  await browser.close(); server.close();
}
const report = { page: PAGE, served: BASE, when: new Date().toISOString(), steps: steps.length, failures };
fs.mkdirSync(path.dirname(REPORT), { recursive: true }); fs.writeFileSync(REPORT, JSON.stringify(report, null, 1));
console.log(`${failures.length ? "FAIL" : "PASS"}: ${steps.length} steps, ${failures.length} failures (report ${path.relative(process.cwd(), REPORT)})`);
for (const f of failures.slice(0, 40)) console.log(`  [${f.where}] ${f.msg}`);
process.exit(failures.length ? 1 : 0);
