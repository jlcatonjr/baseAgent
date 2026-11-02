#!/usr/bin/env node
// End-to-end test of the analytics pages over HTTP (house method: .claude/skills/d3-explorer/references/playwright-e2e.md).
// Serves analytics/ (or --root DIR, a mutated copy) on 127.0.0.1 and opens each page on the fixtures.
//
// Fails (exit 1) on: a console error or warning, a page error, a failed request, an HTTP response >= 400, a request to
// any other host; no declared <link rel=icon>; an error status; a chart with neither marks nor an empty state; a table
// twin with no rows; visible "NaN", "undefined", "Infinity" or "[object"; a control that throws or changes nothing;
// a tooltip that doesn't open on hover or focus or close on Esc; a CSV button that downloads nothing; horizontal
// overflow at 320, 400 or 1280 px; any axe-core violation, light and dark (when AXE_PATH is set; reported as skipped
// otherwise). Also fails if a page renders a number the fixture doesn't contain where the test checks one.
//
// Usage:   node analytics/tests/e2e.mjs [--root DIR] [--report FILE] [--only replay,ensemble,...]
// Env:     PLAYWRIGHT_MODULE (default: resolve "playwright", then ../../../node_modules/playwright from the repository)
//          AXE_PATH          path to axe.min.js
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { spawn, spawnSync } from "node:child_process";
import os from "node:os";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const flag = (k, d) => { const i = args.indexOf("--" + k); return i < 0 ? d : args[i + 1]; };
const ROOT = path.resolve(flag("root", path.resolve(HERE, "..")));
const REPORT = flag("report", null);
const ONLY = flag("only", null)?.split(",") ?? null;
const require = createRequire(import.meta.url);
function loadPlaywright() {
  const repo = path.resolve(HERE, "../..");
  for (const t of [process.env.PLAYWRIGHT_MODULE, "playwright", path.resolve(repo, "../node_modules/playwright"),
    path.resolve(repo, "../../../../node_modules/playwright")].filter(Boolean)) {
    try { return require(t); } catch { /* next */ }
  }
  console.error("playwright not found; set PLAYWRIGHT_MODULE");
  process.exit(2);
}
const { chromium } = loadPlaywright();
const AXE = process.env.AXE_PATH && fs.existsSync(process.env.AXE_PATH) ? fs.readFileSync(process.env.AXE_PATH, "utf8") : null;

const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml", ".csv": "text/csv" };
const server = http.createServer((req, res) => {
  const rel = decodeURIComponent(new URL(req.url, "http://x").pathname);
  if (rel === "/__test__/axe.js" && AXE) {   // served from the page's own origin, so the pages' CSP (script-src 'self') allows it
    res.writeHead(200, { "content-type": "text/javascript; charset=utf-8" });
    return res.end(AXE);
  }
  const p = path.join(ROOT, rel);
  if (!p.startsWith(ROOT + path.sep) && p !== ROOT) { res.writeHead(403); return res.end(); }
  let f = p;
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, "index.html");
  if (!fs.existsSync(f)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "content-type": TYPES[path.extname(f)] ?? "application/octet-stream" });
  fs.createReadStream(f).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const BASE = `http://127.0.0.1:${server.address().port}`;

// The results pages need the read-only results server (python -m baseagent.analytics.results serve), on a temporary
// registry with two roots: the fixtures' results-root and the plain schelling-sweep batch.
const REPO = path.resolve(HERE, "../..");
const PY = process.env.PYTHON || "python3";
const REG = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "analytics-reg-")), "roots.json");
const penv = { ...process.env, BASEAGENT_RESULTS_REGISTRY: REG };
for (const [dir, label] of [["fixtures/results-root", "examples"], ["fixtures/schelling-sweep", "sweep"]]) {
  const r = spawnSync(PY, ["-m", "baseagent.analytics.results", "roots", "add", path.join(ROOT, dir), "--label", label], { cwd: REPO, env: penv, encoding: "utf8" });
  if (r.status !== 0) { console.error(r.stderr); process.exit(2); }
}
const rserver = spawn(PY, ["-m", "baseagent.analytics.results", "serve", "--port", "0", "--app-dir", ROOT], { cwd: REPO, env: penv });
const RBASE = await new Promise((resolve, reject) => {
  let buf = "";
  rserver.stdout.on("data", (d) => { buf += d; const m = buf.match(/http:\/\/127\.0\.0\.1:(\d+)/); if (m) resolve(`http://127.0.0.1:${m[1]}`); });
  rserver.on("exit", (c) => reject(new Error(`results server exited ${c}`)));
  setTimeout(() => reject(new Error("results server did not start")), 15000);
});

const results = [];
const failures = [];
function check(page, name, ok, detail = "") {
  results.push({ page, name, ok, detail });
  if (!ok) failures.push(`${page}: ${name}${detail ? ` (${detail})` : ""}`);
}

