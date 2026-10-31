// Main paths P1–P13, P22, P23, P26, P30, P34, P35, P38, P40, P41 at 1280 px, light theme.
import { journey, done, B } from "./walk.mjs";
const roots = (await (await fetch(B + "api/roots")).json()).roots;
const RID = Object.fromEntries(roots.map((r) => [r.label, r.id]));
const openExp = async (p, label, name) => {
  await p.goto(`${B}results/#root=${RID[label]}`); await p.waitForLoadState("networkidle"); await p.waitForTimeout(400);
  await p.getByRole("link", { name, exact: true }).first().click();
};

await journey("P1", "first visit: the hub", async (p, step, note) => {
  await step("open the hub", (p) => p.goto(B));
  const s = await p.textContent("#server").catch(() => null); note(`server line: ${s}`);
  note(`hub words: ${(await p.evaluate(() => document.querySelector("main").innerText.split(/\s+/).length))}`);
  await step("full page", null, { full: true });
});

await journey("P2", "hub → Results → folder → filter → experiment", async (p, step, note) => {
  await step("hub", (p) => p.goto(B));
  await step("click Open Results", (p) => p.click("a.primary"));
  await step("choose folder schelling-sweep", (p) => p.selectOption("#root", { label: "schelling-sweep" }));
  await step("choose folder examples", (p) => p.selectOption("#root", { label: "examples" }));
  await step("filter 'density'", (p) => p.fill("#filter, input[type=search]", "density"));
  await step("clear filter", (p) => p.fill("#filter, input[type=search]", ""));
  await step("open Threshold sweep", (p) => p.getByRole("link", { name: "Threshold sweep", exact: true }).click(), { full: true });
  note(`h1 vs experiment: ${await p.textContent("h1")} / ${await p.textContent("#detail h2, main h2").catch(() => "")}`);
  await step("Back", (p) => p.goBack());
  await step("Forward", (p) => p.goForward());
  await step("reload", (p) => p.reload());
  await step("All experiments in examples", (p) => p.getByRole("link", { name: /^All experiments in/ }).click());
});

await journey("P3", "experiment → One family → each control → back up", async (p, step, note) => {
  await step("open schelling-sweep experiment", (p) => openExp(p, "schelling-sweep", "schelling-sweep"));
  await step("click a family name in the families table", (p) => p.locator("#families th a").nth(1).click());
  await step("full page of One family", null, { full: true });
  const reps = await p.$$eval("#reporter option", (o) => o.map((x) => x.textContent)); note(`reporters: ${reps.join(" | ")}`);
  await step("Reporter → second", (p) => p.selectOption("#reporter", { index: 1 }));
  await step("Band → 25–75", (p) => p.selectOption("#band", { index: 1 }));
  await step("Statistic → mean from warm-up", (p) => p.selectOption("#stat", { value: "window" }));
  await step("Warm-up → 3", (p) => p.fill("#warmup", "3").then(() => p.press("#warmup", "Tab")));
  note(`address keeps: ${p.url().replace(B, "")}`);
  await step("reload keeps choices?", (p) => p.reload());
  note(`after reload: reporter=${await p.inputValue("#reporter")} band=${await p.inputValue("#band")} stat=${await p.inputValue("#stat")} warmup=${await p.inputValue("#warmup")}`);
  await step("Family (setting) → another", (p) => p.selectOption("#config", { index: 2 }).catch(() => p.selectOption("select[id*=config], #family", { index: 2 })));
  await step("hover a trajectory point (tooltip)", async (p) => { const c = p.locator(".chart circle").first(); await c.hover(); });
  note(`tooltip: ${await p.locator(".tooltip, [role=tooltip]").first().textContent().catch(() => "none")}`);
  await step("breadcrumb → experiment", (p) => p.locator("#crumbs a").nth(2).click());
});

await journey("P4+P26", "experiment → run → replay its trace → back", async (p, step, note) => {
  await step("open schelling-sweep experiment", (p) => openExp(p, "schelling-sweep", "schelling-sweep"));
  await step("click run r09 (censored)", (p) => p.getByRole("link", { name: "Open run r09" }).click());
  await step("One run full page", null, { full: true });
  await step("Run chooser → r10", (p) => p.selectOption("#run", { label: /r10/ }).catch(() => p.selectOption("#run", { index: 9 })));
  await step("its family", (p) => p.getByRole("link", { name: "its family" }).click());
  await step("Back to run", (p) => p.goBack());
  await step("replay its trace", (p) => p.getByRole("link", { name: "replay its trace" }).click());
  note(`lone trace: crumbs=${await p.locator("#crumbs").textContent().catch(() => "none")} data=${await p.locator("#data-line").textContent().catch(() => "none")}`);
  await step("Back", (p) => p.goBack());
  await step("open r13 (failed, no trace)", (p) => p.goto(p.url().replace(/run=r\d+/, "run=r13")));
});

