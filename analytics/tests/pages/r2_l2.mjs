// e2e checks for round 2, lane L2 (replay): UX-240, a run's replay says its status grid or not; UX-242, the no-trace
// text names the family chooser, and drops it when there is no other family. mutations.d/r2_l2.mjs proves each.
export function register({ check, MAN, ROOT, path, fs }) {
  const text = async (page, sel) => ((await page.locator(sel).first().innerText().catch(() => "")) || "").replace(/\s+/g, " ").trim();
  const MKT = "fixtures/cda-market";
  const sweep = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/schelling-sweep/manifest.json"), "utf8"));
  const market = JSON.parse(fs.readFileSync(path.join(ROOT, MKT, "manifest.json"), "utf8"));
  const r09 = sweep.runs.find((r) => r.run_id === "r09");
  const NOTRACE = "0804acdd8dd7e682";
  // The data is served altered (never written): the fixtures hold no censored market run and no one-family sweep.
  const serve = async (page, file, doc) => {
    await page.route(`**/${file}`, (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(doc) }));
    await page.reload();
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(600);
  };
  const said = async (page, name, r) => {
    const intro = await text(page, "#replay-intro"), notes = await text(page, "#notices");
    check(name, "the intro line gives the run's status", (await text(page, "#replay-intro .badge")).includes(r.status) && intro.includes(`Run ${r.run_id}`), intro);
    check(name, "the run's notice reads as on its run page", notes.includes(`This run was cut short: ${r.reason}. Its last values are where it stopped, not its outcome.`), notes);
  };
  return {
    pages: {
      "r2-l2-run-status": { url: `replay/index.html?manifest=${MAN}&run=r09` },
      "r2-l2-market-status": { url: `replay/index.html?manifest=../${MKT}/manifest.json&run=r1` },
      "r2-l2-no-trace": { url: `replay/index.html?manifest=${MAN}&config=${NOTRACE}` },
    },
    tests: {
      // UX-240: one run's replay (a grid run) says its status where the run is named, and its notice.
      async "r2-l2-run-status"(page) {
        await said(page, "r2-l2-run-status", r09);
      },
      // UX-240 (P1): a market run has no grid, so no grid badge; its status is still said, and its notice shown.
      async "r2-l2-market-status"(page) {
        check("r2-l2-market-status", "a market run's replay draws no grid", (await page.locator("#grids canvas").count()) === 0);
        const doc = structuredClone(market);
        const r1 = doc.runs.find((r) => r.run_id === "r1");
        Object.assign(r1, { status: "censored", reason: "the wall-time limit was reached at period 2" });
        await serve(page, `${MKT}/manifest.json`, doc);
        await said(page, "r2-l2-market-status", r1);
      },
      // UX-242: the no-trace text says "family" and names the chooser; with one family it offers no other.
      async "r2-l2-no-trace"(page) {
        const p = await text(page, "#grids .empty-state");
        check("r2-l2-no-trace", "the no-trace text says family and names the Family (setting) chooser",
          p.includes("No run in this family saved a trace") && p.includes("Choose another family in the Family (setting) chooser") && !/above|this setting/.test(p), p);
        const one = structuredClone(sweep);
        one.configs = one.configs.filter((c) => c.config_id === NOTRACE);
        one.runs = one.runs.filter((r) => r.config_id === NOTRACE);
        await serve(page, "schelling-sweep/manifest.json", one);
        const q = await text(page, "#grids .empty-state");
        check("r2-l2-no-trace", "with one family, the text offers no other family", q.includes("nothing to replay") && !/Choose another|Family \(setting\)|above/.test(q) && q.includes("See why runs saved"), q);
      },
    },
  };
}
