#!/usr/bin/env node
// End-to-end test of prototype 2 (tiered results view), served over HTTP (Plan B2; method
// .claude/skills/d3-explorer/references/playwright-e2e.md; adapted from ../contrast-panel/tests/panel_e2e.mjs).
// Fails (exit 1) on: console errors/warnings, page errors, failed requests, HTTP >= 400, external requests outside cdnjs,
// a request matching the exposure denylist, no declared icon; an indexed file that differs from index.json; a number in
// the data file outside a model record; an aggregation primitive in js/; band order other than the fixed five, in any
// view state; the Confirmatory band hidden or empty; a non-confirmatory string inside it; a string outside its own band;
// an on-screen string that differs from its ANALYSIS.json key; a key missing from the grid or the table twin; a missing
// "(code text; no spec sentence)" marker; NaN/undefined/mojibake text; aggregate wording; a banner missing, scrolled away
// or covered; broken band toggles; focus that does not show the cell's label_map rule; arrow keys that do not move across
// the grid; focus under the banner; overflow at 320/400/1280 px; any axe-core violation (light and dark).
// Usage: node tests/tiers_e2e.mjs [--page index.html] [--report tests/e2e-report.json] [--headed]
// Env: PLAYWRIGHT_MODULE (path to playwright), AXE_PATH (axe.min.js; axe is reported as skipped without it)
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(HERE, "..");
const args = process.argv.slice(2);
const flag = (k, d) => { const i = args.indexOf("--" + k); return i < 0 ? d : (args[i + 1] && !args[i + 1].startsWith("--") ? args[i + 1] : true); };
const PAGE = flag("page", "index.html"), PDIR = path.posix.dirname(PAGE);
const REL = f => (PDIR === "." ? "" : PDIR + "/") + f;
const REPORT = path.resolve(ROOT, flag("report", "tests/e2e-report.json"));
const require = createRequire(import.meta.url);
function loadPlaywright() {
  for (const t of [process.env.PLAYWRIGHT_MODULE, "playwright", path.resolve(ROOT, "../../../../../../node_modules/playwright")].filter(Boolean)) { try { return require(t); } catch { /* next */ } }
  console.error("playwright not found; set PLAYWRIGHT_MODULE"); process.exit(2);
}
const { chromium } = loadPlaywright();
const AXE = process.env.AXE_PATH && fs.existsSync(process.env.AXE_PATH) ? process.env.AXE_PATH : null;
const DENY = /results\/t51|t51_index_price_misreads|ANALYSIS\.json|result\.json/i;
const CDN = /^https:\/\/cdnjs\.cloudflare\.com\//;
const AGG = /\bd3\.(sum|mean|median|mode|deviation|variance|rollups?|groups?|cumsum|fsum|quantile|bin|extent)\b|\.reduce\(/;
const BANDS = ["confirmatory", "t0", "diagnostics", "side", "descriptive"];   // the fixed order, top to bottom
const CONFIRM_KEY = /^(contrasts\.C\d+\.(classification|direction)|labels\.)/;

const TYPES = { ".html": "text/html", ".json": "application/json", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".py": "text/plain" };
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(new URL(req.url, "http://x").pathname), f = path.resolve(ROOT, "." + u);
  if (!(f === ROOT || f.startsWith(ROOT + path.sep)) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); res.end("not found"); return; }
  res.writeHead(200, { "content-type": TYPES[path.extname(f)] || "application/octet-stream" }); fs.createReadStream(f).pipe(res);
});
await new Promise(r => server.listen(0, "127.0.0.1", r));
const BASE = `http://127.0.0.1:${server.address().port}/`;
const failures = [], steps = [];
const fail = (where, msg) => failures.push({ where, msg });
let DATA = null;

async function newPage(browser, opts = {}) {
  const ctx = await browser.newContext({ viewport: { width: opts.width || 1280, height: 900 }, colorScheme: opts.scheme || "light" });
  const page = await ctx.newPage();
  const log = { console: [], pageerror: [], requestfailed: [], badResponse: [], requests: [] };
  page.on("console", m => { if (["error", "warning"].includes(m.type())) log.console.push(`${m.type()}: ${m.text()}`); });
  page.on("pageerror", e => log.pageerror.push(e.message));
  page.on("requestfailed", r => log.requestfailed.push(`${r.url()} ${r.failure()?.errorText}`));
  page.on("request", r => log.requests.push(r.url()));
  page.on("response", r => { if (r.status() >= 400) log.badResponse.push(`${r.status()} ${r.url()}`); });
  await page.goto(BASE + PAGE, { waitUntil: "networkidle" }); await page.waitForTimeout(400);
  return { ctx, page, log };
}
function drain(where, log) { for (const k of ["console", "pageerror", "requestfailed", "badResponse"]) { for (const m of log[k]) fail(where, `${k}: ${m}`); log[k].length = 0; } }

