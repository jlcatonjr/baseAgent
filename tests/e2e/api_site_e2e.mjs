#!/usr/bin/env node
// End-to-end test of the documentation site and its interactive API explorer, served over HTTP from the built site
// (`mkdocs build --strict` -> _site/), the way GitHub Pages or `python -m http.server` serves it. Adapted from the
// failure explorer's harness (.claude/skills/d3-explorer/references/playwright-e2e.md): never test from file:// only.
//
// Fails (exit 1) on: a console error or warning, page error, failed request, HTTP response >= 400, or an external
// request outside the allowlist; no declared <link rel=icon> on the explorer, or a request for /favicon.ico; quirks
// mode, a non-UTF-8 decode, mojibake, or visible NaN / undefined / Infinity / [object; an API browser whose count
// disagrees with its list, a filter that does nothing, no empty state, a Reset that is enabled at defaults; a symbol
// route that does not render; an explorer link to a reference page or anchor that does not exist; an endowment
// playground result other than the core's; a Schelling run that does not reproduce the Endo.js port's documented
// figures (seed 42: segregation 0.496 at tick 0 and 0.917 at tick 40, ports/endojs/README.md); a control that does
// nothing; a tooltip that does not open on hover or focus or close on Esc; page-level horizontal overflow at 320, 400
// or 1280 px (light, and dark at 400 and 1280); an axe-core violation (light and dark) when AXE_PATH is set; a broken
// same-origin link or #anchor on any documentation page.
//
// Usage:   node tests/e2e/api_site_e2e.mjs [--site _site] [--report tmp/api-site-e2e.json] [--headed]
// Env:     PLAYWRIGHT_MODULE (path to the playwright package), AXE_PATH (axe.min.js; axe is skipped and reported without)
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, "../..");
const args = process.argv.slice(2);
const flag = (k, d) => { const i = args.indexOf("--" + k); return i < 0 ? d : (args[i + 1] && !args[i + 1].startsWith("--") ? args[i + 1] : true); };
const SITE = path.resolve(REPO, flag("site", "_site"));
const REPORT = path.resolve(REPO, flag("report", "tmp/api-site-e2e.json"));
const require = createRequire(import.meta.url);
function loadPlaywright() {
  const tries = [process.env.PLAYWRIGHT_MODULE, "playwright"].filter(Boolean);   // node resolution walks up from here
  for (const t of tries) { try { return require(t); } catch { /* next */ } }
  console.error("playwright not found; set PLAYWRIGHT_MODULE"); process.exit(2);
}
const { chromium } = loadPlaywright();
const AXE = process.env.AXE_PATH && fs.existsSync(process.env.AXE_PATH) ? process.env.AXE_PATH : null;
if (!fs.existsSync(path.join(SITE, "explorer/index.html"))) { console.error(`no built site at ${SITE}; run mkdocs build --strict`); process.exit(2); }

// ---- static server: files under SITE only; a directory serves its index.html; no charset (as real servers send) ----
const TYPES = { ".html": "text/html", ".json": "application/json", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon", ".xml": "application/xml", ".gz": "application/gzip",
  ".woff2": "font/woff2", ".woff": "font/woff", ".map": "application/json" };
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(new URL(req.url, "http://x").pathname);
  let f = path.resolve(SITE, "." + u);
  if (!(f === SITE || f.startsWith(SITE + path.sep))) { res.writeHead(404); res.end("not found"); return; }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) {
    if (!u.endsWith("/")) { res.writeHead(301, { location: u + "/" }); res.end(); return; }
    f = path.join(f, "index.html");
  }
  if (!fs.existsSync(f)) { res.writeHead(404); res.end("not found"); return; }
  res.writeHead(200, { "content-type": TYPES[path.extname(f)] || "application/octet-stream" });
  fs.createReadStream(f).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const BASE = `http://127.0.0.1:${server.address().port}/`;
