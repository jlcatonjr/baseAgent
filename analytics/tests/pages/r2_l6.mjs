// e2e checks of round 2, lane L6 (test strength): the choices a reload keeps (phase, replay speed; UX-252), an unknown
// family in the address (UX-252), and the display caps (R16): the replay's strip of seeds, Run accounting's rows and
// Results' run table each stop at their cap and say so. The caps run on a batch built at test time in a temporary
// folder (never under fixtures/): schelling-sweep's runs replicated with new run ids, each entry keeping its file's
// sha256, registered as a results root for the length of the check and removed afterwards.
import os from "node:os";
import { spawnSync } from "node:child_process";

const AUG = "../fixtures/augmented-synthetic/manifest.json";
const COPIES = 65;   // 16 runs x 65 = 1,040 runs: over Run accounting's 1,000 and Results' 200; 260 traced in the first family

export function register({ check, MAN, ROOT, path, fs, registry, PY, REPO }) {
  const text = async (page, sel) => ((await page.locator(sel).first().innerText().catch(() => "")) || "").replace(/\s+/g, " ").trim();
  const settle = async (page, ms = 500) => { await page.waitForLoadState("networkidle"); await page.waitForTimeout(ms); };
  const roots = (...a) => spawnSync(PY, ["-m", "baseagent.analytics.results", "roots", ...a], { cwd: REPO, encoding: "utf8",
    env: { ...process.env, BASEAGENT_RESULTS_REGISTRY: registry } });

  // A batch of 1,040 runs: schelling-sweep's files copied once, and each run listed 65 times under new run ids and seeds,
  // its entries naming the same files with the same sha256 (so every hash check still passes).
  function buildCaps() {
    const dir = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "analytics-caps-")));
    const src = path.join(ROOT, "fixtures/schelling-sweep");
    fs.cpSync(path.join(src, "runs"), path.join(dir, "runs"), { recursive: true });
    const m = JSON.parse(fs.readFileSync(path.join(src, "manifest.json"), "utf8"));
    const seeds = m.design.seeds.length;
    m.runs = Array.from({ length: COPIES }, (_, k) => m.runs.map((r) => ({ ...r,
      run_id: k ? `${r.run_id}-c${String(k).padStart(2, "0")}` : r.run_id, seed: r.seed + seeds * k }))).flat();
    m.design.seeds = Array.from({ length: seeds * COPIES }, (_, i) => i + 1);
    m.counts = Object.fromEntries(Object.entries(m.counts).map(([k, v]) => [k, v * COPIES]));
    fs.writeFileSync(path.join(dir, "manifest.json"), JSON.stringify(m));
    const first = m.runs.filter((r) => r.config_id === m.configs[0].config_id);
    return { dir, runs: m.runs.length, family: first.length, traced: first.filter((r) => r.files.trace).length };
  }

  return {
    pages: {
      "r2-l6-phase": { url: `ensemble/index.html?manifest=${AUG}` },
      "r2-l6-speed": { url: `replay/index.html?manifest=${MAN}` },
      "r2-l6-unknown-family": { url: `ensemble/index.html?manifest=${MAN}&config=zzz` },
      "r2-l6-caps": { url: "results/index.html", results: true },
    },
    tests: {
      // UX-252: the phase chosen on One family survives a reload.
      async "r2-l6-phase"(page) {
        const opts = await page.$$eval("#phase option", (os) => os.map((o) => o.value));
        check("r2-l6-phase", "the family's runs span two phases, offered as a choice", opts.length === 2 && (await page.locator("#phase").isVisible()), JSON.stringify(opts));
        await page.selectOption("#phase", opts[1]);
        await page.waitForTimeout(300);
        await page.reload();
        await settle(page);
        check("r2-l6-phase", "the chosen phase survives a reload", (await page.inputValue("#phase")) === opts[1], `${await page.inputValue("#phase")} (${page.url()})`);
      },
      // UX-252: the replay speed chosen survives a reload.
      async "r2-l6-speed"(page) {
        check("r2-l6-speed", "the replay opens at 5 a second", (await page.inputValue("#speed")) === "5");
        await page.selectOption("#speed", "10");
        await page.waitForTimeout(300);
        await page.reload();
        await settle(page);
        check("r2-l6-speed", "the chosen speed survives a reload", (await page.inputValue("#speed")) === "10", `${await page.inputValue("#speed")} (${page.url()})`);
      },
      // UX-252: a family the data doesn't hold is named, not swapped silently.
      async "r2-l6-unknown-family"(page) {
        const sub = await text(page, "#substituted");
        check("r2-l6-unknown-family", "an unknown family in the address is named", sub.includes("no family zzz"), sub);
      },
      // R16: each display cap holds, and the page says so.
      async "r2-l6-caps"(page) {
        const { dir, runs, family, traced } = buildCaps();
        const add = roots("add", dir, "--label", "caps");
        check("r2-l6-caps", "the generated batch registers", add.status === 0, add.stderr);
        try {
          const id = JSON.parse(fs.readFileSync(registry, "utf8")).roots.find((r) => r.label === "caps")?.id;
          const origin = new URL(page.url()).origin;
          const man = encodeURIComponent(`../api/file/${id}/manifest.json`);
          const n = (k) => k.toLocaleString("en-US");
          // the replay: at most 8 seeds side by side
          await page.goto(`${origin}/replay/index.html?manifest=${man}`);
          await settle(page, 800);
          const grids = await page.locator("#grids canvas").count();
          check("r2-l6-caps", "the replay shows at most 8 seeds", grids === 8, `${grids} grids`);
          const rnotes = await text(page, "#notices");
          check("r2-l6-caps", "the replay says it shows the first 8", rnotes.includes(`Showing the first 8 of ${n(traced)} traced runs.`), rnotes);
          // Run accounting: at most 1,000 rows
          await page.goto(`${origin}/accounting/index.html?manifest=${man}`);
          await settle(page, 800);
          const rows = await page.locator("#runs > .table-wrap tbody tr").count();
          check("r2-l6-caps", "Run accounting lists at most 1,000 runs", rows === 1000, `${rows} rows`);
          const anote = await text(page, "#runs > p");
          check("r2-l6-caps", "Run accounting says it shows the first 1,000", anote.startsWith(`Showing the first 1,000 of ${n(runs)} runs`), anote);
          // Results: at most 200 runs in the experiment's run table (which, with this many runs, opens on the first family)
          await page.goto(`${origin}/results/index.html#${new URLSearchParams({ root: id, exp: "." })}`);
          await settle(page, 900);
          const rrows = await page.locator("#runs tbody tr").count();
          check("r2-l6-caps", "Results lists at most 200 runs", rrows === 200, `${rrows} rows`);
          const rnote = await text(page, "#runs > p");
          check("r2-l6-caps", "Results says it shows the first 200", rnote.startsWith(`Showing the first 200 of ${n(family)} runs`), rnote);
        } finally {
          roots("remove", "caps");
          fs.rmSync(dir, { recursive: true, force: true });
        }
      },
    },
  };
}
