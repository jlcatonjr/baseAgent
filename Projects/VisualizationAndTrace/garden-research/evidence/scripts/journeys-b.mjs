// Edge and access paths: P4 (run chooser), P8 (Show), P9, P11–P13, P14, P16, P17/P25, P24, P27, P28, P31, P33, P40,
// plus P19/P36 (390, 320, reduced motion), P20 (keyboard), P21/P32 (dark).
import { journey, done, B, FX } from "./walk.mjs";
const SC = new URL(".", import.meta.url).pathname;
const roots = (await (await fetch(B + "api/roots")).json()).roots;
const RID = Object.fromEntries(roots.map((r) => [r.label, r.id]));
const openExp = async (p, label, name) => {
  await p.goto(`${B}results/#root=${RID[label]}`); await p.waitForLoadState("networkidle"); await p.waitForTimeout(500);
  await p.getByRole("link", { name, exact: true }).first().click(); await p.waitForTimeout(800);
};
const nav = (p, name) => p.locator("header").getByRole("link", { name, exact: true }).click();

await journey("P4b", "run chooser and family filter on One run", async (p, step, note) => {
  await step("open run r01 by link", (p) => p.goto(B + "run/index.html?manifest=../fixtures/schelling-sweep/manifest.json&run=r01"));
  note(`run options: ${await p.$$eval("#run option", (o) => o.map((x) => x.textContent).join(" | "))}`);
  note(`family filter options: ${await p.$$eval("#run-config option", (o) => o.map((x) => x.textContent).join(" | "))}`);
  await step("Family (setting) → #2", (p) => p.selectOption("#run-config", { index: 2 }));
  note(`run options now: ${await p.$$eval("#run option", (o) => o.map((x) => x.textContent).join(" | "))}; url ${p.url().replace(B, "")}`);
  await step("Run → second option", (p) => p.selectOption("#run", { index: 1 }));
});

await journey("P8b", "Run accounting Show filter and address", async (p, step, note) => {
  await step("open accounting", (p) => p.goto(B + "accounting/index.html?manifest=../fixtures/schelling-sweep/manifest.json"));
  await step("Show → censored", (p) => p.selectOption("#filter", { label: "censored" }));
  note(`rows shown: ${await p.locator("#all-runs tbody tr, section:has(h2:text('All runs')) tbody tr").count()} url ${p.url().replace(B, "")}`);
  await step("reload", (p) => p.reload());
  note(`after reload Show = ${await p.inputValue("#filter")}`);
});

await journey("P9b", "compare across two experiments (waiting for the families)", async (p, step, note) => {
  await step("baseline: tick", async (p) => { await openExp(p, "versions-chain", "Baseline"); await p.locator("#families input[type=checkbox]").first().check(); });
  await step("All experiments → Baseline rerun", async (p) => { await p.getByRole("link", { name: /^All experiments in/ }).click(); await p.waitForTimeout(500); await p.getByRole("link", { name: "Baseline rerun", exact: true }).click(); await p.waitForTimeout(800); });
  note(`tray on arrival: ${(await p.locator("#basket-panel").innerText()).replace(/\s+/g, " ")}`);
  await step("tick rerun", (p) => p.locator("#families input[type=checkbox]").first().check());
  note(`tray after: ${(await p.locator("#basket-panel").innerText()).replace(/\s+/g, " ")}`);
  await step("Compare these 2 families", (p) => p.getByRole("link", { name: /^Compare these/ }).click(), { full: true });
  note(`crumbs: ${await p.locator("#crumbs").innerText().catch(() => "none")}; tabs: ${await p.locator("#exp-nav").innerText().catch(() => "none")}`);
});

await journey("P11-13", "Open a file pages: empty, example, from disk, bad files", async (p, step, note) => {
  await step("nav Analysis file (empty)", async (p) => { await p.goto(B); await nav(p, "Analysis file"); }, { full: true });
  await step("try the example", (p) => p.getByRole("link", { name: "try the example" }).click());
  await step("Open other data → wrong schema file", async (p) => { await p.locator("summary", { hasText: "Open other data" }).click(); await p.locator("input[type=file]").first().setInputFiles(`${SC}bad/wrong-schema.json`); });
  await step("not-JSON file", (p) => p.locator("input[type=file]").first().setInputFiles(`${SC}bad/not-json.json`));
  await step("nav Conformance → example", async (p) => { await nav(p, "Conformance"); await p.getByRole("link", { name: "try the example" }).click(); }, { full: true });
  await step("nav Trace replay (empty)", (p) => nav(p, "Trace replay"), { full: true });
  await step("Trace replay → example", (p) => p.getByRole("link", { name: "try the example" }).click(), { full: true });
});

