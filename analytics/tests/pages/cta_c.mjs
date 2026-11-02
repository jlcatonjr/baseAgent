// e2e checks for the path calls to action, implementer C (tmp/by-week/2026-W44/paths-cta/path-map.md §2–§4): the
// next-steps bar on One family, One run and Run accounting. Per state: the primary's name and target, the set of
// secondary steps, at most one primary on the screen, no Replay without a saved trace, no cross-page step for data
// from disk, the bar's place, and Run accounting's run ids as row actions. mutations.d/cta_c.mjs proves the checks.
export function register({ check, MAN, ROOT, fs, path }) {
  const VERS = "../fixtures/results-versions/experiments";
  const TREND = "../fixtures/trend-sweep/manifest.json";
  const settle = async (page) => { await page.waitForLoadState("networkidle"); await page.waitForTimeout(600); };
  // The bar as the reader meets it: each step's tag, class, accessible name and target, in order; and its why line.
  const bar = async (page) => page.evaluate(() => {
    const nav = document.querySelector("#next nav.next-steps");
    if (!nav) return null;
    const steps = [...nav.querySelectorAll(".cta")].map((e) => ({ tag: e.tagName.toLowerCase(), kind: e.classList.contains("primary") ? "primary" : "secondary",
      name: e.getAttribute("aria-label") ?? e.textContent.trim(), href: e.getAttribute("href") }));
    return { steps, primary: steps.filter((s) => s.kind === "primary"), secondary: steps.filter((s) => s.kind === "secondary"),
      why: nav.querySelector(".why")?.textContent ?? "", first: steps[0]?.kind ?? null };
  });
  const q = (href) => (href ? new URL(href, "http://x/a/") : null);
  const at = (href, view, params = {}) => { const u = q(href);
    return !!u && u.pathname === `/${view}/index.html` && Object.entries(params).every(([k, v]) => (v === true ? u.searchParams.has(k) : u.searchParams.get(k) === v)); };
  const names = (ss) => JSON.stringify(ss.map((s) => s.name).sort());
  const same = (ss, want) => names(ss) === JSON.stringify([...want].sort());
  const show = (b) => JSON.stringify(b);
  const primaries = (page) => page.locator("main .cta.primary:visible").count();
  const onePrimary = async (P, page) => check(P, "at most one primary step on the screen", (await primaries(page)) <= 1, String(await primaries(page)));
  const noReplay = async (P, page, what) => check(P, `no Replay step without a saved trace (${what})`,
    (await page.locator("main .cta", { hasText: /^Replay/ }).count()) === 0, await page.locator("#next").innerText().catch(() => ""));
  const noCrossPage = async (P, page, what) => check(P, `data from disk: no step to another page (${what})`,
    (await page.locator("#next a.cta").count()) === 0 && (await primaries(page)) === 0, await page.locator("#next").innerText().catch(() => ""));
  const openDisk = async (page, dir) => {
    await page.locator("summary", { hasText: "Open other data" }).click();
    await page.locator("input[type=file][webkitdirectory]").setInputFiles(path.join(ROOT, dir));
    await page.waitForTimeout(1200);
  };
  const fx = (rel) => JSON.parse(fs.readFileSync(path.join(ROOT, rel.replace(/^\.\.\//, "")), "utf8"));
  const sweep = fx(MAN);
  const cfg = (prefix) => sweep.configs.find((c) => c.config_id.startsWith(prefix)).config_id;
  const allFamilies = (href, m, man) => { const u = q(href);
    return at(href, "families") && JSON.stringify(u.searchParams.getAll("f").sort()) === JSON.stringify(m.configs.map((c) => `${man}|${c.config_id}`).sort()); };
  const RUN_PAGE_NO_LINKS = async (P, page) => check(P, "the run's old link line (its family, replay its trace) is gone", (await page.locator("#links a").count()) === 0);

  const P = {
    famMany: "cta-c-family-many", famOne: "cta-c-family-one", famUntraced: "cta-c-family-untraced",
    runDone: "cta-c-run-completed", runDoneBare: "cta-c-run-completed-untraced", runCens: "cta-c-run-censored",
    runFail: "cta-c-run-failed",
    accStopped: "cta-c-accounting-stopped", accMany: "cta-c-accounting-done-many", accOne: "cta-c-accounting-done-one",
  };
  const ONE_DONE = `${VERS}/20261030-000000-baseline/manifest.json`;       // one family, every run completed
  return {
    pages: {
      [P.famMany]: { url: `ensemble/index.html?manifest=${MAN}` },
      [P.famOne]: { url: `ensemble/index.html?manifest=${ONE_DONE}` },
      [P.famUntraced]: { url: `ensemble/index.html?manifest=${TREND}` },
      [P.runDone]: { url: `run/index.html?manifest=${MAN}&run=r01` },
      [P.runDoneBare]: { url: `run/index.html?manifest=${TREND}&run=r1` },
      [P.runCens]: { url: `run/index.html?manifest=${MAN}&run=r09` },
      [P.runFail]: { url: `run/index.html?manifest=${MAN}&run=r13` },
      [P.accStopped]: { url: `accounting/index.html?manifest=${MAN}` },
      [P.accMany]: { url: `accounting/index.html?manifest=${TREND}` },
      [P.accOne]: { url: `accounting/index.html?manifest=${ONE_DONE}` },
    },
    tests: {
      // One family, 2 or more families: Compare its families; Replay these seeds only for a traced family; Run
      // accounting as a second step only when this family has runs that did not complete. Then from disk: no bar.
      async [P.famMany](page) {
        const N = P.famMany;
        check(N, "the bar follows the trajectories", (await page.locator("#traj-panel figure + #next nav.next-steps").count()) === 1);
        let b = await bar(page);
        check(N, "primary: Compare its families, at every family of the experiment", b?.primary.length === 1 && b.primary[0].name === "Compare its families" &&
          b.primary[0].tag === "a" && allFamilies(b.primary[0].href, sweep, MAN) && b.first === "primary", show(b));
        check(N, "a family whose runs completed, with traces: Replay these seeds only", !!b && same(b.secondary, ["Replay these seeds"]) &&
          at(b.secondary[0].href, "replay", { manifest: MAN, config: cfg("2642") }), show(b));
        await onePrimary(N, page);
        await page.selectOption("#config", cfg("7d21"));
        await page.waitForTimeout(500);
        b = await bar(page);
        check(N, "a family with censored runs, with traces: Replay these seeds and Open run accounting",
          !!b && same(b.secondary, ["Replay these seeds", "Open run accounting"]) &&
          at(b.secondary.find((s) => s.name === "Open run accounting").href, "accounting", { manifest: MAN }) &&
          at(b.secondary.find((s) => s.name === "Replay these seeds").href, "replay", { config: cfg("7d21") }), show(b));
        await page.selectOption("#config", cfg("0804"));
        await page.waitForTimeout(500);
        b = await bar(page);
        check(N, "a family of failed runs with no trace: Open run accounting, no Replay", !!b && same(b.secondary, ["Open run accounting"]), show(b));
        await noReplay(N, page, "failed family");
        await openDisk(page, "fixtures/results-versions/experiments/20261030-000000-baseline");
        await noCrossPage(N, page, "One family");
      },
      async [P.famOne](page) {
        const N = P.famOne, m = fx(ONE_DONE);
        const b = await bar(page);
        check(N, "one family: primary Open run accounting", b?.primary.length === 1 && b.primary[0].name === "Open run accounting" && at(b.primary[0].href, "accounting", { manifest: ONE_DONE }), show(b));
        check(N, "one family, every run completed: Replay these seeds only", !!b && same(b.secondary, ["Replay these seeds"]) &&
          at(b.secondary[0].href, "replay", { config: m.configs[0].config_id }), show(b));
        await onePrimary(N, page);
        // The same family with a run cut short (the manifest served with r1 censored): Run accounting is the primary, so
        // it is not offered again as a second step.
        await page.route("**/20261030-000000-baseline/manifest.json", async (route) => {
          const x = JSON.parse(JSON.stringify(m));
          Object.assign(x.runs[0], { status: "censored", reason: "step limit reached before the stop condition" });
          await route.fulfill({ body: JSON.stringify(x), contentType: "application/json" });
        });
        await page.reload();
        await settle(page);
        const c = await bar(page);
        check(N, "one family with a run not completed: Run accounting not offered twice", c?.primary[0]?.name === "Open run accounting" &&
          same(c.secondary, ["Replay these seeds"]), show(c));
      },
      async [P.famUntraced](page) {
        const N = P.famUntraced, m = fx(TREND);
        const b = await bar(page);
        check(N, "no traces: Compare its families, nothing else", b?.primary.length === 1 && b.primary[0].name === "Compare its families" &&
          allFamilies(b.primary[0].href, m, TREND) && b.secondary.length === 0, show(b));
        await noReplay(N, page, "untraced family");
      },
      // One run: the bar replaces the "#links" line.
      async [P.runDone](page) {
        const N = P.runDone;
        check(N, "the bar sits in the run's record panel", (await page.locator("#view #next nav.next-steps").count()) === 1);
        await RUN_PAGE_NO_LINKS(N, page);
        const b = await bar(page);
        check(N, "completed with a trace: primary Replay this run, at this run in its experiment", b?.primary.length === 1 && b.primary[0].name === "Replay this run" &&
          at(b.primary[0].href, "replay", { manifest: MAN, config: cfg("2642"), run: "r01" }), show(b));
        check(N, "completed: Open its family", !!b && same(b.secondary, ["Open its family"]) && at(b.secondary[0].href, "ensemble", { manifest: MAN, config: cfg("2642") }), show(b));
        await onePrimary(N, page);
        await openDisk(page, "fixtures/results-versions/experiments/20261030-000000-baseline");
        await noCrossPage(N, page, "One run");
        check(N, "data from disk: no bar at all", (await page.locator("#next nav.next-steps").count()) === 0);
      },
      async [P.runDoneBare](page) {
        const N = P.runDoneBare;
        const b = await bar(page);
        check(N, "completed without a trace: primary Open its family, nothing else", b?.primary.length === 1 && b.primary[0].name === "Open its family" &&
          at(b.primary[0].href, "ensemble", { manifest: TREND, config: true }) && b.secondary.length === 0, show(b));
        await noReplay(N, page, "untraced completed run");
      },
      async [P.runCens](page) {
        const N = P.runCens;
        const b = await bar(page);
        check(N, "censored with a trace: primary Replay this run", b?.primary.length === 1 && b.primary[0].name === "Replay this run" &&
          at(b.primary[0].href, "replay", { manifest: MAN, run: "r09" }), show(b));
        check(N, "censored: Open its family and Open run accounting", !!b && same(b.secondary, ["Open its family", "Open run accounting"]) &&
          at(b.secondary.find((s) => s.name === "Open run accounting").href, "accounting", { manifest: MAN }), show(b));
        await onePrimary(N, page);
        // The same censored run as if it had saved no trace (the manifest served without r09's trace; no fixture has a
        // censored run without one whose page is otherwise clean): Open its family, then Open run accounting.
        await page.route("**/schelling-sweep/manifest.json", async (route) => {
          const m = JSON.parse(JSON.stringify(sweep));
          delete m.runs.find((r) => r.run_id === "r09").files.trace;
          await route.fulfill({ body: JSON.stringify(m), contentType: "application/json" });
        });
        await page.reload();
        await settle(page);
        const c = await bar(page);
        check(N, "censored without a trace: primary Open its family, then Open run accounting", c?.primary.length === 1 && c.primary[0].name === "Open its family" &&
          at(c.primary[0].href, "ensemble", { manifest: MAN, config: cfg("7d21") }) && same(c.secondary, ["Open run accounting"]), show(c));
        await noReplay(N, page, "untraced censored run");
      },
      async [P.runFail](page) {
        const N = P.runFail;
        const b = await bar(page);
        check(N, "failed: primary Open run accounting, then Open its family", b?.primary.length === 1 && b.primary[0].name === "Open run accounting" &&
          at(b.primary[0].href, "accounting", { manifest: MAN }) && same(b.secondary, ["Open its family"]) &&
          at(b.secondary[0].href, "ensemble", { config: cfg("0804") }), show(b));
        await noReplay(N, page, "failed run");
        await onePrimary(N, page);
      },
      // Run accounting: the first run not completed, with why; Compare its families; Download all runs (a button).
      async [P.accStopped](page) {
        const N = P.accStopped;
        check(N, "the bar sits under the summary counts", (await page.locator("#overview #summary + #next nav.next-steps").count()) === 1);
        const b = await bar(page);
        const first = sweep.runs.find((r) => r.status !== "completed").run_id;
        check(N, "runs not completed: primary Open run <the first of them>", b?.primary.length === 1 && b.primary[0].name === `Open run ${first}` &&
          at(b.primary[0].href, "run", { manifest: MAN, run: first }), show(b));
        const stopped = sweep.runs.filter((r) => r.status !== "completed").length;
        check(N, "a why line says how many did not complete and which is first", b?.why.includes(`${stopped} of ${sweep.runs.length} runs did not complete`) && b.why.includes(`Run ${first}`), b?.why);
        check(N, "secondary: Compare its families and Download all runs (a button)", !!b && same(b.secondary, ["Compare its families", "Download all runs"]) &&
          allFamilies(b.secondary.find((s) => s.name === "Compare its families").href, sweep, MAN) &&
          b.secondary.find((s) => s.name === "Download all runs").tag === "button", show(b));
        await onePrimary(N, page);
        // Download all runs gives every run, whatever the Show filter.
        await page.selectOption("#filter", "completed");
        await page.waitForTimeout(300);
        const [dl] = await Promise.all([page.waitForEvent("download", { timeout: 5000 }).catch(() => null),
          page.locator("#next").getByRole("button", { name: "Download all runs" }).click()]);
        const rows = dl ? fs.readFileSync(await dl.path(), "utf8").split("\n").filter(Boolean) : [];
        check(N, "Download all runs downloads every run, whatever the filter", rows.length === sweep.runs.length + 1 && rows[0].startsWith("run,config,seed,status"),
          `${rows.length} lines${dl ? `, ${dl.suggestedFilename()}` : ", no download"}`);
        await page.selectOption("#filter", "all");
        await page.waitForTimeout(300);
        // The run ids in All runs are row actions that name their run.
        const acts = await page.$$eval("#runs > .table-wrap tbody th", (ths) => ths.map((th) => { const a = th.querySelector("a");
          return a ? { cls: a.className, text: a.textContent.trim(), name: a.getAttribute("aria-label") ?? a.textContent.trim(), href: a.getAttribute("href") } : null; }));
        check(N, "the run ids in All runs are row actions whose name holds the id", acts.length === sweep.runs.length &&
          acts.every((a) => a && a.cls === "row-action" && a.name.includes(a.text) && at(a.href, "run", { manifest: MAN, run: a.text })), JSON.stringify(acts.slice(0, 2)));
      },
      async [P.accMany](page) {
        const N = P.accMany, m = fx(TREND);
        const b = await bar(page);
        check(N, "every run completed, 2 or more families: primary Compare its families, then Download all runs", b?.primary.length === 1 &&
          b.primary[0].name === "Compare its families" && allFamilies(b.primary[0].href, m, TREND) && same(b.secondary, ["Download all runs"]) && !b.why, show(b));
      },
      async [P.accOne](page) {
        const N = P.accOne, m = fx(ONE_DONE);
        const b = await bar(page);
        check(N, "every run completed, one family: primary Open its family, then Download all runs", b?.primary.length === 1 &&
          b.primary[0].name === "Open its family" && at(b.primary[0].href, "ensemble", { manifest: ONE_DONE, config: m.configs[0].config_id }) &&
          same(b.secondary, ["Download all runs"]), show(b));
        await openDisk(page, "fixtures/results-versions/experiments/20261030-000000-baseline-revision");
        await noCrossPage(N, page, "Run accounting");
        const d = await bar(page);
        check(N, "data from disk: Download all runs stays (an action on this page)", !!d && same(d.steps, ["Download all runs"]) && d.steps[0].tag === "button", show(d));
      },
    },
  };
}