const MAN = "../fixtures/schelling-sweep/manifest.json";
const fixture = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/schelling-sweep/manifest.json"), "utf8"));
const PAGES = {
  hub: { url: "index.html", results: true },
  replay: { url: `replay/index.html?manifest=${MAN}` },
  "replay-file": { url: "replay/index.html?trace=../fixtures/schelling-sweep/runs/r01/trace.json" },
  "replay-hostile": { url: "replay/index.html?trace=../fixtures/hostile.trace.json" },
  results: { url: "results/index.html", results: true },
  run: { url: `run/index.html?manifest=${MAN}&run=r09` },
  families: { url: `families/index.html?${fixture.configs.slice(0, 3).map((c) => `f=${encodeURIComponent(`${MAN}|${c.config_id}`)}`).join("&")}` },
  ensemble: { url: `ensemble/index.html?manifest=${MAN}` },
  accounting: { url: `accounting/index.html?manifest=${MAN}` },
  compare: { url: "compare/index.html?analysis=../fixtures/example.analysis.json" },
};

const BUDGETS = JSON.parse(fs.readFileSync(path.join(HERE, "budgets.json"), "utf8")).pages;
// More budgets, one file per contributor (tests/budgets.d/*.json, {"pages": {...}}); a page budgeted twice stops the run.
const BDIR = path.join(HERE, "budgets.d");
if (fs.existsSync(BDIR)) for (const f of fs.readdirSync(BDIR).filter((x) => x.endsWith(".json")).sort()) {
  for (const [k, v] of Object.entries(JSON.parse(fs.readFileSync(path.join(BDIR, f), "utf8")).pages)) {
    if (BUDGETS[k]) { console.error(`budget for ${k} given twice (${f})`); process.exit(2); }
    BUDGETS[k] = v;
  }
}
const INVENTORY = {};

const browser = await chromium.launch();

async function openPage(name, width = 1280) {
  const ctx = await browser.newContext({ viewport: { width, height: 900 }, acceptDownloads: true });
  const page = await ctx.newPage();
  const errors = [];
  page.on("console", (m) => { if (["error", "warning"].includes(m.type())) errors.push(`console ${m.type()}: ${m.text()}`); });
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("requestfailed", (r) => errors.push(`requestfailed: ${r.url()}`));
  page.on("response", (r) => { if (r.status() >= 400) errors.push(`HTTP ${r.status()}: ${r.url()}`); });
  const base = PAGES[name].results ? RBASE : BASE;
  page.on("request", (r) => { if (!r.url().startsWith(base) && !r.url().startsWith("blob:") && !r.url().startsWith("data:")) errors.push(`external request: ${r.url()}`); });
  await page.goto(`${base}/${PAGES[name].url}`);
  try {
    await page.waitForLoadState("networkidle", { timeout: 15000 });
  } catch {
    errors.push("the page never settled: a request was still open after 15 s");
  }
  await page.waitForTimeout(300);
  return { ctx, page, errors };
}

