#!/usr/bin/env node
// The "paths" suite (R17): the walkthrough journeys of the path investigation
// (Projects/VisualizationAndTrace/garden-research/evidence/scripts/), turned from logs into assertions. Slow, and not
// part of the default e2e run.
//
// It starts everything it needs, each on port 0, and reads only synthetic fixtures:
//   * a results server (python -m baseagent.analytics.results serve) on a temporary registry holding the fixture roots
//     examples (results-root), versions-chain (results-versions), schelling-sweep, market (cda-market),
//     llm-accounting (augmented-synthetic) and trend-sweep (when that fixture exists);
//   * for the server-state journeys: a results server on an empty registry, one on a registry naming a folder that has
//     since been removed, and a plain static server (no results server at all);
//   * the bad-input files and folders (wrong schema, not JSON, a tampered batch, a folder with no manifest), written to
//     a temporary folder at run time.
//
// Each journey is a list of steps; after each step it asserts the page's end state (h1, breadcrumb contents, the
// current tab, the status line where it matters) and that the step raised no console error or warning, page error,
// failed request, HTTP response >= 400 or request to another host. The only allowances are the documented ones: the
// 404 for api/roots when no results server answers (UX-237, R15b), and the 404 of a manifest that a bad address names.
// Assertions prefer roles, landmarks and "contains" over exact strings, so wording changes don't break them.
//
// Usage:   node analytics/tests/paths/paths.mjs [--root DIR] [--shots DIR] [--report FILE] [--only P2,P10,...]
// Env:     PLAYWRIGHT_MODULE (as e2e.mjs), PYTHON (default python3)
// Exit:    0 when every assertion holds, 1 on any failure, 2 when the harness itself can't start.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { createRequire } from "node:module";
import { spawn, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const flag = (k, d) => { const i = args.indexOf("--" + k); return i < 0 ? d : args[i + 1]; };
const REPO = path.resolve(HERE, "../../..");
const APP = path.resolve(flag("root", path.resolve(HERE, "../..")));   // analytics/, or a mutated copy (as e2e.mjs --root)
const FX = path.join(APP, "fixtures");
const SHOTS = flag("shots", null);
const REPORT = flag("report", null);
const ONLY = flag("only", null)?.split(",") ?? null;
const PY = process.env.PYTHON || "python3";
if (SHOTS) fs.mkdirSync(SHOTS, { recursive: true });

const require = createRequire(import.meta.url);
function loadPlaywright() {
  for (const t of [process.env.PLAYWRIGHT_MODULE, "playwright", path.resolve(REPO, "../node_modules/playwright"),
    path.resolve(REPO, "../../../../node_modules/playwright")].filter(Boolean)) {
    try { return require(t); } catch { /* next */ }
  }
  console.error("playwright not found; set PLAYWRIGHT_MODULE");
  process.exit(2);
}
const { chromium } = loadPlaywright();

// -- servers ---------------------------------------------------------------------------------------------------------
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), "analytics-paths-"));
const children = [];
const closers = [];

function staticServer() {   // analytics/ as plain files: no api/, as when no results server runs
  const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml", ".csv": "text/csv" };
  const server = http.createServer((req, res) => {
    const rel = decodeURIComponent(new URL(req.url, "http://x").pathname);
    const p = path.join(APP, rel);
    if (!p.startsWith(APP + path.sep) && p !== APP) { res.writeHead(403); return res.end(); }
    let f = p;
    if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, "index.html");
    if (!fs.existsSync(f)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { "content-type": TYPES[path.extname(f)] ?? "application/octet-stream" });
    fs.createReadStream(f).pipe(res);
  });
  return new Promise((r) => server.listen(0, "127.0.0.1", () => { closers.push(() => server.close()); r(`http://127.0.0.1:${server.address().port}`); }));
}

function registry(name, roots) {   // roots: [[folder, label]]; returns the registry file
  const reg = path.join(TMP, `${name}.roots.json`);
  for (const [dir, label] of roots) {
    const r = spawnSync(PY, ["-m", "baseagent.analytics.results", "roots", "add", dir, "--label", label],
      { cwd: REPO, env: { ...process.env, BASEAGENT_RESULTS_REGISTRY: reg }, encoding: "utf8" });
    if (r.status !== 0) { console.error(`registry ${name}: ${r.stderr}`); process.exit(2); }
  }
  return reg;
}

function resultsServer(reg) {
  const child = spawn(PY, ["-m", "baseagent.analytics.results", "serve", "--port", "0", "--app-dir", APP],
    { cwd: REPO, env: { ...process.env, BASEAGENT_RESULTS_REGISTRY: reg } });
  children.push(child);
  return new Promise((resolve, reject) => {
    let buf = "";
    child.stdout.on("data", (d) => { buf += d; const m = buf.match(/http:\/\/127\.0\.0\.1:(\d+)/); if (m) resolve(`http://127.0.0.1:${m[1]}`); });
    child.stderr.on("data", (d) => { buf += d; });
    child.on("exit", (c) => reject(new Error(`results server exited ${c}: ${buf}`)));
    setTimeout(() => reject(new Error("results server did not start")), 15000);
  });
}