await journey("P5+P35", "Replay seeds: play, step, scrub, speed, family", async (p, step, note) => {
  await step("open schelling-sweep experiment", (p) => openExp(p, "schelling-sweep", "schelling-sweep"));
  await step("Replay seeds of the first family", (p) => p.getByRole("link", { name: /^Replay seeds of/ }).first().click(), { full: true });
  await step("Play", (p) => p.click("#play"));
  await step("Speed while playing", (p) => p.selectOption("#speed", { index: 2 }).catch(() => {}));
  await p.waitForTimeout(1500);
  await step("after 1.5 s", null);
  await step("Pause", (p) => p.click("#play"));
  await step("step back ×3", async (p) => { for (let i = 0; i < 3; i++) await p.click("#back"); });
  await step("slider by keyboard End", async (p) => { await p.focus("input[type=range]"); await p.keyboard.press("End"); });
  await step("step forward at the end", (p) => p.click("#fwd"));
  await step("Series → second", (p) => p.selectOption("#series", { index: 1 }).catch(() => {}));
  await step("Family (setting) → third", (p) => p.selectOption("#config", { index: 2 }).catch(() => {}));
  note(`address: ${p.url().replace(B, "")}`);
  await step("reload (series/tick kept?)", (p) => p.reload());
});

await journey("P6+P34", "tick families → tray → compare → reference → remove", async (p, step, note) => {
  await step("open examples / Threshold sweep", (p) => openExp(p, "examples", "Threshold sweep"));
  await step("tick first family", (p) => p.locator("#families input[type=checkbox]").nth(0).check());
  note(`nav: ${await p.locator("[data-nav=compare-families]").textContent()}`);
  await step("tick second family", (p) => p.locator("#families input[type=checkbox]").nth(1).check());
  await step("tray in view?", (p) => p.locator("#basket-panel").scrollIntoViewIfNeeded());
  await step("Compare these N families", (p) => p.getByRole("link", { name: /^Compare these/ }).click(), { full: true });
  await step("Reference family → second", (p) => p.selectOption("#ref", { index: 1 }));
  await step("Statistic → window, warm-up 2", async (p) => { await p.selectOption("#stat", { value: "window" }); await p.fill("#warmup", "2"); await p.press("#warmup", "Tab"); });
  note(`address: ${p.url().replace(B, "")}`);
  await step("nav Compare families (from elsewhere)", (p) => p.click("[data-nav=compare-families]"));
  await step("back to Results; remove one from tray", async (p) => { await openExp(p, "examples", "Threshold sweep"); await p.getByRole("button", { name: /^remove/ }).first().click(); });
  note(`nav after remove: ${await p.locator("[data-nav=compare-families]").textContent()}`);
  await step("Compare families from nav with one chosen", (p) => p.click("[data-nav=compare-families]"));
  await step("Remove it", (p) => p.getByRole("button", { name: "Remove it" }).click());
});

await journey("P7+P38", "Compare its families tab; four families (small multiples)", async (p, step) => {
  await step("open schelling-sweep experiment", (p) => openExp(p, "schelling-sweep", "schelling-sweep"));
  await step("Compare its families tab", (p) => p.locator("#exp-nav a", { hasText: "Compare its families" }).click(), { full: true });
});

await journey("P8+P30", "Run accounting: filters, reasons, all runs, download, a run", async (p, step, note) => {
  await step("open schelling-sweep experiment", (p) => openExp(p, "schelling-sweep", "schelling-sweep"));
  await step("Run accounting tab", (p) => p.locator("#exp-nav a", { hasText: "Run accounting" }).click(), { full: true });
  const sels = await p.$$eval("main select", (ss) => ss.map((s) => `${s.id}: ${s.labels[0]?.innerText} = ${s.value}`)); note(`selects: ${sels.join(" | ")}`);
  await step("Count as → failed only", (p) => p.locator("main select").nth(1).selectOption({ index: 1 }));
  await step("Show → censored", (p) => p.locator("main select").last().selectOption({ index: 2 }));
  note(`address: ${p.url().replace(B, "")}`);
  await step("open the download table and download CSV", async (p) => {
    const d = p.locator("details", { hasText: "runs (for download)" }); await d.locator("summary").click();
    const [dl] = await Promise.all([p.waitForEvent("download"), d.getByRole("button", { name: "Download CSV" }).click()]);
    note(`download: ${dl.suggestedFilename()}`);
  });
  await step("click a run id in All runs", (p) => p.locator("#all-runs th a, table th a[href*='run/']").first().click());
});

