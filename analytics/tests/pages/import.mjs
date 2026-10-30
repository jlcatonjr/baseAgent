// Pages on IMPORTED experiments (metaplan P1, lane L-A): the synthetic Experiment 1 shapes imported by
// baseagent.analytics.adapters.exp1 into fixtures/results-exp1/ (analytics/fixtures_gen/exp1_import.py). The pages open
// them through ?manifest= unchanged: load.js reads the runs table eagerly and builds per-run tables from inline periods.
//
//   import-ensemble    the control record in the ensemble page (4 cells x 25 runs; trajectories over periods)
//   import-run         one control run with its copied events file, in the run page
//   import-accounting  the control record in run accounting
//   import-llm         a T51 tier (augmented runs with `llm`) in run accounting
//   import-perf        a 44,000-run synthetic control record, built on the fly in a temporary folder (never in the
//                      tree) and served through a route on the page's own origin: the loader (runs table and period
//                      tables) and the run, accounting and one-family pages must each open it in under 5 s (each the
//                      faster of two attempts, so load from the rest of the suite does not fail it).
import os from "node:os";
import zlib from "node:zlib";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const PERF_RUNS_PER_CELL = 11000;   // x 4 cells = 44,000 runs
const PERF_LIMIT_MS = 5000;
const PERF_SCRIPT = `
import json, pathlib, sys
from analytics.fixtures_gen import exp1_shapes
from baseagent.analytics.adapters import exp1
t = pathlib.Path(sys.argv[1])
src = exp1_shapes.write_controls(t / "src", runs_per_cell=int(sys.argv[2]))
v, summary, runs, regs, evs = exp1._controls_sources(src, False)
(t / "root").mkdir()
# the ungated second half of import_controls: this temporary synthetic record is not in fixtures/exp1-shapes/
print(json.dumps(exp1._build_controls(v, summary, runs, regs, evs, t / "root", None)))
`;

