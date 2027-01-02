#!/usr/bin/env node
// End-to-end test of the documentation site and its interactive API explorer, served over HTTP from the built site
// (`mkdocs build --strict` -> _site/), the way GitHub Pages or `python -m http.server` serves it. Adapted from the
// failure explorer's harness (.claude/skills/d3-explorer/references/playwright-e2e.md): never test from file:// only.
//
// Fails (exit 1) on: a console error or warning, page error, failed request, HTTP response >= 400, or an external
// request outside the allowlist; no declared <link rel=icon> on the explorer, or a request for /favicon.ico; quirks
// mode, a non-UTF-8 decode, mojibake, or visible NaN / undefined / Infinity / [object; an API browser whose count
// disagrees with its list, a filter that does nothing, no empty state, a Reset that is enabled at defaults; a symbol
// route that does not render; an explorer link to a reference page or anchor that does not exist; an Endowments
// result other than the core's; a realm other than SES, or no fallback notice when SES is withheld; a Models run whose
// history differs from a Node run of the same engine, inspected or not; default runs that do not reproduce the port's
// documented figures (Schelling seed 42: segregation 0.496 -> 0.928, quiet from tick 15; Sugarscape: 400 -> 241 agents by tick 150,
// Gini 0.382; ports/endojs/README.md); Step left disabled on a new run after a finished one; a control that does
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
import { fileURLToPath, pathToFileURL } from "node:url";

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
// The site uses system fonts (mkdocs.yml theme.font: false), so the only outside request is the repository widget's.
const ALLOW_EXTERNAL = /^https:\/\/api\.github\.com\/repos\/jlcatonjr\/baseAgent/;
// Material's repository widget asks the GitHub API for the repo's stars and latest release. While the repository is
// private the API answers 404; the run answers those calls itself with that 404 (no network), and reports them as a note,
// not a failure. Pass --public once the repository is public: the calls then go to GitHub, and a 404 fails again.
const PUBLIC = flag("public", false) === true;
const GH_API = /^https:\/\/api\.github\.com\/repos\/jlcatonjr\/baseAgent/;
const notes = new Set();
// SES lockdown() itself prints these in Chromium (intrinsics newer than this SES build, which it removes). Exactly these
// strings are allowed; any other warning still fails the run.
const SES_WARNINGS = new Set(["%MapPrototype%.getOrInsert", "%MapPrototype%.getOrInsertComputed",
  "%WeakMapPrototype%.getOrInsert", "%WeakMapPrototype%.getOrInsertComputed", "%DatePrototype%.toTemporalInstant"]
  .map((x) => `Removing intrinsics.${x}`));

const failures = [], steps = [];
const fail = (where, msg) => failures.push({ where, msg });