const ROOTS = [["results-root", "examples"], ["results-versions", "versions-chain"], ["schelling-sweep", "schelling-sweep"],
  ["cda-market", "market"], ["augmented-synthetic", "llm-accounting"], ["trend-sweep", "trend-sweep"]]
  .filter(([d]) => fs.existsSync(path.join(FX, d)));
let B, EMPTY, MISSING, PLAIN;
try {
  B = await resultsServer(registry("main", ROOTS.map(([d, l]) => [path.join(FX, d), l])));
  // an empty registry: one folder added and removed again, so the file exists and lists nothing
  const once = path.join(TMP, "once"); fs.mkdirSync(once);
  const emptyReg = registry("empty", [[once, "once"]]);
  spawnSync(PY, ["-m", "baseagent.analytics.results", "roots", "remove", "once"], { cwd: REPO, env: { ...process.env, BASEAGENT_RESULTS_REGISTRY: emptyReg } });
  EMPTY = await resultsServer(emptyReg);
  // a registry naming a folder that was removed after it was added
  const gone = path.join(TMP, "gone"); fs.mkdirSync(gone);
  const goneReg = registry("missing", [[gone, "gone"]]);
  fs.rmSync(gone, { recursive: true });
  MISSING = await resultsServer(goneReg);
  PLAIN = await staticServer();
} catch (e) {
  console.error(`could not start the servers: ${e.message}`);
  for (const c of children) c.kill();
  process.exit(2);
}
const RID = Object.fromEntries((await (await fetch(`${B}/api/roots`)).json()).roots.map((r) => [r.label, r.id]));

// -- bad inputs, generated in the temporary folder ------------------------------------------------------------------------
const BAD = path.join(TMP, "bad");
fs.mkdirSync(BAD);
fs.writeFileSync(path.join(BAD, "wrong-schema.json"), JSON.stringify({ schema: "something-else/v9", comparisons: [] }));
fs.writeFileSync(path.join(BAD, "not-json.json"), "this is { not JSON\n");
const BASELINE = fs.readdirSync(path.join(FX, "results-versions/experiments")).find((d) => d.endsWith("-baseline"));
const BASELINE_DIR = path.join(FX, "results-versions/experiments", BASELINE);
fs.cpSync(BASELINE_DIR, path.join(BAD, "tampered"), { recursive: true });
{ // change one recorded value in a model table, so its sha256 no longer matches the manifest's
  const runs = path.join(BAD, "tampered/runs");
  const table = fs.readdirSync(runs).map((r) => path.join(runs, r, "model.table.json")).find((f) => fs.existsSync(f));
  const t = fs.readFileSync(table, "utf8");
  fs.writeFileSync(table, t.replace(/(\d)(\D*)$/, (m, d, rest) => `${(Number(d) + 1) % 10}${rest}`));
}
fs.mkdirSync(path.join(BAD, "no-manifest"));
fs.writeFileSync(path.join(BAD, "no-manifest/notes.txt"), "a folder with no manifest.json\n");

// -- the journey harness ----------------------------------------------------------------------------------------------
const browser = await chromium.launch();
const results = [];
const failures = [];
const journeys = [];
let checks = 0;

function rx(s) { return s instanceof RegExp ? s : new RegExp(String(s).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "i"); }

