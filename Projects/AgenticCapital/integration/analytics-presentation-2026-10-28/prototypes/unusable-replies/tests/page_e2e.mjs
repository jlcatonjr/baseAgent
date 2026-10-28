#!/usr/bin/env node
// End-to-end test of prototype 3 (per-cell unusable replies and failures), served over HTTP (Plan B2; method
// .claude/skills/d3-explorer/references/playwright-e2e.md; adapted from ../contrast-panel/tests/panel_e2e.mjs and
// failure-explorer-2026-10-11/tests/explorer_e2e.mjs).
// Fails (exit 1) on: console errors/warnings, page errors, failed requests, HTTP >= 400, external requests outside cdnjs,
// a request or provenance input matching the exposure denylist, no data: icon; an indexed file that differs from
// index.json; a number in the data file outside a model record; an aggregation primitive in js/; a facet that is not
// exactly one data-file model (an "all models" facet), or out of the file's order; a facet title without the banner; a
// rate without its n; a cell whose k, n or default-rule share differs from the harness's own count over that model's
// runs alone (with the facet's own time window); an interval that differs from scipy.stats.beta.ppf by more than 1e-6
// (Beta(1,1), equal-tailed 95%); a sort or brush that changes another facet; a missing confounding note; text that
// suggests a cross-model aggregate; NaN/undefined/mojibake; banner missing, scrolled away or covered; broken controls,
// tooltip or keyboard; focus under the banner; overflow at 320/400/1280 px; any axe-core violation (light and dark).
// Usage: node tests/page_e2e.mjs [--page index.html] [--report tests/e2e-report.json] [--headed]
// Env: PLAYWRIGHT_MODULE, AXE_PATH (axe.min.js; required for PASS), SCIPY_PYTHON (a python with scipy; required).
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(HERE, "..");
const args = process.argv.slice(2);
const flag = (k, d) => { const i = args.indexOf("--" + k); return i < 0 ? d : (args[i + 1] && !args[i + 1].startsWith("--") ? args[i + 1] : true); };
const PAGE = flag("page", "index.html"), PDIR = path.posix.dirname(PAGE);
const REL = f => (PDIR === "." ? "" : PDIR + "/") + f;
const REPORT = path.resolve(ROOT, flag("report", "tests/e2e-report.json"));
const require = createRequire(import.meta.url);
function loadPlaywright() {
  for (const t of [process.env.PLAYWRIGHT_MODULE, "playwright"].filter(Boolean)) { try { return require(t); } catch { /* next */ } }
  console.error("playwright not found; set PLAYWRIGHT_MODULE"); process.exit(2);
}
const { chromium } = loadPlaywright();
const AXE = process.env.AXE_PATH && fs.existsSync(process.env.AXE_PATH) ? process.env.AXE_PATH : null;
const PY = process.env.SCIPY_PYTHON || "/private/tmp/claude-501/-Users-jamescaton-githubrepositories-baseAgent/7c2a5ff9-9e06-4e2e-b46b-dce6ed01af1e/scratchpad/venv-ci/bin/python";
const DENY = /experiment1\/results|t51_index_price_misreads|ANALYSIS\.json|result\.json/i;
const CDN = /^https:\/\/cdnjs\.cloudflare\.com\//;
const IV_LABEL = "95% interval (calls treated as independent, so too narrow)";   // UX-010: the interval's label everywhere
const AGG = /\bd3\.(sum|mean|median|mode|deviation|variance|rollups?|groups?|cumsum|fsum|quantile|bin)\b|\.reduce\(|\.flatMap\(/;
const EXPLORER = path.resolve(ROOT, "../../../failure-explorer-2026-10-11");
const SRC_PREFIX = "Projects/AgenticCapital/integration/failure-explorer-2026-10-11/";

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
let DATA = null, FAILREF = null;

// --- the harness's own reference: scipy for intervals (cached), the failure explorer's estimate for failed attempts
const SCIPY = new Map();
function scipyIntervals(pairs) {
  const need = pairs.filter(([k, n]) => !SCIPY.has(`${k},${n}`));
  if (need.length) {
    const r = spawnSync(PY, ["-I", path.join(HERE, "make_beta_fixture.py"), "--stdin"], { input: JSON.stringify(need), encoding: "utf8" });
    if (r.status !== 0) throw new Error("scipy oracle failed: " + (r.stderr || "").split("\n").slice(-2).join(" "));
    JSON.parse(r.stdout).forEach((v, i) => SCIPY.set(`${need[i][0]},${need[i][1]}`, v));
  }
  return pairs.map(([k, n]) => SCIPY.get(`${k},${n}`));
}
async function failReference() {
  const { buildCells } = await import(pathToFileURL(path.join(EXPLORER, "js/estimate.js")).href);
  const rows = fs.readFileSync(path.join(EXPLORER, "data/battery_cells.jsonl"), "utf8").split("\n").filter(Boolean).map(l => JSON.parse(l));
  const m = new Map();
  for (const r of buildCells(rows).rows) m.set(JSON.stringify([r.model, r.wave, r.part, r.block, r.line]), r.fail);
  return m;
}
const fmtInt = v => v.toLocaleString("en-US");
// Expected cells of ONE model: loops over that model's runs only.
function expectedCells(m, f, win) {
  const F = DATA.fields, ix = Object.fromEntries(F.map((k, i) => [k, i])), out = new Map();
  for (const a of m.runs) {
    const r = Object.fromEntries(F.map((k, i) => [k, a[i]]));
    if (!f.blocks.includes(r.block) || !f.substrates.includes(r.substrate) || !f.waves.includes(r.wave)) continue;
    const done = r.error_kind === null, mid = done ? (r.t0 + r.t1) / 2 : null;
    if (win && !(done && mid >= win[0] && mid <= win[1])) continue;
    const key = `${r.block} · ${r.substrate}`;
    const c = out.get(key) || { k: 0, n: 0, fail: 0, runs: 0, defined: !(r.block in m.undefined_blocks) };
    c.runs++;
    if (done) {
      c.n += r.calls;
      const fr = FAILREF.get(JSON.stringify([m.model, r.wave, r.part, r.block, r.line]));
      if (fr === undefined) throw new Error(`no failure-explorer row for ${m.model} ${r.block} line ${r.line}`);
      c.fail += fr;
      if (c.defined) for (const v of Object.values(r.unusable)) c.k += v;
    }
    out.set(key, c);
    void ix;
  }
  return out;
}

async function newPage(browser, opts = {}) {
  const ctx = await browser.newContext({ viewport: { width: opts.width || 1280, height: 900 }, colorScheme: opts.scheme || "light" });
  const page = await ctx.newPage();
  const log = { console: [], pageerror: [], requestfailed: [], badResponse: [], requests: [] };
  page.on("console", m => { if (["error", "warning"].includes(m.type())) log.console.push(`${m.type()}: ${m.text()}`); });
  page.on("pageerror", e => log.pageerror.push(e.message));
  page.on("requestfailed", r => log.requestfailed.push(`${r.url()} ${r.failure()?.errorText}`));
  page.on("request", r => log.requests.push(r.url()));
  page.on("response", r => { if (r.status() >= 400) log.badResponse.push(`${r.status()} ${r.url()}`); });
  await page.goto(BASE + PAGE, { waitUntil: "networkidle" }); await page.waitForTimeout(500);
  return { ctx, page, log };
}
function drain(where, log) { for (const k of ["console", "pageerror", "requestfailed", "badResponse"]) { for (const m of log[k]) fail(where, `${k}: ${m}`); log[k].length = 0; } }

async function staticChecks() {
  let data = null;
  try { const r = await fetch(BASE + REL("data/runs.json")); if (!r.ok) fail("data", `data/runs.json -> HTTP ${r.status}`); else data = await r.json(); }
  catch (e) { fail("data", "data/runs.json: " + e.message); }
  if (data) {
    if (data.schema !== "unusable-replies/v1") fail("data", `schema ${data.schema}`);
    if (data.example_data !== true) fail("data", "example_data is not true");
    const stray = [];
    const walk = (v, p) => {
      if (typeof v === "number") { if (!/^models\[\d+\]/.test(p)) stray.push(p); }
      else if (Array.isArray(v)) v.forEach((x, i) => walk(x, `${p}[${i}]`));
      else if (v && typeof v === "object") for (const [k, x] of Object.entries(v)) walk(x, p ? `${p}.${k}` : k);
    };
    walk(data, "");
    stray.slice(0, 5).forEach(p => fail("data contract", `number outside a model record at ${p} (a cross-model value)`));
    const names = (data.models || []).map(m => m.model);
    if (new Set(names).size !== names.length) fail("data contract", "a model appears twice");
    if (names.some(n => /all|pooled|total/i.test(n))) fail("data contract", "a model record that is not one model");
    const want = "Example data: Jim's LLM reliability battery runs; not Experiment 1 results";
    if (data.banner !== want) fail("data", "banner text differs from the required wording");
    if (!String(data.source_path).startsWith(SRC_PREFIX)) fail("exposure", `source outside the failure explorer: ${data.source_path}`);
    if (JSON.stringify(data).match(/"(prompt|reply|answer|text|desc|messages?)"\s*:/)) fail("exposure", "a prompt or reply text field in the data file");
  }
  try {
    const r = await fetch(BASE + REL("data/_provenance.json"));
    if (!r.ok) fail("data", `data/_provenance.json -> HTTP ${r.status}`);
    else {
      const p = await r.json();
      for (const f of Object.keys(p.inputs || {})) if (!f.startsWith(SRC_PREFIX) || DENY.test(f)) fail("exposure", `input outside the allowlist: ${f}`);
      for (const s of p.upstream_sources || []) if (DENY.test(s.path)) fail("exposure", `upstream source on the denylist: ${s.path}`);
    }
  } catch (e) { fail("data", "_provenance.json: " + e.message); }
  const jsDir = path.join(ROOT, REL("js"));
  for (const f of fs.existsSync(jsDir) ? fs.readdirSync(jsDir) : [])
    fs.readFileSync(path.join(jsDir, f), "utf8").split("\n").forEach((l, i) => { if (AGG.test(l)) fail("source scan", `js/${f}:${i + 1} uses an aggregation primitive: ${l.trim().slice(0, 90)}`); });
  steps.push("static checks");
  return data;
}

// Read the page's state; compare it with the harness's own counts.
async function snapshot(page) {
  return page.evaluate(() => {
    const checked = dim => [...document.querySelectorAll(`#filters input[data-dim=${dim}]`)].filter(i => i.checked).map(i => i.value);
    const facets = [...document.querySelectorAll("#facets > .facet")].map(f => ({
      model: f.dataset.model, brush: f.dataset.brush, title: f.querySelector("h2")?.textContent || "", tmodel: f.querySelector(".facet-model")?.textContent,
      rows: [...f.querySelectorAll(".rows > .row")].map(r => {
        const mk = r.querySelector(".mark"), nl = r.querySelector(".nlab"), ru = r.querySelector(".rule");
        return { cell: r.dataset.cell, model: r.dataset.model, mark: mk ? { model: mk.dataset.model, k: +mk.dataset.k, n: +mk.dataset.n, lo: +mk.dataset.lo, hi: +mk.dataset.hi, rate: +mk.dataset.rate } : null,
          rateTxt: r.querySelector(".rate")?.textContent ?? null, nlab: nl ? { n: +nl.dataset.n, txt: nl.textContent } : null,
          rule: ru ? { v: +ru.dataset.rule, opps: +ru.dataset.opps, txt: ru.textContent } : null, empty: !!r.querySelector(".empty") };
      }), empty: !!f.querySelector(":scope > .empty") }));
    const trs = [...document.querySelectorAll("#t-cells tbody tr")].map(tr => ({ model: tr.dataset.model, cell: tr.dataset.cell, rate: tr.querySelector(".td-rate")?.textContent, n: tr.querySelector(".td-n")?.textContent }));
    return { blocks: checked("blocks"), substrates: checked("substrates"), waves: checked("waves"), facets, trs,
      others: [...document.querySelectorAll("#facets > :not(.facet)")].length };
  });
}
async function invariants(page, where) {
  const dom = await page.evaluate(({ D, IVL }) => {
    const out = [];
    const txt = document.body.innerText + " " + [...document.querySelectorAll("svg text")].map(x => x.textContent).join(" ");
    for (const bad of ["NaN", "undefined", "Infinity", "[object"]) if (new RegExp("\\b" + bad.replace("[", "\\[")).test(txt)) out.push(`visible text contains "${bad}"`);
    if (document.compatMode !== "CSS1Compat") out.push("quirks mode: missing <!doctype html>");
    if (document.characterSet !== "UTF-8") out.push(`decoded as ${document.characterSet}`);
    const moj = /Ã.|Â.|â€|â†|Î´/.exec(txt); if (moj) out.push(`mojibake "${moj[0]}"`);
    const agg = /\b(average|overall|across (all )?models|all models|grand mean|combined estimate|total across)\b|(?<!never )\bpooled\b/i.exec(txt);
    if (agg) out.push(`text suggests a cross-model aggregate: "${agg[0]}"`);
    const live = document.getElementById("live").textContent, tbl = document.getElementById("tbl-count").textContent;
    const a = (/\((\d+) rows?\)/.exec(live) || [])[1], b = (/^(\d+) rows?/.exec(tbl) || [])[1];
    if (a === undefined || a !== b) out.push(`live count "${live}" and table count "${tbl}" disagree`);
    if (String(document.querySelectorAll("#t-cells tbody tr").length) !== b) out.push("table row count differs from its count line");
    const bn = document.getElementById("banner");
    if (!bn) out.push("banner missing");
    else {
      const br = bn.getBoundingClientRect(), cs = getComputedStyle(bn);
      if (bn.textContent.trim() !== D.banner) out.push("banner text differs from the data file's banner");
      if (br.height < 10 || br.top < -1 || br.top > 2 || cs.visibility !== "visible" || Number(cs.opacity) < 1 || cs.display === "none") out.push(`banner not visible at the top (top ${Math.round(br.top)})`);
      const hit = document.elementFromPoint(Math.min(innerWidth - 2, br.left + 12), br.top + br.height / 2);
      if (!hit || !bn.contains(hit)) out.push("banner covered by " + (hit ? hit.tagName : "nothing"));
    }
    const fc = document.getElementById("confound-facets"), ft = document.getElementById("confound-table");
    const fcs = document.getElementById("facets");
    if (!fc || !/confounded/.test(fc.textContent) || fcs.nextElementSibling !== fc || !fc.checkVisibility()) out.push("confounding note missing under the facets");
    if (!ft || !/confounded/.test(ft.textContent) || !ft.closest("section")?.querySelector("#t-cells") || !ft.checkVisibility()) out.push("confounding note missing under the table");
    for (const r of document.querySelectorAll(".rate")) { const nl = r.parentElement.querySelector(".nlab"); if (!nl || !/n = [\d,]+/.test(nl.textContent) || !nl.checkVisibility()) out.push(`a rate shows no n: ${r.closest("[data-cell]")?.dataset.cell}`); }
    for (const r of document.querySelectorAll(".rule")) if (!/n = [\d,]+/.test(r.textContent)) out.push("a default-rule share shows no n");
    for (const r of document.querySelectorAll(".ci-txt")) if (!r.textContent.startsWith(IVL + ":")) { out.push(`interval label missing on a row: ${r.closest("[data-cell]")?.dataset.cell}`); break; }
    for (const mk of document.querySelectorAll("#facets .mark")) if (!(mk.getAttribute("aria-label") || "").includes(IVL)) { out.push("interval label missing from a mark's aria-label"); break; }
    if (![...document.querySelectorAll("#t-cells thead th")].some(th => th.textContent === IVL)) out.push("interval label missing from the table's column header");
    for (const tr of document.querySelectorAll("#t-cells tbody tr")) { const r = tr.querySelector(".td-rate"), n = tr.querySelector(".td-n"); if (r && r.textContent !== "—" && (!n || !/^[\d,]+$/.test(n.textContent))) { out.push(`table rate without n: ${tr.dataset.model} ${tr.dataset.cell}`); break; } }
    return out;
  }, { D: DATA, IVL: IV_LABEL });
  dom.forEach(m => fail(where, m));
  const s = await snapshot(page);
  const order = DATA.models.map(m => m.model);
  const fm = s.facets.map(f => f.model);
  if (s.others) fail(where, `${s.others} element(s) in #facets that are not a model facet`);
  if (JSON.stringify(fm) !== JSON.stringify(order)) fail(where, `facets ${JSON.stringify(fm)} are not exactly the file's models in order (${fm.filter(x => !order.includes(x)).map(x => `a facet for a model not in the data: ${x}`).join("; ")})`);
  const pairs = [], checks = [];
  let tableRows = 0;
  for (const f of s.facets) {
    const m = DATA.models.find(x => x.model === f.model); if (!m) continue;
    if (!f.title.includes(DATA.banner) || f.tmodel !== m.model) fail(where, `facet title lacks the banner or the model name: ${f.model}`);
    const win = f.brush ? f.brush.split(",").map(Number) : null;
    const exp = expectedCells(m, s, win);
    tableRows += exp.size;
    const seen = new Set();
    for (const r of f.rows) {
      seen.add(r.cell);
      if (r.model !== m.model) fail(where, `row of ${r.model} inside facet ${m.model}`);
      const e = exp.get(r.cell);
      if (!e) { fail(where, `${m.model} ${r.cell}: a row the filters exclude`); continue; }
      if (!r.mark) { if (!r.empty) fail(where, `${m.model} ${r.cell}: no rate and no empty state`); else if (e.defined && e.n) fail(where, `${m.model} ${r.cell}: rate missing`); continue; }
      if (!e.defined) { fail(where, `${m.model} ${r.cell}: a rate drawn where it is not defined`); continue; }
      if (r.mark.model !== m.model) fail(where, `mark for ${r.mark.model} inside facet ${m.model}`);
      if (r.mark.k !== e.k || r.mark.n !== e.n) fail(where, `${m.model} ${r.cell}: k/n ${r.mark.k}/${r.mark.n} differ from this model's runs ${e.k}/${e.n}`);
      if (Math.abs(r.mark.rate - e.k / e.n) > 1e-12) fail(where, `${m.model} ${r.cell}: rate differs from k/n`);
      if (!r.nlab || r.nlab.n !== e.n || !r.nlab.txt.includes(`n = ${fmtInt(e.n)}`)) fail(where, `${m.model} ${r.cell}: the rate shows no n, or the wrong n`);
      const rule = (e.k + e.fail) / (e.n + e.fail);
      if (!r.rule || Math.abs(r.rule.v - rule) > 1e-12 || r.rule.opps !== e.n + e.fail) fail(where, `${m.model} ${r.cell}: default-rule share ${r.rule?.v} differs from (k + failed) / (n + failed) = ${rule}`);
      pairs.push([e.k, e.n]); checks.push([m.model, r.cell, r.mark.lo, r.mark.hi]);
    }
    for (const k of exp.keys()) if (!seen.has(k)) fail(where, `${m.model} ${k}: a cell that passes the filters is not shown`);
    if (!exp.size && !f.empty) fail(where, `${m.model}: no cells and no empty state`);
  }
  if (s.trs.length !== tableRows) fail(where, `table has ${s.trs.length} rows, expected ${tableRows} (model × cell)`);
  try {
    const ref = scipyIntervals(pairs);
    let bad = 0;
    checks.forEach(([m, c, lo, hi], i) => {
      const [rl, rh] = ref[i], rel = (a, b) => (b === 0 ? Math.abs(a) : Math.abs(a - b) / Math.abs(b));
      if (rel(lo, rl) > 1e-6 || rel(hi, rh) > 1e-6) { if (bad++ < 3) fail(where, `${m} ${c}: interval [${lo}, ${hi}] differs from scipy beta.ppf [${rl}, ${rh}]`); }
    });
  } catch (e) { fail(where, e.message); }
  return s;
}
async function runStep(page, log, name, fn) {
  try { await fn(); await page.waitForTimeout(150); } catch (e) { fail(name, "action threw: " + String(e.message).split("\n")[0]); }
  drain(name, log); const s = await invariants(page, name); steps.push(name); return s;
}
const facetSig = f => JSON.stringify([f.brush, f.rows.map(r => [r.cell, r.mark && r.mark.k, r.mark && r.mark.n])]);

const browser = await chromium.launch({ headless: flag("headed", false) !== true });
try {
  DATA = await staticChecks();
  FAILREF = await failReference();
  if (!AXE) fail("harness", "AXE_PATH not set: accessibility is not checked");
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
  await invariants(page, "load");
  if (!(await page.$eval("#f-reset", b => b.disabled))) fail("load", "Reset enabled at defaults");
  steps.push("load");
  const idx = await (await page.request.get(BASE + REL("index.json"))).json();
  for (const f of [...idx.datasets, ...idx.reports, ...idx.scripts]) {
    const r = await page.request.get(BASE + REL(f.file));
    if (r.status() !== 200) { fail("index", `${f.file} -> HTTP ${r.status()}`); continue; }
    const hsh = crypto.createHash("sha256").update(await r.body()).digest("hex");
    if (hsh !== f.sha256) fail("index", `${f.file} sha256 ${hsh.slice(0, 12)} != index ${f.sha256.slice(0, 12)} (stale: run scripts/extract.py)`);
  }
  steps.push("index");

  for (const dim of ["blocks", "waves", "substrates"]) {
    const vals = await page.$$eval(`#filters input[data-dim=${dim}]`, i => i.map(x => x.value));
    for (const v of vals) {
      await step(`${dim}: ${v} off`, () => page.uncheck(`#filters input[data-dim=${dim}][value="${v}"]`));
      await page.check(`#filters input[data-dim=${dim}][value="${v}"]`);
    }
    await step(`${dim}: back on`, async () => {});
  }
  await step(`blocks: all off`, async () => {
    for (const v of DATA.blocks) await page.uncheck(`#filters input[data-dim=blocks][value="${v}"]`);
    const n = await page.$$eval("#facets > .facet > .empty", e => e.length);
    if (n !== DATA.models.length) fail("all blocks off", `${n} of ${DATA.models.length} facets show an empty state`);
  });
  for (const v of DATA.blocks) await page.check(`#filters input[data-dim=blocks][value="${v}"]`);

  // Sorting acts within one facet.
  for (const [fi, how] of [[1, "rate-desc"], [2, "rate-asc"], [3, "n-desc"]]) {
    const model = DATA.models[fi].model, s0 = await snapshot(page);
    const s = await step(`sort ${model} ${how}`, () => page.selectOption(`.facet[data-model="${model}"] select[data-role=sort]`, how));
    const f = s.facets[fi], seq = f.rows.filter(r => r.mark).map(r => how === "n-desc" ? r.mark.n : r.mark.rate);
    const ok = seq.every((v, i) => !i || (how === "rate-asc" ? v >= seq[i - 1] : v <= seq[i - 1]));
    if (!ok) fail(`sort ${how}`, `${model}: rows are not in ${how} order`);
    s.facets.forEach((g, j) => { if (j !== fi && facetSig(g) !== facetSig(s0.facets[j])) fail(`sort ${how}`, `sorting ${model} changed facet ${g.model}`); });
  }
  // The time window acts within one facet: brush, then the keyboard menu, then clear.
  for (const fi of [0, 4]) {
    const model = DATA.models[fi].model;
    const before = await snapshot(page);
    const box = await page.$eval(`.facet[data-model="${model}"] .brush .overlay`, e => { e.scrollIntoView({ block: "center" }); const b = e.getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height }; });
    const s = await step(`brush ${model}`, async () => {
      await page.mouse.move(box.x + box.w * 0.15, box.y + box.h / 2); await page.mouse.down();
      await page.mouse.move(box.x + box.w * 0.55, box.y + box.h / 2, { steps: 8 }); await page.mouse.up();
    });
    const f = s.facets[fi];
    if (!f.brush) fail(`brush ${model}`, "the brush set no time window on its facet");
    s.facets.forEach((g, j) => { if (j !== fi && facetSig(g) !== facetSig(before.facets[j])) fail(`brush ${model}`, `brushing ${model} changed facet ${g.model}`); });
    if (facetSig(f) === facetSig(before.facets[fi])) fail(`brush ${model}`, "the brush did not change its own facet");
    await step(`clear window ${model}`, () => page.click(`.facet[data-model="${model}"] button[data-role=clear-window]`));
    const s2 = await step(`window menu ${model}`, async () => {
      const opt = await page.$$eval(`.facet[data-model="${model}"] select[data-role=window] option`, o => o.map(x => x.value));
      await page.selectOption(`.facet[data-model="${model}"] select[data-role=window]`, opt[1]);
    });
    s2.facets.forEach((g, j) => { if (j !== fi && facetSig(g) !== facetSig(before.facets[j])) fail(`window menu ${model}`, `the window of ${model} changed facet ${g.model}`); });
    if (!s2.facets[fi].brush) fail(`window menu ${model}`, "the menu set no time window");
  }
  await step("reset", async () => {
    if (await page.$eval("#f-reset", b => b.disabled)) fail("reset", "Reset disabled although sort and window are not the defaults");
    await page.click("#f-reset");
    if (!(await page.$eval("#f-reset", b => b.disabled))) fail("reset", "Reset not disabled at defaults");
    if (await page.$$eval(".facet", f => f.some(x => x.dataset.brush))) fail("reset", "a time window survived Reset");
  });
  await step("hover tooltip", async () => {
    const mk = await page.$("#facets .mark");
    await mk.evaluate(e => e.scrollIntoView({ block: "center" })); await mk.hover({ timeout: 5000 });
    if (await page.$eval("#tip", t => t.hidden)) fail("tooltip", "did not open on hover");
    else if (!/n = [\d,]+/.test(await page.textContent("#tip"))) fail("tooltip", "tooltip lacks n");
    else if (!(await page.textContent("#tip")).includes(IV_LABEL + ":")) fail("tooltip", "interval label missing from the tooltip");
    await page.mouse.move(2, 600);
  });
  await step("keyboard roving + Esc", async () => {
    const first = await page.$("#facets .roving .mark[tabindex='0']"); if (!first) { fail("keyboard", "no roving tab stop"); return; }
    await first.focus();
    await page.keyboard.press("ArrowDown");
    const st = await page.evaluate(() => ({ lab: document.activeElement.getAttribute("aria-label"), idx: [...document.activeElement.closest(".roving").querySelectorAll(".mark")].indexOf(document.activeElement) }));
    if (st.idx !== 1) fail("keyboard", "ArrowDown did not move to the next cell");
    if (!st.lab || !/n = [\d,]+/.test(st.lab)) fail("keyboard", "focused mark's label lacks n");
    if (await page.$eval("#tip", t => t.hidden)) fail("keyboard", "tooltip not shown on focus");
    await page.keyboard.press("Escape");
    if (!(await page.$eval("#tip", t => t.hidden))) fail("keyboard", "Esc did not close the tooltip");
    const tabs = await page.$$eval("#facets .roving", g => g.map(x => x.querySelectorAll(".mark[tabindex='0']").length));
    if (tabs.some(n => n !== 1)) fail("keyboard", "a facet without exactly one tab stop");
  });
  await step("focus never under the banner", async () => {
    await page.evaluate(() => scrollTo(0, 0)); await page.focus("#f-reset").catch(() => {});
    await page.focus('#filters input[data-dim=blocks]');
    const hits = [];
    for (let i = 0; i < 40; i++) {
      await page.keyboard.press("Tab");
      const r = await page.evaluate(() => { const e = document.activeElement; if (!e || e === document.body || e.closest("#banner")) return null; const b = e.getBoundingClientRect(), bn = document.getElementById("banner").getBoundingClientRect(); return b.height && b.top < bn.bottom - 1 && b.bottom > 0 ? `${e.tagName}${e.id ? "#" + e.id : ""} top ${Math.round(b.top)} under ${Math.round(bn.bottom)}` : null; });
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
  }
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