async function open(browser, url, { width = 1280, scheme = "light" } = {}) {
  const ctx = await browser.newContext({ viewport: { width, height: 900 }, colorScheme: scheme });
  // While private, answer the widget's GitHub API calls here with the 404 a private repository gets, so the run does
  // not depend on GitHub's rate limit or latency (an unauthenticated 403 can take seconds and stall "networkidle").
  if (!PUBLIC) await ctx.route(GH_API, (route) => route.fulfill({ status: 404, contentType: "application/json", body: '{"message":"Not Found"}' }));
  const page = await ctx.newPage();
  const log = { console: [], pageerror: [], requestfailed: [], badResponse: [], requests: [] };
  page.on("console", (m) => {
    if (!["error", "warning"].includes(m.type())) return;
    if (!PUBLIC && GH_API.test(m.location()?.url || "")) return;
    if (m.type() === "warning" && SES_WARNINGS.has(m.text())) { notes.add(`SES: ${m.text()}`); return; }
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
  const { ctx: ctx0, page, log } = await open(browser, EXPLORER);
  drain("load", log); await textInvariants(page, "load");
  const realm = await page.evaluate(() => window.__explorer?.realm());
  if (realm !== "SES") fail("load", `explorer realm is ${realm}, not SES`);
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

  // ================================================================================== 3. Endowments
  await page.evaluate(() => { location.hash = "#/endowments"; });
  await page.waitForTimeout(150);
  const lastRes = () => page.$eval("#log li:last-child .res", (e) => ({ ok: e.classList.contains("ok"), text: e.textContent }));
  await step(page, log, "endowments: answers the question up front", async () => {
    const lede = await page.$eval("#endow-head .lede", (e) => e.textContent);
    if (!lede.includes("Looking at an agent here never changes its run.") || !lede.includes("this tab only reads it")) fail("endowments", "lede does not answer the question");
    if (!(await visible(page, "#log-empty"))) fail("endowments", "no empty-log state");
    for (const id of ["#reach", "#augment", "#peek"]) if (!(await page.$eval(id, (b) => b.disabled))) fail("endowments", `${id} enabled before an agent exists`);
  });
  await step(page, log, "endowments: sandbox construct", async () => {
    await page.click("#construct");
    if (!(await lastRes()).text.includes('["locale","rng"]')) fail("endowments: construct", (await lastRes()).text);
  });
  const reachSandbox = async (name, ok, text) => step(page, log, `endowments: sandbox cap(${name})`, async () => {
    await page.selectOption("#capname", name); await page.click("#reach");
    const r = await lastRes();
    if (r.ok !== ok || !r.text.includes(text)) fail(`endowments: cap(${name})`, `got ${r.ok ? "ok" : "error"}: ${r.text}`);
  });
  await reachSandbox("rng", true, "random");
  await reachSandbox("locale", true, "[2,2]");
  await reachSandbox("model", false, "CapabilityError: agent is not endowed with capability 'model' (has: locale, rng)");
  await reachSandbox("grid", false, "CapabilityError");
  await step(page, log, "endowments: augment and look inside (hardened)", async () => {
    await page.click("#augment");
    const r = await lastRes();
    if (!r.text.includes('["locale","model","rng"]') || !r.text.includes('unchanged: ["locale","rng"]')) fail("endowments: augment", r.text);
    await page.click("#peek");
    const p = await lastRes();
    if (!p.text.includes('["get","has","names","augmented","replaced"]')) fail("endowments: peek", p.text);
    if (!p.text.includes("frozen (SES harden)")) fail("endowments: peek", `not reported frozen under SES: ${p.text}`);
  });
  await step(page, log, "endowments: a link naming another model explains the mismatch", async () => {
    await page.evaluate(() => { location.hash = "#/models/zi"; }); await page.waitForTimeout(200);
    await page.evaluate(() => { location.hash = "#/endowments?from=dga:3"; }); await page.waitForTimeout(200);
    const r = await lastRes();
    if (r.ok || !r.text.includes("The running model is Zero-intelligence traders")) fail("endowments: mismatch", r.text);
  });
  await step(page, log, "endowments: clear log", async () => {
    await page.click("#clearlog");
    if (await page.$$eval("#log li", (l) => l.length)) fail("endowments: clear", "log not cleared");
  });

  // ================================================================================== 4. Models
  const { pathToFileURL } = await import("node:url");
  const { ENGINES } = await import(pathToFileURL(path.join(SITE, "explorer/endojs/engines.mjs")).href);
  const nodeRun = (id, n, params) => {     // the same vendored engine under Node: t + values per step
    const E = ENGINES[id]; const p = { ...Object.fromEntries(E.params.map((d) => [d.key, d.default])), ...params };
    const r = E.create(p); const out = [{ t: r.t(), ...r.values() }];
    for (let i = 0; i < n && !r.done(); i++) { r.step(); out.push({ t: r.t(), ...r.values() }); }
    return JSON.stringify(out);
  };
  await step(page, log, "models: the defaults reproduce the port's documented runs (ports/endojs/README.md)", async () => {
    const runTo = async (id, n) => {
      await page.evaluate((h) => { location.hash = h; }, `#/models/${id}`);
      await page.waitForFunction((m) => window.__explorer.models.id() === m && window.__explorer.models.t() === 0, id);
      await page.evaluate((k) => { for (let i = 0; i < k && !window.__explorer.models.done(); i++) window.__explorer.models.step(); }, n);
      return page.evaluate(() => window.__explorer.models.history());
    };
    const sch = await runTo("schelling", 40), s0 = sch[0], sN = sch.at(-1);
    if (s0.segregation.toFixed(3) !== "0.496" || sN.segregation.toFixed(3) !== "0.928" || s0.unhappy !== 417 || sN.unhappy !== 0 || sN.t !== 15)
      fail("models: schelling documented run", JSON.stringify({ s0, sN }));
    if (!(await page.$eval("#models-step", (b) => b.disabled))) fail("models: schelling done", "Step still enabled after the run finished");
    // a new run after a finished one must be steppable (a stale pause() once left Step disabled)
    const sug = await runTo("sugarscape", 150), gN = sug.at(-1);
    if (gN.t !== 150 || gN.population !== 241 || gN.gini.toFixed(3) !== "0.382") fail("models: sugarscape documented run", JSON.stringify(gN));
    await runTo("schelling", 40);
    await page.evaluate(() => { location.hash = "#/models/schelling?seed=7"; });
    await page.waitForFunction(() => window.__explorer.models.t() === 0);
    if (await page.$eval("#models-step", (b) => b.disabled)) fail("models: new run after a finished one", "Step disabled");
    if (await page.$eval("#models-play", (b) => b.disabled)) fail("models: new run after a finished one", "Play disabled");
    // a bare #/models/<id> keeps the current run (returning to the tab), so go back to the defaults with Reset
    await page.click("#models-reset");
    await page.waitForFunction(() => window.__explorer.models.t() === 0 && location.hash === "#/models/schelling");
  });
  await step(page, log, "models: edge settings run, and a link's out-of-range value falls back to the default", async () => {
    await page.evaluate(() => { location.hash = "#/models/dga?basic=0"; });
    await page.waitForFunction(() => window.__explorer.models.id() === "dga" && window.__explorer.models.t() === 0);
    if (!(await page.$eval("#models-error", (e) => e.hidden))) fail("models: dga basic=0", await page.$eval("#models-error", (e) => e.textContent));
    await page.evaluate(() => { for (let i = 0; i < 3; i++) window.__explorer.models.step(); });
    const h = await page.evaluate(() => window.__explorer.models.history());
    if (h.length !== 4 || h.some((r) => r.basic_share !== null)) fail("models: dga basic=0", JSON.stringify(h.at(-1)));
    await page.evaluate(() => { location.hash = "#/models/axtell?n=10000000&seed=-3"; });
    await page.waitForFunction(() => window.__explorer.models.id() === "axtell");
    const vals = await page.$$eval("#model-params select, #model-params input[type=number]", (els) => els.map((e) => e.value));
    if (vals.join() !== "1000,0") fail("models: out-of-range link", `settings ${vals.join()}, not the defaults 1000,0`);
  });
  await step(page, log, "models: the chosen model persists across tabs, and Endowments can pick one", async () => {
    await page.evaluate(() => { location.hash = "#/models/dga"; });
    await page.waitForFunction(() => window.__explorer.models.id() === "dga" && window.__explorer.models.t() === 0);
    await page.click("#models-step"); await page.click("#models-step");
    await page.click('.tabs a[data-view="endowments"]'); await page.waitForTimeout(150);
    const label = await page.$eval("#src-model-label", (e) => e.textContent);
    if (!label.includes("Sugarscape with trade")) fail("tabs: endowments names the running model", label);
    if ((await page.$eval("#from-model", (e) => e.value)) !== "dga") fail("tabs: endowments model menu", "not the running model");
    await page.click('.tabs a[data-view="models"]'); await page.waitForTimeout(150);
    const back = await page.evaluate(() => [window.__explorer.models.id(), window.__explorer.models.t(), location.hash]);
    if (back[0] !== "dga" || back[1] !== 2 || back[2] !== "#/models/dga") fail("tabs: the model persists", JSON.stringify(back));
    // Endowments starts another model when asked, and Models then shows it
    await page.click('.tabs a[data-view="endowments"]'); await page.waitForTimeout(150);
    await page.check("#src-model"); await page.selectOption("#from-model", "zi"); await page.waitForTimeout(150);
    const st = await page.$eval("#end-state", (e) => e.textContent);
    if (!st.includes("of the running model")) fail("tabs: endowments picks a model", st);
    await page.click('.tabs a[data-view="models"]'); await page.waitForTimeout(150);
    if ((await page.evaluate(() => window.__explorer.models.id())) !== "zi") fail("tabs: endowments picks a model", "Models does not show it");
  });
  await step(page, log, "models: the ZI trade table lists every trade the chart draws", async () => {
    await page.evaluate(() => { location.hash = "#/models/zi?seed=3"; });
    await page.waitForFunction(() => window.__explorer.models.id() === "zi" && window.__explorer.models.t() === 0);
    for (let i = 0; i < 4; i++) await page.click("#models-step");
    await page.click("#trades-twin summary");
    await page.waitForFunction(() => document.querySelectorAll("#trades-table tbody tr").length > 0, null, { timeout: 5000 }).catch(() => {});   // toggle fires asynchronously
    const rows = await page.$$eval("#trades-table tbody tr", (r) => r.map((x) => [...x.cells].map((c) => c.textContent)));
    const dots = await page.$$eval("#trades circle", (c) => c.length);
    const trades = await page.evaluate(() => window.__explorer.models.history().slice(1).reduce((s, h) => s + h.trades, 0));
    if (rows.length !== dots || rows.length !== trades || !rows.length) fail("models: zi trade table", `${rows.length} rows, ${dots} dots, ${trades} trades`);
    if (rows[0][0] !== "4") fail("models: zi trade table", `newest period first, got ${rows[0][0]}`);
    await page.click("#models-step");
    const after = await page.$$eval("#trades-table tbody tr", (r) => r.length);
    if (after <= rows.length) fail("models: zi trade table", "does not update while open");
    await page.click("#models-reset");
    await page.waitForFunction(() => window.__explorer.models.t() === 0);
  });
  const STEPS = { schelling: 12, sugarscape: 10, dga: 8, zi: 6, axtell: 3 };
  for (const id of Object.keys(STEPS)) {
    await step(page, log, `models: ${id} matches a Node run of the same module, inspected or not`, async () => {
      await page.evaluate((h) => { location.hash = h; }, `#/models/${id}`);
      await page.waitForFunction((m) => window.__explorer.models.id() === m && window.__explorer.models.t() === 0, id);
      const h1 = await page.$eval("#models-h", (e) => e.textContent);
      if (!h1.startsWith("Models: ")) fail(`models: ${id}`, `heading ${h1}`);
      for (const slot of ["Runs", "Hardened", "Stand-in", "Computed by this page"]) {
        if (!(await page.$eval("#models-head .status-line", (e, s) => e.textContent.includes(s), slot))) fail(`models: ${id}`, `status line lacks ${slot}`);
      }
      if ((await page.$$eval("#models-head .strip dt", (d) => d.map((x) => x.textContent))).join("|") !== "Question|What runs|How to read it|Try next") fail(`models: ${id}`, "strip rows");
      for (let i = 0; i < STEPS[id]; i++) {
        if (await page.$eval("#models-step", (b) => b.disabled)) break;
        await page.click("#models-step");
        // inspect a few agents between steps (read-only by construction; the parity check below proves it)
        const ids = await page.evaluate(() => [...document.querySelectorAll("#model-inspector code")].length);
        const alive = await page.evaluate(() => window.__explorer.models.agentIds());
        await page.fill("#model-aid", String(alive[i % alive.length])); await page.click("#model-inspect");
        void ids;
      }
      const got = JSON.stringify(await page.evaluate(() => window.__explorer.models.history()));
      const want = nodeRun(id, STEPS[id], {});
      if (got !== want) fail(`models: ${id} parity`, `browser and Node series differ (browser ${got.slice(0, 160)} … Node ${want.slice(0, 160)})`);
      const rows = await page.$$eval("#series-table tbody tr", (r) => r.length);
      if (rows !== JSON.parse(got).length) fail(`models: ${id}`, `table rows ${rows} != series ${JSON.parse(got).length}`);
      const charts = await page.$$eval("#model-series svg path", (p) => p.length);
      if (charts < ENGINES[id].series.length) fail(`models: ${id}`, "not every series is drawn");
      const insp = await page.$eval("#model-inspector", (e) => e.innerText);
      if (!insp.includes("Endowment: what this agent was granted") || !insp.includes("CapabilityError")) fail(`models: ${id} inspector`, insp.slice(0, 160));
      if (!insp.includes("not called: every draw would advance")) fail(`models: ${id} inspector`, "rng not explained as never called");
    });
  }
  await step(page, log, "models: a model agent in Endowments; reads leave the run unchanged", async () => {
    await page.evaluate(() => { location.hash = "#/models/schelling"; });
    await page.waitForFunction(() => window.__explorer.models.id() === "schelling" && window.__explorer.models.t() === 0);
    for (let i = 0; i < 3; i++) await page.click("#models-step");
    await page.fill("#model-aid", "5"); await page.click("#model-inspect");
    await page.click('#model-inspector a[href^="#/endowments?from=schelling:5"]');
    await page.waitForTimeout(200);
    const r = await lastRes();
    if (!r.text.includes('["census","rng"]') || !r.text.includes("run is not changed")) fail("models→endowments", r.text);
    for (const name of ["census", "rng", "grid"]) { await page.selectOption("#capname", name); await page.click("#reach"); }
    const log3 = await page.$$eval("#log li .res", (l) => l.slice(-3).map((x) => x.textContent));
    if (!log3[0].includes("sameOtherCounts()") || !log3[1].includes("Not called") || !log3[2].includes("CapabilityError")) fail("models→endowments reads", log3.join(" || "));
    if (!(await page.$eval("#augment", (b) => b.hidden))) fail("models→endowments", "augment offered on a model agent");
    await page.evaluate(() => { location.hash = "#/models/schelling"; }); await page.waitForTimeout(150);
    for (let i = 0; i < 4; i++) await page.click("#models-step");
    const got = JSON.stringify(await page.evaluate(() => window.__explorer.models.history()));
    if (got !== nodeRun("schelling", 7, {})) fail("models→endowments", "the run changed after Endowments reads");
  });
  await step(page, log, "models: controls, deep links, reset and redirects", async () => {
    await page.evaluate(() => { location.hash = "#/models/schelling?threshold=0.3&seed=7"; });
    await page.waitForFunction(() => window.__explorer.models.t() === 0);
    if ((await page.$eval("#p-threshold", (e) => e.value)) !== "0.3" || (await page.$eval("#p-seed", (e) => e.value)) !== "7") fail("models: deep link", "params not applied");
    if (await page.$eval("#models-reset", (b) => b.disabled)) fail("models: reset", "disabled while changed");
    await page.selectOption("#p-groups", "3");
    if (!(await page.evaluate(() => location.hash)).includes("groups=3")) fail("models: hash", "not updated after a change");
    if ((await page.$$eval("#model-legend .sw", (s) => s.length)) !== 4) fail("models: groups", "legend not 3 groups + empty");
    await page.click("#models-reset");
    if (!(await page.$eval("#models-reset", (b) => b.disabled))) fail("models: reset", "enabled at defaults");
    await page.selectOption("#model-select", "sugarscape");
    await page.waitForFunction(() => window.__explorer.models.id() === "sugarscape");
    await page.evaluate(() => { location.hash = "#/schelling"; }); await page.waitForTimeout(200);
    if (!(await page.evaluate(() => location.hash)).startsWith("#/models/schelling")) fail("redirect", "#/schelling not redirected");
    await page.evaluate(() => { location.hash = "#/endowment"; }); await page.waitForTimeout(200);
    if ((await page.evaluate(() => location.hash)) !== "#/endowments") fail("redirect", "#/endowment not redirected");
  });
  await step(page, log, "models: play and pause", async () => {
    await page.evaluate(() => { location.hash = "#/models/sugarscape"; });
    await page.waitForFunction(() => window.__explorer.models.t() === 0);
    await page.click("#models-play");
    if ((await page.$eval("#models-play", (b) => b.getAttribute("aria-pressed"))) !== "true") fail("play", "aria-pressed");
    await page.waitForTimeout(700);
    await page.click("#models-play");
    const t = await page.evaluate(() => window.__explorer.models.t());
    await page.waitForTimeout(400);
    if (!(t >= 2) || (await page.evaluate(() => window.__explorer.models.t())) !== t) fail("play/pause", `t=${t}`);
  });
  await step(page, log, "models: keyboard grid, tooltip, chart keys", async () => {
    await page.evaluate(() => { location.hash = "#/models/schelling"; });
    await page.waitForFunction(() => window.__explorer.models.t() === 0);
    await page.focus("#world");
    for (let i = 0; i < 40 && !(await page.$eval("#models-live", (e) => /Agent \d+/.test(e.textContent))); i++) await page.keyboard.press("ArrowRight");
    await page.keyboard.press("Enter");
    const live = await page.$eval("#models-live", (e) => e.textContent);
    if (!live.startsWith("Inspecting agent")) fail("grid keyboard", `Enter did not inspect (${live})`);
    const box = await (await page.$("#world")).boundingBox();
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    if (!(await page.$eval("#tooltip", (t) => !t.hidden))) fail("grid tooltip", "no tooltip on hover");
    await page.keyboard.press("Escape");
    if (!(await page.$eval("#tooltip", (t) => t.hidden))) fail("grid tooltip", "Esc did not close");
    for (let i = 0; i < 3; i++) await page.click("#models-step");
    await page.focus("#series-0"); await page.keyboard.press("End"); await page.keyboard.press("ArrowLeft");
    if (!(await page.$eval("#tooltip", (t) => !t.hidden && t.textContent.includes("step 2")))) fail("chart keys", "ArrowLeft did not move to step 2");
    if (!(await page.$eval("#models-live", (e) => e.textContent.startsWith("step 2")))) fail("chart keys", "live region not updated");
    await page.keyboard.press("Escape");
  });
  await step(page, log, "models: zi empty state and trades; axtell firm table", async () => {
    await page.evaluate(() => { location.hash = "#/models/zi"; });
    await page.waitForFunction(() => window.__explorer.models.id() === "zi" && window.__explorer.models.t() === 0);
    if (!(await page.$eval("#trades", (s) => s.textContent.includes("No trades yet")))) fail("zi", "no empty state");
    await page.click("#models-step");
    if ((await page.$$eval("#trades circle", (c) => c.length)) < 1) fail("zi", "no trade dots after a period");
    if (!(await page.$eval("#trades", (s) => s.textContent.includes("CE price")))) fail("zi", "no CE line label");
    await page.evaluate(() => { location.hash = "#/models/axtell"; });
    await page.waitForFunction(() => window.__explorer.models.id() === "axtell");
    await page.click("#models-step");
    if ((await page.$$eval("#firm-table tbody tr", (r) => r.length)) < 1) fail("axtell", "no firm rows");
  });
  // ================================================================================== 3b. Why baseAgent (explorer)
  // The catalogue is ./why-data.mjs, shared with the landing page: 42 features, 5 clusters, 9 known limits, 5 risks.
  const whyCounts = async () => page.evaluate(() => ({
    text: document.getElementById("why-count").textContent,
    cards: document.querySelectorAll("#why-cards .why-card").length,
    empty: !!document.querySelector("#why-cards .empty"),
    reset: document.getElementById("why-reset").disabled,
  }));
  const whyShown = (c) => Number((/Showing (\d+) of/.exec(c.text) || [])[1]);
  await step(page, log, "why (explorer): defaults", async () => {
    await page.evaluate(() => { location.hash = "#/why"; }); await page.waitForTimeout(150);
    if (!(await visible(page, "#view-why"))) fail("why (explorer): defaults", "view not shown");
    const c = await whyCounts();
    if (whyShown(c) !== 42 || c.cards !== 42) fail("why (explorer): defaults", `count ${c.text} / cards ${c.cards} != 42`);
    if (!c.reset) fail("why (explorer): defaults", "Reset enabled at defaults");
    const n = await page.evaluate(() => [document.querySelectorAll("#why-fm-list .why-fm-btn").length,
      document.querySelectorAll("#why-res-body tr").length, document.querySelectorAll("#why-op-risks li").length]);
    if (n.join() !== "5,9,5") fail("why (explorer): defaults", `failure modes / limits / risks = ${n.join(" / ")}, expected 5 / 9 / 5`);
  });
  await step(page, log, "why (explorer): filters, empty state, reset", async () => {
    await page.fill("#why-q", "WASM"); await page.waitForTimeout(80);
    let c = await whyCounts();
    if (!(whyShown(c) > 0 && whyShown(c) < 42) || c.cards !== whyShown(c)) fail("why (explorer): search", `WASM -> ${c.text}, ${c.cards} cards`);
    if (c.reset) fail("why (explorer): search", "Reset disabled with a search");
    await page.fill("#why-q", "no-such-feature-zz"); await page.waitForTimeout(80);
    c = await whyCounts();
    if (whyShown(c) !== 0 || !c.empty) fail("why (explorer): empty state", `${c.text}; empty message ${c.empty}`);
    await page.click("#why-reset"); await page.waitForTimeout(80);
    c = await whyCounts();
    if (whyShown(c) !== 42 || !c.reset || (await page.inputValue("#why-q")) !== "") fail("why (explorer): reset", `after Reset: ${c.text}, Reset disabled ${c.reset}`);
    await page.selectOption("#why-dom-sel", "D-3"); await page.waitForTimeout(80);
    const d3 = whyShown(await whyCounts());
    const dom = await page.$$eval("#why-cards .why-dom-tag", (e) => e.map((x) => x.textContent.slice(0, 3)));
    if (!(d3 > 0 && d3 < 42) || dom.some((d) => d !== "D-3")) fail("why (explorer): domain", `D-3 -> ${d3}; tags ${[...new Set(dom)]}`);
    await page.click("#why-reset");
    await page.selectOption("#why-cluster-sel", "C-2"); await page.waitForTimeout(80);
    const c2 = whyShown(await whyCounts());
    if (!(c2 > 0 && c2 < 42)) fail("why (explorer): cluster", `C-2 -> ${c2}`);
    await page.click("#why-reset");
    for (const cb of await page.$$('#why-tiers input[name="why-tier"]')) await cb.uncheck();
    c = await whyCounts();
    if (whyShown(c) !== 0 || !c.empty) fail("why (explorer): tiers", `all tiers off -> ${c.text}`);
    await page.click("#why-reset");
  });
  await step(page, log, "why (explorer): each failure mode shows its own cluster", async () => {
    const seen = new Set();
    for (const id of ["C-1", "C-2", "C-3", "C-4", "C-5"]) {
      await page.click(`#why-fm-list [data-cluster="${id}"]`); await page.waitForTimeout(40);
      const h = await page.$eval("#why-cluster-detail h4", (e) => e.textContent);
      if (!h.startsWith(id + ":")) fail("why (explorer): cluster", `${id} shows "${h}"`);
      const hits = await page.$$eval("#why-res-body tr.why-res-hit", (r) => r.length);
      if (hits < 1) fail("why (explorer): cluster", `${id} highlights no known limit`);
      seen.add(h);
    }
    if (seen.size !== 5) fail("why (explorer): cluster", "clusters repeat");
  });
  await step(page, log, "why (explorer): every link resolves", async () => {
    const hrefs = [...new Set(await page.$$eval("#view-why a[href^='#/']", (as) => as.map((a) => a.getAttribute("href"))))];
    const mods = new Map(ref.modules.map((m) => [m.module, new Set(m.symbols.map((x) => x.name))]));
    for (const h of hrefs) {
      const [seg, mod, name] = h.slice(2).split("?")[0].split("/").map(decodeURIComponent);
      if (seg === "api") {
        if (!mod) continue;   // the API browser itself
        if (!mods.has(mod) || (name && !mods.get(mod).has(name))) fail("why (explorer): links", `${h}: no such public name`);
      } else if (!["endowments", "models", "manuscripts", "bus", "why"].includes(seg)) fail("why (explorer): links", `${h}: no such view`);
      if (seg === "models") {
        await page.evaluate((x) => { location.hash = x; }, h); await page.waitForTimeout(150);
        if (!(await visible(page, "#view-models"))) fail("why (explorer): links", `${h}: Models did not open`);
        await page.evaluate(() => { location.hash = "#/why"; }); await page.waitForTimeout(100);
      }
    }
    if (hrefs.length < 20) fail("why (explorer): links", `only ${hrefs.length} distinct links`);
    // the shared catalogue: every API action names a public module or symbol, every view action a real view
    const data = await import(pathToFileURL(path.join(SITE, "explorer/why-data.mjs")).href);
    const names = new Set([...mods.keys(), ...[...mods.values()].flatMap((x) => [...x])]);
    const views = new Set(["api", "endowments", "models", "bus", "why", "overview", "manuscripts"]);
    for (const x of [...data.FEATURES, ...data.CLUSTERS]) for (const a of x.actions) {
      if (a.kind === "api" && !names.has(a.value)) fail("why: catalogue", `${x.id}: API action "${a.value}" is not a public name`);
      if (a.kind === "view" && !views.has(a.value)) fail("why: catalogue", `${x.id}: no view "${a.value}"`);
    }
  });
  await step(page, log, "why (explorer): deep link selects cluster and domain", async () => {
    await page.evaluate(() => { location.hash = "#/why?cluster=C-3&domain=D-5"; }); await page.waitForTimeout(150);
    const h = await page.$eval("#why-cluster-detail h4", (e) => e.textContent);
    const d = await page.inputValue("#why-dom-sel");
    if (!h.startsWith("C-3:") || d !== "D-5") fail("why (explorer): deep link", `cluster "${h}", domain "${d}"`);
    await page.click("#why-reset");
  });
  // ================================================================================== 3c. Manuscripts (explorer)
  await step(page, log, "manuscripts (explorer): cards and links resolve", async () => {
    await page.evaluate(() => { location.hash = "#/manuscripts"; }); await page.waitForTimeout(150);
    if (!(await visible(page, "#view-manuscripts"))) fail("manuscripts", "view not shown");
    const want = (ref.manuscripts || []).length;
    const cards = await page.$$eval("#manuscripts-list .ms-card", (c) => c.map((x) => x.id));
    if (want < 1 || cards.length !== want) fail("manuscripts", `${cards.length} cards for ${want} registered manuscripts`);
    const hrefs = await page.$$eval("#manuscripts-list .ms-actions a", (as) => as.map((a) => a.href));
    if (hrefs.length < want) fail("manuscripts", `only ${hrefs.length} reader/PDF/TeX links`);
    for (const h of hrefs) {
      const r = await page.request.get(h);
      if (r.status() !== 200) fail("manuscripts: links", `${h} -> ${r.status()}`);
    }
  });
  await step(page, log, "manuscripts (explorer): deep link and unknown slug", async () => {
    const slug = (ref.manuscripts || [])[0]?.slug;
    await page.evaluate((s) => { location.hash = `#/manuscripts/${s}`; }, slug); await page.waitForTimeout(150);
    if (!(await page.$(`#ms-${slug}.is-target`))) fail("manuscripts: deep link", `#ms-${slug} not marked as the target`);
    await page.evaluate(() => { location.hash = "#/manuscripts/no-such-paper-zz"; }); await page.waitForTimeout(150);
    const alert = await page.$eval("#manuscripts-alert", (a) => (a.hidden ? "" : a.textContent));
    if (!alert.includes("no-such-paper-zz")) fail("manuscripts: unknown slug", `alert "${alert}"`);
  });
  await step(page, log, "every nav view opens with its heading", async () => {
    const views = await page.$$eval("nav a[data-view]", (as) => as.map((a) => a.dataset.view));
    if (views.join() !== "api,endowments,models,manuscripts,bus,why") fail("nav", `views ${views.join()}`);
    for (const v of views) {
      await page.evaluate((x) => { location.hash = `#/${x}`; }, v); await page.waitForTimeout(150);
      if (!(await visible(page, `#view-${v}`))) fail("nav", `#view-${v} not shown for #/${v}`);
      const h2 = await page.$eval(`#view-${v}`, (s) => s.querySelector("h2")?.textContent.trim() || "");
      if (!h2) fail("nav", `#view-${v} has no h2`);
    }
  });
  await step(page, log, "theme toggle", async () => {
    for (const [expected, nextLabel] of [["dark", "Switch to light mode"], ["light", "Switch to dark mode"]]) {
      await page.click("#theme");
      const attr = await page.evaluate(() => document.documentElement.getAttribute("data-theme"));
      const label = await page.$eval("#theme", (b) => b.getAttribute("aria-label"));
      if (attr !== expected) fail("theme", `toggle expected data-theme=${expected}, got ${attr}`);
      if (label !== nextLabel) fail("theme", `toggle expected aria-label=${nextLabel}, got ${label}`);
    }
  });
  if (AXE) for (const v of ["api", "endowments", "models/schelling", "models/dga", "models/zi", "models/axtell", "manuscripts", "bus", "why"]) {
    await page.evaluate((h) => { location.hash = h; }, `#/${v}`); await page.waitForTimeout(250);
    if (v === "endowments") { await page.check("#src-sandbox"); await page.click("#construct"); await page.click("#reach"); }
    if (v.startsWith("models/")) { await page.click("#models-step"); await page.waitForTimeout(150); }
    await axe(page, `axe light ${v}`);
  }
  drain("explorer end", log);
  await ctx0.close();

  // ================================================================================== 4b. unhardened fallback
  {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    const pg = await ctx.newPage();
    const errs = [];
    pg.on("pageerror", (e) => errs.push(e.message));
    await pg.route("**/explorer/ses.umd.js", (r) => r.fulfill({ status: 200, contentType: "text/javascript", body: "/* SES withheld by the test */" }));
    await pg.goto(`${EXPLORER}#/models/schelling`, { waitUntil: "load" });
    await pg.waitForFunction(() => window.__explorer?.models?.t() === 0, null, { timeout: 10000 }).catch(() => errs.push("models did not start"));
    const realm = await pg.evaluate(() => window.__explorer?.realm());
    const hardened = await pg.$eval("#models-head .status-line", (e) => e.textContent).catch(() => "");
    if (!String(realm).startsWith("SES lockdown failed")) fail("fallback", `realm ${realm}`);
    if (!hardened.includes("Hardened no:")) fail("fallback", "status line does not say the page is unhardened");
    errs.forEach((m) => fail("fallback", m));
    await ctx.close();
    steps.push("unhardened fallback");
  }

  // ================================================================================== 5. reflow, dark, axe dark
  for (const [width, scheme] of [[320, "light"], [400, "light"], [1280, "light"], [400, "dark"], [1280, "dark"]]) {
    for (const v of ["api", "api/augment.sealed/sealed_backend", "endowments", "models/schelling", "models/dga", "models/zi", "models/axtell", "manuscripts", "bus", "why"]) {
      const o = await open(browser, `${EXPLORER}#/${v}`, { width, scheme });
      if (v.startsWith("models/")) await o.page.waitForFunction(() => window.__explorer?.models?.t() === 0);
      const where = `${scheme} ${width}px #/${v}`;
      await overflow(o.page, where);
      if (scheme === "dark") {
        const bg = await o.page.evaluate(() => getComputedStyle(document.body).backgroundColor);
        if (bg !== "rgb(18, 18, 17)") fail(where, `dark background not applied (${bg})`);
        if (AXE && width === 1280 && !v.startsWith("api/")) await axe(o.page, `axe dark ${v}`);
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
    // the landing page routes with #/<view>[...]: such a link needs a #view-<view> section, not an anchor
    const route = l.hash?.startsWith("/") ? "view-" + decodeURIComponent(l.hash).slice(1).split(/[/?]/)[0] : null;
    if (route && !anchorsOf.get(l.to).has(route)) fail("doc links", `${l.from} -> ${l.to}#${l.hash}: no #${route} view`);
    else if (l.hash && !route && !anchorsOf.get(l.to).has(decodeURIComponent(l.hash))) fail("doc links", `${l.from} -> ${l.to}#${l.hash}: no such anchor`);
  }
  steps.push(`docs: ${seen.size} pages, ${linkChecks.length} links`);

  // ================================================================================== 7. the user-facing entry pages
  // The home page answers what / who / how on its first screen; the who-is-it-for page has a route per audience; all
  // three pages pass axe (light and dark) and reflow at 320 px.
  // (the explorer page is closed by now, so these steps open their own pages)
  const entryStep = async (name, fn) => { try { await fn(); } catch (e) { fail(name, "threw: " + e.message.split("\n")[0]); } steps.push(name); };
  for (const p of ["", "who-is-it-for/", "faq/"]) if (!seen.has(BASE + p)) fail("entry pages", `${p || "/"} not reached from the home page`);
  await entryStep("home: the first screen answers what, who and how", async () => {
    const o = await open(browser, BASE, { width: 1280 });
    const r = await o.page.evaluate(() => {
      const fold = window.innerHeight;
      // MkDocs pages put headings in <article>; the landing app (the site root) in its Overview view
      const hs = [...document.querySelectorAll("article h1, article h2, #view-overview h1, #view-overview h2")].map((h) => ({ t: h.textContent.trim(), y: h.getBoundingClientRect().top }));
      return { hs, fold };
    });
    await o.ctx.close();
    const above = r.hs.filter((h) => h.y < r.fold).map((h) => h.t.toLowerCase());
    if (!above.some((t) => t.includes("who"))) fail("home: first screen", `no "who" heading above the fold: ${JSON.stringify(above)}`);
    if (!above.some((t) => t.includes("use"))) fail("home: first screen", `no "use it" heading above the fold: ${JSON.stringify(above)}`);
  });
  await entryStep("home: the who-it's-for jump lands on the role paths", async () => {
    const o = await open(browser, BASE, { width: 1280 });
    const btn = await o.page.$('[data-scroll-to="sec-who-is"]');
    if (!btn) { fail("home: who jump", "no jump to the role paths"); await o.ctx.close(); return; }
    const before = await o.page.evaluate(() => location.hash);
    await btn.click(); await o.page.waitForTimeout(700);
    const r = await o.page.evaluate(() => ({ focus: document.activeElement?.id, hash: location.hash,
      top: document.getElementById("who-is-h").getBoundingClientRect().top, overview: !document.getElementById("view-overview").hidden }));
    if (r.focus !== "who-is-h" || r.hash !== before || !r.overview || r.top < 0 || r.top > 450) fail("home: who jump", JSON.stringify(r));
    drain("home: who jump", o.log); await o.ctx.close();
  });
  await entryStep("who-is-it-for: one route per audience, and a when-not section", async () => {
    const o = await open(browser, BASE + "who-is-it-for/");
    const ids = await o.page.$$eval("[id]", (e) => e.map((x) => x.id));
    await o.ctx.close();
    for (const id of ["abm-modellers", "llm-experiments", "ztree", "security", "contributing", "when-not"])
      if (!ids.includes(id)) fail("who-is-it-for", `no #${id} section`);
  });
  for (const p of ["", "who-is-it-for/", "faq/"]) {
    for (const [scheme, width] of [["light", 320], ["light", 400], ["dark", 400], ["light", 1280], ["dark", 1280]]) {
      const where = `entry ${p || "/"} ${scheme} ${width}`;
      const o = await open(browser, BASE + p, { width, scheme });
      await overflow(o.page, where);
      if (width === 1280) await axe(o.page, `axe ${where}`);
      if (width === 1280 && scheme === "light") {        // keyboard: the first Tab reaches the skip link, and focus shows
        await o.page.keyboard.press("Tab");
        const f = await o.page.evaluate(() => { const a = document.activeElement; const cs = a && getComputedStyle(a);
          return { skip: !!a?.matches(".md-skip, .skip"), outline: cs ? parseFloat(cs.outlineWidth) || 0 : 0, shadow: cs?.boxShadow || "none" }; });
        if (!f.skip) fail(where, "the first Tab does not reach the skip link");
        if (f.outline < 2 && f.shadow === "none") fail(where, `the focused skip link shows no visible focus (${JSON.stringify(f)})`);
      }
      await o.ctx.close();
      steps.push(where);
    }
  }

  // ================================================================================== 8. Why baseAgent (landing page)
  // The site root's Why workbench: three sub-tabs over the catalogue shared with the explorer (docs_src/explorer/why-data.mjs).
  {
    const o = await open(browser, BASE + "#/why");
    const pg = o.page;
    const W = "why (landing)";
    const count = async () => pg.$eval("#why-count", (e) => e.textContent);
    const shownOf = async () => Number((/^(\d+) of 42/.exec(await count()) || [])[1]);
    const sub = async (t) => { await pg.click(`#why-st-${t}`); await pg.waitForTimeout(200); };
    await step(pg, o.log, `${W}: opens from a deep link`, async () => {
      if (!(await visible(pg, "#view-why"))) fail(W, "#/why did not open the view");
      const n = await pg.$$eval("#why-fm-list [role=tab]", (e) => e.length);
      if (n !== 5) fail(W, `${n} failure modes, expected 5`);
    });
    await step(pg, o.log, `${W}: failure modes select their cluster`, async () => {
      for (const id of ["C-1", "C-2", "C-3", "C-4", "C-5"]) {
        await pg.click(`#why-tab-${id}`); await pg.waitForTimeout(40);
        const h = await pg.$eval("#why-cluster-detail h3", (e) => e.textContent);
        if (!h.startsWith(id + ":")) fail(W, `${id} shows "${h}"`);
      }
      await pg.focus("#why-tab-C-5"); await pg.keyboard.press("ArrowDown");
      const f = await pg.evaluate(() => document.activeElement?.id);
      if (f === "why-tab-C-5") fail(W, "arrow keys do not move between failure modes");
    });
    await step(pg, o.log, `${W}: catalogue filters, empty state, reset`, async () => {
      await sub("catalog");
      if ((await shownOf()) !== 42) fail(W, `defaults: ${await count()}`);
      if (!(await pg.$eval("#why-reset", (b) => b.disabled))) fail(W, "Reset enabled at defaults");
      const rows = async () => pg.$$eval("#why-index-list [data-fid]", (e) => e.length);
      if ((await rows()) !== 42) fail(W, `${await rows()} feature rows at defaults`);
      await pg.fill("#why-q", "WASM"); await pg.waitForTimeout(80);
      const w = await shownOf();
      if (!(w > 0 && w < 42) || (await rows()) !== w) fail(W, `WASM -> ${await count()}, ${await rows()} rows`);
      await pg.fill("#why-q", "no-such-feature-zz"); await pg.waitForTimeout(80);
      if ((await shownOf()) !== 0 || !(await pg.$eval("#why-index-list", (e) => e.innerText)).includes("No matching")) fail(W, "no empty state");
      await pg.click("#why-reset"); await pg.waitForTimeout(80);
      if ((await shownOf()) !== 42 || !(await pg.$eval("#why-reset", (b) => b.disabled))) fail(W, `after Reset: ${await count()}`);
      await pg.selectOption("#why-dom-sel", "D-6"); await pg.waitForTimeout(80);
      const d = await shownOf(); if (!(d > 0 && d < 42)) fail(W, `D-6 -> ${await count()}`);
      await pg.click("#why-reset");
      await pg.click('#why-tiers [data-tier="Public / SemVer"]'); await pg.waitForTimeout(80);
      const t = await shownOf(); if (!(t > 0 && t < 42)) fail(W, `Public tier off -> ${await count()}`);
      await pg.click("#why-reset");
    });
    await step(pg, o.log, `${W}: every feature's API action finds its name`, async () => {
      const fids = await pg.$$eval("#why-index-list [data-fid]", (e) => e.map((x) => x.dataset.fid));
      for (const fid of fids) {
        await pg.evaluate((q) => { location.hash = q; }, `#/why?feature=${fid}`); await pg.waitForTimeout(60);
        const acts = await pg.$$eval('#why-feat-detail [data-why-kind="api"]', (b) => b.map((x) => x.dataset.whyAct));
        for (const a of acts) {
          await pg.click(`#why-feat-detail [data-why-kind="api"][data-why-act="${a}"]`); await pg.waitForTimeout(60);
          const hit = await pg.evaluate((q) => [...document.querySelectorAll("#api-list .mono")].some((e) => e.textContent === q) ||
            [...document.querySelectorAll("#api-list .mod-hdr")].some((e) => e.textContent.startsWith(q + " (")), a);
          if (!(await visible(pg, "#view-api")) || !hit) fail(W, `${fid}: API action "${a}" finds nothing`);
          await pg.evaluate((q) => { location.hash = q; }, `#/why?feature=${fid}`); await pg.waitForTimeout(60);
        }
      }
      if (fids.length !== 42) fail(W, `${fids.length} features listed`);
    });
    await step(pg, o.log, `${W}: known boundary and its filter`, async () => {
      await pg.evaluate(() => { location.hash = "#/why?tab=ceiling"; }); await pg.waitForTimeout(150);
      const n = await pg.$$eval("#why-res-list > [id^='why-res-R-']", (e) => e.length);
      const r = await pg.$$eval("#why-op-risks > li", (e) => e.length);
      if (n !== 9 || r !== 5) fail(W, `${n} known limits / ${r} risks, expected 9 / 5`);
      const btn = await pg.$$("#why-ceil-filters button");
      if (btn.length !== 6) fail(W, `${btn.length} ceiling filters, expected All + 5`);
      await btn[2]?.click(); await pg.waitForTimeout(80);
      const f = await pg.$$eval("#why-res-list > [id^='why-res-R-']", (e) => e.length);
      if (!(f > 0 && f < 9)) fail(W, `filtered ceiling shows ${f}`);
    });
    await step(pg, o.log, `${W}: deep links`, async () => {
      for (const [q, tab] of [["cluster=C-2", "modes"], ["feature=F-33", "catalog"], ["residual=R-6", "ceiling"], ["domain=D-6", "catalog"], ["tab=ceiling", "ceiling"]]) {
        const d = await open(browser, BASE + "#/why?" + q);
        const sel = await d.page.$eval("#why-subtabs [aria-selected=true]", (b) => b.dataset.subtab).catch(() => null);
        if (!(await visible(d.page, "#view-why")) || sel !== tab) fail(W, `#/why?${q} opened sub-tab ${sel}, expected ${tab}`);
        drain(`${W}: deep link ${q}`, d.log); await d.ctx.close();
      }
    });
    drain(W, o.log); await o.ctx.close();
    for (const [scheme, width] of [["light", 320], ["light", 400], ["dark", 400], ["light", 1280], ["dark", 1280]]) {
      const v = await open(browser, BASE + "#/why", { width, scheme });
      for (const t of ["modes", "catalog", "ceiling"]) {
        await v.page.click(`#why-st-${t}`); await v.page.waitForTimeout(250);   // past the tab's 120 ms transition
        const where = `${W} ${scheme} ${width} ${t}`;
        await overflow(v.page, where);
        if (width === 1280) await axe(v.page, `axe ${where}`);
        steps.push(where);
      }
      drain(`${W} ${scheme} ${width}`, v.log); await textInvariants(v.page, `${W} ${scheme} ${width}`); await v.ctx.close();
    }
  }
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
