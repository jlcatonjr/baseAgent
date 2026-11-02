// e2e checks for the path calls to action (tmp/by-week/2026-W44/paths-cta/path-map.md §2, §4), implementer D: Replay
// and Compare families. Per state: the primary's name and target, the secondary set, at most one primary in main.
// mutations.d/cta_d.mjs proves each check.
export function register({ check, MAN, ROOT, path, fs }) {
  const sweep = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/schelling-sweep/manifest.json"), "utf8"));
  const THRESH = "experiments/20261030-000000-threshold-sweep";
  const thresh = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/results-root", THRESH, "manifest.json"), "utf8"));
  const settle = async (page, ms = 600) => { await page.waitForLoadState("networkidle"); await page.waitForTimeout(ms); };
  // The bar in `scope`: its primary {text, href} (null if none) and its secondary steps' names, in order.
  const bar = (page, scope = "main") => page.evaluate((sc) => {
    const box = document.querySelector(sc);
    const vis = (e) => e.offsetParent !== null;
    const p = [...(box?.querySelectorAll("nav.next-steps .cta.primary") ?? [])].filter(vis)[0] ?? null;
    return { primary: p ? { text: p.textContent, href: p.getAttribute("href"), tag: p.tagName } : null,
      secondary: [...(box?.querySelectorAll("nav.next-steps .cta.secondary") ?? [])].filter(vis).map((s) => s.textContent),
      hrefs: Object.fromEntries([...(box?.querySelectorAll("nav.next-steps .cta") ?? [])].filter(vis).map((s) => [s.textContent, s.getAttribute("href")])),
      primaries: [...document.querySelectorAll("main .cta.primary")].filter(vis).length };
  }, scope);
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const onePrimary = (name, b) => check(name, "at most one primary step in main", b.primaries <= 1, String(b.primaries));
  const serve = async (page, file, doc) => {
    await page.route(`**/${file}`, (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(doc) }));
    await page.reload();
    await settle(page);
  };
  return {
    pages: {
      "cta-d-seeds": { url: `replay/index.html?manifest=${MAN}` },
      "cta-d-one-run": { url: `replay/index.html?manifest=${MAN}&run=r09` },
      "cta-d-no-traces": { url: `replay/index.html?manifest=${MAN}&config=0804acdd8dd7e682` },
      "cta-d-lone-file": { url: "replay/index.html?trace=../fixtures/schelling-sweep/runs/r01/trace.json" },
      "cta-d-families": { url: `families/index.html?${sweep.configs.slice(0, 3).map((c) => `f=${encodeURIComponent(`${MAN}|${c.config_id}`)}`).join("&")}` },
      "cta-d-one-link": { url: `families/index.html?f=${encodeURIComponent(`${MAN}|26424a9dceadbcb0`)}` },
      // opened from Results, as a reader would, so the page starts with nothing chosen
      "cta-d-choice": { url: "results/index.html", results: true },
    },
    tests: {
      // Replay seeds: Open this family; Compare its families; Open run accounting only when a run saved no trace; each
      // seed's "Open run rNN".
      async "cta-d-seeds"(page) {
        const name = "cta-d-seeds", cfg = sweep.configs[0].config_id;
        let b = await bar(page, "#next");
        check(name, "the primary is Open this family, at this family", b.primary?.text === "Open this family" && b.primary.tag === "A" &&
          /ensemble\/index\.html\?/.test(b.primary.href) && b.primary.href.includes(`config=${cfg}`), JSON.stringify(b.primary));
        check(name, "the secondary steps: Compare its families (all its families)", same(b.secondary, ["Compare its families"]) &&
          (b.hrefs["Compare its families"].match(/[?&]f=/g) ?? []).length === sweep.configs.length, JSON.stringify(b));
        onePrimary(name, b);
        const acts = await page.$$eval("#grids figure .row-action", (as) => as.map((a) => [a.textContent, a.getAttribute("href")]));
        const want = sweep.runs.filter((r) => r.config_id === cfg).map((r) => r.run_id);
        check(name, "each seed opens its run", acts.length === want.length && acts.every(([t, h], i) => t === `Open run ${want[i]}` &&
          /run\/index\.html\?/.test(h) && h.endsWith(`&run=${want[i]}`) && h.includes(`config=${cfg}`)), JSON.stringify(acts));
        // a family where one run saved no trace (served altered, never written): run accounting joins the steps
        const doc = structuredClone(sweep);
        delete doc.runs.find((r) => r.run_id === "r02").files.trace;
        await serve(page, "schelling-sweep/manifest.json", doc);
        b = await bar(page, "#next");
        check(name, "with a run that saved no trace, Open run accounting is offered", same(b.secondary, ["Compare its families", "Open run accounting"]) &&
          /accounting\/index\.html\?manifest=/.test(b.hrefs["Open run accounting"]), JSON.stringify(b));
        const notes = (await page.textContent("#notices")).replace(/\s+/g, " ");
        check(name, "the notice no longer says See run accounting", notes.includes("saved no trace") && !notes.includes("See run accounting"), notes);
      },
      // One run's replay: Back to run <id>; Replay all seeds (a button, on this page); Open its family.
      async "cta-d-one-run"(page) {
        const name = "cta-d-one-run";
        let b = await bar(page, "#next");
        check(name, "the primary is Back to run r09, at its record", b.primary?.text === "Back to run r09" && /run\/index\.html\?/.test(b.primary.href) &&
          b.primary.href.endsWith("&run=r09"), JSON.stringify(b.primary));
        check(name, "the secondary steps: Replay all seeds, Open its family", same(b.secondary, ["Replay all seeds", "Open its family"]) &&
          b.hrefs["Replay all seeds"] === null && /ensemble\/index\.html\?/.test(b.hrefs["Open its family"]), JSON.stringify(b));
        check(name, "no link-styled button stays", (await page.locator("main .linkish").count()) === 0);
        onePrimary(name, b);
        await page.getByRole("button", { name: "Replay all seeds" }).click();
        await page.waitForTimeout(600);
        b = await bar(page, "#next");
        check(name, "Replay all seeds shows the seeds, with their steps", (await page.locator("#grids canvas").count()) > 1 && b.primary?.text === "Open this family" &&
          (await page.evaluate(() => document.activeElement?.textContent)) === "Open this family", JSON.stringify(b));
      },
      // No traces: inside the empty state, Open run accounting first, then Open its family; no bar above it.
      async "cta-d-no-traces"(page) {
        const name = "cta-d-no-traces";
        const b = await bar(page, "#grids .empty-state");
        check(name, "the empty state's primary is Open run accounting", b.primary?.text === "Open run accounting" &&
          /accounting\/index\.html\?manifest=/.test(b.primary.href), JSON.stringify(b.primary));
        check(name, "the empty state's secondary step: Open its family", same(b.secondary, ["Open its family"]) &&
          b.hrefs["Open its family"].includes("config=0804acdd8dd7e682"), JSON.stringify(b));
        check(name, "the empty state's text holds no link", (await page.locator("#grids .empty-state p a").count()) === 0);
        check(name, "no other bar while there is nothing to replay", (await page.locator("#next .cta").count()) === 0);
        onePrimary(name, b);
      },
      // A lone file: one secondary step, Open another trace file, that opens the chooser here.
      async "cta-d-lone-file"(page) {
        const name = "cta-d-lone-file";
        const b = await bar(page, "#next");
        check(name, "no primary; the one step is Open another trace file (a button)", b.primary === null && same(b.secondary, ["Open another trace file"]) &&
          b.hrefs["Open another trace file"] === null, JSON.stringify(b));
        onePrimary(name, b);
        await page.getByRole("button", { name: "Open another trace file" }).click();
        await page.waitForTimeout(150);
        check(name, "Open another trace file opens and focuses the chooser", (await page.evaluate(() => document.activeElement?.id)) === "open-file" &&
          (await page.locator("details.open-other").evaluate((d) => d.open)));
      },
      // Compare families, 2 or more shown: no primary; Change the families; Clear the choice only when there is one.
      // Family names are row actions.
      async "cta-d-families"(page) {
        const name = "cta-d-families";
        let b = await bar(page, "#next");
        check(name, "no primary; the step is Change the families (to Results); no Clear without a choice", b.primary === null &&
          same(b.secondary, ["Change the families"]) && b.hrefs["Change the families"] === "../results/index.html", JSON.stringify(b));
        onePrimary(name, b);
        const acts = await page.$$eval("#family-list tbody td:first-child a", (as) => as.map((a) => a.className));
        check(name, "family names are row actions", acts.length === 3 && acts.every((c) => c === "row-action"), JSON.stringify(acts));
        await page.evaluate(([k, v]) => localStorage.setItem(k, v), ["baseagent-analytics-basket", JSON.stringify(
          sweep.configs.slice(0, 2).map((c) => ({ manifest: MAN, config: c.config_id, label: c.config_id })))]);
        await page.reload();
        await settle(page);
        b = await bar(page, "#next");
        check(name, "with a saved choice, Clear the choice is offered (a button)", same(b.secondary, ["Change the families", "Clear the choice"]) &&
          b.hrefs["Clear the choice"] === null, JSON.stringify(b));
        await page.getByRole("button", { name: "Clear the choice" }).click();
        await page.waitForTimeout(200);
        b = await bar(page, "#next");
        const left = await page.evaluate(() => localStorage.getItem("baseagent-analytics-basket"));
        check(name, "Clear the choice clears it, and goes", left === "[]" && same(b.secondary, ["Change the families"]) &&
          (await page.textContent('header nav a[data-nav="compare-families"]')) === "Compare families", `${left} ${JSON.stringify(b)}`);
      },
      // A link naming one family: Choose another family (Results), Open this family.
      async "cta-d-one-link"(page) {
        const name = "cta-d-one-link";
        const b = await bar(page, "#chosen");
        check(name, "the primary is Choose another family, to Results", b.primary?.text === "Choose another family" && b.primary.href === "../results/index.html", JSON.stringify(b.primary));
        check(name, "the secondary step: Open this family", same(b.secondary, ["Open this family"]) && b.hrefs["Open this family"].includes("config=26424a9dceadbcb0"), JSON.stringify(b));
        onePrimary(name, b);
      },
      // The saved choice on the results server: none, one, two chosen, then the comparison (experiment names are row
      // actions), then Clear the choice.
      async "cta-d-choice"(page) {
        const name = "cta-d-choice";
        await page.goto(page.url().replace(/results\/index\.html.*$/, "families/index.html"));
        await settle(page, 400);
        let b = await bar(page, "#chosen");
        check(name, "none chosen: the primary is Open your results", b.primary?.text === "Open your results" && b.primary.href === "../results/index.html", JSON.stringify(b.primary));
        check(name, "none chosen: the secondary step is the hub's example", same(b.secondary, ["Try the example"]) &&
          (b.hrefs["Try the example"].match(/[?&]f=/g) ?? []).length === 3, JSON.stringify(b));
        onePrimary(name, b);
        const root = await page.evaluate(async () => (await (await fetch("../api/roots")).json()).roots.find((r) => r.label === "examples").id);
        const man = `../api/file/${root}/${THRESH}/manifest.json`;
        const at = `../results/index.html#${new URLSearchParams({ root, exp: THRESH })}`;
        const fam = (c) => ({ manifest: man, config: c.config_id, label: `Threshold sweep: ${c.config_id}` });
        const choose = async (n) => {
          await page.evaluate(([k, v]) => localStorage.setItem(k, v), ["baseagent-analytics-basket", JSON.stringify(thresh.configs.slice(0, n).map(fam))]);
          await page.reload();
          await settle(page, 400);
          return bar(page, "#chosen");
        };
        b = await choose(1);
        check(name, "one chosen: the primary is Choose another family, at its experiment", b.primary?.text === "Choose another family" && b.primary.href === at, JSON.stringify(b.primary));
        check(name, "one chosen: the secondary steps are Open this family, Clear the choice", same(b.secondary, ["Open this family", "Clear the choice"]) &&
          b.hrefs["Open this family"].includes(`config=${thresh.configs[0].config_id}`), JSON.stringify(b));
        onePrimary(name, b);
        b = await choose(2);
        check(name, "a saved choice: the primary is Compare these 2 families", b.primary?.text === "Compare these 2 families" &&
          (b.primary.href.match(/[?&]f=/g) ?? []).length === 2, JSON.stringify(b.primary));
        check(name, "a saved choice: the secondary steps are Change the families, Clear the choice", same(b.secondary, ["Change the families", "Clear the choice"]) &&
          b.hrefs["Change the families"] === at, JSON.stringify(b));
        onePrimary(name, b);
        await page.getByRole("link", { name: "Compare these 2 families" }).click();
        await settle(page, 800);
        b = await bar(page, "#next");
        check(name, "two shown: Change the families goes to the first family's experiment", b.primary === null &&
          same(b.secondary, ["Change the families", "Clear the choice"]) && b.hrefs["Change the families"] === at, JSON.stringify(b));
        const exps = await page.$$eval("#family-list tbody td:nth-child(2) a", (as) => as.map((a) => [a.className, a.getAttribute("href")]));
        check(name, "experiment names are row actions, to Results", exps.length === 2 && exps.every(([c, h]) => c === "row-action" && h === at), JSON.stringify(exps));
        await page.goto(page.url().replace(/\?.*$/, ""));
        await settle(page, 400);
        await page.getByRole("button", { name: "Clear the choice" }).click();
        await page.waitForTimeout(200);
        b = await bar(page, "#chosen");
        check(name, "Clear the choice leaves nothing chosen", b.primary?.text === "Open your results" &&
          (await page.evaluate(() => document.activeElement?.textContent)) === "Open your results", JSON.stringify(b));
      },
    },
  };
}
