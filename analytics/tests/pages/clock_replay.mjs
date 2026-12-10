// e2e checks for a declared clock in Trace replay (fixtures/xaxis-clock-trace, -sparse; plan
// tmp/by-week/2026-W45/clock-gap-b-replay-2026-11-04.plan.md). Totals are recomputed here from the tables. mutations.d/clock_replay.mjs
// proves the choice, the column, the table and the caption.
export function register({ check, ROOT, path, fs }) {
  const M = "../fixtures/xaxis-clock-trace/manifest.json", SP = "../fixtures/xaxis-clock-trace-sparse/manifest.json", CUM = "cumulative trades", cumQ = encodeURIComponent(CUM);
  const man = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/xaxis-clock-trace/manifest.json"), "utf8"));
  const cfg = man.configs[0].config_id;
  const t1 = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/xaxis-clock-trace/runs/r1/model.table.json"), "utf8"));
  const iT = t1.columns.findIndex((c) => c.name === "trades");
  let s = 0; const totals = t1.rows.map((r) => (s += Number.isFinite(r[iT]) ? r[iT] : 0));
  const xs = (page) => page.$$eval('[data-control="x"] option', (os) => os.map((o) => [o.value, o.disabled, o.textContent]));
  const X = (page) => page.$eval('[data-control="x"]', (e) => e.value);
  const said = (page) => page.evaluate(() => document.body.innerText);
  return {
    pages: {
      "clock-replay": { url: `replay/index.html?manifest=${M}&config=${cfg}&series=price&x=${cumQ}&t=3` },
      "clock-replay-sparse": { url: `replay/index.html?manifest=${SP}&series=price&x=${cumQ}` },
      "clock-replay-lone": { url: `replay/index.html?trace=../fixtures/xaxis-clock-trace/runs/r1/trace.json&series=price&x=${cumQ}` },
    },
    tests: {
      async "clock-replay"(page) {
        const P = "clock-replay";
        const o = await xs(page);
        check(P, "Replay offers the declared clock, first after time", o[0][0] === "" && o[1][0] === CUM && !o[1][1] && (await X(page)) === CUM, JSON.stringify(o));
        await page.click("#series-twin details.twin > summary");
        const rows = await page.$$eval("#series-twin tbody tr", (rs) => rs.map((r) => [...r.children].map((c) => c.textContent)));
        const seed1 = rows.filter((r) => r[0] === "seed 1");
        check(P, "the table's x is seed 1's running total, recomputed from its table", seed1.length === totals.length && seed1.every((r, i) => Number(r[2]) === totals[i]), JSON.stringify(seed1.slice(0, 8)));
        const seed3 = rows.filter((r) => r[0] === "seed 3");
        check(P, "a run lacking the scalar has no x, not a false zero", seed3.length === totals.length && seed3.every((r) => r[2] === ""), JSON.stringify(seed3.slice(0, 3)));
        await page.click("#series-twin details.twin > summary");
        const cap = await page.textContent("#series-cap");
        check(P, "the caption says which run lacks it", cap.includes(`seed 3 didn't record trades, so no line is drawn for it against ${CUM}.`), cap);
        check(P, "the caption says why a failed run's line ends, and doesn't blame a stop condition", cap.includes("seed 2 failed:") && cap.includes("Its line ends at its last sample.") && !cap.includes("stop condition"), cap);
        const badges = await page.$$eval("#grids figure", (fs) => fs.map((f) => f.textContent));
        check(P, "with no grid, each run's label and status still show, and the empty stage says why", badges.length === 3 && badges.some((b) => b.includes("seed 2") && /failed/i.test(b)) &&
          (await page.textContent("#no-grid")).includes("record no grid"), JSON.stringify(badges));
        check(P, "the caption counts the missing sample over the runs that have it", cap.includes(`1 missing sample, in 1 of the 2 runs, adds nothing to ${CUM}`), cap);
        const dots = await page.$$eval("#series-chart svg circle.mark", (cs) => cs.filter((c) => c.getAttribute("fill") !== "transparent").map((c) => c.getAttribute("aria-label")));
        check(P, "the current-tick dot follows, on each run that has the clock", dots.length === 2 && dots.every((d) => new RegExp(`at t = 3, ${CUM} = `).test(d)), JSON.stringify(dots));
        await page.selectOption('[data-control="x"]', "");
        await page.selectOption('[data-control="x"]', CUM);
        check(P, "choosing the clock puts it in the address", new URL(page.url()).searchParams.get("x") === CUM, page.url());
        await page.reload();
        await page.waitForLoadState("networkidle");
        check(P, "the address keeps the clock", (await X(page)) === CUM, page.url());
      },
      async "clock-replay-sparse"(page) {
        const P = "clock-replay-sparse";
        const o = await xs(page), text = await said(page);
        check(P, "runs sampled every 2 ticks: listed as unavailable, the page on time, and it says why", o[1][0] === CUM && o[1][1] && o[1][2] === `${CUM} (unavailable)` && (await X(page)) === "" &&
          text.includes(`"${CUM}" isn't offered as the x-axis: these runs are sampled every 2 ticks`) && text.includes(`${CUM} is unavailable:`), JSON.stringify(o));
      },
      async "clock-replay-lone"(page) {
        const P = "clock-replay-lone";
        const o = await xs(page), text = await said(page);
        check(P, "a lone trace declares no clock: not offered, and an address naming it falls back", !o.some((x) => x[0] === CUM) && (await X(page)) === "" && text.includes(`A lone trace file declares no clocks, so "${CUM}" isn't offered; open its batch folder to use it; showing ticks.`), JSON.stringify(o));
      },
    },
  };
}