const EXPLORER = BASE + "explorer/index.html";
const ALLOW_EXTERNAL = /^https:\/\/(fonts\.googleapis\.com|fonts\.gstatic\.com|api\.github\.com\/repos\/jlcatonjr\/baseAgent)/;
// Material's repository widget asks the GitHub API for the repo's stars and latest release. While the repository is
// private the API answers 404; that is expected until launch and is reported as a note, not a failure. Pass --public
// once the repository is public, so a 404 there fails again.
const PUBLIC = flag("public", false) === true;
const GH_API = /^https:\/\/api\.github\.com\/repos\/jlcatonjr\/baseAgent/;
const notes = new Set();

const failures = [], steps = [];
const fail = (where, msg) => failures.push({ where, msg });

async function open(browser, url, { width = 1280, scheme = "light" } = {}) {
  const ctx = await browser.newContext({ viewport: { width, height: 900 }, colorScheme: scheme });
  const page = await ctx.newPage();
  const log = { console: [], pageerror: [], requestfailed: [], badResponse: [], requests: [] };
  page.on("console", (m) => {
    if (!["error", "warning"].includes(m.type())) return;
    if (!PUBLIC && GH_API.test(m.location()?.url || "")) return;
    log.console.push(`${m.type()}: ${m.text()}`);
  });
  page.on("pageerror", (e) => log.pageerror.push(e.message));
  page.on("requestfailed", (r) => log.requestfailed.push(`${r.url()} ${r.failure()?.errorText}`));
  page.on("response", (r) => {
    log.requests.push(r.url());
    if (r.status() < 400) return;
    if (!PUBLIC && GH_API.test(r.url())) { notes.add(`GitHub API ${r.status()} for ${r.url()} (expected while the repository is private)`); return; }
    log.badResponse.push(`${r.status()} ${r.url()}`);
  });
  await page.goto(url, { waitUntil: "networkidle" });
  await page.waitForTimeout(300);
  return { ctx, page, log };
}
function drain(where, log) {
  for (const k of ["console", "pageerror", "requestfailed", "badResponse"]) { for (const m of log[k]) fail(where, `${k}: ${m}`); log[k].length = 0; }
  for (const u of log.requests) if (!u.startsWith(BASE) && !u.startsWith("data:") && !ALLOW_EXTERNAL.test(u)) fail(where, "external request: " + u);
  if (log.requests.some((u) => u.endsWith("/favicon.ico"))) fail(where, "requested /favicon.ico");
  log.requests.length = 0;
}
async function textInvariants(page, where, strict = true) {
  // strict (the explorer, whose text is computed): NaN / undefined / Infinity / [object. Documentation prose may
  // legitimately say "NaN" or "dict[object, ...]", so docs are checked only for a stringified object.
  const bad = await page.evaluate((strict) => {
    const out = [];
    const vis = [...document.querySelectorAll("main, header, footer")].map((e) => e.innerText).join(" ") +
      " " + [...document.querySelectorAll("svg text")].map((t) => t.textContent).join(" ");
    const words = strict ? ["NaN", "undefined", "Infinity", "[object"] : ["[object Object]"];
    for (const b of words) if (new RegExp("\\b" + b.replace(/[[\]]/g, "\\$&")).test(vis)) out.push(`visible "${b}"`);
    if (document.compatMode !== "CSS1Compat") out.push("quirks mode");
    if (document.characterSet !== "UTF-8") out.push(`decoded as ${document.characterSet}`);
    const moj = /Ã.|Â.|â€/.exec(vis); if (moj) out.push(`mojibake "${moj[0]}"`);
    return out;
  }, strict);
  bad.forEach((b) => fail(where, b));
}
async function step(page, log, name, fn) {
  try { await fn(); await page.waitForTimeout(80); } catch (e) { fail(name, "threw: " + e.message.split("\n")[0]); }
  drain(name, log); await textInvariants(page, name); steps.push(name);
}
const visible = (page, sel) => page.$eval(sel, (e) => !e.hidden && e.offsetParent !== null).catch(() => false);
async function overflow(page, where) {
  const o = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  if (o > 1) fail(where, `page-level horizontal overflow ${o}px`);
}
async function axe(page, where) {
  if (!AXE) return;
  await page.addScriptTag({ path: AXE });
  const v = await page.evaluate(async () => (await window.axe.run(document, {
    runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] } })).violations
    .map((x) => `${x.id} (${x.nodes.length}): ${x.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ")}`));
  v.forEach((x) => fail(where, "axe " + x));
}

