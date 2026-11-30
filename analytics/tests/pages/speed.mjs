// e2e checks for Within-period speed (speed/; Jim, 2026-11-28; tmp/by-week/2026-W48/speed-explorer.plan.md). The
// expected numbers are computed HERE from the fixture's runs.jsonl.gz (the synthetic results-exp1 import), not with
// lib/speed.js, and compared with what the page's tables show (4 significant digits, as lib/ui.js fmt). The paths tie
// to the records: a path's end point is its period's recorded efficiency. mutations.d/speed.mjs proves each check.
// (The page's empty state, no families chosen, isn't a page here: the harness requires every data page to name its data.)
import zlib from "node:zlib";

export function register({ check, ROOT, path, fs }) {
  const EXP = "fixtures/results-exp1/experiments";
  const CTRL = `${EXP}/20261030-000000-synthetic-exp1-controls-v99`;
  const T51 = `${EXP}/20261030-000000-synthetic-exp1-t51-synthetic-model-confirmatory`;
  const runsOf = (dir) => zlib.gunzipSync(fs.readFileSync(path.join(ROOT, dir, "runs.jsonl.gz"))).toString("utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
  const man = (dir) => JSON.parse(fs.readFileSync(path.join(ROOT, dir, "manifest.json"), "utf8"));
  const ctrlCfgs = man(CTRL).configs, t51Cfgs = man(T51).configs;
  const link = (dir, cfgs) => `speed/index.html?${cfgs.map((c) => `f=${encodeURIComponent(`../${dir}/manifest.json|${c.config_id}`)}`).join("&")}`;
  const famLink = (dir, cfgs) => `families/index.html?${cfgs.map((c) => `f=${encodeURIComponent(`../${dir}/manifest.json|${c.config_id}`)}`).join("&")}`;
  const ctrlRuns = runsOf(CTRL), t51Runs = runsOf(T51);
  const used = (runs, cid) => runs.filter((r) => r.config_id === cid && !r.excluded && r.turn_paths);
  const mean = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length;
  const q7 = (xs, p) => { const v = [...xs].sort((a, b) => a - b); const h = (v.length - 1) * p, lo = Math.floor(h), hi = Math.ceil(h); return v[lo] + (h - lo) * (v[hi] - v[lo]); };
  const four = (v) => Number(Number(v).toPrecision(4));
  const near = (cell, v) => cell !== "" && Number(cell) === four(v);
  const settle = async (page, ms = 400) => { await page.waitForLoadState("networkidle"); await page.waitForTimeout(ms); };
  const rows = (page, id) => page.$$eval(`#${id} tbody tr`, (rs) => rs.map((r) => [...r.children].map((c) => c.textContent)));
  const heads = (page, id) => page.$$eval(`#${id} thead th`, (hs) => hs.map((h) => h.textContent));
  const param = (page, k) => new URL(page.url()).searchParams.get(k);
  const sel = (which) => (n) => (which === "first" ? [0] : which === "later" ? Array.from({ length: n - 1 }, (_, i) => i + 1) : Array.from({ length: n }, (_, i) => i));
  // independent: a run's mean level-path end point over the chosen periods (= its mean recorded efficiency there)
  const endMean = (runs, which) => mean(runs.map((r) => { const tp = r.turn_paths; return mean(sel(which)(tp.gains.length).map((j) => tp.gains[j][tp.turns - 1] / tp.max_gains)); }));
  const effMean = (runs, which) => mean(runs.map((r) => mean(sel(which)(r.periods.rows.length).map((j) => r.periods.rows[j][0]))));
  const firstAt = (path, q) => { for (let i = 0; i < path.length; i++) if (path[i] >= q) return i + 1; return null; };
  const tauMedian = (runs, q) => q7(runs.flatMap((r) => r.turn_paths.gains.map((g) => (g[g.length - 1] > 0 ? firstAt(g.map((x) => x / g[g.length - 1]), q) : null))).filter((v) => v !== null), 0.5);
  const never = (runs, q) => { const v = runs.flatMap((r) => r.turn_paths.gains.map((g) => firstAt(g.map((x) => x / r.turn_paths.max_gains), q))); return v.filter((x) => x === null).length / v.length; };
  const aOf = (r, which) => mean(sel(which)(r.turn_paths.gains.length).map((j) => mean(r.turn_paths.gains[j].map((x) => x / r.turn_paths.max_gains))));
  const famRow = (rs, label, extra = () => true) => rs.find((r) => r[0] === label && extra(r));
  return {
    pages: {
      "speed-controls": { url: link(CTRL, ctrlCfgs) },
      "speed-t51": { url: link(T51, t51Cfgs) },
      "speed-families-link": { url: famLink(CTRL, ctrlCfgs.slice(0, 2)) },
    },
    tests: {
      async "speed-controls"(page) {
        const P = "speed-controls";
        await settle(page);
        const status = await page.textContent("#status");
        check(P, "the families open and their data files are verified", status.includes("Opened 4 families") && status.includes("verified against their recorded hashes"), status);
        const fams = await page.$$eval("#family-list li", (ls) => ls.map((l) => l.textContent));
        const noPath = ctrlCfgs.find((c) => !used(ctrlRuns, c.config_id).length);
        check(P, "each family's runs and the runs with turn paths are counted", fams.length === 4 &&
          ctrlCfgs.every((c, i) => fams[i].endsWith(`${used(ctrlRuns, c.config_id).length} with turn paths`)), JSON.stringify(fams));
        const notes = await page.textContent("#notices");
        check(P, "a family whose runs carry no turn paths is named, not drawn", !!noPath && notes.includes("No run carries turn paths in"), notes);
        // the level path's last turn: each family's mean, which must equal the mean of its runs' recorded efficiency
        const T = 60;
        let pr = await rows(page, "path-twin");
        const lastOf = (rs, cid) => rs.find((r) => r[3] === cid && Number(r[5]) === T);
        const drawn = ctrlCfgs.filter((c) => used(ctrlRuns, c.config_id).length);
        check(P, "the path at the last turn is each family's mean recorded efficiency", drawn.length === 3 && drawn.every((c) => {
          const r = lastOf(pr, c.config_id), u = used(ctrlRuns, c.config_id);
          return r && near(r[8], effMean(u, "all")) && near(r[8], endMean(u, "all")) && Number(r[6]) === u.length;
        }), JSON.stringify(drawn.map((c) => lastOf(pr, c.config_id))));
        check(P, "the family with no turn paths has no rows", !pr.some((r) => r[3] === noPath.config_id), "");
        // Periods: period 1 only
        await page.selectOption("#periods", "first");
        await settle(page);
        pr = await rows(page, "path-twin");
        check(P, "period 1 only: the path ends at the mean period 1 efficiency", drawn.every((c) => near(lastOf(pr, c.config_id)[8], effMean(used(ctrlRuns, c.config_id), "first"))),
          JSON.stringify(drawn.map((c) => lastOf(pr, c.config_id))));
        check(P, "the address keeps the periods", param(page, "periods") === "first", page.url());
        // Path: shape: it ends at 1 wherever a family has periods with positive gains
        await page.selectOption("#path", "shape");
        await settle(page);
        pr = await rows(page, "path-twin");
        check(P, "the shape path ends at 1", drawn.every((c) => Number(lastOf(pr, c.config_id)[8]) === 1), JSON.stringify(drawn.map((c) => lastOf(pr, c.config_id))));
        await page.selectOption("#path", "level");
        await page.selectOption("#periods", "all");
        await settle(page);
        // turns to 90% of final gains: the median the table gives
        const tr = await rows(page, "tau-twin");
        check(P, "turns to 90% of the final gains: the median over periods", drawn.every((c) => {
          const r = tr.find((x) => x[3] === c.config_id && x[5] === "90%");
          return r && near(r[7], tauMedian(used(ctrlRuns, c.config_id), 0.9));
        }), JSON.stringify(tr.filter((x) => x[5] === "90%")));
        // the share of periods that never reach 90% of the maximum gains
        const rr = await rows(page, "reach-twin");
        check(P, "the share of periods that never reach 90% of the maximum gains", drawn.every((c) => {
          const r = rr.find((x) => x[3] === c.config_id);
          return r && near(r[8], never(used(ctrlRuns, c.config_id), 0.9));
        }), JSON.stringify(rr.slice(0, 3)));
        // time-weighted efficiency: the mean over runs of each run's mean A
        const ar = await rows(page, "ad-twin");
        check(P, "time-weighted efficiency: each family's mean over its runs", drawn.every((c) => {
          const r = ar.find((x) => x[3] === c.config_id), u = used(ctrlRuns, c.config_id);
          return r && Number(r[5]) === u.length && near(r[6], mean(u.map((x) => aOf(x, "all"))));
        }), JSON.stringify(ar));
        // period 1 against the later periods: the mean of each run's (later minus period 1)
        const cr = await rows(page, "change-twin");
        check(P, "the change from period 1: the mean of each run's difference", drawn.every((c) => {
          const r = cr.find((x) => x[3] === c.config_id), u = used(ctrlRuns, c.config_id);
          return r && near(r[8], mean(u.map((x) => aOf(x, "later") - aOf(x, "first"))));
        }), JSON.stringify(cr));
        // The two shares: each sets its own panel only; the address keeps each, and a reload restores both
        await page.selectOption("#qm", "0.5");
        await settle(page);
        const cap = await page.textContent("#reach-cap");
        check(P, "the share of maximum gains changes the reach chart's caption", cap.includes("50% of the maximum"), cap);
        check(P, "the share of maximum gains leaves the turns-to panel alone", (await page.textContent("#tau-h")).includes("90%"), await page.textContent("#tau-h"));
        await page.selectOption("#qf", "0.8");
        await settle(page);
        const th = await page.textContent("#tau-h");
        check(P, "the share of final gains sets the turns-to panel", th.includes("80% of the period's own final gains"), th);
        check(P, "the share of final gains sets the change table's turn columns", (await heads(page, "change-twin")).includes("period 1: median turn to 80%"), "");
        check(P, "the share of final gains leaves the reach panel alone", (await page.textContent("#reach-h")).includes("50%"), await page.textContent("#reach-h"));
        check(P, "the address keeps both shares", param(page, "qm") === "0.5" && param(page, "qf") === "0.8", page.url());
        await page.reload();
        await settle(page);
        check(P, "a reload keeps both shares", (await page.$eval("#qm", (e) => e.value)) === "0.5" && (await page.$eval("#qf", (e) => e.value)) === "0.8", "");
        await page.selectOption("#qm", "0.9");
        await page.selectOption("#qf", "0.9");
        await settle(page);
        check(P, "the default shares leave the address", param(page, "qm") === null && param(page, "qf") === null, page.url());
        const about = await page.textContent("#about-h + p");
        check(P, "the page says what the measures are and that they are descriptive", about.includes("delay loss") && /descriptive and exploratory/i.test(await page.textContent("main")), about.slice(0, 80));
      },
      async "speed-t51"(page) {
        const P = "speed-t51";
        await settle(page);
        const ar = await rows(page, "ad-twin");
        check(P, "the excluded run is left out: each family counts its runs with paths, not excluded", t51Cfgs.every((c) => {
          const r = ar.find((x) => x[3] === c.config_id);
          return r && Number(r[5]) === used(t51Runs, c.config_id).length;
        }) && t51Runs.some((r) => r.excluded), JSON.stringify(ar));
        const pr = await rows(page, "path-twin");
        check(P, "the path ends at each family's mean recorded efficiency (eff_first and eff_later)", t51Cfgs.every((c) => {
          const u = used(t51Runs, c.config_id);
          const r = pr.find((x) => x[3] === c.config_id && Number(x[5]) === 20);
          return r && near(r[8], mean(u.map((x) => (x.outputs.eff_first + 4 * x.outputs.eff_later) / 5)));
        }), JSON.stringify(pr.filter((x) => Number(x[5]) === 20)));
        const h = await heads(page, "change-twin");
        check(P, "the change table names period 1 and the later periods", h.includes("period 1: time-weighted efficiency") && h.includes("later: time-weighted efficiency"), JSON.stringify(h));
      },
      async "speed-families-link"(page) {
        const P = "speed-families-link";
        await settle(page);
        const a = page.locator('#next a[data-step="speed"]');
        const href = await a.count() ? await a.getAttribute("href") : "";
        check(P, "Compare families offers Within-period speed for families with turn paths", href.startsWith("../speed/index.html?") &&
          ctrlCfgs.slice(0, 2).every((c) => decodeURIComponent(href).includes(`|${c.config_id}`)), href);
      },
    },
  };
}