async function common(name, page) {
  check(name, "declares an icon", (await page.locator('link[rel="icon"]').count()) === 1);
  if (name !== "hub") {
    const kind = await page.getAttribute("#status", "data-kind");
    check(name, "status is not an error", kind !== "error", await page.textContent("#status"));
  }
  const text = await page.evaluate(() => document.body.innerText);
  // whole words, so a real field name such as n_llm_undefined is not mistaken for a rendering fault
  for (const bad of ["NaN", "undefined", "Infinity"]) check(name, `no visible "${bad}"`, !new RegExp(`(^|[^A-Za-z0-9_])${bad}([^A-Za-z0-9_]|$)`).test(text));
  check(name, 'no visible "[object"', !text.includes("[object"));
  const charts = await page.$$eval(".chart", (cs) => cs.filter((c) => c.offsetParent !== null).map((c) => ({
    marks: c.querySelectorAll("path, circle, rect, line").length, empty: !!c.querySelector(".empty-state") })));
  check(name, "every visible chart has marks or an empty state", charts.every((c) => c.marks > 0 || c.empty), JSON.stringify(charts));
  const twins = await page.$$eval("details.twin", (ds) => ds.map((d) => d.querySelectorAll("tbody tr").length));
  check(name, "every table twin has rows", twins.every((n) => n > 0), JSON.stringify(twins));
  // UX-001 (navigation round 1): one site nav, Overview then two labelled lists, and at most one link marked current
  // (the page itself, or Results as the section an experiment view lies in).
  const groups = await page.$$eval("header.app nav ul[aria-labelledby]", (uls) => uls.map((u) => document.getElementById(u.getAttribute("aria-labelledby"))?.textContent ?? ""));
  check(name, "the nav groups: Browse, Open a file", JSON.stringify(groups) === JSON.stringify(["Browse", "Open a file"]), JSON.stringify(groups));
  check(name, "one site nav, with at most one current link", (await page.locator("header nav").count()) === 1 &&
    (await page.locator("header.app nav a[aria-current]").count()) <= 1);
  // UX-002/003/025: a page opened by link on an experiment shows where it is, and every view link keeps the data.
  if (/[?&]manifest=/.test(PAGES[name].url) && !PAGES[name].url.startsWith("results/")) {
    check(name, "the breadcrumb shows where the page is", await page.locator("#crumbs").isVisible() &&
      (await page.locator('#crumbs [aria-current="page"]').count()) === 1);
    const hrefs = await page.$$eval("#exp-nav a", (as) => as.map((a) => a.getAttribute("href")));
    check(name, "every view of this experiment keeps the open data", hrefs.length >= 3 && hrefs.every((h) => /[?&](manifest|f)=/.test(h) || h.includes("results/index.html#")), JSON.stringify(hrefs));
    check(name, "this view is marked current among the experiment's views", (await page.locator('#exp-nav a[aria-current="page"]').count()) === 1);
  }
  await labelInName(name, page);
  // UX-010: a status line names what is open, never its path.
  const st = (await page.locator("#status").count()) ? await page.textContent("#status") : "";
  check(name, "the status line gives no path", !/manifest\.json|\.\.\/|api\/file/.test(st), st);
  // UX-015: a data page says what is open, its releases and its code. Results shows it once an experiment is open.
  // UX-103: the code is said as what it is (a code identity, a commit, or unknown); UX-107: the data is named, never
  // given as a path.
  if (name !== "hub" && !PAGES[name].url.startsWith("results/")) {
    const line = (await page.locator("#data-line").isVisible()) ? (await page.textContent("#data-line")) : "";
    check(name, "the Data line names the data, its releases and its code", /^Data: .+ · (no release|releases? .+) · (code identity|commit|code unknown)( .+)?$/.test(line), line);
    const what = line.replace(/^Data: /, "").split(" · ")[0];
    check(name, "the Data line names the data, not its path", what !== "" && !what.includes("/") && !/manifest\.json$/.test(what), what);
  }
  // UX-101: the hidden attribute always hides (no CSS rule shows a hidden control as a dead one), and no visible select
  // offers nothing to choose.
  const shown = await page.$$eval("[hidden]", (es) => es.filter((e) => getComputedStyle(e).display !== "none").map((e) => e.id || e.tagName));
  check(name, "every element with the hidden attribute is not displayed", shown.length === 0, JSON.stringify(shown));
  const empty = await page.$$eval("select", (ss) => ss.filter((s) => s.offsetParent !== null && s.options.length === 0).map((s) => s.id));
  check(name, "no visible select is empty", empty.length === 0, JSON.stringify(empty));
  // Path calls to action (tmp/by-week/2026-W44/paths-cta/path-map.md §4): one primary step at most; no call-to-action
  // styling among the tabs, the crumbs or the nav, and the current tab never filled like a primary (G4); every link in
  // <main> that moves the reader along a path looks like a step (a button or a row action), and only links inside
  // prose, navigation, the table of contents or a chart may stay plain.
  const cta = await page.evaluate(() => {
    const vis = (e) => { const s = getComputedStyle(e), r = e.getBoundingClientRect(); return s.display !== "none" && s.visibility !== "hidden" && r.width > 0 && r.height > 0; };
    const primaries = [...document.querySelectorAll("main .cta.primary, main a.primary")].filter(vis).length;
    const inNav = [...document.querySelectorAll("#exp-nav .cta, #crumbs .cta, header .cta, .toc .cta")].length;
    const cur = document.querySelector('#exp-nav a[aria-current="page"]');
    // the current tab against a primary step's own computed fill (UX-269: a hex token never equals an rgb() value)
    const probe = document.createElement("a"); probe.className = "cta primary"; probe.hidden = false; document.body.append(probe);
    const fill = getComputedStyle(probe).backgroundColor; probe.remove();
    const filled = cur ? getComputedStyle(cur).backgroundColor === fill : false;
    // links that may stay plain: inside sentences, navigation and the examples catalogue (UX-277: not every list or nav)
    const PROSE = "p, dd, figcaption, .notice, #crumbs, #exp-nav, .toc, details.more, svg, summary, label, .status, [role=alert], [role=note]";
    const plain = [...document.querySelectorAll("main a[href]")].filter(vis)
      .filter((a) => !a.matches(".cta, .row-action, a.primary") && !a.closest(PROSE)).map((a) => (a.textContent || "").trim().slice(0, 30));
    return { primaries, inNav, filled, plain };
  });
  check(name, "at most one primary step", cta.primaries <= 1, `${cta.primaries}`);
  check(name, "tabs, crumbs and nav carry no call-to-action styling", cta.inNav === 0 && !cta.filled);
  check(name, "every path link looks like a step (a button or a row action)", cta.plain.length === 0, JSON.stringify(cta.plain.slice(0, 5)));
  // Report 07 P0: a choice budget per page (controls a keyboard can reach, and those in the first screen), held in
  // budgets.json as a ratchet: it may only go down. BUDGETS_RECORD=<file> writes the counts instead of checking them.
  const inv = await page.evaluate(() => {
    const vis = (e) => { const s = getComputedStyle(e), r = e.getBoundingClientRect(); return s.display !== "none" && s.visibility !== "hidden" && r.width > 0 && r.height > 0; };
    // a[href] a keyboard can reach: a chart's marks that are links (UX-256) rove, so only the one with tabindex 0 counts
    const all = [...document.querySelectorAll('a[href]:not([tabindex="-1"]), button, select, input, textarea, summary, [tabindex="0"]')].filter(vis);
    return { controls: all.length, aboveFold: all.filter((e) => e.getBoundingClientRect().top < innerHeight).length };
  });
  INVENTORY[name] = inv;
  if (!process.env.BUDGETS_RECORD) {
    const b = BUDGETS[name];
    check(name, "has a choice budget", !!b);
    if (b) check(name, "within its choice budget", inv.controls <= b.controls && inv.aboveFold <= b.aboveFold, `${JSON.stringify(inv)} > ${JSON.stringify(b)}`);
  }
}

