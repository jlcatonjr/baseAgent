// End-to-end check of figures/dags/out/index.html over HTTP (node figures/dags/tests/gallery_e2e.mjs; GALLERY_FILE=<path>
// for mutation checks). Exit 0 = PASS with 0 failures; writes tests/gallery-e2e-report.json.
import { chromium } from "playwright-core";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";

const dags = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const root = path.join(dags, "out");
const gal = JSON.parse(fs.readFileSync(path.join(dags, "gallery.json"), "utf8"));
const nGraphs = gal.groups.reduce((n, g) => n + g.graphs.length, 0);
const axePath = process.env.AXE_CORE || ""   // path to axe.min.js; required (the axe checks fail when it is unset);
const axe = fs.existsSync(axePath) ? fs.readFileSync(axePath, "utf8") : null;
const types = { ".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".json": "application/json" };
const server = http.createServer((req, res) => {
  const p = path.join(root, decodeURIComponent(req.url.split("?")[0].split("#")[0]));
  if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end("404"); }
  res.writeHead(200, { "content-type": types[path.extname(p)] || "application/octet-stream" }); fs.createReadStream(p).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const file = process.env.GALLERY_FILE || "index.html";
const base = `http://127.0.0.1:${server.address().port}/${file}`;
const results = []; const check = (n, ok, d = "") => results.push({ name: n, ok: !!ok, detail: String(d) });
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
    if (axe) {
      await page.addScriptTag({ content: axe });
      const v = await page.evaluate(async () => (await window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } }))
        .violations.map((x) => `${x.id} (${x.impact}, ${x.nodes.length}): ${x.nodes.slice(0, 2).map((n) => n.target.join(" ")).join(" | ")}`));
      check(`[${scheme}] axe-core WCAG 2.2 AA: no violations`, v.length === 0, v.join(" ;; "));
    } else check(`[${scheme}] axe-core available`, false, axePath || "set AXE_CORE to axe.min.js");
    if (scheme === "light") {
      const top = await page.locator(".t1").count();
      check("one subject tab per group", top === gal.groups.length, `${top} vs ${gal.groups.length}`);
      let visitedImgs = 0;
      for (const g of gal.groups) {
        await page.click(`#tab-${g.id}`);
        const visible = await page.locator(".p1:not([hidden])").count();
        const sub = await page.locator(`#panel-${g.id} .t2`).count();
        check(`${g.id}: one panel shown, ${g.graphs.length} graph tabs`, visible === 1 && sub === g.graphs.length, `${visible} panels, ${sub} tabs`);
        for (const gr of g.graphs) {
          if (await page.locator(`#tab-${g.id}-${gr.id}`).count() !== 1) { check(`${g.id}/${gr.id} has a tab`, false, "tab missing"); continue; }
          await page.click(`#tab-${g.id}-${gr.id}`);
          const shown = await page.locator(`#panel-${g.id} .p2:not([hidden])`).count();
          const img = page.locator(`#panel-${g.id}-${gr.id} img`);
          await img.scrollIntoViewIfNeeded();
          await page.waitForFunction((sel) => { const i = document.querySelector(sel); return i && i.complete; }, `#panel-${g.id}-${gr.id} img`);
          const w = await img.evaluate((i) => i.naturalWidth);
          const hash = await page.evaluate(() => location.hash);
          if (shown === 1 && w > 0 && hash === `#${g.id}/${gr.id}`) visitedImgs++;
          else check(`${g.id}/${gr.id} shows its graph`, false, `shown ${shown}, width ${w}, hash ${hash}`);
        }
      }
      check(`every graph opens and its image loads (${nGraphs})`, visitedImgs === nGraphs, `${visitedImgs} of ${nGraphs}`);
      // keyboard: arrows move along the subject tabs
      await page.focus(`#tab-${gal.groups[0].id}`);
      await page.keyboard.press("ArrowRight");
      const k1 = await page.evaluate(() => document.activeElement.id);
      await page.keyboard.press("End");
      const k2 = await page.evaluate(() => document.activeElement.id);
      await page.keyboard.press("Home");
      const k3 = await page.evaluate(() => document.activeElement.id);
      check("arrow, End and Home move along the subject tabs", k1 === `tab-${gal.groups[1].id}` && k2 === `tab-${gal.groups.at(-1).id}` && k3 === `tab-${gal.groups[0].id}`, `${k1} ${k2} ${k3}`);
      const roving = await page.evaluate(() => [...document.querySelectorAll(".t1")].filter((t) => t.tabIndex === 0).length);
      check("one tab stop per tab row", roving === 1, roving);
      // deep link
      const g = gal.groups[1], gr = g.graphs.at(-1);
      await page.goto(`${base}#${g.id}/${gr.id}`, { waitUntil: "load" });
      const ok = await page.evaluate(([gid, grid]) => !document.getElementById(`panel-${gid}-${grid}`).hidden && !document.getElementById(`panel-${gid}`).hidden, [g.id, gr.id]);
      check("a deep link opens its subject and graph", ok, `${g.id}/${gr.id}`);
      check("[light] no console errors", errors.length === 0, errors.join(" | "));
      check("[light] no failed requests", bad.length === 0, bad.join(" | "));
    }
    await ctx.close();
  }
  const nojs = await browser.newContext({ javaScriptEnabled: false }); const np = await nojs.newPage();
  await np.goto(base, { waitUntil: "load" });
  const panels = await np.evaluate(() => [...document.querySelectorAll(".p2")].filter((p) => p.offsetParent !== null).length);
  check("without JavaScript every graph panel is shown", panels === nGraphs, `${panels} of ${nGraphs}`);
  await nojs.close();
  for (const w of [320, 375]) {
    const m = await browser.newContext({ viewport: { width: w, height: 800 } }); const mp = await m.newPage();
    await mp.goto(base, { waitUntil: "load" });
    const over = await mp.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    check(`no horizontal page scroll at ${w}px`, over <= 0, over); await m.close();
  }
} catch (err) { check("harness ran to completion", false, String(err).slice(0, 300));
} finally { await browser.close(); server.close(); }
const failed = results.filter((r) => !r.ok);
if (!process.env.GALLERY_FILE) fs.writeFileSync(path.join(dags, "tests/gallery-e2e-report.json"), JSON.stringify({ base, passed: results.length - failed.length, failed: failed.length, results }, null, 1));
for (const r of results) console.log(`${r.ok ? "PASS" : "FAIL"}  ${r.name}${r.ok ? "" : "  -- " + r.detail}`);
console.log(failed.length ? `FAIL: ${failed.length} of ${results.length}` : `PASS: ${results.length} of ${results.length}, 0 failures`);
process.exit(failed.length ? 1 : 0);