async function journey(id, title, fn, { width = 1280, height = 900, scheme = "light", base = B, allow = [] } = {}) {
  if (ONLY && !ONLY.includes(id)) return;
  const ctx = await browser.newContext({ viewport: { width, height }, colorScheme: scheme, acceptDownloads: true });
  const page = await ctx.newPage();
  const errors = [];
  const origin = new URL(base).origin;
  page.on("console", (m) => { if (["error", "warning"].includes(m.type())) errors.push(`console ${m.type()}: ${m.text()} @ ${m.location()?.url ?? ""}`); });
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("requestfailed", (r) => { if (!/net::ERR_ABORTED/.test(r.failure()?.errorText ?? "")) errors.push(`requestfailed: ${r.url()} ${r.failure()?.errorText ?? ""}`); });
  page.on("response", (r) => { if (r.status() >= 400) errors.push(`HTTP ${r.status()}: ${r.url()}`); });
  page.on("request", (r) => { const u = r.url(); if (!u.startsWith(origin) && !u.startsWith("blob:") && !u.startsWith("data:")) errors.push(`external request: ${u}`); });
  const J = { id, title, width, scheme, steps: [] };
  journeys.push(J);
  let n = 0;
  const go = (u) => page.goto(base + "/" + u.replace(/^\//, ""));

  // One step: run the action, let the page settle, then assert `want` and that the step raised no unallowed error.
  // want: h1 (contains), crumbs (array, each contained), noCrumbs, tab (the current view of the experiment; null: none),
  //       site (the current link in the site nav), status (contains), main (contains), url (contains), allow (error
  //       patterns allowed in this step only), and check (async page => [ok, detail] or a list of them).
  const step = async (label, action, want = {}) => {
    n++;
    const before = errors.length;
    let failed = null;
    try {
      if (action) await action(page);
      await page.waitForLoadState("networkidle", { timeout: 10000 }).catch(() => {});
      await page.waitForTimeout(300);
    } catch (e) { failed = e.message.split("\n")[0]; }
    const d = await page.evaluate(() => {
      const vis = (e) => { if (!e) return false; const s = getComputedStyle(e), r = e.getBoundingClientRect(); return s.display !== "none" && s.visibility !== "hidden" && r.width > 0 && r.height > 0; };
      const t = (s) => { const e = document.querySelector(s); return vis(e) ? e.innerText.trim().replace(/\s+/g, " ") : ""; };
      return { url: location.href, h1: t("h1"), crumbs: t("#crumbs"),
        tab: (() => { const a = document.querySelector('#exp-nav [aria-current="page"]'); return vis(a) ? a.textContent.trim() : null; })(),
        site: [...document.querySelectorAll("header nav a[aria-current]")].map((a) => a.textContent.trim()).join(","),
        status: [...document.querySelectorAll('[role="status"], [role="alert"], .status')].filter(vis).map((e) => e.innerText.trim()).join(" | ").replace(/\s+/g, " "),
        main: (document.querySelector("main")?.innerText ?? "").replace(/\s+/g, " "),
        hscroll: document.documentElement.scrollWidth > innerWidth + 1 };
    }).catch((e) => ({ url: page.url(), h1: "", crumbs: "", tab: null, site: "", status: "", main: "", hscroll: false, evalError: e.message }));
    const S = { n, label, failed, url: d.url.replace(origin + "/", ""), h1: d.h1, crumbs: d.crumbs, tab: d.tab, site: d.site,
      status: d.status.slice(0, 200), errors: [], checks: [] };
    const ok = (name, cond, detail = "") => {
      checks++;
      S.checks.push({ name, ok: !!cond });
      results.push({ journey: id, step: n, label, name, ok: !!cond, detail });
      if (!cond) failures.push(`${id} step ${n} (${label}): ${name}${detail ? ` [${detail}]` : ""}`);
    };
    ok("the step's action ran", !failed, failed ?? "");
    if (want.h1 !== undefined) ok(`h1 contains "${want.h1}"`, rx(want.h1).test(d.h1), d.h1);
    for (const c of want.crumbs ?? []) ok(`breadcrumb contains "${c}"`, rx(c).test(d.crumbs), d.crumbs);
    for (const c of want.notCrumbs ?? []) ok(`breadcrumb lacks "${c}"`, !rx(c).test(d.crumbs), d.crumbs);
    if (want.noCrumbs) ok("no breadcrumb shown", d.crumbs === "", d.crumbs);
    if (want.tab !== undefined) ok(want.tab === null ? "no experiment view marked current" : `current view is "${want.tab}"`,
      want.tab === null ? d.tab === null : d.tab !== null && rx(want.tab).test(d.tab), String(d.tab));
    if (want.site !== undefined) ok(`current site link is "${want.site}"`, rx(want.site).test(d.site), d.site);
    for (const s of [].concat(want.status ?? [])) ok(`status says "${s}"`, rx(s).test(d.status), d.status);
    for (const s of [].concat(want.main ?? [])) ok(`page says "${s}"`, rx(s).test(d.main), d.main.slice(0, 160));
    for (const s of [].concat(want.notMain ?? [])) ok(`page doesn't say "${s}"`, !rx(s).test(d.main), d.main.slice(0, 160));
    if (want.url !== undefined) ok(`address contains "${want.url}"`, rx(want.url).test(d.url), d.url);
    if (want.noHScroll) ok("no horizontal scroll", !d.hscroll);
    if (want.check) {
      try {
        const r = await want.check(page);
        for (const [c, detail, name] of Array.isArray(r[0]) ? r : [r]) ok(name ?? "custom check", c, detail ?? "");
      } catch (e) { ok("custom check ran", false, e.message.split("\n")[0]); }
    }
    const allowed = [...allow, ...[].concat(want.allow ?? [])];
    const errs = errors.slice(before);
    const bad = errs.filter((e) => !allowed.some((a) => a.test(e)));
    S.errors = errs;
    ok("no console, page or network errors", bad.length === 0, bad.join(" | "));
    if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${id}-${String(n).padStart(2, "0")}.png`) }).catch(() => {});
    J.steps.push(S);
    return d;
  };
  try { await fn(page, step, go); } catch (e) {
    checks++;
    failures.push(`${id}: journey aborted: ${e.message.split("\n")[0]}`);
    results.push({ journey: id, name: "journey ran to the end", ok: false, detail: e.message.split("\n")[0] });
  }
  await ctx.close();
}

// shared moves
const resultsOf = (label) => `results/index.html#root=${RID[label]}`;
async function openExp(p, label, name) {
  await p.goto(`${B}/${resultsOf(label)}`);
  await p.waitForLoadState("networkidle");
  await p.locator("#experiments").getByRole("link", { name, exact: true }).first().click();
  await p.locator("#detail").waitFor({ state: "visible" });
}
const navLink = (p, name) => p.locator("header nav").getByRole("link", { name, exact: true });
const tabLink = (p, name) => p.locator("#exp-nav").getByRole("link", { name: rx(name) }).first();
const visibleCount = (p, sel) => p.locator(sel).evaluateAll((es) => es.filter((e) => e.offsetParent !== null).length);
const NO_SERVER = [/HTTP 404: .*\/api\/roots/, /console error: Failed to load resource: .*404.* @ .*\/api\/roots/];

// -- main paths (results server with the fixture roots) ---------------------------------------------------------------
await journey("P1", "first visit: the hub", async (p, step, go) => {
  await step("open the hub", (p) => go(""), { h1: "analytics", site: "Overview", noCrumbs: true,
    check: async (p) => [/results server is running/i.test(await p.textContent("#server")) && new RegExp(`${ROOTS.length} registered folders`).test(await p.textContent("#server")),
      await p.textContent("#server"), "the hub says the results server runs with every registered folder"] });
});

await journey("P2", "hub → Results → folder → filter → experiment → back, forward, reload", async (p, step, go) => {
  await step("hub", () => go(""), { h1: "analytics" });
  await step("Open your results", (p) => p.locator("main").getByRole("link", { name: "Open your results" }).click(), { h1: "Results", site: "Results", crumbs: ["Results"] });
  await step("choose folder schelling-sweep", (p) => p.selectOption("#root", { label: "schelling-sweep" }),
    { crumbs: ["schelling-sweep"], status: "schelling-sweep", url: `root=${RID["schelling-sweep"]}` });
  await step("choose folder examples", (p) => p.selectOption("#root", { label: "examples" }), { crumbs: ["examples"], status: "examples" });
  await step("filter 'density'", (p) => p.fill("#filter", "density"), { status: "density",
    check: async (p) => [[await p.locator("#experiments").getByRole("link", { name: "Density sweep", exact: true }).isVisible(), "", "Density sweep is listed"],
      [!(await p.locator("#experiments").getByRole("link", { name: "Threshold sweep", exact: true }).isVisible().catch(() => false)), "", "Threshold sweep is filtered out"]] });
  await step("clear the filter", (p) => p.fill("#filter", ""), {
    check: async (p) => [await p.locator("#experiments").getByRole("link", { name: "Threshold sweep", exact: true }).isVisible(), "", "Threshold sweep is listed again"] });
  await step("open Threshold sweep", (p) => p.locator("#experiments").getByRole("link", { name: "Threshold sweep", exact: true }).click(),
    { h1: "Threshold sweep", site: "Results", crumbs: ["Results", "examples", "Threshold sweep"], tab: "Summary", url: "exp=" });
  await step("Back", (p) => p.goBack(), { crumbs: ["examples"], notCrumbs: ["Threshold sweep"], tab: null });
  await step("Forward", (p) => p.goForward(), { crumbs: ["Threshold sweep"], tab: "Summary" });
  await step("reload", (p) => p.reload(), { crumbs: ["Threshold sweep"], tab: "Summary" });
  await step("folder crumb → all experiments in examples", (p) => p.locator("#crumbs a", { hasText: /^folder / }).click(),
    { crumbs: ["examples"], notCrumbs: ["Threshold sweep"], status: "examples" });
});

await journey("P3", "experiment → One family → its controls → reload → breadcrumb back", async (p, step) => {
  await step("open the schelling-sweep experiment", (p) => openExp(p, "schelling-sweep", "schelling-sweep"),
    { crumbs: ["Results", "schelling-sweep"], tab: "Summary" });
  await step("a family in the families table", (p) => p.locator("#families th a").nth(1).click(),
    { h1: "One family", tab: "One family", crumbs: ["Results", "schelling-sweep", "family"] });
  await step("Reporter → second", (p) => p.selectOption("#reporter", { index: 1 }), { h1: "One family" });
  await step("Band → second", (p) => p.selectOption("#band", { index: 1 }), { h1: "One family" });
  await step("Statistic → mean from warm-up; warm-up 3", async (p) => {
    await p.selectOption("#stat", { value: "window" }); await p.fill("#warmup", "3"); await p.press("#warmup", "Tab");
  }, { h1: "One family" });
  const before = { reporter: await p.inputValue("#reporter"), stat: await p.inputValue("#stat") };
  await step("reload keeps the choices", (p) => p.reload(), { h1: "One family", tab: "One family",
    check: async (p) => [[await p.inputValue("#reporter") === before.reporter, await p.inputValue("#reporter"), "the reporter is kept"],
      [await p.inputValue("#stat") === before.stat, await p.inputValue("#stat"), "the statistic is kept"]] });
  await step("Family (setting) → another", (p) => p.selectOption("#config", { index: 2 }), { h1: "One family", crumbs: ["family"] });
  await step("breadcrumb → the experiment", (p) => p.locator("#crumbs a", { hasText: /^schelling-sweep$/ }).last().click(),
    { h1: "schelling-sweep", site: "Results", tab: "Summary", crumbs: ["schelling-sweep"], notCrumbs: ["family"] });
});

await journey("P4", "experiment → run → its family → back → replay its trace → back → a failed run", async (p, step) => {
  await step("open the schelling-sweep experiment", (p) => openExp(p, "schelling-sweep", "schelling-sweep"), { tab: "Summary" });
  await step("open run r09 (censored)", (p) => p.getByRole("link", { name: /Open run r09/ }).first().click(),
    { h1: "One run", tab: "One run", crumbs: ["schelling-sweep", "run r09"] });
  await step("Open its family", (p) => p.locator("main").getByRole("link", { name: "Open its family" }).first().click(),
    { h1: "One family", tab: "One family", crumbs: ["family"] });
  await step("Back to the run", (p) => p.goBack(), { h1: "One run", crumbs: ["run r09"] });
  await step("Replay this run", (p) => p.locator("main").getByRole("link", { name: "Replay this run" }).first().click(),
    { h1: /replay/i, main: "r09" });
  await step("Back", (p) => p.goBack(), { h1: "One run", crumbs: ["run r09"] });
  await step("open r13 (failed, no trace)", (p) => p.goto(p.url().replace(/run=r\d+/, "run=r13")), { h1: "One run", crumbs: ["run r13"] });
});

await journey("P5", "Replay seeds: play, pause, step, scrub, family, reload", async (p, step) => {
  await step("open the schelling-sweep experiment", (p) => openExp(p, "schelling-sweep", "schelling-sweep"), { tab: "Summary" });
  await step("Replay seeds of the first family", (p) => p.getByRole("link", { name: /^Replay seeds of/ }).first().click(),
    { h1: /replay/i, tab: "Replay seeds", crumbs: ["schelling-sweep", "family"] });
  await step("Play, then Pause", async (p) => { await p.click("#play"); await p.waitForTimeout(800); await p.click("#play"); }, { h1: /replay/i });
  await step("step back ×3", async (p) => { for (let i = 0; i < 3; i++) await p.click("#back"); }, { h1: /replay/i });
  await step("slider by keyboard: End", async (p) => { await p.focus("input[type=range]"); await p.keyboard.press("End"); }, {
    check: async (p) => { const s = p.locator("input[type=range]").first(); return [await s.inputValue() === await s.getAttribute("max"), await s.inputValue(), "the slider is at its end"]; } });
  await step("Family (setting) → third", (p) => p.selectOption("#config", { index: 2 }), { tab: "Replay seeds", crumbs: ["family"] });
  await step("reload", (p) => p.reload(), { h1: /replay/i, tab: "Replay seeds" });
});

await journey("P6", "tick families → tray → Compare → reference → remove from the tray", async (p, step) => {
  await step("open examples / Threshold sweep", (p) => openExp(p, "examples", "Threshold sweep"), { crumbs: ["Threshold sweep"], tab: "Summary" });
  await step("tick two families", async (p) => {
    await p.locator("#families input[type=checkbox]").nth(0).check(); await p.locator("#families input[type=checkbox]").nth(1).check();
  }, { check: async (p) => [/\(2\)/.test(await p.locator("[data-nav=compare-families]").textContent()), await p.locator("[data-nav=compare-families]").textContent(), "the nav counts 2 chosen families"] });
  await step("Compare these families", (p) => p.getByRole("link", { name: /^Compare these/ }).click(),
    { h1: "Compare families", crumbs: ["Threshold sweep"], status: "2 families" });
  await step("Reference family → second", (p) => p.selectOption("#ref", { index: 1 }), { h1: "Compare families" });
  await step("back to the experiment; remove one from the tray", async (p) => {
    await openExp(p, "examples", "Threshold sweep"); await p.getByRole("button", { name: /^remove/i }).first().click();
  }, { check: async (p) => [/\(1\)/.test(await p.locator("[data-nav=compare-families]").textContent()), await p.locator("[data-nav=compare-families]").textContent(), "the nav counts 1 chosen family"] });
  await step("Compare families from the nav, one chosen", (p) => p.click("[data-nav=compare-families]"),
    { h1: "Compare families", status: /one family|1 family|at least/i });
  await step("Clear the choice", (p) => p.getByRole("button", { name: "Clear the choice" }).click(), { h1: "Compare families", status: /no famil/i });
});

await journey("P7", "the Compare its families tab", async (p, step) => {
  await step("open the schelling-sweep experiment", (p) => openExp(p, "schelling-sweep", "schelling-sweep"), { tab: "Summary" });
  await step("Compare its families", (p) => tabLink(p, "Compare its families").click(),
    { h1: "Compare families", tab: "Compare its families", crumbs: ["schelling-sweep"], status: "4 families" });
});

await journey("P8", "Run accounting: filters, download, a run", async (p, step) => {
  await step("open the schelling-sweep experiment", (p) => openExp(p, "schelling-sweep", "schelling-sweep"), { tab: "Summary" });
  await step("Run accounting", (p) => tabLink(p, "Run accounting").click(), { h1: "Run accounting", tab: "Run accounting", crumbs: ["schelling-sweep"] });
  await step("Show → censored", (p) => p.selectOption("#filter", "censored"), { url: "censored",
    check: async (p) => { const n = await p.$$eval("#runs > .table-wrap tbody tr", (r) => r.length); return [n === 4, `${n}`, "4 censored runs listed"]; } });
  await step("reload keeps Show", (p) => p.reload(), { check: async (p) => [await p.inputValue("#filter") === "censored", await p.inputValue("#filter"), "Show is still censored"] });
  await step("download the runs as CSV", async (p) => {
    const d = p.locator("details", { hasText: "for download" }).first(); await d.locator("summary").click();
    const [dl] = await Promise.all([p.waitForEvent("download"), d.getByRole("button", { name: /CSV/ }).first().click()]);
    if (!/\.csv$/.test(dl.suggestedFilename())) throw new Error(`downloaded ${dl.suggestedFilename()}`);
  }, { h1: "Run accounting" });
  await step("a run id in the runs table", (p) => p.locator("#runs th a").first().click(), { h1: "One run", tab: "One run", crumbs: ["run r"] });
});

await journey("P9", "compare across two experiments", async (p, step) => {
  await step("Baseline: tick its family", async (p) => { await openExp(p, "versions-chain", "Baseline"); await p.locator("#families input[type=checkbox]").first().check(); },
    { crumbs: ["versions-chain", "Baseline"] });
  await step("All experiments → Baseline rerun", async (p) => {
    await p.locator("#crumbs a", { hasText: /^folder / }).click();
    await p.locator("#experiments").getByRole("link", { name: "Baseline rerun", exact: true }).click();
    await p.locator("#detail").waitFor({ state: "visible" });
  }, { crumbs: ["Baseline rerun"] });
  await step("tick its family", (p) => p.locator("#families input[type=checkbox]").first().check(),
    { check: async (p) => [/\(2\)/.test(await p.locator("[data-nav=compare-families]").textContent()), "", "the nav counts 2 chosen families"] });
  await step("Compare these 2 families", (p) => p.getByRole("link", { name: /^Compare these/ }).click(),
    { h1: "Compare families", crumbs: ["2 experiments"], tab: null, status: "2 experiments" });
});

await journey("P10", "Versions → lineage → an experiment → back → supersedes", async (p, step, go) => {
  await step("Versions from the nav", async (p) => { await go("results/index.html"); await p.waitForLoadState("networkidle"); await navLink(p, "Versions").click(); },
    { h1: "Versions", site: "Versions" });
  await step("folder versions-chain", (p) => p.selectOption("#root", { label: "versions-chain" }), { crumbs: ["versions-chain"], status: "versions-chain" });
  await step("open Baseline revision", (p) => p.locator("main").getByRole("link", { name: /Baseline revision/ }).first().click(),
    { h1: "Baseline revision", site: "Results", crumbs: ["versions-chain", "Baseline revision"], tab: "Summary" });
  await step("Back", (p) => p.goBack(), { h1: "Versions", crumbs: ["versions-chain"] });
  await step("a supersedes link", (p) => p.locator("main a[href^='#v-']").first().click(), { h1: "Versions", url: "#v-" });
});

await journey("P11-13", "Open a file: Analysis file, bad files, Conformance, Trace replay", async (p, step, go) => {
  await step("Analysis file from the nav (empty)", async (p) => { await go(""); await navLink(p, "Analysis file").click(); },
    { h1: "Analysis file", site: "Analysis file", noCrumbs: true });
  await step("try the example", (p) => p.locator("main").getByRole("link", { name: "Try the example" }).click(), { status: "Opened" });
  await step("open a file of the wrong schema", async (p) => {
    const s = p.locator("summary", { hasText: "Open other data" }); if (await s.count()) await s.first().click();
    await p.locator("input[type=file]").first().setInputFiles(path.join(BAD, "wrong-schema.json"));
  }, { status: /not a baseagent-analysis/i });
  await step("open a file that is not JSON", (p) => p.locator("input[type=file]").first().setInputFiles(path.join(BAD, "not-json.json")), { status: /JSON/ });
  await step("Conformance from the nav → example", async (p) => { await navLink(p, "Conformance").click(); await p.locator("main").getByRole("link", { name: "Try the example" }).click(); },
    { h1: "Conformance", site: "Conformance", status: "ports" });
  await step("Trace replay from the nav (empty)", (p) => navLink(p, "Trace replay").click(), { h1: "Trace replay", site: "Trace replay" });
  await step("try the example", (p) => p.locator("main").getByRole("link", { name: "Try the example" }).click(), { h1: "Trace replay", status: "Opened" });
});

await journey("P14", "view pages opened with no data", async (p, step, go) => {
  for (const [pg, h] of [["run", "One run"], ["ensemble", "One family"], ["accounting", "Run accounting"], ["families", "Compare families"]])
    await step(`${pg}, cold`, () => go(`${pg}/index.html`), { h1: h, noCrumbs: true, tab: null });
});

await journey("P16", "an interrupted experiment", async (p, step) => {
  await step("open Interrupted example", (p) => openExp(p, "examples", "Interrupted example"),
    { h1: "Interrupted example", site: "Results", crumbs: ["examples", "Interrupted example"], main: "manifest" });
});

await journey("P17-25", "bad addresses", async (p, step, go) => {
  const MAN = "../fixtures/schelling-sweep/manifest.json";
  await step("an unknown experiment", () => go(`results/index.html#root=${RID.examples}&exp=no-such`), { h1: "Results", crumbs: ["examples"] });
  await step("an unknown folder id", () => go("results/index.html#root=ffffffffffff"), { h1: "Results", crumbs: ["Results"] });
  await step("an unknown run", () => go(`run/index.html?manifest=${MAN}&run=r99`), { h1: "One run", main: "r99" });
  await step("an unknown family", () => go(`ensemble/index.html?manifest=${MAN}&config=zzz`), { h1: "One family" });
  await step("a missing manifest", () => go("ensemble/index.html?manifest=../fixtures/nowhere/manifest.json"),
    { h1: "One family", status: "404", allow: [/HTTP 404: .*\/fixtures\/nowhere\/manifest\.json/, /console error: Failed to load resource: .*404.* @ .*\/fixtures\/nowhere\/manifest\.json/] });
  await step("an absolute manifest address", () => go("run/index.html?manifest=https://example.com/manifest.json"), { h1: "One run", status: "relative" });
  await step("a single ?f=", () => go("families/index.html?f=" + encodeURIComponent(`${MAN}|26424a9dceadbcb0`)), { h1: "Compare families" });
  await step("an unknown reporter in the address", () => go(`ensemble/index.html?manifest=${MAN}&reporter=nope`), { h1: "One family", tab: "One family" });
});

await journey("P22", "phased and LLM data", async (p, step) => {
  await step("open augmented-synthetic", (p) => openExp(p, "llm-accounting", "augmented-synthetic"), { crumbs: ["llm-accounting", "augmented-synthetic"], tab: "Summary" });
  await step("One family", (p) => tabLink(p, "One family").click(), { h1: "One family", tab: "One family" });
  await step("Phase → second", (p) => p.selectOption("#phase", { index: 1 }), { h1: "One family" });
  await step("Run accounting", (p) => tabLink(p, "Run accounting").click(), { h1: "Run accounting", tab: "Run accounting" });
  await step("Compare its families", (p) => tabLink(p, "Compare its families").click(), { h1: "Compare families", tab: "Compare its families" });
  await step("Replay seeds (no traces)", (p) => tabLink(p, "Replay seeds").click(), { h1: /replay/i, tab: "Replay seeds" });
});

await journey("P23", "market data", async (p, step) => {
  await step("open cda-market", (p) => openExp(p, "market", "cda-market"), { crumbs: ["market", "cda-market"], tab: "Summary" });
  await step("its first run", (p) => p.locator("#runs th a").first().click(), { h1: "One run", tab: "One run", crumbs: ["run r1"] });
  await step("Replay seeds", (p) => tabLink(p, "Replay seeds").click(), { h1: /replay/i, tab: "Replay seeds" });
  await step("One family", (p) => tabLink(p, "One family").click(), { h1: "One family", tab: "One family" });
});

await journey("P41", "a one-family experiment", async (p, step) => {
  await step("open Baseline (single setting)", (p) => openExp(p, "versions-chain", "Baseline"), { crumbs: ["Baseline"], tab: "Summary" });
  await step("One family", (p) => tabLink(p, "One family").click(), { h1: "One family", tab: "One family", crumbs: ["family"] });
  await step("One run", (p) => tabLink(p, "One run").click(), { h1: "One run", tab: "One run", crumbs: ["run r1"] });
});

await journey("P27-28", "open from disk after a link; bad folders", async (p, step, go) => {
  await step("One run by link", () => go("run/index.html?manifest=../fixtures/schelling-sweep/manifest.json&run=r01"), { h1: "One run", crumbs: ["run r01"] });
  await step("Open other data → the versions-chain baseline folder", async (p) => {
    await p.locator("summary", { hasText: "Open other data" }).first().click();
    await p.locator("input[type=file][webkitdirectory]").first().setInputFiles(BASELINE_DIR);
  }, { h1: "One run", status: "2 runs", crumbs: ["run r1"] });
  await step("One family: a tampered folder", async (p) => {
    await go("ensemble/index.html");
    const s = p.locator("summary", { hasText: /Open (from your disk|other data)/ }); if (await s.count()) await s.first().click();
    await p.locator("input[type=file][webkitdirectory]").first().setInputFiles(path.join(BAD, "tampered"));
  }, { h1: "One family", status: /sha256|hash/i });
  await step("One family: a folder with no manifest", (p) => p.locator("input[type=file][webkitdirectory]").first().setInputFiles(path.join(BAD, "no-manifest")),
    { h1: "One family", status: /no manifest/i });
});

if (RID["trend-sweep"]) await journey("N14", "the trend sweep: three families that differ by trend", async (p, step) => {
  await step("open trend-sweep", (p) => openExp(p, "trend-sweep", "trend-sweep"), { crumbs: ["trend-sweep"], tab: "Summary", main: "still-rising" });
  await step("Compare its families", (p) => tabLink(p, "Compare its families").click(), { h1: "Compare families", tab: "Compare its families", status: "3 families" });
});

for (const w of [390, 320]) await journey(`narrow-${w}`, `narrow (${w} px): hub, Results, experiment, One family, One run, Replay`, async (p, step, go) => {
  const MAN = "../fixtures/schelling-sweep/manifest.json";
  await step("hub", () => go(""), { h1: "analytics", noHScroll: true });
  await step("Results", () => go("results/index.html"), { h1: "Results", noHScroll: true });
  await step("experiment", (p) => openExp(p, "schelling-sweep", "schelling-sweep"), { tab: "Summary", noHScroll: true });
  await step("One family", () => go(`ensemble/index.html?manifest=${MAN}`), { h1: "One family", noHScroll: true });
  await step("One run", () => go(`run/index.html?manifest=${MAN}&run=r09`), { h1: "One run", noHScroll: true });
  await step("Replay seeds", () => go(`replay/index.html?manifest=${MAN}`), { h1: /replay/i, noHScroll: true });
}, { width: w, height: 760 });

await journey("dark", "dark theme on each page", async (p, step, go) => {
  const MAN = "../fixtures/schelling-sweep/manifest.json";
  for (const [u, h] of [["", "analytics"], [resultsOf("schelling-sweep"), "Results"], [`ensemble/index.html?manifest=${MAN}`, "One family"],
    ["run/index.html?manifest=../fixtures/cda-market/manifest.json&run=r1", "One run"], [`replay/index.html?manifest=${MAN}`, /replay/i],
    [`accounting/index.html?manifest=${MAN}`, "Run accounting"], ["compare/index.html?analysis=../fixtures/example.analysis.v2.json", "Analysis file"]])
    await step(`dark ${h}`, () => go(u), { h1: h });
}, { scheme: "dark" });

// -- server states (each its own server) --------------------------------------------------------------------------------
await journey("P24-empty", "results server with no registered folder", async (p, step, go) => {
  await step("hub", () => go(""), { h1: "analytics", check: async (p) => [/0 registered folders|no registered folder/i.test(await p.textContent("#server")), await p.textContent("#server"), "the hub says no folder is registered"] });
  await step("Results", () => go("results/index.html"), { h1: "Results", status: /no results folder is registered/i });
  await step("Versions", () => go("versions/index.html"), { h1: "Versions", status: /no results folder is registered/i });
  await step("Compare families", () => go("families/index.html"), { h1: "Compare families", status: /no famil/i });
}, { base: EMPTY });

await journey("P24-missing", "results server whose one folder is missing", async (p, step, go) => {
  await step("hub", () => go(""), { h1: "analytics", check: async (p) => [/Folder gone is missing at .*roots remove gone/i.test(await p.textContent("#server")), await p.textContent("#server"), "the hub names the missing folder"] });
  await step("Results", () => go("results/index.html"), { h1: "Results", crumbs: ["gone"], main: "missing" });
  await step("Versions", () => go("versions/index.html"), { h1: "Versions", crumbs: ["gone"] });
  await step("Compare families", () => go("families/index.html"), { h1: "Compare families" });
}, { base: MISSING });

await journey("P24-none", "no results server (a plain static server)", async (p, step, go) => {
  await step("hub", () => go(""), { h1: "analytics", check: async (p) => [/not answering/i.test(await p.textContent("#server")), await p.textContent("#server"), "the hub says the results server is not answering"] });
  await step("Results", () => go("results/index.html"), { h1: "Results", status: /results server/i });
  await step("Versions", () => go("versions/index.html"), { h1: "Versions", status: /results server/i });
  await step("Compare families", () => go("families/index.html"), { h1: "Compare families" });
  await step("an example by link still opens", () => go("ensemble/index.html?manifest=../fixtures/schelling-sweep/manifest.json"),
    { h1: "One family", tab: "One family", status: "Opened" });
}, { base: PLAIN, allow: NO_SERVER });

// -- report ---------------------------------------------------------------------------------------------------------------
await browser.close();
for (const c of children) c.kill();
for (const c of closers) c();
fs.rmSync(TMP, { recursive: true, force: true });
const passed = results.filter((r) => r.ok).length;
const summary = { verdict: failures.length ? "FAIL" : "PASS", journeys: journeys.length, steps: journeys.reduce((a, j) => a + j.steps.length, 0),
  checks: results.length, passed, failures, shots: SHOTS ?? "off" };
if (REPORT) fs.writeFileSync(REPORT, JSON.stringify({ ...summary, journeys, results }, null, 1));
console.log(JSON.stringify(summary, null, 1));
process.exit(failures.length ? 1 : 0);
