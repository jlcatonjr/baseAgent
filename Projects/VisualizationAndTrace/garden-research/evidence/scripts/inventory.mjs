// Inventory of every reachable page state of the analytics apps on the review server (synthetic fixtures only).
// For each state: orientation cues, next-step cues, every interactive element, errors, and screenshots.
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE + "/index.mjs");
import fs from "node:fs";
const OUT = new URL(".", import.meta.url).pathname;
const B = "http://127.0.0.1:8765/";
const FX = new URL("../../../../../analytics/fixtures/", import.meta.url).pathname;
const browser = await chromium.launch();
const states = [];
const seen = new Set();

async function capture(id, url, { actions, width = 1280, shot = true } = {}) {
  const ctx = await browser.newContext({ viewport: { width, height: 900 } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("console", (m) => { if (["error", "warning"].includes(m.type())) errors.push(`console: ${m.text()}`); });
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("response", (r) => { if (r.status() >= 400) errors.push(`HTTP ${r.status()} ${r.url().replace(B, "")}`); });
  await page.goto(B + url);
  await page.waitForLoadState("networkidle").catch(() => errors.push("never settled"));
  if (actions) await actions(page);
  await page.waitForTimeout(400);
  const d = await page.evaluate(() => {
    const vis = (e) => { const s = getComputedStyle(e), r = e.getBoundingClientRect(); return s.display !== "none" && s.visibility !== "hidden" && r.width > 0 && r.height > 0; };
    const txt = (s) => { const e = document.querySelector(s); return e && vis(e) ? e.innerText.trim().replace(/\s+/g, " ") : null; };
    const nameOf = (e) => (e.getAttribute("aria-label") || (e.labels && e.labels[0] && e.labels[0].innerText) || e.innerText || e.value || e.getAttribute("title") || "").trim().replace(/\s+/g, " ").slice(0, 90);
    const ctrls = [...document.querySelectorAll('a[href], button, select, input, textarea, summary, [tabindex="0"]')].filter(vis).map((e) => ({
      tag: e.tagName.toLowerCase() + (e.type && e.tagName === "INPUT" ? `:${e.type}` : ""), name: nameOf(e),
      region: e.closest("header") ? "header" : e.closest("#context") ? "context" : e.closest("#open, .panel") ? "data-panel" : e.closest("svg, .chart") ? "chart" : e.closest("table") ? "table" : "main",
      href: e.getAttribute("href"), above: e.getBoundingClientRect().top < innerHeight, disabled: !!e.disabled,
      options: e.tagName === "SELECT" ? e.options.length : undefined, current: e.getAttribute("aria-current") }));
    return {
      title: document.title, h1: txt("h1"), crumbs: txt("#crumbs"), expNav: txt("#exp-nav"), dataLine: txt("#data-line"), status: txt("#status"),
      intro: txt("main p.lede") || txt("main p"), h2: [...document.querySelectorAll("h2")].filter(vis).map((h) => h.innerText.trim()),
      siteCurrent: [...document.querySelectorAll("header a[aria-current]")].map((a) => a.innerText.trim()),
      charts: document.querySelectorAll(".chart svg").length, tables: document.querySelectorAll("table").length,
      empty: [...document.querySelectorAll(".empty-state")].filter(vis).map((e) => e.innerText.trim().slice(0, 120)),
      height: document.body.scrollHeight, controls: ctrls };
  });
  const rec = { id, url: page.url().replace(B, ""), width, errors, ...d };
  if (shot) {
    await page.screenshot({ path: `${OUT}shots/${id}-${width}.png` });
    if (width === 1280) await page.screenshot({ path: `${OUT}shots/${id}-full.png`, fullPage: true });
  }
  states.push(rec);
  await ctx.close();
  return rec;
}
fs.mkdirSync(OUT + "shots", { recursive: true });

// 1. Hub, Results lists, every experiment, the site-nav pages cold.
await capture("hub", "");
await capture("hub-390", "", { width: 390 });
const roots = (await (await fetch(B + "api/roots")).json()).roots;
const EXP = {};
for (const r of roots) {
  await capture(`results-list-${r.label}`, `results/#root=${r.id}`);
  const ctx = await browser.newContext(); const pg = await ctx.newPage();
  await pg.goto(`${B}results/#root=${r.id}`); await pg.waitForLoadState("networkidle"); await pg.waitForTimeout(500);
  const ex = await pg.$$eval("#experiments a[href*='exp=']", (as) => as.map((a) => [a.textContent.trim(), a.getAttribute("href")]));
  await ctx.close();
  EXP[r.label] = ex;
  for (const [n, h] of ex) await capture(`results-exp-${r.label}-${n.replace(/\W+/g, "-").toLowerCase().slice(0, 28)}`, `results/${h}`, { actions: (p) => p.waitForTimeout(800) });
}
await capture("results-exp-390", `results/${EXP["schelling-sweep"][0][1]}`, { width: 390, actions: (p) => p.waitForTimeout(800) });
await capture("results-bad-exp", `results/#root=${roots[0].id}&exp=no-such-experiment`);
for (const p of ["results", "families", "versions", "compare", "conformance", "replay", "run", "ensemble", "accounting"]) await capture(`cold-${p}`, `${p}/index.html`);

// 2. The views of each experiment with a manifest, reached through the experiment bar (hrefs read from the page).
for (const [label, pick] of [["schelling-sweep", 0], ["market", 0], ["llm-accounting", 0], ["examples", 1], ["versions-chain", 5]]) {
  const ctx = await browser.newContext(); const page = await ctx.newPage();
  await page.goto(`${B}results/${EXP[label][pick][1]}`); await page.waitForLoadState("networkidle"); await page.waitForTimeout(500);
  const views = await page.$$eval("#exp-nav a", (as) => as.map((a) => [a.textContent.trim(), a.getAttribute("href")]));
  const fam = await page.$$eval("#families th a", (as) => as.map((a) => a.getAttribute("href")));
  const runs = await page.$$eval("#runs th a", (as) => as.map((a) => a.getAttribute("href")));
  await ctx.close();
  for (const [n, h] of views) {
    const u = new URL(h, `${B}results/`).href.replace(B, "");
    if (!seen.has(u)) { seen.add(u); await capture(`view-${label}-${n.replace(/\W+/g, "-").toLowerCase()}`, u); }
  }
  if (fam[1]) await capture(`view-${label}-family2`, new URL(fam[1], `${B}results/`).href.replace(B, ""));
  for (const [i, h] of runs.entries()) if ([0, 8, 12].includes(i)) await capture(`view-${label}-run${i + 1}`, new URL(h, `${B}results/`).href.replace(B, ""));
}

// 3. Files and examples opened by address, and the hub's examples.
const files = {
  "compare-v1": "compare/index.html?analysis=../fixtures/example.analysis.json",
  "compare-v2": "compare/index.html?analysis=../fixtures/example.analysis.v2.json",
  "compare-v2-levels": "compare/index.html?analysis=../fixtures/example.analysis.v2-levels.json",
  "compare-v2-release": "compare/index.html?analysis=../fixtures/example.analysis.v2-release.json",
  "conformance-file": "conformance/index.html?summary=../fixtures/conformance.json",
  "replay-trace-file": "replay/index.html?trace=../fixtures/schelling-sweep/runs/r01/trace.json",
  "replay-hostile": "replay/index.html?trace=../fixtures/hostile.trace.json",
};
for (const [id, u] of Object.entries(files)) await capture(id, u);
const hubLinks = await (async () => { const ctx = await browser.newContext(); const p = await ctx.newPage(); await p.goto(B); await p.waitForLoadState("networkidle");
  const l = await p.$$eval("main a[href]", (as) => as.map((a) => [a.innerText.trim(), a.getAttribute("href")])); await ctx.close(); return l; })();
for (const [n, h] of hubLinks) if (h && !h.startsWith("#") && !h.startsWith("http") && !seen.has(h)) { seen.add(h); await capture(`hub-link-${n.replace(/\W+/g, "-").toLowerCase().slice(0, 30)}`, h); }

// 4. Opening from disk (the file choosers), and the Compare families nav with a saved choice.
await capture("disk-run-folder", "run/index.html", { actions: async (p) => {
  const inp = p.locator('input[type="file"]').first(); if (await inp.count()) await inp.setInputFiles(FX + "schelling-sweep/manifest.json").catch(() => {}); await p.waitForTimeout(800); } });
await capture("disk-compare-file", "compare/index.html", { actions: async (p) => {
  const inp = p.locator('input[type="file"]').first(); if (await inp.count()) await inp.setInputFiles(FX + "example.analysis.json"); await p.waitForTimeout(800); } });

fs.writeFileSync(OUT + "inventory.json", JSON.stringify(states, null, 1));
await browser.close();
console.log(states.length, "states;", states.filter((s) => s.errors.length).map((s) => `${s.id}: ${s.errors.join(" | ")}`).join("\n"));