await journey("P14", "view pages opened with no data", async (p, step, note) => {
  for (const pg of ["run", "ensemble", "accounting", "families"]) {
    await step(`${pg} cold`, (p) => p.goto(`${B}${pg}/index.html`));
    note(`${pg}: intro=${await p.locator("main p").first().innerText().catch(() => "")} | main links=${await p.$$eval("main a", (a) => a.map((x) => x.textContent.trim()).join(" / "))}`);
  }
});

await journey("P16", "incomplete and withheld experiments", async (p, step, note) => {
  await step("Interrupted example", (p) => openExp(p, "examples", "Interrupted example"), { full: true });
  await step("withheld import list", (p) => p.goto(`${B}results/#root=${RID["exp1-synthetic-import"]}`), { full: true });
  await step("withheld experiment", (p) => p.locator("#experiments a[href*='exp=']").first().click(), { full: true });
  note(`detail text: ${(await p.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 600)}`);
});

await journey("P17-25", "bad addresses", async (p, step, note) => {
  await step("unknown experiment", (p) => p.goto(`${B}results/#root=${RID.examples}&exp=no-such`));
  await step("unknown folder id", (p) => p.goto(`${B}results/#root=ffffffffffff`));
  await step("unknown run", (p) => p.goto(B + "run/index.html?manifest=../fixtures/schelling-sweep/manifest.json&run=r99"));
  await step("unknown family", (p) => p.goto(B + "ensemble/index.html?manifest=../fixtures/schelling-sweep/manifest.json&config=zzz"));
  await step("missing manifest", (p) => p.goto(B + "ensemble/index.html?manifest=../fixtures/nowhere/manifest.json"));
  await step("absolute manifest URL", (p) => p.goto(B + "run/index.html?manifest=https://example.com/manifest.json"));
  await step("a single ?f=", (p) => p.goto(B + "families/index.html?f=" + encodeURIComponent("../fixtures/schelling-sweep/manifest.json|26424a9dceadbcb0")));
  await step("unknown reporter in address", (p) => p.goto(B + "ensemble/index.html?manifest=../fixtures/schelling-sweep/manifest.json&reporter=nope"));
});

await journey("P27-28", "open from disk after a link; bad folders", async (p, step, note) => {
  await step("One run of schelling-sweep by link", (p) => p.goto(B + "run/index.html?manifest=../fixtures/schelling-sweep/manifest.json&run=r01"));
  await step("Open other data → versions-chain baseline folder", async (p) => { await p.locator("summary", { hasText: "Open other data" }).click(); await p.locator("input[type=file][webkitdirectory]").setInputFiles(`${FX}results-versions/experiments/20261030-000000-baseline`); }, { full: true });
  note(`after disk open: crumbs=${await p.locator("#crumbs").innerText().catch(() => "none")} | data=${await p.locator("#data-line").innerText().catch(() => "none")} | h2=${await p.locator("main h2").nth(1).innerText().catch(() => "")} | url=${p.url().replace(B, "")}`);
  await step("reload", (p) => p.reload());
  note(`after reload: data=${await p.locator("#data-line").innerText().catch(() => "none")}`);
  await step("One family: open tampered folder", async (p) => { await p.goto(B + "ensemble/index.html"); await p.locator("summary", { hasText: "Open from your disk" }).click(); await p.locator("input[type=file][webkitdirectory]").setInputFiles(`${SC}bad/tampered`); });
  await step("One family: folder with no manifest", (p) => p.locator("input[type=file][webkitdirectory]").setInputFiles(`${SC}bad/no-manifest`));
});

await journey("P24", "results server: no folders, a missing folder, not running", async (p, step, note) => {
  for (const [port, what] of [[8766, "no folders"], [8767, "missing folder"], [8768, "no results server"]]) {
    await step(`hub (${what})`, (p) => p.goto(`http://127.0.0.1:${port}/`));
    note(`${what} hub server line: ${await p.locator("#server").innerText().catch(() => "none")}`);
    await step(`Results (${what})`, (p) => p.goto(`http://127.0.0.1:${port}/results/`), { full: true });
    await step(`Versions (${what})`, (p) => p.goto(`http://127.0.0.1:${port}/versions/`));
    await step(`Compare families (${what})`, (p) => p.goto(`http://127.0.0.1:${port}/families/`));
  }
});

await journey("P31", "tooltip by focus, Esc, at the edge", async (p, step, note) => {
  await step("One family", (p) => p.goto(B + "ensemble/index.html?manifest=../fixtures/schelling-sweep/manifest.json"));
  await step("Tab to the first chart mark", async (p) => { await p.locator(".chart [tabindex='0']").first().focus(); });
  note(`tooltip on focus: ${await p.locator(".tooltip").first().innerText().catch(() => "none")}`);
  await step("Esc", (p) => p.keyboard.press("Escape"));
  note(`tooltip visible after Esc: ${await p.locator(".tooltip").first().isVisible().catch(() => false)}`);
  note(`tab stops in charts on this page: ${await p.locator(".chart [tabindex='0']").count()}`);
  await step("focus last mark of last chart (edge)", (p) => p.locator(".chart [tabindex='0']").last().focus());
});

