#!/usr/bin/env node
// End-to-end test of the viewer's chart axes (x-axis selector, log scales, skipped ticks) and the DGA ensemble panel,
// served over HTTP by the viewer's own backend (viz/live-server.mjs on a free port), never from file://.
// Method: .claude/skills/d3-explorer/references/playwright-e2e.md. Design: Projects/DistributedGeneticAlgorithms/08-*.md.
//
// Fails (exit 1) on: a console error or warning, a page error, a failed request, an HTTP response >= 400, a request for
// /favicon.ico or a missing <link rel=icon>; a non-UTF-8 document; visible "NaN" / "undefined" / "Infinity" /
// "[object"; an x-axis option, log toggle, burn-in value or ensemble control that throws or draws nothing; a series
// against a varying x not drawn as a path; hidden log points not reported; a chart tooltip that does not open on hover
// or close on Esc; ensemble runs that fail to load; a mean line where x rises and falls, or none where it can be
// computed; a downloaded trace whose series are not one value per frame, or whose ticks repeat (the native column's
// reset used to record its first frame twice); run controls that show the old run's tick during a reset, or let play
// or step act while a reset loads, after a run converges or after a failed load; horizontal page overflow at 320, 400
// or 1280 px; any axe-core violation inside the new controls and panels (when AXE_PATH is set).
//
// Usage:   node tests/e2e/viz_xaxis_e2e.mjs [--report tmp/viz-xaxis-e2e.json] [--headed] [--no-native]
// Env:     PLAYWRIGHT_MODULE (default: resolve 'playwright', then ~/githubrepositories/node_modules/playwright)
//          AXE_PATH          path to axe.min.js (axe checks are reported as skipped without it)
import { spawn } from "node:child_process";
import fs from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..", "..");   // repository root
const args = process.argv.slice(2);
const flag = (k, d) => { const i = args.indexOf("--" + k); return i < 0 ? d : (args[i + 1] && !args[i + 1].startsWith("--") ? args[i + 1] : true); };
const REPORT = path.resolve(ROOT, flag("report", "tmp/viz-xaxis-e2e.json"));   // tmp/ is gitignored
const NATIVE = !flag("no-native", false);
const require = createRequire(import.meta.url);
function loadPlaywright() {
  const tries = [process.env.PLAYWRIGHT_MODULE, "playwright", path.join(os.homedir(), "githubrepositories/node_modules/playwright")].filter(Boolean);
  for (const t of tries) { try { return require(t); } catch { /* next */ } }
  console.error("playwright not found; set PLAYWRIGHT_MODULE"); process.exit(2);
}
const { chromium } = loadPlaywright();
const AXE = process.env.AXE_PATH && fs.existsSync(process.env.AXE_PATH) ? process.env.AXE_PATH : null;

// ---- the viewer's own backend on a free loopback port ----
const port = await new Promise((r) => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => r(p)); }); });
const server = spawn(process.execPath, [path.join(ROOT, "viz/live-server.mjs"), String(port)], { cwd: ROOT, stdio: ["ignore", "pipe", "pipe"] });
await new Promise((resolve, reject) => {
  const t = setTimeout(() => reject(new Error("live-server did not start")), 15000);
  server.stdout.on("data", (b) => { if (String(b).includes("live server on")) { clearTimeout(t); resolve(); } });
  server.on("exit", (c) => reject(new Error(`live-server exited ${c}`)));
});
const BASE = `http://127.0.0.1:${port}/viz/`;

const failures = [], steps = [];
const fail = (where, msg) => failures.push(`${where}: ${msg}`);
const step = async (name, fn) => {
  const before = failures.length;
  try { await fn(); } catch (e) { fail(name, `threw ${e.message.split("\n")[0]}`); }
  steps.push({ name, ok: failures.length === before });
};

