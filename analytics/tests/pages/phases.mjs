// Lane L-D (metaplan P5): runs of different phases are never compared or pooled, and runs excluded by a rule are left
// out of means with a stated count. Uses the SYNTHETIC augmented batch (fixtures/augmented-synthetic): two settings,
// each with runs in phases "pilot" and "main", two completed runs excluded by a rule.
const AUG = "../fixtures/augmented-synthetic/manifest.json";

export function register({ check, tooltipWorks, ROOT, fs, path }) {
  const fx = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/augmented-synthetic/manifest.json"), "utf8"));
  const manifestText = fs.readFileSync(path.join(ROOT, "fixtures/augmented-synthetic/manifest.json"), "utf8");
  const phases = [...new Set(fx.runs.map((r) => r.phase))].sort();
  const inPhase = (cid, p) => fx.runs.filter((r) => r.config_id === cid && r.phase === p);
  const fam = fx.configs.map((c) => `f=${encodeURIComponent(`${AUG}|${c.config_id}`)}`).join("&");

  async function familiesMatch(page, p) {
    const rows = await page.$$eval("#est-twin tbody tr", (rs) => rs.map((r) => [...r.children].map((c) => c.textContent)));
    const want = fx.configs.map((c) => { const rs = inPhase(c.config_id, p);
      return [rs.filter((r) => r.status === "completed" && !r.excluded).length, rs.filter((r) => r.excluded).length]; });
    const got = rows.map((r) => [Number(r[7]), Number(r[13])]);
    check("families-phases", `phase ${p}: means use that phase's completed, non-excluded runs only`, JSON.stringify(got) === JSON.stringify(want),
      `${JSON.stringify(got)} vs ${JSON.stringify(want)}`);
    check("families-phases", `phase ${p}: every exported mean names its phase`, rows.every((r) => r[14] === p));
  }

  return {
    pages: {
      "families-phases": { url: `families/index.html?${fam}` },
      "ensemble-phases": { url: `ensemble/index.html?manifest=${AUG}` },
      "results-phases": { url: "results/index.html", results: true },
      "ensemble-histogram": { url: `ensemble/index.html?manifest=${AUG}` },
    },
    tests: {
      async "families-phases"(page) {
        check("families-phases", "the phase choice is shown", await page.isVisible("#phase"));
        check("families-phases", "says the phases are never compared", (await page.textContent("#notices")).includes("never compared"));
        for (const p of phases) {
          await page.selectOption("#phase", p);
          await page.waitForTimeout(150);
          await familiesMatch(page, p);
        }
        check("families-phases", "the caption states the excluded runs left out", (await page.textContent("#est-cap")).includes("excluded by a rule"));
        const list = await page.textContent("#family-list");
        check("families-phases", "the families table names the excluded runs' rules", fx.runs.filter((r) => r.excluded && r.phase === phases[phases.length - 1])
          .every((r) => list.includes(`excluded by rule: ${r.excluded.rule}`)));
        await tooltipWorks("families-phases", page, "#est g.row > circle");
      },
      async "ensemble-phases"(page) {
        check("ensemble-phases", "the phase choice is shown", await page.isVisible("#phase"));
        check("ensemble-phases", "says the phases are never pooled", (await page.textContent("#notices")).includes("never pooled"));
        for (const c of fx.configs) {
          await page.selectOption("#config", c.config_id);
          for (const p of phases) {
            await page.selectOption("#phase", p);
            const rows = await page.$$eval("#dist-twin tbody tr", (rs) => rs.map((r) => [...r.children].map((x) => x.textContent)));
            const want = inPhase(c.config_id, p).filter((r) => r.status !== "failed");
            check("ensemble-phases", `config ${c.config_index} phase ${p}: one row per run of that phase that did not fail`,
              rows.length === want.length && rows.every((r) => r[5] === p), `${rows.length} vs ${want.length}`);
            const ex = want.filter((r) => r.excluded).length;
            const cap = await page.textContent("#dist-cap");
            const n = want.filter((r) => r.status === "completed" && !r.excluded).length;
            check("ensemble-phases", `config ${c.config_index} phase ${p}: the mean leaves out excluded runs and says so`,
              cap.includes(`mean of the ${n} completed run`) && (ex === 0 || cap.includes("excluded by a rule left out")), cap);
          }
        }
        await tooltipWorks("ensemble-phases", page, "#dist a.run");
      },
      async "results-phases"(page) {
        // The results server's registry holds only the shared example folders, so this test answers the page's three
        // API reads itself, with the synthetic batch's manifest as it is on disk.
        await page.route((u) => u.pathname.endsWith("/api/roots"), (r) => r.fulfill({ contentType: "application/json",
          body: JSON.stringify({ roots: [{ id: "aug", label: "augmented", path: "/synthetic", available: true }], selected: "aug" }) }));
        await page.route((u) => u.pathname.endsWith("/api/experiments") && u.searchParams.get("root") === "aug", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify({ root: "aug", experiments: [
          { rel: ".", name: "Synthetic augmented", recorded: true, finished: true, status: "finished", model: fx.model, counts: fx.counts,
            configs: fx.configs.length, seeds: fx.design.seeds.length, runs: fx.runs.length, design_kind: fx.design.kind, phase: null, tags: [] }] }) }));
        await page.route((u) => u.pathname.endsWith("/api/file/aug/manifest.json"), (r) => r.fulfill({ contentType: "application/json", body: manifestText }));
        await page.reload();
        await page.waitForTimeout(500);
        await page.getByRole("link", { name: "Synthetic augmented" }).click();
        await page.waitForTimeout(500);
        const meta = await page.textContent("#detail-meta");
        check("results-phases", "the experiment detail shows the phases, tiers and cohorts", meta.includes("Phase") && phases.every((p) => meta.includes(p)) &&
          meta.includes("Tier") && meta.includes("Cohort"), meta);
        check("results-phases", "a mixed-phase experiment says the pages keep phases apart", (await page.textContent("#detail-notices")).includes("more than one phase"));
        const heads = await page.$$eval("#families thead th", (h) => h.map((x) => x.textContent));
        const cells = await page.$$eval("#families tbody tr", (rs) => rs.map((r) => r.children[3].textContent));
        const want = fx.configs.map((c) => phases.slice().sort((a, b) => fx.runs.findIndex((r) => r.config_id === c.config_id && r.phase === a) -
          fx.runs.findIndex((r) => r.config_id === c.config_id && r.phase === b)).map((p) => `${p} (${inPhase(c.config_id, p).length})`).join(", "));
        check("results-phases", "the families table shows each setting's phases", heads[3] === "phase" && JSON.stringify(cells) === JSON.stringify(want),
          `${JSON.stringify(cells)} vs ${JSON.stringify(want)}`);
      },
      // A5: above 400 values the one-family page draws a histogram; its bars must keep censored and excluded runs apart
      // from completed ones. The augmented batch's first setting, phase main (completed, censored and excluded runs),
      // repeated to 600 runs and served from a test route; nothing is written to the fixtures.
      async "ensemble-histogram"(page) {
        const P = "ensemble-histogram";
        const c0 = fx.configs[0].config_id;
        const base = fx.runs.filter((r) => r.config_id === c0 && r.phase === "main");
        const runs = Array.from({ length: Math.ceil(600 / base.length) }, (_, i) => base.map((r) => ({ ...r, run_id: `${r.run_id}-x${i}`, seed: r.seed + 1000 * i }))).flat();
        const counts = { completed: 0, censored: 0, failed: 0 };
        runs.forEach((r) => counts[r.status]++);
        const big = { ...fx, configs: [fx.configs[0]], runs, counts };
        // matched on the path only: the page's own URL names this path in its query
        await page.context().route((u) => u.pathname.endsWith("/__hist__/manifest.json"), (route) => route.fulfill({ status: 200, body: JSON.stringify(big), contentType: "application/json" }));
        await page.goto(new URL("../ensemble/index.html?manifest=../__hist__/manifest.json", page.url()).href);
        await page.waitForFunction(() => /^Opened/.test(document.getElementById("status")?.textContent ?? "") ||
          document.getElementById("status")?.dataset.kind === "error", null, { timeout: 30000 });
        const st = await page.textContent("#status");
        check(P, "the 600-run batch opens", /^Opened/.test(st), st);
        await page.waitForTimeout(300);
        const valued = runs.filter((r) => r.status !== "failed" && Number.isFinite(r.outputs[Object.keys(r.outputs)[0]]));
        const parts = await page.$$eval("#dist rect.bin", (rs) => rs.map((r) => [r.dataset.part, Number(r.getAttribute("aria-label").split(" ")[0]), r.getAttribute("stroke")]));
        const sum = (part) => parts.filter((x) => x[0] === part).reduce((a, x) => a + x[1], 0);
        const want = [valued.filter((r) => r.status === "completed" && !r.excluded).length, valued.filter((r) => r.status === "censored" || r.excluded).length];
        check(P, "the histogram stacks completed runs apart from censored and excluded ones", JSON.stringify([sum("completed"), sum("censored or excluded")]) === JSON.stringify(want) &&
          want[1] > 0 && parts.every((x) => (x[0] === "completed") === (x[2] === null)), `${JSON.stringify([sum("completed"), sum("censored or excluded")])} vs ${JSON.stringify(want)}`);
        check(P, "the caption says how the histogram tells them apart", (await page.textContent("#dist-cap")).includes("filled for completed runs, then outlined for censored runs and runs excluded by a rule"));
        await tooltipWorks(P, page, "#dist rect.bin");
      },
    },
  };
}