async function staticChecks() {
  let data = null;
  try { const r = await fetch(BASE + REL("data/tiers.json")); if (!r.ok) fail("data", `data/tiers.json -> HTTP ${r.status}`); else data = await r.json(); }
  catch (e) { fail("data", "data/tiers.json: " + e.message); }
  if (data) {
    if (data.schema !== "tiers/v1") fail("data", `schema ${data.schema}`);
    const stray = [];
    const walk = (v, p) => {
      if (typeof v === "number") { if (!/^models\[\d+\]/.test(p)) stray.push(p); }
      else if (Array.isArray(v)) v.forEach((x, i) => walk(x, `${p}[${i}]`));
      else if (v && typeof v === "object") for (const [k, x] of Object.entries(v)) walk(x, p ? `${p}.${k}` : k);
    };
    walk(data, "");
    stray.forEach(p => fail("data contract", `number outside a model record at ${p} (a cross-model value)`));
    for (const m of data.models || []) {
      if (m.synthetic !== true || !/^0{64}$/.test(m.analysis_code) || !/^synthetic-/.test(m.model)) fail("exposure", `${m.model}: not a synthetic fixture`);
      const seq = (m.bands || []).map(b => b.tier);
      if (seq.join() !== BANDS.join()) fail("data contract", `${m.model}: band order in the file ${seq.join(", ")}`);
    }
    if ((data.tiers || []).map(t => t.id).join() !== BANDS.join()) fail("data contract", "tiers in the file are not the fixed band order");
    if ((data.tiers || []).find(t => t.id === "confirmatory")?.optional !== false) fail("data contract", "the Confirmatory band is marked optional");
    if (!/not Experiment 1 results$/.test(data.banner || "")) fail("data", "banner text lacks 'not Experiment 1 results'");
  }
  try {
    const r = await fetch(BASE + REL("data/_provenance.json"));
    if (!r.ok) fail("data", `data/_provenance.json -> HTTP ${r.status}`);
    else for (const f of Object.keys((await r.json()).inputs || {})) {
      const okGuide = /^Projects\/AgenticCapital\/experiment1\/results-guide\//.test(f) && (!DENY.test(f) || /\/fixtures\/synthetic\/[^/]+\/ANALYSIS\.json$/.test(f));
      const okSpec = f === "Projects/AgenticCapital/experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md";
      if (!okGuide && !okSpec) fail("exposure", `input outside the synthetic allowlist: ${f}`);
    }
  } catch (e) { fail("data", "_provenance.json: " + e.message); }
  const jsDir = path.join(ROOT, REL("js"));
  for (const f of fs.existsSync(jsDir) ? fs.readdirSync(jsDir) : [])
    fs.readFileSync(path.join(jsDir, f), "utf8").split("\n").forEach((l, i) => { if (AGG.test(l)) fail("source scan", `js/${f}:${i + 1} uses an aggregation primitive: ${l.trim().slice(0, 90)}`); });
  steps.push("static checks");
  return data;
}

