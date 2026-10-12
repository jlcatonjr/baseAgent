// End-to-end check of report/baseagent-integration-review.html over HTTP (project rule: never file:// only).
// Run from this folder: node tests/report_e2e.mjs   (REPORT_FILE=<path> for mutation checks). Exit 0 = PASS, 0 failures.
import { chromium } from "playwright-core";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const axePath = process.env.AXE_CORE || ""   // path to axe.min.js; required (the axe checks fail when it is unset);
const axe = fs.existsSync(axePath) ? fs.readFileSync(axePath, "utf8") : null;
const summary = JSON.parse(fs.readFileSync(path.join(root, "data/report-summary.json"), "utf8"));
const types = { ".html": "text/html; charset=utf-8", ".json": "application/json" };
const server = http.createServer((req, res) => {
  const p = path.join(root, decodeURIComponent(req.url.split("?")[0]));
  if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end("404"); }
  res.writeHead(200, { "content-type": types[path.extname(p)] || "application/octet-stream" }); fs.createReadStream(p).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const file = process.env.REPORT_FILE || "report/baseagent-integration-review.html";
const base = `http://127.0.0.1:${server.address().port}/${file}`;
const results = []; const check = (name, ok, detail = "") => results.push({ name, ok: !!ok, detail: String(detail) });
const exe = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"].find(fs.existsSync);
const browser = await chromium.launch(exe ? { executablePath: exe } : {});
try {
  for (const scheme of ["light", "dark"]) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: scheme });
    const page = await ctx.newPage(); const errors = [], bad = [];
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    page.on("pageerror", (e) => errors.push(String(e)));
    page.on("response", (r) => { if (r.status() >= 400) bad.push(`${r.status()} ${r.url()}`); });
    await page.goto(base, { waitUntil: "load" });
    check(`[${scheme}] no console errors`, errors.length === 0, errors.join(" | "));
    check(`[${scheme}] no failed requests`, bad.length === 0, bad.join(" | "));
    const rows = await page.locator("table.matrix tbody tr").count();
    check(`[${scheme}] one table row per component`, rows === summary.components, `${rows} vs ${summary.components}`);
    const links = await page.evaluate(() => [...document.querySelectorAll("svg.map a")].map((a) => a.getAttribute("href")));
    const dangling = await page.evaluate((ls) => ls.filter((h) => !document.getElementById(h.slice(1))), links);
    check(`[${scheme}] every map box links to an existing row`, links.length === summary.components && dangling.length === 0, `${links.length} links; dangling ${dangling}`);
    const emb = await page.evaluate(() => JSON.parse(document.getElementById("report-data").textContent).components);
    check(`[${scheme}] embedded data parses and matches`, emb === summary.components, emb);
    if (!axe) check(`[${scheme}] axe-core available`, false, axePath || "set AXE_CORE to axe.min.js");
    else {
      await page.addScriptTag({ content: axe });
      const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } }))
        .violations.map((x) => `${x.id} (${x.impact}, ${x.nodes.length}): ${x.nodes.slice(0, 2).map((n) => n.target.join(" ")).join(" | ")}`));
      check(`[${scheme}] axe-core WCAG 2.2 AA: no violations`, v.length === 0, v.join(" ;; "));
    }
    if (scheme === "light") {
      const icon = await page.locator('link[rel="icon"]').count(); check("icon link present", icon === 1, icon);
      await page.keyboard.press("Tab");
      const first = await page.evaluate(() => document.activeElement.className); check("first Tab focuses the skip link", first === "skip", first);
      let reachedMap = false;
      for (let i = 0; i < 60 && !reachedMap; i++) { await page.keyboard.press("Tab");
        reachedMap = await page.evaluate(() => !!document.activeElement.closest && !!document.activeElement.closest("svg.map")); }
      check("keyboard reaches the map's links", reachedMap);
      await page.click("#themebtn");
      const t = await page.evaluate(() => document.documentElement.getAttribute("data-theme")); check("theme toggle switches to dark", t === "dark", t);
      const broken = await page.evaluate(() => [...document.querySelectorAll('a[href^="#"]')].map((a) => a.getAttribute("href")).filter((h) => h.length > 1 && !document.getElementById(h.slice(1))));
      check("every in-page link resolves", broken.length === 0, [...new Set(broken)].join(" "));
    }
    await ctx.close();
  }
  for (const w of [320, 375, 400]) {
    const m = await browser.newContext({ viewport: { width: w, height: 800 } }); const mp = await m.newPage();
    await mp.goto(base, { waitUntil: "load" });
    const over = await mp.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    check(`no horizontal page scroll at ${w}px`, over <= 0, over); await m.close();
  }
} finally { await browser.close(); server.close(); }
const failed = results.filter((r) => !r.ok);
if (!process.env.REPORT_FILE) fs.writeFileSync(path.join(root, "tests/e2e-report.json"), JSON.stringify({ base, date: new Date().toISOString(), passed: results.length - failed.length, failed: failed.length, results }, null, 1));
for (const r of results) console.log(`${r.ok ? "PASS" : "FAIL"}  ${r.name}${r.ok ? "" : "  -- " + r.detail}`);
console.log(failed.length ? `FAIL: ${failed.length} of ${results.length}` : `PASS: ${results.length} of ${results.length}, 0 failures`);
process.exit(failed.length ? 1 : 0);