// UX-026/043a: WCAG 2.5.3 label in name: wherever a visible link or button has an aria-label and visible text, the name
// contains the text (decorative arrows aside). Called on load, and again by page tests after they reveal more controls.
async function labelInName(name, page) {
  const misnamed = await page.$$eval("a[aria-label], button[aria-label]", (es) => es.filter((e) => e.offsetParent !== null).map((e) => {
    const norm = (s) => s.replace(/\s+/g, " ").trim().toLowerCase();
    const seen = e.innerText ?? e.textContent ?? "";   // an SVG <a> (a chart mark that is a link) has no innerText
    // the words, not decorative arrows, on both sides alike (a run id like LS-A_confirmatory_500001 keeps its "_")
    const words = (s) => norm(s.replace(/[^\p{L}\p{N}\s:.,'_-]/gu, ""));
    const shown = words(seen);
    return shown && !words(e.getAttribute("aria-label")).includes(shown) ? `${seen} / ${e.getAttribute("aria-label")}` : null;
  }).filter(Boolean));
  check(name, "every accessible name contains the visible label", misnamed.length === 0, JSON.stringify(misnamed));
}

async function tooltipWorks(name, page, selector) {
  const mark = page.locator(selector).first();
  if (!(await mark.count())) return check(name, `tooltip mark ${selector} exists`, false);
  await mark.hover({ force: true });
  await page.waitForTimeout(100);
  const shown = await page.locator("#tooltip").isVisible();
  await page.keyboard.press("Escape");
  const hidden = !(await page.locator("#tooltip").isVisible());
  await page.mouse.move(0, 0);
  await mark.focus();
  await page.waitForTimeout(100);
  const onFocus = await page.locator("#tooltip").isVisible();
  const active = await page.evaluate(() => `${document.activeElement?.tagName}.${document.activeElement?.getAttribute("class")}`);
  await page.keyboard.press("Escape");
  check(name, "tooltip opens on hover and focus and closes on Esc", shown && hidden && onFocus, `${shown} ${hidden} ${onFocus} focus=${active}`);
}

async function csvWorks(name, page) {
  const det = page.locator("details.twin").first();
  if (!(await det.count())) return;
  await det.locator("summary").click();
  const [dl] = await Promise.all([page.waitForEvent("download", { timeout: 5000 }).catch(() => null), det.locator("button").click()]);
  const body = dl ? fs.readFileSync(await dl.path(), "utf8") : "";
  check(name, "CSV download has a header and rows", body.split("\n").filter(Boolean).length >= 2, dl ? dl.suggestedFilename() : "no download");
}

async function setTheme(page, want) {
  for (let i = 0; i < 3; i++) {
    const t = await page.evaluate(() => document.documentElement.getAttribute("data-theme"));
    if (t === want) return;
    await page.click("#theme");
  }
}

async function axe(name, page) {
  if (!AXE) return check(name, "axe (skipped: AXE_PATH not set)", true);
  // served from the page's own origin (whichever server it is on), so the pages' CSP (script-src 'self') allows it
  await page.route("**/__test__/axe.js", (r) => r.fulfill({ body: AXE, contentType: "text/javascript" }));
  await page.addScriptTag({ url: "/__test__/axe.js" });
  for (const theme of ["light", "dark"]) {
    await setTheme(page, theme);
    await page.waitForTimeout(150);
    await page.$$eval("details.twin", (ds) => ds.forEach((d) => { d.open = true; }));
    const r = await page.evaluate(async () => (await window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] })).violations
      .map((v) => `${v.id}: ${v.nodes.length} (${v.nodes.slice(0, 2).map((n) => n.target.join(" ")).join("; ")})`));
    check(name, `axe ${theme}: no violations`, r.length === 0, r.join(" | "));
  }
}

async function overflow(name) {
  for (const w of [320, 400, 1280]) {
    const { ctx, page, errors } = await openPage(name, w);
    const o = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    check(name, `no horizontal overflow at ${w}px`, o <= 0, `${o}px`);
    if (w === 400) {
      // UX-105: the tick labels of every dot-and-interval chart stay apart at a phone's width.
      const clash = await page.$$eval("svg.dot-interval", (svgs) => svgs.filter((s) => s.getBoundingClientRect().width > 0).flatMap((s, si) => {
        const r = [...s.querySelectorAll(".axis .tick text")].map((t) => t.getBoundingClientRect()).filter((b) => b.width > 0).sort((a, b) => a.left - b.left);
        return r.slice(1).flatMap((b, i) => (b.left < r[i].right ? [`chart ${si}: ${Math.round(r[i].right - b.left)}px`] : []));
      }));
      check(name, "dot-and-interval tick labels don't overlap at 400px", clash.length === 0, clash.join("; "));
    }
    check(name, `no errors at ${w}px`, errors.length === 0, errors.join(" | "));
    await ctx.close();
  }
}