const browser = await chromium.launch({ headless: !flag("headed", false) });
const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, acceptDownloads: true });
const page = await ctx.newPage();
const consoleMsgs = [];
// The one allowance: SES lockdown()'s own notice that it removed intrinsics newer than the vendored SES 1.13 knows
// (Chromium's Map/WeakMap getOrInsert*, Date toTemporalInstant). It predates this change (same five lines on main,
// 2026-11-02) and is SES reporting that it hardened the realm, not a page fault. Matched exactly; nothing else passes.
const SES_NOTICE = /^Removing intrinsics\.%(Map|WeakMap|Date)Prototype%\.(getOrInsert|getOrInsertComputed|toTemporalInstant)$/;
// The other: the load failure the native step forces on purpose (it aborts /live?), only while it is forced.
let liveAborted = false;
page.on("console", (m) => {
  if (!["error", "warning"].includes(m.type())) return;
  if (m.type() === "warning" && SES_NOTICE.test(m.text())) return;
  if (liveAborted && m.location()?.url?.includes("/live?")) return;
  consoleMsgs.push(`${m.type()}: ${m.text()}`);
});
page.on("pageerror", (e) => fail("page", `error ${e.message}`));
page.on("requestfailed", (r) => { if (!r.url().includes("/live?")) fail("network", `failed ${r.url()} (${r.failure()?.errorText})`); });
page.on("response", (r) => { if (r.status() >= 400) fail("network", `HTTP ${r.status()} ${r.url()}`); });
page.on("request", (r) => {
  const u = new URL(r.url());
  if (u.pathname === "/favicon.ico") fail("network", "requested /favicon.ico");
  if (!["127.0.0.1", "localhost"].includes(u.hostname) && u.protocol.startsWith("http")) fail("network", `external request ${r.url()}`);
});

const $text = (sel) => page.$eval(sel, (el) => el.textContent);
const selectOptions = (sel) => page.$$eval(`${sel} option`, (os) => os.map((o) => o.value));
const badText = async (where) => {
  const t = await page.evaluate(() => document.body.innerText);
  for (const bad of ["NaN", "undefined", "Infinity", "[object"]) if (new RegExp(`(^|[^A-Za-z])${bad.replace("[", "\\[")}`).test(t)) fail(where, `visible "${bad}"`);
};
// every small chart is an svg with marks (a path or circles) or its title only when that series has no values
const chartsOk = async (where) => {
  const r = await page.$$eval("#charts svg", (svgs) => svgs.map((s) => ({
    title: s.querySelector("text")?.textContent || "", marks: s.querySelectorAll("path:not(.domain), circle").length,
    lines: s.querySelectorAll("path:not(.domain)").length })));
  if (!r.length) fail(where, "no charts");
  const empty = r.filter((c) => c.marks === 0);
  if (empty.length === r.length) fail(where, `every chart is empty: ${JSON.stringify(r.map((c) => [c.title, c.marks]))}, ${await page.textContent("#tick")}, x=${await page.$eval("#xaxis", (e) => e.value)}, logy=${await page.$eval("#logy", (e) => e.checked)}, burnin=${await page.$eval("#burnin", (e) => e.value)}`);
  return r;
};
// Every text #tick shows from now on, each with whether play was held then (FU1: a reset never shows the old count).
const watchTick = () => page.evaluate(() => {
  const el = document.getElementById("tick"), play = document.getElementById("play");
  globalThis.__ticks = [];
  globalThis.__tickObs?.disconnect();
  globalThis.__tickObs = new MutationObserver(() => __ticks.push([el.textContent, play.getAttribute("aria-disabled") === "true"]));
  globalThis.__tickObs.observe(el, { childList: true, characterData: true, subtree: true });
});
const held = (sel) => page.$eval(sel, (b) => b.getAttribute("aria-disabled") === "true");
const waitT0 = () => page.waitForFunction(() => /^t = 0\b/.test(document.getElementById("tick").textContent), null, { timeout: 30000 });
// A held button (FU1): aria-disabled, described by #run-state, which says why, and not styled as live when hovered.
async function heldOk(where, sel, why) {
  const h = await page.$eval(sel, (b) => ({ held: b.getAttribute("aria-disabled") === "true", desc: b.getAttribute("aria-describedby") }));
  if (!h.held || h.desc !== "run-state") fail(where, `${sel} is not held and described by #run-state: ${JSON.stringify(h)}`);
  const st = await page.$eval("#run-state", (el) => ({ role: el.getAttribute("role"), text: el.textContent }));
  if (st.role !== "status" || !why.test(st.text)) fail(where, `#run-state: ${JSON.stringify(st)}`);
  await page.hover(sel, { force: true });
  const c = await page.$eval(sel, (b) => [getComputedStyle(b).borderColor, getComputedStyle(document.getElementById("reset")).borderColor]);
  if (c[0] !== c[1]) fail(where, `${sel} held but its border (${c[0]}) is not the plain one (${c[1]}) on hover`);
}
async function waitTicks(n) {
  await page.waitForFunction((k) => { const m = /t = (\d+)/.exec(document.getElementById("tick").textContent); return m && +m[1] >= k; }, n, { timeout: 60000 });
}
async function runFor(n) {
  await page.click("#play"); await waitTicks(n);
  // pause (pause re-renders), unless the run already stopped by itself: Schelling can converge before the click (at
  // full speed, even between this check and the click). A converged run's play is held since FU1, so the click is
  // forced: Playwright would otherwise wait for an enabled button, and a held play does nothing
  if (/pause/.test(await page.textContent("#play"))) await page.click("#play", { force: true });
  await page.waitForFunction(() => /play/.test(document.getElementById("play").textContent), null, { timeout: 30000 });
}