async function invariants(page, where) {
  const out = await page.evaluate(({ D, BANDS, CK }) => {
    const out = [], CONFIRM_KEY = new RegExp(CK);
    const txt = document.body.innerText;
    for (const bad of ["NaN", "undefined", "Infinity", "[object"]) if (new RegExp("\\b" + bad.replace("[", "\\[")).test(txt)) out.push(`visible text contains "${bad}"`);
    if (document.compatMode !== "CSS1Compat") out.push("quirks mode: missing <!doctype html>");
    if (document.characterSet !== "UTF-8") out.push(`decoded as ${document.characterSet}`);
    const moj = /Ã.|Â.|â€|â†|Î´/.exec(txt); if (moj) out.push(`mojibake "${moj[0]}"`);
    const agg = /\b(average|overall|across all models|all models|grand mean|combined estimate|in total)\b|(?<!never )\bpooled\b/i.exec(txt);
    if (agg) out.push(`text suggests a cross-model aggregate: "${agg[0]}"`);
    const bn = document.getElementById("banner");
    if (!bn) out.push("banner missing");
    else {
      const br = bn.getBoundingClientRect(), cs = getComputedStyle(bn);
      if (bn.textContent.trim() !== D.banner) out.push("banner text differs from the data file's banner");
      if (br.height < 10 || br.top < -1 || br.top > 2 || cs.visibility !== "visible" || Number(cs.opacity) < 1 || cs.display === "none") out.push(`banner not visible at the top (top ${Math.round(br.top)}, height ${Math.round(br.height)})`);
      const hit = document.elementFromPoint(Math.min(innerWidth - 2, br.left + 12), br.top + br.height / 2);
      if (!hit || !bn.contains(hit)) out.push("banner covered by " + (hit ? hit.tagName + (hit.id ? "#" + hit.id : "") : "nothing"));
    }
    const M = Object.fromEntries(D.models.map(m => [m.model, m]));
    const secs = [...document.querySelectorAll("#models > section.model")].map(s => s.dataset.model);
    if (secs.join() !== D.models.map(m => m.model).join()) out.push(`model sections out of the file's order: ${secs.join(", ")}`);
    const shownOpt = [...document.querySelectorAll("#f-bands input")].filter(c => c.checked).map(c => c.value);
    const cb = document.querySelector('#f-bands input[value="confirmatory"]');
    if (!cb || !cb.checked || !cb.disabled) out.push("the Confirmatory band's control is not fixed on");
    for (const v of document.querySelectorAll(".verbatim")) {
      const m = M[v.dataset.model], k = v.dataset.key;
      if (!m || !(k in m.verbatim)) { out.push(`on-screen string with no ANALYSIS.json key: ${v.dataset.model} ${k}`); continue; }
      if (v.textContent !== m.verbatim[k]) out.push(`verbatim ${m.model} ${k}: shows "${v.textContent}", file has "${m.verbatim[k]}"`);
    }
    for (const grid of document.querySelectorAll('#models [role="grid"]')) {
      const m = M[grid.dataset.model];
      const seq = [...grid.querySelectorAll(":scope > .band-title")].map(x => x.dataset.tier);
      if (seq.join() !== BANDS.join()) out.push(`${m.model}: band order ${seq.join(", ")} (must be ${BANDS.join(", ")})`);
      const rowSeq = [...grid.querySelectorAll(":scope > .row[data-tier]")].map(x => x.dataset.tier);
      const firstIdx = BANDS.map(b => rowSeq.indexOf(b)), lastIdx = BANDS.map(b => rowSeq.lastIndexOf(b));
      for (let i = 1; i < BANDS.length; i++) if (firstIdx[i] < lastIdx[i - 1]) out.push(`${m.model}: rows of ${BANDS[i]} interleave with ${BANDS[i - 1]} (band order)`);
      const conf = [...grid.querySelectorAll(':scope > .row[data-tier="confirmatory"]')];
      const confCells = conf.flatMap(r => [...r.querySelectorAll('[role="gridcell"]')]);
      if (!confCells.length || conf.some(r => r.hidden) || confCells.some(c => !c.getClientRects().length || c.offsetHeight < 4)) out.push(`${m.model}: confirmatory band not visible`);
      for (const v of conf.flatMap(r => [...r.querySelectorAll(".verbatim")]))
        if (v.dataset.tier !== "confirmatory" || !CONFIRM_KEY.test(v.dataset.key)) out.push(`${m.model}: non-confirmatory string inside the Confirmatory band: ${v.dataset.key}`);
      for (const k of Object.keys(m.verbatim)) if (CONFIRM_KEY.test(k) && !conf.some(r => [...r.querySelectorAll(".verbatim")].some(v => v.dataset.key === k))) out.push(`${m.model}: confirmatory string ${k} missing from the Confirmatory band`);
      for (const r of grid.querySelectorAll(":scope > .row[data-tier]")) for (const v of r.querySelectorAll(".verbatim")) if (v.dataset.tier !== r.dataset.tier) out.push(`${m.model}: ${v.dataset.key} (${v.dataset.tier}) shown in the ${r.dataset.tier} band`);
      for (const b of m.bands) {
        const on = b.tier === "confirmatory" || shownOpt.includes(b.tier);
        const rows = [...grid.querySelectorAll(`:scope > .band-row[data-tier="${b.tier}"]`)];
        if (rows.length !== b.rows.length) out.push(`${m.model}: ${b.tier} has ${rows.length} rows, the file ${b.rows.length}`);
        if (rows.some(r => r.hidden === on)) out.push(`${m.model}: ${b.tier} band ${on ? "hidden although shown" : "shown although hidden"}`);
        const title = grid.querySelector(`:scope > .band-title[data-tier="${b.tier}"]`);
        if (b.title_item && !(title && [...title.querySelectorAll(".verbatim")].some(v => v.dataset.key === b.title_item.key))) out.push(`${m.model}: ${b.tier} band title lacks ${b.title_item.key}`);
        if (!on) continue;
        for (const row of b.rows) for (const c of row.cells) for (const it of c.items) {
          if (it.kind !== "string") continue;
          const v = [...rows.flatMap(r => [...r.querySelectorAll(".verbatim")])].find(x => x.dataset.key === it.key);
          if (!v) { out.push(`${m.model}: ${it.key} not shown in the ${b.tier} band`); continue; }
          const mk = v.nextElementSibling && v.nextElementSibling.classList.contains("codetext") ? v.nextElementSibling.textContent : null;
          if (it.code_text && mk !== D.code_text_marker) out.push(`${m.model}: ${it.key} lacks the code-text marker "${D.code_text_marker}"`);
          if (!it.code_text && mk) out.push(`${m.model}: ${it.key} marked as code text although it has a spec reference`);
        }
        if (b.tier === "confirmatory") b.rows.forEach((row, i) => row.cells.forEach(c => {
          if (!c.denom) return;
          const g = rows[i] && [...rows[i].querySelectorAll('[role="gridcell"]')].find(x => +x.dataset.col === D.contrast_ids.indexOf(c.cols[0]));
          const dn = g && g.querySelector(".denom");
          if (!dn || !dn.textContent.startsWith("Denominator:") || !dn.textContent.includes(c.denom.reads) || (c.denom.llm_runs != null && !dn.textContent.includes(`LLM runs ${c.denom.llm_runs}`))) out.push(`${m.model} ${c.cols[0]}: confirmatory cell lacks its denominator line`);
        }));
        if (b.tier === "diagnostics" && !rows.some(r => r.querySelector(".placeholder"))) out.push(`${m.model}: diagnostics band lacks its designed placeholder`);
      }
      for (const g of grid.querySelectorAll('[role="gridcell"]')) if (!g.querySelector(".item, .fields, .placeholder, .empty")) out.push(`${m.model}: an empty grid cell without a designed empty state`);
    }
    const t = document.getElementById("t-strings"), trs = [...t.querySelectorAll("tbody tr[data-model]")];
    const tc = (/^(\d+) rows?/.exec(document.getElementById("tbl-count").textContent) || [])[1];
    if (String(trs.length) !== tc) out.push("table row count differs from its count line");
    for (const m of D.models) for (const [k, v] of Object.entries(m.verbatim)) {
      const r = trs.find(x => x.dataset.model === m.model && x.dataset.key === k);
      if (!r) out.push(`table twin lacks ${m.model} ${k}`);
      else if (r.children[3].textContent !== v || r.children[4].textContent !== k) out.push(`table twin ${m.model} ${k}: string or key differs`);
    }
    return out;
  }, { D: DATA, BANDS, CK: CONFIRM_KEY.source });
  out.forEach(m => fail(where, m));
}
async function runStep(page, log, name, fn) {
  try { await fn(); await page.waitForTimeout(100); } catch (e) { fail(name, "action threw: " + String(e.message).split("\n")[0]); }
  drain(name, log); await invariants(page, name); steps.push(name);
}

