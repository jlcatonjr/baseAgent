// e2e checks for Show each run (Jim, 2026-11-02; tmp/by-week/2026-W45/run-marks/): on One family and Compare families
// one page-level toggle shows or hides each run's marks in every chart (its line in the trajectories, its dot by the
// mean) and a slider sets their opacity, so the median, band and mean read against the runs they summarise. The choice survives a redraw and a reload (it is kept in the address). mutations.d/run_marks.mjs proves
// each check.
const AUG = "../fixtures/augmented-synthetic/manifest.json";

export function register({ check, MAN, ROOT, path, fs }) {
  const sweep = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/schelling-sweep/manifest.json"), "utf8"));
  const aug = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/augmented-synthetic/manifest.json"), "utf8"));
  const settle = async (page, ms = 500) => { await page.waitForLoadState("networkidle"); await page.waitForTimeout(ms); };
  const fams = sweep.configs.slice(0, 3);
  const famUrl = `families/index.html?${fams.map((c) => `f=${encodeURIComponent(`${MAN}|${c.config_id}`)}`).join("&")}`;
  // The control in `box` and the run marks in `chart`: what a reader sees and what assistive technology hears.
  const look = (page, box, chart) => page.evaluate(([b, c]) => {
    const t = document.querySelector(`${b} button.toggle`), s = document.querySelector(`${b} input[type=range]`);
    const lab = s ? document.querySelector(`label[for="${s.id}"]`) : null;
    const gs = [...document.querySelectorAll(`${c} g.run-marks`)];
    const marks = gs.flatMap((g) => [...g.querySelectorAll("circle, rect, path")]);
    return { toggle: t ? { text: t.textContent.trim(), pressed: t.getAttribute("aria-pressed"), tag: t.tagName } : null,
      slider: s ? { label: lab?.textContent, value: Number(s.value), disabled: s.disabled, out: document.querySelector(`${b} output`)?.textContent } : null,
      groups: gs.length, opacity: gs.map((g) => g.getAttribute("opacity")), display: gs.map((g) => g.getAttribute("display")),
      marks: marks.length, seen: marks.filter((m) => { const r = m.getBoundingClientRect(); return r.width > 0 && r.height > 0; }).length,
      focusable: gs.flatMap((g) => [...g.querySelectorAll("[tabindex='0']")]).filter((m) => m.getClientRects().length).length };
  }, [box, chart]);
  const param = (page, k) => new URL(page.url()).searchParams.get(k);
  // The runs drawn over time in `chart`: one entry per run, as points (a group of dots) or a line, and its colour.
  const runsIn = (page, chart) => page.$$eval(`${chart} g.run-marks > g[data-run]`, (es) => es.map((e) => {
    const line = e.querySelector("path:not(.hit)");
    return { style: line ? "lines" : "points", name: e.getAttribute("data-run"), dots: e.querySelectorAll("circle").length,
      colour: window.d3.color(line ? line.getAttribute("stroke") : e.querySelector("circle")?.getAttribute("fill") ?? "#000").formatHex() };
  }));
  // A point in page coordinates where `sel`'s n-th element is what the pointer reaches (elementFromPoint), as a reader
  // would hover it: a dot's centre, or a point along a line's hit path; null when every such point is covered.
  const reachable = (page, sel, n = 0) => page.evaluate(([q, k]) => {
    const els = [...document.querySelectorAll(q)];
    for (const e of els.slice(k)) {
      const targets = e.tagName === "g" ? [...e.querySelectorAll("circle, path.hit")] : [e];
      for (const t of targets) {
        t.scrollIntoView({ block: "center" });   // elementFromPoint sees only the viewport
        const m = t.getScreenCTM(), pts = [];
        if (t.tagName === "circle") pts.push([Number(t.getAttribute("cx")), Number(t.getAttribute("cy"))]);
        else { const L = t.getTotalLength(); for (let f = 0.1; f < 1; f += 0.1) { const p = t.getPointAtLength(L * f); pts.push([p.x, p.y]); } }
        for (const [x, y] of pts) {
          const px = m.a * x + m.c * y + m.e, py = m.b * x + m.d * y + m.f;
          if (document.elementFromPoint(px, py) === t) return { x: px, y: py, run: e.getAttribute("data-run") ?? null };
        }
      }
    }
    return null;
  }, [sel, n]);
  // Hover a run in `chart` where it can be reached: the tooltip's text, which run, and whether that run is lit up.
  const hoverRun = async (page, chart) => {
    const at = await reachable(page, `${chart} g.run-marks > g[data-run]`);
    if (!at) return { tip: null, hot: false, run: null, after: {} };
    await page.mouse.move(at.x, at.y);
    await page.waitForTimeout(120);
    const lit = () => page.$$eval(`${chart} g.run-marks > g.hot`, (gs) => gs.map((g) => g.getAttribute("data-run")));
    const out = { run: at.run, tip: (await page.locator("#tooltip").isVisible()) ? (await page.textContent("#tooltip")).replace(/\s+/g, " ") : null, hot: false };
    const hot = await lit();
    out.hot = hot.length === 1 && hot[0] === at.run;
    await page.mouse.move(0, 0);
    await page.waitForTimeout(80);
    out.after = { tip: await page.locator("#tooltip").isVisible(), hot: (await lit()).length > 0 };
    return out;
  };
  const slide = (page, sel, v) => page.$eval(sel, (e, val) => { e.value = val; e.dispatchEvent(new Event("input", { bubbles: true })); }, v);

  return {
    pages: {
      "rm-one-family": { url: `ensemble/index.html?manifest=${MAN}` },
      "rm-histogram": { url: `ensemble/index.html?manifest=${AUG}` },
      "rm-running": { url: `ensemble/index.html?manifest=${AUG}` },
      "rm-compare": { url: famUrl },
      "rm-compare-many": { url: `families/index.html?${sweep.configs.map((c) => `f=${encodeURIComponent(`${MAN}|${c.config_id}`)}`).join("&")}` },
    },
    tests: {
      async "rm-one-family"(page) {
        const P = "rm-one-family";
        const runs = sweep.runs.filter((r) => r.config_id === sweep.configs[0].config_id && r.status !== "failed");
        let s = await look(page, "#runs-ctl", "#dist");
        check(P, "a Show each run toggle, pressed, and a Run opacity slider at 100%", s.toggle?.tag === "BUTTON" && s.toggle.text.endsWith("Show each run") &&
          s.toggle.pressed === "true" && s.slider?.label === "Run opacity" && s.slider.value === 100 && s.slider.out === "100%" && !s.slider.disabled, JSON.stringify(s));
        check(P, "every run's dot is drawn inside the run marks", s.groups === 1 && s.marks === runs.length && s.seen === runs.length, JSON.stringify(s));
        // one control for the page, in its controls panel, saying what it governs
        const place = await page.evaluate(() => { const t = document.querySelector("#runs-ctl button.toggle");
          return { inView: !!t?.closest("#view"), note: document.getElementById(t?.getAttribute("aria-describedby") ?? "")?.textContent ?? "", count: document.querySelectorAll("main button.toggle").length }; });
        check(P, "one page-level control, in the family's controls, that says it governs every chart", place.inView && place.count === 1 &&
          /every chart on this page/.test(place.note) && /trajectories/.test(place.note), JSON.stringify(place));
        const sampled = sweep.runs.filter((r) => r.config_id === sweep.configs[0].config_id && r.status !== "failed").length;
        let t = await look(page, "#runs-ctl", "#traj");
        let rs = await runsIn(page, "#traj");
        const box = async () => (await page.$("#runs-ctl select")) && page.$eval("#runs-ctl select", (e) => ({ label: document.querySelector(`label[for="${e.id}"]`)?.textContent, value: e.value, disabled: e.disabled,
          options: [...e.options].map((o) => o.value) }));
        let b = await box();
        check(P, "a Runs drawn as box, points by default, offering points and lines", b?.label === "Runs drawn as" && b.value === "points" && !b.disabled &&
          JSON.stringify(b.options) === '["points","lines"]', JSON.stringify(b));
        check(P, "as points, each run's trajectory is a dot at each sample", rs.length === sampled && rs.every((r) => r.style === "points" && r.dots > 0) &&
          await page.$eval("#traj g.run-marks", (g) => g.getAttribute("data-style")) === "points", JSON.stringify(rs));
        const famRuns = sweep.runs.filter((r) => r.config_id === sweep.configs[0].config_id);
        const named = (h) => famRuns.find((r) => h.run === `seed ${r.seed}` && h.tip?.includes(`seed ${r.seed} (${r.run_id})`) && h.tip.includes(r.status));
        let h = await hoverRun(page, "#traj");
        check(P, "hovering a run's dot shows which run, its status and the sample's value, and lights the run up", !!named(h) &&
          /t = \d+/.test(h.tip) && /segregation \d/.test(h.tip) && h.hot && !h.after.tip && !h.after.hot, JSON.stringify(h));
        await page.selectOption("#runs-ctl select", "lines");
        await settle(page, 300);
        h = await hoverRun(page, "#traj");
        check(P, "hovering a run's line shows its tooltip and lights the run up", !!named(h) && /t = \d+/.test(h.tip) && h.hot && !h.after.hot, JSON.stringify(h));
        rs = await runsIn(page, "#traj");
        check(P, "as lines, each run's trajectory is a line; the address keeps it", rs.length === sampled && rs.every((r) => r.style === "lines") &&
          param(page, "runsas") === "lines" && (await page.textContent("#traj-cap")).startsWith("Thin lines"), JSON.stringify(rs));
        await page.reload();
        await settle(page);
        b = await box();
        rs = await runsIn(page, "#traj");
        check(P, "a reload keeps lines", b.value === "lines" && rs.every((r) => r.style === "lines") && rs.length === sampled, JSON.stringify({ b, rs }));
        await page.selectOption("#runs-ctl select", "points");
        await settle(page, 300);
        rs = await runsIn(page, "#traj");
        check(P, "back to points; the default leaves the address", rs.every((r) => r.style === "points") && param(page, "runsas") === null &&
          (await page.textContent("#traj-cap")).startsWith("Small dots"), JSON.stringify(rs));
        t = await look(page, "#runs-ctl", "#traj");
        const trajOrder = await page.evaluate(() => { const g = document.querySelector("#traj g.run-marks"), med = document.querySelector('#traj path[data-line="median"]');
          return { medInside: !!med?.closest("g.run-marks"), before: g && med ? !!(g.compareDocumentPosition(med) & Node.DOCUMENT_POSITION_FOLLOWING) : false }; });
        check(P, "each run's trajectory is a run mark, under the median", t.groups === 1 && t.marks > 0 && !trajOrder.medInside && trajOrder.before, JSON.stringify({ t, trajOrder }));
        // the mean's rule runs up through the dots, at the mean bar's position
        const rule = await page.evaluate(() => {
          const l = document.querySelector("#dist line.mean-rule"), bar = document.querySelector("#dist g > rect[width='3']");
          const dots = [...document.querySelectorAll("#dist g.run-marks circle")].map((c) => Number(c.getAttribute("cy")));
          return l && bar ? { x: Number(l.getAttribute("x1")), bar: Number(bar.getAttribute("x")) + 1.5, top: Number(l.getAttribute("y1")), bottom: Number(l.getAttribute("y2")),
            dotsTop: Math.min(...dots), dotsBottom: Math.max(...dots), after: !!(l.compareDocumentPosition(document.querySelector("#dist g.run-marks")) & Node.DOCUMENT_POSITION_PRECEDING) } : null;
        });
        check(P, "a dashed mean rule through the dots, at the mean, drawn over them", rule !== null && Math.abs(rule.x - rule.bar) < 0.01 &&
          rule.top <= rule.dotsTop && rule.bottom >= rule.dotsBottom && rule.after, JSON.stringify(rule));
        await slide(page, "#runs-ctl input[type=range]", "30");
        s = await look(page, "#runs-ctl", "#dist");
        check(P, "the slider sets the dots' opacity and says it", s.opacity[0] === "0.3" && s.slider.out === "30%" && param(page, "opacity") === "30", JSON.stringify(s));
        t = await look(page, "#runs-ctl", "#traj");
        check(P, "the same slider fades the trajectories", t.opacity[0] === "0.3", JSON.stringify(t));
        // UX-280: a focused run is drawn in full whatever the opacity, with its focus ring
        await slide(page, "#runs-ctl input[type=range]", "10");
        await page.focus("#dist a.run[tabindex='0']");
        const lit = await page.$eval("#dist g.run-marks", (g) => getComputedStyle(g).opacity);
        check(P, "a focused run is drawn in full at the lowest opacity", lit === "1", lit);
        await page.focus("#runs-ctl input[type=range]");
        await slide(page, "#runs-ctl input[type=range]", "30");
        await page.click("#runs-ctl button.toggle");
        s = await look(page, "#runs-ctl", "#dist");
        check(P, "the toggle hides the dots, and they leave the tab order", s.toggle.pressed === "false" && s.display[0] === "none" && s.seen === 0 &&
          s.focusable === 0 && s.slider.disabled && s.slider.out === "30% (runs hidden)" && param(page, "runs") === "hidden", JSON.stringify(s));
        // UX-283: the caption describes what is on screen
        let cap = await page.textContent("#dist-cap");
        check(P, "with the dots hidden, the caption says so and sends the reader to the table", /dot is hidden/.test(cap) && /table lists and opens every run/.test(cap) &&
          !cap.includes("Each dot opens its run") && !cap.includes("through the runs"), cap);
        check(P, "the mean stays when the dots are hidden", await page.locator("#dist line.mean-rule").count() === 1);
        t = await look(page, "#runs-ctl", "#traj");
        const tcap = await page.textContent("#traj-cap");
        check(P, "the Runs drawn as box is off while the runs are hidden", (await box()).disabled);
        check(P, "the same toggle hides the trajectories; the median and band stay", t.display[0] === "none" && t.seen === 0 &&
          await page.locator('#traj path[data-line="median"]').count() === 1 && /(line is|dots are) hidden/.test(tcap) && !tcap.includes("Thin lines") && !tcap.includes("Small dots"), JSON.stringify({ t, tcap }));
        // a redraw (another reporter or statistic) keeps the choice
        await page.selectOption("#stat", "window");
        await settle(page, 300);
        s = await look(page, "#runs-ctl", "#dist");
        check(P, "a redraw keeps the dots hidden", s.display[0] === "none" && s.toggle.pressed === "false", JSON.stringify(s));
        await page.reload();
        await settle(page);
        s = await look(page, "#runs-ctl", "#dist");
        check(P, "a reload restores the choice from the address", s.toggle.pressed === "false" && s.display[0] === "none" && s.slider.value === 30, JSON.stringify(s));
        await page.click("#runs-ctl button.toggle");
        s = await look(page, "#runs-ctl", "#dist");
        check(P, "the toggle shows them again, at the chosen opacity", s.toggle.pressed === "true" && s.display[0] === null && s.seen === runs.length &&
          s.opacity[0] === "0.3" && param(page, "runs") === null, JSON.stringify(s));
        cap = await page.textContent("#dist-cap");
        check(P, "shown again, the caption describes the dots", cap.includes("Each dot opens its run") && cap.includes("through the runs"), cap);
        check(P, "shown again, the trajectories' caption describes the dots", (await page.textContent("#traj-cap")).startsWith("Small dots: each run's"));
        await slide(page, "#runs-ctl input[type=range]", "100");
        check(P, "the default opacity leaves the address", param(page, "opacity") === null, page.url());
      },
      // Mean against the number of runs: each completed run's value, a dot at its place in seed order (Jim, 2026-11-02).
      // The augmented batch's first setting has completed, censored and excluded runs: only the completed ones count.
      async "rm-running"(page) {
        const P = "rm-running";
        const c0 = aug.configs[0].config_id, phase = [...new Set(aug.runs.filter((r) => r.config_id === c0).map((r) => r.phase))].sort()[0];
        const done = aug.runs.filter((r) => r.config_id === c0 && r.phase === phase && r.status === "completed" && !r.excluded).sort((a, b) => a.seed - b.seed);
        const dots = () => page.$$eval("#running g.run-marks > g[data-run]", (gs) => gs.map((g) => ({ run: g.getAttribute("data-run"),
          cx: Number(g.querySelector("circle")?.getAttribute("cx")), cy: Number(g.querySelector("circle")?.getAttribute("cy")) })));
        let ds = await dots();
        check(P, "a dot for each completed run in the mean, in seed order, and none for censored or excluded runs", ds.length === done.length &&
          ds.every((d, i) => d.run === `seed ${done[i].seed}`) && ds.every((d, i) => i === 0 || d.cx > ds[i - 1].cx), JSON.stringify({ ds, want: done.map((r) => r.seed) }));
        const plotH = await page.$eval("#running svg", (svg) => Number(svg.getAttribute("height")) - 24 - 36);
        check(P, "every dot lies inside the plot (the axis holds the values)", ds.every((d) => d.cy >= -0.5 && d.cy <= plotH + 0.5), JSON.stringify(ds.map((d) => d.cy)));
        // its table gives each k's run and value
        const rows = await page.$$eval("#running-twin tbody tr", (rs) => rs.map((r) => [...r.children].map((c) => c.textContent)));
        const heads = await page.$$eval("#running-twin thead th", (hs) => hs.map((h) => h.textContent));
        check(P, "the running-mean table names the run added at each k and its value", heads.slice(4).join("|") === "run added|its value" &&
          rows.length === done.length && rows.every((r, i) => r[4] === done[i].run_id && r[5] !== "–"), JSON.stringify({ heads, rows: rows.slice(0, 3) }));
        let cap = await page.textContent("#running-cap");
        check(P, "the caption says the mean at k averages the dots at 1 to k", cap.includes("the mean at k averages the dots at 1 to k"), cap);
        // hover a value: its run, place and the mean up to it
        const at = await reachable(page, "#running g.run-marks > g[data-run]", 1);
        if (at) await page.mouse.move(at.x, at.y);
        await page.waitForTimeout(120);
        const tip = (await page.locator("#tooltip").isVisible()) ? (await page.textContent("#tooltip")).replace(/\s+/g, " ") : "";
        await page.mouse.move(0, 0);
        const r = done.find((x) => at && at.run === `seed ${x.seed}`), k = r ? done.indexOf(r) + 1 : -1;
        check(P, "hovering a value names its run, its place in seed order and the mean up to it", !!r && tip.includes(`seed ${r.seed} (${r.run_id})`) &&
          tip.includes(`run ${k} in seed order`) && tip.includes(`mean of the first ${k}: ${rows[k - 1][1]}`), JSON.stringify({ at, tip }));
        await page.click("#runs-ctl button.toggle");
        ds = await page.$$eval("#running g.run-marks", (gs) => gs.map((g) => g.getAttribute("display")));
        cap = await page.textContent("#running-cap");
        check(P, "Show each run hides them, the mean and band stay, and the caption says so", ds.length === 1 && ds[0] === "none" &&
          await page.locator('#running path[data-line="mean"]').count() === 1 && cap.includes("Each run's value is hidden") && !cap.includes("Dots:"), JSON.stringify({ ds, cap }));
      },
      // above 400 values the dots become a histogram: its bars are the run marks the control acts on
      async "rm-histogram"(page) {
        const P = "rm-histogram";
        const c0 = aug.configs[0].config_id;
        const base = aug.runs.filter((r) => r.config_id === c0 && r.phase === "main");
        const runs = Array.from({ length: Math.ceil(600 / base.length) }, (_, i) => base.map((r) => ({ ...r, run_id: `${r.run_id}-x${i}`, seed: r.seed + 1000 * i }))).flat();
        const counts = { completed: 0, censored: 0, failed: 0 };
        runs.forEach((r) => counts[r.status]++);
        const big = { ...aug, configs: [aug.configs[0]], runs, counts };
        await page.context().route((u) => u.pathname.endsWith("/__rmhist__/manifest.json"), (route) => route.fulfill({ status: 200, body: JSON.stringify(big), contentType: "application/json" }));
        await page.goto(new URL("../ensemble/index.html?manifest=../__rmhist__/manifest.json&runs=hidden&opacity=40", page.url()).href);
        await page.waitForFunction(() => /^Opened/.test(document.getElementById("status")?.textContent ?? ""), null, { timeout: 30000 });
        await page.waitForTimeout(300);
        const s = await look(page, "#runs-ctl", "#dist");
        check(P, "the histogram's bars are the run marks, hidden as the address asks", s.groups === 1 && s.marks > 0 &&
          s.marks === await page.locator("#dist rect.bin").count() && s.display[0] === "none" && s.opacity[0] === "0.4", JSON.stringify(s));
        check(P, "the mean rule stays over the histogram", await page.locator("#dist line.mean-rule").count() === 1);
        // many runs: the running mean's band is narrow, so the values reach beyond it; the axis must still hold them all
        const dom = JSON.parse((await page.getAttribute("#running svg", "data-y-domain")) ?? "null");
        const vals = (await page.$$eval("#running-twin tbody tr", (rs) => rs.map((r) => r.children[5]?.textContent))).map((t) => Number(String(t).replace("−", "-"))).filter(Number.isFinite);
        const tol = (v) => 1e-3 * Math.max(1, Math.abs(v));
        check(P, "the running-mean axis holds every value", Array.isArray(dom) && vals.length > 0 && vals.every((v) => v >= dom[0] - tol(v) && v <= dom[1] + tol(v)),
          `${JSON.stringify(dom)} vs ${Math.min(...vals)}..${Math.max(...vals)}`);
        // UX-284: one page-level toggle keeps one name; the caption names the histogram, whose count goes with its bars
        check(P, "the page-level toggle keeps its name; the caption names the hidden bars", s.toggle.text.endsWith("Show each run") &&
          /histogram bar is hidden/.test(await page.textContent("#dist-cap")), s.toggle.text);
        const orphan = await page.$$eval("#dist text", (ts) => ts.filter((t) => /as a histogram/.test(t.textContent) && !t.closest("g.run-marks")).length);
        check(P, "the histogram's run count is hidden with its bars", orphan === 0 && await page.locator("#dist g.run-marks text").count() === 1, String(orphan));
      },
      async "rm-compare"(page) {
        const P = "rm-compare";
        const want = fams.map((c) => sweep.runs.filter((r) => r.config_id === c.config_id && r.status !== "failed"));
        let s = await look(page, "#runs-ctl", "#est");
        check(P, "a Show each run toggle, pressed, and a Run opacity slider at 80%", s.toggle?.text.endsWith("Show each run") && s.toggle.pressed === "true" &&
          s.slider?.label === "Run opacity" && s.slider.value === 80 && s.slider.out === "80%", JSON.stringify(s));
        const rows = await page.$$eval("#est g.row", (rs) => rs.map((r) => {
          const g = r.querySelector("g.run-marks"), dot = [...r.children].find((c) => c.tagName === "circle");
          const cs = g ? [...g.querySelectorAll("circle")] : [];
          return { n: cs.length, hollow: cs.filter((c) => c.getAttribute("fill") === getComputedStyle(document.documentElement).getPropertyValue("--surface-1").trim()).length,
            ring: dot ? dot.getAttribute("stroke") !== cs[0]?.getAttribute("stroke") && !!r.querySelector("g.halo circle") : null,
            hidden: g?.getAttribute("aria-hidden"), first: g ? (dot ? [...r.children].indexOf(g) < [...r.children].indexOf(dot) : true) : null,
            xs: cs.map((c) => Number(c.getAttribute("cx"))) };
        }));
        const iw = await page.$eval("#est svg g .axis .domain", (d) => d.getBBox().width);
        check(P, "each family's runs are drawn on its row (failed runs have no value)", rows.length === fams.length && rows.every((r, i) => r.n === want[i].length), JSON.stringify(rows.map((r) => r.n)));
        check(P, "censored runs are hollow, completed filled", rows.every((r, i) => r.hollow === want[i].filter((x) => x.status === "censored").length), JSON.stringify(rows.map((r) => r.hollow)));
        check(P, "the runs sit behind the mean, inside the axis, and are only drawn", rows.every((r) => r.n === 0 || (r.first && r.hidden === "true" &&
          r.xs.every((x) => x >= -0.5 && x <= iw + 0.5))), JSON.stringify(rows));
        check(P, "the marks start at 80% opacity", s.opacity.length === rows.filter((r) => r.n).length && s.opacity.every((o) => o === "0.8"), JSON.stringify(s.opacity));
        // the trajectories: each family's runs as thin lines, lighter than its median and under it
        const sampled = fams.map((c) => sweep.runs.filter((r) => r.config_id === c.config_id).length);
        const runsNow = await runsIn(page, "#traj");
        const meds = await page.$$eval("#traj path[data-line]", (ps) => ps.filter((p) => !p.closest("g.run-marks")).map((p) => window.d3.color(p.getAttribute("stroke")).formatHex()));
        const under = await page.evaluate(() => { const g = document.querySelector("#traj g.run-marks");
          return !!g && [...document.querySelectorAll("#traj path[data-line]")].filter((p) => !p.closest("g.run-marks")).every((m) => g.compareDocumentPosition(m) & Node.DOCUMENT_POSITION_FOLLOWING); });
        const op = (await page.$$eval("#traj g.run-marks", (gs) => gs.map((g) => g.getAttribute("opacity"))))[0] ?? null;
        check(P, "the trajectories draw each family's runs as points, under the medians and lighter", runsNow.length === sampled.reduce((a, b) => a + b, 0) &&
          runsNow.every((r) => r.style === "points" && r.dots > 0) && meds.length === fams.length && under && op === "0.8" &&
          runsNow.every((r) => !meds.includes(r.colour)) && fams.every((c, i) => runsNow.filter((r) => r.name.includes(": seed ")).length >= sampled[i]), JSON.stringify({ runsNow, meds, under, op }));
        const ht = await hoverRun(page, "#traj");
        const fr = ht.run && sweep.runs.find((r) => ht.run.endsWith(`: seed ${r.seed}`) && ht.tip?.includes(`(${r.run_id}), ${r.status}`));
        check(P, "hovering a run in the trajectories names its family, seed and run", !!fr && ht.tip.startsWith(ht.run.split(": seed")[0]) && ht.hot, JSON.stringify(ht));
        const ep = await reachable(page, "#est g.row g.run-marks circle");
        if (ep) await page.mouse.move(ep.x, ep.y);
        await page.waitForTimeout(120);
        const et = (await page.locator("#tooltip").isVisible()) ? (await page.textContent("#tooltip")).replace(/\s+/g, " ") : "";
        await page.mouse.move(0, 0);
        check(P, "hovering a run's dot behind a mean names its run and value", /seed \d+ \(r\d+\), (completed|censored)/.test(et), et);
        await page.selectOption("#runs-ctl select", "lines");
        await settle(page, 300);
        const asLines = await runsIn(page, "#traj");
        check(P, "the box redraws the trajectories' runs as lines", asLines.length === runsNow.length && asLines.every((r) => r.style === "lines") &&
          asLines.every((r) => !meds.includes(r.colour)) && param(page, "runsas") === "lines", JSON.stringify(asLines));
        // UX-282: with runs behind it, each mean has a halo and a dark ring, so it never reads as one more run
        check(P, "each mean is ringed apart from its runs", rows.filter((r) => r.ring !== null).length > 0 && rows.every((r) => r.ring !== false), JSON.stringify(rows.map((r) => r.ring)));
        await slide(page, "#runs-ctl input[type=range]", "60");
        s = await look(page, "#runs-ctl", "#est");
        check(P, "the slider sets every family's opacity", s.opacity.every((o) => o === "0.6") && param(page, "opacity") === "60", JSON.stringify(s));
        const means = await page.locator("#est g.row > circle").count();
        await page.click("#runs-ctl button.toggle");
        s = await look(page, "#runs-ctl", "#est");
        check(P, "the toggle hides every family's runs; the means stay", s.display.every((d) => d === "none") && s.seen === 0 && param(page, "runs") === "hidden" &&
          means > 0 && await page.locator("#est g.row > circle").count() === means, JSON.stringify(s));
        check(P, "the same toggle hides the trajectories' runs", await page.$eval("#traj g.run-marks", (g) => g.getAttribute("display")) === "none" &&
          /(line is|dots are) hidden/.test(await page.textContent("#traj-cap")));
        const ecap = await page.textContent("#est-cap");
        check(P, "with the runs hidden, the caption says so", ecap.includes("Each run's value is hidden") && !ecap.includes("Behind them"), ecap);
        await page.selectOption("#stat", "window");
        await settle(page, 300);
        s = await look(page, "#runs-ctl", "#est");
        check(P, "a redraw keeps them hidden", s.groups > 0 && s.display.every((d) => d === "none"), JSON.stringify(s));
      },
      // more than three families: one chart each, each with its runs as run marks
      async "rm-compare-many"(page) {
        const P = "rm-compare-many";
        const charts = await page.$$eval("#traj figure", (fs) => fs.map((f) => ({ runs: f.querySelectorAll("g.run-marks > g[data-run], g.run-marks > path").length, opacity: f.querySelector("g.run-marks")?.getAttribute("opacity") ?? null })));
        const want = sweep.configs.map((c) => sweep.runs.filter((r) => r.config_id === c.config_id && r.status !== "failed").length);
        check(P, "each family's chart draws its runs (a family with no samples draws none)", charts.length === sweep.configs.length &&
          charts.filter((c) => c.runs > 0).length >= want.filter((n) => n > 0).length && charts.every((c) => c.runs === 0 || c.opacity === "0.8"), JSON.stringify(charts));
        await page.click("#runs-ctl button.toggle");
        const shown = await page.$$eval("#traj figure g.run-marks", (gs) => gs.filter((g) => g.getAttribute("display") !== "none").length);
        check(P, "the toggle hides the runs in every family's chart", shown === 0, String(shown));
      },
    },
  };
}
