// UX audit round 1: checks of the revisions that no other page module covers. The nav groups and the Data line are
// checked on every page by e2e.mjs's shared checks; the release banners by release.mjs; the LLM note, runs column and
// cost label by accounting_llm.mjs; the "as written" flag by compare_v2.mjs.
//
//   ux-reasons       UX-011: every "Why runs did not complete" row names its phase, and holds runs of that phase only
//                    (the SYNTHETIC augmented batch: a failed pilot run and a censored main run).
//   ux-period        UX-005/006: the one-family page on period data that start at period 1 (the SYNTHETIC imported
//                    controls in fixtures/results-exp1) says period, never tick, and doesn't claim a t = 0 sample.
//   ux-replay-period UX-005: the replay of the market (period data) words its controls in periods.
//   ux-families      UX-008: the bands caption, and "n = 0 (k censored)" for a family whose runs were all censored.
//   ux-running       UX-007: the mean against the number of runs fits its y-axis to the means from k = 3 and clips the band.
//   ux-compare-none  UX-009: comparisons with no band are headed as such.
//   ux-book          UX-010: the market's book chart has its own bid/ask legend and labelled lines.
const AUG = "../fixtures/augmented-synthetic/manifest.json";
const MAN = "../fixtures/schelling-sweep/manifest.json";