await journey("P33", "release banners", async (p, step, note) => {
  await step("analysis file naming a release", (p) => p.goto(B + "compare/index.html?analysis=../fixtures/example.analysis.v2-release.json"), { full: true });
  note(`banner: ${await p.locator(".release, [class*=release]").first().innerText().catch(() => "none")}`);
  await step("Open other data → the v1 example (banner cleared?)", async (p) => { await p.locator("summary", { hasText: "Open other data" }).click(); await p.locator("input[type=file]").first().setInputFiles(`${FX}example.analysis.json`); });
  note(`banner after: ${await p.locator(".release, [class*=release]").first().innerText().catch(() => "none")}`);
});

await journey("P20", "keyboard only: hub → Results → experiment → family", async (p, step, note) => {
  await step("hub", (p) => p.goto(B));
  let n = 0; const seq = [];
  for (; n < 40; n++) { await p.keyboard.press("Tab"); const f = await p.evaluate(() => (document.activeElement.innerText || document.activeElement.getAttribute("aria-label") || "").trim().slice(0, 30)); seq.push(f); if (f === "Open Results") break; }
  note(`tabs to "Open Results" on the hub: ${n + 1} (${seq.join(" › ")})`);
  await step("Enter", (p) => p.keyboard.press("Enter"));
  const s2 = []; let m = 0;
  for (; m < 40; m++) { await p.keyboard.press("Tab"); const f = await p.evaluate(() => (document.activeElement.innerText || "").trim().slice(0, 30)); s2.push(f); if (f === "Threshold sweep") break; }
  note(`tabs from Results load to "Threshold sweep": ${m + 1} (${s2.join(" › ")})`);
  await step("Enter on experiment", (p) => p.keyboard.press("Enter"));
  const s3 = []; let k = 0;
  for (; k < 60; k++) { await p.keyboard.press("Tab"); const f = await p.evaluate(() => (document.activeElement.innerText || "").trim().slice(0, 30)); s3.push(f); if (/^#0: threshold/.test(f)) break; }
  note(`tabs from experiment heading to its first family: ${k + 1} (${s3.join(" › ")})`);
  await step("Enter on family", (p) => p.keyboard.press("Enter"));
  const s4 = []; let q = 0;
  for (; q < 80; q++) { await p.keyboard.press("Tab"); const f = await p.evaluate(() => `${document.activeElement.tagName}:${(document.activeElement.innerText || document.activeElement.getAttribute("aria-label") || "").trim().slice(0, 25)}`); s4.push(f); if (/^SELECT/.test(f)) break; }
  note(`tabs on One family to the first chooser: ${q + 1} (${s4.join(" › ")})`);
});

for (const [w, id] of [[390, "P19-390"], [320, "P36-320"]]) {
  await journey(id, `narrow: hub, Results, experiment, One family, One run, replay`, async (p, step, note) => {
    await step("hub", (p) => p.goto(B));
    await step("Results", (p) => p.goto(B + "results/"));
    await step("experiment", (p) => openExp(p, "schelling-sweep", "schelling-sweep"));
    note(`horizontal scroll at experiment: ${await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)}`);
    await step("One family", (p) => p.goto(B + "ensemble/index.html?manifest=../fixtures/schelling-sweep/manifest.json"));
    await step("One run", (p) => p.goto(B + "run/index.html?manifest=../fixtures/schelling-sweep/manifest.json&run=r09"));
    await step("Replay seeds", (p) => p.goto(B + "replay/index.html?manifest=../fixtures/schelling-sweep/manifest.json"));
    await step("Compare families", (p) => p.goto(B + "families/index.html?" + ["26424a9dceadbcb0", "2163c3ec4097060d", "7d2196a0d122b488"].map((c) => "f=" + encodeURIComponent(`../fixtures/schelling-sweep/manifest.json|${c}`)).join("&")));
    note(`horizontal scroll at compare: ${await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)}`);
  }, { width: w, height: 760 });
}

await journey("P21-32", "dark theme on each page", async (p, step) => {
  for (const [n, u] of [["hub", ""], ["experiment", `results/#root=${RID["schelling-sweep"]}`], ["family", "ensemble/index.html?manifest=../fixtures/schelling-sweep/manifest.json"], ["run-market", "run/index.html?manifest=../fixtures/cda-market/manifest.json&run=r1"], ["replay", "replay/index.html?manifest=../fixtures/schelling-sweep/manifest.json"], ["accounting", "accounting/index.html?manifest=../fixtures/schelling-sweep/manifest.json"], ["compare-v2", "compare/index.html?analysis=../fixtures/example.analysis.v2.json"]])
    await step(`dark ${n}`, (p) => p.goto(B + u), { full: n === "run-market" });
}, { scheme: "dark" });

await done("journeys-b");