await step("load over HTTP", async () => {
  const resp = await page.goto(BASE, { waitUntil: "load" });
  if (resp.status() !== 200) fail("load", `HTTP ${resp.status()}`);
  await page.waitForSelector("#charts svg, #charts .empty-note", { timeout: 30000 });
  if (await page.evaluate(() => document.characterSet) !== "UTF-8") fail("load", "document is not UTF-8");
  if (!(await page.$("link[rel=icon]"))) fail("load", "no <link rel=icon>");
});

await step("DGA on Endo.js: run and offer every series as x", async () => {
  await page.selectOption("#model", "dga");
  await page.selectOption("#language", "endojs");
  await page.waitForSelector("#charts svg");
  await page.fill("#speed", "100"); await page.dispatchEvent("#speed", "input");
  await runFor(60);
  const xs = await selectOptions("#xaxis");
  for (const need of ["tick", "cumulative exchanges", "exchanges", "price_dispersion", "population", "births"])
    if (!xs.includes(need)) fail("x options", `missing ${need} (have ${xs.join(", ")})`);
  if (await page.isVisible("#ensemble-panel") !== true) fail("ensemble panel", "not shown for the DGA");
});

await step("every x option draws", async () => {
  for (const x of await selectOptions("#xaxis")) {
    await page.selectOption("#xaxis", x);
    const charts = await chartsOk(`x=${x}`);
    if (charts.some((c) => c.title === x || c.title.startsWith(`${x} by `))) fail(`x=${x}`, "plots the x series against itself");
    if (x !== "tick" && !charts.every((c) => c.title.endsWith(` by ${x}`))) fail(`x=${x}`, "chart titles don't name the x-axis");
    await badText(`x=${x}`);
  }
});

await step("a varying x is drawn as a time-ordered path", async () => {
  await page.selectOption("#xaxis", "population");
  const paths = await page.$$eval("#charts svg", (svgs) => svgs.filter((s) => /joined in time order/.test(s.textContent)).length);
  if (!paths) fail("x=population", "no chart drawn as a path, though population rises and falls");
  await page.selectOption("#xaxis", "cumulative exchanges");
  const noted = await page.$$eval("#charts svg", (svgs) => svgs.filter((s) => /joined in time order/.test(s.textContent)).length);
  if (noted) fail("x=cumulative exchanges", "a never-decreasing x was drawn as a path");
});

