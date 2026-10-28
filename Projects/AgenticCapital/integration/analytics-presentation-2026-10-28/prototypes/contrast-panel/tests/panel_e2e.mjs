#!/usr/bin/env node
// End-to-end test of prototype 1 (per-model contrast panel), served over HTTP (Plan B2 step 5; method
// .claude/skills/d3-explorer/references/playwright-e2e.md; adapted from failure-explorer-2026-10-11/tests/explorer_e2e.mjs).
// Fails (exit 1) on: console errors/warnings, page errors, failed requests, HTTP >= 400, external requests outside cdnjs,
// a request or input matching the exposure denylist, no declared icon; an indexed file that differs from index.json; a
// number in the data file outside a model record (a cross-model value); an aggregation primitive in js/; a panel or
// table empty without a designed empty state; NaN/undefined/mojibake text; a banner missing, scrolled away or covered;
// an on-screen string that differs from its ANALYSIS.json key; a label missing in any view state or the CSV export; a
// drawn row without both interval levels, with the wrong one thickened, or with an endpoint on the wrong side of the
// margin; a decisions-only row outside its own block; models out of the file's order; broken controls, tooltip or
// keyboard; focus under the banner; overflow at 320/400/1280 px; any axe-core violation (light and dark).
// Usage: node tests/panel_e2e.mjs [--page index.html] [--report tests/e2e-report.json] [--headed]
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
const AGG = /\bd3\.(sum|mean|median|mode|deviation|variance|rollups?|groups?|cumsum|fsum|quantile|bin)\b|\.reduce\(/;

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
  await page.goto(BASE + PAGE, { waitUntil: "networkidle" }); await page.waitForTimeout(500);
  return { ctx, page, log };
}
function drain(where, log) { for (const k of ["console", "pageerror", "requestfailed", "badResponse"]) { for (const m of log[k]) fail(where, `${k}: ${m}`); log[k].length = 0; } }

