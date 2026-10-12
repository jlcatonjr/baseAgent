// HTTP end-to-end check of the self-contained report (project rule of 2026-10-11): served over HTTP, never file://.
// Fails on any failed or non-2xx request, any external request, any console error, horizontal scroll at phone width,
// a missing figure, or fewer than 9 tables; screenshots in light and dark. Writes tests/e2e-report.json.
// Usage: node tests/report_e2e.mjs [report.html] [screenshot-dir]
//   PLAYWRIGHT_MODULE  path to the playwright package (default: resolve 'playwright', then the repository root's node_modules)
import http from "node:http"; import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
const HERE = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);
let pw;
for (const c of [process.env.PLAYWRIGHT_MODULE, "playwright", path.resolve(HERE, "../../../../../node_modules/playwright")]) {
  if (!c) continue;
  try { pw = require(c); break; } catch {}
}
if (!pw) { console.error("playwright not found: set PLAYWRIGHT_MODULE"); process.exit(2); }
const { chromium } = pw;
const file = process.argv[2] || path.join(HERE, "..", "gpu-compute-estimates.html");
const outdir = process.argv[3] || fs.mkdtempSync(path.join((await import("node:os")).tmpdir(), "gpu-report-e2e-"));
const html = fs.readFileSync(file);
const srv = http.createServer((q, r) => { if (q.url === "/" || q.url === "/report.html") { r.writeHead(200, {"content-type": "text/html; charset=utf-8"}); r.end(html); } else { r.writeHead(404); r.end(); } });
await new Promise(r => srv.listen(0, "127.0.0.1", r)); const url = `http://127.0.0.1:${srv.address().port}/report.html`;
const b = await chromium.launch(); const fails = [];
const checks = [];
for (const [name, vp, scheme] of [["desktop-light", {width: 1280, height: 900}, "light"], ["desktop-dark", {width: 1280, height: 900}, "dark"], ["phone-light", {width: 375, height: 800}, "light"]]) {
  const ctx = await b.newContext({ viewport: vp, colorScheme: scheme }); const p = await ctx.newPage();
  p.on("console", m => { if (m.type() === "error") fails.push(`${name} console: ${m.text()}`); });
  p.on("requestfailed", q => fails.push(`${name} requestfailed: ${q.url()}`));
  p.on("response", r => { if (r.status() >= 400) fails.push(`${name} HTTP ${r.status()}: ${r.url()}`); });
  p.on("request", q => { if (!q.url().startsWith(url) && !q.url().startsWith("data:")) fails.push(`${name} external request: ${q.url()}`); });
  await p.goto(url, { waitUntil: "networkidle" });
  const info = await p.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
    svg: document.querySelectorAll("figure svg").length, tables: document.querySelectorAll("table").length,
    pts: document.querySelectorAll("figure svg circle title").length, bg: getComputedStyle(document.body).backgroundColor,
    h1: document.querySelector("h1")?.textContent }));
  checks.push([name, info]);
  if (info.sw > info.cw) fails.push(`${name}: horizontal scroll ${info.sw} > ${info.cw}`);
  if (info.svg !== 1) fails.push(`${name}: figure svg count ${info.svg}`);
  if (info.tables < 9) fails.push(`${name}: only ${info.tables} tables`);
  await p.screenshot({ path: path.join(outdir, `${name}.png`), fullPage: name !== "phone-light" });
  await ctx.close();
}
await b.close(); srv.close();
for (const c of checks) console.log(JSON.stringify(c));
const sha = (await import("node:crypto")).createHash("sha256").update(html).digest("hex");
fs.writeFileSync(path.join(HERE, "e2e-report.json"), JSON.stringify({ file: path.basename(file), sha256: sha,
  result: fails.length ? "FAIL" : "PASS", failures: fails, checks, screenshots: path.basename(outdir) }, null, 1) + "\n");
console.log(fails.length ? "FAIL\n" + fails.join("\n") : "PASS, 0 failures");
process.exit(fails.length ? 1 : 0);