const browser = await chromium.launch({ headless: flag("headed", false) !== true });
let ref = null;
try {
  // ================================================================================== 1. load
  const { page, log } = await open(browser, EXPLORER);
  drain("load", log); await textInvariants(page, "load");
  const icon = await page.evaluate(() => document.querySelector('link[rel~="icon"]')?.getAttribute("href") || null);
  if (!icon) fail("load", "no <link rel=icon> (a plain server 404s /favicon.ico)");
  const loadErr = await page.evaluate(() => { const e = document.getElementById("load-error"); return e && !e.hidden ? e.textContent : null; });
  if (loadErr) { fail("load", "load error: " + loadErr); throw new Error("aborting: explorer did not load"); }
  ref = await (await page.request.get(BASE + "explorer/api.json")).json();
  const total = ref.modules.reduce((n, m) => n + m.symbols.length, 0);
  steps.push("load");

  // ================================================================================== 2. API browser
  const counts = async () => page.evaluate(() => ({
    text: document.getElementById("count").textContent,
    items: document.querySelectorAll("#results li.item").length,
    none: !!document.querySelector("#results .none"),
    reset: document.getElementById("reset").disabled,
  }));
  const shown = (c) => Number((/Showing ([\d,]+)/.exec(c.text) || [])[1]?.replace(/,/g, ""));
  await step(page, log, "api: defaults", async () => {
    const c = await counts();
    if (shown(c) !== total || c.items !== total) fail("api: defaults", `count ${shown(c)} / items ${c.items} != ${total} public names`);
    if (!c.reset) fail("api: defaults", "Reset enabled at defaults");
    if (!(await page.$eval("#detail h2", (h) => h.textContent)).includes("Public API")) fail("api: defaults", "overview not shown");
  });
  for (const g of ref.groups) {
    await step(page, log, `api: package ${g.name}`, async () => {
      await page.selectOption("#grp", g.name);
      const want = ref.modules.filter((m) => m.group === g.name).reduce((n, m) => n + m.symbols.length, 0);
      const c = await counts();
      if (shown(c) !== want || c.items !== want) fail(`api: package ${g.name}`, `count ${shown(c)} / items ${c.items} != ${want}`);
      if (c.reset) fail(`api: package ${g.name}`, "Reset disabled while filtered");
    });
  }
  await page.selectOption("#grp", "");
  for (const kind of ["class", "exception", "function", "constant", "module"]) {
    await step(page, log, `api: kind off ${kind}`, async () => {
      await page.uncheck(`input[name=kind][value=${kind}]`);
      const want = ref.modules.flatMap((m) => m.symbols).filter((s) => s.kind !== kind).length;
      const c = await counts();
      if (c.items !== want || shown(c) !== want) fail(`api: kind off ${kind}`, `items ${c.items} != ${want}`);
      await page.check(`input[name=kind][value=${kind}]`);
    });
  }
  await step(page, log, "api: all kinds off -> empty state", async () => {
    for (const k of ["class", "exception", "function", "constant", "module"]) await page.uncheck(`input[name=kind][value=${k}]`);
    const c = await counts();
    if (!c.none || c.items !== 0) fail("api: all kinds off", "no designed empty state");
    await page.click("#reset-inline");
    if ((await counts()).items !== total) fail("api: all kinds off", "inline Reset did not restore the list");
  });
  await step(page, log, "api: search endowment", async () => {
    await page.fill("#q", "endowment");
    const first = await page.$eval("#results li.item .nm", (e) => e.textContent);
    if (first !== "Endowment") fail("api: search", `top hit ${first}, expected Endowment`);
    await page.fill("#q", "zzzqqxnotaname");
    if (!(await counts()).none) fail("api: search", "no empty state for a search with no hits");
    await page.click("#reset");
    const c = await counts();
    if (c.items !== total || !c.reset) fail("api: search", "Reset did not restore defaults");
  });
  await step(page, log, "api: every module and symbol route renders", async () => {
    for (const m of ref.modules) {
      await page.evaluate((h) => { location.hash = h; }, `#/api/${encodeURIComponent(m.module)}`);
      await page.waitForFunction((n) => document.querySelector("#detail h2")?.textContent === n, m.module, { timeout: 2000 })
        .catch(() => fail("api: module route", `${m.module} did not render`));
      for (const s of m.symbols) {
        await page.evaluate((h) => { location.hash = h; }, `#/api/${encodeURIComponent(m.module)}/${encodeURIComponent(s.name)}`);
        const ok = await page.waitForFunction((n) => document.querySelector("#detail h2")?.textContent === n, s.name, { timeout: 2000 }).then(() => true, () => false);
        if (!ok) { fail("api: symbol route", `${m.module}.${s.name} did not render`); continue; }
        const cur = await page.$eval("#results a[aria-current=true]", (a) => a.dataset.key).catch(() => null);
        if (cur !== `${m.module}/${s.name}`) fail("api: symbol route", `${m.module}.${s.name} not marked current in the list`);
      }
    }
    await textInvariants(page, "api: routes");
  });
  await step(page, log, "api: choosing a name moves focus to its detail heading", async () => {
    await page.evaluate(() => { location.hash = "#/api"; });
    await page.waitForTimeout(100);
    await page.click('#results a[data-key="baseagent/Endowment"]');
    await page.waitForTimeout(100);
    const f = await page.evaluate(() => ({ inDetail: !!document.activeElement?.closest("#detail"), text: document.activeElement?.textContent }));
    if (!f.inDetail || f.text !== "Endowment") fail("api: focus", `focus is on ${JSON.stringify(f)}, expected the detail heading`);
  });
  await step(page, log, "api: unknown module", async () => {
    await page.evaluate(() => { location.hash = "#/api/no.such.module"; });
    await page.waitForTimeout(100);
    if (!(await page.$eval("#detail", (d) => d.innerText)).includes("No public module")) fail("api: unknown module", "no message");
  });
  await step(page, log, "api: reference-page links resolve (page and anchor)", async () => {
    const pages = new Map();
    for (const m of ref.modules) {
      const url = `${BASE}api-reference/${m.slug}/`;
      if (!pages.has(url)) {
        const r = await page.request.get(url);
        pages.set(url, r.status() === 200 ? await r.text() : null);
        if (r.status() !== 200) fail("api: links", `${url} -> ${r.status()}`);
      }
      const html = pages.get(url); if (!html) continue;
      for (const s of m.symbols) {
        const a = s.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
        if (!html.includes(`id="${a}"`)) fail("api: links", `${m.module}: anchor #${a} missing on its reference page`);
      }
    }
  });

  // ================================================================================== 3. Endowment playground
  await page.evaluate(() => { location.hash = "#/endowment"; });
  await page.waitForTimeout(100);
  const lastRes = () => page.$eval("#log li:last-child .res", (e) => ({ ok: e.classList.contains("ok"), text: e.textContent }));
  await step(page, log, "endowment: before construct", async () => {
    for (const id of ["#reach", "#augment", "#peek", "#clearlog"]) if (!(await page.$eval(id, (b) => b.disabled))) fail("endowment", `${id} enabled before an agent exists`);
    if (!(await visible(page, "#log-empty"))) fail("endowment", "no empty-log state");
  });
  await step(page, log, "endowment: construct default (rng, locale)", async () => {
    await page.click("#construct");
    const r = await lastRes();
    if (!r.text.includes('["locale","rng"]')) fail("endowment: construct", r.text);
  });
  const reach = async (name, expectOk, expectText) => step(page, log, `endowment: cap(${name})`, async () => {
    await page.selectOption("#capname", name);
    await page.click("#reach");
    const r = await lastRes();
    if (r.ok !== expectOk || !r.text.includes(expectText)) fail(`endowment: cap(${name})`, `got ${r.ok ? "ok" : "error"}: ${r.text}`);
  });
  await reach("rng", true, "random");
  await reach("locale", true, "[2,2]");
  await reach("model", false, "CapabilityError: agent is not endowed with capability 'model' (has: locale, rng)");
  await reach("grid", false, "CapabilityError");
  await reach("fs", false, "CapabilityError");
  await step(page, log, "endowment: augment", async () => {
    await page.click("#augment");
    const r = await lastRes();
    if (!r.text.includes('["locale","model","rng"]') || !r.text.includes('unchanged: ["locale","rng"]')) fail("endowment: augment", r.text);
    if (!(await page.$eval("#augment", (b) => b.disabled))) fail("endowment: augment", "Augment still enabled after augmenting");
  });
  await reach("model", true, "stand-in reply");
  await step(page, log, "endowment: look inside", async () => {
    await page.click("#peek");
    const r = await lastRes();
    if (!r.text.includes('["get","has","names","augmented","replaced"]')) fail("endowment: peek", r.text);
  });
  await step(page, log, "endowment: no grants", async () => {
    for (const v of ["rng", "locale", "model"]) await page.uncheck(`input[name=grant][value=${v}]`);
    await page.click("#construct");
    if (!(await lastRes()).text.includes("[]")) fail("endowment: no grants", "names not []");
    await page.selectOption("#capname", "rng"); await page.click("#reach");
    if (!(await lastRes()).text.includes("(has: none)")) fail("endowment: no grants", (await lastRes()).text);
  });
  await step(page, log, "endowment: clear log", async () => {
    await page.click("#clearlog");
    if (await page.$$eval("#log li", (l) => l.length)) fail("endowment: clear", "log not cleared");
    if (!(await visible(page, "#log-empty"))) fail("endowment: clear", "empty state not restored");
  });

  // ================================================================================== 4. Schelling
  await page.evaluate(() => { location.hash = "#/schelling"; });
  await page.waitForFunction(() => window.__explorer?.ticks() === 0);
  await step(page, log, "schelling: defaults", async () => {
    if (!(await page.$eval("#sch-reset", (b) => b.disabled))) fail("schelling: defaults", "Reset enabled at defaults");
    const cells = await page.$$eval("#gridsvg rect.cell", (r) => r.length);
    if (cells !== 720) fail("schelling: defaults", `${cells} agent cells, expected 720 (30x30 at density 0.8)`);
  });
  await step(page, log, "schelling: matches a Node run of the same module (defaults, seed 42)", async () => {
    // The browser must run the port, not a look-alike: compare every tick with the vendored module run under Node.
    const { pathToFileURL } = await import("node:url");
    const { SchellingModel } = await import(pathToFileURL(path.join(SITE, "explorer/endojs/models/schelling.mjs")).href);
    const m = new SchellingModel({ width: 30, height: 30, density: 0.8, threshold: 0.55, numTypes: 2, seed: 42 });
    m.recordBaseline();
    const want = [m.meanSameKindFraction()];
    while (m.countUnhappy() > 0 && m.ticks < 40) { m.step(); want.push(m.meanSameKindFraction()); }
    for (let i = 0; i < 40 && !(await page.$eval("#step", (b) => b.disabled)); i++) await page.click("#step");
    const got = (await page.evaluate(() => window.__explorer.series())).map((p) => p.segregation);
    if (got.length !== want.length) fail("schelling: node parity", `browser ran ${got.length - 1} ticks, Node ${want.length - 1}`);
    want.forEach((w, i) => { if (Math.abs((got[i] ?? NaN) - w) > 1e-12) fail("schelling: node parity", `tick ${i}: browser ${got[i]}, Node ${w}`); });
    const rows = await page.$$eval("#series-table tbody tr", (r) => r.length);
    if (rows !== got.length) fail("schelling: node parity", `table rows ${rows} != series ${got.length}`);
    steps.push(`schelling parity: ${want.length - 1} ticks, segregation ${want[0].toFixed(3)} -> ${want.at(-1).toFixed(3)}`);
  });
  await step(page, log, "schelling: play and pause", async () => {
    await page.fill("#seed", "7"); await page.dispatchEvent("#seed", "change");
    await page.click("#play");
    if ((await page.$eval("#play", (b) => b.getAttribute("aria-pressed"))) !== "true") fail("schelling: play", "aria-pressed not true");
    await page.waitForTimeout(700);
    const t = await page.evaluate(() => window.__explorer.ticks());
    if (!(t >= 2)) fail("schelling: play", `only ${t} ticks after 700 ms of play`);
    await page.click("#play");
    const t2 = await page.evaluate(() => window.__explorer.ticks());
    await page.waitForTimeout(400);
    if ((await page.evaluate(() => window.__explorer.ticks())) !== t2) fail("schelling: pause", "kept running after pause");
    if ((await page.$eval("#play", (b) => b.getAttribute("aria-pressed"))) !== "false") fail("schelling: pause", "aria-pressed not false");
  });
  await step(page, log, "schelling: converges and disables play", async () => {
    await page.fill("#threshold", "0.3"); await page.dispatchEvent("#threshold", "change");
    for (let i = 0; i < 60 && !(await page.$eval("#step", (b) => b.disabled)); i++) await page.click("#step");
    const st = await page.$eval("#sch-status", (e) => e.textContent);
    if (!st.includes("Converged")) fail("schelling: converge", `not converged at threshold 0.3: ${st}`);
    if (!(await page.$eval("#play", (b) => b.disabled))) fail("schelling: converge", "Play enabled after convergence");
  });
  for (const [sel, vals, expectCells] of [["#size", ["20", "40", "30"], { 20: 320, 40: 1280, 30: 720 }], ["#groups", ["3", "2"], null]]) {
    for (const v of vals) {
      await step(page, log, `schelling: ${sel} ${v}`, async () => {
        await page.fill("#threshold", "0.55"); await page.dispatchEvent("#threshold", "change");
        await page.selectOption(sel, v);
        if (await page.evaluate(() => window.__explorer.ticks()) !== 0) fail(`schelling: ${sel}`, "did not rebuild");
        if (expectCells) {
          const n = await page.$$eval("#gridsvg rect.cell", (r) => r.length);
          if (n !== expectCells[v]) fail(`schelling: ${sel} ${v}`, `${n} cells, expected ${expectCells[v]}`);
        } else {
          const sw = await page.$$eval("#grid-legend .sw", (s) => s.length);
          if (sw !== Number(v) + 1) fail(`schelling: groups ${v}`, `legend has ${sw - 1} groups`);
          const kinds = await page.$$eval("#gridsvg rect.cell", (r) => new Set(r.map((x) => x.getAttribute("fill"))).size);
          if (kinds !== Number(v)) fail(`schelling: groups ${v}`, `${kinds} fill colours drawn`);
        }
      });
    }
  }
  await step(page, log, "schelling: density changes the population", async () => {
    await page.fill("#density", "0.5"); await page.dispatchEvent("#density", "input"); await page.dispatchEvent("#density", "change");
    if ((await page.$eval("#density-out", (o) => o.textContent)) !== "0.50") fail("schelling: density", "output not updated");
    const n = await page.$$eval("#gridsvg rect.cell", (r) => r.length);
    if (n !== 450) fail("schelling: density", `${n} cells at 0.5, expected 450`);
    if (await page.$eval("#sch-reset", (b) => b.disabled)) fail("schelling: density", "Reset disabled while changed");
  });
  await step(page, log, "schelling: reset to defaults", async () => {
    await page.click("#sch-reset");
    const st = await page.evaluate(() => ({ d: document.getElementById("density").value, s: document.getElementById("seed").value, t: document.getElementById("threshold").value }));
    if (st.d !== "0.8" || st.s !== "42" || st.t !== "0.55") fail("schelling: reset", JSON.stringify(st));
    if (!(await page.$eval("#sch-reset", (b) => b.disabled))) fail("schelling: reset", "Reset still enabled at defaults");
  });
  await step(page, log, "schelling: grid tooltip hover and Esc", async () => {
    const r = await page.$("#gridsvg rect.cell");
    await r.scrollIntoViewIfNeeded(); await r.hover();
    if (!(await page.$eval("#tooltip", (t) => !t.hidden && /Agent \d+/.test(t.textContent)))) fail("schelling: tooltip", "no tooltip on hover");
    await page.keyboard.press("Escape");
    if (!(await page.$eval("#tooltip", (t) => t.hidden))) fail("schelling: tooltip", "Esc did not close it");
  });
  await step(page, log, "schelling: click a cell inspects it", async () => {
    const r = await page.$$("#gridsvg rect.cell");
    const aid = await r[5].getAttribute("data-aid");
    await r[5].click();
    if ((await page.$eval("#aid", (i) => i.value)) !== aid) fail("schelling: click", "agent id not set");
    const dd = await page.$eval("#inspector dd", (d) => d.textContent);
    if (!dd.startsWith(aid + ",")) fail("schelling: click", `inspector shows ${dd}`);
    const reachGrid = await page.$$eval("#inspector dd", (d) => d[5].textContent);
    if (!reachGrid.includes("CapabilityError")) fail("schelling: inspector", `cap("grid") shows ${reachGrid}`);
    const endow = await page.$$eval("#inspector dd", (d) => d[3].textContent);
    if (endow !== '["census","rng"]') fail("schelling: inspector", `endowment ${endow}`);
  });
  await step(page, log, "schelling: inspector by id and invalid id", async () => {
    await page.fill("#aid", "3"); await page.click("#inspect");
    if (!(await page.$eval("#inspector dd", (d) => d.textContent)).startsWith("3,")) fail("schelling: inspect", "id 3 not shown");
    await page.fill("#aid", "99999"); await page.press("#aid", "Enter");
    if (!(await page.$eval("#inspector", (d) => d.innerText)).includes("No agent 99999")) fail("schelling: inspect", "no message for an invalid id");
  });
  await step(page, log, "schelling: chart keyboard and tooltip", async () => {
    for (let i = 0; i < 5; i++) await page.click("#step");
    await page.focus("#chartsvg");
    if (!(await page.$eval("#tooltip", (t) => !t.hidden && t.textContent.includes("Tick 5")))) fail("schelling: chart", "focus did not show the last tick");
    const geom = async () => page.evaluate(() => {
      const t = document.getElementById("tooltip").getBoundingClientRect();
      const c = document.querySelector("#chartsvg .crosshair")?.getBoundingClientRect();
      return { overlap: !!c && c.left >= t.left && c.left <= t.right && c.bottom >= t.top && c.top <= t.bottom };
    });
    if ((await geom()).overlap) fail("schelling: chart", "focus tooltip covers the crosshair");
    const live0 = await page.$eval("#chart-live", (e) => e.textContent);
    await page.keyboard.press("ArrowLeft");
    if (!(await page.$eval("#tooltip", (t) => t.textContent.includes("Tick 4")))) fail("schelling: chart", "ArrowLeft did not move to tick 4");
    const live1 = await page.$eval("#chart-live", (e) => e.textContent);
    if (live1 === live0 || !live1.startsWith("Tick 4")) fail("schelling: chart", `live region not updated by the arrow key (${live1})`);
    await page.keyboard.press("Home");
    if (!(await page.$eval("#tooltip", (t) => t.textContent.includes("Tick 0")))) fail("schelling: chart", "Home did not move to tick 0");
    await page.keyboard.press("Escape");
    if (!(await page.$eval("#tooltip", (t) => t.hidden))) fail("schelling: chart", "Esc did not close the tooltip");
    const marks = await page.$$eval("#chartsvg path", (p) => p.length);
    if (marks < 2) fail("schelling: chart", "no series lines drawn");
  });
  await step(page, log, "theme select", async () => {
    for (const v of ["dark", "light", "auto"]) {
      await page.selectOption("#theme", v);
      const attr = await page.evaluate(() => document.documentElement.getAttribute("data-theme"));
      if ((v === "auto" ? null : v) !== attr) fail("theme", `select ${v} gave data-theme=${attr}`);
    }
  });
  if (AXE) for (const v of ["api", "endowment", "schelling"]) {
    await page.evaluate((h) => { location.hash = h; }, `#/${v}`); await page.waitForTimeout(150);
    if (v === "endowment") { await page.click("#construct"); await page.click("#reach"); }
    await axe(page, `axe light ${v}`);
  }
  drain("explorer end", log);

  // ================================================================================== 5. reflow, dark, axe dark
  for (const [width, scheme] of [[320, "light"], [400, "light"], [1280, "light"], [400, "dark"], [1280, "dark"]]) {
    for (const v of ["api", "api/augment.sealed/sealed_backend", "endowment", "schelling"]) {
      const o = await open(browser, `${EXPLORER}#/${v}`, { width, scheme });
      if (v === "schelling") await o.page.waitForFunction(() => window.__explorer?.ticks() === 0);
      const where = `${scheme} ${width}px #/${v}`;
      await overflow(o.page, where);
      if (scheme === "dark") {
        const bg = await o.page.evaluate(() => getComputedStyle(document.body).backgroundColor);
        if (bg !== "rgb(18, 18, 17)") fail(where, `dark background not applied (${bg})`);
        if (AXE && width === 1280 && !v.includes("/")) await axe(o.page, `axe dark ${v}`);
      }
      drain(where, o.log); await textInvariants(o.page, where);
      await o.ctx.close();
      steps.push(where);
    }
  }

  // ================================================================================== 6. documentation pages and links
  const seen = new Set(), queue = [BASE];
  const anchorsOf = new Map();
  const linkChecks = [];
  while (queue.length) {
    const url = queue.shift();
    if (seen.has(url)) continue;
    seen.add(url);
    const o = await open(browser, url);
    const links = await o.page.$$eval("a[href]", (as) => as.map((a) => a.href));
    anchorsOf.set(url, new Set(await o.page.$$eval("[id]", (e) => e.map((x) => x.id))));
    drain(`doc ${url.slice(BASE.length) || "/"}`, o.log);
    await textInvariants(o.page, `doc ${url.slice(BASE.length) || "/"}`, false);
    await o.ctx.close();
    for (const h of links) {
      if (!h.startsWith(BASE)) continue;
      const [noHash, hash] = h.split("#");
      linkChecks.push({ from: url, to: noHash, hash });
      if (noHash.endsWith("/") && !noHash.includes("/explorer/") && !seen.has(noHash)) queue.push(noHash);
    }
  }
  for (const l of linkChecks) {
    if (l.to.includes("/explorer/")) {
      const r = await (await fetch(l.to)); if (r.status !== 200) fail("doc links", `${l.from} -> ${l.to} ${r.status}`);
      continue;
    }
    if (!anchorsOf.has(l.to)) {
      const r = await fetch(l.to); if (r.status !== 200) fail("doc links", `${l.from} -> ${l.to} ${r.status}`);
      continue;
    }
    if (l.hash && !anchorsOf.get(l.to).has(decodeURIComponent(l.hash))) fail("doc links", `${l.from} -> ${l.to}#${l.hash}: no such anchor`);
  }
  steps.push(`docs: ${seen.size} pages, ${linkChecks.length} links`);
} catch (e) {
  fail("harness", e.message);
} finally {
  await browser.close();
  server.close();
}
fs.mkdirSync(path.dirname(REPORT), { recursive: true });
fs.writeFileSync(REPORT, JSON.stringify({ site: SITE, axe: AXE ? "run" : "skipped (set AXE_PATH)", steps, notes: [...notes], failures }, null, 1));
for (const n of notes) console.log(`note: ${n}`);
console.log(`${failures.length ? "FAIL" : "PASS"}: ${steps.length} steps, ${failures.length} failures, axe ${AXE ? "run" : "SKIPPED"}`);
for (const f of failures.slice(0, 60)) console.log(` - [${f.where}] ${f.msg}`);
process.exit(failures.length ? 1 : 0);
