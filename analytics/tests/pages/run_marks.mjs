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
  const slide = (page, sel, v) => page.$eval(sel, (e, val) => { e.value = val; e.dispatchEvent(new Event("input", { bubbles: true })); }, v);

  return {
    pages: {
      "rm-one-family": { url: `ensemble/index.html?manifest=${MAN}` },
      "rm-histogram": { url: `ensemble/index.html?manifest=${AUG}` },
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
        const trajOrder = await page.evaluate(() => { const g = document.querySelector("#traj g.run-marks"), med = document.querySelector('#traj path[data-line="median"]');
          return { medInside: !!med?.closest("g.run-marks"), before: g && med ? !!(g.compareDocumentPosition(med) & Node.DOCUMENT_POSITION_FOLLOWING) : false }; });
        check(P, "each run's trajectory is a run mark, under the median", t.groups === 1 && t.marks === sampled && !trajOrder.medInside && trajOrder.before, JSON.stringify({ t, trajOrder }));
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
        check(P, "the same toggle hides the trajectories; the median and band stay", t.display[0] === "none" && t.seen === 0 &&
          await page.locator('#traj path[data-line="median"]').count() === 1 && /line is hidden/.test(tcap) && !tcap.includes("Thin lines"), JSON.stringify({ t, tcap }));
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
        check(P, "shown again, the trajectories' caption describes the lines", (await page.textContent("#traj-cap")).startsWith("Thin lines: each run's"));
        await slide(page, "#runs-ctl input[type=range]", "100");
        check(P, "the default opacity leaves the address", param(page, "opacity") === null, page.url());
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
        const traj = await page.evaluate(() => {
          const g = document.querySelector("#traj g.run-marks"), meds = [...document.querySelectorAll("#traj path[data-line]")].filter((p) => !p.closest("g.run-marks"));
          const runs = g ? [...g.querySelectorAll("path")] : [];
          return { runs: runs.length, names: runs.map((p) => p.getAttribute("data-line")), meds: meds.length,
            under: g && meds.length ? meds.every((m) => g.compareDocumentPosition(m) & Node.DOCUMENT_POSITION_FOLLOWING) : false,
            lighter: meds.every((m) => !runs.some((r) => window.d3.color(r.getAttribute("stroke")).formatHex() === window.d3.color(m.getAttribute("stroke")).formatHex())), opacity: g?.getAttribute("opacity") };
        });
        check(P, "the trajectories draw each family's runs as run marks, under the medians and lighter", traj.runs === sampled.reduce((a, b) => a + b, 0) &&
          traj.meds === fams.length && traj.under && traj.lighter && traj.opacity === "0.8" &&
          fams.every((c, i) => traj.names.filter((n) => n.includes(": seed ")).length >= sampled[i]), JSON.stringify(traj));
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
          /line is hidden/.test(await page.textContent("#traj-cap")));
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
        const charts = await page.$$eval("#traj figure", (fs) => fs.map((f) => ({ runs: f.querySelectorAll("g.run-marks path").length, opacity: f.querySelector("g.run-marks")?.getAttribute("opacity") ?? null })));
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