async function detailCheck(page, where) {
  const out = await page.evaluate(({ D }) => {
    const out = [], g = document.activeElement;
    if (!g || g.getAttribute("role") !== "gridcell") return ["focus is not on a grid cell"];
    const m = D.models.find(x => x.model === g.dataset.model), sec = g.closest("section.model");
    const det = sec.querySelector(".detail"), dt = det.textContent;
    const tier = g.dataset.tier, band = m.bands.find(b => b.tier === tier), row = band.rows[+g.dataset.row - m.bands.slice(0, m.bands.indexOf(band)).flatMap(b => b.rows).length];
    const cell = row && row.cells.find(c => D.contrast_ids.indexOf(c.cols[0]) === +g.dataset.col);
    if (!cell) return [`no data cell for the focused grid cell (${tier}, row ${g.dataset.row}, col ${g.dataset.col})`];
    for (const it of cell.items) {
      if (!dt.includes(it.key)) out.push(`detail lacks the key ${it.key}`);
      if (it.kind === "string") {
        const want = it.rule && it.rule.text ? it.rule.text : "No spec sentence for this string (code text).";
        if (!dt.includes(want)) out.push(`detail lacks the rule for ${it.key}`);
        if (it.rule && it.rule.spec_ref && !dt.includes(it.rule.spec_ref)) out.push(`detail lacks the spec ref for ${it.key}`);
      }
    }
    if (cell.placeholder && !dt.includes(cell.placeholder)) out.push("detail lacks the placeholder text");
    if (cell.reading && !dt.includes(cell.reading.text)) out.push("detail lacks the interaction's reading sentence");
    return out;
  }, { D: DATA });
  out.forEach(m => fail(where, m));
}