async function staticChecks() {
  let data = null;
  try { const r = await fetch(BASE + REL("data/contrasts.json")); if (!r.ok) fail("data", `data/contrasts.json -> HTTP ${r.status}`); else data = await r.json(); }
  catch (e) { fail("data", "data/contrasts.json: " + e.message); }
  if (data) {
    if (data.schema !== "contrast-panel/v1") fail("data", `schema ${data.schema}`);
    const stray = [];
    const walk = (v, p) => {
      if (typeof v === "number") { if (!/^models\[\d+\]/.test(p) && !/^levels\./.test(p)) stray.push(p); }
      else if (Array.isArray(v)) v.forEach((x, i) => walk(x, `${p}[${i}]`));
      else if (v && typeof v === "object") for (const [k, x] of Object.entries(v)) walk(x, p ? `${p}.${k}` : k);
    };
    walk(data, "");
    stray.forEach(p => fail("data contract", `number outside a model record at ${p} (a cross-model value)`));
    for (const m of data.models || []) if (m.synthetic !== true || !/^0{64}$/.test(m.analysis_code)) fail("exposure", `${m.model}: not a synthetic fixture`);
    if (!/not Experiment 1 results$/.test(data.banner || "")) fail("data", "banner text lacks 'not Experiment 1 results'");
  }
  try {
    const r = await fetch(BASE + REL("data/_provenance.json"));
    if (!r.ok) fail("data", `data/_provenance.json -> HTTP ${r.status}`);
    else for (const f of Object.keys((await r.json()).inputs || {}))
      if (!/^Projects\/AgenticCapital\/experiment1\/results-guide\//.test(f) || (DENY.test(f) && !/\/fixtures\/synthetic\/[^/]+\/ANALYSIS\.json$/.test(f))) fail("exposure", `input outside the synthetic allowlist: ${f}`);
  } catch (e) { fail("data", "_provenance.json: " + e.message); }
  const jsDir = path.join(ROOT, REL("js"));
  for (const f of fs.existsSync(jsDir) ? fs.readdirSync(jsDir) : [])
    fs.readFileSync(path.join(jsDir, f), "utf8").split("\n").forEach((l, i) => { if (AGG.test(l)) fail("source scan", `js/${f}:${i + 1} uses an aggregation primitive: ${l.trim().slice(0, 90)}`); });
  steps.push("static checks");
  return data;
}

async function invariants(page, where) {
  const out = await page.evaluate(({ D }) => {
    const out = [], panels = document.getElementById("panels");
    if (!panels.querySelector(".mark, .empty")) out.push("#panels has neither marks nor an empty state");
    if (!document.querySelector("#legend svg")) out.push("legend missing");
    const t = document.getElementById("t-contrasts");
    if (!t || !t.querySelectorAll("tbody tr").length) out.push("t-contrasts has no rows");
    const txt = document.body.innerText + " " + [...document.querySelectorAll("svg text")].map(x => x.textContent).join(" ");
    for (const bad of ["NaN", "undefined", "Infinity", "[object"]) if (new RegExp("\\b" + bad.replace("[", "\\[")).test(txt)) out.push(`visible text contains "${bad}"`);
    if (document.compatMode !== "CSS1Compat") out.push("quirks mode: missing <!doctype html>");
    if (document.characterSet !== "UTF-8") out.push(`decoded as ${document.characterSet}`);
    const moj = /Ã.|Â.|â€|â†|Î´/.exec(txt); if (moj) out.push(`mojibake "${moj[0]}"`);
    const agg = /\b(average|overall|across all models|all models|grand mean|combined estimate)\b|(?<!never )\bpooled\b/i.exec(txt);
    if (agg) out.push(`text suggests a cross-model aggregate: "${agg[0]}"`);
    const live = document.getElementById("live").textContent, tbl = document.getElementById("tbl-count").textContent;
    const a = (/\((\d+) rows?\)/.exec(live) || [])[1], b = (/^(\d+) rows?/.exec(tbl) || [])[1];
    if (a === undefined || a !== b) out.push(`live count "${live}" and table count "${tbl}" disagree`);
    if (String(t.querySelectorAll("tbody tr[data-model]").length) !== b) out.push("table row count differs from its count line");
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
    for (const e of document.querySelectorAll(".verbatim")) {
      const m = M[e.dataset.model], k = e.dataset.key;
      if (!m || !(k in m.verbatim)) { out.push(`on-screen string with no ANALYSIS.json key: ${e.dataset.model} ${k}`); continue; }
      if (e.textContent !== m.verbatim[k]) out.push(`verbatim ${m.model} ${k}: shows "${e.textContent}", file has "${m.verbatim[k]}"`);
    }
    const on = [...document.querySelectorAll("#f-models button")].filter(x => x.getAttribute("aria-pressed") === "true").map(x => x.dataset.model);
    const shownC = [...document.querySelectorAll("#f-contrasts input")].filter(c => c.checked).map(c => c.value);
    const pv = [...panels.querySelectorAll(".verbatim")];
    for (const name of on) for (const k of Object.keys(M[name].verbatim)) {
      const must = /^(labels\.|inference$|departure\.label$)/.test(k) || (/^contrasts\.C\d+\./.test(k) && shownC.includes(k.split(".")[1]));
      if (must && !pv.some(e => e.dataset.model === name && e.dataset.key === k)) out.push(`label lost: ${name} ${k} not shown in this view state`);
    }
    for (const e of panels.querySelectorAll("[data-model]")) if (!on.includes(e.dataset.model)) { out.push(`content for deselected model ${e.dataset.model}`); break; }
    for (const row of panels.querySelectorAll(".row")) {
      const m = M[row.dataset.model], r = m && m.contrasts.find(c => c.id === row.dataset.contrast);
      if (!r) { out.push("row without data"); continue; }
      const eq = row.querySelectorAll("line.ci-eq"), dr = row.querySelectorAll("line.ci-dir");
      if (!r.drawable) {
        if (eq.length || dr.length) out.push(`${m.model} ${r.id}: interval drawn for a non-interval row`);
        if (!row.querySelector(".empty")) out.push(`${m.model} ${r.id}: no empty state`);
        continue;
      }
      if (eq.length !== 1 || dr.length !== 1) { out.push(`${m.model} ${r.id}: both interval levels must be drawn (eq ${eq.length}, dir ${dr.length})`); continue; }
      const E = eq[0], R = dr[0];
      if (E.dataset.level !== String(D.levels.equivalence) || R.dataset.level !== String(D.levels.directional)) out.push(`${m.model} ${r.id}: interval levels ${E.dataset.level}/${R.dataset.level}`);
      if (+E.dataset.lo !== r.eq[0] || +E.dataset.hi !== r.eq[1] || +R.dataset.lo !== r.dir[0] || +R.dataset.hi !== r.dir[1]) out.push(`${m.model} ${r.id}: drawn interval differs from the file`);
      const band = row.querySelector("rect.margin");
      if (!band || +band.dataset.delta !== r.delta) { out.push(`${m.model} ${r.id}: margin band missing or wrong δ`); continue; }
      const bl = +band.getAttribute("x"), brt = bl + +band.getAttribute("width");
      for (const [ln, [lo, hi]] of [[E, r.eq], [R, r.dir]]) for (const [v, xx] of [[lo, +ln.getAttribute("x1")], [hi, +ln.getAttribute("x2")]]) {
        if (Math.abs(Math.abs(v) - r.delta) < r.delta * 1e-3) continue;
        if ((v > -r.delta) !== (xx > bl + 0.01) || (v > r.delta) !== (xx > brt + 0.01)) out.push(`${m.model} ${r.id}: endpoint ${v} drawn on the wrong side of the margin`);
      }
      const want = { equivalence: [true, false], directional: [false, true], both: [true, true] }[r.reads];
      if (!want) out.push(`${m.model} ${r.id}: drawn row with no rule level`);
      else if (E.classList.contains("reads") !== want[0] || R.classList.contains("reads") !== want[1]) out.push(`${m.model} ${r.id}: thickened interval does not match the rule's level (${r.reads})`);
    }
    for (const mk of panels.querySelectorAll(".mark")) { const c = mk.parentElement.closest("[data-model]"); if (!c || c.dataset.model !== mk.dataset.model) out.push(`mark for ${mk.dataset.model} inside ${c ? c.dataset.model : "no model container"}`); }
    const order = D.models.map(m => m.model);
    const inOrder = seq => seq.map(s => order.indexOf(s)).every((v, i, a) => !i || v > a[i - 1]);
    for (const grp of panels.querySelectorAll(".rows")) {
      const seq = [...grp.querySelectorAll(":scope > .row")].map(x => x.dataset.model);
      if (grp.closest(".cgroup")) {
        if (!inOrder(seq)) out.push(`models out of the file's order: ${seq.join(", ")}`);
        for (const s of seq) if ((M[s].decisions_only != null) !== grp.classList.contains("own")) out.push(`${s}: decisions-only placement wrong`);
      }
    }
    const pseq = [...panels.querySelectorAll(":scope > .model-panel, .cards > .model-card")].map(e => e.dataset.model);
    if (!inOrder(pseq)) out.push(`model panels out of the file's order: ${pseq.join(", ")}`);
    return out;
  }, { D: DATA });
  out.forEach(m => fail(where, m));
}
async function runStep(page, log, name, fn) {
  try { await fn(); await page.waitForTimeout(120); } catch (e) { fail(name, "action threw: " + String(e.message).split("\n")[0]); }
  drain(name, log); await invariants(page, name); steps.push(name);
}
function parseCsvLine(l) {
  const out = []; let cur = "", q = false;
  for (let i = 0; i < l.length; i++) {
    const c = l[i];
    if (q) { if (c === '"' && l[i + 1] === '"') { cur += '"'; i++; } else if (c === '"') q = false; else cur += c; }
    else if (c === '"') q = true; else if (c === ",") { out.push(cur); cur = ""; } else cur += c;
  }
  out.push(cur); return out;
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
  await invariants(page, "load");
  if (!(await page.$eval("#f-reset", b => b.disabled))) fail("load", "Reset enabled at defaults");
  steps.push("load");
  const idx = await (await page.request.get(BASE + REL("index.json"))).json();
  for (const f of [...idx.datasets, ...idx.reports, ...idx.scripts]) {
    const r = await page.request.get(BASE + REL(f.file));
    if (r.status() !== 200) { fail("index", `${f.file} -> HTTP ${r.status()}`); continue; }
    const hsh = crypto.createHash("sha256").update(await r.body()).digest("hex");
    if (hsh !== f.sha256) fail("index", `${f.file} sha256 ${hsh.slice(0, 12)} != index ${f.sha256.slice(0, 12)} (stale: run scripts/build.py)`);
  }
  steps.push("index");

  const chips = await page.$$eval("#f-models button", b => b.map(x => x.dataset.model));
  const chipSel = n => `#f-models button[data-model=${JSON.stringify(n)}]`;
  for (const g of ["model", "contrast"]) {
    await step(`group=${g}`, () => page.selectOption("#f-group", g));
    for (const n of chips) await step(`${g}: chip off ${n}`, () => page.click(chipSel(n)));
    await step(`${g}: all models off`, async () => { if (!(await page.$("#panels > .empty"))) fail(`${g}: all off`, "no empty state with every model off"); });
    for (const n of chips) await page.click(chipSel(n));
    const ids = await page.$$eval("#f-contrasts input", i => i.map(x => x.value));
    for (const id of ids) await step(`${g}: ${id} off`, () => page.uncheck(`#f-contrasts input[value="${id}"]`));
    for (const id of ids) await page.check(`#f-contrasts input[value="${id}"]`);
    await step(`${g}: contrasts back on`, async () => {});
    for (const f of [0.4, 0.8, 1]) await step(`${g}: scrolled ${f}`, () => page.evaluate(f => scrollTo(0, (document.documentElement.scrollHeight - innerHeight) * f), f));
    await page.evaluate(() => scrollTo(0, 0));
  }
  await step("reset", async () => {
    if (await page.$eval("#f-reset", b => b.disabled)) fail("reset", "Reset disabled although grouping is not the default");
    await page.click("#f-reset");
    if (!(await page.$eval("#f-reset", b => b.disabled))) fail("reset", "Reset not disabled at defaults");
  });
  await step("export CSV", async () => {
    const [dl] = await Promise.all([page.waitForEvent("download"), page.click("#f-export")]);
    const lines = fs.readFileSync(await dl.path(), "utf8").trim().split("\n");
    if (lines[0] !== `# ${DATA.banner}`) fail("export", "CSV does not start with the banner");
    const head = parseCsvLine(lines[2]), rows = lines.slice(3).map(l => Object.fromEntries(parseCsvLine(l).map((v, i) => [head[i], v])));
    for (const m of DATA.models) {
      for (const L of m.labels) if (!rows.some(r => r.record === "cell label" && r.model === m.model && r.analysis_json_key === L.key && r.text === L.label)) fail("export", `label missing from CSV: ${m.model} ${L.key}`);
      for (const c of m.contrasts) {
        const r = rows.find(x => x.record === "contrast" && x.model === m.model && x.item === c.id);
        if (!r || r.text !== c.classification) fail("export", `classification missing from CSV: ${m.model} ${c.id}`);
        else if (c.drawable && (r.eq_level !== String(DATA.levels.equivalence) || r.dir_level !== String(DATA.levels.directional))) fail("export", `${m.model} ${c.id}: CSV lacks both interval levels`);
      }
    }
  });
  await step("hover tooltip", async () => {
    const mk = await page.$("#panels .mark");
    await mk.evaluate(e => e.scrollIntoView({ block: "center" })); await mk.hover({ timeout: 5000 });
    if (await page.$eval("#tip", t => t.hidden)) fail("tooltip", "did not open on hover");
    else if (!/rule reads/i.test(await page.textContent("#tip"))) fail("tooltip", "tooltip lacks the rule");
    await page.mouse.move(2, 600);
  });
  await step("keyboard roving + Esc", async () => {
    const first = await page.$("#panels .roving .mark[tabindex='0']"); if (!first) { fail("keyboard", "no roving tab stop"); return; }
    await first.focus();
    const n = await page.evaluate(() => document.activeElement.closest(".roving").querySelectorAll(".mark").length);
    await page.keyboard.press("ArrowDown");
    const st = await page.evaluate(() => ({ lab: document.activeElement.getAttribute("aria-label"), idx: [...document.activeElement.closest(".roving").querySelectorAll(".mark")].indexOf(document.activeElement) }));
    if (n > 1 && st.idx !== 1) fail("keyboard", "ArrowDown did not move to the next row");
    if (!st.lab) fail("keyboard", "focused mark has no aria-label");
    if (await page.$eval("#tip", t => t.hidden)) fail("keyboard", "tooltip not shown on focus");
    await page.keyboard.press("Escape");
    if (!(await page.$eval("#tip", t => t.hidden))) fail("keyboard", "Esc did not close the tooltip");
  });
  await step("focus never under the banner", async () => {
    await page.evaluate(() => scrollTo(0, 0)); await page.focus("#f-export");
    const hits = [];
    for (let i = 0; i < 25; i++) {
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