const TESTS = {
  async hub(page) {
    const links = await page.$$eval("main a", (as) => as.map((a) => a.getAttribute("href")));
    check("hub", "offers the three routes: Results, the examples, your own files", (await page.locator("main .route").count()) === 3 &&
      (await page.locator('a.primary[href="results/index.html"]').count()) === 1);
    check("hub", "links every view", ["run/", "ensemble/", "accounting/", "replay/", "compare/", "conformance/", "families/"].every((p) => links.some((l) => l.startsWith(p))));
    check("hub", "the market example is among the examples", (await page.locator('section[aria-labelledby="r-examples"] a[href*="cda-market"]').count()) >= 1);
    check("hub", "says whether the results server is running", (await page.textContent("#server")).includes("results server is running with 2 registered folders"), await page.textContent("#server"));
    const words = await page.$$eval("main dt", (d) => d.map((x) => x.textContent));
    check("hub", "defines the words the pages use", ["Experiment", "Setting", "Family", "Run", "Censored"].every((w) => words.includes(w)), JSON.stringify(words));
  },
  async replay(page) {
    const runs0 = fixture.runs.filter((r) => r.config_index === 0);
    check("replay", "one grid per traced seed", (await page.locator("#grids canvas").count()) === runs0.length);
    const before = await page.textContent("#tick-label");
    await page.click("#fwd");
    check("replay", "Step forward moves the tick", (await page.textContent("#tick-label")) !== before);
    await page.click("#back");
    check("replay", "Step back returns", (await page.textContent("#tick-label")) === before);
    await page.click("#play");
    await page.waitForTimeout(700);
    await page.click("#play");
    check("replay", "Play advances and Pause stops", (await page.textContent("#tick-label")) !== before && (await page.textContent("#play")) === "Play");
    const opts = await page.$$eval("#config option", (os) => os.map((o) => o.value));
    for (const [i, v] of opts.entries()) {
      await page.selectOption("#config", v);
      await page.waitForTimeout(250);
      const cfg = fixture.configs[i];
      const traced = fixture.runs.filter((r) => r.config_id === cfg.config_id && r.files.trace).length;
      const grids = await page.locator("#grids canvas").count();
      check("replay", `configuration ${i}: ${traced} grids`, grids === traced, `${grids}`);
      if (!traced) check("replay", `configuration ${i}: says why there is nothing to replay`, (await page.textContent("#notices")).includes("saved no trace"));   // UX-260 wording
    }
    await page.selectOption("#config", opts[0]);
    await page.waitForTimeout(250);
    for (const s of await page.$$eval("#series option", (os) => os.map((o) => o.value))) {
      await page.selectOption("#series", s);
      check("replay", `series ${s} draws`, (await page.locator("#series-chart path[data-line]").count()) >= 1);
    }
    await tooltipWorks("replay", page, "#series-chart circle.mark");
  },
  async "replay-file"(page) {
    check("replay-file", "one grid", (await page.locator("#grids canvas").count()) === 1);
    check("replay-file", "warns that a lone trace has no run record", (await page.textContent("#notices")).includes("no run record"));
  },
  async "replay-hostile"(page) {
    // The external-request listener fails the page if the url() colour is fetched; also check the swatch fell back.
    const bg = await page.$$eval("#legend .sw", (s) => s.map((e) => e.style.background));
    check("replay-hostile", "a url() colour is replaced by the fallback", bg.length === 2 && !bg.some((b) => b.includes("url")), JSON.stringify(bg));
  },
  async results(page) {
    const roots = await page.$$eval("#root option", (os) => os.map((o) => o.textContent));
    check("results", "lists both registered folders", JSON.stringify(roots) === JSON.stringify(["examples", "sweep"]), JSON.stringify(roots));
    check("results", "finds every experiment in the selected folder", (await page.locator("#experiments tbody tr").count()) === 4);
    await page.selectOption("#root", { label: "sweep" });
    await page.waitForTimeout(400);
    check("results", "switching folders lists that folder's experiment", (await page.locator("#experiments tbody tr").count()) === 1 &&
      (await page.textContent("#status")).startsWith("sweep"));
    await page.goto(`${RBASE}/results/index.html`);   // no folder in the address: the remembered one
    await page.waitForTimeout(500);
    check("results", "the chosen folder is remembered for this viewer", (await page.$eval("#root", (s) => s.selectedOptions[0].textContent)) === "sweep");
    check("results", "a choice differing from the registry's default is noted", (await page.textContent("#root-notices")).includes("New viewers start in"));
    await page.selectOption("#root", { label: "examples" });
    await page.waitForTimeout(400);
    await page.fill("#filter", "density");
    check("results", "the filter narrows the list", (await page.locator("#experiments tbody tr").count()) === 1);
    await page.fill("#filter", "");
    await page.getByRole("link", { name: "Interrupted example" }).click();
    await page.waitForTimeout(300);
    check("results", "an unfinished experiment says so", (await page.textContent("#detail-notices")).includes("no manifest"));
    await page.reload();
    await page.waitForTimeout(600);
    check("results", "a reload keeps the open experiment", (await page.textContent("header h1")) === "Interrupted example");
    await page.goBack();   // across the reload
    await page.waitForTimeout(400);
    check("results", "Back from an experiment returns to the list", await page.isVisible("#list-view") && !(await page.isVisible("#detail")));
    await page.getByRole("link", { name: "Threshold sweep" }).click();
    await page.waitForTimeout(500);
    await page.goBack();   // within the page: the hash routing alone
    await page.waitForTimeout(400);
    check("results", "Back from an experiment returns to the list", await page.isVisible("#list-view") && !(await page.isVisible("#detail")));
    await page.getByRole("link", { name: "Threshold sweep" }).click();
    await page.waitForTimeout(500);
    await labelInName("results", page);
    check("results", "an open experiment replaces the list and takes focus", !(await page.isVisible("#list-view")) &&
      (await page.evaluate(() => document.activeElement?.id)) === "detail-h");
    const man = await page.$eval("#families tbody th a", (a) => new URL(a.href).searchParams.get("manifest"));
    const views = await page.$$eval("#exp-nav a", (as) => as.map((a) => a.href));
    check("results", "every view of the open experiment carries its manifest", views.length >= 4 &&
      views.filter((h) => !h.includes("results/index.html")).every((h) => decodeURIComponent(h).includes(man)), JSON.stringify(views));
    check("results", "an experiment lists its families and runs", (await page.locator("#families tbody tr").count()) === 2 &&
      (await page.locator("#runs tbody tr").count()) === 6);
    await page.selectOption("#run-family", { index: 1 });
    check("results", "the runs list filters by family", (await page.locator("#runs tbody tr").count()) === 3);
    await page.locator("#families input[type=checkbox]").nth(0).check();
    check("results", "ticking a family announces it", (await page.textContent("#basket-status")).startsWith("Added") && (await page.textContent("#basket-empty")).includes("choose at least one more"));
    check("results", "the comparison tray sits under the families", await page.isVisible("#basket-panel"));
    // UX-029/043b: an experiment whose manifest can't be read says so where the reader is looking.
    await page.route("**/api/file/**/manifest.json", (r) => r.fulfill({ status: 200, contentType: "application/json", body: "{" }));
    await page.locator("#crumbs a", { hasText: "folder examples" }).click();   // the folder crumb is the way back
    await page.waitForTimeout(300);
    await page.getByRole("link", { name: "Density sweep" }).click();
    await page.waitForTimeout(500);
    check("results", "an experiment that can't be opened shows the error in its view", await page.isVisible('#detail [role="alert"]') &&
      (await page.textContent("#detail-status")).startsWith("Could not open Density sweep"), await page.textContent("#detail-status"));
    await page.unroute("**/api/file/**/manifest.json");
    await page.locator('#detail-next a.cta.primary[data-step="back"]').click();   // unreadable: the way back is the primary
    await page.waitForTimeout(300);
    await page.getByRole("link", { name: "Density sweep" }).click();
    await page.waitForTimeout(500);
    await page.locator("#families input[type=checkbox]").nth(1).check();
    check("results", "the comparison basket spans experiments", (await page.locator("#basket li").count()) === 2 && await page.isVisible("#compare-link"));
    await page.click("#compare-link");
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(800);
    check("results", "the basket opens the families page with both", (await page.textContent("#status")).includes("2 families from 2 experiments"));
    const labels = await page.$$eval("#family-list tbody tr td:first-child", (t) => t.map((x) => x.textContent));
    check("results", "a cross-experiment comparison says the code can't be confirmed identical", (await page.textContent("#notices")).includes("can't be confirmed identical"));
    const csv = await page.$$eval("#est-twin thead th", (h) => h.map((x) => x.textContent));
    check("results", "exported means name their experiment folder, setting id and commit", ["experiment folder", "setting id", "commit"].every((c) => csv.includes(c)), JSON.stringify(csv));
    check("results", "cross-experiment labels name every parameter that differs", labels.every((l) => /threshold=/.test(l) && /density=/.test(l)), JSON.stringify(labels));
    await page.goto(`${RBASE}/families/index.html`);   // from the nav: no families in the address
    await page.waitForTimeout(500);
    check("results", "Compare families opened from the nav offers the chosen families", (await page.locator("#chosen a.primary", { hasText: /^Compare these 2 families$/ }).count()) === 1 &&   // not just any primary (the empty state has one)
      (await page.textContent('header nav a[data-nav="compare-families"]')).includes("(2)"));
    await page.goBack();   // to the comparison
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(500);
    await page.goBack();   // to the experiment on Results
    await page.waitForTimeout(500);
    await page.click("#clear-basket");
  },
  async run(page) {
    const rec = await page.textContent("#record");
    check("run", "shows the run's status and reason", rec.includes("censored") && rec.includes("step limit"));
    const reps = fixture.declaration.reporters.filter((r) => r.level === "model").length;
    check("run", "one chart per model-level reporter", (await page.locator("#series figure").count()) === reps, String(reps));
    const widths = await page.$$eval("#series svg", (s) => s.map((x) => x.getBoundingClientRect().width));
    check("run", "the charts are drawn at their grid width", Math.max(...widths) - Math.min(...widths) < 2, JSON.stringify(widths));
    await tooltipWorks("run", page, "#series circle.mark");
    await page.selectOption("#run-config", "0804acdd8dd7e682");
    await page.waitForTimeout(200);
    await page.selectOption("#run", "r13");
    await page.waitForTimeout(300);
    check("run", "a failed run says why", (await page.textContent("#notices")).includes("IndexError"));
    await page.selectOption("#run-config", "26424a9dceadbcb0");
    await page.waitForTimeout(200);
    await page.selectOption("#run", "r01");
  },
  async families(page) {
    check("families", "three families loaded", (await page.locator("#family-list tbody tr").count()) === 3);
    // UX-028/043c: three of the experiment's families: the page doesn't claim to show all of them, and keeps its own nav marker.
    check("families", "a partial comparison marks no experiment tab current", fixture.configs.length > 3 &&
      (await page.locator('#exp-nav a[aria-current]').count()) === 0);
    check("families", "the site nav marks Compare families", (await page.getAttribute('header nav a[data-nav="compare-families"]', "aria-current")) === "page");
    check("families", "each family links to One family", (await page.locator('#family-list tbody a[href*="ensemble/index.html"]').count()) === 3);
    const done = fixture.configs.slice(0, 3).map((c) => fixture.runs.filter((r) => r.config_id === c.config_id && r.status === "completed").length);
    check("families", "a mean for each family with completed runs, none for the others", (await page.locator("#est g.row > circle").count()) === done.filter((k) => k > 0).length, JSON.stringify(done));
    check("families", "a difference for each other family with completed runs", (await page.locator("#diff circle").count()) === done.slice(1).filter((k) => k > 0).length);
    const before = await page.textContent("#diff-cap");
    await page.selectOption("#ref", "1");
    check("families", "changing the reference changes the differences", (await page.textContent("#diff-cap")) !== before);
    check("families", "says it is descriptive", (await page.textContent("#diff-cap")).includes("no correction for making several comparisons"));
    const cens = fixture.runs.filter((r) => r.config_id === fixture.configs[2].config_id && r.status === "completed").length;
    const n = await page.$$eval("#est-twin tbody tr", (rs) => rs.map((r) => Number(r.children[7].textContent)));
    check("families", "means use completed runs only", n[2] === cens, JSON.stringify(n));
    await tooltipWorks("families", page, "#diff circle");
  },
  async ensemble(page) {
    const opts = await page.$$eval("#config option", (os) => os.map((o) => o.value));
    for (const v of opts) {
      await page.selectOption("#config", v);
      for (const rep of await page.$$eval("#reporter option", (os) => os.map((o) => o.value))) {
        await page.selectOption("#reporter", rep);
        for (const st of ["final", "window"]) {
          await page.selectOption("#stat", st);
          const twin = await page.$$eval("#dist-twin tbody tr", (r) => r.length);
          const cfg = fixture.configs.find((c) => c.config_id === v);
          const nonFailed = fixture.runs.filter((r) => r.config_id === cfg.config_id && r.status !== "failed").length;
          check("ensemble", `config ${cfg.config_index} ${rep} ${st}: one row per run that did not fail`, twin === nonFailed, `${twin} vs ${nonFailed}`);
        }
      }
    }
    await page.selectOption("#config", opts[0]);
    await page.selectOption("#reporter", "segregation");
    await page.selectOption("#stat", "final");
    const fixtureFinal = fixture.runs.filter((r) => r.config_index === 0).map((r) => r.outputs.segregation);
    const shown = await page.$$eval("#dist-twin tbody tr", (rs) => rs.map((r) => Number(r.children[3].textContent)));
    check("ensemble", "final values match the run records' outputs", shown.length === fixtureFinal.length &&
      shown.every((v, i) => Math.abs(v - fixtureFinal[i]) < 1e-3), `${shown} vs ${fixtureFinal}`);
    await page.fill("#warmup", "3");
    check("ensemble", "a warm-up is drawn", (await page.textContent("#traj")).includes("warm-up"));
    await page.selectOption("#band", "25");
    check("ensemble", "the band choice reaches the caption", (await page.textContent("#traj-cap")).includes("25th"));
    const cens = fixture.configs.find((c) => fixture.runs.some((r) => r.config_id === c.config_id && r.status === "censored"));
    await page.selectOption("#config", cens.config_id);
    check("ensemble", "censored runs are flagged", (await page.textContent("#notices")).includes("censored"));
    const failed = fixture.configs.find((c) => fixture.runs.some((r) => r.config_id === c.config_id && r.status === "failed"));
    await page.selectOption("#config", failed.config_id);
    check("ensemble", "a configuration whose runs all failed says so", (await page.textContent("#notices")).includes("failed") &&
      (await page.locator("#traj .empty-state").count()) === 1);
    await page.selectOption("#config", opts[0]);
    await tooltipWorks("ensemble", page, "#dist a.run");
  },
  async accounting(page) {
    const counts = { completed: 0, censored: 0, failed: 0 };
    fixture.runs.forEach((r) => counts[r.status]++);
    const kv = await page.textContent("#summary");
    check("accounting", "counts match the runs", kv.includes(`Failed${counts.failed}`) && kv.includes(`Censored${counts.censored}`), kv);
    for (const f of ["failed", "censored", "completed", "all"]) {
      await page.selectOption("#filter", f);
      const n = await page.$$eval("#runs > .table-wrap tbody tr", (r) => r.length);
      check("accounting", `filter ${f} lists ${f === "all" ? fixture.runs.length : counts[f]} runs`, n === (f === "all" ? fixture.runs.length : counts[f]), `${n}`);
    }
    for (const w of ["both", "failed", "censored"]) {
      await page.selectOption("#which", w);
      const rows = await page.$$eval("#rates-twin tbody tr", (rs) => rs.map((r) => Number(r.children[2].textContent)));
      const want = fixture.configs.map((c) => fixture.runs.filter((r) => r.config_id === c.config_id && (w === "both" ? r.status !== "completed" : r.status === w)).length);
      check("accounting", `rates (${w}) count the right runs per configuration`, JSON.stringify(rows) === JSON.stringify(want), `${rows} vs ${want}`);
    }
    const reasons = await page.textContent("#reasons");
    check("accounting", "the failure's exception type is listed", reasons.includes("IndexError"));
    check("accounting", "says there are no LLM calls", (await page.textContent("#augmented")).includes("no LLM calls"));
    await tooltipWorks("accounting", page, "#rates circle");
  },
  async compare(page) {
    const fx = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/example.analysis.json"), "utf8"));
    check("compare", "says the file is synthetic", (await page.textContent("#notices")).includes("Synthetic"));
    check("compare", "flags the comparison declared after the data", (await page.textContent("#notices")).includes("declared after the data"));
    const heads = await page.$$eval("#bands h2", (hs) => hs.map((h) => h.textContent));
    check("compare", "primary and secondary bands are separate", JSON.stringify(heads) === JSON.stringify(["Primary", "Secondary"]), JSON.stringify(heads));
    const dots = await page.locator("#bands circle").count();
    check("compare", "one dot per comparison with an estimate", dots === fx.comparisons.filter((c) => c.estimate !== null).length, `${dots}`);
    const text = await page.textContent("#bands");
    for (const c of fx.comparisons.filter((c) => c.verdict)) check("compare", `prints the file's label "${c.verdict}"`, text.includes(c.verdict));
    check("compare", "prints no label the file lacks", !/equivalent|not shown|adds/.test(text));
    await tooltipWorks("compare", page, "#bands circle");
  },
};