await step("log axes hide and report non-positive points", async () => {
  await page.selectOption("#xaxis", "tick");
  await page.check("#logx"); await page.check("#logy");
  await chartsOk("log x+y");
  const note = await page.$$eval("#charts svg", (svgs) => svgs.map((s) => s.textContent).filter((t) => /hidden \(log\)/.test(t)).length);
  if (!note) fail("log x+y", "no chart reports hidden points (tick 0 and zero births must be hidden)");
  await badText("log x+y");
  await page.uncheck("#logx"); await page.uncheck("#logy");
});

await step("skip first N ticks", async () => {
  await page.fill("#burnin", "30"); await page.dispatchEvent("#burnin", "input");
  await chartsOk("burn-in 30");
  const firstTickShown = await page.$$eval("#charts svg .axis", (axes) => axes.length);
  if (!firstTickShown) fail("burn-in 30", "no axes drawn");
  await page.fill("#burnin", "100000"); await page.dispatchEvent("#burnin", "input");
  const r = await page.$$eval("#charts svg", (svgs) => svgs.filter((s) => s.querySelectorAll("path:not(.domain)").length).length);
  if (r) fail("burn-in beyond the run", "charts still draw lines");
  await page.fill("#burnin", "0"); await page.dispatchEvent("#burnin", "input");
});

await step("chart tooltip opens on hover and closes on Esc", async () => {
  await page.selectOption("#xaxis", "cumulative exchanges");
  const rect = await page.$("#charts svg rect");
  await rect.scrollIntoViewIfNeeded();
  const b = await rect.boundingBox();
  await page.mouse.move(b.x + b.width * 0.6, b.y + b.height * 0.5);
  const tip = await page.$eval("#tip", (el) => ({ hidden: el.hidden, text: el.textContent }));
  if (tip.hidden || !/t=\d+/.test(tip.text) || !/cumulative exchanges/.test(tip.text)) fail("tooltip", `bad tooltip: ${JSON.stringify(tip)}`);
  await page.keyboard.press("Escape");
  if (!(await page.$eval("#tip", (el) => el.hidden))) fail("tooltip", "Esc did not close it");
});

await step("controls are reachable by keyboard", async () => {
  await page.focus("#xaxis");
  await page.keyboard.press("ArrowDown");
  const v = await page.$eval("#xaxis", (el) => el.value);
  if (!v) fail("keyboard", "x-axis select has no value after ArrowDown");
  await page.focus("#logx"); await page.keyboard.press("Space");
  if (!(await page.$eval("#logx", (el) => el.checked))) fail("keyboard", "Space did not toggle log x");
  await page.keyboard.press("Space");
  await page.selectOption("#xaxis", "tick");
});

await step("downloaded trace: one value per frame, no repeated tick (Endo.js)", async () => {
  const [dl] = await Promise.all([page.waitForEvent("download"), page.click("#download")]);
  const doc = JSON.parse(fs.readFileSync(await dl.path(), "utf8"));
  checkTrace("endojs trace", doc);
});

function checkTrace(where, doc) {
  const ts = doc.frames.map((f) => f.t);
  if (ts.some((t, i) => i && t <= ts[i - 1])) fail(where, `ticks repeat or go back: ${ts.slice(0, 5).join(",")}…`);
  for (const [k, a] of Object.entries(doc.series || {})) if (a.length !== ts.length) fail(where, `series ${k} has ${a.length} values for ${ts.length} frames`);
  if (!doc.series?.exchanges) fail(where, "no exchanges series");
}

