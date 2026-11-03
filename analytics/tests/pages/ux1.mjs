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
//   ux-running       UX-007, UX-102: the mean against the number of runs fits its y-axis to the means and their bands from
//                    k = 3, keeps the mean line inside the plot, and counts the runs whose band is clipped.
//   ux-compare-none  UX-009, UX-106: comparisons the file ranks neither primary nor secondary are headed as such.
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
        check(P, "says period data start at period 1, lowercase after the semicolon", summary.includes("; period data start at period 1"), summary);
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
        check(P, "the step buttons step a period", (await page.getAttribute("#back", "aria-label")) === "Step back to the previous period" &&
          (await page.getAttribute("#fwd", "aria-label")) === "Step forward to the next period");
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
        // the y-axis domain as drawn (lineChart records it), and the running mean as the table gives it
        const dom = JSON.parse((await page.getAttribute("#running svg", "data-y-domain")) ?? "null");
        const num = (t) => (t === "–" ? null : Number(t.replace("−", "-")));
        const rows = await page.$$eval("#running-twin tbody tr", (rs) => rs.map((r) => [...r.children].map((c) => c.textContent)));
        const rm = rows.map((r) => r.map(num));
        const tol = (v) => 1e-3 * Math.max(1, Math.abs(v));   // the table shows 4 significant digits
        const inside = (v) => v === null || (v >= dom[0] - tol(v) && v <= dom[1] + tol(v));
        check(P, "the y-axis holds the means and bands from the third run on", Array.isArray(dom) &&
          rm.filter((r) => r[0] >= 3).every((r) => inside(r[1]) && inside(r[2]) && inside(r[3])), `${JSON.stringify(dom)} vs ${JSON.stringify(rm.slice(2, 6))}`);
        check(P, "the mean line stays inside the plot", Array.isArray(dom) && rm.every((r) => inside(r[1])), JSON.stringify(dom));
        const clipped = rm.filter((r) => [r[2], r[3]].some((v) => v !== null && !inside(v))).map((r) => r[0]);
        const cap = await page.textContent("#running-cap");
        const want = clipped.length ? `The band for the first ${clipped[clipped.length - 1]} run${clipped[clipped.length - 1] === 1 ? "" : "s"} is wider than the axis; see the table.` : null;
        check(P, "the caption counts the runs whose band is clipped, or says nothing", want ? cap.includes(want) : !cap.includes("wider than the axis"), `${cap} | ${clipped}`);
      },
      async "ux-compare-none"(page) {
        const heads = await page.$$eval("#bands h2", (hs) => hs.map((h) => h.textContent));
        check("ux-compare-none", "comparisons the file ranks neither primary nor secondary are headed as such",
          heads.includes("Comparisons the file does not rank as primary or secondary"), JSON.stringify(heads));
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