export function register({ check, fs, path, ROOT }) {
  const aug = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/augmented-synthetic/manifest.json"), "utf8"));
  const sweep = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/schelling-sweep/manifest.json"), "utf8"));
  const base = path.join(ROOT, "fixtures/results-exp1/experiments");
  const ctrl = fs.existsSync(base) ? fs.readdirSync(base).sort().find((e) => e.includes("controls")) : null;
  const fams = sweep.configs.slice(0, 3).map((c) => `f=${encodeURIComponent(`${MAN}|${c.config_id}`)}`).join("&");

  const pages = {
    "ux-reasons": { url: `accounting/index.html?manifest=${AUG}` },
    "ux-replay-period": { url: "replay/index.html?manifest=../fixtures/cda-market/manifest.json" },
    "ux-families": { url: `families/index.html?${fams}` },
    "ux-running": { url: `ensemble/index.html?manifest=${MAN}` },
    "ux-compare-none": { url: "compare/index.html?analysis=../fixtures/example.analysis.v2.json" },
    "ux-book": { url: "run/index.html?manifest=../fixtures/cda-market/manifest.json&run=r1" },
  };
  if (ctrl) pages["ux-period"] = { url: `ensemble/index.html?manifest=../fixtures/results-exp1/experiments/${ctrl}/manifest.json` };

  return {
    pages,
    tests: {
      async "ux-reasons"(page) {
        const P = "ux-reasons";
        const heads = await page.$$eval("#reasons thead th", (hs) => hs.map((h) => h.textContent));
        check(P, "the reasons table has a phase column", heads[1] === "phase", JSON.stringify(heads));
        const rows = await page.$$eval("#reasons tbody tr", (rs) => rs.map((r) => [...r.children].map((c) => c.textContent)));
        const notDone = aug.runs.filter((r) => r.status !== "completed");
        check(P, "every reason row has a phase", rows.length > 0 && rows.every((r) => r[1] && r[1].trim()), JSON.stringify(rows));
        const ok = rows.every((r) => r[4].split(", ").every((id) => aug.runs.find((x) => x.run_id === id)?.phase === r[1]));
        check(P, "each reason row holds runs of its phase only", ok && rows.reduce((a, r) => a + Number(r[2]), 0) === notDone.length, JSON.stringify(rows));
      },
      async "ux-period"(page) {
        const P = "ux-period";
        check(P, "the warm-up is set in periods", (await page.textContent("#warmup-unit")) === "period");
        const summary = await page.textContent("#summary");
        check(P, "says period data start at period 1", summary.includes("Period data start at period 1"), summary);
        check(P, "doesn't claim a t = 0 sample", !summary.includes("t = 0 is before"), summary);
        const cap = await page.textContent("#traj-cap");
        check(P, "the trajectories caption says period, not tick", cap.includes("by period") && !/\btick/.test(cap), cap);
        const axis = await page.$$eval("#traj svg text", (ts) => ts.map((t) => t.textContent));
        check(P, "the x-axis is labelled period", axis.includes("period") && !axis.includes("tick"), JSON.stringify(axis.slice(-3)));
      },
      async "ux-replay-period"(page) {
        const P = "ux-replay-period";
        const speeds = await page.$$eval("#speed option", (os) => os.map((o) => o.textContent));
        check(P, "the speed is in periods per second", speeds.every((s) => s.endsWith("periods/s")), JSON.stringify(speeds));
        check(P, "the step buttons step a period", (await page.getAttribute("#back", "aria-label")) === "Previous period" &&
          (await page.getAttribute("#fwd", "aria-label")) === "Next period");
        const text = `${await page.textContent("#tick-label")} ${await page.textContent("#series-cap")}`;
        check(P, "no tick wording on period data", !/\btick/i.test(text), text);
      },
      async "ux-families"(page) {
        const P = "ux-families";
        check(P, "the bands caption says censored runs are in the bands, the means use completed runs",
          (await page.textContent("#traj-cap")).includes("Bands include censored runs up to where each was cut off; the means use completed runs only."));
        const cens = sweep.runs.filter((r) => r.config_id === sweep.configs[2].config_id && r.status === "censored").length;
        const notes = await page.$$eval("#est svg text", (ts) => ts.map((t) => t.textContent));
        check(P, "n = 0 is shown with its censored runs", notes.includes(`n = 0 (${cens} censored)`), JSON.stringify(notes));
      },
      async "ux-running"(page) {
        const P = "ux-running";
        const clip = await page.locator("#running svg clipPath").count();
        check(P, "the band is clipped at the axis", clip === 1, `${clip}`);
        const ticks = await page.$$eval("#running .axis:not([transform]) .tick text", (ts) => ts.map((t) => Number(t.textContent.replace("−", "-"))));
        const rows = await page.$$eval("#running-twin tbody tr", (rs) => rs.map((r) => [...r.children].map((c) => Number(c.textContent.replace("−", "-")))));
        const settled = rows.filter((r) => r[0] >= 3).map((r) => r[1]);
        const lo = Math.min(...ticks), hi = Math.max(...ticks);
        const span = Math.max(...settled) - Math.min(...settled);
        const step = ticks.length > 1 ? Math.abs(ticks[1] - ticks[0]) : 0;   // tick labels need not reach the domain's ends
        check(P, "the y-axis is fitted to the means from the third run on", settled.every((v) => v >= lo - step - 1e-9 && v <= hi + step + 1e-9) &&
          (hi - lo) <= Math.max(4 * span, 0.2), `${lo}..${hi} for ${settled}`);
        const cap = await page.textContent("#running-cap");
        const off = rows.some((r) => [r[1], r[2], r[3]].some((v) => Number.isFinite(v) && (v < Math.min(...settled) || v > Math.max(...settled))));
        check(P, "says when the band runs off the chart", !off || cap.includes("runs off the chart; see the table"), cap);
      },
      async "ux-compare-none"(page) {
        const heads = await page.$$eval("#bands h2", (hs) => hs.map((h) => h.textContent));
        check("ux-compare-none", "comparisons with no band are headed as such", heads.includes("Comparisons the file gives no band for"), JSON.stringify(heads));
      },
      async "ux-book"(page) {
        const P = "ux-book";
        const legend = await page.$$eval("#market-book [data-legend=book] span", (s) => s.map((x) => x.textContent).filter(Boolean));
        check(P, "the book chart has a bid and ask legend", legend.some((t) => t.startsWith("best bid")) && legend.some((t) => t.startsWith("best ask")), JSON.stringify(legend));
        const labels = await page.$$eval("#market-book-chart svg text", (ts) => ts.map((t) => t.textContent));
        check(P, "the bid and ask lines are labelled, not told apart by colour alone", labels.includes("bid") && labels.includes("ask"), JSON.stringify(labels.slice(-4)));
        check(P, "the ask line is dashed", (await page.locator('#market-book-chart path[data-line="best ask"][stroke-dasharray]').count()) === 1);
        check(P, "the mean price is drawn as dots", (await page.$$eval("#market-price-chart circle.mark", (cs) => cs.filter((c) => c.getAttribute("fill") !== "transparent").length)) > 0);
      },
    },
  };
}