await step("ensemble panel: load, legend, table", async () => {
  await page.click("#ens-details summary");
  await page.waitForSelector("#ens-chart svg", { timeout: 60000 });
  const summary = await $text("#ens-summary");
  if (!/^48 runs × 3 breed sets$/.test(summary.trim())) fail("ensemble", `summary "${summary}" (expected 48 runs, none missing)`);
  const legend = await page.$$eval("#ens-legend .item", (its) => its.map((i) => i.textContent));
  if (legend.length !== 3 || !legend.every((t) => /\(16 runs\)$/.test(t))) fail("ensemble legend", JSON.stringify(legend));
  const rows = await page.$$eval("#ens-table tbody tr", (trs) => trs.length);
  if (rows !== 3) fail("ensemble table", `${rows} rows`);
  const xs = await selectOptions("#xaxis");
  if (!xs.includes("tfp")) fail("ensemble", "ensemble series not offered as x");
  const note = await page.$eval("#ens-note", (el) => ({ role: el.getAttribute("role"), text: el.textContent }));
  if (note.role !== "note" || !/pp\. 19–20/.test(note.text) || !/1,000 ticks/.test(note.text)) fail("ensemble note", JSON.stringify(note));
  const shapes = await page.$$eval("#ens-legend svg path", (ps) => new Set(ps.map((p) => p.getAttribute("d"))).size);
  if (shapes !== 3) fail("ensemble legend", `${shapes} distinct shapes (expected 3: identity not by colour alone)`);
  await page.click("#ens-mean-table-wrap summary");
  const meanRows = await page.$$eval("#ens-mean-table tbody tr", (trs) => trs.length);
  if (meanRows < 3) fail("ensemble mean table", `${meanRows} rows`);
  await page.click("#ens-mean-table-wrap summary");
});

