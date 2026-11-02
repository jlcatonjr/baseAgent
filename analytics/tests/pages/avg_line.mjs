// e2e checks for the Average line (Jim, 2026-11-02; tmp/by-week/2026-W45/run-marks/, revision 5): on One family and
// Compare families a dropdown draws the trajectories' thick line as the median (the default) or the mean of the runs at
// each sample. Each line's marks must say the value the table gives in that column. mutations.d/avg_line.mjs proves
// each check.
export function register({ check, MAN, ROOT, path, fs }) {
  const sweep = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/schelling-sweep/manifest.json"), "utf8"));
  const fams = sweep.configs.slice(0, 3);
  const settle = async (page, ms = 400) => { await page.waitForLoadState("networkidle"); await page.waitForTimeout(ms); };
  const param = (page, k) => new URL(page.url()).searchParams.get(k);
  const box = (page) => page.$eval("#avg", (e) => ({ label: e.closest("label")?.firstChild?.textContent?.trim(), value: e.value,
    options: [...e.options].map((o) => o.value) }));
  // The thick line's marks (their accessible names) and the table's rows.
  const marks = (page) => page.$$eval("#traj circle.mark", (cs) => cs.map((c) => c.getAttribute("aria-label")));
  const rows = (page) => page.$$eval("#traj-twin tbody tr", (rs) => rs.map((r) => [...r.children].map((c) => c.textContent)));
  const heads = (page) => page.$$eval("#traj-twin thead th", (hs) => hs.map((h) => h.textContent));
  // every mark names the average and the value the table gives for its t (and family, on Compare families)
  const agree = (ms, rs, hs, avg, { tCol, famCol = null }) => {
    const vCol = hs.indexOf(avg);
    return vCol >= 0 && ms.length > 0 && ms.every((m) => {
      const t = Number(m.match(/t = (\d+)/)?.[1]);
      const row = rs.find((r) => Number(r[tCol]) === t && (famCol === null || m.startsWith(`${r[famCol]}, `)));
      return !!row && m.includes(`, ${avg} ${row[vCol]}, `);
    });
  };
  return {
    pages: {
      "avg-one-family": { url: `ensemble/index.html?manifest=${MAN}` },
      "avg-compare": { url: `families/index.html?${fams.map((c) => `f=${encodeURIComponent(`${MAN}|${c.config_id}`)}`).join("&")}` },
    },
    tests: {
      async "avg-one-family"(page) {
        const P = "avg-one-family";
        let b = await box(page);
        check(P, "an Average line dropdown: median by default, offering median and mean", b.label === "Average line" && b.value === "median" &&
          JSON.stringify(b.options) === '["median","mean"]', JSON.stringify(b));
        let rs = await rows(page), hs = await heads(page), ms = await marks(page);
        check(P, "the table gives each sample's median and mean", hs[3] === "median" && hs[5] === "mean" && rs.some((r) => r[3] !== r[5]), JSON.stringify({ hs, r: rs.slice(0, 4) }));
        check(P, "by default the thick line is the median, as the table gives it", agree(ms, rs, hs, "median", { tCol: 0 }) &&
          await page.locator('#traj path[data-line="median"]').count() === 1 && (await page.textContent("#traj-cap")).includes("Thick line: the median of"), JSON.stringify(ms.slice(0, 3)));
        await page.selectOption("#avg", "mean");
        await settle(page);
        rs = await rows(page); ms = await marks(page);
        const cap = await page.textContent("#traj-cap");
        check(P, "the mean: the thick line is the mean, as the table gives it", agree(ms, rs, hs, "mean", { tCol: 0 }) &&
          await page.locator('#traj path[data-line="mean"]').count() === 1 && await page.locator('#traj path[data-line="median"]').count() === 0, JSON.stringify(ms.slice(0, 3)));
        check(P, "the caption names the mean, and says which runs it covers", cap.includes("Thick line: the mean of") && cap.includes("censored runs included up to their cut-off"), cap);
        check(P, "the address keeps the mean", param(page, "avg") === "mean", page.url());
        await page.reload();
        await settle(page);
        ms = await marks(page);
        check(P, "a reload keeps the mean", (await box(page)).value === "mean" && agree(ms, await rows(page), hs, "mean", { tCol: 0 }), JSON.stringify(ms.slice(0, 2)));
        await page.selectOption("#avg", "median");
        await settle(page);
        check(P, "back to the median; the default leaves the address", param(page, "avg") === null &&
          agree(await marks(page), await rows(page), hs, "median", { tCol: 0 }), page.url());
      },
      async "avg-compare"(page) {
        const P = "avg-compare";
        const b = await box(page);
        check(P, "an Average line dropdown: median by default, offering median and mean", b.label === "Average line" && b.value === "median" &&
          JSON.stringify(b.options) === '["median","mean"]', JSON.stringify(b));
        const hs = await heads(page);
        const tCol = hs.indexOf("t");
        let ms = await marks(page), rs = await rows(page);
        check(P, "the table gives each family's median and mean at each sample", hs.includes("median") && hs.at(-1) === "mean" && rs.some((r) => r[hs.indexOf("median")] !== r[hs.indexOf("mean")]), JSON.stringify(hs));
        check(P, "by default each family's thick line is its median", agree(ms, rs, hs, "median", { tCol, famCol: 0 }), JSON.stringify(ms.slice(0, 3)));
        await page.selectOption("#avg", "mean");
        await settle(page);
        ms = await marks(page); rs = await rows(page);
        const cap = await page.textContent("#traj-cap");
        check(P, "the mean: each family's thick line is its mean, as the table gives it", agree(ms, rs, hs, "mean", { tCol, famCol: 0 }), JSON.stringify(ms.slice(0, 3)));
        check(P, "the caption names the mean and says it includes censored runs to their cut-off", cap.startsWith("Each family's mean ") &&
          cap.includes("Bands and mean lines include censored runs up to where each was cut off"), cap);
        check(P, "the address keeps the mean", param(page, "avg") === "mean", page.url());
      },
    },
  };
}
