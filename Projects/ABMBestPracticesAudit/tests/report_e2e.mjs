// End-to-end check of report/abm-best-practices-audit.html over HTTP (project rule: never file:// only).
// Run from Projects/ABMBestPracticesAudit:  node tests/report_e2e.mjs  [--shots <dir>]
// Exit 0 = PASS with 0 failures. Writes tests/e2e-report.json.
import { chromium } from "playwright-core";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
// axe-core: AXE_CORE env, else the copy under ../../../webApp (this machine's install); the run fails if absent.
const axePath = process.env.AXE_CORE || ""   // path to axe.min.js; required (the axe checks fail when it is unset);
const axeSource = fs.existsSync(axePath) ? fs.readFileSync(axePath, "utf8") : null;

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const shots = process.argv.includes("--shots") ? process.argv[process.argv.indexOf("--shots") + 1] : null;
const summary = JSON.parse(fs.readFileSync(path.join(root, "data/audit-summary.json"), "utf8"));
const types = { ".html": "text/html; charset=utf-8", ".json": "application/json", ".css": "text/css" };
const server = http.createServer((req, res) => {
  const p = path.join(root, decodeURIComponent(req.url.split("?")[0]));
  if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end("404"); }
  res.writeHead(200, { "content-type": types[path.extname(p)] || "application/octet-stream" });
  fs.createReadStream(p).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const page_ = process.env.REPORT_FILE || "report/abm-best-practices-audit.html";  // mutation checks point this at a broken copy
const base = `http://127.0.0.1:${server.address().port}/${page_}`;

const results = []; const check = (name, ok, detail = "") => results.push({ name, ok: !!ok, detail: String(detail) });
const exe = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium"].find(fs.existsSync);
const browser = await chromium.launch(exe ? { executablePath: exe } : {});
try {
  for (const scheme of ["light", "dark"]) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: scheme });
    const page = await ctx.newPage();
    const errors = [], bad = [];
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    page.on("pageerror", (e) => errors.push(String(e)));
    page.on("response", (r) => { if (r.status() >= 400) bad.push(`${r.status()} ${r.url()}`); });
    await page.goto(base, { waitUntil: "load" });
    check(`[${scheme}] no console errors`, errors.length === 0, errors.join(" | "));
    check(`[${scheme}] no failed requests`, bad.length === 0, bad.join(" | "));
    const cells = await page.locator("#matrix td.mc").count();
    check(`[${scheme}] matrix has one cell per verdict`, cells === summary.cells, `${cells} vs ${summary.cells}`);
    const rows = await page.locator("table.detail tbody tr").count();
    check(`[${scheme}] detail tables have every verdict`, rows === summary.cells, rows);
    const kf = await page.locator("article.kf").count();
    check(`[${scheme}] key findings rendered`, kf >= 10, kf);
    const embedded = await page.evaluate(() => JSON.parse(document.getElementById("audit-data").textContent).summary.cells);
    check(`[${scheme}] embedded data parses and matches`, embedded === summary.cells, embedded);
    if (!axeSource) check(`[${scheme}] axe-core available`, false, axePath || "set AXE_CORE to axe.min.js");
    else {
      await page.addScriptTag({ content: axeSource });
      const ax = await page.evaluate(async () => { const r = await window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } });
        return r.violations.map((v) => `${v.id} (${v.impact}, ${v.nodes.length}): ${v.nodes.slice(0, 2).map((n) => n.target.join(" ")).join(" | ")}`); });
      check(`[${scheme}] axe-core WCAG 2.2 AA: no violations`, ax.length === 0, ax.join(" ;; "));
    }
    const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
    check(`[${scheme}] theme follows colour scheme`, scheme === "dark" ? bg === "rgb(20, 20, 19)" : bg === "rgb(252, 252, 251)", bg);
    if (scheme === "light") {
      await page.selectOption("#f-v", "fail");
      const shown = await page.locator("table.detail tbody tr:not(.hide)").count();
      check("verdict filter shows exactly the fails", shown === summary.totals.fail, `${shown} vs ${summary.totals.fail}`);
      await page.click("#f-reset");
      await page.check("#f-hi");
      const hi = await page.locator("table.detail tbody tr:not(.hide)").count();
      check("high-severity filter shows high fails+partials", hi === summary.high_fail + summary.high_partial, `${hi} vs ${summary.high_fail + summary.high_partial}`);
      await page.click("#f-reset");
      await page.selectOption("#f-cat", "LLM"); await page.selectOption("#f-v", "n/a"); await page.check("#f-hi");
      const empty = await page.locator("#f-empty.on").count();
      check("empty state appears when nothing matches", empty === 1, empty);
      await page.click("#f-reset2");
      const disabled = await page.locator("#f-reset").isDisabled();
      check("Reset is disabled when nothing is filtered", disabled, disabled);
      const after = await page.locator("table.detail tbody tr.hide").count();
      check("reset clears filters", after === 0, after);
      await page.click("#themebtn");
      const t = await page.evaluate(() => document.documentElement.getAttribute("data-theme"));
      check("theme toggle switches to dark", t === "dark", t);
      await page.click("#themebtn");
      const href = await page.locator("#matrix td.mc a").first().getAttribute("href");
      await page.click(`#matrix td.mc a[href="${href}"]`);
      const open = await page.evaluate((h) => document.getElementById(h.slice(1)).closest("details").open, href);
      check("matrix cell link opens its target's details", open, href);
      const icon = await page.locator('link[rel="icon"]').count();
      check("icon link present (no /favicon.ico request)", icon === 1, icon);
      await page.goto(base, { waitUntil: "load" });
      await page.keyboard.press("Tab");
      const first = await page.evaluate(() => document.activeElement.className);
      check("first Tab focuses the skip link", first === "skip", first);
      let reached = { filter: false, summary: false };
      for (let i = 0; i < 80 && !(reached.filter && reached.summary); i++) {
        await page.keyboard.press("Tab");
        const id = await page.evaluate(() => (document.activeElement.id || document.activeElement.tagName));
        if (id === "f-cat") reached.filter = true;
        if (id === "SUMMARY") reached.summary = true;
      }
      // the skip-past link lets keyboard users reach the details without 476 stops; use it
      if (!reached.summary) { await page.focus('a[href="#targets"]'); await page.keyboard.press("Enter"); await page.keyboard.press("Tab");
        reached.summary = await page.evaluate(() => document.activeElement.tagName === "SUMMARY" || !!document.activeElement.closest("summary")); }
      check("keyboard reaches the filters", reached.filter);
      check("keyboard reaches a target's summary (via skip link)", reached.summary);
      await page.focus("details.target > summary");
      await page.keyboard.press("Enter");
      const opened = await page.evaluate(() => document.querySelector("details.target").open);
      check("Enter toggles a target's details", opened, opened);
      const broken = await page.evaluate(() => [...document.querySelectorAll('a[href^="#"]')].map((a) => a.getAttribute("href")).filter((h) => h.length > 1 && !document.getElementById(h.slice(1))));
      check("every in-page link resolves", broken.length === 0, [...new Set(broken)].slice(0, 10).join(" "));
      if (shots) await page.screenshot({ path: path.join(shots, "desktop-light.png"), fullPage: false });
    } else if (shots) {
      await page.locator("#matrix-sec").scrollIntoViewIfNeeded();
      await page.screenshot({ path: path.join(shots, "desktop-dark-matrix.png") });
    }
    await ctx.close();
  }
  for (const w of [320, 375, 400]) {
    const m = await browser.newContext({ viewport: { width: w, height: 800 }, colorScheme: "light" });
    const mp = await m.newPage();
    await mp.goto(base, { waitUntil: "load" });
    await mp.evaluate(() => document.querySelectorAll("details").forEach((d) => (d.open = true)));
    const overflow = await mp.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    check(`no horizontal page scroll at ${w}px (all details open)`, overflow <= 0, overflow);
    if (shots && w === 375) { await mp.locator("#matrix-sec").scrollIntoViewIfNeeded(); await mp.screenshot({ path: path.join(shots, "mobile-matrix.png") }); }
    await m.close();
  }
} finally { await browser.close(); server.close(); }

const failed = results.filter((r) => !r.ok);
if (!process.env.REPORT_FILE) fs.writeFileSync(path.join(root, "tests/e2e-report.json"), JSON.stringify({ base, date: new Date().toISOString(), passed: results.length - failed.length, failed: failed.length, results }, null, 1));
for (const r of results) console.log(`${r.ok ? "PASS" : "FAIL"}  ${r.name}${r.ok ? "" : "  -- " + r.detail}`);
console.log(failed.length ? `FAIL: ${failed.length} of ${results.length}` : `PASS: ${results.length} of ${results.length}, 0 failures`);
process.exit(failed.length ? 1 : 0);