// Page modules (metaplan W0): each file in tests/pages/ exports `register(ctx)` returning {pages, tests}, so lanes add
// their pages' checks without editing this file. ctx gives the shared helpers and fixtures.
const PAGE_DIR = path.join(HERE, "pages");
if (fs.existsSync(PAGE_DIR)) {
  const ctx = { check, tooltipWorks, csvWorks, fixture, MAN, ROOT, fs, path, registry: REG, PY, REPO };
  for (const f of fs.readdirSync(PAGE_DIR).filter((x) => x.endsWith(".mjs")).sort()) {
    const mod = await import(new URL(`pages/${f}`, import.meta.url));
    const { pages = {}, tests = {} } = await mod.register(ctx);
    for (const k of Object.keys(pages)) if (PAGES[k]) { console.error(`page ${k} defined twice (${f})`); process.exit(2); }
    Object.assign(PAGES, pages);
    Object.assign(TESTS, tests);
  }
}

for (const name of Object.keys(PAGES)) {
  if (ONLY && !ONLY.includes(name)) continue;
  const { ctx, page, errors } = await openPage(name);
  try {
    await common(name, page);
    await TESTS[name](page);
    if (name !== "hub") await csvWorks(name, page);
    await axe(name, page);
  } catch (e) {
    check(name, "the test ran", false, e.message);
  }
  check(name, "no console, page or network errors", errors.length === 0, errors.join(" | "));
  await ctx.close();
  await overflow(name);
}

await browser.close();
if (process.env.BUDGETS_RECORD) fs.writeFileSync(process.env.BUDGETS_RECORD, JSON.stringify(INVENTORY, null, 1));
server.close();
rserver.kill();
const passed = results.filter((r) => r.ok).length;
const summary = { verdict: failures.length ? "FAIL" : "PASS", checks: results.length, passed, failures, axe: AXE ? "run" : "skipped" };
if (REPORT) fs.writeFileSync(REPORT, JSON.stringify({ ...summary, results }, null, 1));
console.log(JSON.stringify(summary, null, 1));
process.exit(failures.length ? 1 : 0);
