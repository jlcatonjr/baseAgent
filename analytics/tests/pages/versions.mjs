// e2e checks of the versions page (lane L-F, P7). It needs a results root holding the synthetic lineage fixture
// (fixtures/results-versions/). e2e.mjs registers only "examples" and "sweep", and doesn't pass its registry to page
// modules, so until it does (change request: ctx.registry) this module finds that run's temporary registry by the
// results-root path it lists (ROOT is unique to the run), adds the versions root for the length of this test, and
// removes it afterwards. Before that, the page is checked on the registered "examples" root as well.
import os from "node:os";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const MISSING = "20261001-000000-density-probe-draft";

export function register({ check, fs, path, ROOT, registry }) {
  const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
  const PY = process.env.PYTHON || "python3";
  function findRegistry() {
    if (registry) return registry;
    const want = fs.realpathSync(path.join(ROOT, "fixtures/results-root"));
    const tmp = os.tmpdir();
    const found = fs.readdirSync(tmp).filter((n) => n.startsWith("analytics-reg-"))
      .map((n) => path.join(tmp, n, "roots.json")).filter((p) => fs.existsSync(p))
      .filter((p) => { try { return JSON.parse(fs.readFileSync(p, "utf8")).roots.some((r) => r.path === want); } catch { return false; } })
      .sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs);
    return found[0] ?? null;
  }
  const roots = (reg, ...a) => spawnSync(PY, ["-m", "baseagent.analytics.results", "roots", ...a], { cwd: REPO, encoding: "utf8",
    env: { ...process.env, BASEAGENT_RESULTS_REGISTRY: reg } });
  return {
    pages: { versions: { url: "versions/index.html", results: true } },
    tests: {
      async versions(page) {
        // on the examples root: no study recorded, every experiment its own chain, no broken link
        const n0 = await page.locator("#studies ol.lineage > li[data-id]").count();
        check("versions", "on a folder with no studies, every experiment is listed", n0 === 4, `${n0}`);
        check("versions", "an experiment with no study is grouped as such", (await page.textContent("#studies")).includes("No study recorded"));
        const reg = findRegistry();
        check("versions", "the e2e run's registry was found", reg !== null);
        if (!reg) return;
        const add = roots(reg, "add", fs.realpathSync(path.join(ROOT, "fixtures/results-versions")), "--label", "versions");
        check("versions", "the versions fixture root registers", add.status === 0, add.stderr);
        try {
          await page.reload();
          await page.waitForLoadState("networkidle");
          await page.selectOption("#root", { label: "versions" });
          await page.waitForTimeout(600);
          const heads = await page.$$eval("#studies h3", (hs) => hs.map((h) => h.textContent));
          check("versions", "experiments are grouped by study", JSON.stringify(heads) === JSON.stringify(["Synthetic study A", "Synthetic study B", "No study recorded"]), JSON.stringify(heads));
          const chains = await page.$$eval("#studies ol.lineage", (os) => os.map((o) => o.dataset.chain));
          check("versions", "the chain runs oldest to newest through supersedes",
            chains.includes("20261030-000000-baseline 20261030-000000-baseline-rerun 20261030-000000-baseline-revision"), JSON.stringify(chains));
          check("versions", "every experiment is in exactly one chain", chains.join(" ").split(" ").length === 6, JSON.stringify(chains));
          const notes = await page.textContent("#notices");
          check("versions", "flags the broken link", notes.includes(MISSING) && (await page.locator("li.broken").count()) === 1, notes);
          const rev = await page.textContent('li[data-id="20261030-000000-baseline-revision"]');
          const rerun = await page.textContent('li[data-id="20261030-000000-baseline-rerun"]');
          check("versions", "says whether the code identity changed between versions", rev.includes("differs from the previous version") && rerun.includes("same as the previous version"), `${rev} | ${rerun}`);
          const man = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/results-versions/experiments/20261030-000000-baseline-revision/manifest.json"), "utf8"));
          check("versions", "shows the code identity the manifest records", rev.includes(man.code.identity.slice(0, 12)));
          const reg3 = man.checks.regression;
          const dl = await page.$$eval('li[data-id="20261030-000000-baseline-revision"] dl[data-check="regression"] dd', (d) => d.map((x) => x.textContent));
          const want = Object.values(reg3).map((v) => (typeof v === "string" ? v : JSON.stringify(v)));
          check("versions", "the regression check is shown verbatim", JSON.stringify(dl) === JSON.stringify(want), JSON.stringify(dl));
          check("versions", "a determinism check is shown where recorded", (await page.locator('li[data-id="20261030-000000-baseline"] dl[data-check="determinism"]').count()) === 1);
          const twin = await page.$$eval("#twin tbody tr", (rs) => rs.map((r) => r.children[4].textContent));
          check("versions", "the table twin lists every experiment and marks the broken link", twin.length === 6 && twin.filter((x) => x === "broken").length === 1, JSON.stringify(twin));
        } finally {
          roots(reg, "remove", "versions");
        }
      },
    },
  };
}
