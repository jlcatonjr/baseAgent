// e2e checks for the DGA's transactions clock (fixtures/dga-clock, a small real run of models.analytics_specs:DGA; plan
// tmp/by-week/2026-W45/clock-gap-c-dga-declaration-2026-11-04.plan.md). The clock's end of range is recomputed here from the
// tables. mutations.d/clock_dga.mjs proves the choice, the total and Replay's offer.
export function register({ check, ROOT, path, fs }) {
  const M = "../fixtures/dga-clock/manifest.json", CUM = "cumulative exchanges", cumQ = encodeURIComponent(CUM);
  const totals = ["r1", "r2", "r3"].map((r) => {
    const t = JSON.parse(fs.readFileSync(path.join(ROOT, `fixtures/dga-clock/runs/${r}/model.table.json`), "utf8"));
    const i = t.columns.findIndex((c) => c.name === "exchanges");
    return t.rows.reduce((s, row) => s + (Number.isFinite(row[i]) ? row[i] : 0), 0);
  });
  const end = Math.min(...totals);
  return {
    pages: {
      "clock-dga": { url: `ensemble/index.html?manifest=${M}&reporter=population&x=${cumQ}` },
      "clock-dga-run": { url: `run/index.html?manifest=${M}&run=r1&x=${cumQ}` },
      "clock-dga-replay": { url: `replay/index.html?manifest=${M}&series=population&x=${cumQ}` },
    },
    tests: {
      async "clock-dga"(page) {
        const P = "clock-dga";
        const xs = await page.$$eval('[data-control="x"] option', (os) => os.map((o) => o.value));
        check(P, "the DGA's clock is offered, after time and before the reporters", xs[0] === "" && xs[1] === CUM && xs.includes("exchanges"), JSON.stringify(xs));
        const rows = await page.$$eval("#traj-twin tbody tr", (rs) => rs.map((r) => r.children[0].textContent));
        check(P, "the band's x runs to the smallest run's total, recomputed from the tables", rows.length === 200 && Math.abs(Number(rows.at(-1)) - end) <= end * 6e-4,
          JSON.stringify({ n: rows.length, last: rows.at(-1), end }));
        const cap = await page.textContent("#traj-cap");
        check(P, "no clock sample is missing in this run, and the caption doesn't say one is", !cap.includes("missing sample"), cap);
      },
      async "clock-dga-run"(page) {
        const h = await page.textContent("#series-h");
        check("clock-dga-run", "One run draws every reporter against the clock", h === `Every reporter against ${CUM}`, h);
      },
      async "clock-dga-replay"(page) {
        const P = "clock-dga-replay";
        const x = await page.$eval('[data-control="x"]', (e) => [e.value, [...e.options].map((o) => o.value)]);
        check(P, "Replay offers the DGA's clock and draws against it", x[0] === CUM && x[1][1] === CUM, JSON.stringify(x));
        const cap = await page.textContent("#series-cap");
        check(P, "every run has the clock: no run said to lack it, and no missing sample", !cap.includes("didn't record") && !cap.includes("missing sample"), cap);
        const strip = await page.$$eval("#grids figure", (fs) => fs.length);
        check(P, "with no grid, each run still has its label and status, and the empty stage says why", strip === 3 && (await page.textContent("#no-grid")).includes("record no grid"), String(strip));
        const w = await page.$eval("#no-grid", (e) => [e.getBoundingClientRect().width, e.parentElement.getBoundingClientRect().width]);
        check(P, "the hint spans the strip rather than one narrow cell", w[0] >= w[1] - 1, JSON.stringify(w));
        const badges = await page.$$eval("#grids figure figcaption .badge", (bs) => bs.length);
        check(P, "each run's figure is named by a caption holding its status", badges === 3, String(badges));
        const hint = await page.textContent("#no-grid");
        check(P, "the hint names both marks and the model's unit", hint.includes("current tick: a dashed line against time, or a dot on each line"), hint);
        check(P, "exchanges only rise, so the caption doesn't say the lines double back", !cap.includes("doubles back"), cap);
        check(P, "the caption says the clock is the page's running total, not a recorded reporter", cap.includes(`${CUM} is this page's running total of each run's exchanges`), cap);
      },
    },
  };
}