export async function register({ check, ROOT, fs, path }) {
  const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
  const base = path.join(ROOT, "fixtures/results-exp1/experiments");
  if (!fs.existsSync(base)) return { pages: {}, tests: {} };
  const exps = fs.readdirSync(base).sort();
  const ctrl = exps.find((e) => e.includes("controls"));
  const llm = exps.find((e) => e.includes("t51") && e.endsWith("confirmatory"));
  const man = (e) => `../fixtures/results-exp1/experiments/${e}/manifest.json`;
  const runsOf = (e) => zlib.gunzipSync(fs.readFileSync(path.join(base, e, "runs.jsonl.gz"))).toString("utf8")
    .split("\n").filter(Boolean).map((l) => JSON.parse(l));
  const cruns = runsOf(ctrl);
  const lruns = runsOf(llm);
  const withEvents = cruns.find((r) => r.files.events);
  const finite = (v) => typeof v === "number" && Number.isFinite(v);

  const pages = {
    "import-ensemble": { url: `ensemble/index.html?manifest=${man(ctrl)}` },
    "import-run": { url: `run/index.html?manifest=${man(ctrl)}&run=${withEvents.run_id}` },
    "import-accounting": { url: `accounting/index.html?manifest=${man(ctrl)}` },
    "import-llm": { url: `accounting/index.html?manifest=${man(llm)}` },
    "import-perf": { url: `run/index.html?manifest=${man(ctrl)}&run=${withEvents.run_id}` },
  };

  const tests = {
    async "import-ensemble"(page) {
      const P = "import-ensemble";
      const m = JSON.parse(fs.readFileSync(path.join(base, ctrl, "manifest.json"), "utf8"));
      check(P, "the manifest keeps its runs in the runs table", m.runs.length === 0 && m.runs_table.rows === cruns.length);
      check(P, "status counts the runs read from the runs table", (await page.textContent("#status")).includes(`${cruns.length} runs`));
      check(P, "one option per cell", (await page.locator("#config option").count()) === m.configs.length);
      check(P, "one table per run, built from inline periods", (await page.textContent("#status")).includes(`${cruns.length} runs' periods read from the hash-checked runs table`));
      const cfg = m.configs[0].config_id;
      const first = cruns.filter((r) => r.config_id === cfg);
      const ci = first[0].periods.columns.indexOf("eff");
      const want = first.map((r) => r.periods.rows[r.periods.rows.length - 1][ci]);
      await page.selectOption("#reporter", "eff");
      await page.selectOption("#stat", "final");
      const shown = await page.$$eval("#dist-twin tbody tr", (rs) => rs.map((r) => Number(r.children[3].textContent)));
      check(P, "final values are each run's last period (eff)", shown.length === want.length &&
        shown.every((v, i) => Math.abs(v - want[i]) < 1e-3), `${shown.slice(0, 3)} vs ${want.slice(0, 3)}`);
      check(P, "trajectories are drawn over the periods", (await page.locator("#traj path").count()) > 0);
    },
    async "import-run"(page) {
      const P = "import-run";
      const r = withEvents;
      check(P, "shows the run as completed", (await page.textContent("#record")).includes("completed"));
      const cols = r.periods.columns.filter((c, i) => r.periods.rows.some((row) => finite(row[i])));
      const figs = await page.locator("#series figure").count();
      check(P, "one chart per period field with numbers", figs === cols.length, `${figs} vs ${cols.length}`);
      const out = await page.textContent("#outputs");
      check(P, "lists the copied events file", out.includes(r.files.events.path));
    },
    async "import-accounting"(page) {
      const P = "import-accounting";
      const kv = await page.textContent("#summary");
      check(P, "counts match the imported runs", kv.includes(`Runs${cruns.length}`) &&
        kv.includes(`Completed${cruns.filter((r) => r.status === "completed").length}`), kv);
      check(P, "the controls hold no LLM capability", (await page.textContent("#augmented")).includes("no LLM calls"));
    },
    async "import-llm"(page) {
      const P = "import-llm";
      check(P, "every T51 run carries its call record", lruns.length > 0 && lruns.every((r) => r.llm && r.augmented && r.phase && r.tier));
      check(P, "one tier per experiment", new Set(lruns.map((r) => `${r.phase}/${r.tier}`)).size === 1);
      check(P, "counts match the imported runs", (await page.textContent("#summary")).includes(`Runs${lruns.length}`));
      check(P, "the page treats the runs as LLM-augmented", !(await page.textContent("#augmented")).includes("no LLM calls"));
    },
    async "import-perf"(page) {
      const P = "import-perf";
      const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "exp1-perf-"));
      try {
        const py = process.env.PYTHON || "python3";
        const g = spawnSync(py, ["-c", PERF_SCRIPT, tmp, String(PERF_RUNS_PER_CELL)], { cwd: REPO, encoding: "utf8", timeout: 600000, maxBuffer: 1 << 24 });
        if (g.status !== 0) return check(P, "the 44,000-run record was built", false, g.stderr.slice(-400));
        const made = JSON.parse(g.stdout.trim().split("\n").pop());
        check(P, "the 44,000-run record was built and imported", made.runs === 4 * PERF_RUNS_PER_CELL, String(made.runs));
        const served = path.join(tmp, "root");
        const ctx = page.context();   // fresh tabs in this context, so the shared checks still run on `page`
        await ctx.route("**/__perf__/**", (route) => {
          const rel = decodeURIComponent(new URL(route.request().url()).pathname.split("/__perf__/")[1] ?? "");
          const p = path.resolve(served, rel);
          if (!p.startsWith(served + path.sep) || !fs.existsSync(p)) return route.fulfill({ status: 404, body: "" });
          return route.fulfill({ status: 200, body: fs.readFileSync(p), contentType: p.endsWith(".json") ? "application/json" : "application/octet-stream" });
        });
        const origin = new URL(page.url()).origin;
        const url = `../__perf__/${made.experiment}/manifest.json`;
        // the loader alone (metaplan C2): fetch, sha256, gunzip, parse and project the runs table, and build every
        // run's table from its inline periods
        const lt = await ctx.newPage();
        await lt.goto(`${origin}/index.html`);
        const [lms, n] = await lt.evaluate(async (u) => {
          const L = await import("/lib/load.js");
          const t = performance.now();
          const m = await L.openManifest(new L.UrlSource(u));
          for (const r of m.runs) await L.runTable(null, r);
          return [Math.round(performance.now() - t), m.runs.length];
        }, `${origin}/__perf__/${made.experiment}/manifest.json`);
        await lt.close();
        check(P, `the loader reads ${n} runs and their period tables in under ${PERF_LIMIT_MS / 1000} s`, n === made.runs && lms < PERF_LIMIT_MS, `${lms} ms`);
        console.error(`import-perf: loader read ${n} runs in ${lms} ms`);
        // whole pages, to their "Opened" status (rendering included), each the faster of two attempts, so a check that
        // runs alongside the rest of the suite is not failed by machine load alone. The one-family page is timed too:
        // it draws at most 200 run lines and a histogram above 400 values, so 11,000 runs per family are quick.
        for (const pg of ["run", "accounting", "ensemble"]) {
          let best = Infinity, text = "";
          for (let attempt = 0; attempt < 2 && best >= PERF_LIMIT_MS; attempt++) {
            const tab = await ctx.newPage();
            const t0 = Date.now();
            await tab.goto(`${origin}/${pg}/index.html?manifest=${encodeURIComponent(url)}`, { waitUntil: "commit" });
            await tab.waitForFunction(() => /^Opened/.test(document.getElementById("status")?.textContent ?? "") ||
              document.getElementById("status")?.dataset.kind === "error", null, { timeout: 120000, polling: 100 });
            best = Math.min(best, Date.now() - t0);
            text = await tab.textContent("#status");
            await tab.close();
          }
          check(P, `${pg}: opens the 44,000-run experiment`, text.includes(`${made.runs.toLocaleString("en-US")} runs`), text);
          check(P, `${pg}: in under ${PERF_LIMIT_MS / 1000} s`, best < PERF_LIMIT_MS, `${best} ms (best of up to two)`);
          console.error(`import-perf: ${pg} opened ${made.runs} runs in ${best} ms`);
        }
        await ctx.unroute("**/__perf__/**");
      } finally {
        fs.rmSync(tmp, { recursive: true, force: true });
      }
    },
  };
  return { pages, tests };
}