await journey("P9", "compare across two experiments", async (p, step, note) => {
  await step("baseline: tick", async (p) => { await openExp(p, "versions-chain", "Baseline"); await p.locator("#families input[type=checkbox]").first().check(); });
  await step("baseline rerun: tick", async (p) => { await openExp(p, "versions-chain", "Baseline rerun"); await p.locator("#families input[type=checkbox]").first().check(); });
  await step("Compare these 2 families", (p) => p.getByRole("link", { name: /^Compare these/ }).click(), { full: true });
  note(`crumbs: ${await p.locator("#crumbs").textContent().catch(() => "none")}; exp-nav: ${await p.locator("#exp-nav").textContent().catch(() => "none")}`);
});

await journey("P10", "Versions → lineage → experiment", async (p, step) => {
  await step("nav Versions", async (p) => { await p.goto(B + "results/"); await p.waitForLoadState("networkidle"); await p.getByRole("link", { name: "Versions", exact: true }).click(); });
  await step("folder versions-chain", (p) => p.selectOption("#root", { label: "versions-chain" }), { full: true });
  await step("open 'Baseline revision' link", (p) => p.getByRole("link", { name: /Baseline revision/ }).first().click());
  await step("Back", (p) => p.goBack());
  await step("supersedes link", (p) => p.locator("a[href^='#v-']").first().click());
});

await journey("P11–P13", "Open a file: Analysis file, Conformance, Trace replay", async (p, step, note) => {
  await step("nav Analysis file (empty)", async (p) => { await p.goto(B); await p.getByRole("link", { name: "Analysis file", exact: true }).click(); }, { full: true });
  await step("try the example", (p) => p.getByRole("link", { name: "try the example" }).click(), { full: true });
  await step("nav Conformance → example", async (p) => { await p.getByRole("link", { name: "Conformance", exact: true }).click(); await p.getByRole("link", { name: "try the example" }).click(); }, { full: true });
  await step("nav Trace replay → example", async (p) => { await p.getByRole("link", { name: "Trace replay", exact: true }).click(); await p.getByRole("link", { name: "try the example" }).click(); }, { full: true });
  note(`trace example url: ${p.url().replace(B, "")}`);
});

await journey("P22", "phased and LLM data", async (p, step, note) => {
  await step("open augmented-synthetic", (p) => openExp(p, "llm-accounting", "augmented-synthetic"), { full: true });
  await step("One family tab", (p) => p.locator("#exp-nav a", { hasText: "One family" }).click());
  note(`phase options: ${await p.$$eval("#phase option", (o) => o.map((x) => x.textContent).join(" | ")).catch(() => "none")}`);
  await step("Phase → pilot", (p) => p.selectOption("#phase", { index: 1 }));
  note(`address after phase: ${p.url().replace(B, "")}`);
  await step("Run accounting tab", (p) => p.locator("#exp-nav a", { hasText: "Run accounting" }).click(), { full: true });
  await step("Compare its families tab", (p) => p.locator("#exp-nav a", { hasText: "Compare its families" }).click(), { full: true });
  await step("Replay seeds tab (no traces)", (p) => p.locator("#exp-nav a", { hasText: "Replay seeds" }).click());
});

await journey("P23", "market data", async (p, step) => {
  await step("open cda-market", (p) => openExp(p, "market", "cda-market"));
  await step("first run", (p) => p.locator("#runs th a").first().click(), { full: true });
  await step("Replay seeds tab", (p) => p.locator("#exp-nav a", { hasText: "Replay seeds" }).click(), { full: true });
  await step("One family tab", (p) => p.locator("#exp-nav a", { hasText: "One family" }).click(), { full: true });
});

await journey("P41+P37", "one-family experiment; choosers with one option", async (p, step, note) => {
  await step("open Baseline (single setting)", (p) => openExp(p, "versions-chain", "Baseline"));
  note(`tabs: ${await p.locator("#exp-nav").textContent()}`);
  await step("One family tab", (p) => p.locator("#exp-nav a", { hasText: "One family" }).click(), { full: true });
  await step("One run tab", (p) => p.locator("#exp-nav a", { hasText: "One run" }).click());
});

await done("journeys-a");