const browser = await chromium.launch({ headless: flag("headed", false) !== true });
try {
  DATA = await staticChecks();
  const { ctx, page, log } = await newPage(browser);
  const step = (n, f) => runStep(page, log, n, f);
  drain("load", log);
  const icon = await page.evaluate(() => { const l = document.querySelector('link[rel~="icon"]'); return l ? l.getAttribute("href") : null; });
  if (!icon) fail("load", "no <link rel=icon>: a plain local server answers /favicon.ico with 404");
  else if (!icon.startsWith("data:")) fail("load", "icon is not a data: URL");
  if (log.requests.some(u => u.endsWith("/favicon.ico"))) fail("load", "page requested /favicon.ico");
  log.requests.filter(u => !u.startsWith(BASE) && !CDN.test(u) && !u.startsWith("data:")).forEach(u => fail("load", "unexpected external request: " + u));
  const loadErr = await page.evaluate(() => { const e = document.getElementById("load-error"); return e && !e.hidden ? e.textContent : null; });
  if (loadErr || !DATA) { fail("load", "page did not load: " + (loadErr || "no data file").slice(0, 160)); throw new Error("aborting: page did not load"); }
  await invariants(page, "load"); steps.push("load");
  const idx = await (await page.request.get(BASE + REL("index.json"))).json();
  for (const f of [...idx.datasets, ...idx.reports, ...idx.scripts]) {
    const r = await page.request.get(BASE + REL(f.file));
    if (r.status() !== 200) { fail("index", `${f.file} -> HTTP ${r.status()}`); continue; }
    const hsh = crypto.createHash("sha256").update(await r.body()).digest("hex");
    if (hsh !== f.sha256) fail("index", `${f.file} sha256 ${hsh.slice(0, 12)} != index ${f.sha256.slice(0, 12)} (stale: run scripts/build.py)`);
  }
  steps.push("index");

  const opt = DATA.tiers.filter(t => t.optional).map(t => t.id);
  for (const id of opt) await step(`band ${id} off`, () => page.uncheck(`#f-bands input[value="${id}"]`));
  await step("all optional bands off", async () => {});
  await step("Confirmatory control cannot be turned off", async () => {
    await page.$eval('#f-bands input[value="confirmatory"]', c => c.click());
    await page.$eval('#f-bands input[value="confirmatory"]', c => { c.checked = false; c.dispatchEvent(new Event("change")); });
    await page.waitForTimeout(80);
    await page.$eval('#f-bands input[value="confirmatory"]', c => { c.checked = true; });
  });
  for (const id of opt) await step(`band ${id} on`, () => page.check(`#f-bands input[value="${id}"]`));
  for (const f of [0.3, 0.7, 1]) await step(`scrolled ${f}`, () => page.evaluate(f => scrollTo(0, (document.documentElement.scrollHeight - innerHeight) * f), f));
  await page.evaluate(() => scrollTo(0, 0));

  await step("arrow keys move across the grid", async () => {
    const first = await page.$('#models section.model:first-of-type [role="gridcell"][tabindex="0"]');
    if (!first) { fail("keyboard", "no roving tab stop in the grid"); return; }
    await first.focus();
    const pos = () => page.evaluate(() => { const a = document.activeElement; return { role: a.getAttribute("role"), row: +a.dataset.row, col: +a.dataset.col, tier: a.dataset.tier, ti: a.tabIndex }; });
    let p = await pos();
    if (p.role !== "gridcell" || p.row !== 0 || p.col !== 0) fail("keyboard", "roving tab stop is not the first confirmatory cell");
    await page.keyboard.press("ArrowRight"); p = await pos();
    if (p.row !== 0 || p.col !== 1) fail("keyboard", `ArrowRight did not move to the next contrast (row ${p.row}, col ${p.col})`);
    await detailCheck(page, "keyboard ArrowRight");
    await page.keyboard.press("ArrowDown"); p = await pos();
    if (p.row !== 1 || p.col !== 0) fail("keyboard", `ArrowDown did not move to the cell below (row ${p.row}, col ${p.col})`);
    for (let i = 0; i < 4; i++) await page.keyboard.press("ArrowDown");
    p = await pos();
    if (p.tier === "confirmatory") fail("keyboard", "ArrowDown did not leave the Confirmatory band");
    await detailCheck(page, "keyboard ArrowDown");
    await page.keyboard.press("ArrowUp"); const q = await pos();
    if (q.row !== p.row - 1) fail("keyboard", "ArrowUp did not move up a row");
    await page.keyboard.press("End"); p = await pos();
    await page.keyboard.press("Home"); const hm = await pos();
    if (hm.col !== 0) fail("keyboard", "Home did not move to the row's first cell");
    if (p.ti !== 0) fail("keyboard", "focused cell is not the roving tab stop");
  });
  await step("focus shows each cell's rule", async () => {
    const n = await page.$$eval('#models section.model:first-of-type [role="gridcell"]', x => x.length);
    for (let i = 0; i < n; i++) {
      await page.$$eval('#models section.model:first-of-type [role="gridcell"]', (x, i) => x[i].focus(), i);
      await detailCheck(page, `focus cell ${i}`);
    }
  });
  await step("focus never under the banner", async () => {
    await page.evaluate(() => scrollTo(0, 0)); await page.focus('#f-bands input[value="t0"]');
    const hits = [];
    for (let i = 0; i < 25; i++) {
      await page.keyboard.press("Tab");
      const r = await page.evaluate(() => { const e = document.activeElement; if (!e || e === document.body || e.closest("#banner")) return null; const b = e.getBoundingClientRect(), bn = document.getElementById("banner").getBoundingClientRect(); return b.height && b.height < innerHeight - bn.bottom && b.top < bn.bottom - 1 && b.bottom > 0 ? `${e.tagName}${e.id ? "#" + e.id : ""} top ${Math.round(b.top)} under ${Math.round(bn.bottom)}` : null; });
      if (r) hits.push(r);
    }
    if (hits.length) fail("focus under banner", hits.slice(0, 3).join("; "));
  });
  log.requests.filter(u => DENY.test(u)).forEach(u => fail("exposure", "request matches the exposure denylist: " + u));
  if (AXE) for (const scheme of ["light", "dark"]) {
    const { ctx: c2, page: p2, log: l2 } = scheme === "light" ? { ctx: null, page, log } : await newPage(browser, { scheme });
    await p2.addScriptTag({ path: AXE });
    const v = await p2.evaluate(async () => (await axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] } })).violations.map(x => `${x.id} (${x.nodes.length}): ${x.nodes[0].target.join(" ")}`));
    v.forEach(x => fail(`axe ${scheme}`, x)); drain(`axe ${scheme}`, l2); steps.push(`axe ${scheme}`);
    if (c2) await c2.close();
  } else steps.push("axe skipped (AXE_PATH not set)");
  await ctx.close();
  for (const [w, scheme] of [[320, "light"], [400, "dark"], [1280, "dark"]]) {
    const { ctx: c, page: p, log: l } = await newPage(browser, { width: w, scheme });
    drain(`w${w} ${scheme}`, l); await invariants(p, `w${w} ${scheme}`);
    const sw = await p.evaluate(() => document.documentElement.scrollWidth);
    if (sw > w) fail(`w${w} ${scheme}`, `horizontal overflow: scrollWidth ${sw}`);
    steps.push(`w${w} ${scheme}`); await c.close();
  }
} catch (e) {
  fail("harness", "fatal: " + (e && e.message ? e.message.split("\n")[0] : e));
} finally {
  await browser.close(); server.close();
}
fs.mkdirSync(path.dirname(REPORT), { recursive: true });
fs.writeFileSync(REPORT, JSON.stringify({ page: PAGE, served: BASE, when: new Date().toISOString(), steps: steps.length, failures }, null, 1));
console.log(`${failures.length ? "FAIL" : "PASS"}: ${steps.length} steps, ${failures.length} failures (report ${path.relative(process.cwd(), REPORT)})`);
for (const f of failures.slice(0, 40)) console.log(`  [${f.where}] ${f.msg}`);
process.exit(failures.length ? 1 : 0);
