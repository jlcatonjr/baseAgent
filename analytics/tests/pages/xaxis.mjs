// e2e checks for the chosen x-axis (Jim, 2026-11-02; tmp/by-week/2026-W45/analytics-x-axis-2026-11-02.plan.md): on One
// family, Compare families, One run and Replay, any model-level reporter can be the x-axis, on a linear or log scale.
// Every average and band is taken at a common x, or not drawn, with the reason said, when x rises and falls within a
// run. The band is recomputed here from the fixture tables, by code independent of lib/xaxis.js.
// mutations.d/xaxis.mjs proves each check.
export function register({ check, ROOT, path, fs }) {
  const TREND = "../fixtures/trend-sweep/manifest.json", SWEEP = "../fixtures/schelling-sweep/manifest.json";
  const trend = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/trend-sweep/manifest.json"), "utf8"));
  const sweep = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/schelling-sweep/manifest.json"), "utf8"));
  const cfgOf = (shape) => trend.configs.find((c) => c.params.shape === shape).config_id;
  const RISING = cfgOf("still-rising");
  const fams = trend.configs.map((c) => `f=${encodeURIComponent(`${TREND}|${c.config_id}`)}`).join("&");
  const table = (fx, run) => JSON.parse(fs.readFileSync(path.join(ROOT, `fixtures/${fx}/runs/${run}/model.table.json`), "utf8"));
  const col = (tab, name) => { const i = tab.columns.findIndex((c) => c.name === name); return tab.rows.map((r) => r[i]); };
  const settle = async (page, ms = 400) => { await page.waitForLoadState("networkidle"); await page.waitForTimeout(ms); };
  const param = (page, k) => new URL(page.url()).searchParams.get(k);

  // Independent expectation: the still-rising runs' change at a common level. Linear grid of 200 over the range every
  // run reaches; each run's change interpolated linearly between its two samples around the grid value; median of three.
  const rising = trend.runs.filter((r) => r.config_id === RISING).map((r) => { const t = table("trend-sweep", r.run_id); return { x: col(t, "level"), y: col(t, "change") }; });
  const lo = Math.max(...rising.map((r) => r.x[0])), hi = Math.min(...rising.map((r) => r.x.at(-1)));
  // (the library takes the last sample of a level stretch; so does this: the last i with x[i] <= x)
  const at = (r, x) => { let i = -1; for (let k = 0; k < r.x.length; k++) if (r.x[k] <= x) i = k;
    if (i < 0) return null; if (r.x[i] === x || i === r.x.length - 1) return r.x[i] === x ? r.y[i] : null;
    return r.y[i] + (x - r.x[i]) / (r.x[i + 1] - r.x[i]) * (r.y[i + 1] - r.y[i]); };
  const expect = [0, 1, 50, 120, 199].map((k) => { const x = k === 199 ? hi : lo + (k / 199) * (hi - lo); const ys = rising.map((r) => at(r, x)).sort((a, b) => a - b);
    return { k, x, median: ys[1], mean: (ys[0] + ys[1] + ys[2]) / 3 }; });
  // the edge cases (fixtures/xaxis-edges): seed 2 has no y at ticks 8-11, so at a common total the grid values strictly
  // between its total at ticks 7 and 12 have no sample to interpolate from
  const EDGES = "../fixtures/xaxis-edges/manifest.json";
  const edge = (run) => table("xaxis-edges", run);
  const r2 = edge("r2"), tot2 = col(r2, "total"), y2 = col(r2, "y");
  const gapLo = tot2[y2.findIndex((v, i) => i && v === null) - 1], gapHi = tot2[y2.findLastIndex((v) => v === null) + 1];
  const edgeHi = Math.min(...["r1", "r2", "r3"].map((r) => col(edge(r), "total").at(-1)));
  const gapRows = Array.from({ length: 200 }, (_, k) => (k / 199) * edgeHi).filter((x) => x > gapLo && x < gapHi).length;
  const close = (cell, v) => Math.abs(Number(cell) - v) <= Math.max(1e-9, Math.abs(v) * 6e-4);
  // samples a log x and y axis can't draw among the still-rising runs: level at zero or below, else change at zero or below
  const offX = rising.reduce((a, r) => a + r.x.filter((x, i) => Number.isFinite(x) && Number.isFinite(r.y[i]) && x <= 0).length, 0);
  const offY = rising.reduce((a, r) => a + r.x.filter((x, i) => Number.isFinite(x) && Number.isFinite(r.y[i]) && x > 0 && r.y[i] <= 0).length, 0);
  // a declared clock (FU4; fixtures/xaxis-clock): `trades` is a count per tick declared cumulative, so "cumulative trades"
  // is an x choice. Recomputed here: each run's running total (a missing sample counts as 0), price interpolated to a
  // common total on a grid of 200 over the range every run reaches. xaxis-clock-sparse is sampled every 2 ticks.
  const CLOCK = "../fixtures/xaxis-clock/manifest.json", SPARSE = "../fixtures/xaxis-clock-sparse/manifest.json";
  const clockMan = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/xaxis-clock/manifest.json"), "utf8"));
  const sparseMan = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/xaxis-clock-sparse/manifest.json"), "utf8"));
  const CUM = "cumulative trades", cumQ = encodeURIComponent(CUM);
  const clockRuns = ["r1", "r2", "r3"].map((r) => { const t = table("xaxis-clock", r); let s = 0;
    return { x: col(t, "trades").map((v) => (s += Number.isFinite(v) ? v : 0)), y: col(t, "price") }; });
  const cHi = Math.min(...clockRuns.map((r) => r.x.at(-1)));
  const clockExpect = Array.from({ length: 200 }, (_, k) => k).map((k) => { const x = k === 199 ? cHi : (k / 199) * cHi; const ys = clockRuns.map((r) => at(r, x)).sort((a, b) => a - b);
    return { k, x, median: ys[1], mean: (ys[0] + ys[1] + ys[2]) / 3 }; });
  const PLAIN = "../fixtures/xaxis-clock-plain/manifest.json";
  const plainMan = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/xaxis-clock-plain/manifest.json"), "utf8"));
  const plainFams = [[CLOCK, clockMan], [PLAIN, plainMan]].map(([u, m]) => `f=${encodeURIComponent(`${u}|${m.configs[0].config_id}`)}`).join("&");
  // the x choice's note (UX-402): [hidden, text, the select's aria-describedby === the note's id]
  const xHint = (page) => page.$eval('[data-control="x"]', (s) => { const h = document.getElementById(`${s.id}-hint`);
    return h && [h.hidden, h.textContent, h.getAttribute("role"), s.getAttribute("aria-describedby") === h.id]; });
  const GAP1 = (where) => `1 missing sample${where} adds nothing to cumulative trades: the total leaves out whatever happened at that tick.`;
  const clockFams = [clockMan, sparseMan].map((m, i) => `f=${encodeURIComponent(`${[CLOCK, SPARSE][i]}|${m.configs[0].config_id}`)}`).join("&");
  const disabledX = (page) => page.$$eval('[data-control="x"] option', (os) => os.filter((o) => o.disabled).map((o) => [o.value, o.textContent]));
  // runs of the sweep's first family whose segregation rises and falls
  const fam0 = sweep.runs.filter((r) => r.config_id === sweep.configs[0].config_id && !r.excluded);
  const upDown = fam0.filter((r) => { const v = col(table("schelling-sweep", r.run_id), "segregation").filter(Number.isFinite);
    return v.some((x, i) => i && x > v[i - 1]) && v.some((x, i) => i && x < v[i - 1]); }).length;

  const controls = (page) => page.evaluate(() => {
    const x = document.querySelector('[data-control="x"]'), s = document.querySelector('[data-control="scale"]');
    return x && s ? { x: x.value, xs: [...x.options].map((o) => o.value), scale: s.value, scales: [...s.options].map((o) => o.value),
      xLabel: x.closest("label")?.firstChild?.textContent?.trim(), sLabel: s.closest("label")?.firstChild?.textContent?.trim(),
      pinned: !!x.closest("[data-pin]") && !!s.closest("[data-pin]") } : null;
  });
  const chart = (page, sel) => page.evaluate((q) => {
    const svg = document.querySelector(`${q} svg`);
    return svg ? { scale: svg.getAttribute("data-scale"), texts: [...svg.querySelectorAll(":scope > g > text")].map((t) => t.textContent),
      lines: [...svg.querySelectorAll("path[data-line]")].map((p) => p.dataset.line), runs: svg.querySelectorAll("g.run-marks > g.run").length,
      cursor: svg.querySelectorAll("line.cursor").length, dots: [...svg.querySelectorAll("circle.mark")].filter((c) => c.getAttribute("fill") !== "transparent").map((c) => c.getAttribute("aria-label")) } : null;
  }, sel);
  const rows = (page, sel) => page.$$eval(`${sel} tbody tr`, (rs) => rs.map((r) => [...r.children].map((c) => c.textContent)));
  const heads = (page, sel) => page.$$eval(`${sel} thead th`, (hs) => hs.map((h) => h.textContent));
  // hover a run's line or dot where the pointer really reaches it (elementFromPoint), and read the tooltip
  const hoverRun = async (page, q) => {
    const pt = await page.evaluate((sel) => {
      for (const t of document.querySelectorAll(sel)) {
        t.scrollIntoView({ block: "center" });
        const m = t.getScreenCTM(), pts = [];
        if (t.tagName === "circle") pts.push([Number(t.getAttribute("cx")), Number(t.getAttribute("cy"))]);
        else { const L = t.getTotalLength(); for (let f = 0.1; f < 1; f += 0.1) { const p = t.getPointAtLength(L * f); pts.push([p.x, p.y]); } }
        for (const [x, y] of pts) { const px = m.a * x + m.c * y + m.e, py = m.b * x + m.d * y + m.f; if (document.elementFromPoint(px, py) === t) return { x: px, y: py }; }
      }
      return null;
    }, q);
    if (!pt) return null;
    await page.mouse.move(pt.x, pt.y);
    await page.waitForTimeout(150);
    const tip = (await page.locator("#tooltip").isVisible()) ? (await page.textContent("#tooltip")).replace(/\s+/g, " ") : null;
    await page.mouse.move(0, 0);
    return tip;
  };

  return {
    pages: {
      "x-one-family": { url: `ensemble/index.html?manifest=${TREND}&config=${RISING}&reporter=change&x=level` },
      "x-one-family-none": { url: `ensemble/index.html?manifest=${SWEEP}&reporter=share_unhappy&x=segregation` },
      "x-compare": { url: `families/index.html?${fams}&reporter=change&x=level` },
      "x-one-run": { url: `run/index.html?manifest=${TREND}&run=${trend.runs.find((r) => r.config_id === RISING).run_id}&x=level` },
      "x-replay": { url: `replay/index.html?manifest=${SWEEP}&config=${sweep.configs[0].config_id}&series=unhappy&x=segregation&t=3` },
      "x-bad-address": { url: `ensemble/index.html?manifest=${TREND}&x=nope` },
      "x-edges-gap": { url: `ensemble/index.html?manifest=${EDGES}&reporter=y&x=total` },
      "x-edges-down": { url: `ensemble/index.html?manifest=${EDGES}&reporter=total&x=stock` },
      "x-edges-nox": { url: `ensemble/index.html?manifest=${EDGES}&reporter=y&x=placed` },
      "x-clock": { url: `ensemble/index.html?manifest=${CLOCK}&reporter=price&x=${cumQ}` },
      "x-clock-run": { url: `run/index.html?manifest=${CLOCK}&run=${clockMan.runs[0].run_id}&x=${cumQ}` },
      "x-clock-sparse": { url: `ensemble/index.html?manifest=${SPARSE}&reporter=price&x=${cumQ}` },
      "x-clock-compare": { url: `families/index.html?${clockFams}&reporter=price&x=${cumQ}` },
      "x-clock-undeclared": { url: `families/index.html?${plainFams}&reporter=price&x=${cumQ}` },
      "x-clock-compare-on": { url: `families/index.html?${[clockMan, clockMan].map((m) => `f=${encodeURIComponent(`${CLOCK}|${m.configs[0].config_id}`)}`).join("&")}&reporter=price&x=${cumQ}` },
      "x-log-band": { url: `ensemble/index.html?manifest=${TREND}&config=${cfgOf("settles-early")}&reporter=change&scale=logy` },
    },
    tests: {
      async "x-one-family"(page) {
        const P = "x-one-family";
        const c = await controls(page);
        check(P, "an x-axis choice (time, then every model-level reporter) and a scale choice, named for the trajectories, in the pinned settings",
          c && c.xLabel === "Trajectories: x-axis" && c.sLabel === "Trajectories: scale" && JSON.stringify(c.xs) === '["","level","change"]' &&
          JSON.stringify(c.scales) === '["linear","logy","logx","loglog"]' && c.pinned, JSON.stringify(c));
        check(P, "the address's x is chosen", c?.x === "level" && c.scale === "linear", JSON.stringify(c));
        let ch = await chart(page, "#traj");
        check(P, "the chart's x-axis is the reporter, on linear scales", ch?.texts.includes("level") && ch.scale === "linear linear", JSON.stringify(ch));
        let cap = await page.textContent("#traj-cap");
        check(P, "the caption says the median and band are taken at a common level, over the range every run reaches",
          cap.includes("the median of the 3 runs at each level") && cap.includes("the range every run reaches") && cap.includes("by level") &&
          /seed \d+ (starts highest|'s range)/.test(cap), cap);
        const hs = await heads(page, "#traj-twin"), rs = await rows(page, "#traj-twin");
        check(P, "the table gives the band by level, every row over all 3 runs", hs[0] === "level" && rs.length === 200 && rs.every((r) => r[1] === "3"), JSON.stringify({ hs, n: rs.length, r: rs[0] }));
        const bad = expect.filter((e) => !(close(rs[e.k]?.[0], e.x) && close(rs[e.k]?.[3], e.median) && close(rs[e.k]?.[5], e.mean)));
        check(P, "its levels, medians and means are the runs interpolated to a common level (recomputed here)", !bad.length,
          JSON.stringify(bad.map((e) => ({ e, row: rs[e.k] }))));
        const median = (await chart(page, "#traj")).lines.filter((n) => !n.startsWith("seed"));
        check(P, "the thick line is drawn", JSON.stringify(median) === '["median"]', JSON.stringify(median));
        const tip = await hoverRun(page, "#traj g.run-marks circle");
        check(P, "a run's tooltip gives its tick, its level and its change", tip !== null && /t = \d+/.test(tip) && /level [\d.]+/.test(tip) && /change -?[\d.]+/.test(tip), String(tip));
        // chosen with the control (not only read from the address): the address follows each choice
        await page.selectOption('[data-control="x"]', "");
        await settle(page);
        const atTime = param(page, "x");
        await page.selectOption('[data-control="x"]', "level");
        await settle(page);
        check(P, "the address keeps the x-axis as it is chosen", atTime === null && param(page, "x") === "level", `${atTime} / ${page.url()}`);
        // log x and y: the axes are log, the samples they can't draw are counted, and the band's numbers don't change
        await page.selectOption('[data-control="scale"]', "loglog");
        await settle(page);
        ch = await chart(page, "#traj");
        cap = await page.textContent("#traj-cap");
        check(P, "log x and y: both axes are drawn on a log scale, and their titles say so", ch?.scale === "log log" &&
          ch.texts.includes("level (log scale)") && ch.texts.includes("change (log scale)"), JSON.stringify(ch));
        check(P, "log x and y: the caption says so, and counts the samples a log axis can't draw, by axis", cap.includes("Scale: log on both axes.") &&
          cap.includes(`${offX} samples with level at zero or below`) && (offY ? cap.includes(`${offY} sample`) : !cap.includes("with change at zero or below")) &&
          cap.includes("and band are computed the same way on every scale"), `${offX}/${offY}: ${cap}`);
        check(P, "the band's numbers are the same on every scale", JSON.stringify(await rows(page, "#traj-twin")) === JSON.stringify(rs), "");
        check(P, "the address keeps the scale", param(page, "scale") === "loglog", page.url());
        await page.reload();
        await settle(page);
        const again = await controls(page);
        check(P, "a reload keeps the x-axis and the scale", again?.x === "level" && again.scale === "loglog" && (await chart(page, "#traj"))?.scale === "log log", JSON.stringify(again));
        // back to time and linear: the defaults leave the address
        await page.selectOption('[data-control="scale"]', "linear");
        await settle(page);
        // by keyboard: Tab from the control before it reaches the x-axis choice, which carries its name (a closed
        // select's arrow keys differ by platform, so the choice itself is made with the control)
        await page.focus("#avg");
        let tabs = 0, at = null;
        while (tabs++ < 12) { await page.keyboard.press("Tab"); at = await page.evaluate(() => document.activeElement?.dataset?.control ?? null); if (at === "x") break; }
        const named = await page.evaluate(() => { const e = document.activeElement; return e?.labels?.[0]?.textContent?.trim().startsWith("Trajectories: x-axis") ?? false; });
        check(P, "the x-axis choice is reached by Tab and named by its label", at === "x" && named, `${at} after ${tabs} tabs`);
        await page.selectOption('[data-control="x"]', "");
        await settle(page);
        ch = await chart(page, "#traj");
        cap = await page.textContent("#traj-cap");
        check(P, "time again: the x-axis is the tick, and the defaults leave the address", ch?.texts.includes("tick") && ch.scale === "linear linear" &&
          param(page, "x") === null && param(page, "scale") === null && cap.includes("by tick"), JSON.stringify({ t: ch?.texts, u: page.url() }));
        // a laptop window: the settings, x-axis included, still pin (they stay under a third of the window)
        await page.setViewportSize({ width: 1280, height: 720 });
        await settle(page);
        await page.evaluate(() => { const n = document.querySelector("[data-pin]"); scrollTo(0, n.getBoundingClientRect().top + scrollY + n.offsetHeight + 400); });
        await settle(page, 200);
        const pin = await page.evaluate(() => { const n = document.querySelector("[data-pin]"); return { pinned: n.classList.contains("pinned"), h: n.offsetHeight, H: innerHeight }; });
        check(P, "at 1280 × 720 the settings with the x-axis still pin", pin.pinned && pin.h <= pin.H / 3, JSON.stringify(pin));
      },
      async "x-one-family-none"(page) {
        const P = "x-one-family-none";
        const ch = await chart(page, "#traj"), cap = await page.textContent("#traj-cap");
        check(P, "x rises and falls within a run: no median and no band, and the caption says why",
          ch && ch.lines.every((n) => n.startsWith("seed")) && cap.includes(`No median or band: segregation rises and falls within ${upDown === fam0.length ? `every one of the ${fam0.length}` : `${upDown} of the ${fam0.length}`} runs`) &&
          cap.includes("Choose tick as the x-axis"), JSON.stringify({ upDown, lines: ch?.lines, cap }));
        check(P, "the runs are still drawn, against segregation", ch?.runs > 0 && ch.texts.includes("segregation"), JSON.stringify(ch));
        const note = await page.$eval("#traj-twin", (n) => ({ table: n.querySelectorAll("table").length, status: n.querySelector('[role="status"]')?.textContent ?? null }));
        check(P, "no table of a band that isn't drawn; in its place the reason, announced", note.table === 0 && /^No band table by segregation: segregation rises and falls/.test(note.status ?? ""), JSON.stringify(note));
        check(P, "the charts that don't follow the x-axis say so", (await page.textContent("#dist-cap")).includes("The x-axis and scale choices change only the trajectories") &&
          (await page.textContent("#running-cap")).includes("The x-axis and scale choices change only the trajectories"), "");
      },
      async "x-compare"(page) {
        const P = "x-compare";
        const c = await controls(page);
        check(P, "the X axis offers time and the reporters every family shares, in the pinned settings", c?.pinned && JSON.stringify(c.xs) === '["","level","change"]' && c.x === "level", JSON.stringify(c));
        let ch = await chart(page, "#traj"), cap = await page.textContent("#traj-cap");
        const lbl = (shape) => `shape=${shape}`;
        check(P, "only the family whose level never falls has a median at a common level", JSON.stringify(ch?.lines.filter((n) => !n.includes("seed"))) === JSON.stringify([lbl("still-rising")]), JSON.stringify(ch?.lines));
        check(P, "the caption names each family without one, and why", ["settles-early", "settles-late"].every((s) => cap.includes(`${lbl(s)} has no median or band: level rises and falls within`)) &&
          !cap.includes(`${lbl("still-rising")} has no median`) && cap.includes(`For ${lbl("still-rising")}, the median and band are taken at a common level`), cap);
        const status = await page.$eval("#traj-twin", (n) => n.querySelector('[role="status"]')?.textContent ?? "");
        check(P, "the families without a band are announced beside the table", status.startsWith("No band by level: ") && status.includes(lbl("settles-early")), status);
        const hs = await heads(page, "#traj-twin");
        check(P, "the table is by level", hs.includes("level") && !hs.includes("t"), JSON.stringify(hs));
        // log y drops settles-late's negative changes, which are where its level falls: it must still have no band
        await page.selectOption('[data-control="scale"]', "loglog");
        await settle(page);
        ch = await chart(page, "#traj");
        cap = await page.textContent("#traj-cap");
        check(P, "on a log axis, a family whose level falls still has no median (judged before the log drops)",
          JSON.stringify(ch?.lines.filter((n) => !n.includes("seed"))) === JSON.stringify([lbl("still-rising")]) && cap.includes(`${lbl("settles-late")} has no median or band`), JSON.stringify(ch?.lines));
        check(P, "log x and y on every chart", ch?.scale === "log log" && /\d+ samples? with (level|change) at zero or below/.test(cap), JSON.stringify({ s: ch?.scale, cap }));
      },
      async "x-one-run"(page) {
        const P = "x-one-run";
        const c = await controls(page);
        check(P, "the x-axis and scale choices, named for the reporter charts, are in the pinned settings", c?.pinned && c.x === "level" && c.xLabel === "Reporter charts: x-axis", JSON.stringify(c));
        const h = await page.textContent("#series-h");
        const figs = await page.$$eval("#series figure", (fs) => fs.map((f) => ({ texts: [...f.querySelectorAll("svg > g > text")].map((t) => t.textContent), scale: f.querySelector("svg")?.getAttribute("data-scale") })));
        check(P, "each other reporter is drawn against level; level's own chart is left out", h === "Every reporter against level" && figs.length === 1 &&
          figs[0].texts.includes("level") && figs[0].texts.includes("change (fraction)"), JSON.stringify({ h, figs }));
        const hs = await heads(page, "#series figure");
        check(P, "its table gives each sample's time, level and change", JSON.stringify(hs) === '["t","level","change"]', JSON.stringify(hs));
        const tip = await page.$eval("#series circle.mark", (m) => m.getAttribute("aria-label"));
        check(P, "each mark names its tick, its level and its value", /^change, t = \d+, level [\d.]+, -?[\d.]+$/.test(tip ?? ""), String(tip));
      },
      async "x-replay"(page) {
        const P = "x-replay";
        const c = await controls(page);
        check(P, "an x-axis offering time and the traces' scalars, beside the series chart (not in the playback bar)",
          c && !c.pinned && c.xLabel === "X-axis" && JSON.stringify(c.xs) === '["","segregation","unhappy"]' && c.x === "segregation" && !!(await page.$("figure #series-axis [data-control=x]")), JSON.stringify(c));
        const ch = await chart(page, "#series-chart");
        const traced = sweep.runs.filter((r) => r.config_id === sweep.configs[0].config_id && r.files?.trace);
        check(P, "no dashed time cursor; a dot on each run where it is at the current tick", ch?.cursor === 0 && ch.dots.length === traced.length &&
          ch.dots.every((d) => /^seed \d+ at t = [0-3], segregation = /.test(d)), JSON.stringify(ch?.dots));
        check(P, "no run labels at the line ends (they would collide)", !ch?.texts.some((t) => /^seed \d+$/.test(t)), JSON.stringify(ch?.texts));
        const cap = await page.textContent("#series-cap");
        check(P, "the caption says what the dots are and that lines double back", cap.startsWith("unhappy against segregation") && cap.includes("doubles back") &&
          cap.includes("or at its last sample if it has ended"), cap);
        await page.click("#series-twin details.twin > summary");   // the reader opens the table; stepping on must not shut it
        const before = (await chart(page, "#series-chart")).dots;
        await page.click("#fwd");
        await settle(page, 250);
        const after = (await chart(page, "#series-chart")).dots;
        check(P, "an opened series table stays open as the chart redraws", await page.$eval("#series-twin details.twin", (d) => d.open), "");
        await page.click("#series-twin details.twin > summary");   // shut again, as the page opened (the shared CSV check opens it)
        check(P, "stepping on moves the dots to the next tick", after.some((d, i) => d !== before[i]) && after.every((d) => /at t = [0-4],/.test(d)), JSON.stringify({ before, after }));
      },
      async "x-edges-gap"(page) {
        const P = "x-edges-gap";
        const rs = await rows(page, "#traj-twin"), cap = await page.textContent("#traj-cap");
        const blank = rs.filter((r) => r[1] !== "3");
        check(P, "inside a run's gap the band is left blank, never bridged: those rows have that run missing and no median",
          gapRows > 0 && blank.length === gapRows && blank.every((r) => r[1] === "2" && r[3] === "") && rs.length === 200, JSON.stringify({ gapRows, n: blank.length, r: blank[0] }));
        check(P, "the caption counts the blank values and says why", cap.includes(`At ${gapRows} of those values some run has no sample to interpolate from (a gap)`), cap);
      },
      async "x-edges-down"(page) {
        const P = "x-edges-down";
        const ch = await chart(page, "#traj"), rs = await rows(page, "#traj-twin"), hs = await heads(page, "#traj-twin");
        // total = tick * (1 + seed/10) and stock = 100 - tick * (2 + seed/5), so at any stock every seed's total is (100 - stock)/2
        check(P, "an x that only falls (a stock drawn down) has a median and band", ch?.lines.includes("median") && hs[0] === "stock" && rs.length === 200 && rs.every((r) => r[1] === "3"), JSON.stringify(hs));
        check(P, "its band is the runs at a common stock (recomputed here)", [rs[0], rs[199], rs[100]].every((r) => close(r[3], (100 - Number(r[0])) / 2)), JSON.stringify([rs[0], rs[100], rs[199]]));
      },
      async "x-edges-nox"(page) {
        const P = "x-edges-nox";
        const ch = await chart(page, "#traj"), cap = await page.textContent("#traj-cap");
        check(P, "a run with values but no x is not silently left out: no median or band, and the caption says which and why",
          ch && !ch.lines.includes("median") && cap.includes("No median or band: 1 of the 3 runs has values but no placed to place them at"), cap);
      },
      async "x-log-band"(page) {
        const P = "x-log-band";
        const band = await page.$eval("#traj svg path[stroke='none']", (b) => (b.getAttribute("d") ?? "").split("M").length - 1);
        const cap = await page.textContent("#traj-cap");
        check(P, "on log y the band breaks where its lower edge is zero or below, never joined across", band > 1 && /The band is left blank at \d+ points? where its lower edge is zero or below/.test(cap), `${band} pieces; ${cap}`);
      },
      async "x-clock"(page) {
        const P = "x-clock";
        const c = await controls(page);
        check(P, "a declared clock is an x choice, after time and before the reporters", JSON.stringify(c?.xs) === `["","${CUM}","trades","price"]` && c.x === CUM,
          JSON.stringify(c));
        const hs = await heads(page, "#traj-twin"), rs = await rows(page, "#traj-twin"), ch = await chart(page, "#traj");
        check(P, "the band is taken at a common running total, every row over all 3 runs", hs[0] === CUM && rs.length === 200 && rs.every((r) => r[1] === "3") &&
          ch?.texts.includes(CUM) && ch.lines.includes("median"), JSON.stringify({ hs, n: rs.length, r: rs[0] }));
        const bad = clockExpect.filter((e) => !(close(rs[e.k]?.[0], e.x) && close(rs[e.k]?.[3], e.median) && close(rs[e.k]?.[5], e.mean)));
        check(P, "its totals, medians and means are the runs' running totals, a missing sample counted as 0 (recomputed here)", !bad.length,
          JSON.stringify(bad.map((e) => ({ e, row: rs[e.k] }))));
        await page.reload();
        await settle(page);
        check(P, "the address keeps the clock", param(page, "x") === CUM && (await controls(page))?.x === CUM, page.url());
        const cap = await page.textContent("#traj-cap"), hint = await xHint(page);
        check(P, "the caption counts the missing sample (UX-401, UX-502)", cap.includes(GAP1(", in 1 of the 3 runs,")), cap);
        check(P, "with every choice offered, no note under the x choice", hint?.[0] === true && hint[3] === false, JSON.stringify(hint));
      },
      async "x-clock-run"(page) {
        const P = "x-clock-run";
        const h = await page.textContent("#series-h");
        check(P, "One run offers the clock and draws every reporter against it", h === `Every reporter against ${CUM}` && (await controls(page))?.x === CUM, h);
        const cap = await page.textContent("#series-cap");
        check(P, "One run: the caption counts seed 1's missing sample (UX-401, UX-502)", cap.includes(GAP1("")), cap);
      },
      async "x-clock-sparse"(page) {
        const P = "x-clock-sparse";
        const c = await controls(page), off = await disabledX(page), said = await page.evaluate(() => document.body.innerText);
        check(P, "runs sampled every 2 ticks: the clock is listed but not offered, and says why", c?.x === "" && off.length === 1 && off[0][0] === CUM &&
          off[0][1] === `${CUM} (unavailable)` && param(page, "x") === null, JSON.stringify({ c, off }));
        const hint = await xHint(page);
        check(P, "a note under the x choice says why and what to do, and describes the choice (UX-402)", hint?.[0] === false && hint[2] === "note" && hint[3] === true &&
          hint[1] === `${CUM} is unavailable: these runs are sampled every 2 ticks, so a running total of the samples would undercount; rerun with every tick sampled (every = 1) to use it.`,
          JSON.stringify(hint));
        check(P, "an address naming it falls back to time, and says why", said.includes(`"${CUM}" isn't offered as the x-axis: these runs are sampled every 2 ticks`) &&
          said.includes("showing ticks."), said.slice(0, 400));
      },
      async "x-clock-compare"(page) {
        const P = "x-clock-compare";
        const c = await controls(page), off = await disabledX(page), said = await page.evaluate(() => document.body.innerText);
        check(P, "Compare families: a clock one family can't offer is not offered for both, and the page says why", c?.x === "" &&
          off.length === 1 && off[0][0] === CUM && said.includes(`"${CUM}" isn't offered as the x-axis`), JSON.stringify({ c, off }));
      },
      async "x-clock-undeclared"(page) {
        const P = "x-clock-undeclared";
        const c = await controls(page), said = await page.evaluate(() => document.body.innerText);
        check(P, "Compare families: a clock one family doesn't declare is not listed, and the page names it (UX-404)", c?.x === "" && !c.xs.includes(CUM) &&
          said.includes(`Not every family declares trades cumulative, so "${CUM}" isn't offered as the x-axis; showing ticks.`), JSON.stringify({ c, said: said.slice(0, 400) }));
      },
      async "x-clock-compare-on"(page) {
        const P = "x-clock-compare-on";
        const c = await controls(page), cap = await page.textContent("#traj-cap");
        check(P, "Compare families draws the clock and counts every family's missing samples (UX-401)", c?.x === CUM &&
          cap.split(GAP1(", in 1 of the 3 runs,")).length === 3, JSON.stringify({ c, cap }));
      },
      async "x-bad-address"(page) {
        const P = "x-bad-address";
        const c = await controls(page);
        const said = await page.evaluate(() => document.body.innerText);
        check(P, "an address naming a reporter the data lack falls back to time, and says so", c?.x === "" &&
          said.includes('records no reporter "nope" to use as the x-axis; showing ticks.') && param(page, "x") === null, JSON.stringify(c));
      },
    },
  };
}