await step("ensemble: every y against tick, cumulative exchanges and population", async () => {
  for (const x of ["tick", "cumulative exchanges", "population"]) {
    await page.selectOption("#xaxis", x);
    for (const y of await selectOptions("#ens-y")) {
      if (y === x) continue;
      await page.selectOption("#ens-y", y);
      const r = await page.$eval("#ens-chart", (el) => ({ paths: el.querySelectorAll("path:not(.domain)").length,
        dots: el.querySelectorAll("circle").length, empty: !!el.querySelector(".empty-note"), text: el.textContent }));
      if (!r.paths && !r.dots && !r.empty) fail(`ensemble x=${x} y=${y}`, "nothing drawn and no empty note");
      const status = await $text("#ens-status");
      if (x === "population" && !/No mean line/.test(status)) fail(`ensemble x=${x} y=${y}`, "no notice that x rises and falls");
      if (x !== "population" && /No mean line/.test(status)) fail(`ensemble x=${x} y=${y}`, `mean missing: ${status}`);
      const finals = await page.$$eval("#ens-final svg > g:not(.axis) path", (ps) => ps.length);   // one marker per run
      // one marker per run that records y (the table's "runs" column); a breed set without y must be named
      const recorded = await page.$$eval("#ens-table tbody tr", (trs) => trs.reduce((a, tr) => a + +tr.children[1].textContent, 0));
      if (finals !== recorded) fail(`ensemble y=${y}`, `final-value strip shows ${finals} runs, the table counts ${recorded}`);
      if (recorded < 48 && !/runs don't record/.test(status)) fail(`ensemble y=${y}`, "a breed set lacks the series but the page doesn't say so");
      if (y === "population" && recorded !== 48) fail("ensemble y=population", `${recorded} runs (expected 48)`);
      await badText(`ensemble x=${x} y=${y}`);
    }
  }
});

await step("ensemble: toggles, log axes and the fit", async () => {
  await page.selectOption("#xaxis", "cumulative exchanges"); await page.selectOption("#ens-y", "tfp");
  await page.check("#logx"); await page.check("#logy"); await page.check("#ens-fit");
  const head = await page.$$eval("#ens-table thead th", (ths) => ths.map((t) => t.textContent));
  if (!head.some((h) => /hidden on the log axis/.test(h))) fail("ensemble table", "no column counting runs hidden on the log axis");
  const runsCol = await page.$$eval("#ens-table tbody tr", (trs) => trs.map((tr) => +tr.children[1].textContent));
  if (!runsCol.every((n) => n === 16)) fail("ensemble table", `run counts change under log y: ${runsCol.join(",")}`);
  if (!/dashed: cubic fit, an estimate/.test(await $text("#ens-key"))) fail("ensemble key", "the fit is not labelled as an estimate");
  const dashed = await page.$$eval("#ens-chart path[stroke-dasharray]", (p) => p.length);
  if (dashed !== 3) fail("ensemble fit", `${dashed} fitted curves (expected 3)`);
  await page.uncheck("#ens-runs"); await page.uncheck("#ens-mean");
  const left = await page.$$eval("#ens-chart path:not(.domain)", (p) => p.length);
  if (left !== 3) fail("ensemble toggles", `with runs and mean off, ${left} paths remain (expected the 3 fits)`);
  await page.uncheck("#ens-fit");
  const none = await page.$eval("#ens-chart", (el) => el.querySelectorAll("path:not(.domain)").length);
  if (none) fail("ensemble toggles", "all layers off but paths remain");
  await page.check("#ens-runs"); await page.check("#ens-mean");
  await badText("ensemble log + fit");
  const hover = await page.$("#ens-chart rect");
  await hover.scrollIntoViewIfNeeded();
  const b = await hover.boundingBox();
  await page.mouse.move(b.x + b.width * 0.5, b.y + b.height * 0.5);
  const tip = await page.$eval("#tip", (el) => ({ hidden: el.hidden, text: el.textContent }));
  if (tip.hidden || !/mean of 16 runs/.test(tip.text)) fail("ensemble tooltip", JSON.stringify(tip));
  await page.keyboard.press("Escape");
  await page.uncheck("#logx"); await page.uncheck("#logy");
});

await step("switching away from the DGA hides the panel and keeps a valid x", async () => {
  await page.selectOption("#xaxis", "tfp");
  await page.selectOption("#model", "schelling");
  // wait for Schelling's own charts: "#charts svg" alone matches the DGA charts still on screen while the reset
  // runs, and the tick readout can still be the DGA's (this race failed 2 of 5 runs on 2026-11-02)
  await page.waitForFunction(() => [...document.querySelectorAll("#charts svg text")].some((t) => t.textContent === "segregation"), null, { timeout: 30000 });
  await waitT0();
  if (await page.isVisible("#ensemble-panel")) fail("schelling", "ensemble panel still shown");
  const x = await page.$eval("#xaxis", (el) => el.value);
  if (x !== "tick") fail("schelling", `x-axis stayed on "${x}", which Schelling doesn't record`);
  await runFor(5);
  await chartsOk("schelling");
});

await step("a converged run: play and step add no tick and redraw nothing until a reset", async () => {
  await page.selectOption("#model", "schelling");
  await page.waitForFunction(() => /^t = \d/.test(document.getElementById("tick").textContent), null, { timeout: 30000 });
  if (!/converged/.test(await $text("#tick"))) {
    await page.click("#play");
    await page.waitForFunction(() => /converged/.test(document.getElementById("tick").textContent), null, { timeout: 60000 });
  }
  const tick = await $text("#tick");
  for (const b of ["#play", "#stepb"]) await heldOk("converged", b, /converged\. Press reset/);
  if (!(await page.getByRole("button", { name: "▶ play" }).count())) fail("converged", "the held play button lost its name");
  await page.evaluate(() => {
    globalThis.__redraws = 0;
    globalThis.__redrawObs = new MutationObserver((ms) => { __redraws += ms.filter((m) => m.addedNodes.length).length; });
    __redrawObs.observe(document.getElementById("charts"), { childList: true, subtree: true });
  });
  await page.click("#play", { force: true });
  await page.click("#stepb", { force: true });
  await page.focus("#play"); await page.keyboard.press("Enter");
  await page.waitForTimeout(600);
  if (await $text("#tick") !== tick) fail("converged", `play or step changed the tick: "${tick}" -> "${await $text("#tick")}"`);
  const redraws = await page.evaluate(() => { __redrawObs.disconnect(); return __redraws; });
  if (redraws) fail("converged", `play or step redrew the charts ${redraws} time(s)`);
  if (!/play/.test(await $text("#play"))) fail("converged", `play started: ${await $text("#play")}`);
  // a live tolerance change can unsettle the run: play and step come back without a reset
  const t = +/t = (\d+)/.exec(tick)[1], before = await page.$eval("#param", (e) => e.value);
  await page.fill("#param", "0.95");
  await page.$eval("#param", (e) => e.dispatchEvent(new Event("change")));
  if (await held("#play") || await $text("#run-state")) fail("converged", "a live tolerance change left play held");
  await runFor(t + 1);
  await page.fill("#param", before);
  await page.$eval("#param", (e) => e.dispatchEvent(new Event("change")));
  // reset releases play (Endo.js loads at once: criterion 4)
  await page.click("#reset");
  await waitT0();
  if (await held("#play") || await held("#stepb") || await $text("#run-state")) fail("converged", "play, step or the status still held after a reset");
  await runFor(2);
});

// FU1: a reset that finds no engine (here, a language the model doesn't offer) holds play, and the error is an alert
await step("no engine for the pair: play and step held, the error announced", async () => {
  await page.$eval("#language", (sel) => { sel.add(new Option("none", "e2e-none")); sel.value = "e2e-none"; sel.dispatchEvent(new Event("change")); });
  await page.waitForFunction(() => document.getElementById("tick").textContent === "run not loaded", null, { timeout: 30000 });
  if (await page.getAttribute("#err", "role") !== "alert" || !/no engine/.test(await $text("#err"))) fail("no engine", `#err: ${await $text("#err")}`);
  for (const b of ["#play", "#stepb"]) await heldOk("no engine", b, /did not load\. Press reset/);
  await page.click("#play", { force: true }); await page.click("#stepb", { force: true });
  if (await $text("#tick") !== "run not loaded") fail("no engine", `play or step changed the tick: ${await $text("#tick")}`);
  await page.$eval("#language", (sel) => { sel.remove(sel.selectedIndex); sel.value = "endojs"; sel.dispatchEvent(new Event("change")); });
  await waitT0();
  if (await held("#play")) fail("no engine", "play still held after a reset that loaded");
});

for (const w of [320, 400, 1280]) {
  await step(`no horizontal overflow at ${w}px`, async () => {
    await page.selectOption("#model", "dga");
    await page.waitForFunction(() => [...document.querySelectorAll("#charts svg text")].some((t) => t.textContent === "population"), null, { timeout: 30000 });
    await page.setViewportSize({ width: w, height: 900 });
    await page.waitForTimeout(250);
    const o = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (o > 0) fail(`width ${w}`, `page overflows horizontally by ${o}px`);
  });
}
await page.setViewportSize({ width: 1280, height: 900 });

if (NATIVE) {
  await step("native C column: series aligned, first frame recorded once", async () => {
    await page.selectOption("#model", "dga");
    await page.selectOption("#language", "c");
    await page.waitForSelector("#charts svg", { timeout: 30000 });
    await runFor(20);
    const [dl] = await Promise.all([page.waitForEvent("download"), page.click("#download")]);
    const doc = JSON.parse(fs.readFileSync(await dl.path(), "utf8"));
    checkTrace("native c trace", doc);
    if (doc.frames[0].t !== 0) fail("native c trace", `first frame t=${doc.frames[0].t}`);
    if (!doc.series["ticks/sec"] || doc.series["ticks/sec"][0] !== null) fail("native c trace", "ticks/sec should be null at the first frame (no rate yet), keeping alignment");
    await page.selectOption("#xaxis", "cumulative exchanges");
    await chartsOk("native c x=cumulative exchanges");
  });
  // A reset leaves the recorder briefly empty (the native first snapshot has no scalars), which used to drop the x
  // choice to tick for good (PR #279 review). Reloaded first, so no ensemble keeps the option on offer.
  await step("native C column: the x choice survives a reset", async () => {
    await page.reload();
    await page.selectOption("#model", "dga");
    await page.selectOption("#language", "c");
    await page.waitForSelector("#charts svg", { timeout: 30000 });
    await runFor(20);
    await page.selectOption("#xaxis", "cumulative exchanges");
    // FU1: while the native process restarts, the tick reads "loading…", never the old run's count, and play and step
    // are held; keyboard focus on play stays there (reset is clicked from script so focus doesn't move to it)
    const old = await $text("#tick");
    await watchTick();
    await page.focus("#play");
    const right = await page.$eval("#reset", (b) => { b.click(); return document.getElementById("tick").textContent; });
    if (right === old) fail("native c reset", `right after the reset click the tick still shows the old run's "${old}"`);
    await waitT0();
    const seen = await page.evaluate(() => { __tickObs.disconnect(); return __ticks; });
    if (seen[0]?.[0] !== "loading…" || !seen[0][1]) fail("native c reset", `the reset's first tick text was ${JSON.stringify(seen[0])}, not "loading…" with play held`);
    if (seen.some(([t]) => t === old)) fail("native c reset", `the old run's "${old}" was shown during the reset: ${JSON.stringify(seen)}`);
    if (seen.some(([t, h]) => t === "loading…" && !h)) fail("native c reset", "play was not held while loading");
    if (await held("#play") || await held("#stepb")) fail("native c reset", "play or step still held after the load");
    const focused = await page.evaluate(() => document.activeElement?.id);
    if (focused !== "play") fail("native c reset", `focus moved from play to ${focused}`);
    await runFor(20);
    const x = await page.$eval("#xaxis", (e) => e.value);
    if (x !== "cumulative exchanges") fail("native c reset", `the x-axis fell back to ${x} after a reset`);
  });
  // FU1: a reset whose load fails shows the failure, not a count, and leaves no engine: play and step do nothing
  // (no request reaches the backend) until a reset succeeds
  await step("native C column: a failed load holds play until a reset", async () => {
    let lives = 0;
    liveAborted = true;
    await page.route("**/live?**", (r) => { lives++; return r.abort(); });
    try {
      await page.click("#reset");
      await page.waitForFunction(() => document.getElementById("tick").textContent === "run not loaded", null, { timeout: 30000 });
      if (!(await $text("#err")).startsWith("load failed")) fail("native c failed load", `#err: ${await $text("#err")}`);
      for (const b of ["#play", "#stepb"]) await heldOk("native c failed load", b, /did not load\. Press reset/);
      const n = lives;
      await page.click("#play", { force: true }); await page.click("#stepb", { force: true });
      await page.waitForTimeout(600);
      if (lives !== n) fail("native c failed load", `play or step reached the backend ${lives - n} time(s)`);
      if (await $text("#tick") !== "run not loaded") fail("native c failed load", `tick: ${await $text("#tick")}`);
    } finally { await page.unroute("**/live?**"); liveAborted = false; }
    await page.click("#reset");
    await waitT0();
    if (await held("#play")) fail("native c failed load", "play still held after a reset that loaded");
    await runFor(3);
  });
}

let axe = "skipped (AXE_PATH not set)";
if (AXE) {
  await step("axe-core: the new controls and panels", async () => {
    await page.selectOption("#model", "dga"); await page.selectOption("#language", "endojs");
    await page.waitForSelector("#charts svg");
    if (!(await page.$eval("#ens-details", (d) => d.open))) await page.click("#ens-details summary");
    await page.waitForSelector("#ens-chart svg");
    await page.addScriptTag({ path: AXE });
    const res = await page.evaluate(() => globalThis.axe.run({ include: [[".viewbar"], ["#chart-panel"], ["#ensemble-panel"]] },
      { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] } }));
    axe = `${res.violations.length} violations in .viewbar, #chart-panel, #ensemble-panel`;
    for (const v of res.violations) fail("axe", `${v.id} (${v.impact}): ${v.nodes.length} node(s), e.g. ${v.nodes[0].target.join(" ")}`);
  });
}

for (const m of consoleMsgs) fail("console", m);
await browser.close();
server.kill("SIGTERM");

const report = { page: "viz/index.html", served: BASE, when: new Date().toISOString(), steps, axe, failures };
fs.mkdirSync(path.dirname(REPORT), { recursive: true });
fs.writeFileSync(REPORT, JSON.stringify(report, null, 1) + "\n");
console.log(`${failures.length ? "FAIL" : "PASS"} — ${steps.length} steps, ${failures.length} failures; axe: ${axe}`);
for (const f of failures) console.log("  - " + f);
process.exit(failures.length ? 1 : 0);
